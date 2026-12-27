---
status: done
tests: acceptance/test_161_02.py
---

# 161-02: Slices with an unknown status are named

The session start lists the slices that are `ready`, and says nothing about one whose status it doesn't know. `jig status` shows such a status among the others, without a word that it counts for nothing. Both get one line more, worded the same:

```
2 slices have a status that jig doesn't know: 001-01 ready_for_implementation, 001-02 in_progress. `jig lint` says more.
```

## Acceptance Criteria

1. If a slice in view has another status than `draft`, `ready` or `done`, this line is the last one below "Slices ready to build", after the ready slices or the word `None.`, which stays. It also comes after
   the line `2 more are ready: …`, if that is there. The slices stand in the order in which `jig status --all` has them, each with its
   id and its status in small letters. For one it is `1 slice has a status that jig doesn't know: 001-01 in_progress. …`
2. A slice without a readable status counts too, and is named as `001-01 (none)`. That is one with no `status:` line, with nothing behind it, with no block between `---` at the top, or with one that never ends.
3. The three known ones count in any case: with `DRAFT`, `Ready` and `DONE` there is no such line, and everything is as today.
4. At most ten slices are named: with 10 the line has all of them, with 11 it goes on `, and 1 more`, and with 15 `, and 5 more`, right before the `.`. Of a status, at most 40 characters are shown: one of 40 whole, and of one of 41 the first 40
   and then `…`. The text of the session start stays within its 9,000 characters: older decisions are left out for the line, as for the rest.
5. `jig status`, with and without `--all`, prints the same line at its very end, also after `1 done slice hidden; jig status --all`. Its exit code stays 0. `jig status --json` is as today.
6. With several projects in `.jig/projects`, the ids carry the project's name, as they do elsewhere: `one/007-02 in_progress, two/007-02 deferred`. Only the projects in view count: in a session
   that starts in `tracks/one`, the folder of the first, and for `jig status` there, it is `1 slice has a status that jig doesn't know: one/007-02 in_progress. …`
7. A slice file whose name gives no id is named by its file, as in the list of ready slices: `slice-final.md (none)`.

New unit tests go in a new file, `v3/tests/test_lean_unknown_status.py`.

## Notes

- The line is made by `unknown_statuses` in `v3/lean/jig/files.py`. `STATUSES` moved there from `lint.py`, so the three words stand in one place.
- A status that reads `?` or `not readable` shows as `(none)`, which the spec leaves free.
