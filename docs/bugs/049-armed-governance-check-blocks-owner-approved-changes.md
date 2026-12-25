---
status: REPORTED
tier:
severity:
regression_test:
main_repro_checked_at:
main_repro_ref:
main_repro_result:
red_confirmed_at:
green_confirmed_at:
fix_class:
security_surface: false
escalated_to:
closure_schema: 1
---

# Bug 049: armed-governance-check-blocks-owner-approved-changes

Reported: found by the frame-critique of ADR-0082 (R-002 follow-up),
2026-12-21.

## Symptom

Once a project arms branch protection the way `<docs>/governance.md` tells it
to, no pull request that touches a protected path can merge, even after the
owner approves it. Every new ADR, every `CODEOWNERS` edit and every change to
`docs/conventions.md` or the governance workflow is blocked for good. The only
ways out are disarming protection or editing the workflow inside the PR it is
judging.

## Repro

Read from the scaffolded files; no forge needed:

1. The scaffolded job exits 1 whenever the diff touches a protected path, and
   takes no approval input (`skills/scaffold-init/governance.py:232-237`).
2. The arming checklist written into `<docs>/governance.md` requires that check
   to pass (step 2) and forbids bypass, admins included (step 4)
   (`skills/scaffold-init/governance.py:283-290`).
3. Together: a PR editing `docs/decisions/adr-NNNN-x.md` fails the required
   check, approval or not, and nobody may bypass it.

## Evidence

- ADR-0051 decided a job that "fails any PR whose diff touches a protected
  path **without owner approval**" (`docs/decisions/adr-0051-autonomy-governance-plane.md:97-98`).
  What shipped has no "without owner approval" half.
- Spec 148-02's verification step expects "PR editing an ADR fails the check"
  while the check is required, so the draft would have pinned the deadlock.

## Hypotheses

<!-- Anti-anchoring: >=2 candidates, mark the leading one. Any Markdown
     list works (-, *, +, or 1.); the gate counts top-level items only
     (indented sub-bullets are notes, not hypotheses). -->
- [ ] H1: GitHub treats a failing required check as overridable by a Code
  Owner approval, so there is no deadlock; falsify by arming protection on a
  scratch repo and trying to merge an approved protected-path PR.
- [x] H2 (leading): the check and the checklist were written separately and
  the approval half of ADR-0051's decision was never built, so an armed repo
  deadlocks; confirm with the same scratch-repo probe.

Fix direction decided by the owner on 2026-12-21 (ADR-0082): the governance
check becomes informational (it reports protected-path changes and exits 0 on
them), and Code Owner review is the control. On 2026-12-22 the owner added an
arming step, "Dismiss stale pull request approvals when new commits are
pushed", so a later push cannot ride on an earlier approval; and, after
`[skip ci]` was found to drop a check that is not required without trace,
kept the check required for presence, not content: a skipped run or a failed
diff blocks, a protected-path change does not. ADR-0051's checklist keeps
step 2 and has five steps in all; see ADR-0051 `## Amendments`. Spec
148-02 owns the fix: it renders the reporting job and the new checklist, and
its DoR runs the scratch-repo probe above.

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
