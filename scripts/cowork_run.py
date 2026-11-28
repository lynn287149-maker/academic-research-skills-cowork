#!/usr/bin/env python3
"""Cowork runner for ARS scripts: path setup + WebFetch relay for scholarly APIs.

Why this exists (Cowork build only)
-----------------------------------
In Claude Cowork the workspace shell often has no outbound network, so the
deterministic API clients (OpenAlex, Crossref, arXiv, Semantic Scholar) cannot
reach their endpoints. This runner keeps those scripts usable without editing
them:

1. It runs any ARS script with the plugin root on ``sys.path`` (so the
   ``from scripts import ...`` imports work from any working directory).
2. It wraps ``urllib.request.urlopen``. A request first goes to the network.
   If the network is unreachable, the runner switches to *relay mode*: it
   answers each request from a cache directory of response bodies that Claude
   fetched with the WebFetch tool, and records every URL it could not answer
   in ``_missing.jsonl``. An unanswered request raises ``URLError``, so each
   client degrades exactly as its own contract says (e.g. ``OpenAlexUnavailable``).

Relay-mode bodies came through WebFetch, not a direct HTTPS read, so every
result that rests on them must be disclosed as ``transport: webfetch-relay``
(see COWORK_ADAPTATION.md section 4).

Usage
-----
  python3 scripts/cowork_run.py [--cache DIR] scripts/<name>.py [args...]
  python3 scripts/cowork_run.py --cache DIR --list-missing
  python3 scripts/cowork_run.py --cache DIR --store URL BODY_FILE
  python3 scripts/cowork_run.py --cache DIR --clear-missing

``--cache`` defaults to ``$ARS_HTTP_CACHE_DIR`` or ``./ars_http_cache``.
Set ``ARS_COWORK_NETWORK=0`` to skip the direct attempt and go straight to relay mode.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import runpy
import sys
import urllib.error
import urllib.parse
import urllib.request
from email.message import Message
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
# Credentials and politeness parameters never form part of the cache key.
_STRIP_PARAMS = {"api_key", "mailto", "key", "apikey"}


def canonical_url(url: str) -> str:
    parts = urllib.parse.urlsplit(url)
    query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
             if k.lower() not in _STRIP_PARAMS]
    return urllib.parse.urlunsplit(
        (parts.scheme, parts.netloc.lower(), parts.path, urllib.parse.urlencode(sorted(query)), "")
    )


def cache_key(url: str) -> str:
    return hashlib.sha256(canonical_url(url).encode("utf-8")).hexdigest()[:32]


class _CachedResponse(io.BytesIO):
    """Minimal stand-in for the object urlopen returns."""

    def __init__(self, body: bytes, url: str):
        super().__init__(body)
        self.url = url
        self.status = 200
        self.code = 200
        self.reason = "OK (ARS webfetch-relay cache)"
        msg = Message()
        msg["Content-Type"] = "application/json; charset=utf-8"
        msg["X-ARS-Transport"] = "webfetch-relay"
        self.headers = msg

    def getcode(self) -> int:
        return 200

    def geturl(self) -> str:
        return self.url

    def info(self) -> Message:
        return self.headers

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()


class Relay:
    def __init__(self, cache: Path, try_network: bool):
        self.cache = cache
        self.try_network = try_network
        self.relay_mode = not try_network
        self.hits = 0
        self.misses = 0
        self._real_urlopen = urllib.request.urlopen

    def _url_of(self, req) -> str:
        return req.full_url if isinstance(req, urllib.request.Request) else str(req)

    def urlopen(self, req, *args, **kwargs):
        url = self._url_of(req)
        if not self.relay_mode:
            try:
                return self._real_urlopen(req, *args, **kwargs)
            except urllib.error.HTTPError:
                raise  # the endpoint answered: a real HTTP status is not a network gap
            except (urllib.error.URLError, OSError):
                self.relay_mode = True
                print("[cowork_run] network unreachable; switching to WebFetch relay cache "
                      f"at {self.cache}", file=sys.stderr)
        key = cache_key(url)
        body_path = self.cache / f"{key}.body"
        if body_path.is_file():
            self.hits += 1
            return _CachedResponse(body_path.read_bytes(), url)
        self.misses += 1
        self.cache.mkdir(parents=True, exist_ok=True)
        with (self.cache / "_missing.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"key": key, "url": canonical_url(url)}) + "\n")
        raise urllib.error.URLError(f"ARS cowork relay: not cached yet ({canonical_url(url)})")


def list_missing(cache: Path) -> int:
    path = cache / "_missing.jsonl"
    seen: dict[str, str] = {}
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                if not (cache / f"{row['key']}.body").is_file():
                    seen[row["key"]] = row["url"]
    for url in seen.values():
        print(url)
    print(f"[cowork_run] {len(seen)} URL(s) still to fetch with WebFetch", file=sys.stderr)
    return 0


def store(cache: Path, url: str, body_file: Path) -> int:
    body = body_file.read_bytes().strip()
    try:
        json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        if not body.lstrip().startswith(b"<"):  # arXiv answers Atom XML
            print("[cowork_run] refusing to store: body is neither JSON nor XML. Re-fetch "
                  "and save the raw response body only.", file=sys.stderr)
            return 2
    cache.mkdir(parents=True, exist_ok=True)
    key = cache_key(url)
    (cache / f"{key}.body").write_bytes(body)
    (cache / f"{key}.url").write_text(canonical_url(url) + "\n", encoding="utf-8")
    print(f"[cowork_run] stored {canonical_url(url)} -> {key}.body", file=sys.stderr)
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--cache", type=Path,
                    default=Path(os.environ.get("ARS_HTTP_CACHE_DIR", "ars_http_cache")))
    ap.add_argument("--list-missing", action="store_true")
    ap.add_argument("--clear-missing", action="store_true")
    ap.add_argument("--store", nargs=2, metavar=("URL", "BODY_FILE"))
    ap.add_argument("script", nargs="?")
    ap.add_argument("args", nargs=argparse.REMAINDER)
    ns = ap.parse_args(argv)
    cache = ns.cache.resolve()

    if ns.list_missing:
        return list_missing(cache)
    if ns.clear_missing:
        (cache / "_missing.jsonl").unlink(missing_ok=True)
        return 0
    if ns.store:
        return store(cache, ns.store[0], Path(ns.store[1]))
    if not ns.script:
        ap.error("give a script to run, or --list-missing / --store")

    target = Path(ns.script)
    if not target.is_absolute():
        target = (PLUGIN_ROOT / target) if (PLUGIN_ROOT / target).is_file() else target.resolve()
    if not target.is_file():
        print(f"[cowork_run] script not found: {ns.script}", file=sys.stderr)
        return 2

    relay = Relay(cache, try_network=os.environ.get("ARS_COWORK_NETWORK", "1") != "0")
    urllib.request.urlopen = relay.urlopen  # type: ignore[assignment]
    sys.path[:0] = [str(target.parent), str(PLUGIN_ROOT)]
    sys.argv = [str(target), *ns.args]
    code = 0
    try:
        runpy.run_path(str(target), run_name="__main__")
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else (0 if exc.code is None else 1)
    finally:
        if relay.relay_mode:
            print(f"[cowork_run] relay mode: {relay.hits} cached, {relay.misses} not cached. "
                  f"Run --list-missing, fetch each URL with WebFetch, --store it, then re-run. "
                  f"Disclose results as transport: webfetch-relay.", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
