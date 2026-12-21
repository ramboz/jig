---
status: ready
---

## Slice 156-01 — The skills ask for tests that hold

**Goal:** the owner approves concrete examples, an agent does not weaken a test or rerun it until it passes, and the reviewer
looks for both.

**Acceptance Criteria:**

1. `spec` step 5 says: a criterion with a limit, a range, a rounding or a format gives example inputs with their outputs, for a
   limit the value at it and the next one past it. It shows one: "Over $100 gets 10% off: a $100 order costs $100, a $100.01
   order costs $90.01".
2. The reviewer prompt in `review` asks for criteria that can be read two ways where the code and its test chose one, and has
   the reviewer name both readings. It is a blocker unless the spec or the bug report settles it.
3. The reviewer prompt asks, for each test that existed on the base and was changed, deleted or skipped: what did it check that
   nothing checks now? A loss that the slice or the bug report does not call for is a blocker.
4. `build` and `fix` say not to weaken, delete or skip an existing test to get the work through. When a criterion or the report
   changes the behaviour a test checks, change the test and say so in the commit message.
5. `build` and `fix` say that a test which both passes and fails on the same code is a bug: do not rerun it until it passes, and
   do not add a sleep or a retry. Find the cause, or tell the owner if it is not part of this work.
6. For a fix that changes only test files (the `TEETH_VACUOUS` route in `fix`, issue #339) to a test that fails only sometimes,
   `fix` asks for two counts, failures out of runs with the old test and with the new one, and gives both to the reviewer.
7. `adopt` asks the owner whether the repo has a folder of acceptance or end-to-end tests. If so, it adds a line for that folder
   to `.github/CODEOWNERS`; if not, it adds nothing. It says that a solo owner's admin merge skips that review.
8. `ci/CODEOWNERS.example` shows that line commented out, so copying the file as it is changes nothing.
9. The reviewer questions in `fix` step 5 carry ACs 2 and 3 for a bug report, with the same consequence: what is a blocker
   there is a `fail` here, unless the report settles the reading or calls for the loss.
10. Rules already in the skills stay in force, and each skill stays within its 150 lines.

**Check:** the reviewer reads ACs 1 to 9 in the files; no test pins the wording (the release plan's no-go).
`v3/tests/test_size.py` covers the limit in AC 10.
