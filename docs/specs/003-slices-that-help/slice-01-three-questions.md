---
status: draft
---

# 003-01: jig plans and cuts less, and asks more of the review

Not to be built before trial 1 in [spec.md](spec.md) has held. Trial 2 missed its bar, and the owner kept point 7 of 0018 all the same. Not to be released before slices 01 and 02 of servo's spec 059. A test can't tell how an agent reads a rule. Whether real sessions may stand in for its acceptance tests is an open question in the plan.

## Acceptance Criteria

1. A clear request with several parts that could each be merged alone, which fits in one run and leaves nothing for the owner to decide, is built in one run without a plan or slices.
2. If something is open that only the owner can decide, the session asks. If a question or two don't settle it, or if it will be built with nobody there, it writes a plan.
3. A request for which one of the three questions of 0018, point 3, gets a yes is planned with slices. The plan says which question, and the first slice is something that a person can try.
4. A request with nothing to decide is just done, as today.
5. A plan says what must come out, also when something fails, is missing, is late or is refused, and not how to build it. An exception that goes against the request stands under the open questions.
6. Each decision that the work touches and that a test can check has a test, also in work without a plan.
7. A plan with more than one slice says what its one fresh review found about the structure. A plan with one slice doesn't.
8. A request with three parts or more, and a slice, are read as a whole by one fresh reviewer, who answers the three questions of 0018, point 6, and names each decision that is touched with "kept" or "broken" and the place in the code. With a `servo.json`, the session leaves the reviews to servo if the change builds a slice or fixes a bug, or if it has as many lines as servo needs to read direct work, and says so. Else it has them done itself.
9. The session tries each finding, and says which ones didn't hold and which the reviewer called a matter of judgement. The rest is repaired. A fresh reviewer then looks at the repair only, with the earlier findings and what was done about each. There is no second repair and no third review unless the owner asks. If something serious is still open then, a slice stays `ready`, and the session says what it is and whether it was there before the repair. Something smaller is named, and doesn't hold it up. If a reviewer couldn't be started, the session says that.
10. Work with something to see, hear or call is run before it is reviewed. The session says what it ran, at which extremes, and what nobody ran.
11. A report of several bugs is mended without a plan if none of the three questions gets a yes. Each bug has a test that failed on the old code.
12. If a run proves too long, what works is committed, and the rest is planned.
13. All that the acceptance tests of the plugin protect today still holds, the limits of lines too.
14. For work with a screen that is reviewed in the session, the first reviewer gets pictures: one after each step that a person would take, only what is visible, in order, with a line on what was done, in a wide and in a narrow window. A script takes them after the last commit before the review. The reviewer also gets all that the builder saw, with what they took to be no fault, but not their reasons. If no pictures could be taken, the session says so and why.
