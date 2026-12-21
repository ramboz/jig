---
status: Accepted
---

# ADR-0086: v3 replaces v2 on `main` at 3.0; until then it lives on `v3-poc`

## Status

Accepted by the owner (2026-12-20). Changes spec 137's plan, approved on 2026-12-14: its decision 1
(where the release cycle runs) and the "v3 on `main` beside v2" landing of slice 137-01.
Decisions 2 to 8 stand.

## Context

Spec 137 put v3 on `main` beside v2 first (slice 01), ran jig's own work there for one
release cycle with v2 still installed (slice 03, decision 1), and only then removed v2
(slice 05) and released 3.0 (slice 07). Slice 01's landing branch was built and merged
into `v3-poc` on 2026-12-20, but `main` was not pushed.

On 2026-12-20, before that push, the owner changed direction:

- v3 should replace v2 on `main` when it lands, not sit beside it.
- That is still premature: a v2 project needs an upgrade path to v3 first.
- The tree that lands must hold only v3: no unused v2 code, and no v2 tests.

The release plan's constraints still hold: v2 stays usable on `main` until 3.0, and jig's
own work runs on v3 for one release cycle before v2's machinery is deleted.

## Options considered

### Option A: build everything on `v3-poc`, land once as 3.0 (chosen)

`v3-poc` becomes the protected integration branch: `jig-check` is required on PRs to it,
with code-owner review, and nothing is pushed to it directly. The release cycle runs
there, with slice 04's rubric unchanged and its baseline rule reworded for `v3-poc` with
the same meaning. An upgrade command for v2 projects
is built there. v2 is removed there, so the branch holds only v3. Then the branch
replaces v2 on `main` in one landing, released as 3.0. `main` takes only v2 bug fixes
until then.

It meets all three of the owner's points. `main` never carries both, and v2 users see
nothing change until 3.0. The cycle still tests the required check and CODEOWNERS on
real merges, which is what decision 1 wanted from `main`. It gives up one thing decision 1
had: v2 and v3 installed side by side during the cycle; v2 stays only in the tree until
slice 05.

### Option B: land beside v2 first (spec 137 as approved)

Slice 01 as built. v2 and v3 share `main` for a cycle. Rejected by the owner: v3 would
reach `main` before it can replace v2, and the tree would carry both until slice 05.

### Option C: land once, with no cycle

Treat the work on `v3-poc` since beta.1 as the dogfood, and land as soon as the upgrade
path and the cleanup are done. Rejected: it drops the release check's dogfood rule.
That work ran without a required check or CODEOWNERS, which decision 1 already judged
insufficient.

## Decision

We will build the rest of 3.0 on `v3-poc`, the integration branch: jig's own work runs
there for the release cycle, a `jig upgrade` command moves a v2 project to v3, and v2 is
removed there. When slice 04's review says "remove", the branch replaces v2 on `main`
in one landing and is released as 3.0. Slice 137-01's "beside v2" changes are reverted
on `v3-poc`, apart from dropping the root `.plugin/marketplace.json`.

## Consequences

- Easier: `main` and v2 users see no change until 3.0, and the landing moves a tree
  that is already v3-only and already reviewed.
- The cycle's protections (required check, code-owner review) have to be set on
  `v3-poc`, not on `main`: branch protection on `v3-poc`, and `jig-check` with a
  `v3-poc` base.
- v2-era baseline items for slice 04 are taken from `main` (6ec0d264, v2 2.18.1, and
  older), which this change leaves untouched.
- The landing is a fast-forward while `main` gets no commit of its own. Once `main` has
  its own commits (v2's last release at least), the owner first merges `main` into
  `v3-poc` with a true merge commit, pushed as a recorded exception to its protection, that
  keeps `v3-poc`'s v3-only tree; the checks then run again on it (slice 07 AC 1).
- release-please only runs on `main`, so no v3 pre-release is cut by it before the
  landing. The cycle ends at `v3.0.0-rc.1`, tagged on `v3-poc` by hand once
  slice 08 has merged, as the betas are (decision 6's tag rule still applies); betas cut
  before it do not end the cycle.
- Harder: the v2 → v3 upgrade path is now on 3.0's critical path. It has to fit the v3
  plugin's line cap (3000 lines, ADR-0081).

## Assumptions

- The owner can protect `v3-poc` (required check, code-owner review) as `adopt` says
  for a default branch.
- No v3 user needs anything that is only on `main` before 3.0.
- `main` takes only v2 bug fixes until 3.0 (spec 137's Assumptions).
