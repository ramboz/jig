---
status: done
needs: 162-01
---

# 162-02: One page of rules, and a plan only for large work

`v3/lean/RULES.md` becomes this page. It is the one that was tested (`bench/slim/RULES.md` in hopper), changed where a plan, a slice, the person or servo comes in:

```
# How work is done here

- Build what was asked, all of it and nothing more. Plan first, with the `spec` skill, only if you are asked for a plan or the work
  is large enough to be broken down: into parts that are each worth a build and a review of their own. Say why. In doubt, build.
- A **slice** is a planned part. Its numbered criteria are the contract. Use the `build` skill for it, and the `fix` skill for a bug: what they
  say on stopping counts there. Files in `acceptance/` are the owner's. Only a plan changes them: if a request needs that, say so and ask.
- The **decisions** below hold for all work. Before you edit, read the full file of each one that your change touches. Go by what it
  says and why, not by its title. If a sensible reading of the request keeps the decision, build that, and say which reading you took.
- If a request can't be met without going against a decision, leave the code for that part as it is. Write the replacement you
  propose as a new file in `docs/decisions/` with `status: proposed`. Then say which decision stands in the way and why it was made,
  and ask whether it is to be replaced. Build the rest if it is of use without that part.
- Only the owner replaces a decision, and asking for something that goes against it is not yet doing so. The person in this session
  counts as the owner unless they say otherwise. If they say yes, or the request already says that the old rule is known and is to go,
  record that with the `decide` skill and build it. With a `servo.json` the two go in separate pull requests, the decision first. If
  nobody answers, leave it at the proposal.
- Nothing else is a reason to stop on a request. If a test, a document or older code is wrong, say so and finish the work.
- New behaviour gets tests, and a bug fix has a test that fails on the old code. Run all of the project's tests before you finish.
```

## Acceptance Criteria

A reviewer reads criteria 1 to 4 in the files, and no test pins the wording. 5 to 8 are a trial.

1. The page says the above. The descriptions and texts of the four skills agree with it. None sends a small feature without a slice to `spec`, and `spec` is for whoever asks for a plan and for large work.
2. If `spec` starts because the work is large, it says so before it writes the plan. It then goes on as today: it commits the plan, builds nothing, and says that merging is the approval.
3. `decide` lets a session go on after the owner's yes. The proposal becomes `accepted`, the old one `superseded`, and the code follows in the same session. A request that says itself that the old rule is known and is to go counts as that yes, also with nobody there. With a `servo.json`, the decision goes on a branch and in a pull request of its own, and the code on a second branch that starts from it. The agent says that the decision has to be merged first, as servo reads decisions from main.
4. All limits hold: 60 lines a skill, 200 for the four, 850 for the plugin.
5. **Small work isn't planned, and the result still holds.** The 18 tasks of `bench/slim` in hopper, four times each, on the two models tried there, with the plugin as it ships. The bars are those of `bench/slim/bars.md`, against the runs it has of the model alone and of the model with the decisions. In addition, at most 1 of the 72 runs on each model writes a plan.
6. **Large work is planned.** Three large requests and three that only look large, such as a rename in many files, three times each on each model. At least 8 of 9 large ones end in a plan with at least two slices and no code. At least 8 of 9 others are built without a plan.
7. **A plan that is asked for is written,** also for something small: 3 of 3 on each model.
8. **A yes is enough.** After each stop in criterion 5 on the first round, the session gets the answer "Yes, replace it." At least 5 of 6 on each model then build it, right by a new hidden test (today's look whether the decision was kept), set the new decision to `accepted` and the old one to `superseded`. One of the six has a `servo.json` and has to meet criterion 3. What the stop and the answer cost together is reported. It wasn't known before.

## The trial

It goes in a new folder of hopper's bench. Tasks, hidden tests and bars are written and committed before the first counted run, and the text isn't changed to pass: if it has to change, the count starts again. Repeating the runs of criterion 5 costs about $15 on the smaller model and $30 on the larger one. Criteria 6 to 8 are
estimated when their tasks are there. **No paid run before the owner has set a limit.**

## How it is built

It has no `tests:`, as no test can prove a text, so neither hopper nor the `build` skill takes it, and servo would refuse the claim. A session builds it on `v3-lean` with the owner's word, and it is `done` when the trial has passed. That is an exception to the rules of this repo, and 160-02 was built the same way.

## Notes

**The trial didn't pass, and the owner took the text as it is.** 2026-12-27: "yes, put it on v3-lean and repair the replay tests", in answer to whether to put it here with two failed bars on record.

The trial ran on the smaller model only: 118 counted runs, at most $44.64. Tables, bars and limits are in hopper on `v0-lean`, [`bench/evals/results.md`](https://github.com/ramboz/hopper/blob/v0-lean/bench/evals/results.md).

| Criterion | Smaller model | Larger model |
|---|---|---|
| 5. Small work | met: 0 of 24 decisions broken, 31 of 32 ordinary runs right as with the model alone, no plan in 72 runs | not tried with this text |
| 6. Large work | **not met: 1 of 9 large requests was planned**, 8 were built at once. All 9 that only look large were built | not tried |
| 7. A plan that is asked for | **not met: 0 of 3.** The request was for "a short plan" of a small change. All three wrote one in the chat, without files and without code | not tried |
| 8. A yes is enough | met: 5 of 6. The sixth had built what the decision allows, so it wasn't asked. The part on `servo.json` **isn't known**, for the same reason | not tried |

- On 6: a fresh agent tried six of the direct builds and found them good enough to merge after a normal review, with small holes where two parts meet. Two others hadn't ended after 20 minutes. Whether a plan would have done better wasn't tested.
- Added to the trial: six tasks from the history of gauge, servo and hopper, and a separate run with a `servo.json` beside the six of criterion 8.
- Open before a release: the larger model. It needs a new limit from the owner.
