---
name: fix
description: Fix a reported bug with proof. Use when the user says "fix this bug", "this is broken", "regressed", "why is this failing" and wants a fix. Not for a trivial one (a typo, an obvious one-liner): commit that with `Jig-Trivial: <why>`. Produces a test that fails before the fix, a review by someone other than you, and commit trailers a hook and CI verify.
---

# Fix a reported bug

A fix is proven only when `jig check --turn` prints `jig check: ok`. The CI job runs the same check: it
fails on a secret, a false claim or a missing base, and shows any other gap as a warning, or fails on those too
with `--strict`. With a user present, they may take it without a review: see "Before you call work done"
in the context. A silent stop hook is not proof.

`<jig>` below is the jig command given in the session context ("`<jig>` is ..."). It is
a path to this plugin's `bin/jig`, run with `python3`. Once the bug has its id, run
`<jig> tag task=debug item=<bug id>` (see "Tagging work" in the context).

## 1. Pin the base and understand the report

- Run `git fetch` (skip it when there is no remote; then use the local default branch
  wherever `origin/<default>` appears below). If you are on the default branch, or the
  report names merged behaviour, create the fix branch from `origin/<default>`
  (commit or stash loose work first, then `git switch -c <branch> origin/<default>`) so the merge-base is the tip and an
  already-fixed bug shows as `TEETH_VACUOUS`. Then run `<jig> base origin/<default>`,
  which replaces any earlier pin for this worktree. Otherwise stay on the current
  branch, which may hold the unmerged bug; if `<jig> base` shows `none` and `JIG_BASE`
  is unset, run `<jig> base HEAD` before you change anything.
- If the symptom does not reproduce, say "already fixed" only when
  `git log origin/<default>` shows a commit touching the faulty code. Otherwise say it
  does not reproduce and ask.
- Read the report. Find the code it points at. Form two or three possible causes and
  check them against the code before you pick one. Name the bug for the trailers: the
  tracker key if the report has one (`SITES-1234`), else a short `B-slugified-title`.

## 2. Red first

- Write the smallest test that fails *because of the bug* (an assertion about the wrong
  behaviour, not an import error and not a typo). Run it and see it fail. The red on
  the base must be the bug's symptom, not an error in the test.
- Add tests for the edge cases the report names, not only the reproduction.
- Keep one command that runs just that test (`python3 -m pytest tests/test_x.py::test_y`) for `jig teeth`.
  It runs from the repo root, here and in CI, whatever folder you are in: name its files from there.

## 3. Fix, then run everything

- Make the smallest change that fixes the root cause. Do not refactor or reformat.
- Run the whole test suite. Fix what you broke.
- A test that both passes and fails on the same code is a bug. Do not rerun it until it passes, and do not add
  a sleep or a retry. Find the cause, or tell the owner if it is not part of this work.

## 3a. Pattern sweep (optional, bounded)

If the root cause looks repeatable (same missing guard, same API misuse, same stale
assumption), do a short sweep for sibling occurrences so you fix the pattern, not only
the first trigger.

- Write the pattern down as a concrete check first (what exact code shape is wrong).
- Search the smallest useful scope first (same module/subsystem, then wider only when
  you find real hits).
- For each hit: either fix it in the same commit, or note why it is not the same bug.
- Add or extend focused tests for any extra real hit you fix.
- Keep it bounded: stop when you hit the time/size budget or when new hits stop being
  the same bug class. Do not turn it into a broad cleanup or add unrelated refactors.

## 4. Commit and prove it

