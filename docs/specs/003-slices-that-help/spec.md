---
status: draft
---

# 003: Fewer slices, and a better review

## Why

See [0018](../../decisions/adr-0018-a-slice-is-where-somebody-looks.md), which the owner accepted on 2026-12-30. It rests on one feature of a larger project, built five times. So its main parts are tried first, and jig
changes for everybody only if they hold. **Until 003-01 is released, `RULES.md` and the skills say what a session does.** If a trial shows that a point doesn't hold, a new decision replaces it, unless the owner keeps it, as with point 7. **Not tried here:** a test for each no-go (point 4), and a large request built directly from start to finish with all the reviews. The sessions before the release have to show both. The bars are written down before a trial starts, and are not changed afterwards.

## What was tried: a full plan in one run (2026-12-30)

The feature was built three more times, in one run each and without reviews: twice with its original plan, uncut, and once without a plan. **The bar:** both runs with the plan have at least a third fewer faults than the one
without, and no more wrong "all fine" answers. **It was missed:** 18 and 17 faults with the plan, 17 without; 8 and 8 wrong "all fine" answers against 6. It cost $13.60.

So 0018 no longer asks for a plan for work of the middle size. What else the runs showed is in its context.

## What was tried: two reviews at the same time, and one repair (2026-12-30)

On the second run without a plan, with 17 known faults. Two fresh reviewers by Opus 5.6 answered the three questions of 0018, Sonnet 5.6 repaired once, and a fresh reviewer looked at the repair. It cost $6.89 and took 59 minutes. **It missed every bar that was set before:**

| What | Bar | Result |
|---|---|---|
| Known faults that are left | at most 8 of the 17 | 13, one of them new |
| Wrong "all fine" answers that are left | at most 3 of the 6 | 7, one of them new |
| The decision that this result breaks in part | found, and kept after the repair | found by one of the two, and still broken |
| New faults that the repair brings | none that say "all fine" wrongly | at least 2 |
| Hidden checks | 50 of 50 | 48 |

So 0018 has one reviewer in place of two, and a repair is no longer the end. The look at the repair named five faults, all new. Two wrong "all fine" answers and the cause of the two failed checks were confirmed.

## What was tried: a second repair, and a last look (2026-12-30)

On the result of that trial, with the five findings of the look and the decision that was put off. Sonnet 5.6 repaired. Then Opus 5.6 read twice at the same time: a last reviewer who knew the findings, and a second reader who didn't. It cost $3.24 and took 37 minutes. **One bar was missed:**

| What | Bar | Result |
|---|---|---|
| The two wrong "all fine" answers that the first repair brought | gone | gone |
| Hidden checks | 50 of 50 | 50 |
| The decision that was put off | kept | kept |
| New wrong "all fine" answers, found by either reader | none | 3, each found by both |
| Known faults | none that is new | none, 13 as before |

Two more faults reject a change that is right. All five had been there before any review, and the first repair had mended them. So the result is better than it was at the start, but the second repair moved faults more than it took them away.
As agreed beforehand, 0018 now ends after the look at the first repair, and what is open goes to the owner.

## Trial 1: a second feature, with somebody looking

The new rules go only into this work. The released plugin stays as it is.

1. The feature holds choices that only the owner can make, so it has a plan. It is agreed on beforehand that it is about as large as the first one. Two slices are expected, and the first is something that the owner can try on real pages. The plan says what must come out, and not how.
2. The first slice is built in one run, run against real pages, reviewed and repaired as 0018, point 6, says. **The owner tries it, and what they change in the plan is written down,** also if it is nothing.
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

## Trial 2: work with a screen

Neither feature has a screen, so they can't show whether running the result before the review helps (point 7 of 0018). One piece of work in a project with a screen is built by the same rules.

1. The owner writes down beforehand what they will try, at most ten things.
2. The builder runs the result, and writes down each fault before mending any. The first reviewer gets the state from before, so that it shows what reading would have found.
3. The owner tries their list on the finished result.

**It holds if the run shows at least two faults that the reviewer didn't find, and the owner finds fewer than the run did.** With fewer than three faults in all it says nothing, and is done once more. It stops at $10, and comes before the change in jig too.

### What came out (2026-12-30)

A feature of a web app: download all that you saved as one text file, and bring such a file back in. Sonnet 5.6 built, used and repaired it, in a fresh session each time, and Opus 5.6 reviewed. It cost $7.60 with everything. **It missed the first bar:**

| What | Bar | Result |
|---|---|---|
| Faults that using it showed and the reviewer of the same state didn't find | at least 2 | 1. It showed 3, and 2 of them were among the reviewer's nine findings |
| The owner finds fewer than that | fewer than 3 | not measured. The owner asked the session to try their list, and it knew the findings. All five points on it passed, and one new fault showed: on a narrow screen, a message can appear behind the bar at the bottom |

At least ten faults were known in the state that both looked at, so the trial counts. It was mostly about reading files, with little on the screen, and that reviewer looked at no picture of it.
**The repair brought faults again:** it mended five of the six main findings of the later review and a part of the sixth, and the look at it named five new faults, three of them serious.

