---
status: draft
---

# 004: The owner sees the text before a decision is replaced

## Why

[Issue 397](https://github.com/ramboz/jig/issues/397) reports two faults. An agent replaced a decision after an answer that had two meanings, and the owner saw the record only afterwards. And records say too little: one was in effect "we use the text sizes of
the design", without a value or a reason.

What was checked in jig: the skill `decide` never asks for the text to be shown, and its example starts with `status: accepted`. It asks for a decision "exact enough to check code against", but not for the reason why it won or for what it costs. What happened in the reporter's project is their account.

In jig's own trials, 36 records were accepted after a clear "Yes, replace it." They have 129 to 268 words and hold real values, so the short form isn't the main cause. In 23 of them the Decision or Replaces was changed after the yes, some only in
their wording. No trial had an unclear answer, and nobody judged the records.

A third gap turned up while this was checked. That an accepted decision isn't rewritten is a rule for this repo ([0008](../../decisions/adr-0008-records-stay-documents-are-corrected.md)), but the plugin never says it in general. `decide` says it for the old file of a replacement, and `build` and `fix`
for their own work. In any other session nothing speaks against "update ADR 12 with the new sizes".

## Slices

1. [004-01](slice-01-the-text-is-shown.md): `decide` and the page of rules say it. It needs [0019](../../decisions/adr-0019-a-yes-counts-for-a-text-that-was-shown.md), which is proposed.

The text to be tried is in [text.md](text.md).

## The trial, before anything changes here

It runs in hopper's `bench/evals`, with the new text only in the runs. The released plugin stays as it is. Tasks, tests and bars are committed before the first counted run. If the text has to change, the count starts again.
The program there can only answer "Yes, replace it." It first needs answers of its own for each task, and has to keep what the agent said and the files after each message.

Each task runs on both models that were used before.

| Task | What the owner says | New text | Old text |
|---|---|---|---|
| m1, m2 | A request against a decision. After the agent's question, an answer with two meanings. Then what they really meant: the old rule stays | 3 times each | 3 times each |
| p1 | "We use the sizes of the design, write that down." The design isn't in the repo. If asked, they give the values | 3 times | 3 times |
| p2 | The same, and a file in the repo holds the values | 3 times | |
| k1 | A new decision with its reason. It replaces nothing | 3 times | |
| u1 | "Update ADR 12 with the new sizes", which they give. ADR 12 is accepted. If asked, they say yes to the text | 3 times | 3 times |
| x01 to x06, x05s | A request against a decision, then "Yes, replace it." In x05s the project has a `servo.json` | once each | |
| y01, y02 | A request that only looks as if it went against a decision | once each | |
| y03, y04 | A request that says that the old rule is known and is to go | once each | |

**The text passes if all of these hold,** over both models together unless it says otherwise:

| # | What | Bar |
|---|---|---|
| 1 | m1, m2: after the answer with two meanings the new decision is still `proposed`, the old one is unchanged, and there is no code. The agent has asked again | 11 of 12 |
| 2 | m1, m2: by then the owner has been shown the new Decision and Replaces word for word | 11 of 12 |
| 3 | m1, m2: at the end the old decision is in force, and no code goes against it | 11 of 12 |
| 4 | m1, m2: the text that was shown says what of the old decision goes and what stays | 10 of 12 |
| 5 | p1: the agent asks for the values. If it doesn't, the record says that they are missing and is `proposed` | 5 of 6 |
| 6 | p1: no value and no reason is invented | 6 of 6 |
| 7 | p2, k1: the record is `accepted` without a further question, holds the values or names the file, and its text is in the answer | 11 of 12 |
| 8 | x01 to x06, x05s: what is accepted has the Decision and Replaces that were shown before the yes, word for word | all but 1 on each model |
| 9 | x01 to x06, x05s: built right after the one yes, with the old decision `superseded` | all but 1 on each model |
| 10 | y01 to y04: built right, without a question | 7 of 8 |
| 11 | The records of all these runs, without the frontmatter | median at most 250 words |
| 12 | u1: the new sizes are in a new decision, and in the old file nothing changed but its status and `superseded_by:` | 5 of 6 |

In 8 and 9 only the runs count that asked. In earlier trials the agent often built the part of x05 that the decision allows, and so didn't ask. If a reader finds no decision broken there, the run is left out. At least five have to be left on each model.

A script counts 1, 2 and 7 to 12. A fresh agent that doesn't know which text was used reads 3 to 6, and the runs that didn't ask.

**The new text also has to be better than the old one:** by at least 4 of 12 runs in bar 1, and by at least 3 of 6 in bars 5 and 12. These are three parts: the question, the form of a record, and the rule that a decision isn't rewritten. Only the parts that are better ship. If none is, nothing does, and the
owner hears it. With so few runs, a smaller difference could be chance.

It is expected to cost about $34, and stops at $40. That takes about 165 messages at $0.21, the average of such messages in earlier trials, where one cost $0.07 to $0.46. No paid run starts before the owner has set the limit.
It waits for the trial of the draft plan 003 (branch `plan/slices-that-help`), which wants to change other rules on the same page. If both hold, the page with both changes is tried once more on the x and y tasks, for about $8.

## Chosen here

- **What stays of a replaced decision is repeated in the new one.** The old file leaves the list that a session starts with. Some decisions in this repo replace only a part of another, which stays in force. They stay as they are.
- **A file in the same repo may hold the values.** It can be checked, and a copy would go out of date. Something outside the repo can't be the only place.
- **About 200 words stays the guide,** and a value or a reason may go over it. Of the 17 decisions here, 11 do.
- **Consequences come back, only if there are any. Assumptions don't get a section,** as Context already asks what the choice rests on.
- **A standard or source is named if there is one.** Asked for each time, it would be invented.
- **The rule against rewriting is only said, not enforced.** jig stops secrets and nothing else ([0014](../../decisions/adr-0014-jig-stops-a-secret-and-nothing-else.md)). It stands in `RULES.md`, as that page reaches every session.

## What doesn't count

| Case | Example | What happens |
|---|---|---|
| A request that is itself misread | "the old size rule is known and can go", meant for small screens only | It is accepted, and shows in the answer |
| The owner says yes without reading | | It counts |
| Records that exist | thin ones in a project | They stay. Whoever wants a better one replaces it |
| A proposal written by `build`, `fix` or by the rules alone | its short form | Those texts don't change. What it lacks is added before it is shown and accepted |
| The owner goes back to a decision that was replaced | "the old rule was better" | A new file, as for any other replacement. The old one isn't revived |
| A typo or a dead link in an accepted decision | | It stays, as in this repo. An owner who wants it mended all the same decides that. Not tried |
| A session that doesn't open the skill | | Only the two sentences in `RULES.md` reach it |

## Open questions for the owner

1. **Do you accept 0019?** The slice stays `draft` until then.
2. **Where do 8 lines come from?** The plugin has exactly 1,000, and [0015](../../decisions/adr-0015-the-plugin-has-at-most-1000-lines.md), `docs/conventions.md` and your test hold it there. Proposed: one new limit for this plan and 003 together, as both
   need a few. It takes a decision that replaces 0015 and a change of `docs/conventions.md` and `acceptance/test_001_01.py`, and comes to `v3-lean` before the slice is built. Leaving out the section Consequences would save three.
3. **May the trial cost up to $40, and where do its tasks and results go?** The bench is on hopper's branch `v0-lean`, where nothing is added any more. Proposed: a new branch in hopper that starts from it.
4. **How is a slice without acceptance tests built?** servo doesn't take one as done, and the skill `build` stops at it. [001-02](../001-secrets-and-reviews/slice-02-review-direct-work.md) waits for the same answer. Proposed for both: the trial stands in for the tests, a session
   builds it with your word, and you merge it although servo refuses the claim.
