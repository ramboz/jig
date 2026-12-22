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

# Bug 051: governance-check-misses-quoted-path-names

## Symptom

The scaffolded `jig-governance` job leaves a protected file out of its report
when git quotes the file's name. A pull request that adds
`docs/decisions/adr-0099-é.md` is reported as touching no protected path.
G8 still requests a Code Owner review for the file, so this weakens the
report, not the merge control; on a repo where the author is the sole Code
Owner, nothing else names the file.

## Repro

Reproduced locally on 2026-12-22 (git 2.43.0, Python 3.13.18); not yet run
on a forge:

1. The job lists the changed set with `git diff --name-only
   origin/<base>...HEAD` (`skills/scaffold-init/governance.py:204`). With
   git's default `core.quotePath`, a name with a non-ASCII byte, a tab, a
   newline or `"` is printed quoted: a scratch repo adding
   `docs/decisions/adr-0099-é.md` prints
   `"docs/decisions/adr-0099-\303\251.md"`.
2. The embedded matcher anchors each glob at the start of the line
   (`re.match`, `governance.py:229`), so the leading `"` fails every glob:
   `_glob_to_regex` matches `docs/decisions/adr-0099-x.md` to
   `docs/decisions/**` and the quoted name to nothing.
3. A name containing a newline would also split into two lines, and the
   matcher's `.*` does not cross a newline.

## Evidence

- ADR-0082 (Proposed) round-5 frame review named the quoting miss; the
  round-6 revision of spec 148-02 renders `git diff --name-only -z
  --no-renames`, NUL-splits in the matcher, matches with `re.DOTALL` and
  escapes control characters in the log (a raw newline in a name could
  otherwise start a workflow-command line such as `::stop-commands::`).
- Separate from bug 050 (the job runs in the PR's workspace): a fully
  isolated job still misses these names.

Fix direction: spec 148-02 owns the fix, with bugs 049, 050 and 052, using
the rendering described above.

## Hypotheses

<!-- Anti-anchoring: >=2 candidates, mark the leading one. Any Markdown
     list works (-, *, +, or 1.); the gate counts top-level items only
     (indented sub-bullets are notes, not hypotheses). -->
- [ ] H1: GitHub's runner sets `core.quotePath=false`, so names print
  raw; falsify by running the *current* job on a forge with a non-ASCII
  protected path (148-02's DoR root-cause step). Even then git still quotes control
  characters and `"`.
- [x] H2 (leading): git's default quoting of the plain `--name-only`
  output defeats the anchored matcher; confirm by the local repro above.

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
