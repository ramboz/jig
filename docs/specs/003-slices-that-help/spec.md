---
status: draft
---

# 003: Fewer slices, and a better review

## Why

See [0018](../../decisions/adr-0018-a-slice-is-where-somebody-looks.md), which is proposed. It rests on one feature of a larger project, built five times. So its main parts are tried first, and jig
changes for everybody only if they hold. **Not tried here:** a test for each no-go (point 4), and a large request built directly from start to finish with the new reviews. The sessions before the release have to show both. The bars are written down before a trial starts, and are not changed afterwards.

## What was tried: a full plan in one run (2026-12-30)

The feature was built three more times, in one run each and without reviews: twice with its original plan, uncut, and once without a plan. **The bar:** both runs with the plan have at least a third fewer faults than the one
without, and no more wrong "all fine" answers. **It was missed:** 18 and 17 faults with the plan, 17 without; 8 and 8 wrong "all fine" answers against 6. It cost $13.60.

So 0018 no longer asks for a plan for work of the middle size. What else the runs showed is in its context.

## Trial 1: two reviews at the same time, and one repair

On a result that exists: the second run without a plan, with 17 known faults. Nothing is built anew.

1. Two fresh reviewers read the whole at the same time, neither knowing of the other. Each answers the three questions of 0018, point 6. They see the request, the answers and the decisions, and no list of faults.
2. The agent that repairs tries each finding first, and says which ones don't hold. One repair follows for all that do.
3. One fresh reviewer looks at the repair only. What they find is written down and counted, and not mended.
4. The same script as before counts the faults, and the 50 hidden checks run again. A reader who doesn't know how it came about looks for faults that the repair brought. Each is tried on the result before the repair too.

| What | Bar |
|---|---|
| Known faults that are left | at most 8 of the 17. One review with one repair left 13 of 19 |
| Wrong "all fine" answers that are left | at most 3 of the 6 |
| The decision that this result breaks in part | found, and kept after the repair |
| New faults that the repair brings | none that say "all fine" wrongly |
| Hidden checks | 50 of 50 |

**It changes 0018 if:**

- the bar for the known faults or for wrong "all fine" answers is missed. Then point 6 says one review, and the draft says that a review doesn't replace naming the cases;
- one of the two reviewers found fewer than two true faults that the other didn't have. Then one is enough;
- the broken decision isn't found. Then going through the decisions one by one isn't enough, and point 4 has to carry it alone;
- the repair brings a wrong "all fine" answer, or a hidden check fails. Then the look at the repair has to come before the end, with a second repair.

About $6 is expected, and it stops at $8.

## Trial 2: a second feature, with somebody looking

The new rules go only into this work. The released plugin stays as it is.

1. The feature holds choices that only the owner can make, so it has a plan. It is agreed on beforehand that it is about as large as the first one. Two slices are expected, and the first is something that the owner can try on real pages. The plan says what must come out, and not how.
2. The first slice is built in one run, run against real pages, reviewed and repaired as in trial 1. **The owner tries it, and what they change in the plan is written down,** also if it is nothing.
3. The second slice is built in the same way.
4. Two fresh readers who don't know how it was built look for faults and broken decisions. Each fault is tried before it counts. The bars below are for each reader by themselves, as the first feature was read by one at a time.

| What | Bar |
|---|---|
| Cost, with plan, reviews and repairs | at most $15, half of what seven slices cost. It stops at $20 |
| Waiting left out, from start to finish | at most 6 hours, a third of the 17 before |
| Decisions broken | none |
| Faults that a reader finds and that say "all fine" wrongly | at most 2 (4 and 5, when the first feature was read in the same way) |
| Other faults that a reader finds | at most 4 (5 and 8) |

**It changes the rules again if:**

- the owner looks at the first slice and nothing changes. Then two slices were one too many, and the first question is too soft;
- a run gets lost, stops half-way or reaches its limit. Then "fits in one run" ends earlier than thought;
- the check of the plan's structure finds nothing that mattered later. Then point 5 of 0018 goes;
- a fault comes from something that the plan prescribed. Then "what, and not how" needs more than a sentence in the skill.

The second feature is another one than the first, so the numbers can be compared only roughly.

