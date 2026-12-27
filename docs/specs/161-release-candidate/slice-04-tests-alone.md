---
status: done
tests: acceptance/test_161_04.py
---

# 161-04: The lean tests stand without the beta

`v3/tests/test_lean_status_lint.py` runs the beta's `jig` twice and compares: for `jig status --json` on odd files, and for each finding of `jig lint`. When `v3/plugin/` goes, these tests fail. This slice writes down what they
expect. Only tests change: nothing in `v3/lean/`.

## Acceptance Criteria

1. In a copy of the repo without `v3/plugin/`, `v3/ci/` and `v3/tools/`, all of `v3/tests/test_lean_*.py` pass. There are 63 tests today, and one goes (criterion 3). The acceptance test
   leaves out the one that measures 2 seconds, `test_ac8_300_decisions_and_300_slices_in_under_2_seconds`, as a busy computer can't keep to that, and wants at least 61. That test stays as it is: the check `unit` still runs it.
2. What was compared with the beta is now compared with the expected text itself, whole and to the letter:
   - Each of these findings of `jig lint` has a test of its own, in the cases that are there today: `LINT_FRONTMATTER`, `LINT_STATUS`, `LINT_NO_ACS`, `LINT_DUP_NUMBER`, `LINT_SLICE_NAME`, `LINT_NO_SLICES`, `LINT_RELEASE`, `LINT_REPOS`, `LINT_MISSING` and `LINT_PROJECTS`. The last two
     share a test today. For example: `nowhere: LINT_MISSING: path does not exist`.
   - `jig status --json` on the odd files of `test_ac1_the_same_as_the_old_plugin_but_for_tests`, for the same three lists of projects and four folders.

   So if `jig` words all findings differently and gives another status for the file without one, at least 11 tests of `test_lean_status_lint.py` fail, those of the class `Reader`
   not counted.
3. `test_ac12_the_old_plugin_is_unchanged` in `v3/tests/test_lean_plugin.py` is gone, with what only it uses. It looks into git's history for the beta's folder.

The expected texts are what `jig` prints today. `v3/tests/support.py` stays, as the beta's tests use it too: it names the path of the beta, and that does no harm.

## Notes

- The lint tests compare all that `jig lint` prints, the note on a slice without tests too. So a change to the words of that note fails them as well.
- The test of `LINT_MISSING` and `LINT_PROJECTS` is now two, so there are again as many as the slice counted, but for the slices built since.
