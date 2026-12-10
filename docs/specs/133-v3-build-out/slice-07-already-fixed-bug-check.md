---
status: IN_PROGRESS
kind: feature
dependencies: [133-06, adr-0076]
frame_review: true
last_verified:
claimed_by: spec-133-07-already-fixed-bug-check
---

## Slice 133-07 — Already-fixed bug check (CI)

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §4 bugs.

**Goal:** `jig check --pr` refuses a bug PR whose test already passes at the base-branch tip without the fix (ADR-0058 Class A, bug side; the POC's bug3 case).

**Acceptance Criteria:**

1. In `--pr` mode with a `Jig-Bug` trailer and a base ref given (as in 133-06; a local fallback to the merge-base runs no tip leg), when the base-branch tip differs from the merge-base, the teeth command also runs at the tip with the changed test files copied in (reuse `teeth.leg_at_base`).
2. A pass at the tip blocks as `TEETH_ALREADY_FIXED` (new code in `reasons.py`); any other result adds no block (the merge-base legs still decide). This leg fails open by design: it catches only fixes that make this PR's test pass at the tip.
3. `--turn` mode and `jig teeth` do not run the extra leg (test).
4. A test builds a repo where the default branch fixed the bug after the branch forked and expects the block; a test where the tip still has the bug expects a pass; a test where the tip renamed what the test imports (collection error) expects no block.
5. Kernel growth ≤ 15 lines.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** One extra leg, its reason code and tests; no new state.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
