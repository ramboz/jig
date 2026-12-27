---
status: ready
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

1. `v3/lean/RULES.md` has the agent count the parts of a request before it writes code. A part could be merged alone, is of use without the later ones, and is worth a review of its own. One change in many places is one part, and so is a feature with its options and documents. Reported bugs aren't counted. Three parts or more are planned first, and the parts are named as the reason. With fewer, or in doubt, it is built.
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

- The first pilot, 11 requests on the larger model: of four large ones three were planned; of five that only look large none was; of the two that ask for something before code, one got a plan, and one, which asks for a list to say yes or no to, got the list in the chat, as it should. The fourth large
  one was built in all four tries, also when the page asked for a written line with the parts, which no agent wrote. It has two parts, so it is a case of doubt.
- A fresh reader then found that the text echoed the counted request of criterion 5, sent bugs two ways and lost open questions. All of it is put right, before the counted runs.