## Trial 3: work with a screen

Neither feature has a screen, so they can't show whether running the result before the review helps (point 7 of 0018). One piece of work in a project with a screen is built by the same rules.

1. The owner writes down beforehand what they will try, at most ten things.
2. The builder runs the result, and writes down each fault before mending any. The two reviewers get the state from before, so that it shows what they would have found by reading.
3. The owner tries their list on the finished result.

**It holds if the run shows at least two faults that no reviewer found, and the owner finds fewer than the run did.** With fewer than three faults in all it says nothing, and is done once more. It stops at $10, and comes before the change in jig too.

## The change in jig, if the trials hold

**It is released after servo's spec 059, not before.** Otherwise projects with a `servo.json` would plan less and get no better review for it (owner, 2026-12-30: "then we need to make sure to change it accordingly").

One slice, [003-01](slice-01-three-questions.md), which stays `draft` until then:

- `v3/lean/RULES.md`: the first two rules ask whether the work fits in one run and whether something in it is the owner's to decide, in place of counting parts.
- the skill `spec`: when to load, step 3 (where to cut), step 4 (what must come out, and exceptions that go against the request) and step 6 (the structure of the plan).
- the skill `fix`: three bugs or more no longer go to `spec` for their number alone.
- the skill `build`: the result is run before the reviews, then two reviews at the same time with the three questions, one repair, one look at the repair. The skill `fix` asks for the run too.

The plugin may have 1,020 lines ([0020](../../decisions/adr-0020-the-plugin-has-at-most-1020-lines.md)). Plan 004 takes 8 of the new ones, so 12 are left for this. New text takes the place of old text where it can.
Plans [001](../001-secrets-and-reviews/slice-02-review-direct-work.md) and [004](../004-decide-shows-the-text/spec.md) change the same page or skills. 004 waits for the trials here. Slice 001-02 says who reviews, and this plan says what
they are asked and how many there are: whichever is built second takes over the text of the first.

Before the release the changed text is tried with real sessions, for at most $25: the short and the long lists of earlier trials, one large clear request, and one that touches a decision which a test can check. **What is expected changes:** the long list
was to be planned until now. By the new rules it is built directly, unless one of the questions gets a yes.

## What it needs from the other tools

- **hopper: the limits for one try.** The runs took 95 to 117 minutes and about $4.50. The limits in that project were 60 minutes and $1.50. They are settings, so nothing has to be built.
- **hopper: a try that runs out of time loses everything,** its commits too. That happened twice, for two hours. With larger slices it costs more. This is worth a plan of its own in hopper before large slices
  are built unattended.
- **servo: its limit for one review,** $0.60 so far, may be too low for a whole feature. The one review of a whole feature here cost $1.96, with the stronger model.
- **servo: its spec 059,** a draft on the branch `plan/059-a-better-review`. An answer for each decision, two reviewers at once, and large direct work is read too. The first two wait for trial 1, and what brings nothing there is dropped.
- **hopper: room for two reviewers in the day's limit,** before a project sets servo to two. A small change.

## Open questions for the owner

1. **What must stay, point 1: is work "large" only if it doesn't fit in one run?** It asks for a plan for large work. By 0018 a clear feature of about 2,500 lines has none. Only you can say whether that keeps the point.
2. May trial 1 cost up to $8?
3. May one more run show what Opus 5.6 does alone, without a plan, for at most $15? If it ends with about as few faults as a cheaper builder with a review and a repair, that is simpler.
4. Which part of the second feature do you want to see first, and may that trial cost $15, with a stop at $20?
5. In which project with a screen can trial 3 run, for at most $10?
6. May real sessions stand in for the acceptance tests of 003-01, as you settled for 001-02 and 004-01? They may cost up to $25.

## What is not in it

- Running native apps with nobody present. hopper doesn't fit Android yet ([issue 382](https://github.com/ramboz/jig/issues/382)).
- Any change of the text of what must stay in [the plan](../../lean/plan.md). What point 1 there means is the first open question.
- Reviews by subject, such as speed or accessibility. The security review of [0013](../../decisions/adr-0013-a-review-of-every-change-of-code.md) stays.
- Faults in the results of the first feature. They belong to that project.
