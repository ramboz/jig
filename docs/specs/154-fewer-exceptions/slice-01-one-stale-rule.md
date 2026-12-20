---
status: ready
---

## Slice 154-01 — One rule for a stale review

**Goal:** updating a branch from its base costs no second review, and nothing else the branch does escapes one.

**Acceptance Criteria:**

1. After a review, a merge of the base branch with no conflict and no edit leaves it valid: also when it changes a
   reviewed file, the slice or the board, and when the slice is marked done on top. It stays
   valid once the branch has landed by a merge commit.
2. The review is stale when, after it, the branch's own commits change anything but a status, code or document; when a
   merge had a conflict, whichever side was kept, or differs from what git makes of it but for a status; and when a branch that has not
   landed and changes something is merged in. The message names the commit and the file.
3. In `--pr` the base branch is the one given. Otherwise it is the default branch on `origin` (the first of its `HEAD`, `main` and `master`), or the
   local `main` or `master` when there is no remote, together with the base in force (`jig base`).
4. `JIG_REVIEW_IGNORE_PATHS`, `jig.reviewIgnorePath` and a "deviation" section have no effect, and no text names them.
5. When git cannot list the commits after the review or redo a merge, the review is stale.
6. A change of only the status word on a spec's `status:` line, or in a board's status cell, still leaves the review valid.
   Anything more makes it stale: other words on that line, line ends, the file's mode, or a link in its place.
