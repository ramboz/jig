---
status: DONE
release: jig-v3
---

# Spec 145: the reviewed tree must be on the branch

> Found by the factory coordination session on PR #293 (2026-12-18). Status stays `DRAFT` until
> done, as for specs 137-144. The number is provisional and local.

## Why

The `build` skill says: when the review passes, set `status: done` and amend the commit. The
amend replaces the reviewed commit, so the tree the `Jig-Review` trailer names is left only in
the local object store. `jig check` there can still diff it (a status-only change is allowed)
and passes; a fresh clone or CI does not have the object and fails closed with a bare
`REVIEW_STALE`. PR #293 hit exactly that.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | A review counts only if its tree is HEAD's or a commit's on the branch; the build skill commits the flip on top | `v3/plugin/jig/check.py`, `v3/plugin/skills/build/SKILL.md` |

## Deviation log

- Review (pass) nits left open: the review skill says a later `status:` flip is allowed but not
  that it must be committed on top (the build skill says so); the message's advice ("commit the
  flip on top") misses a tree lost to a local rebase or squash, which its closing clause covers;
  `_review_stale` no longer needs its own "no reviewed commit" branch; CI now also blocks a review
  that names a tree reachable only through a merge's second parent (trailers were never read
  there); the new test class sits after `unittest.main()` in `test_feature.py` (discovery finds it).
