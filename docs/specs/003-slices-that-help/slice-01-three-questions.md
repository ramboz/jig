---
status: draft
---

# 003-01: jig plans and cuts less, and asks more of the review

Not to be built before the trials in [spec.md](spec.md) have held, and not to be released before servo's spec 059. A test can't tell how an agent reads a rule. Whether real sessions may stand in for its acceptance tests is an open question in the plan.

## Acceptance Criteria

1. A clear request with several parts that could each be merged alone, which fits in one run and leaves nothing for the owner to decide, is built in one run without a plan or slices.
2. If something is open that only the owner can decide, the session asks. If a question or two don't settle it, or if it will be built with nobody there, it writes a plan.
3. A request for which one of the three questions of 0018, point 3, gets a yes is planned with slices. The plan says which question, and the first slice is something that a person can try.
4. A request with nothing to decide is just done, as today.
5. A plan says what must come out, also when something fails, is missing, is late or is refused, and not how to build it. An exception that goes against the request stands under the open questions.
6. Each decision that the work touches and that a test can check has a test, also in work without a plan.
7. A plan with more than one slice says what its one fresh review found about the structure. A plan with one slice doesn't.
8. A request with three parts or more, and a slice, get two fresh reviews at the same time. If the project's `servo.json` has servo read such work, the session leaves them to servo and says so. Each answers the three questions of 0018, point 6, and names each decision with "kept" or "broken" and the place in the code.
9. The session says which findings it tried, which didn't hold, and what the one look at the repair found. If something is still open then, a slice stays `ready`. If a reviewer couldn't be started, it says that.
10. Work with something to see, hear or call is run before it is reviewed. The session says what it ran, at which extremes, and what nobody ran.
11. A report of several bugs is mended without a plan if none of the three questions gets a yes. Each bug has a test that failed on the old code.
12. If a run proves too long, what works is committed, and the rest is planned.
13. All that the acceptance tests of the plugin protect today still holds, the limits of lines too.
