---
status: ready
---

## Slice 154-01 — One rule for a stale review

**Goal:** updating a branch from its base costs no second review, and nothing the branch itself adds escapes one.

**Acceptance Criteria:**

1. After a review, a merge of the base branch that needed no edit leaves it valid: also when it changes a reviewed
   file, and when the slice is marked done on top.
2. The review is stale when, after it, the branch's own commits change code or the substance of a spec; when code is
   edited in the merge, such as a resolved conflict; and when a branch that has not landed is merged in.
3. In `--pr` the base branch is the one given. Otherwise it is the default branch on `origin`, or the local `main` or
   `master` when there is no remote, together with the base in force (`jig base`).
4. `JIG_REVIEW_IGNORE_PATHS`, `jig.reviewIgnorePath` and a "deviation" section have no effect, and no text names them.
5. When git cannot list the commits after the review, the review is stale.
6. A change to only a `status:` line or a board's status cell still leaves the review valid.
