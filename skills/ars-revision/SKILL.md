---
disable-model-invocation: true
name: ars-revision
description: ARS academic-paper `revision` mode — revised draft + R&R responses
---

First invoke the Skill tool with `skill: "academic-research-skills:academic-paper"`. Pass the mode and the user's request described below as its arguments. Use the loaded skill and its supporting files before producing the result.

Trigger the `academic-paper` skill in `revision` mode. Produces a revised draft plus point-by-point response-to-reviewers. Fidelity spectrum, high oversight.

Mode reference: `${CLAUDE_PLUGIN_ROOT}/MODE_REGISTRY.md` § academic-paper.
Skill entry: `${CLAUDE_PLUGIN_ROOT}/skills/academic-paper/SKILL.md`.

Resolve plugin resources from `${CLAUDE_PLUGIN_ROOT}`, not from the paper project's working directory. If the skill or a required file cannot be loaded, report the loading failure and stop; do not substitute this command summary for the mode instructions.

Cowork: `${CLAUDE_PLUGIN_ROOT}` is the plugin root, two directories above this skill's base directory. Run any script from there, write outputs only in the working directory, and follow `${CLAUDE_PLUGIN_ROOT}/COWORK_ADAPTATION.md` for runtime mechanics.
