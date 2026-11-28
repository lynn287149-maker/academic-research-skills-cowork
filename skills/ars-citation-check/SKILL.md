---
disable-model-invocation: true
name: ars-citation-check
description: ARS academic-paper `citation-check` mode — citation error report
---

First invoke the Skill tool with `skill: "academic-research-skills:academic-paper"`. Pass the mode and the user's request described below as its arguments. Use the loaded skill and its supporting files before producing the result.

Trigger the `academic-paper` skill in `citation-check` mode. Produces a citation error report (missing references, mismatched in-text citations, format errors). Fidelity spectrum, low oversight.

Mode reference: `${CLAUDE_PLUGIN_ROOT}/MODE_REGISTRY.md` § academic-paper.
Skill entry: `${CLAUDE_PLUGIN_ROOT}/skills/academic-paper/SKILL.md`.

Resolve plugin resources from `${CLAUDE_PLUGIN_ROOT}`, not from the paper project's working directory. If the skill or a required file cannot be loaded, report the loading failure and stop; do not substitute this command summary for the mode instructions.

Cowork: `${CLAUDE_PLUGIN_ROOT}` is the plugin root, two directories above this skill's base directory. Run any script from there, write outputs only in the working directory, and follow `${CLAUDE_PLUGIN_ROOT}/COWORK_ADAPTATION.md` for runtime mechanics.
