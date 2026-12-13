---
status: DRAFT
---

## Slice 137-05 — v2 removed

**Goal:** `main` holds v3 only. v2's plugin, its build and release machinery and the
repo's v2 config are gone, the ADR status changes scheduled for this change are made,
and CI runs v3's checks. Lands with slice 06 in one PR.

**Acceptance Criteria:**

1. If spec open question 5 chose `jig`, a last v2 release is out before this lands, and
   its notes announce 3.0 and say how to stay on v2.
2. Removed at HEAD: `skills/`, `hooks/`, `agents/`, `hosts/`, `templates/`, `evals/`,
   `.jig/`, `scaffold.json`, the root `settings.json`, the rest of the repo's v2 config
   under `.claude/`, and the `scripts/` and tests that only serve v2.
   `pyrightconfig.json` and `ruff.toml` stay only if pointed at v3 (v3's ruff config
   extends the root one). Anything else kept is listed with its reason in the PR.
3. The plugin is in the directory open question 4 chose, under the name open question 5
   chose, and the root marketplaces for Claude Code, Codex and Copilot serve it. A v3
   test checks each marketplace's name and path.
4. CI runs v3's suite, `jig-check` and a ruff step (ADR-0076 §8: the project's own
   linters), and no v2 job. CI is green.
5. The release workflow ships what open question 6 chose: release-please bumps v3's
   plugin manifests, not v2's, and v2's per-host zip job is gone or replaced.
6. The ADR status changes ADR-0076 §6 lists are made here, as its "When" paragraph says,
   each linking to ADR-0076:
   - superseded: ADR-0048, 0015, 0053, 0040, 0069, 0020, 0014, 0037, 0044, 0045, 0058,
     0029 and 0018;
   - withdrawn (never accepted): ADR-0023 and 0016;
   - amended: ADR-0061, with the amendment's text approved by the owner in the PR.
7. Spec 136's board-status rule and its tests are removed (the board froze in slice 02).
8. `jig lint` still reports nothing, and the size guard still passes.

**Check:** `python3 -m unittest discover -s v3/tests -q` (or the suite's new path) and
`jig lint`.
