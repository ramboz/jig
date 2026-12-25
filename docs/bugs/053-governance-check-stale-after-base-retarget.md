---
status: REPORTED
tier:
severity:
claimed_by:
regression_test:
main_repro_checked_at:
main_repro_ref:
main_repro_result:
red_confirmed_at:
green_confirmed_at:
fix_class:
security_surface: true
escalated_to:
closure_schema: 1
---

# Bug 053: governance-check-stale-after-base-retarget

## Symptom

The scaffolded `jig-governance` job's result can describe a diff the pull
request no longer has. A PR opened against a branch other than the default
(say `stage`, which already carries a protected-path edit) gets a run that
diffs against `stage` and passes. If the author then changes the PR's base
to `main`, no new run starts, and the passed result stays on the unchanged
head commit while the real diff against `main` touches protected paths. No
protected-path edit and no skip string is needed.

## Repro

Not yet run on a forge. From the shipped job and GitHub's documented
defaults:

1. The job triggers on a bare `on: pull_request:` with no `types:`
   (`skills/scaffold-init/governance.py:192-193`).
2. GitHub runs a `pull_request` workflow with no `types:` only on the
   `opened`, `synchronize` and `reopened` activity types. Changing a PR's
   base fires `edited`, so no run starts.
3. Check results attach to the head commit, so the earlier result still
   reads as the check's result for the retargeted PR.

## Evidence

- Found by ADR-0082's eighth frame review (2026-12-22). Separate from bugs
  050 (workspace), 051 (quoted names) and 052 (tag-shadowed base): all of
  those change what one run lists; this one stops a needed run from
  starting.
- Under today's job, which fails on any protected path and is meant to be
  required (ADR-0051 checklist step 2), the retarget leaves a green
  required check on a PR that should be red.

Fix direction: spec 148-02 owns the fix, with bugs 049 to 052. The trigger
lists `types: [opened, synchronize, reopened, edited]`, so a base change
re-runs the job against the new base; AC4's static test pins the list, and
148-02's verification scenario adds a retarget step.

## Hypotheses

<!-- Anti-anchoring: >=2 candidates, mark the leading one. Any Markdown
     list works (-, *, +, or 1.); the gate counts top-level items only
     (indented sub-bullets are notes, not hypotheses). -->
- [ ] H1: GitHub re-runs or invalidates `pull_request` checks when a PR's
  base changes, despite the default activity types; falsify on a forge by
  retargeting a PR whose check passed against another base and reading
  whether a new run starts (148-02's DoR root-cause step).
- [x] H2 (leading): no run starts on `edited`, so the earlier result
  stands; confirm by the same forge probe.

## Root cause

## Repository closure inventory

<!-- Spec 091 / ADR-0037: pre-fix repository closure. Standard & gnarly
     bugs gate ROOT_CAUSED -> FIXING on substantive answers below. This
     is an effort-and-protocol standard, NOT a completeness proof: show
     the search you actually ran. A bare "none found" fails; record
     residual uncertainty as an assumption WITH the protocol behind it,
     applying the same enumeration standard as `## Root cause` (ADR-0052).
     Prefer a configured semantic index; the portable floor is targeted
     search + `git log`/`git blame`. -->

**Equivalent / convergent logic searched:**

**Relevant history inspected:**

**Affected call sites:**

**Reuse decision:**

## Fix class

## Fix

## Call-site closure

<!-- Spec 091 / ADR-0037: before REVIEWED, account for every site named
     in the inventory above as changed, tested, or intentionally left
     alone. Accounting, not mandatory widening. -->

**Disposition per affected site:**

## Already tried

## Regression test

## Proof

## Learning
