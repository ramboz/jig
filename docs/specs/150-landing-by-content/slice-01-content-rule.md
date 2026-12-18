---
status: IN_PROGRESS
---

## Slice 150-01 — `landed.py` judges landing by content through PR head refs

**Goal:** a squash merge with any commit message counts as landed when the slice's work is on
the code repo's default branch.

**Acceptance Criteria:**

1. An entry is landed when its clone's default branch (`origin/HEAD`, else `HEAD`) has a commit
   whose closing trailers name the slice in `Jig-Spec`, as today.
2. Otherwise it is landed when some other ref in the clone (`refs/remotes/*`, `refs/pull/*`,
   `refs/merge-requests/*`) has, on its first-parent line since its fork from the default
   branch, a commit whose closing trailers name the slice, and every file that line added or
   changed appears on the default branch, in a commit since that fork, with the blob id the ref
   has for it. A later change to the file on the default branch does not undo it.
3. A ref that is not merged, or merged only in part, does not land the slice. The exit-1 line
   says which files of which ref are missing (at most five, then a count).
4. Exit codes, the `landed` lines and the refusal of bad entries are unchanged. The tool reads
   local clones only, never fetches, and imports no plugin code.
5. Tests build a code repo and a workspace in a temp dir and cover: a squash whose message has
   no trailers (landed), a merge commit and a rebase merge (landed by rule 1), a PR head with one
   file not on the default branch (not landed), an unmerged PR head (not landed), a file changed
   again on the default branch after the squash (still landed), and a deleted source branch
   with its `refs/pull/<n>/head` kept (landed).
