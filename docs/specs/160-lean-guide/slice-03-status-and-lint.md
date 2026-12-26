---
status: done
---

# 160-03: `status` and `lint` know the acceptance tests

The `jig` command of the new plugin, with only these two parts.

## Acceptance Criteria

1. `jig status --json` stays at version 1 with every key it has today, and each slice gains `tests`: a list, empty without a `tests:` line.
   hopper and gauge as they are now still read it. There are no trailers any more, so `spec_trailer` is always `false` and `review` `null`.
2. `jig lint` refuses a `tests:` entry that names no file, is an absolute path, leaves the repo with `..`, or is given twice.
3. A `ready` slice without `tests:` is noted, and `jig lint` still exits 0: slices written before this have none.
   A `draft` or `done` slice without it gets no note.
4. `tests: acceptance/test_004_01.py` and `tests: [acceptance/test_004_01.py]` mean the same.
5. The rules `jig lint` has today still hold: status, numbered criteria, numbers used twice, slice names, `release:` and `repos:`.
6. Two slices may name the same file.
7. The name keeps its letter case: `tests: acceptance/MoneyTest.java` means that file, though jig reads other values in lower case today.

## Notes

- `tests:` with nothing after it, `[]`, or a list on lines of its own is refused: it would otherwise read as no tests. Without them,
  leave the line out.
- Names count from the repo's top, wherever `jig` runs. A link that leads out of the repo is refused, and so is a name whose letter case
  differs from the file's, which a Mac would find and CI would not.
- `jig status` without `--json` hides the done slices and counts them, as there is no trailer to show beside them.
- The tests compare `status` and `lint` with the old plugin's own output. Those go when slice 04 removes it.
