---
status: ready
---

## Slice 151-03 — Unattended refusals close the gaps the last review found

**Goal:** every refusal an unattended agent can meet says what it can do, and the advice works.

**Acceptance Criteria**, all with `PEGBOARD_UNATTENDED=1`:

1. The step for `TEETH_VACUOUS` also covers a fix and its test in separate commits: put them in one commit.
2. The step after a rebase says to point jig at the new base with `jig base`. Followed in a repo whose base
   branch already has the fix, it ends with nothing left to review.
3. The session context says never to label the work `Jig-Trivial`.
4. A committed secret's block says to report in the hand-off that the credential needs replacing.
5. A refused edit to a protected file or to the owner's secret approvals says to leave it for the owner, and does not
   name the override variable.
6. A test follows the missing-review advice from the first refusal to a passing `jig check --pr`.
7. With a user present, the pre-tool-use messages are unchanged, word for word.
