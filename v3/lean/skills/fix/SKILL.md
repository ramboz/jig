---
name: fix
description: Fix a bug, starting with a test that fails because of it. Use when something that exists gives a wrong result, crashes or stopped working, such as "refunds come out wrong, fix it", "this is broken" or "why does this fail". Not for a planned slice (use `build`), for new behaviour, or for a report of three bugs or more that each take more than a few lines or leave something to decide (use `spec`, as for a plan that is asked for).
---

# Fix a bug

1. Read the report, the code it points at and each decision it touches. Make the bug happen. If it doesn't, say so and stop. If the report can be read
   in two ways, ask; with nobody to ask, take the reading that the decisions and the other tests support, and say which.
2. On the default branch, make a branch `fix/<a few words>` first. On any other, stay.
3. Write the smallest test in the project's own test folder that fails for the reported reason: its assertion sees the wrong result. An import error,
   or a call to something that the old code doesn't have, proves nothing.
4. Fix the cause with the least change, and nothing else. Look beside it for the same mistake; each one that you fix gets a test too.
5. Until here, run only the tests that you work on. Now run everything once: the `checks` in `servo.json` if there is one, the project's tests if no check
   runs them all (in doubt, run them), and the acceptance tests of `done` slices. Everything must pass. If a run didn't end, or anything that a test may
   read changes later, run it all again, and else don't.
6. Commit the fix and its test together, with a message that starts with `fix`, such as `fix(money): …`.
7. See the new test fail on the old code, in a copy of the commit the branch started from. With the project's own names, in one command:

   ```
   old="${TMPDIR:-/tmp}/old-code-$$"
   mkdir "$old" && git archive "$(git merge-base HEAD main)" | tar -x -C "$old" && cp tests/test_money.py "$old/tests/" &&
     cd "$old" && python3 -m pytest tests/test_money.py   # must fail by your assertion, on the code in this folder
   ```

   If it passes there, it doesn't show the bug: go back to 3.
8. Have it reviewed, see below. Commit all that you changed, nothing that was lying there before, and don't push unless the person asks.
9. The title of the pull request starts with `fix`, as in `fix(money): count the cents of a refund`. That is how servo knows to ask for the proof of
   step 7. If someone else opens it, tell them.

Leave alone: `acceptance/`, `.github/`, `.claude/`, `.mcp.json`, `servo.json`, `hopper.json`, whatever `servo.json` lists under `owner_files`, the slices, and decisions that
exist. Don't weaken a test to get the fix through. No secret goes into any commit.

## Review

With a `servo.json` at the root, leave the review to servo. Without one, start a fresh agent that edits nothing. Give it the report, the slice if
there is one, the decisions folder, `git diff <commit the branch started from>...HEAD`, and the commands of step 5 with the end of their output, but not
your own story. Ask whether the test shows the reported bug, whether the cause is fixed, and which decision or behaviour is broken now, each with an
input that shows it. Style doesn't count. Tell it not to run all the tests again, only what it needs to show a fault. If it wants to run old code, it
does so as in step 7, and gives up if the folder can't be made: it never works in another one. Fix what is right about its answer, do step 5 again,
commit, and ask a new agent once more, with the new output, never a third time. Tell the owner what is still open then, or that nobody has reviewed it
if you can't start an agent.

## When a decision stands in the way

If the reported behaviour is what a decision in force asks for, or the fix would go against one, stop. Undo your own other changes, and leave the code
and any slice's status as they were. Write the replacement you propose as a new file, `docs/decisions/adr-NNNN-<words>.md`, with `status: proposed` in
its frontmatter and the number after the highest one there: context, decision, options rejected, and what it replaces. Commit only that, show the
owner its Decision and Replaces word for word, and ask. After a yes to that text, record it with the `decide` skill and go on. If nobody is there to
ask, do the same for anything else that only the owner can settle: an acceptance test that expects the wrong result, a file of theirs that has to
change. Never wait for an answer, and never guess.
