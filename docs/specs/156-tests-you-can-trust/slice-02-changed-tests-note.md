---
status: done
---

## Slice 156-02 — `jig check` names existing tests that lost lines

**Goal:** whoever reviews or merges the work sees which existing tests to look at, without opening every file.

A **test file** is what teeth already takes for one (`teeth.TEST_FILE_RE`), so fixtures in a test folder count. It is
**existing** when the base has it, and it **lost lines** when it was deleted or the diff from the base to HEAD removes a line from
it. Rewording a line removes one. A test file moved to a path that is not a test file has lost them all.
Git counts no lines in a file it treats as binary, so there any change to its content counts. A last line without a line end counts as removed
when a line is added after it.

**Acceptance Criteria:**

1. `jig check --turn` and `jig check --pr` print one note on stderr that names each existing test file that lost lines, and marks
   the deleted ones. A moved one is named by its old path with the new one beside it, since git only guesses that a file moved.
2. No note appears when the branch only adds test files, only adds lines to existing ones, or only moves one to another
   test path without editing it.
3. The note changes neither the result nor the exit code, with or without `--strict`. stdout, `--json` output included, stays
   the same.
4. Work labelled `Jig-Trivial` gets the note too.
5. The note appears beside gaps and beside any refusal but a missing base, without which there is nothing to compare. Under `--strict`,
   which stops at the first gap, it is printed before that stop.
6. Changes that came in by merging the base branch are not named, also when the base is a commit of this branch (`jig base HEAD`
   before a second slice). The base branch is the PR's; without a PR it is the default branch, as for a stale review (154-01 AC 3), so
   after merging another one, run `jig base <ref>` again. With the base on this branch, a test whose merge had a conflict may be
   named, and git before 2.38, which cannot redo a merge, names the merged changes too.
   Work committed on the default branch itself is no longer named once it is pushed there.
7. With more than 10 such files it names the first 10 and says how many more there are.
8. On GitHub Actions, `jig check --pr` says in the job summary how many existing test files lost lines and that the job log names them,
   also when there is no gap. The summary holds fixed words and the number only: a PR chooses its file names, so they stay in the log, escaped as
   other notes are.
9. The Stop hook's output does not change.
10. `v3/README.md` describes the note, and that a test weakened only by added lines is not named.