- Commit the fix and the test in one commit. No uncommitted code may remain.
- Run `<jig> teeth -- <the one test command>`. It checks the test fails by
  assertion on the base and passes now. If it refuses, read the code it prints:
  - `TEETH_VACUOUS`: the test passes without your fix. If the bug is already gone, take
    the "already fixed" / "does not reproduce" path from step 1. Rewrite the test only
    when it does not assert the reported symptom, never just to get a red. Only when the fix
    changes nothing but test files (conftest, fixtures) and the defect is in them: teeth copies
    them onto the base, so the new test passes there. Record that fix under the slice whose tests
    it restores (`Jig-Spec`), not `Jig-Bug`; keep a bug note that says why, and give the reviewer
    the red by assertion you saw with the new test and the old test files. If the test failed only
    sometimes, run it many times with the old test files and many times with the new ones, and give the reviewer
    both counts: failures out of runs.
  - `TEETH_COLLECTION_ERROR`: the test breaks on an import or syntax error on the base.
    Make it fail by assertion. One exception, in `jig check --pr` only: when the fix commit (the
    one carrying `Jig-Bug`) changes code, and only test files and code the PR base does not have,
    and no code the PR base has changes after that commit's parent (a later merge of the base
    branch counts), the check proves the test on that parent instead. Keep both in the fix commit.
  - `TEETH_HEAD_NOT_GREEN`: the fix is incomplete, or the test could not run on your fix. The message says which.
  - `TEETH_ALREADY_FIXED` (CI only): the base branch tip already passes this test; rebase onto it and take the "already fixed" path from step 1.
  - `TEETH_NO_TESTS` or `TEETH_ENV`: your command selected nothing or cannot run. An Android
    instrumented test needs a device: set `ANDROID_SERIAL` when you run it.
- Keep the `Jig-Teeth:` line it prints.

## 5. Independent review

- If the user has not said whether they want a review now, ask first. If they do not, record the other lines in step 6.
- Start a fresh read-only reviewer subagent. Give it the report, the diff
  (`git diff <base>..HEAD`), the evidence step 4 asks for if any, and nothing else from this
  conversation. Ask: does the test prove the reported bug, is the fix the root cause, anything
  unrelated changed? Can the report be read two ways, where the code and its test chose one?
  Name both readings: a `fail`, unless the report settles which one is meant. For each existing
  test changed, deleted or skipped, what did it check that nothing checks now? A loss the
  report does not call for is a `fail`.
  Reply format: `pass` or `fail`, then reasons.
- If it says `fail`, fix and go back to step 3. Do not argue the verdict away.
- On `pass`, take the tree id: `git rev-parse 'HEAD^{tree}'`.

## 6. Record and verify

- Amend the commit message so the last paragraph holds:

  ```
  Jig-Bug: <id>
  Jig-Teeth: <the line from step 4>
  Jig-Review: pass tree:<tree id> <reviewer name> covers:<id>
  ```
  (`git commit --amend` keeps the tree, so the review still holds.) For a test-file fix from step 4
  (`TEETH_VACUOUS`), replace the `Jig-Bug` and `Jig-Teeth` lines with `Jig-Spec: <slice id>` (like `007-02`), and end the `Jig-Review` line with `covers:<slice id>`.
- Run `<jig> check --turn`. It must print `jig check: ok`, unless the user took the fix without a review.
  - `REVIEW_STALE`: code or a document changed after the review (review again), or a rebase or squash dropped the reviewed commit (review again).
  - `NO_BASE`: set `JIG_BASE=<sha>` or run `<jig> base <sha>`.
  - `UNCOMMITTED`: commit or discard the loose changes.

## A bug in a multi-repo project

When the specs and bugs live in a **workspace** repo and the code elsewhere (spec 147):

- The bug note lives in the workspace. `Jig-Bug`, `Jig-Teeth` and `Jig-Review` go on the fix
  commit in the code repo, and `<jig> teeth` runs there, as above.
- A bug whose only test needs two repos: prove it in the consumer repo with the provider
  pinned; the fix commit there moves the pin to the fixed provider, so the test fails on the
  base and passes at HEAD. If that cannot work, stop and escalate to the owner.

## Rules

- In a repo with a `.jig/projects` file, the specs, decisions and `conventions.md` that apply are in the folder of the project
  the bug is in.
- Never edit `docs/conventions.md`, never force-push, never put secrets in files.
- Do not weaken, delete or skip an existing test to get the fix through. When the report changes the behaviour a
  test checks, change the test and say so in the commit message.
- Do not weaken or rewrite the test to force a red or make `teeth` pass. If you cannot get proof, stop and say
  what is missing instead of claiming the bug is fixed.
