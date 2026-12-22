---
name: build
description: Implement a feature slice from its spec with tests first, then record it as done. Use when a spec slice is `ready` and the user says "build this", "implement slice", "start on the feature". Produces the code, tests, a `Jig-Spec:` trailer and the `done` flip that `jig check` verifies.
---

# Build a slice

A slice is proven only when `<jig> check --turn` prints `jig check: ok`. With a user present, they may take it
without that proof: see "Before you call work done" in the context.
`<jig>` is the jig command from the session context.
First run `<jig> tag task=implement item=<slice id>` (see "Tagging work" in the context).

## 1. Before you edit

- Pin the base if `<jig> base` shows `none`: `<jig> base HEAD`.
- An after-deploy check has nothing to build: tell the owner what to check and where, and
  leave it `ready`. Once they say it passed, record it from step 3 on.
- Read the slice and its `spec.md`. Take its acceptance criteria (ACs) as the contract.
- Leave `status` alone until the end; you flip it to `done` last.

## 2. Test first, per AC

For each AC, in order:

1. Write the test. Run it and see it fail for the right reason (an assertion about the
   missing behaviour, not an import error or a typo).
2. Write the least code that passes it. Run the whole suite.
3. Break the new code on purpose (revert a line, flip a condition). The test must go red.
   Restore it. A test that stays green proves nothing; tighten it.

Cover the edge cases the slice's ACs name, not only the happy path.

Do not weaken, delete or skip an existing test to get the work through. When an AC changes the
behaviour a test checks, change the test and say so in the commit message.

A test that both passes and fails on the same code is a bug. Do not rerun it until it passes,
and do not add a sleep or a retry. Find the cause, or tell the owner if it is not part of this work.

Feature tests are attested by you and the reviewer, not by a `Jig-Teeth` proof. Do not
write one for a feature.

## 3. Commit and review

1. Commit code, tests and documents. Put `Jig-Spec: <slice id>` in the commit message's trailer
   paragraph (last paragraph). Several slices: one commit each, or list ids separated by
   commas. When `.jig/projects` lists several projects, the id starts with the project's name, here and in
   `covers:`: `one/007-02`. `<jig> status` prints it.
2. If the user has not said whether they want a review now, ask as in "Before you call work done". If they go
   ahead without one, stop here: leave the slice `ready`, unless they say to mark it done.
   Otherwise run the `review` skill on the whole diff. Fix what it finds, commit, and review again
   until it says `pass`. Any change after a `pass`, to code or a document, makes that review stale.
3. When the review passes, change the slice's frontmatter to `status: done` and commit it on
   top, with its `Jig-Spec` trailer. Do not amend the reviewed commit: the review names its
   tree, and an amend leaves that tree on no commit, so CI cannot check it. A status-only
   change does not invalidate the review: the `status:` line, and
   the status cells a regenerated `docs/specs/README.md` board changes. Any other doc
   edit does.
4. Run `<jig> check --turn`. It must say ok.

## A slice with `repos:`

Its spec lives in a **workspace** repo and its code in the repos it names (spec 147).

- In each target repo: set `JIG_WORKSPACE` to the workspace checkout (or
  `git config jig.workspace <path>`), and commit the code with `Jig-Spec: <slice id>`. The
  slice must be on the workspace's default branch; fetch the workspace if the check says so.
- One review covers every repo (`review` skill). Merge the code repos first, in any order.
- The workspace flip goes last, after every code repo has merged. Its commit's `Jig-Review`
  names the flip commit's own tree: amend only the message to add it.

## What the check verifies

- Code changed, or a slice flipped to `done`, with no `Jig-Spec`/`Jig-Bug` trailer (or `Jig-Trivial`, for code only).
- Every slice flipped to `done` in this branch is named in a `Jig-Spec` trailer, and
  every `Jig-Spec` id is a real slice file.
- A `Jig-Review: pass` for the current tree that covers every slice you finished.

Slices already `done` on the base are not re-checked. `<jig> status` shows each open
slice's state and evidence without changing anything (`--all` adds the done ones).

## Rules

- If an AC turns out wrong or impossible, stop and tell the owner; do not quietly edit it.
- Do not mark a slice `done` to get past the hook.
- Do not skip the review on your own because the slice is small, and never label slice work `Jig-Trivial`.
