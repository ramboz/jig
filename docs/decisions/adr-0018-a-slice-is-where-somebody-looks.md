---
status: proposed
---

# ADR-0018: A slice is where somebody looks, and quality comes from the review of the whole

## Context

ADR-0002 plans work that has parts "each worth a build and a review of their own", and the `spec` skill makes a slice of each such part. Almost every feature
has several. One feature of about 2,400 lines in a larger project was built five times from the same request, whose open questions the owner had answered. Two of the results were then reviewed and repaired:

| How it was built | 50 hidden checks | Faults | Of these, "all fine" and wrong | A decision broken in part | Cost | Time |
|---|---|---|---|---|---|---|
| Seven slices with a plan, 14 reviews | 50 | 13 | 6 | yes | $21 to $24, and about $6 for the plan | 25 hours, 17 without the waiting |
| The same plan in one run, no review | 50 | 18 | 8 | no | $4.55 | 1 h 51 |
| The same again | 50 | 17 | 8 | yes | $4.57 | 1 h 35 |
| No plan, one run, no review | 50 | 19 | 8 | no | $4.59 | 1 h 45 |
| The same again | 50 | 17 | 6 | yes | $4.48 | 1 h 57 |
| The first run without a plan, then one review and one repair | 50 | 13 | 5 | no | $7.52 | 2 h 45 |
| The second run without a plan, then two reviews at the same time and one repair | 48 | 13 | 7 | yes | $9.88 | 2 h 39 |
| The same, then a look at the repair and a second repair | 50 | 13 | 7 | no | $12.28 | 3 h 19 |

"Faults" are the causes, out of 31 that are known, each tried on every result. The list was collected from these results, so the numbers can be compared only roughly. What the last reviews found beyond it isn't counted here.
The single runs were all built by Sonnet 5.6. In the slices, Opus 5.6 took over after failed tries. What Opus does alone was not tried.

- **The plan didn't help by the bar that was set before the start,** a third fewer faults. It helped where it named a case, such as an error page in place of the page. But it also said how to do
  the hardest part, and listed what "doesn't count as a mistake". All three results with it have those faults. Without the cases that it allows, its two runs have 12 and 11 faults and the new run without it
  has 16, which is still short of the bar. This was looked at only afterwards.
- **Cutting was not shown to help.** The slices had 14 reviews and the single runs none, so the two can't be told apart. But nobody looked at a result in between, and no slice changed the plan of the next. Each slice and each repeated try ran the slow tests again.
- **One review and one repair took away a third of the faults** (19 to 13), for $2.93. That is one try on one result, and 5 wrong "all fine" answers were left, about as many as in the best run without a review (6). Reviewers find different things, but none of them finds all.
- **A second reviewer at the same time was not shown to help.** By the bars that were set before the start, at most 8 of the 17 faults and 3 of the 6 wrong "all fine" answers were to be left. It was 13 and 7, one of them new with the repair. Each reviewer found at least two real
  faults that the other hadn't, but neither found any of those six. It cost almost twice as much as one review with one repair, and ended with as many faults.
- **A repair brings faults of its own.** This one added 543 lines, at least two new wrong "all fine" answers, and broke two of the hidden checks. The project's own tests showed nothing. Only a fresh agent that looked at the repair alone found the causes, for $1.48.
  The two checks broke over a finding that its reviewer had marked as a matter of judgement.
  All these reviewers could run small scripts and try a fault. What one who only reads would find was not tried.
- **A second repair swapped faults for others.** It mended all five faults that the first had brought, and kept the decision that the first had put off. But two readers, who knew nothing of each other, found the same five new ones, and three of them are a wrong "all fine" answer.
  All five had been there before any review: the first repair had mended them, and the second brought them back. It took 23 minutes and $0.92, and each look about $1.25.
- **A decision that is written down isn't kept for that reason.** The request named the one that was broken, and three of five builds broke it. The reviews of the seven slices didn't name it. Readers who had to
  say for each decision whether it is kept, with its sentence and the place in the code, found it in both new results that broke it. That isn't sure either: of the last two reviewers, asked in the same way, one found it and the other wrote "kept". The repair then put it off into a list.

A service without a screen can't show everything. Reports on five projects of one user, mostly with earlier versions of jig, say the same thing: reviewers only read.
A field behind the keyboard, text that can't be read or a missing vibration passed several reviews and showed only when the app was run, often by the owner. No step of jig asks for a run.

## Decision

1. **A clear request that fits in one run is built in one run, without a plan, also if it has many parts:** tests first, small commits, then the reviews of point 6. The agent judges whether it fits. What is known to fit is
   a change of about 2,500 lines, tests included, in about two hours. In doubt, it builds. If a run proves too long, it commits what works, and plans the rest.
2. **A plan is for four cases:** the work has to be cut (point 3), so much is open that only the owner can decide that a question or two won't settle it, it will be built with nobody there, or somebody asked for one. It says **what must come out**, also when something fails, is missing,
   is late or is refused, and not how to build it. An exception that goes against the request is an open question for the owner, never a line in a list.
