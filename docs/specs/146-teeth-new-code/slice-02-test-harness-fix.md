---
status: DRAFT
---

## Slice 146-02 — A test-harness defect goes under the slice it restores

**Goal:** an agent that fixes a defect in test infrastructure (conftest, fixtures, test helpers)
is not stuck on `TEETH_VACUOUS`, and does not rewrite the test to force a red.

**Acceptance Criteria (draft, option T1):**

1. The `fix` skill's `TEETH_VACUOUS` entry says: when the defect is in the test harness and the
   new test passes on the base because the fixed harness is copied in, record the fix under the
   slice whose tests it restores (`Jig-Spec`). Keep a bug note that says why, and give the
   reviewer the "new test, old harness" red as evidence.
2. No code change. Checked by review (the release plan refuses tests that pin SKILL.md wording).
3. Option T2 (named-files-only base leg) goes to the refinement list, with its trigger: a second
   project reports the case.
