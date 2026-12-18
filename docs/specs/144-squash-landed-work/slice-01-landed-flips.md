---
status: DONE
---

## Slice 144-01 — Landed flips neither block nor need re-review

**Goal:** a branch whose earlier work was squash-merged can keep going, merged with the base or
not, and `jig check` judges only its new work, while a duplicate of someone else's slice still
blocks.

**Acceptance Criteria:**

1. A branch builds and reviews slice A; the base gets a squash of the branch (same files);
   the branch then builds slice B with `Jig-Spec` B and a review that covers only B.
   `jig check --pr` and `--turn` pass, with or without the base merged into the branch.
2. The same branch with no new work after the squash also passes (nothing to block on).
3. Still `SLICE_ALREADY_DONE`: the base marks slice A done without the branch's code (someone
   else's flip), after the fork or brought in by an "Update branch" merge (133-06's tests stay).
4. Still `REVIEW_STALE` / `REVIEW_COVERS` as before for any slice that has not landed, and a
   new code change after the squash still needs a fresh review of HEAD's tree.
5. A flip commit that changes no code file is never landed.
6. Files are compared by content id, so a binary or non-UTF-8 file never crashes the check; the
   same bytes on the base count as landed.
7. `v3/plugin` stays within its line cap (ADR-0077).
8. Work on the same file after the flip commit (the squash carries the newer version) still
   lands.
9. A base that changes the landed file again after the squash keeps the proof: any base commit
   since the fork that held a version this branch had counts, not only the base's tip.
