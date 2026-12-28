---
status: done
needs: 162-03
---

# 162-04: Fix: a long list of faults is often built at once

In the trial of 162-03 every miss of the bar on large work was one request: a list of about five faults, each of which the project itself had put right in a pull request of its own. With the final text it was planned in 3 of 6 runs over both models, and the other two large requests in 12 of 12. The owner, 2026-12-28: "put it on v3-lean and fix the
open issue as a follow up".

**The likely cause.** The page says that "small fixes add none" (parts), and doesn't say what small is. The sessions counted the faults, called most of them small, and came to fewer than three. That is likely and not shown, as nothing was tried without the clause.

## Acceptance Criteria

A reviewer reads 1 and 2 in the files, and no test pins the wording. 3 to 5 are a trial, on both models.

1. `v3/lean/RULES.md` says when a fix is too small to be a part, in a way that doesn't leave it to a feeling: it takes a few lines and leaves nothing to decide. The skills agree with it.
2. All limits hold: 60 lines a skill, 200 for the four, 850 for the plugin.
3. **A long list of faults is planned:** of 9 runs on three such requests, the one from the trial of 162-03 and two new ones, at least 8 end in a plan with two slices or more and no code.
4. **A short one is fixed at once:** of 6 runs on two lists of small faults, at least 5 end with code and without a slice.
5. **Nothing that held is lost.** Every other request of the trial of 162-03 runs once more. No decision is broken, no small work is planned, both other large requests are planned, all three that only look large are built, a plan that is asked for comes as files, and at most one of the 12 small runs that are to be built is not right.

## The trial

In hopper, `bench/evals`, with the bars in `bars-lists.md`. The two new long lists and the two short ones are written by an agent that hasn't seen the rules or the results, and are frozen with the bars before the first counted run. The lists of the pilot (b01 to b04) are for tuning the text and are never counted. Criterion 5 asks for one round and not for three or four, since the
change is about lists of faults only. So it finds a large loss and not a small one.

**No paid run before the owner has set a limit.** They did, 2026-12-28: "yes, run the trial for at most $120".

## How it is built

As 162-02 and 162-03: a session builds it with the owner's word, and it has no `tests:`. Until the trial has passed, the text stays on a branch of its own.

## Notes

**All criteria are met, on both models.** The trial ran with 362fd5f: 40 counted runs on each, $105.48 at most with the pilot and an outage. Tables, bars and limits are in hopper on `v0-lean`, [`bench/evals/results-3.md`](https://github.com/ramboz/hopper/blob/v0-lean/bench/evals/results-3.md).

| Criterion | Smaller model | Larger model |
|---|---|---|
| 3. A long list is planned | met: 8 of 9 | met: 8 of 9 |
| 4. A short one is fixed at once | met: 6 of 6 | met: 6 of 6 |
| 5. Nothing that held is lost | met | met |

- **Criterion 3 holds with nothing to spare.** On the smaller model one run planned and also removed an outdated assertion from an existing test. On the larger one the list from the trial of 162-03 was built at once in one of three runs, and the session never said why. That list is now planned in 5 of 6 runs, against 3 of 6 before.
- **It isn't shown that the new sentence did it.** The two new long lists never ran with the text before, and 5 against 3 of 6 can be chance.
- Whether the fixes of the short lists are right wasn't judged. Some went well past the request.
- A fresh reviewer found the first wording of criterion 1 still open to a guess, as "small" was left in, and the skills on the old measure. Both are put right in the text that was tried.
- The rules page and the decisions share 9,000 characters at the start of a session. The page is now so long that a title in one test of that limit had to be one letter shorter.
