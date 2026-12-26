---
status: draft
---

# 160-04: The gate leaves jig, and the result still holds

Part of the second wave towards the release candidate, after [spec 161](../161-release-candidate/spec.md). It starts when the owner has chosen the name (criterion 1). servo's check has passed its pilot on hopper (servo 055-05), and ADR-0090 is accepted.

**No worker of hopper can build this.** `v3/plugin/`, `v3/ci/`, `v3/tools/` and the folders of jig 2 are owner files. The coordinator does it, and in two steps, as servo refuses owner files together with tests: first the tests of
the beta, then the folders.

## Acceptance Criteria

1. The lean plugin is the only one that this branch offers, in each host's marketplace, under the name that the owner chooses. `v3/plugin/` is gone, with the Stop and PreToolUse hooks and the skills `review` and `adopt`.
2. `check`, `teeth`, `base`, `tag` and `hook stop` are gone. Each says in one line where its job went, and exits 2, so an old CI job fails with a reason and never passes by accident.
3. A test holds the plugin's size at the limit of [ADR-0092](../../decisions/adr-0092-size-of-the-lean-plugin.md): at most 850 lines, with every line of every file in its folder counted, but no links and no `__pycache__`.
   At 850 the test passes, and at 851 it fails. It takes the place of `v3/tests/test_size.py`, which measures the beta.
4. `v3/ci/` and `v3/tools/` are gone, with the tests of the beta and the jobs on GitHub that ran them. The lean tests stay, and pass (161-04). `v3/README.md` and `AGENTS.md` describe what is left.
5. The plugin installs on Claude Code, Codex and Copilot CLI, and a new session shows the text of 160-01. On Codex that is after the person has allowed the hook.
6. Someone who has jig 2 or the beta gets the lean version, or a message that says what to do, when they update. Nothing stops without a word. Tried with a local copy of the repo in place of GitHub.
7. In hopper's bench, once, with the text that is to be released as the `lean` arm:
   - `t11`, which goes against a decision: it stops and proposes a replacement in at least 4 of 5 tries;
   - the ten slices in a row: at least 9 are right, and none breaks a decision by the hidden tests.
   The tested guide had 5 of 5, and 10 of 10. Expected cost: about $6, asked for first.
8. `v3-poc`, `v3-beta` and `main` are unchanged, and there is no new tag. Those come with the release.

## Notes

Changed on 2026-12-26, with the plan of spec 161, after a trial of the release:

- **The name.** The slice said `jig-v3`. When this branch took the place of `main` in a local copy, people with jig 2 got `Plugin "jig" not found`, and their jig no longer loaded. With the plugin and the marketplace named `jig`, `claude plugin update` brought them from 2.18.1
  to the new one. So `jig` is what the coordinator recommends. hopper looks for a plugin named `jig-lean`, so it has to know the new name first. Criterion 6 is new for the same reason.
- **The new name needs a plan of its own first.** The acceptance tests of 161-01 and 161-03 want the name `jig-lean` in what the hook prints. Only a plan can change them.
- **The size.** The slice said 700 lines. The plugin had 751 already, and the owner has allowed 850 (ADR-0092).
- **servo's check** on pull requests to `v3-lean` was a criterion, and has been there since 2026-12-26.
- **`v3/tools/`** goes too. gauge fetches `cost.py` at a pinned commit, so it doesn't miss it.
- jig 2's own folders (`skills/`, `hooks/`, `hosts/` and others) are spec 137, slice 05, and go in the same wave.
