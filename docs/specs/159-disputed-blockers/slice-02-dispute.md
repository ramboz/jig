---
status: draft
---

## Slice 159-02 — A disputed blocker goes to a second reviewer, then the owner

**Goal:** a wrong blocker costs one more review, not a change to correct code or an endless loop.

**Acceptance Criteria:**

1. `review` says that the builder may dispute a blocker only with evidence against it: a command and its output, or the text of
   the spec or report that settles the point. Without that, the builder fixes it.
2. For a dispute, the builder starts a second fresh reviewer. It gets the usual prompt for the whole diff, the blocker as the first
   reviewer wrote it, and the builder's evidence. It is not told which side the builder is on.
3. The second reviewer reviews everything and also answers `upheld` or `dropped` for the disputed blocker. Only its own `pass` can
   be recorded as `Jig-Review`. A `pass` that upholds the blocker counts as a `fail`.
4. A blocker is disputed once. If it is upheld, the builder fixes it or asks the owner. It does not start a third reviewer on
   the same point.
5. The other blockers of the first review are fixed before the second review starts, so that it sees the finished work.
6. After three failed reviews of the same slice or bug, the builder stops and asks the owner, with the open blockers in plain words.
   Two failures and then a `pass` go through; a third failure stops.
7. With no owner present, the builder commits what it has, records no `Jig-Review`, leaves the slice's `status` as it is, and
   ends by naming the open blockers.
8. A dropped blocker is named in the commit message with the reason, outside the trailer paragraph, so the owner can see it.
9. `fix` step 5 follows the same rule, by pointing to `review` rather than repeating it.
10. The plugin stays within 3,000 lines and 150 for each skill, and `jig check` behaves as before.

**Check:** the reviewer reads ACs 1 to 9 in the files; no test pins the wording. `v3/tests/test_size.py` and the existing check tests
cover AC 10.
