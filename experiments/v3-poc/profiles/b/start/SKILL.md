---
name: start
description: Default path for any code change, bug report or feature request. Understand the request, test first when practical, make the smallest change, run the checks, and report the evidence and what stays unverified. Points to the jig skills for defects, specs, review, learnings and the test loop.
---

# Start

Use this for any code change, bug report or feature request.

## Default path

1. Understand the request and its constraints. Read the relevant code and
   any repository instructions before editing.
2. Reproduce or specify the behavior. When practical, write a failing test
   first and watch it fail for the right reason.
3. Make the smallest change that fixes it or adds the behavior. Keep to the
   scope of the request. Do not remove or bypass existing checks.
4. Run the relevant tests and checks. Read the output.
5. Report exactly what changed, what the evidence shows and what remains
   unverified.

Do not claim the work is complete beyond what the evidence shows. If a check
did not run or could not run, say so.

## When to use another jig skill

- `bug-fix`: a reported defect that needs a root cause.
- `spec-workflow`: the work has several steps or needs a durable spec.
- `tdd-loop`: the test-first loop in step 2.
- `independent-review`: a review pass on finished work.
- `memory-sync`: record learnings or settled decisions.

The deterministic hooks and checks still run. This skill does not replace them.
