---
name: build
description: Build one planned slice, test first, and set it to done. Use when asked to build, implement, finish or go on with a slice, such as "build slice 004-01" or "build the next slice". Not for a reported bug without a slice (use `fix`), nor for a request that has no slice (build it directly, or use `spec` if it is large).
---

# Build a slice

1. Read the slice, its `spec.md`, and each decision it touches. Say so and stop if the slice is `draft`, its plan isn't merged yet, a slice in its
   `needs:` isn't `done`, or the project has a `servo.json` and the slice no `tests:`. Merging the plan is the owner's approval.
2. One slice, one branch. On the default branch, make `build/<slice id>` first. On any other, stay.
3. For each criterion, one at a time, write a test in the project's own test folder and see it fail for the right reason. Then write the least code
   that passes it. Cover what the decisions ask for too. If the acceptance tests pass before you start, an earlier slice may have done the work: add
   only what is missing. A slice whose title starts with "Fix" is a bug fix: at least one of these tests must fail on the old code by its assertion.
   The `fix` skill shows how to see that. The title of its pull request starts with `fix`, as in `fix(money): 005-01, refunds keep their cents`.
4. Until here, run only the tests that you work on. Now run everything once: each command under `checks` in `servo.json` if there is one, the project's
   tests if no check runs them all (in doubt, run them), the slice's acceptance tests, and those of the slices that are `done`. Everything must pass. If
   a run didn't end, or anything that a test may read changes later, run it all again, and else don't. The slice's status and notes don't count.
5. Commit. Then have it reviewed, see below.
6. Set the slice to `status: done`. If something matters to whoever comes next, add a short `## Notes` section to it.
7. Commit everything you changed on this branch, and nothing that was lying there before, such as a `.venv`. The rest is lost. Don't push unless asked.

If you made a choice that is hard to reverse and that no decision covers, record it as a proposed decision, in the form shown at the end of this page
and under 200 words.

## What you leave alone

- `acceptance/`, `.github/`, `.claude/`, `.mcp.json`, `servo.json`, `hopper.json` and whatever
  `servo.json` lists under `owner_files`: the change would be refused.
- The slice, but for its `status` line and `## Notes`. Other slices, and decisions that exist, altogether.
- Tests that are in the way. Change one only if a criterion changes what it checks, and say so in the commit message.
- Secrets, in every commit. A test that needs something that looks like a key puts it together at run time.

## Review

With a `servo.json` at the root, leave the review to servo. Without one, start a fresh agent that edits nothing. Give it the slice, its `spec.md`, the
decisions folder, the command that shows the change, `git diff <commit the branch started from>...HEAD`, and the commands of step 4 with the end of
their output, but not your own story. Tell it not to run all the tests again, only what it needs to show a fault. Ask for criteria not met, decisions
broken and behaviour broken, each with file, line and an input that shows it. Style doesn't count. Fix what is right about its answer, do step 4 again,
commit, and ask a new agent once more, with the new output, never a third time. If something is still open then, leave the slice `ready` and tell the
owner. If you can't start an agent, say in `## Notes` that nobody has reviewed this.

## When a decision stands in the way

If the slice can't be built without going against a decision in force, stop. Undo your own other changes, so that the code and the slice's status are
as they were. Write the replacement you propose as a new file, `docs/decisions/adr-NNNN-<words>.md`, with `status: proposed` in its frontmatter and
the number after the highest one there: context, decision, options rejected, and what it replaces. Commit only that, and show its Decision and Replaces
word for word. Only the owner accepts it.

If nobody is there to ask, do the same for anything else that only the owner can settle: an acceptance test that contradicts its criterion, a file of
theirs that has to change, a package you can't install. Never wait for an answer, and never guess.
