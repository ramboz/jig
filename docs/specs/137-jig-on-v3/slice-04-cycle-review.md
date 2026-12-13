---
status: DRAFT
---

## Slice 137-04 — Cycle review and the removal decision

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
   spec slice and bug fix merged to `main` during the cycle: its PR, whether its
   `jig-check` run checked evidence or found nothing to check, and whether it merged with
   an owner override (an admin merge, or a failing `jig-check` bypassed).
2. A reviewer that did not build the work scores each item on the rubric below, and
   scores the v2-era baseline picked by the rule below.
3. The report counts the incidents where a dropped protection would have mattered: a
   duplicate number, merged work redone, work on a stale base, two sessions on one slice.
   It also says how many PRs were open at once during the cycle (from GitHub's open and
   merge times), so a count of zero can be read: with no parallel work, the protection
   was not exercised.
4. The report answers ADR-0076 open question 1: which dropped skill, if any, should
   return as an add-on, naming the task where its absence cost something the rubric sees.
5. The report lists every v3 gap the cycle found, each filed as a GitHub issue or a spec,
   and says which must close before removal.
6. The owner's decision (remove v2 now, extend the cycle, or stop) is recorded with
   `decide` and cites the report. Slice 05 starts only on "remove".

## Rubric and baseline

Written in slice 03 (its AC 3), before the cycle starts.

**Check:** owner check. The slice stays `ready` until AC 6 is recorded; `build` then
marks it done.
