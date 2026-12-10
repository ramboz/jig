---
status: IN_PROGRESS
kind: feature
dependencies: [adr-0076]
frame_review: true
last_verified:
claimed_by: v3-slice-133-06-already-done-check
---

## Slice 133-06 — Already-done slice check (CI)

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §4 features.

**Goal:** `jig check --pr` refuses a PR that flips a slice to `done` when that slice is already `done` at the base-branch tip (ADR-0058 Class A, feature side).

**Acceptance Criteria:**

1. In `--pr` mode, when a base ref is given (`--base-ref` or `GITHUB_BASE_REF`) and its tip differs from the merge-base, each flipped slice whose status at the tip is `done` blocks as `SLICE_ALREADY_DONE`, naming the slice.
2. The new code is added to `reasons.py` and reuses `spec.status_at`; the base tip is resolved separately from `resolve_base` (in `gitx`) and reused by slice 07.
3. `--turn` mode does not run this check (test).
4. A test builds a repo where the default branch marks slice X done after the feature branch forked, and expects the block; a second test with X not done at the tip expects no block.
5. The check also blocks when the merge-base already has the slice `done` and a commit in `git log --no-merges base..HEAD` changes its `status:` to `done`, so an "Update branch" merge does not clear the gate; a test pins this. A branch continued after its own squash-merge (original flip commit still in `base..HEAD`) also blocks; the message says to rebase onto the base or start a fresh branch, and a test pins this. A slice renamed on the base is a known residual (note it).
6. Kernel growth ≤ 25 lines.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Check, reason code and tests together; slice 07 reuses the tip lookup.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
