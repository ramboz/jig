# B-side-branch-flip

**Status:** fixed.
**Confirmed on:** `v3.0.0-beta.16` and `v3-poc` at `80f56a09`.
**Test:** `v3/tests/test_side_branch_flips.py`.

## The bug

`jig check` looked for slices set to `done` only on the branch's first-parent line. A slice that was set to `done` on a side branch, and
came in with a merge commit, passed with "nothing to check", in `--turn` and in `--pr --strict`. So did a slice file whose name gives no
id, if a side branch renamed it, and a flip in one of the branches of a merge of three.

The other way round, a slice finished on `main` was asked for again when this branch had renamed its file or folder meanwhile
(new with B-slice-names).

## The fix

- The check reads every commit of the branch: all that is since the base and not on the base branch, as `gitx.own_commits` has it for a
  reviewed tree (spec 154). The branch's first-parent line is read as before, also where it is on `main` already.
- In a merge, a slice that one parent has as `done` under another file name with the same id is not a new flip, if the merge drops that file.
  If both files are there afterwards, the second one is another slice and needs proof.
- The message says when a slice came in with a merged branch, and what to do.

Proof counts where it counted before: `Jig-Spec` and `Jig-Review` on the branch's own line of commits, not on the side branch. The review has to
cover the merged code in any case.

## What changes for a user

- A slice finished on a side branch needs its `Jig-Spec` trailer and a review on a commit made after the merge.
- The base branch is the PR's, or for `--turn` origin's default branch. After merging another branch that the work started from, such as an
  integration branch, a fork's `upstream/main`, or a local `main` newer than `origin/main`, `--turn` asks for the slices that were finished
  there. `jig base <that branch>` leaves them out. CI compares with the PR's own base and does not ask.
- After a squash landing of a branch that had such a slice, more work on that branch is refused: `--pr` says `SLICE_ALREADY_DONE`, and `--turn`
  asks for a new review. Start a fresh branch, as for any other work.
- A slice set to `done` on a side branch and undone later still needs proof, as one set to `done` and undone on the branch itself does.
- Where HEAD is GitHub's merge of the PR (`refs/pull/<n>/merge`), `jig check` cannot read the PR's trailers. Check out the PR's head, as jig's workflows do.
