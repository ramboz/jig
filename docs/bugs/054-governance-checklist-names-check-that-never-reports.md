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

# Bug 054: governance-checklist-names-check-that-never-reports

## Symptom

The arming checklist that `scaffold-init` writes into an adopting project's
governance doc says "Require the `jig-governance` status check to pass before
merging" (`skills/scaffold-init/governance.py:287`). `jig-governance` is the
workflow's name (`:190`). Its one job is `protected-paths`, with no `name:`
(`:196`). If GitHub names an Actions check run after its job, as it appears
to, no check called `jig-governance` ever reports. An adopter following the
checklist then either cannot find the check to require, or requires a name
that never reports and blocks every pull request.

## Repro

Not yet run on a forge. On a scratch repository scaffolded by `scaffold-init`,
open a PR and read the check-run names it gets (`gh api
repos/<o>/<r>/commits/<sha>/check-runs`); then try to require
`jig-governance` in branch protection.

## Evidence

- Found by ADR-0082's tenth frame review (2026-12-23), from the generator's
  source.
- Before this record, spec 148-02 AC1 treated the job id as the name that
  matches; it now names the job `jig-governance`.

Fix direction: spec 148-02 owns the fix, with bugs 048 to 053. The rendered
job gets `name: jig-governance`, so the check the checklist names is the one
that reports; 148-02's DoR records the real check-run name before the build,
and whether the required check can be pinned to GitHub Actions as its source
(if so, the checklist says to pin it); AC4's static test pins the name.

## Hypotheses

<!-- Anti-anchoring: >=2 candidates, mark the leading one. Any Markdown
     list works (-, *, +, or 1.); the gate counts top-level items only
     (indented sub-bullets are notes, not hypotheses). -->
- [ ] H1: GitHub also lists a check under the workflow's name, so
  `jig-governance` can be required as written; falsify by reading the
  check-run names on a scratch-repo PR (148-02's DoR).
- [x] H2 (leading): the check run is named after the job (`protected-paths`),
  so the checklist names a check that never reports; confirm by the same
  probe.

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
