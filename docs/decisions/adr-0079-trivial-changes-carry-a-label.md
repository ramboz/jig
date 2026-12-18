---
status: Proposed
dependencies: [ADR-0076]
last_verified: 2026-12-17
---

# ADR-0079: v3 lets a trivial change through on a `Jig-Trivial` label

## Status

Proposed (2026-12-17). The owner asked for v2's bypass to be kept in v3; the mechanism
below is the implementer's and awaits acceptance.

## Context

v2 leaves trivial work alone. `jig:bug-fix` triage deletes the record of a trivial bug
("test, fix, commit"), `spec-workflow` says not to use it for quick one-off fixes, and the
entry gate only nudges ([ADR-0044](adr-0044-lifecycle-entry-gate.md)).

v3 lost that path without deciding to. Its check is a gate, not a nudge: any code change
with no `Jig-Bug` or `Jig-Spec` trailer blocks as `NO_SUBJECT`, in the Stop hook and in CI.
The session index said the rules hold "for any code change". An adopter's agent therefore
told its owner that a one-value visual tweak needs its own spec slice.
[ADR-0076](adr-0076-v3-architecture.md) lists what v3 drops; this is not on the list.

## Decision Options Considered

### Option A: a `Jig-Trivial: <why>` trailer on each trivial commit (recommended)

The choice is explicit, stays in git history, and reads the same in the hook and in CI. It
uses the trailer contract, v3's extension point (ADR-0076 section 7).

### Option B: make `NO_SUBJECT` a nudge, as in v2

Closest to v2, but forgotten spec or bug work would pass too. ADR-0076 section 1 kept the
block because it is what held a long `/goal` run on track.

### Option C: let small diffs through by size

Needs no label, but size is a poor proxy: a one-character change can alter a price, and a
mechanical rename can touch forty files. It would also pass forgotten work in silence.

### Option D: an environment variable or git setting

CI does not see it, so the required check would still fail. It leaves no trace.

## Recommended Decision

Option A. `jig check` passes a range with no teeth and no review when every commit that
changes code carries `Jig-Trivial:` with a reason, and it prints the reasons.

- **Per commit.** One label does not cover its neighbours, nor code merged from another
  branch, nor code it only moves. The block names the commits without one. A merge counts
  when it differs from git's own merge of its parents (`--remerge-diff`, git 2.35): a
  conflict resolved by hand, or a side dropped. An older git treats every merge of code so.
  A commit changes code by the rule the check applies to the whole range: a plugin's `.md`
  files count (spec 143); a commit's own version bump or changelog does not (spec 142), nor, in a turn
  on the branch that first installs jig, the files `adopt` adds.
- **Only for work with no subject.** If the branch's own commits carry a `Jig-Bug`, a
  `Jig-Spec` or a slice flipped to `done`, every rule holds as before, and a later trivial
  commit still makes the review stale. Otherwise the label would be a way around a failed
  review.
- **What landed is not this work.** The Stop hook's base is pinned at session start, so a
  pull, merge or rebase brings other people's commits into its range. For this decision only,
  commits already on the remote's default branch are left out, as they are when no base is
  pinned. A base from `JIG_BASE` or `jig base` is treated like a pin. A check given the PR's
  base ref (`--base-ref`, as the CI job runs it) looks at that branch instead.
- **A squash merge lands work too** (spec 144's rule, that jig does not dictate how people use
  git). The branch's commits up to one are left out, in CI too, when every code or slice file
  they touched is the same on the base as in that commit. That reads the base as it is now:
  work it has reverted is not landed, an undo of its work is not either, and if it has since
  changed the same files, merge it in first.
- **Who decides.** The agent, for a small and obvious edit. The owner's word settles it.
- **Unchanged.** The secret scan, the destructive-command and protected-file denies, and
  the block on uncommitted code.

## Consequences

- A typo, copy or spacing change costs one line in the commit message.
- The label is a claim nobody verifies: an agent can mislabel real work. The reason is in
  the history and in the CI log, and the PR's reviewer still sees the diff.
- Two hand-made resolutions equal git's own working copy and pass without a label: keeping a
  file the other side deleted, and keeping our side of a binary file.
- A tweak on a branch with reviewed work that has not landed needs a new review, or its own branch.
- Unproven work pushed straight to the default branch no longer blocks a later labelled
  commit in the Stop hook. Protecting that branch, not the hook, is what prevents such a push.
- CI runs the checker from the PR's base, so an adopter's `jig-check` accepts the label only
  once the repo's own copy of the plugin has been updated.
