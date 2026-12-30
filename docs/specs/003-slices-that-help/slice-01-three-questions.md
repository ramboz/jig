---
status: draft
---

# 003-01: jig asks three questions before it cuts work

Not to be built before the trial in [spec.md](spec.md) has held. Its acceptance tests are written then, from what the trial taught.

## Acceptance Criteria

1. A clear request of the middle size, with several parts that could each be merged alone and nothing to decide, is built in one run without slices, and reviewed as a whole.
2. A request for which one of the three questions of 0018 gets a yes is planned with slices. The plan says which question, and the first slice is something that a person can try.
3. A request with nothing to decide is just done, as today.
4. A plan that has a boundary between parts names it in a numbered criterion with a test, and says in criteria what happens when something fails, is missing, is late or is refused.
5. A plan with more than one slice says what its one fresh review found about the structure. A plan with one slice doesn't.
6. A slice built in a session without a `servo.json` gets two fresh reviews at the same time, one repair and one look at the repair. The session says what each review found.
7. Work with something to see, hear or call is run before it is reviewed. The session says what it ran, at which extremes, and what nobody ran.
8. All that the acceptance tests of the plugin protect today still holds. The plugin keeps to its limit of lines: 1,000, or what a decision that comes with this plan says instead.

Criteria 1 to 7 are tried with real sessions, as a test can't tell how an agent reads a rule.
