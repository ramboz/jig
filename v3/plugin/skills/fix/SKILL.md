---
name: fix
description: Fix a reported bug with proof. Use when the user says "fix this bug", "this is broken", "regressed", "why is this failing" and wants a fix. Produces a test that fails before the fix, a review by someone other than you, and commit trailers a hook and CI verify.
---

# Fix a reported bug

You are done only when `jig check --turn` prints `jig check: ok`. The stop hook and the
CI job run the same check, so do not try to talk past it.

`<jig>` below is the jig command given in the session context ("`<jig>` is ..."). It is
a path to this plugin's `bin/jig`, run with `python3`.

## 1. Pin the base and understand the report

- If `git config jig.base` is empty and `JIG_BASE` is unset, run
  `git config jig.base $(git rev-parse HEAD)` now, before you change anything. This is
  the commit your fix is compared against.
- Read the report. Find the code it points at. Form two or three possible causes and
  check them against the code before you pick one. Name the bug with a short id
  (for example `B-slugified-title`); you will use it in the trailers.

## 2. Red first

- Write the smallest test that fails *because of the bug* (an assertion about the wrong
  behaviour, not an import error and not a typo). Run it and see it fail.
- Keep one command that runs just that test, for example
  `python3 -m pytest tests/test_x.py::test_y`. You will pass it to `jig teeth`.

## 3. Fix, then run everything

- Make the smallest change that fixes the root cause. Do not refactor or reformat.
- Run the whole test suite. Fix what you broke.

## 4. Commit and prove it

- Commit the fix and the test in one commit. No uncommitted code may remain.
- Run `<jig> teeth -- <the one test command>`. It checks the test fails by
  assertion on the base and passes now. If it refuses, read the code it prints:
  - `TEETH_VACUOUS`: the test passes without your fix. Rewrite the test.
  - `TEETH_COLLECTION_ERROR`: the test breaks on an import or syntax error on the base.
    Make it fail by assertion.
  - `TEETH_HEAD_NOT_GREEN`: the fix is incomplete.
  - `TEETH_NO_TESTS` or `TEETH_ENV`: your command selected nothing or cannot run.
- Keep the `Jig-Teeth:` line it prints.

## 5. Independent review

- Start a fresh read-only reviewer subagent. Give it the report, the diff
  (`git diff <base>..HEAD`) and nothing else from this conversation. Ask: does the test
  prove the reported bug, is the fix the root cause, anything unrelated changed?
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

  (`git commit --amend` with the new message keeps the tree, so the review still holds.)
- Run `<jig> check --turn`. It must print `jig check: ok`.
  - `REVIEW_STALE`: code changed after the review; review again.
  - `NO_BASE`: set `JIG_BASE=<sha>` or `git config jig.base <sha>`.
  - `UNCOMMITTED`: commit or discard the loose changes.

## Rules

- Never edit `docs/conventions.md`, never force-push, never put secrets in files.
- Do not weaken the test to make `teeth` pass. If you cannot get proof, stop and say
  what is missing instead of claiming the bug is fixed.
