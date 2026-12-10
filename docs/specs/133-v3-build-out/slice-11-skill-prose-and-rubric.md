---
status: READY_FOR_IMPLEMENTATION
kind: feature
dependencies: [adr-0076]
frame_review: true
last_verified:
claimed_by:
---

## Slice 133-11 — Skill prose and rubric lines

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §2 teeth row, §5, §7, §8 clarify row.

**Goal:** Add the few prose lines ADR-0076 assigns to existing skills, and record the test-breadth rubric item for the next comparison.

**Acceptance Criteria:**

1. `fix`: `git fetch` and start the fix branch from `origin/<default>`, so the merge-base is the tip and an already-fixed bug shows as `TEETH_VACUOUS`; always re-pin `git config jig.base $(git rev-parse HEAD)` (replacing any earlier pin); skip the fetch when there is no remote; if the symptom does not reproduce on `origin/<default>`, check `git log` for the fix and report it already fixed instead of rewriting the test; the red on the base must be the bug's symptom, not an error in the test; cover the edge cases named in the report, not only the reproduction.
2. `build`: cover the edge cases named in the slice's ACs.
3. `review`: prefer a native host review agent or an installed review skill when present (replaces ADR-0040's config channel); check the base failure is the symptom.
4. `spec`: list open questions before marking a spec `ready` (the `clarify` merge).
5. `docs/releases/jig-v3.md` release-check criteria gain the test-breadth rubric item from ADR-0076 §5.
6. Each touched SKILL.md stays ≤ 150 lines; no test pins the new text.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Prose-only changes, all small, shipped as one reviewable slice.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
