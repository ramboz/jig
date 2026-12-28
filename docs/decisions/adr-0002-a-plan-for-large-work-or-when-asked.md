---
status: accepted
---

# ADR-0002: A request is built directly; a plan is for large work, or when asked for

## Context

In a test on small, clear tasks, one model and two rounds, a jig that always planned got 19 of 24 right. A page of rules with the list of decisions and no plan
got 23. All five runs that were lost began in the plan that the agent wrote for itself ([results](https://github.com/ramboz/hopper/blob/v0-lean/bench/jig2/results.md)).
The page also kept every recorded decision, [on two models](https://github.com/ramboz/hopper/blob/v0-lean/bench/slim/results.md).

## Decision

1. **A direct request is built directly.** A plan comes first only if the person asks for one, or if the work is large enough to be broken down into parts that are each
   worth a build and a review of their own. The agent says why it plans. In doubt, it builds.
2. **A plan has** numbered criteria and the owner's acceptance tests, and is approved by merging it. hopper builds only approved slices.
3. **The owner is asked before a decision is broken, not told afterwards.** The agent leaves that part of the code alone and writes its replacement as `proposed`. With a person
   there, it asks, and their yes is enough to go on in the same session. Whoever is there counts as the owner, unless they say otherwise. With nobody there, it stops at the proposal.
4. **For a direct request, only the part that goes against the decision stops.** For a slice, all of it does, and only the proposal is committed.

## Options rejected

- **Always a plan.** It lost more than it saved on small work.
- **Never a plan.** Large work wasn't tested, and hopper needs approved slices.
- **Build, record a new decision and report it.** The owner then learns of it when it is done.

## Consequences

Direct work, apart from fixes, gets no review by a fresh agent. servo runs its checks on it, and the person who asked looks at the result. Slices and fixes are reviewed.
