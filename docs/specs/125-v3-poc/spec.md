---
status: IN_PROGRESS
skill: spec-workflow
use_cases: [UC-1, UC-4, UC-7, UC-10, UC-14, UC-15]
---

# Spec 125: Jig v3 proof of concept

Jig may be easier to use with a smaller interface and the same useful checks.
This proof of concept tests that claim before changing the product. A thinner
interface could reduce operating effort; it could also hide steps people need.

**Start or resume:** [tasks.md](tasks.md). That is the work list and authority
for what can happen next. [plan.md](plan.md) holds the draft execution/check
contracts. No replay driver, frozen grader or measured result is delivered by
this documentation setup.

> Number allocated locally on `v3-poc`, December 1, 2026, with
> `python3 skills/spec-workflow/workflow.py new v3-poc --no-push`.
> This is a provisional local number, not a reservation on `origin/main`.
> Reconcile collisions before integration. No reservation push was made.

## Context

[R-001](../../research/R-001-v3-poc.md) preserves two independent assessments,
official platform sources and five historical case drafts. Both assessments
support evolutionary simplification and disagree on how much to remove.
Neither establishes adoption demand or measured outcome improvement.

The [Shaper release](../../releases/v3-poc.md) remains `candidate`.
This spec drafts the experiment; it does not settle a new architecture,
supersede an accepted decision or claim a semver v3 release.

## Overview

Compare two profiles on the same host, model identities and in-task reviewer
policy:

- **A, current jig:** the selected existing behavior at
  `18afc406860a944d6bcd5d1d11bc7b7b1f89b4e4`, staged as a pinned runtime.
- **B, thinner defaults:** a smaller instruction/interface surface initially
  backed by that same deterministic check behavior. Its precise shape is a
  proposal for JIG to resolve after the first replay works.

First prove one H02 application replay on A with a trusted score and complete
receipt. Execution preflight, profile isolation, grader calibration and the
small external driver belong in that first end-to-end increment. Do not start
a broad baseline, profile prototype or trial matrix before it clears.

Update (December 3, 2026): the A trial ran on the installed jig 2.16.2 package snapshot (tree digest `d80803ea...`), not a runtime staged from `18afc406`; 125-02 compares against that snapshot. B's proposal is in slice 125-02.

The proposed pilot is H01-H04 x 2 profiles x 3 repeats = 24 scored trials.
Its size and decision tolerances remain proposals. H02 is development material.
H01, H03 and the H04/H05 family are provisionally held out from profile tuning.
H05 is a reserve from H04's family, not a fifth independent example.

## Required boundaries

The [plan](plan.md) defines the common check contracts, isolation and evidence
requirements. In particular:

1. Owner-approved limits and a frozen rubric/model/reviewer policy precede any
   paid call. Sol and Opus 5.5 are proposed roles, not verified available IDs.
2. Hidden grading and expected solutions sit outside candidate OS/filesystem
   authority. Worktrees alone do not provide that protection.
3. Keep the selected runtime outside H03-H05's edited source. Old source-tree
   skills/hooks must not shadow it or pre-fix the target behavior.
4. Preserve every attempt, failure, retry, intervention, exit and completion
   claim. Unknown usage/spend is null. Human minutes require real observation.
5. Use servo's standalone quality-gate boundary. Native servo agent-loop on
   Copilot is unsupported; no Claude fallback or implicit Auto selection.
6. Scored trials receive no hidden-test repair loop. Any frozen-input change
   creates a new experiment revision.

## Non-goals

No ground-up rewrite, runtime-language replacement, pure-skills/no-scripts arm,
deletion of safeguards, production packaging/version change, remote mutation
or live application service write. These cases cannot justify removing
concurrency or governance protections. No new ADR is warranted by setting up
an experiment.

## Current evidence

The setup shell has no standalone `copilot` on PATH. CLI selection,
permission/auth readiness and model availability remain unresolved. `.servo/`
and a v3-poc release signal are absent. The installed skill boundaries and
official CLI flags are recorded in [R-001](../../research/R-001-v3-poc.md).
None of that is evidence that a worker can run or a grader can score here.

## Assumptions

- **A1, unresolved:** an explicitly selected Copilot CLI/runtime can provide
  the required worker, reviewer and evaluator identities and evidence without
  silent fallback. Preflight must prove it or stop.
- **A2, unresolved:** an affordable isolated environment can keep hidden
  material outside candidate authority while running the production H02 path.
  The first slice must demonstrate that boundary.
- **A3, unresolved:** independent offline case checks and a human-approved
  rubric can distinguish a correct result, false completion and an environment
  failure. Calibration must establish this before scoring.

## Decomposition

SPIDR means Spike, Paths, Interfaces, Data and Rules; see the
[primer](../../spec-workflow/spidr-primer.md).
Use **Data/Paths** first: one external application case, then one paired profile,
then additional independent case families, then the approved repeated pilot
and report. Every slice produces an inspectable end-to-end result. No separate
parser, ledger-only or general research phase is needed. The first slice
retires execution risk inside the walking path rather than as an open-ended
spike with an invented time-box.

## Slices

- [125-01: one trusted H02 current-jig replay](slice-01-trusted-h02-replay.md)
- [125-02: one thinner-profile H02 comparison](slice-02-thin-h02-comparison.md)
- [125-03: additional independent case families](slice-03-case-family-expansion.md)
- [125-04: approved pilot and decision report](slice-04-pilot-decision-report.md)
