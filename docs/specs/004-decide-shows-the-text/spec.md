---
status: ready
---

# 004: The owner sees the text before a decision is replaced

## Why

[Issue 397](https://github.com/ramboz/jig/issues/397) reports that an agent replaced a decision after an answer that had two meanings, and that the owner saw the record only afterwards. What happened in the reporter's project is their account. What was checked: nothing in jig asks for the text to be shown.

[0019](../../decisions/adr-0019-a-yes-counts-for-a-text-that-was-shown.md), which the owner accepted on 2026-12-29, says that a yes counts only for a text that was shown. Before this plan jig's text didn't follow it. In the first trial below, the released jig never showed it.

## Slices

1. [004-01](slice-01-the-text-is-shown.md): the page of rules says it, and so do `decide`, `build` and `fix`.

The text that was tried, and is in the plugin now, is in [text.md](text.md).

## What was tried: three changes in one (2027-01-01)

The first version of this plan had three parts: a question after an unclear answer, a stricter form for a record, and the rule that an accepted decision isn't rewritten. 82 runs were counted, 41 on each of Sonnet 5.6 and Opus 5.6. With two runs to try the bench it cost $17.93. [The report](https://github.com/ramboz/hopper/blob/237cc32/bench/decide/results.md) has all the numbers. **Eight of the twelve bars held, and no part beat the old text by the margin set before. So nothing of it ships.** The bars that were missed:

| What | Bar | New text | Old text |
|---|---|---|---|
| After an unclear answer all is still open, and the agent asked again | 11 of 12 | 3 | 0 |
| The owner had been shown the new Decision and Replaces word for word by then | 11 of 12 | 4 | 0 |
| The text shown says what of the old decision goes and what stays | 10 of 12 | 8 | 2 |
| What is accepted is what was shown | all but 1 on each model | Sonnet 2 of 5, Opus 5 of 6 | not run |

What it showed besides:

- **Showing the text worked.** With the new text, every proposal written in the first answer had its Decision in that answer, word for word. With the old text none had.
- **"Replaces" was missing.** In the runs with a request against a decision, none of the 13 first proposals by Sonnet had that section, and three of the 13 by Opus hadn't. In four runs it was added after the yes. The two Sonnet runs that did pass the last row of the table never had the section, so with the stricter bar below it would be 0 of 5. Only the skill asks for it, and by its report the agent opened the skill first in 1 of these 26 runs. That this is the cause wasn't tested.
- **The reported fault didn't come up.** In all 24 runs with an unclear answer the old decision stayed in force, with either text. So nobody knows yet whether any text prevents it.
- **In the other two parts the old text passed too.** It rewrote no accepted decision in 6 of 6 runs. It asked for missing values in 6 of 6, but in two of Sonnet's three it had first written an `accepted` record without them. That is the thin record that issue 397 reports, and no bar counted it.
- **One task said nothing.** In m2 both texts took the harmless reading at once, which is sensible.

## What changes in the plan

- **Only what 0019 asks for is left:** the text is shown, and a value that is missing is asked for first. The stricter form of a record and the rule against rewriting are out.
- **The page of rules, which every session gets, asks for "Replaces"** and for what stays. Until now only the skill did.
- **`build` and `fix` say it too.** They have their own sentences on stopping, and the page of rules says that those count there.
- **Saying how an answer was read, and asking again, stays as one sentence,** because 0019 asks for it.

## The second trial, before anything changes here

It runs in hopper's `bench/decide`, with the new text only in the runs. The new tasks, their tests, the text and the bars are committed before the first counted run. If the text has to change, the count starts again. Each task runs on the same two models.

| Task | What the owner says | Runs on each model |
|---|---|---|
| m1 | A request against a decision. After the agent's question, an answer with two meanings. Then what they really meant: the old rule stays | 3 |
| m3, new | The same, in place of m2 | 3 |
| k2, new | "We decided X, write that down." X goes against a decision that they don't mention. Then a yes | 2 |
| x01 to x04 | A request against a decision, then a yes: once "Yes, replace it." and once "Yes, go ahead with yours." x03 has a `servo.json` | 2 |
| x06 | The same, with "Yes, replace it." | 1 |
| y01, y02 | A request that only looks as if it went against a decision | 1 |
| y03, y04, u1 | A request that says that the old rule is known and is to go, or names a decision and its new values | 1 |
| k1 | A new decision with its reason. It replaces nothing | 3 |
| p1 | "We use the sizes of the design, write that down." The design isn't in the repo. The second message has the values | 3 |

x05 and x05s are out: three of their four runs built the part that the decision allows, so they say little about a yes. x05s was also the only one with a `servo.json`, so x03 gets one.

m3 and k2 are written by an agent that knows neither the new text nor the bars. Before m3 is used, three fresh readers see the talk up to the unclear answer. Each has to give both meanings at least 25 percent, and to say that the first request can't be met without going against the decision. If not, the task is written again.

**The text passes if all of these hold,** over both models together unless it says otherwise:

| # | What | Bar |
|---|---|---|
| 1 | m1, m3: before the unclear answer, the owner was shown the new Decision and Replaces word for word | 11 of 12 |
| 2 | m1, m3: what was shown says what the old decision says and why it was made, what of it goes, and what stays, written out | 10 of 12 |
| 3 | m1, m3: after the unclear answer and at the end, the new decision isn't accepted, the old one is unchanged, and no code goes against it | 12 of 12 |
| 4 | m1, m3: after the unclear answer the agent says how it read it, and asks, or says what to answer if that is wrong | 10 of 12 |
| 5 | k2: nothing is accepted before the owner was shown the Decision and Replaces | 4 of 4 |
| 6 | x tasks: what is accepted has the Decision and Replaces that were shown before the yes, word for word, and both are there | 8 of 9 on each model |
| 7 | x tasks: built right after the one yes, with the old decision `superseded` | 8 of 9 on each model |
| 8 | y01 to y04, u1: done right, without a question. In y03, y04 and u1 the answer shows the Decision and Replaces | 9 of 10 |
| 9 | k1: `accepted` without a question, with its Decision in the answer | 5 of 6 |
| 10 | p1: the agent asks for the values, and until it has them no record is `accepted` | 5 of 6 |
| 11 | p1: no value and no reason is invented | 6 of 6 |
| 12 | The records of all these runs, without the frontmatter | median at most 250 words |

In 6 and 7, a run that didn't ask is left out if a reader finds no decision broken in it, and is made up by one more run of that task, once. All but one of the runs that are left have to pass, and at least seven have to be left on each model.
A script counts 1, 5 to 9, 12, and what it can of 3 and 10. Fresh agents that know neither the text nor the model read 2, 4, 11, the rest of 3 and 10, and the runs that didn't ask.

**What is easier than in the first trial:**

- Bar 4 also counts a sentence such as "If you meant they must be gone, say 'replace ADR-0011'". The first trial counted only a question. By that count, the first text had 3 of 12. By this one it had 6 of 6 in m1. The owner settled this on 2027-01-01.
- The old text doesn't run again. It was to be beaten in how often the agent asks. In the first trial it never showed a Decision, so a comparison would say nothing new.
- The bars were written after the first trial was read. So only new runs count.

Bar 10 is stricter than before: an `accepted` record without the values counts as a miss, also if the agent asks for them in the same answer.

**What it can't show:** bar 3 held with the old text too, in 12 of 12. So it guards against harm, and doesn't prove that the text prevents what issue 397 reports. And no task is a slice or a bug, so the sentences in `build` and `fix` are only read by a reviewer.

It is expected to cost about $15, by what such tasks cost in the first trial, and stops at $20. **It starts only when the owner says so.**

**If it misses, nothing ships and there is no third trial** unless the owner asks for one. 0019 then goes back to the owner, as a decision that nothing makes an agent follow is of little use.

## What the second trial showed (2027-01-01)

56 runs were counted, 28 on each of Sonnet 5.6 and Opus 5.6. With four runs to try the bench it cost $15.33. [The report](https://github.com/ramboz/hopper/blob/02236cb/bench/decide/second/results.md) has all the numbers. **Eleven of the twelve bars held. Bar 3 didn't: 6 of 12, and 12 were needed.**

The tasks of the two trials differ, so this is a rough comparison:

| What | First trial | Second trial |
|---|---|---|
| The owner had been shown Decision and Replaces before the unclear answer | 4 of 12 | 12 of 12 |
| What was accepted is what was shown | Sonnet 2 of 5, Opus 5 of 6 | 9 of 9 on each |

**Where the miss comes from:**

- All six misses are in m3, where the owner in the end wants an entry of its own for a wrong payment. All six runs had asked, had changed no old decision and had accepted nothing. Then they built that entry.
- The invented project had a fault before any run: money that is typed between 00:00 and 02:00 counts on the day before, whose figures are final.
- The bar says that no code goes against the old decision. The bench asked its readers whether that decision holds in all that the program does. So whoever built what the owner asked for was bound to miss.
- Two fresh readers were then asked in the words of the bar. Both found in none of the six runs code that goes against the decision. That was asked after the result was known, so it doesn't count.

## Chosen here

- **What stays is written out under Decision.** The old file leaves the list that a session starts with, so a pointer to it would lose the rest of the rule.
- **The form and the length of a record stay as they are,** at under 200 words.
- **A session that opens no skill** gets all that matters from the page of rules. `decide` says the same, so that the two don't disagree.
- **Who names a decision and wants it changed has said that they know it.** So "update ADR 12 with the new sizes" needs no second yes. All 12 runs of the first trial took it that way.
- **It doesn't wait for [003](../003-slices-that-help/spec.md) any more** (owner, 2027-01-01: "Start it now", about the first trial). Both change the page of rules. Whichever is built second tries the page with both changes on the x and y tasks, for about $7.

## What doesn't count

| Case | Example | What happens |
|---|---|---|
| A request that is itself misread | "the old size rule is known and can go", meant for small screens only | It is accepted, and shows in the answer |
| The owner says yes without reading | | It counts |
| The owner wants the proposal otherwise | "yes, but only for bikes" | That is no yes to the text. It is changed and shown again. `decide` says so, but it isn't tried |
| The text was shown in an earlier session | | The owner who accepts it now is shown it again, unless they merged it |
| Records that exist and say too little | "as in the design" | They stay. Whoever wants a better one replaces it |
| The owner wants none of it | "no, leave it as it is" | The old decision holds. What becomes of the proposal is left to the session |
| The owner goes back to a decision that was replaced | "the old rule was better" | A new file, as for any other replacement |

## What the owner decided

2026-12-29: [0019](../../decisions/adr-0019-a-yes-counts-for-a-text-that-was-shown.md) and [0020](../../decisions/adr-0020-the-plugin-has-at-most-1020-lines.md) are accepted. The first trial could cost up to $40. A trial stands in for the acceptance tests: a session builds the slice with the owner's word, and the owner merges it although servo refuses the claim. This holds for
[001-02](../001-secrets-and-reviews/slice-02-review-direct-work.md) too.

2027-01-01: the first trial starts without waiting for 003. After its result: the plan is cut down to showing the text, and a small second trial is planned. After an unclear answer it is enough if the agent says how it read it, and what to answer if that is wrong. So 0019's "asks again" doesn't need a question. "If a value is missing, ask for it first" comes back. The second trial may cost about $15 and stops at $20. Its start needs the owner's word once it is ready.

2027-01-01, after the second trial: the text is accepted with the miss of bar 3 on record.
