---
status: draft
---

## Slice 158-02 — Before and after, on the same work

**Goal:** the owner sees whether slice 01 saves time without letting more faults through, on the model in use now.

**Acceptance Criteria:**

1. The tasks, the number of runs, the model, the effort, the spending cap and the limits for "keep" and "revert" are written
   down and approved by the owner before the first run. They are not changed afterwards.
2. The same feature tasks are built with `build` as it was before slice 01 and as it is after it. At least one task has a
   criterion whose obvious implementation breaks an earlier one.
3. The runs name Opus 5.6 and one effort level. A run that used another model is left out and counted.
4. For each run the record gives: whole-suite runs by the builder, time, cost, whether `jig check --pr` passed, and faults
   that a hidden test found in the finished work. An unknown cost is written as unknown, never as zero.
5. The result is written down with the number of runs beside every figure, also when it speaks against slice 01.
6. If the "revert" limit is met, slice 01 is reverted. If the runs settle nothing, the record says so and the owner decides.