3. **Work is cut only if one of these is true:** somebody would look at a part and might change their mind; it holds a choice that is hard to undo, such as a
   format of data or a public interface; or it is too much for one run. The first slice is the one that shows the most. SPIDR says how to cut. Steps that nobody looks at are commits.
   Several bugs in one report are cut only for these reasons too. Each keeps its own test that fails on the old code.
4. **A no-go that a test can check gets a test.** This holds for each decision in force that the work touches, and for a boundary between parts of the code. In a plan it is a numbered criterion, not a sentence in the introduction.
5. **A plan with more than one slice gets its one fresh review for its structure too:** the boundaries, the choices that are hard to undo, and whether two slices could be one.
6. **Slices, and requests with three parts or more, are reviewed, repaired once, and the repair is reviewed too.** A part is what `RULES.md` calls so today. Smaller work and fixes keep the review that they have, as ADR-0013 says.
   - **One fresh reviewer reads the whole** and answers three questions. Where does it give a wrong answer, above all when something fails, is missing or is unusual? Is each decision and convention that it touches kept or broken, one by one, with the sentence and the place
     in the code? Is it well made, and is there anything in it that nobody asked for? The reviewer is found in the order of ADR-0013, and a review skill gets the same questions.
   - **The builder tries each finding before it counts,** and repairs those that hold, with a test for each and as little code as will do. A decision that is broken is repaired, never put off. What the reviewer calls a matter of judgement isn't built: the owner is told. Only the reviewer may call it that, never the builder, and never something that worked before and now comes out differently.
   - **A fresh reviewer then looks at the repair only,** for faults that it brought and for what worked before. They get the earlier findings and what the builder did about each, and check that none was put off. Nothing is mended after that by itself.
   - **There it ends,** after one repair and two reviews. If something serious is still open, a slice stays `ready`. The owner is told what it is, and whether it was there before the repair, and decides: mend it, live with it, or change what is asked for.
     Serious is a wrong answer, a hang, a crash, a criterion not met, a decision broken, lost data or a security hole. Something smaller is only named, and the slice can be `done`. If a reviewer can't be started, the agent says so.
7. **What people see, hear or call is run before it is reviewed.** The builder uses it as a person would, also at its extremes: the smallest and the largest value, a small screen, large text,
   an open keyboard, a double tap. With a design, the two are looked at side by side. The builder says what was run and what was not. If it can't be run there, that is said too, and the
   owner is asked to try it. Nobody writes "works" about something that only tests have touched.

What stays: tests come first, and nobody builds unattended without a merged plan and its acceptance tests.

## Options rejected

- **A full plan for work of the middle size.** An earlier draft of this decision had it. It was tried, and missed its bar.
- **A score for how complex the work is.** An agent guesses it, and nobody can check the guess. The questions have answers.
- **Never cut.** Large and unclear work was not tried. There a wrong turn costs more than a second round of tests.
- **Two reviewers at the same time.** It was tried, and missed its bars. One reviewer with one repair ended with as many faults, for half the money.
- **Reviews until one finds nothing.** There is always something, and each repair is a risk. The seven slices had fourteen reviews, and ended with as many faults as one review of the whole and one repair.
- **A second repair without asking.** It was tried. Two faults traded against each other are a sign that something is to be decided, and an agent that goes on mending hides that.
- **The review ends with the repair.** It was tried. What the repair broke would have gone out as finished.
- **A review of the craft alone.** Nearly all the faults were wrong behaviour, which well-made code can have too.
- **A reviewer who runs the result in place of the builder.** The builder can do it sooner and mend what shows. A reviewer may try a fault with a small script where the host allows it. servo's can't, for good reasons.
- **A special reviewer for each subject,** as in jig 2. A question is added when a fault was seen that the others missed.

## Consequences

More faults may reach the review, as fewer pieces of work have a plan. With nobody there, servo and hopper go on in rounds, as many as the project allows. Whether that swaps faults too was not tried.
The reviews don't replace naming the cases that matter: six wrong "all fine" answers were found by neither of two reviewers.
**With a `servo.json`,** large clear work now comes as a direct request, which servo's reviewer doesn't read today. So servo changes first: its spec 059 reads large direct work too, asks for an answer for each decision, and has a later reviewer look for faults
that the repair brought. It has rounds already. Where a project has that turned on, the session leaves the reviews of large direct work to servo, as it does with slices, but only if the change reaches the number of lines from which servo reads it. All other direct work is reviewed in the session, as today.
Running the result was not tried on Codex and Copilot CLI.
This rests on one feature with a clear request, whose open questions somebody had found and answered beforehand. A request with questions that nobody noticed may well need the plan. It says little about work that grows beyond what was asked: by their size and the files they touched, none of the five builds did.

## Replaces

- **ADR-0002, point 1,** what counts as large enough for a plan: no longer that the parts are each worth a build and a review, but the cases of point 2. That a direct request is built directly stays, and so do its points 2 to 4, as changed by ADR-0019.
- **ADR-0013, point 1,** for slices and for requests with three parts or more: the review is followed by a repair and a review of the repair. How the reviewers are found (point 2) and the security review (point 3) stay. With a `servo.json`, slices and fixes are still left to servo (point 4), and so is direct work that is large enough for servo to read it in that project.
