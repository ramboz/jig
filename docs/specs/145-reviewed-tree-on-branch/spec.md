---
status: IN_PROGRESS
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
