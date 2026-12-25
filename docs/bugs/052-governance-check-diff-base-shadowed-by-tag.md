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

# Bug 052: governance-check-diff-base-shadowed-by-tag

## Symptom

The scaffolded `jig-governance` job can be made to print "No protected paths
touched." for a pull request that touches protected paths, by a push that
touches no protected path: a tag named `origin/<base>` (for example
`origin/main`) pointing at the PR head. Anyone with write access can push
it, and no arming step protects tags.

## Repro

Reproduced locally on 2026-12-22 (git 2.43.0) with a bare "origin", a PR
branch adding `docs/decisions/adr-0099.md`, and a tag `origin/main` pushed
to point at the PR head; not yet run on a forge:

1. The job diffs by short name: `git diff --name-only
   origin/${{ github.base_ref }}...HEAD` (`skills/scaffold-init/governance.py:204`).
2. Git resolves `refs/tags/<name>` before `refs/remotes/<name>`
   (gitrevisions(7)), and a full-history checkout fetches tags. With the tag
   fetched, `git diff --name-only origin/main...HEAD` warns "refname
   'origin/main' is ambiguous", resolves the tag, and lists nothing.
3. `git diff --name-only refs/remotes/origin/main...HEAD` on the same clone
   lists `docs/decisions/adr-0099.md`.

## Evidence

- Found by ADR-0082's sixth frame review (2026-12-22). Separate from bug 050
  (the job runs in the PR's workspace) and bug 051 (quoted names): a fully
  isolated job with a NUL-split matcher still diffs against the tag.

Fix direction: spec 148-02 owns the fix, with bugs 049, 050 and 051. It
diffs against the fully qualified `refs/remotes/origin/$BASE_REF`, with
`BASE_REF` set in the step's `env:` (no `${{ }}` in the shell), never by
short name; its AC9 shadowing-tag fixture is the regression test.

## Hypotheses

<!-- Anti-anchoring: >=2 candidates, mark the leading one. Any Markdown
     list works (-, *, +, or 1.); the gate counts top-level items only
     (indented sub-bullets are notes, not hypotheses). -->
- [ ] H1: actions/checkout does not fetch tags pushed to the base repo
  into a `pull_request` run, so the tag never shadows; falsify on a forge
  by running the *current* job against a pushed tag (148-02's DoR
  root-cause step).
- [x] H2 (leading): the short-name diff base resolves a same-named tag
  first; confirmed by the local repro above.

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
