---
status: DONE
release: jig-v3
---

# Spec 150: a code repo's landing is judged by content, not by the merged commit's trailers

> **Drafted at the owner's request (2026-12-18): "yes, do it"**, after they objected to relying
> on trailers in the merged commit: "we also have to assume that not every developer will
> remember to add the trails in the commits and PR descriptions". Approved to build on
> 2026-12-18: "Approve and build 150". The number is provisional and local (148 and 149 are
> used on another branch). The decision is
> [ADR-0084](../../decisions/adr-0084-landing-judged-by-content.md) (Accepted).

## Why

`v3/tools/landed.py` (spec 147-04) decides that a code repo has landed a slice by finding a
commit on its default branch whose closing trailers name the slice. A squash merge that takes
the PR description as its message (ramboz/jig's own `PR_BODY` setting) drops those trailers,
so the workspace flip would be refused for code that did merge. The plugin itself already reads
trailers only from the branch's own commits, before merge, and refuses work without them; this
spec brings the one post-merge reader in line.

## Rule (ADR-0084 option A)

A code repo has landed slice `S` when either:

1. a commit on its default branch carries `Jig-Spec: S` in its closing trailers (a merge commit,
   a rebase merge, or a squash that kept the commit messages: today's rule), or
2. some other ref in the clone (a PR head the caller fetched, such as `refs/pull/<n>/head`)
   has a commit naming `S` in `Jig-Spec`, and every file the commits on that ref since its fork
   from the default branch added or changed is on the default branch, since that fork, in the
   version the ref gives it, compared by blob id (spec 144's rule). A later change to that file
   on the default branch does not undo it.

The tool still reads local clones only and never fetches; the example CI job fetches the PR
heads.

Not proposed (see ADR-0084): a `Jig-Landed` trailer on the flip, a host API call, or requiring
trailers in PR descriptions or a particular squash setting.

## Scope

| # | Slice | Where | Plugin lines |
|---|---|---|---|
| 01 | `landed.py` judges landing by content through PR head refs | `v3/tools/landed.py`, `v3/tests/test_landed.py` | 0 |
| 02 | The example job fetches PR heads; docs say any squash setting works | `v3/ci/jig-landed.yml`, `v3/README.md`, `v3/ci/README.md` | 0 |

No plugin change: the plugin already reads trailers only before merge.

## Clarifications

Answered when the owner approved the build (2026-12-18), taking the draft's proposals:

1. ADR-0084 is Accepted. The one-line amendment to ADR-0080 is still open: amending an accepted
   record needs its own explicit approval (spec 102).
2. Deleted files: a file the ref deletes counts when the default branch lacks it at its tip.
3. `v3/ci/README.md` item 4 stays, as advice for people reading history, not a requirement.

## Deviation log

- **Two files outside 150-02's list** were changed so the docs agree with ADR-0084: the comment
  in `v3/ci/jig-check.yml` and item 4 of `v3/plugin/skills/adopt/SKILL.md` (2 lines out, 2 in;
  no plugin code). Both said the squash must keep `COMMIT_MESSAGES`.
- **Net diff:** rule 2 compares the ref's net change since its fork (`git diff fork ref`), not
  each commit's: a file the branch added and then removed is not required.
- **Any remote branch counts, not only PR heads:** `refs/remotes/*` is in AC 2; ADR-0084 names
  PR heads as the usual case.
- **Known limits, accepted by AC 2:** a squash that is later reverted still reads as landed
  ("a later change does not undo it"). One fully merged ref naming a slice lands it even when
  a second PR for it is open, the same one-commit granularity as rule 1.
- **Review fixes:** merges on the default branch are read with `--diff-merges=separate`, so a
  blob that only a merge's result has (a conflict resolution) counts; a deleted file is checked
  against the tip's own listing, so a non-UTF-8 name is never counted as gone, and a failed
  listing reads as not landed; only refs naming a slice the PR flips are diffed, so the cost
  is not spent diffing every merged PR head (each ref still costs a `merge-base` and a `log`); the CI clone stops on failure before any fetch; the
  blobless test points the clone's origin at a missing path, so a lazy fetch fails even as root.
- **Refs from people who cannot merge** (third review): rule 2 reads every PR head, including
  fork PRs and PRs closed unmerged. Such a ref lands a slice if all the files it changed already
  have its versions on the default branch, for example a PR that copies main's latest version
  of one file and says `Jig-Spec: S` while S's real PR is still open. ADR-0084's assumption that
  `jig-check` proved the head does not hold for those. The tool checks merge order, not trust,
  and the flip PR is still reviewed; closing this would need the host's API (option C,
  rejected). Left for the owner.
- **ADR-0080 amended** on 2026-12-19 with the owner's approval ("Amend ADR-0080"), closing
  Clarification 1's open point.
- **"On the default branch" includes merged side branches** (fourth review): `seen` covers every
  commit since the fork, not only the first-parent line, so a blob that existed only in a side
  branch's intermediate commit, later merged, counts. It needs an identical blob; this matches
  AC 2's "in a commit since that fork" and rule 1's granularity.
- **Fails closed on a stale squash:** a PR squashed while behind the default branch, where the
  default branch had also changed one of its files, reads as not landed. "Require branches to
  be up to date before merging" (v3/ci/README.md item 3) avoids it.

## Amendments

> Per [ADR-0010](../../decisions/adr-0010-amendment-scope-records-vs-live-prose.md): this spec
> is DONE, so later corrections are recorded here; the sections above are kept as built.

- 2026-12-19, approved by the owner ("Fix the two follow-ups in spec 150 and ADR-0084"):
  Clarification 1's open point is closed. ADR-0080 was amended on 2026-12-19 to point to
  ADR-0084, with the owner's approval ("Amend ADR-0080").
- 2026-12-19, same approval: ADR-0084's assumption that `jig-check` proved the PR head is now
  qualified in its own Amendments section. It holds only for heads that passed that check
  before merging, not for PRs from forks or PRs closed without merging (see the deviation log's
  "Refs from people who cannot merge").

- 2026-12-19, approved by the owner ("delete the three merged branches, and fix the numbers"): the number is final. Specs 148 and 149
  are on the `main`-based branch `ccr-8cc8a4fd-rgnriz`, not on `v3-poc`, and no other branch
  uses 150.

## What it means for hopper

hopper runs `landed.py` before opening the workspace flip PR. Its code-repo clones must hold
the PR heads (`git fetch origin '+refs/pull/*/head:refs/pull/*/head'`), or squash-merged work
reads as not landed.
