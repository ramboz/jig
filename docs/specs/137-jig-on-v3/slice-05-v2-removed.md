---
status: DRAFT
---

## Slice 137-05 — v2 removed

**Goal:** `main` holds v3 only. v2's plugin, its build and release machinery and the
repo's v2 config are gone, the ADR status changes scheduled for this change are made,
and CI runs v3's checks. Lands with slice 06 in one PR, tested live before it merges.

**Acceptance Criteria:**

1. A last v2 release is out before this lands. Its Claude Code marketplace entry pins its
   own tag as `ref` (spec decision 7), and its notes announce 3.0 and say how to
   stay on v2.
2. Removed at HEAD: `skills/`, `hooks/`, `agents/`, `hosts/`, `templates/`, `evals/`,
   `.jig/`, `scaffold.json`, the root `settings.json`, v2's root
   `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json`, the rest of the repo's
   v2 config under `.claude/`, and the `scripts/` and tests that only serve v2.
   `pyrightconfig.json` and `ruff.toml` stay only if pointed at v3 (v3's ruff config
   extends the root one). Anything else kept is listed with its reason in the PR.
3. Before this lands, the ai-pegboard hub catalog no longer reads v2's `hosts/` paths from
   `main`: it is pinned to v2's last tag or moved to v3, and the link is recorded here.
4. The plugin is in its own directory, never the repo root (spec decision 4), and is
   named `jig` (decision 5). The root marketplaces for Claude Code, Codex and Copilot
   serve it, and a v3 test checks each marketplace's name and path. Until slice 07's
   release PR pins it, the Claude Code entry has no `ref` and follows `main`. If this
   slice moves the directory out of `v3/`, the move lands in its own PR under this
   slice, after ACs 1 and 3 and with `JIG_PLUGIN` still at the old path (the checker
   runs from the PR's base).
   A one-line PR right after it points `JIG_PLUGIN` at the new path, and nothing else
   merges in between, since every PR fails closed while the two disagree.
5. Before the PR merges, the plugin from the PR's branch installs on Claude Code, Codex
   and Copilot in a throwaway home, and on each host a natural-prompt bug fix ends with
   `jig check --pr` ok.
   The route must reach the branch's files: on Claude Code, whose entry fetches by `ref`,
   `--plugin-dir` on a checkout of the branch or the entry's `ref` set to the branch; on
   Codex and Copilot, a local checkout or a branch ref, as in slice 132-08. Codex's named
   gaps (slice 132-05) may show; any other failure stops the merge.
6. CI runs v3's suite, `jig-check` and a ruff step (ADR-0076 §8: the project's own
   linters), and no v2 job. CI is green.
7. The release flow follows spec decision 6: a release-please PR bumps v3's plugin
   manifests and writes the new tag (`vX.Y.Z`) into the Claude Code entry's `ref`, so
   the tagged tree pins itself, and v2's per-host zip job is gone. A test of the flow
   shows the tag's marketplace naming its own tag.
8. The ADR status changes ADR-0076 §6 lists are made here, as its "When" paragraph says,
   each linking to ADR-0076:
   - superseded: ADR-0048, 0015, 0053, 0040, 0069, 0020, 0014, 0037, 0044, 0045, 0058,
     0029 and 0018;
   - withdrawn (never accepted): ADR-0023 and 0016;
   - amended: ADR-0061, with the amendment's text approved by the owner in the PR.
9. Spec 136's board-status rule and its tests are removed (the board froze in slice 02).
10. `jig lint` still reports nothing, and the size guard still passes.

**Check:** `python3 -m unittest discover -s v3/tests -q` (or the suite's new path) and
`jig lint`; ACs 1, 3 and 5 are owner checks.
