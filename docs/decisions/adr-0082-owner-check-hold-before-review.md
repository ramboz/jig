---
status: Proposed
dependencies: [ADR-0076]
last_verified: 2026-12-17
---

# ADR-0082: v3 lets the owner try the work before its review, with a `Jig-Hold` trailer

## Status

Proposed (2026-12-17). The owner chose the trailer and asked for it to be built; this record
awaits their acceptance.

## Context

GitHub issue 288 (`ramboz/jig`) reports a slice that was built test-first and committed with
`Jig-Spec`. The owner wanted to try it before any review. v3 has no step for that: the `build`
skill goes from commit to review, and the Stop hook blocks with `REVIEW_MISSING` after every
change until a review is recorded. The way out was to disable the plugin, which also turns off
the secret and force-push guards.

v2 had an owner-review pass ([ADR-0069](adr-0069-owner-review-human-attested-evidence.md)).
[ADR-0076](adr-0076-v3-architecture.md) replaced it with a GitHub review under CODEOWNERS. That
review comes at the pull request, after the agent's review, so it does not give this order.

Issue 287 covers a separate part of the report, the hook repeating a block on turns that change
nothing. That fix alone still leaves one block for each tweak the owner asks for.

## Decision Options Considered

### Option A: a `Jig-Hold: owner-check` trailer (recommended)

It uses the trailer contract, v3's extension point (ADR-0076 section 7). It works for slices and
bug fixes, survives a new session or another checkout, and stays in history.

### Option B: a new slice status, such as `checking`

Easy to see on a status board, but bug fixes have no slice file, and `jig lint`, the adopt
mapping and the board would all have to learn a fourth status.

### Option C: never ask for a review until a slice is marked `done`

Needs nothing from the owner. But the `build` skill marks `done` last, so an agent that skipped
the review would hear about it only in CI, or never in a repo without the CI job.

### Option D: a `jig hold` command with local state

The state would live in one checkout, so it would be lost in a new clone or worktree.

## Recommended Decision

Option A. In `jig check --turn` and the Stop hook, work on hold needs no review.

- **What it holds.** The slices and bugs named by the branch's own (first-parent) commits, up to
  and including the newest one that carries the trailer. Later work on something else is not held:
  a forgotten hold must not waive every review after it.
- **Which commits are held work.** A commit whose named ids are all held. Tweaks therefore name
  their slice. A tweak to a bug fix is amended into the fix's commit: each `Jig-Bug` commit needs its
  own proof (spec 146). Code in a commit that names nothing needs a review as before: jig cannot tell
  whose work it is. That includes a `Jig-Trivial` commit, which [ADR-0079](adr-0079-trivial-changes-carry-a-label.md)
  has reviewed with the work beside it. A merge counts as what it changed on this branch, under the same rule.
- **Which commits need no review either way.** Those that change nothing jig wants reviewed: docs, a
  changelog, a version bump, the files that adopt jig, paths in `jig.reviewIgnorePath`. Such a commit
  may name a slice. Also commits already on a default branch (after a rebase onto it), a merge
  that only brings one in, and a slice a squash already landed there: that work was reviewed there.
  The default branches are `origin`'s HEAD, `main` and `master`; the local ones count only when
  `origin` has none.
- **What ends it.** A review recorded at or after the newest hold, pass or fail, for the ids it
  covers; a review jig cannot read ends all of it. A hold recorded after a review holds that work
  again, so the owner can try a reviewed change.
- **What it does not cover.** A slice marked `done` needs a passing review that is current for
  everything except held work, so slice 1 can stay finished while the owner tries slice 2. Held
  work that changes code the reviewed, not-held work changed, or a reviewed slice's own file, makes
  the review stale, whatever commits follow it; moving or deleting the file counts. The spec's
  `spec.md` is not covered. A slice set back to `ready` can be held again.
  A slice already `done` on the base or a default branch is reworked, and held, as `done`: CI refuses a
  second flip.
  Teeth, the subject trailer, uncommitted code and secrets are checked as before.
- **What a block says.** A missing or stale review names a way to wait for the owner only after a dry
  run of that way passes, so following it clears the block.
- **CI ignores it.** `jig check --pr` needs a review of the whole change, as before.
- **Who starts it.** The owner's word. The agent writes the trailer but never decides it.

## Consequences

- The order build, owner check, review, done works without turning any guard off.
- An agent can write the trailer unasked and skip the review locally. ADR-0076 accepts the same
  of the Stop hook's own counter: in-session checks are soft, and CI is the boundary.
- In a repo without the CI job nothing forces the later review. `jig status` lists held slices;
  held bug fixes have no slice, so they are not listed.
- An edit made inside a merge of the default branch is not seen in the session, as before this
  record; CI's review of the whole change covers it.
- Amending or squashing new work into a commit that carries the hold puts that work on hold too.
- ADR-0076's line on owner review stands: the GitHub review stays the one that is enforced.