**Point 7 of 0018 stays all the same.** The bar was measured against a reviewer who could run things. servo's never does, and many review skills only read. A decision that hands the step to the reviewer was proposed as 0021 and dropped by the owner the same day,
before it was published. The number isn't used again.

## What was tried: pictures for the reviewer (2026-12-30)

On the same feature, as repaired. A script took a picture after each of ten steps, only of what was visible, in a wide and in a narrow window. One fresh reviewer by Opus 5.6 got the 20 pictures, the list of steps and the request, but no code, and wasn't told of a fault. It cost $0.28 and took less than a minute.
**The bar:** it finds the message behind the bar at the bottom, which two sessions with a browser hadn't reported, and names at most two things that aren't faults. **It was met, just so:** it found the message. Of its two other findings one was wrong and one a matter of opinion. It said of both how unsure it was. A third point, marked as a doubt, wasn't counted. With it, the bar would have been missed.

- It was one try, and the page was scrolled to where the message is hidden, on purpose. A script shows a fault only if it takes a picture at that moment.
- The pictures said nothing about five of the 14 points of the request, such as a lost connection. So they come on top of reading the code, and not in its place.

So the reviewer gets pictures (criterion 14 of 003-01). servo's reviewer gets them with slice 04 of its spec 059.

## The change in jig, if trial 1 holds

**It is released after slices 01 and 02 of servo's spec 059, not before.** Slice 04, on pictures, can come later. Otherwise projects with a `servo.json` would plan less and get no better review for it (owner, 2026-12-30: "then we need to make sure to change it accordingly").

One slice, [003-01](slice-01-three-questions.md), which stays `draft` until then:

- `v3/lean/RULES.md`: the first two rules ask whether the work fits in one run and whether something in it is the owner's to decide, in place of counting parts. What a part is stays there, as the reviews go by it.
- the skill `spec`: when to load, step 3 (where to cut), step 4 (what must come out, and exceptions that go against the request) and step 6 (the structure of the plan).
- the skill `fix`: three bugs or more no longer go to `spec` for their number alone.
- the skill `build`: the result is run before the review, the reviewer gets the three questions, and the second reviewer looks at the repair. "Never a third time" stays. Large direct work gets the second reviewer too. With a screen, the reviewer gets pictures and all that the builder saw. The skill `fix` asks for the run too.

The plugin may have 1,020 lines ([0020](../../decisions/adr-0020-the-plugin-has-at-most-1020-lines.md)). The plugin has 1,001 now and plan 004 takes 7, so 12 are left for this. New text takes the place of old text where it can.
Plans [001](../001-secrets-and-reviews/slice-02-review-direct-work.md) and [004](../004-decide-shows-the-text/spec.md) change the same page or skills. 004 no longer waits for the trials here: whichever is built second tries the page of rules with both changes. Slice 001-02 says who reviews, and this plan says what
they are asked and what follows: whichever is built second takes over the text of the first.

Before the release the changed text is tried with real sessions, for at most $25: the short and the long lists of earlier trials, one large clear request, one that touches a decision which a test can check, and one with a screen. **What is expected changes:** the long list
was to be planned until now. By the new rules it is built directly, unless one of the questions gets a yes.

## What it needs from the other tools

- **hopper: the limits for one try.** The runs took 95 to 117 minutes and about $4.50. The limits in that project were 60 minutes and $1.50. They are settings, so nothing has to be built.
- **hopper: a try that runs out of time loses everything,** its commits too. That happened twice, for two hours. With larger slices it costs more. This is worth a plan of its own in hopper before large slices
  are built unattended.
- **servo: its limit for one review,** $0.60 so far, may be too low for a whole feature. The three reviews of a whole feature here cost $1.95 to $2.32 each, with the stronger model.
- **servo: its spec 059,** a draft. An answer for each decision, a later reviewer who looks for faults that the repair brought, large direct work is read too, and the reviewer sees pictures of the screen.
- **hopper or GitHub: somebody takes those pictures** from the commit that was pushed. Who does it is an open question there. Until then servo's reviewer has none.

## Open questions for the owner

1. May one more run show what Opus 5.6 does alone, without a plan, for at most $15? If it ends with about as few faults as a cheaper builder with a review and a repair, that is simpler.
2. Which part of the second feature do you want to see first, and may that trial cost $15, with a stop at $20?
3. May real sessions stand in for the acceptance tests of 003-01, as you settled for 001-02 and 004-01? They may cost up to $25.

**Settled by accepting 0018:** the list of what must stay asks for a plan for large work, and work is large if it has to be cut or doesn't fit in one run. A clear feature of about 2,500 lines has none.

## What is not in it

- Running native apps with nobody present. hopper doesn't fit Android yet ([issue 382](https://github.com/ramboz/jig/issues/382)).
- Any change of the text of what must stay in [the plan](../../lean/plan.md). What point 1 there means is settled above.
- Reviews by subject, such as speed or accessibility. The security review of [0013](../../decisions/adr-0013-a-review-of-every-change-of-code.md) stays.
- Faults in the results of the first feature. They belong to that project.
