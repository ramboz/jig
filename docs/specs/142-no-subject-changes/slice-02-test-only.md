---
status: DRAFT
---

## Slice 142-02 — Test-only changes need no trailer (owner decision pending)

**Goal:** a change that only touches tests passes with no trailer, if the owner accepts the
risk named in the spec (Option D). Drop this slice otherwise.

**Acceptance Criteria:**

1. A path is a test when it is under a `tests/`, `test/` or `__tests__/` folder, or named
   `test_*.py`, `*_test.py`, `*_test.go`, `*.test.*` or `*.spec.*`.
2. A branch whose changes are only tests (plus anything slice 01 exempts) passes with no
   trailer.
3. A test-only change that removes more test lines than it adds still needs a trailer, so a
   PR that deletes tests is reviewed.
4. Test fixtures and helpers outside those names are product code and still need a trailer.
