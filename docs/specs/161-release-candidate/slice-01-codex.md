---
status: done
tests: acceptance/test_161_01.py
---

# 161-01: Fix: on Codex the session starts with nothing

The hook prints one form for all hosts, with two keys at the top: `additionalContext` for Copilot CLI and `hookSpecificOutput` for Claude Code and Codex. Codex refuses the whole output because of the first key: `SessionStart Failed`. The agent then sees
neither the rules nor the decisions. Copilot CLI reads only the first key.

Claude Code and Codex use the command in `v3/lean/hooks/hooks.json`, and Copilot CLI the one in `v3/lean/hooks/copilot-hooks.json`.

## Acceptance Criteria

1. The command in `hooks.json` prints one JSON object with exactly this one key at the top, and exactly these two in it:
   `{"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "# How work is done here …"}}`
2. The command in `copilot-hooks.json` prints one JSON object with exactly this one key: `{"additionalContext": "# How work is done here …"}`
3. In the same project, the text is the same in both, to the letter.
4. Only the hooks file that the command stands in decides on the form. `CLAUDE_PLUGIN_ROOT`, `COPILOT_PLUGIN_ROOT` and `PLUGIN_ROOT` may all be set, as in a session that was started inside another host, and change nothing.
5. On input that can't be read, such as nothing, `x`, `[]` or `{"cwd": 7}`, each command prints its own form with the one line that is there today, `jig-lean: the decisions could not be loaded: …`, and exits 0. In a project without specs and decisions, both
   print nothing and exit 0, as today.

## Tests that have to change

- `test_ac11_the_output_has_the_form_each_host_reads` in `v3/tests/test_lean_plugin.py` wants both keys at once. It has to want the two forms above. It fails on the old code then, which is the proof of this fix.
- `text()` in `v3/tests/test_lean_context.py` reads the key at the top. It may read the other one, if the script without the change of `copilot-hooks.json` no longer prints it. What the tests there say about the text stays.

## Notes

- The command in `copilot-hooks.json` passes `copilot` to the script. Without it, the script prints the form of Claude Code and Codex.
- Checked by the form of the output only. It was not tried in a real Codex, Claude Code or Copilot CLI session.
- `docs/lean/status.md` is not updated: the spec leaves the pages in `docs/lean/` to the coordinator.
