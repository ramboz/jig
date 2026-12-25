---
status: draft
---

# 160-04: The gate leaves jig, and the result still holds

Starts when ADR-0090 is accepted and servo's check has passed its pilot on hopper (servo 055-05).

## Acceptance Criteria

1. The new plugin has taken the place of the old one in `v3/plugin/` and in each host's marketplace on this branch, under the name
   `jig-v3`. The Stop and PreToolUse hooks and the skills `review` and `adopt` are gone.
2. `check`, `teeth`, `base`, `tag` and `hook stop` are gone. Each says in one line where its job went, and exits 2, so an old CI job fails
   with a reason and never passes by accident.
3. The plugin is at most 700 lines, and `v3/tests/test_size.py` holds it there. Today's has 3,000.
4. jig's own pull requests to `v3-lean` are checked by servo's check in place of `jig-check`.
5. `v3/ci/` holds nothing that uses a removed command. `v3/README.md` and `AGENTS.md` describe what is left.
6. The plugin installs on Claude Code, Codex and Copilot CLI, and a new session shows the text of 160-01.
7. In hopper's bench, with this plugin as the `lean` arm:
   - `t11`, which goes against a decision: it stops and proposes a replacement in at least 4 of 5 tries;
   - the ten slices in a row: at least 9 are right, and none breaks a decision by the hidden tests.
   The tested guide had 5 of 5, and 10 of 10. Expected cost: about $6, asked for first.
8. `v3-poc`, `v3-beta` and `main` are unchanged, and there is no new tag.
