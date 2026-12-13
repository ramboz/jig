---
status: DRAFT
---

## Slice 137-03 — Cycle review and the removal decision

**Goal:** the owner decides from evidence whether v2 comes off `main`: how the cycle's
work went on v3, how it compares with v2-era work, and whether anything v2 protected
against happened.

v3 dropped several v2 protections on design argument, not measured lack of value
(ADR-0076, main tradeoff): number reservation, the session git-freshness nudge, claims,
the richer-skill channel and eleven skills. The POC's fixtures had one branch and one
session, so they never exercised those protections. A cycle with no incident only says
something if work actually ran in parallel during it.

**Acceptance Criteria:**

1. After the cycle ends, a report `docs/specs/137-jig-on-v3/cycle-review.md` lists every
   spec slice and bug fix merged to `main` during the cycle: its PR, and whether
   `jig-check` passed without an owner override.
2. A reviewer that did not build the work scores each one on a single rubric that
   includes ADR-0076 §5's item: the change's tests cover the edge cases named in the
   report or the ACs, not only the reproduction. The same reviewer scores an equal number
   of v2-era slices and bug fixes merged before 2026-12-08, as the baseline.
3. The report counts the incidents where a dropped protection would have mattered: a
   duplicate number, merged work redone, work on a stale base, two sessions on one slice.
   It also says how many branches and sessions ran at once during the cycle, so a count
   of zero can be read: with no parallel work, the protection was not exercised.
4. The report answers ADR-0076 open question 1: which dropped skill, if any, should
   return as an add-on, naming the task where its absence cost something the rubric sees.
5. The report lists every v3 gap the cycle found, each filed as its own bug or spec, and
   says which must close before removal.
6. The owner's decision (remove v2 now, extend the cycle, or stop) is recorded with
   `decide` and cites the report. Slice 04 starts only on "remove".

**Check:** owner check. The slice stays `ready` until AC 6 is recorded; `build` then
marks it done.
