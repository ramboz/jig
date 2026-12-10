---
status: IN_PROGRESS
kind: feature
dependencies: [adr-0076]
frame_review: true
last_verified:
claimed_by: v3-skill-prose-rubric
---

## Slice 133-11 — Skill prose and rubric lines

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §2 teeth row, §5, §7, §8 clarify row.

**Goal:** Add the few prose lines ADR-0076 assigns to existing skills, and record the test-breadth rubric item for the next comparison.

**Acceptance Criteria:**

1. `fix`: `git fetch` and, when on the default branch or when the report names merged behaviour, start the fix branch from `origin/<default>` (otherwise stay on the current branch, which may hold the unmerged bug), so the merge-base is the tip and an already-fixed bug shows as `TEETH_VACUOUS`; pin `git config jig.base $(git rev-parse origin/<default>)` only when the branch is created, replacing any earlier pin, and set `git config jig.base-branch <new branch>` in the same step; skip the fetch when there is no remote; if the symptom does not reproduce, report "already fixed" only when `git log origin/<default>` shows a commit touching the faulty code, otherwise say it does not reproduce and ask; never rewrite the test to force a red; the red on the base must be the bug's symptom, not an error in the test; cover the edge cases named in the report, not only the reproduction.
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
