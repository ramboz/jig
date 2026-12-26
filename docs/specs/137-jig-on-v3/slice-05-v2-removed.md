---
status: draft
---

## Slice 137-05 — v2 removed on `v3-poc`

**Goal:** `v3-poc` holds v3 only, ready to replace v2 on `main` (ADR-0086): no unused v2
code and no v2 tests. v2's plugin, its build and release machinery and the repo's v2 config
are gone, the ADR status changes scheduled for this change are made, and CI runs v3's
checks. Lands on `v3-poc` with slice 06 in one PR, tested live before it merges.

**Acceptance Criteria:**

1. A last v2 release, cut from `main`, is out before this lands. Its Claude Code marketplace entry pins its
   own tag as `ref` (spec decision 7), and its notes announce 3.0 and say how to
   stay on v2.
2. Removed at HEAD: `skills/`, `hooks/`, `agents/`, `hosts/`, `templates/`, `evals/`,
   `.jig/`, `scaffold.json`, the root `settings.json`, v2's root
   `.claude-plugin/plugin.json` and `.codex-plugin/plugin.json`, the rest of the repo's
   v2 config under `.claude/`, and the `scripts/` and tests that only serve v2.
   `pyrightconfig.json` and `ruff.toml` stay only if pointed at v3 (v3's ruff config
   extends the root one). Anything else kept is listed with its reason in the PR, and so is any
   v2-compatibility code left inside the plugin (for example `check.py`'s handling of v2's
   frozen board).
3. Before slice 07 lands this on `main`, the ai-pegboard hub catalog no longer reads v2's
   `hosts/` paths from `main`: it is pinned to v2's last tag or moved to v3, and the link is recorded here.
4. The plugin is in its own directory, never the repo root (spec decision 4), and is
   named `jig` (decision 5). The root marketplaces for Claude Code, Codex and Copilot
   serve it, and a v3 test checks each marketplace's name and path. The Claude Code
   entry's name, path and `ref` describe one tagged tree, so they change together: this
   slice's main PR bumps v3 to a new pre-release (for example `3.0.0-rc.2`), its `ref`
   names that tag (spec decision 6), and the tag is cut on the PR's merge commit. Until
   that tag exists, a Claude Code install of the renamed plugin fails; the window is
   the tag push that every hand-cut bump has. If this slice moves the directory out of
   `v3/`, the move lands first in its own PR under this slice, after ACs 1 and 3 and
   with `JIG_PLUGIN` still at the old path (the checker runs from the PR's base). That
   PR leaves the Claude Code entry naming the last tag and its old path, which still
   exist. `test_release.py` then reads the manifests at the new path but still looks up
   the entry by the old one, until this slice's main PR changes the entry.
   A one-line PR right after it points `JIG_PLUGIN` at the new path, and nothing else
   merges in between, since every PR fails closed while the two disagree.
5. Before the PR merges, the plugin from the PR's branch installs on Claude Code, Codex
   and Copilot in a throwaway home, and on each host a natural-prompt bug fix ends with
   `jig check --pr` ok.
   The route must reach the branch's files: on Claude Code, whose entry fetches by `ref`,
   `--plugin-dir` on a checkout of the branch, or a throwaway marketplace whose entry's
   `ref` names the branch (not a commit on the PR, which would fail `test_release.py`);
   on Codex and Copilot, a local checkout or a branch ref, as in slice 132-08. Codex's named
   gaps (slice 132-05) may show; any other failure stops the merge.
6. CI runs v3's suite, `jig-check` and a ruff step (ADR-0076 §8: the project's own
   linters), and no v2 job. CI is green.
7. The release flow follows spec decision 6: a release-please PR bumps v3's plugin
   manifests and writes the new tag (`vX.Y.Z`) into the Claude Code entry's `ref`, so
   the tagged tree pins itself, and v2's per-host zip job is gone. Shown before this
   slice merges: the diff that a release-please `release-pr --dry-run` against the PR's
   branch proposes, applied to that branch, passes `v3/tests/test_release.py`. If
   release-please cannot write the `v`-prefixed tag, the flow is changed until it can;
   the release PR does not hand-edit the `ref`.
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

> Parked on 2026-12-26, was `ready`: the [lean plan](../../lean/plan.md) comes first. Look at it again after step 7.
