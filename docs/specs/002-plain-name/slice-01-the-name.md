---
status: done
tests: acceptance/test_002_01.py
---

# 002-01: The name is jig

## Acceptance Criteria

1. **The plugin's name is `jig`** in its manifests for Claude Code, Codex and Copilot CLI. Codex shows `jig` too.
2. **The three marketplace files at the top are called `jig` and offer the plugin `jig`** from `v3/lean`: `.claude-plugin/`, `.agents/plugins/` and `.github/plugin/`. The one for Claude Code names the tag of the plugin's version, as today.
3. **The old address stays word for word as it is.** `v3/lean/.claude-plugin/marketplace.json` offers `jig-lean` at `v3.0.0-beta.17`, also after a later release.
4. **jig calls itself `jig` in what it says at the start of a session:** `This is jig 3.0.0-beta.18.`, `The version of jig could not be read.` and `jig: the decisions could not be loaded: …`
5. **`jig-lean` stands in no other file of the plugin** than the one of point 3.
6. Everything else stays: the rest of the text at the start, the skills, `jig status`, `jig lint` and the stop for secrets.

`docs/architecture.md` and `AGENTS.md` say the new name, and `AGENTS.md` that the old address keeps the old one. The commands in the README and in `docs/lean/` stay until the release.
Tests in `v3/tests/` expect the old name, and change with this slice.

## Notes

- **The version stays `3.0.0-beta.17`.** The `3.0.0-beta.18` of criterion 4 is what jig says once it is released, which is the owner's step 3 of the plan. Until then it says `This is jig 3.0.0-beta.17.`
- **A release leaves the old address alone,** and `AGENTS.md` says so under "A release". `test_lean_plugin.py` holds it at `v3.0.0-beta.17`.
- Not tried: installing or updating the renamed plugin in Claude Code, Codex or Copilot CLI.
