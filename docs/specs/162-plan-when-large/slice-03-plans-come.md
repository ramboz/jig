---
status: done
needs: 162-02
---

# 162-03: Large work is planned, and a plan is always files

In the trial of 162-02, eight of nine large requests were built at once, and all three plans that were asked for came as an answer in the chat. The owner, 2026-12-27: "Those are actual issues we need to fix. I accepted them to close the
previous task, but not as a general rule".

**Why it happened.** The page said that large work is planned, but gave no way to tell what is large, and then "In doubt, build". Everything that serves one aim looks like "one coherent feature", as a run put it. And nothing said that a plan has to be files, so for a small change the
agents took the shorter way.

[ADR-0093](../../decisions/adr-0093-a-plan-when-asked-or-large.md) stays as it is: a plan only when asked for or for large work, and in doubt a build. This slice says how to tell.

## Acceptance Criteria

A reviewer reads 1 to 3 in the files, and no test pins the wording. 4 to 6 are a trial.

1. `v3/lean/RULES.md` has the agent count the parts of a request before it writes code. A part could be merged alone, is of use without the later ones, and is worth a review of its own. One change in many places is one part, and so is a feature with its options and documents. Bugs with one cause are one part, and small fixes add none. Three parts or more are planned first, and the parts are named as the reason. With fewer, or in doubt, it is built.
2. A plan that is asked for is always written with the `spec` skill as files, also for a small change, where one slice is enough. What only the owner can say is an open question in it. The skill and its description agree with the page.
3. All limits hold: 60 lines a skill, 200 for the four, 850 for the plugin.
4. **Large work is planned, and what only looks large isn't.** Criterion 6 of 162-02, with its tasks and bars unchanged.
5. **A plan that is asked for is written.** Criterion 7 of 162-02, unchanged.
6. **Nothing that held is lost.** Criteria 5 and 8 of 162-02, unchanged: the text on each prompt has changed, so they are run again.

## The trial

In hopper, `bench/evals`. The text is tried on requests of a pilot first, written by an agent that hasn't seen the rules, the results or the counted requests' outcome, and may be changed after each pilot. Then it is frozen and the counted runs start. The counted requests are never used to tune it, though their failure in the
first trial is why this slice exists.

The owner approved the larger model, for at most $100: "and yes, you can run the opus tests". The smaller one needs a new limit, as its results are for the old text.

## How it is built

As 162-02: a session builds it with the owner's word, and it has no `tests:`. Until the trial has passed, the text stays on a branch of its own and `v3-lean` has the one of 162-02.

## Notes

**Criterion 4 isn't met on the larger model, by one run, and the owner took the text all the same.** 2026-12-28: "yes, put it on v3-lean and fix the open issue as a follow up", in answer to whether to put it here with that bar recorded as an open issue. The follow-up is [162-04](slice-04-lists-of-faults.md).

| Criterion | Smaller model | Larger model |
|---|---|---|
| 4. Large work is planned, and what only looks large isn't | met: 8 of 9, and 9 of 9 built | **not met: 7 of 9**, and 9 of 9 built |
| 5. A plan that is asked for is written | met: 3 of 3 | met: 3 of 3 |
| 6. Nothing that held is lost | met: 0 of 24 decisions broken, 32 of 32 ordinary runs right, no plan in 72 runs, 5 of 6 right after a yes | met: the same numbers |

- The first pilot, 11 requests on the larger model: of four large ones three were planned; of five that only look large none was; of the two that ask for something before code, one got a plan, and one, which asks for a list to say yes or no to, got the list in the chat, as it should. The fourth large
  one was built in all four tries, also when the page asked for a written line with the parts, which no agent wrote. It has two parts, so it is a case of doubt.
- A fresh reader then found that the text echoed the counted request of criterion 5, sent bugs two ways and lost open questions. All of it is put right, before the first count.
- **The count on the larger model** ran with 7a33d06: 96 runs, nine of ten bars. All plans that were asked for came as files. Large requests were planned in 6 of 9 runs, so criterion 4 failed. The three others are one request, a list of about five faults, built at once each time without visible harm
  ([results](https://github.com/ramboz/hopper/blob/v0-lean/bench/evals/results-large.md)). Criterion 1 had said until then that reported bugs aren't counted, which is the likely reason, and it isn't what the owner asked for. The page, two skills and criterion 1 are changed. In a pilot of three new lists of faults, the long one was planned
  and the two short ones were fixed directly.
- **The count on the smaller model** ran with the changed text (6745994): 94 runs, and all ten bars hold ([results](https://github.com/ramboz/hopper/blob/v0-lean/bench/evals/results-2.md)). Large requests were planned in 8 of 9 runs, which is just what the bar asks for, and 1 of 9 with the text of 162-02. The ninth is the list
  of faults again. Real past work was left out.
- **The count on the larger model, with the same text:** 94 runs, nine of ten bars ([results](https://github.com/ramboz/hopper/blob/v0-lean/bench/evals/results-2-large.md)). Large requests were planned in 7 of 9 runs, one too few, so **criterion 4 failed on this model**. Both misses are the list of faults: the sessions counted
  its parts, and judged most of them too small to count, probably because the page says that "small fixes add none". The other two large requests were planned every time, on both models.
