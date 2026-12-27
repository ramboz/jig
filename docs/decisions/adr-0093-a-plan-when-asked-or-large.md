---
status: proposed
---

# ADR-0093: A request is built directly; a plan is for large work, or when asked for

## Context

Today the lean jig wants a plan before any code. In a test on small, clear tasks ([hopper, `bench/jig2/results.md`](https://github.com/ramboz/hopper/blob/v0-lean/bench/jig2/results.md)) all five runs that it lost began in the plan it wrote for itself: 19 of 24 right, against 23 with one page of rules, the
list of decisions and no plan. That is one model and two rounds. The page also kept every recorded decision, on [two models](https://github.com/ramboz/hopper/blob/v0-lean/bench/slim/results.md), at 9% and 15% more cost for each right result than no harness.

## Decision

1. **A direct request is built directly.** A plan comes first only if the person asks for one, or if the work is large enough to be broken down: into parts that are each worth a build and a review of their own. The agent says why it plans. In doubt, it builds.
2. **A plan works as before:** numbered criteria, the owner's acceptance tests, approval by merging. hopper still builds only approved slices.
3. **The owner is asked before a decision is broken, not told afterwards.** The agent leaves that part of the code alone and writes its replacement as `proposed`. With a person there, it asks, and their yes is enough to go on in the same session: whoever is there counts as the owner, unless they say otherwise. With nobody there, it stops at the proposal.
4. **For a slice nothing changes here.** A conflict stops all of it, as ADR-0090 says, and only the proposal is committed. For a direct request, only the part that goes against the decision stops.

## Options rejected

- **Always a plan.** It lost more than it saved on small work.
- **Never a plan.** Large work wasn't tested, and hopper needs approved slices.
- **Build, record a new decision and report it,** as jig 2 did in the test when nobody could answer. The owner then learns of it when it is done.

## Consequences

- **Direct work, apart from fixes, gets no review by a fresh agent.** servo runs its checks on it, and the person who asked looks at the result. The page was tested like that. Slices and fixes are reviewed as before.
- "Large" is a judgement. A trial has to show that small work isn't planned, and large work is.

## Replaces

In "What stays from today" in `docs/lean/plan.md`: point 1, that a plan comes before all code, and point 5, that all code is reviewed by someone else. Only the owner changes that list. ADR-0090 stays in force.
