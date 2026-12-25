---
status: draft
---

# 160-03: `status` and `lint` know the acceptance tests

## Acceptance Criteria

1. `jig status --json` stays at version 1 with every key it has today, and each slice gains `tests`: a list, empty without a `tests:` line.
   hopper and gauge as they are now still read it.
2. `jig lint` refuses a `tests:` entry that names no file, is an absolute path, leaves the repo with `..`, or is given twice.
3. A `ready` slice without `tests:` is noted, and `jig lint` still exits 0: slices written before this have none.
   A `draft` or `done` slice without it gets no note.
4. `tests: acceptance/test_004_01.py` and `tests: [acceptance/test_004_01.py]` mean the same.
5. The rules `jig lint` has today still hold: status, numbered criteria, numbers used twice, slice names, `release:` and `repos:`.
6. Two slices may name the same file.
