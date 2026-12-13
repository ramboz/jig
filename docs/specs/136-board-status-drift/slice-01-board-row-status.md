---
status: READY
---

## Slice 136-01 — A board row whose only change is its status cell is status-only drift

**Goal:** finishing a slice in this repo (flip its `status:` to done and regenerate
`docs/specs/README.md`) keeps its `Jig-Review` valid, without letting anything else change
after the review.

**Acceptance Criteria:**

1. After a passing review, `jig check --turn` and `jig check --pr` still accept it when
   `docs/specs/README.md` differs from the reviewed tree only in board rows whose status
   cell changed (for example `READY` to `**DONE**`), alongside the slice's own `status:` flip.
2. A changed line counts only when it is a board row before and after:
   `| [<spec>](<path>/spec.md) | <slice> | <status> | <notes> |`, the spec, slice and notes
   cells unchanged, and the status cell one status word (letters and `_`, optionally
   wrapped in `**`) before and after. Any other change makes the review stale
   (`REVIEW_STALE`): a changed spec, slice or notes cell, a status cell with other text in
   it, or a changed line that is not a board row.
3. Adding, removing or moving lines in the board after the review makes it stale, even
   when every row that remains is unchanged. (Blank lines at the very start or end of the
   file are not lines here: `jig check` trims those from every file it compares, as today.)
4. The rule covers only `docs/specs/README.md`. The same row change in any other file (a
   slice file, `spec.md`) is still stale, and adding or deleting the board after the review
   is still stale.
5. Today's rules still hold: a frontmatter `status:` change in spec markdown is allowed, and
   any other spec edit or code change after the review is stale.
6. `v3/plugin` stays within its 2,000-line cap (`v3/tests/test_size.py`).

**Check:** `python3 -m unittest discover -s v3/tests -q`
