---
status: draft
---

## Slice 158-01 — `build` runs the whole suite once

**Goal:** the agent runs what it is working on while it builds, and everything once before the review.

**Acceptance Criteria:**

1. For each acceptance criterion, `build` asks for the new test and the tests of the code being changed, not the whole suite.
2. `build` asks for one run of the whole suite when all criteria of the slice are built, before the commit that goes to
   review. A failure there is fixed before the review starts.
3. After review fixes, `build` asks for the affected tests, then the whole suite once before the next review: with two failed
   reviews and then a pass, the builder runs the whole suite three times, whatever the number of criteria.
4. `build` says not to run a passing test again when nothing it covers has changed.
5. `build` names when to run the whole suite more often: a migration, code that much of the project shares, or no way to
   tell which tests are affected.
6. Seeing the test fail first, breaking the new code on purpose, and the rule about a test that both passes and fails on the
   same code all stay as they are.
7. The reviewer prompt still tells the reviewer to run the suite, and `fix` and `index.md` are unchanged.
8. The plugin stays within its limits: 3,000 lines in total and 150 for the skill.

**Check:** the reviewer reads ACs 1 to 7 in the files; no test pins the wording (the release plan's no-go).
`v3/tests/test_size.py` covers AC 8.
