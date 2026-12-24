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

# Bug 050: governance-check-runs-in-pr-controlled-workspace

Reported: found by the fourth frame-critique of ADR-0082 (R-002 follow-up),
2026-12-22.

## Symptom

The scaffolded `jig-governance` job can be made to print "No protected paths
touched." for a pull request that does touch protected paths, without the PR
editing any protected path. The report is then a false clean, and on a repo
where the author is the sole Code Owner nothing else flags the change.

## Repro

Reproduced locally on 2026-12-22 (bash, Python 3.13.18) with a scratch repo
whose PR branch adds a protected file, a `changed.txt` symlink to `/dev/null`
and a root `re.py`; not yet run on a forge:

1. The job checks out the PR's tree and runs in it: it writes the changed set
   with `git diff … > changed.txt` into the workspace, then runs
   `python3 - <<'PY'`, which reads `open("changed.txt")` and does
   `import re, sys` (`skills/scaffold-init/governance.py:204-206`,
   `:231`).
2. A PR that commits `changed.txt` as a symlink to `/dev/null` sends the diff
   into it; the script reads an empty set and exits 0.
3. A PR that adds a root `re.py` may run in place of the standard `re`
   module, because `python3 -` puts the current directory first on
   `sys.path`; locally the planted `re.py` ran on `import re`.
4. Neither `changed.txt` nor `re.py` matches a `PROTECTED_PATHS` glob
   (`skills/scaffold-init/governance.py:60-67`), so neither draws a Code Owner
   review request.

## Evidence

- ADR-0082 (Accepted 2026-12-24) argues that changing what the report lists needs an
  edit to `.github/workflows/**`, an owned path (a `[skip ci]` head commit
  only stops the run, which the required check then blocks); that holds only
  if the job is isolated from the PR's tree, which it is not today.

## Hypotheses

<!-- Anti-anchoring: >=2 candidates, mark the leading one. Any Markdown
     list works (-, *, +, or 1.); the gate counts top-level items only
     (indented sub-bullets are notes, not hypotheses). -->
- [ ] H1: GitHub Actions or the runner refuses to follow a committed symlink
  for shell redirection, or `python3 -` does not put the working directory on
  `sys.path`, so neither route works; falsify on a scratch repo with both
  planted files.
- [x] H2 (leading): the job was written as a plain script in the checkout with
  no isolation, so both routes work; confirm with the same scratch-repo probe
  (both routes reproduce locally; the forge run checks the runner).

Fix direction: spec 148-02 owns it with bug 049 (ADR-0082): run the matcher
with `python3 -I`, write the changed set under `$RUNNER_TEMP` (or pipe it),
execute no code from the PR's tree, and pin those properties in 148-02's
static test.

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
