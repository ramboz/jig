---
status: DRAFT
---

## Slice 146-01 — A fix to branch-new code is proven against its fix commit's parent

**Goal:** `jig check --pr` can pass for a branch whose `Jig-Bug` fix touches only code that the
branch itself added, without letting the author choose the base.

**Acceptance Criteria (draft, option A):**

1. In `--pr` mode, when the PR-base leg is `collection-error` and every non-test path changed by
   the commit carrying `Jig-Bug` (against its first parent) is absent from the PR base tree,
   `jig check` proves the test against that commit's first parent instead: red by assertion
   there and green on HEAD. Test files changed since that parent are copied in, as today.
2. The `base:` in `Jig-Teeth` is still not read. A trailer that names another base gives the
   same result.
3. A fix that touches any non-test path present on the PR base still blocks
   `TEETH_COLLECTION_ERROR` on a collection error (no fallback). That includes a fix to existing
   code whose test imports a new helper.
4. If the fallback leg passes, the check blocks `TEETH_VACUOUS`, and the message says that the
   fix and its test must be in the commit that carries the trailer.
5. The `TEETH_ALREADY_FIXED` tip leg does not run in the fallback. It still runs everywhere else.
6. `--turn` and `jig teeth` are unchanged.
7. stderr names the fallback base (`test on fix parent <sha>`), so a reader of CI sees which
   base was used.
8. The `fix` skill's `TEETH_COLLECTION_ERROR` entry says when the fallback applies.
