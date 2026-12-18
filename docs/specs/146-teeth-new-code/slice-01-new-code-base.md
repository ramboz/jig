---
status: DRAFT
---

## Slice 146-01 — A fix to branch-new code is proven against its fix commit's parent

**Goal:** `jig check --pr` can pass for a branch whose `Jig-Bug` fix touches only code that the
branch itself added, without letting the author choose the base.

**Acceptance Criteria (draft, option A):**

1. In `--pr` mode, `jig check` proves the test against the first parent of the commit carrying
   `Jig-Bug` instead of the PR base when all of these hold:
   - the PR-base leg is `collection-error`;
   - that commit changes at least one non-test path, and every non-test path it changes (against
     its first parent) is absent from the PR base tree;
   - no code path present on the PR base changes between that commit's parent and HEAD, apart
     from test files copied onto the parent.

   The test must be red by assertion on the parent and green on HEAD. Test files changed since
   that parent are copied in, as today. (Tightened after review, approved by the owner on
   2026-12-18; see the spec's deviation log.)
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
