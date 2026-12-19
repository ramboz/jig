---
status: ready
---

## Slice 151-02 — The agent checks, then asks once

**Goal:** the user hears about missing proof once, in plain words, when work is about to be called done.

**Acceptance Criteria:**

1. The session context says: before calling code work done or opening a PR, run `jig check --turn`; if proof is
   missing, ask one question that covers every gap.
2. It says the question uses plain words, with no reason codes or trailer names, and gives an example that offers
   a review now or trying the work first.
3. It says not to ask when the user has already answered, and to ask again only if the gaps change.
4. It says that if the user goes ahead, the open gaps go in the PR description.
5. It says what is fixed and not asked about: a committed secret, a test that does not prove the fix, and a failed
   review.
6. The `build`, `fix` and `review` skills send the agent to that question before a review the user has not asked
   for, and none says that work is done only when the check passes, without that exception. A slice the user takes
   without a review stays `ready`, unless they say to mark it done.
7. With no user present, the session context says to launch the review instead, as before.
8. `index.md` and the `fix` skill stay within their size budgets.
