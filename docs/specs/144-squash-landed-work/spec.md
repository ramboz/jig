---
status: DONE
release: jig-v3
---

# Spec 144: work that already landed does not block a branch that keeps going

> **Decided by the owner on 2026-12-18**, in this session: "we need to fix this in jig itself.
> we cannot be opinionated about how devs use git and block/enforce specific branch patterns".
> This reverses part of closed slice 133-06 AC 5, which blocks "a branch continued after its
> own squash-merge" and an "Update branch" merge of the base; 133-06's text is not edited.
> Status stays `DRAFT` until done, as for specs 137-143. The number is provisional and local.

## Why

PR #289 (`claude/v3-factory-gaps` → `v3-poc`) was squash-merged while the branch kept going
(spec 142-01 and its fixes). Continuing on the same branch, with or without merging `v3-poc`
back in, `jig check --pr` blocks with `SLICE_ALREADY_DONE` for 141-02, a slice this branch
built and that landed through the squash. The only ways out are a fresh branch or a
force-push: jig dictating the developer's git workflow.

`SLICE_ALREADY_DONE` (133-06) exists to stop a branch from re-doing a slice someone else
finished. That must hold. What changes is how jig tells "someone else finished it" from "my
own work already landed".

## Rule

A slice the branch flips to `done` has **landed** when the base (the tip in `--pr`; in
`--turn`, the merge-base, `origin/HEAD`, `origin/main`, `origin/master`, `main` or `master`,
skipping any ref that already contains HEAD) has it `done`, and every code file the flip
commit touched was, in some non-merge commit on the base's first-parent history since the
fork, in a version this branch's own non-merge commits had from that commit on (same blob). A
deletion, or the file's pre-flip version, is no proof. A squash of the branch puts the branch's then-current files on the base, even when later commits
on the branch changed what the flip commit wrote; someone else's flip of the same slice does
not carry this branch's file versions. Files are compared by content id, never decoded. A flip
commit that changes no code file never counts as landed (nothing to tell the two apart).

A landed slice:
- does not block as `SLICE_ALREADY_DONE`;
- does not need to be covered by the newest `Jig-Review` (it was reviewed when it landed);
- still counts as a subject for the range (its `Jig-Spec` names a real slice).

Everything else is unchanged: a flip of a slice done on the base without this branch's code
still blocks, any new code still needs a subject and a fresh review of HEAD's tree.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | Landed flips neither block nor need re-review | `v3/plugin/jig/check.py`, `spec.py` |

## Not in scope

- A bypass for deliberately redoing a slice (133-06 limit 4 stands).
- Detecting landed work whose files the base changed again after the squash, or merged with
  other changes (then it blocks as before: the safe direction).

## Deviation log

- Supersedes closed slice 133-06 AC 5 for a branch's own squash-landed work, by the owner's
  decision quoted above; 133-06's record is not edited. Its duplicate protection stands (its
  tests are kept; the one named "continued after its own squash-merge" is renamed to what it
  pins: a status-only landing by someone else still blocks).
- The first rule (every line the flip commit added is on the base) failed on this branch:
  later slices rewrote lines an earlier flip had added. Replaced by blob versions.
- Review of 144-01 found two holes, fixed with tests: a file the branch later deleted or
  renamed matched a base that never had it, and a reverted file matched the base's original;
  and in `--turn` a ref containing HEAD (a fast-forwarded local `main`) counted as the base.
  Merge commits' versions no longer count as the branch's.
- Review nits left open: when a slice is flipped twice in the range, the oldest flip commit is
  the one checked.
- Second review (pass) nits left open, each needing contrived history or a hand-moved ref:
  in `--turn`, a ref that holds the flip commit but not HEAD (a pinned base plus a local `main`
  moved partway along the branch) still counts as a base, so that slice drops out of review
  coverage (the fresh-tree review still holds); only the pre-flip version is subtracted, not
  the fork's, so a full revert after a pre-flip edit can match someone else's base; a flip
  commit whose only code change is a version bump counts as code here, though spec 142 treats
  it as routine elsewhere; when new work names only a landed slice, the review's `covers:` is
  not checked (its tree still is); a flip commit that deletes a code file can never land, so
  it blocks (safe direction, a usability gap).
- `--turn` looks for the squash only on the merge-base and the usual default-branch refs. When
  the PR base is another branch (this repo's `v3-poc`) and the worktree's pin predates the
  squash, `--turn` and the Stop hook still ask the newest review to cover the landed slices
  until the pin moves (`jig base origin/v3-poc`). `--pr` (CI) passes, since it reads the PR base.
- Coordinating-session review (2026-12-18) after PR #290 landed on `v3-poc`: proving "landed"
  from the base's tip alone broke as soon as the base changed a landed file again (the normal
  case in a busy repo; #290 rewrote `hook.py`). The proof now searches the base's first-parent
  history since the fork for a commit that held one of this branch's versions (the squash
  commit). This is a finding on an open spec, not an amendment of a closed record. New tests:
  the base changing the file after the squash, someone else's redo with its own code, a
  deletion on both sides, and the base restoring the pre-flip version.
- Branch review (2026-12-18) nits: the "Not in scope" line about landed files the base changed
  again is superseded by the history search above (AC 9 now passes that case). AC 7's cap is
  ADR-0078's 2,200 since spec 143. Still open: a base that squash-landed this branch, reverted it
  and then had someone else redo and flip the slice reads as landed; a branch commit that
  restores the base's version of every file the flip touched can too (the fresh-tree review
  still holds in both); an all-zero id now marks a deletion in SHA-1 and SHA-256 repos alike.
- From a subfolder, `landed()` failed closed (its `git log` pathspec was folder-relative); it
  now reads from the repo root (`:/`), with a test.
