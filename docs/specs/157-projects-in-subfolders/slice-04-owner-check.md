---
status: draft
---

# Slice 157-04: owner check on the two real repos

**Goal:** the layouts this spec was written for work in practice. No code.

## Acceptance Criteria

1. In mystique, the owner lists the CWV project; `jig status` run from its folder shows its specs, and a trial `done` flip with no
   trailers is refused.
2. In personalization-workspace, the owner lists the tracks; `jig status` in one track shows only that track, and a trial change in a
   referenced code repo with a `<track>/NNN-MM` trailer is found.
3. The owner's results are recorded here.

> Parked on 2026-12-26, was `ready`: the [lean plan](../../lean/plan.md) comes first. Look at it again after step 7.
