# Vendored third-party packages (Cowork build)

| Package | Version | License | Why |
|---|---|---|---|
| ruamel.yaml | 0.19.1 (pure Python) | MIT (`ruamel/LICENSE`) | Material Passport round-trip YAML (`_passport_yaml.py`, `tortured_phrase_screening.py`, `inquiry_branch_ledger.py`). Cowork workspaces may not allow `pip install`, so it ships here and is used only when no installed `ruamel.yaml` is importable. |
