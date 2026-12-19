---
status: ready
---

## Slice 153-01 — Every v3 test runs on each PR, and gives the same result on any machine

**Goal:** a PR that breaks a v3 test is red, and a red v3 test always means something.

**Acceptance Criteria:**

1. A GitHub job runs every `v3/tests/test_*.py` on each PR, on Python 3.9 (the floor) and 3.12. A new test file is
   picked up without editing the job.
2. The job fails when any test file fails, and when it finds no test file.
3. The tests do not read the developer's own git configuration: no global hook, ignore file or identity reaches a
   test repo.
4. The two tests that need a file name which is not UTF-8 are skipped on macOS, whose file systems refuse one, and
   only there.
5. `v3/README.md` and the note in slice 137-02 no longer say that CI does not run the v3 tests.

**Check:** `python3 -m unittest discover -s v3/tests -q` passes on macOS and on Linux.
