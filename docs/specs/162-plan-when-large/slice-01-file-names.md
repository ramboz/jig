---
status: done
tests: acceptance/test_162_01.py
---

# 162-01: Fix: the list of decisions doesn't say what the files are called

The start of a session lists `0014 The log is append-only` below "The files are in `docs/decisions/`." The file is `adr-0014-append-only.md`, so an agent that looks for `docs/decisions/0014*` finds nothing.

## Acceptance Criteria

1. If the name of a listed decision's file has a number, the line above the list ends with an example, the newest one: ``The files are in `docs/decisions/`, named like `adr-0014-*.md`.`` The example has the name up to and including the number and the character after it, as the file has it, then `*.md`. If only `.md` comes after the number, as in `0007.md` or `adr-0007.md`, the example is the whole name.
2. If the listed files have several forms, there is one example of each, the newest of its form, in the order of their numbers, and with the same number in that of the examples' letters: ``named like `0007-*.md` and `ADR-0014_*.md` ``. With three: `` `0007-*.md`, `0009_*.md` and `adr-0014-*.md` ``. A form is what stands before the number and the character after it. How many digits the number has doesn't count.
3. All decisions in force count, also those that are left out for length, and no others. If there is none, or none has a number in its file's name, the line is as today: ``The files are in `docs/decisions/`.``
4. With several projects in view, the examples come after the folders, from all of them together: ``The files are in `tracks/one/decisions/`, `tracks/two/decisions/`, named like `adr-0014-*.md`.``
5. The lines of the list, the lines on proposed and unreadable ones, and all other text stay as they are. The whole stays within 9,000 characters: older decisions are left out for the longer line, as for the rest.

New unit tests go in a new file, `v3/tests/test_lean_file_names.py`. The session start reads its text through `LeanRepo.text()` there.

## Notes

- Built in a session with the owner, together with the plan, and not by hopper.
- Reviewed by a fresh agent, which found nothing wrong in the code. It compared the old hook with the new one on 150 made-up projects.
- Not tried with a model: whether agents now find the files at the first try is seen in the trial of 162-02.
