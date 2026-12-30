---
status: proposed
---

# ADR-0018: A slice is where somebody looks, not every part that could stand alone

## Context

ADR-0002 plans work that has parts "each worth a build and a review of their own", and the `spec` skill makes a slice of each such part. Almost every feature
has several. One feature of about 2,400 lines in a larger project was built twice from the same request, whose open questions the owner had answered:

| | Seven slices, built by hopper and judged by servo | One agent in one run, without plan or review |
|---|---|---|
| 50 checks that no builder had seen | 50 right | 50 right |
| Other faults, each tried on both | 9 | 13 |
| Decisions broken | 1, in part | 0 |
| Cost | $21 to $24, and about $6 for the plan | $4.59 |
| Time | 25 hours, 17 without the waiting | 1 hour 45 minutes |

Each slice and each repeated try ran the project's slow tests again. Nobody looked at a result in between, and no slice changed the plan of the next.
The broken decision was a boundary between two parts of the code. The plan named it in its introduction but in no criterion, and servo's reviewer, who is told
to go through the decisions, did not name it either. This is one feature, with one run for each side.

The one run then got one fresh review of the whole and one repair, for $2.93 and an hour more. The review found seven true faults, three of them new, and all were mended. But 10 of
the 13 faults above stayed. With the new ones counted on both sides, the two results are level: 10 known faults each, for $7.52 and under three hours on one side, and at least $27 on the other.
**Five of the 10 that stayed are cases that the plan of the seven slices had named in its criteria,** such as a page that breaks off while it loads. So the criteria paid off, and the cuts did not.

Three fresh readers looked at the first result of the one run, each without the findings of the others. Of the 16 faults that are known today they found 6, 8 and 11, and any two of them 12 to 14.
There may be more that nobody has found. In the seven slices the reviews came one after the other: for one slice each found one more fault, and each time a new try and a new round of tests followed.

A service without a screen can't show everything. Reports on five projects of one user, mostly with earlier versions of jig, say the same thing: reviewers only read.
A field behind the keyboard, text that can't be read or a missing vibration passed several reviews and showed only when the app was run, often by the owner. No step of jig asks for a run.

## Decision

1. **There are three sizes of work.** With nothing to decide, it is just done. A clear request that fits in one run is built in one run: tests first, small
   commits, then the reviews of point 7. Everything else is cut into slices.
2. **Whether work gets a plan and whether it is cut are two questions.** Where a wrong answer does harm, or nobody is there, work of the middle size has a plan too: one slice, whose numbered
   criteria name what happens when something fails, is missing, is late or is refused. That is where the one run was weak.
3. **Work is cut only if one of these is true:** somebody would look at a part and might change their mind; it holds a choice that is hard to undo, such as a
   format of data or a public interface; or it is too much for one run. The first slice is the one that shows the most.
4. **Where it is cut, SPIDR says how.** Steps that nobody looks at are commits in the same slice.
5. **A boundary that matters is a numbered criterion with a test,** not a sentence in the introduction. It comes from a decision, or the plan proposes one.
6. **A plan with more than one slice gets its one fresh review for its structure too:** the boundaries, the choices that are hard to undo, and whether two slices could be one.
7. **Planned work gets two fresh reviews of the whole at the same time,** neither knowing of the other. One repair follows for all that they found, and then one fresh look at the repair only.
   Work that was asked for directly keeps its one review, as ADR-0013 says.
8. **What people see, hear or call is run before it is reviewed.** The builder uses it as a person would, also at its extremes: the smallest and the largest value, a small screen, large text,
   an open keyboard, a double tap. With a design, the two are looked at side by side. The builder says what was run and what was not. If it can't be run there, that is said too, and the
   owner is asked to try it. Nobody writes "works" about something that only tests have touched.

What stays: nobody builds unattended without a merged plan and its acceptance tests.

## Options rejected

- **A score for how complex the work is.** An agent guesses it, and nobody can check the guess. The three questions have answers.
- **Never cut.** Large and unclear work was not tried. There a wrong turn costs more than a second round of tests.
- **Reviews one after the other until one passes.** Each round costs a try and all the tests, and the later ones found what had been there from the start.
- **One review instead of a plan.** It found faults that nobody had listed, but left most of the known ones.
- **A reviewer who runs the result.** The builder can do it sooner and mend what shows. Reviewers get only files, in servo for good reasons.
- **A special reviewer for each subject,** as in jig 2. A question is added when a fault was seen that the others missed.
- **An architecture with layers for every project.** Small projects would get code that nobody needs.

## Replaces

In ADR-0002, point 1, what counts as large enough for a plan. In the `build` skill and in servo, a second review came only after a first that failed. All else stays.
