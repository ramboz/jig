---
status: draft
---

# 003: Slices only where they help

## Why

See [0018](../../decisions/adr-0018-a-slice-is-where-somebody-looks.md), which is proposed. It rests on one feature. So the new rules are tried on a second one first, and jig changes for
everybody only if they hold.

## Step 0: was it the plan or the cutting?

0018 recommends a full plan that is built in one run. That has never been tried. So the first feature is built three more times, in one run each and without reviews: twice with its original plan, uncut,
and once without a plan. The earlier results don't count in the comparison, as the list of known faults was made from them.

The faults of each result are counted, the known ones by a script and new ones by a fresh reader. **The plan helps if both runs with it have at least a third fewer faults than the one without,** and
none has more wrong "all fine" answers. If one of them has as many or more, 0018 loses its point on criteria. In between it is undecided. The limit is $24.

## Step 1: a trial, before anything changes here

A second feature is built in the same larger project, by the new rules. They go only into that run. The released plugin stays as it is.

1. The plan answers the three questions of 0018 in writing. Its criteria name what happens when something fails, is missing, is late or is refused. Two slices are expected, and the first is something that the owner can try on real pages.
2. The first slice is built in one run. Two fresh reviewers read the whole at the same time, neither knowing of the other. One repair follows, and one fresh look at the repair only. **The owner tries it, and what they change in the plan is written down,** also if it is nothing.
3. The second slice is built in the same way.
4. A fresh reader who doesn't know how it was built looks for faults and broken decisions. Each fault is tried before it counts.

The builder runs each slice against real pages before the reviews (point 8 of 0018), and says what was run. This feature has no screen, so the trial can't show whether that point helps. **For that, one piece of work
in a project with a screen is needed,** built by the same rules: faults that only a run shows are counted, and who found them, the builder or the owner. It comes before the change in jig.

**It holds if all of these are true:**

| What | Bar |
|---|---|
| Cost, with plan, reviews and repairs | at most $15, half of what seven slices cost |
| Waiting left out, from start to finish | at most 6 hours, a third of the 17 before |
| Decisions broken | none |
| Faults that say "all fine" wrongly | at most 2 (4 and 5 before) |
| Other faults | at most 4 (5 and 8 before) |

**It changes the rules again if:**

- the owner looks at the first slice and nothing changes. Then two slices were one too many, and the first question is too soft;
- a run gets lost, stops half-way or reaches its limit. Then the middle size ends earlier than thought;
- the check of the plan's structure finds nothing that mattered later. Then point 6 of 0018 goes;
- the second review adds nothing that the first didn't find, in both slices. Then one is enough;
- most of the faults that are left are cases that no criterion had named. Then writing criteria needs more help than a sentence in the skill.

The second feature is another one than the first, so the numbers can be compared only roughly.

## Step 2: the change in jig, if the trial holds

One slice, [003-01](slice-01-three-questions.md), which stays `draft` until then:

- `v3/lean/RULES.md`: the first two rules ask the three questions, in place of counting parts.
- the skill `spec`: when to load, step 3 (where to cut), step 4 (a boundary is a criterion, and so is each way to fail) and step 6 (the structure of the plan).
- the skill `build`: the result is run before the reviews, then two reviews at the same time, one repair, one look at the repair. The skill `fix` asks for the run too.
- 0018 is accepted by the owner, and [0002](../../decisions/adr-0002-a-plan-for-large-work-or-when-asked.md) says what it lost.

**The plugin is at its limit of 1,000 lines ([0015](../../decisions/adr-0015-the-plugin-has-at-most-1000-lines.md)).** New text takes the place of old text where it can. If it needs a few lines more, the owner is fine with that (2026-12-29):
the plan then brings a decision with the new number, and the owner's test for the limit changes with it. Before the release the changed text is tried with real sessions: the short and the long lists of earlier trials, and one request
of the middle size that must not be cut.

## What it needs from the other tools

- **hopper: the limits for one try.** The one run took 104 minutes and $4.59. The limits in that project were 60 minutes and $1.50. They are settings, so nothing has to be built.
- **hopper: a try that runs out of time loses everything,** its commits too. That happened twice, for two hours. With larger slices it costs more. This is worth a plan of its own in hopper before large slices
  are built unattended.
- **servo: its limit for one review,** $0.60 so far, may be too low for a whole feature. The trial shows what one costs. The one review of a whole feature here cost $1.96, with the stronger model.
- **servo: two reviews at the same time.** Today it gives one for each state of a pull request. In the trial they are started by hand. If they hold, servo needs a plan of its own for it.

## Open questions for the owner

1. Which part of the second feature do you want to see first?
2. May the trial cost up to $15?
3. In which project with a screen can the run before the review be tried?

## What is not in it

- Running native apps with nobody present. hopper doesn't fit Android yet ([issue 382](https://github.com/ramboz/jig/issues/382)).
- Any change of what must stay in [the plan](../../lean/plan.md). Point 1 there speaks of large work and of SPIDR "where it makes sense", which still holds.
- Reviews by subject, such as speed or accessibility. The security review of [0013](../../decisions/adr-0013-a-review-of-every-change-of-code.md) stays.
- Faults in the two results of the first feature. They belong to that project.
