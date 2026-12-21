---
status: ready
---

# Spec 154: fewer exceptions

## Why

jig grew exceptions because its Stop hook guessed in front of a user. Since specs 151 and 152 it asks a user and
enforces only where the facts are known, so most of them have nothing left to do. This is step 7 of
[ADR-0085](../../decisions/adr-0085-ask-when-attended-enforce-when-not.md)'s order of work. The owner asked for it
on 2026-12-19.

## What goes, and what stays

| Exception | Decision |
|---|---|
| Files the `adopt` skill installs need no trailer in `--turn` (issue 287) | Goes. The adoption commit carries `Jig-Trivial`, like other work the owner asks for and no test can prove |
| `JIG_REVIEW_IGNORE_PATHS` and `jig.reviewIgnorePath` | Goes. No repo we know sets it, and whoever the check judges can set it |
| A "deviation" section in a spec does not void a review | Goes. No v3 skill writes one |
| Code that came in by a merge, judged by the reviewed files and a count of commits | Replaced by one rule, below |
| `status:` lines and the board's status cells | Stay: every slice is marked done after its review |
| The base pin, and the counter of an unattended run's blocks | Stay, as the ADR says |
| Work that a squash landed, version bumps, code new to the branch | Stay: they are about landing and test proof, and CI uses them |

**The rule:** after a review, two things are free: a change to only the status word on a spec's `status:` line or in the board's status
cells, the file being otherwise the same byte for byte, and a merge of the base branch that git, asked to redo it, makes the same way with no conflict. Anything else the branch's
own commits change makes the review stale, code or document. Commits of the base branch are not the branch's own. This is
the ADR's "compared on the branch's own files".

Two finer versions failed review. The first matched the paths the branch touched with the paths that differ from the
reviewed tree, and a name missing from one list got through. The second left edits to documents free, and a merge can turn
a document into code. The owner chose this rule on 2026-12-19. The `build` skill already said it.

## Slices

| # | Slice |
|---|---|
| 01 | One rule for a stale review |
| 02 | The adoption exemption goes, and two notes from the review of spec 153 |

## Limits

- A clean merge can still change what the reviewed code does. Nobody is asked to look again: the ADR accepts that,
  and the tests run on the merged code.
- Editing a document after the review, even a README, needs a new review. Finish the documents first.
  A commit that records a review and adds a document the review did not see is stale too.
- Merging another branch that has not landed makes the review stale, also when it touches no reviewed file. Before,
  that passed.
- In a session, work that starts from a branch other than the default one needs `jig base <ref>` again after merging
  that branch, or the merge makes the review stale. So does a fork whose real repo is not `origin`
  (`jig base upstream/main`). CI knows the PR's base.
- In a repo that keeps v2's status board, two branches that mark neighbouring rows done conflict there, and any conflict
  makes the review stale. Undo your row in a commit, merge, then set it again: the review stays valid. The owner accepted
  this on 2026-12-20 rather than add an exception; v3 never writes that board.
- Git before 2.38 cannot redo a merge to compare it, so there every merge after the review makes it stale.
- A change undone in a later commit makes the review stale, unless the branch ends up exactly as reviewed with no
  merge in between. So does a merge of three or more branches.
- Code that is on the base branch counts as landed, also when it was pushed there unreviewed. It does not make a review stale.
  That holds for a commit the base later reverted too, until the branch merges the revert or lands.
- Git redoes a merge with the merge settings at hand. A custom merge driver set up in one clone can put a change in a merge,
  and only a check in another clone, such as CI, sees it; if it resolved a conflict, CI calls the review stale. What
  `merge=union` in `.gitattributes` joins counts as no conflict.
- Whoever copies a `Jig-Review` line to a later commit claims a review of it. Nothing here can tell.
