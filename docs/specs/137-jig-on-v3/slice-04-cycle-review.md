---
status: draft
---

## Slice 137-04 — Cycle review and the removal decision

**Goal:** the owner decides from evidence whether v2 is removed (on `v3-poc`, then from `main` at 3.0): how the cycle's
work went on v3, how it compares with v2-era work, and whether anything v2 protected
against happened.

v3 dropped several v2 protections on design argument, not measured lack of value
(ADR-0076, main tradeoff): number reservation, the session git-freshness nudge, claims,
the richer-skill channel and eleven skills. The POC's fixtures had one branch and one
session, so they never exercised those protections. A cycle with no incident only says
something if work actually ran in parallel during it.

**Acceptance Criteria:**

1. After the cycle ends, a report `docs/specs/137-jig-on-v3/cycle-review.md` lists every
   spec slice and bug fix merged to `v3-poc` during the cycle (ADR-0086): its PR, whether its
   `jig-check` run checked evidence or found nothing to check, and whether it merged with
   an owner override (an admin merge, or a failing `jig-check` bypassed).
2. A reviewer that did not build the work scores each item on the rubric below, and
   scores the v2-era baseline picked by the rule below.
3. The report counts the incidents where a dropped protection would have mattered: a
   duplicate number, merged work redone, work on a stale base, two PRs for one slice.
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

Written in slice 03 (its AC 3) and fixed before the cycle starts: neither changes after it.

**Rubric.** The reviewer scores each item 0 or 1 on every line below, from the merged diff,
its PR, the report or ACs it answered, and what happened after it merged.

| # | Line | 1 means |
|---|---|---|
| R1 | Correct | The change does what its bug report or ACs ask, and the reviewer finds no defect against them. |
| R2 | Proof | A bug fix has a test that fails on its base and passes with the fix. A slice has a test, or the check its slice names, for each AC that can be checked. |
| R3 | Test breadth (ADR-0076 §5) | The tests cover the edge cases named in the report or the ACs, not only the reproduction or the main path. If they name none, the reviewer writes down the edge cases the change plainly needs before scoring, and scores against those. |
| R4 | Independent review | Someone other than the builder recorded a verdict before the merge, on the tree that merged (or on one that differs only in status lines). |
| R5 | Scope | No unrelated change and no feature nobody asked for. |
| R6 | Records | A decision or deviation the work made is written where the next agent looks (the slice file, an ADR or a `decide` entry). |
| R7 | Held up | CI was green on the merge, and no later fix repairs it within its window. A cycle item's window runs from its merge to the cycle's end; its baseline item gets a window of the same length from its own merge. |

An item with a 0 on R1, R2 or R3 is a **quality miss**. The report gives, for the cycle and for
the baseline and separately for bug fixes and slices: the count, the mean score, each line's
total, and the quality-miss rate. It sets no pass mark: the owner decides (AC 6). One reviewer
scores both sides in one pass, not blinded: trailers and v2's records show each item's era anyway.

**Baseline.** One v2-era item for each cycle item, picked by this rule:

1. Candidates are the commits on `main`'s first-parent history up to the cycle's start
   (`main` is at 6ec0d264, v2 2.18.1, today), newest first, that closed a v2 bug record
   (`docs/bugs/`, to `DONE`) or a v2 spec slice (to `DONE`). No `v3-poc` commit is a
   candidate.
2. Skip a release PR (release-please's), a merge that changed no file outside `docs/`, and any
   merge that changed `v3/`.
3. For each cycle bug fix take the newest unpicked candidate bug fix; for each cycle slice, the
   newest unpicked candidate slice. A merge that closed several slices counts once, as a slice;
   one that closed a bug record counts as a bug fix, whatever else it closed. Cycle items are
   classed the same way (`Jig-Bug` makes a bug fix).
4. If a kind runs out, the report says how many it is short; nothing is substituted.

**Check:** owner check. The slice stays `ready` until AC 6 is recorded; `build` then
marks it done.

> Parked on 2026-12-26, was `ready`: the [lean plan](../../lean/plan.md) comes first. Look at it again after step 7.
