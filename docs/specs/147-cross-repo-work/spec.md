---
status: ready
release: jig-v3
---

# Spec 147: work whose slice is in a workspace repo and whose code is in other repos

> **Approved to build by the owner (2026-12-18): "Raise the cap to 3K, then build spec 146 and
> 147 in parallel local sessions".** Built with the recommended options below; ADR-0080 stays
> Proposed until the owner accepts it. The number is provisional and local, as for specs 137-146. Options, pros and cons, and line costs are in
> [R-003](../../research/R-003-cross-repo-proof.md); the hard-to-reverse part is
> [ADR-0080](../../decisions/adr-0080-cross-repo-workspace-proof.md) (Proposed). The slices below
> draft the recommended options; if the owner picks others, the slices change and keep their shape.

## Why

The owner's setup: one **workspace** repo holds the docs (specs, ADRs, bugs, release plans),
and each slice changes code in one or more separate **code repos**. hopper will dispatch such
slices as a fast follow after its v0. The owner has decided for hopper that the claim branch
lives in the workspace and that a slice names its target repos in its frontmatter.

jig v3 cannot prove that work today. In a code repo, `jig check` blocks `NO_SUBJECT`
("Jig-Spec names no slice file at HEAD"), because the slice is in another repo. Nothing names
which repos a slice changes, and nothing says in which order the code and the `done` flip land.

## Proposed rules

1. **A slice names its repos.** `repos: [owner/name, ...]` in the slice frontmatter (one line,
   values lowercased as all frontmatter is). A repo is its remote path: `owner/name` on
   github.com, `host/owner/name` elsewhere. No `repos:` line means the repo that holds the slice.
2. **A code repo resolves `Jig-Spec` through its workspace.** A code repo names a local
   checkout of its workspace (`JIG_WORKSPACE`, or `git config jig.workspace`). An id that is
   not a slice file at HEAD is looked up on the workspace's default branch, and that slice's
   `repos:` must name this repo. jig never fetches the workspace.
3. **Unreachable workspace.** `jig check --pr` fails closed (`WORKSPACE_MISSING`);
   `jig check --turn` notes it and accepts the id, since CI decides.
4. **One review, one trailer per repo.** A single fresh review sees every target repo's diff;
   its verdict is written into each repo as that repo's own `Jig-Review`, naming that repo's
   tree. Spec 145's rule holds in each repo unchanged.
5. **Code first, flip last.** Code repos merge first, in any order; the workspace PR that flips
   the slice to `done` merges last. A helper outside the plugin checks that every repo in
   `repos:` has a commit naming the slice on its default branch before the flip.
6. **Bugs.** The bug note lives in the workspace; `Jig-Bug`, `Jig-Teeth` and `Jig-Review` go on
   the fix commit in the code repo, and `teeth` runs there, unchanged.

Not proposed (see R-003): a repo registry, roles, a federated status view, a qualified
`Jig-Spec` form, cross-repo `SLICE_ALREADY_DONE` (parked), cross-repo teeth.

## Scope

| # | Slice | Where | Plugin lines |
|---|---|---|---|
| 01 | A slice's `repos:` field: lint and `jig status --json` | `v3/plugin/jig/spec.py`, `status.py`, `v3/README.md` | ~6 |
| 02 | A code repo resolves `Jig-Spec` through its workspace | `v3/plugin/jig/check.py`, `reasons.py`, `v3/ci/jig-check.yml`, `v3/README.md` | ~20 |
| 03 | Skills: one review across repos; bugs in the workspace, teeth in the code repo | `v3/plugin/skills/review/SKILL.md`, `build/SKILL.md`, `fix/SKILL.md` | ~9 |
| 04 | The workspace flip lands last: `v3/tools/landed.py` | `v3/tools/`, `v3/ci/` | 0 |

Total about 35 plugin lines, 2,135 -> about 2,170, under the 3,000 cap (ADR-0081, which the owner
raised so specs 146 and 147 can be built side by side).

## Order with spec 146

Spec 146 (draft, branch `claude/teeth-new-code-base`) changes the `Jig-Bug` block of
`check._check`, right after the `Jig-Spec` id check that slice 02 changes. The owner chose to build both in
parallel; neither depends on the other's behaviour, so whichever lands on `v3-poc` second
rebases and resolves the textual conflict in `check._check`.

## What it means for hopper

- Reads `repos` per slice from the workspace's `jig status --json` (`null`: the workspace only).
- Sets `JIG_WORKSPACE` in every code-repo worktree it creates; without it, every Stop hook
  there blocks `NO_SUBJECT`.
- Dispatches one review per slice across its repos and writes the trailer into each repo.
- Merges the code PRs first, then opens the workspace flip PR from the claim branch, after
  `v3/tools/landed.py` passes. One claim branch per slice (a reused workspace branch that keeps
  going after its squash-merged flip blocks `SLICE_ALREADY_DONE`; R-003 Q4).
- Code-repo CI needs a read token for a private workspace.
