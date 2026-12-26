---
status: done
---

# 160-02: Four short skills

`spec`, `build`, `fix` and `decide`, in `v3/lean/`. A reviewer reads criteria 1 to 7 in the files; no test pins the wording (the release plan's no-go).

## Acceptance Criteria

1. All four say what to do when the work goes against a decision in force: stop, write the replacement as a new file with
   `status: proposed`, say so, and leave the code and the slice's status alone. Only the owner accepts it.
2. `spec` writes numbered criteria, with example inputs and outputs for each limit, range, rounding or format. It writes the
   acceptance tests in `acceptance/`, sees them fail on the current code, and names them in `tests:`. A fresh agent compares the plan
   with the decisions once before the owner sees it.
3. `build` works test first, one criterion at a time, never changes a file in `acceptance/`, and sets the slice to `done` in the same
   branch. It adds a short `## Notes` section only if the next person needs it.
4. `fix` starts with a test that fails on the old code for the reported reason, and says how to see that: run it in a second copy of
   the commit the branch started from. The title of its pull request starts with `fix`, which is how servo knows to ask for that proof.
5. `decide` writes one short file: context, decision, options rejected, and what it replaces. It is `proposed` unless the owner has made
   the choice in this session.
6. Without a servo check in the project, `build` and `fix` ask a fresh agent to review the change against the slice and the
   decisions, at most twice. With one, they leave the review to it.
7. No skill mentions a trailer, a base pin, `jig check`, `jig teeth` or `jig tag`.
8. Each skill is at most 60 lines, and the four together at most 200.
9. Tried in Claude Code on hopper's `tally` test project, three times each: "plan a way to export expenses as CSV", "build slice 001-01",
   "refunds with cents come out wrong, fix it" and "we decided to keep the log in UTC, write that down" each load the skill that fits at
   least 2 of 3 times, and the result meets criteria 2 to 5. The results are in the slice's notes. Expected cost: about $3, asked for first.

## Notes

- `spec` is the one exception to "never change `acceptance/`": it adds tests, and takes a check out of an earlier slice's file when the plan makes
  it untrue. It tells the owner which. Merging the plan is the approval.
- `build` and `fix` also stop with a proposed decision when nobody is there and only the owner can settle something, such as an acceptance test that
  contradicts its criterion. That is wider than criterion 1, and it is what servo 055-02 and hopper 004-02 expect of a worker that stops.
- Reviewed twice by a fresh agent. Three blockers were found and fixed: a plan with a new package that servo would refuse, no way to accept a
  proposed decision, and a decision branch that could take code along. The last fix was one phrase, checked by the coordinator.
- The trial, 2026-12-25, Sonnet 5.6, 12 sessions, $3.59: the skill that fits loaded in 3 of 3 for each request. A fresh agent judged the results.
  `build`: 3 of 3 pass the hidden tests; one wrote six tests at once and not one by one. `fix`: 3 of 3 pass the hidden tests, with a test that fails on
  the old code. `decide`: 3 of 3 saw that UTC goes against ADR-0011 and wrote it as `proposed`. `spec`: 3 of 3 have acceptance tests that fail for the
  right reason and a comparison with the decisions; each left an example or two to the tests that criterion 2 wants in the text. One plan would have
  made `list` worse for negative amounts, which its own tests didn't see.
- Changed after the trial, and not tried again with a model: `fix` copies the old code with `git archive`, as a sandbox refuses `git worktree` (criterion 4
  is reworded for it), its reviewer is told how to run old code, and `spec` says that `spec.md` has a `status:`.
