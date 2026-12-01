# Release Plan: Jig v3 proof of concept

Jig's checks may still be useful even if the default workflow asks people to
manage too much process. This candidate tests a thinner interface before any
product rewrite. The tradeoff is less visible process with the same initial
checks; the experiment must show whether outcomes and handoffs survive.

**Start or resume:** [spec 125 work list](../specs/125-v3-poc/tasks.md).

## Status

`candidate`

The branch/release name `v3-poc` is an experiment label, not a semver v3 shipping
claim. Documentation setup does not commit this release or authorize trials.
Only the owner can change that status.

## Problem / Baseline

Jig may ask people to manage more process than they need.
The owner wants to explore simplifying it while retaining useful deterministic
checks. A pure-skills/no-scripts replacement is outside the chosen comparison.
We need evidence about delivered work and operating effort before subtracting
behavior or choosing a new architecture.

The source snapshot is
[`18afc406860a944d6bcd5d1d11bc7b7b1f89b4e4`](https://github.com/ramboz/jig/tree/18afc406860a944d6bcd5d1d11bc7b7b1f89b4e4).
[R-001](../research/R-001-v3-poc.md) preserves two independent reviews:
GPT-6.1 Sol favors a smaller entry point with the governed path retained;
Claude Opus 5.5 proposes more aggressive subtraction and optional machinery.
Both support evolutionary simplification and reject an unproven rewrite.
They differ on how much to remove.

Those are source-grounded assessments, not outcome data. Neither establishes
external adoption demand, onboarding benefit, human correction time or a
measured quality/cost improvement. The extracted historical cases are replay
drafts, not baseline scores.

## Appetite

- **Time and attention:** TBD. Scope is variable; no invented deadline or
  effort budget is implied by four slices.
- **Spend:** TBD. This assignment covers documentation setup only. No paid
  worker, reviewer or evaluator call is authorized by the plan.
- **Execution limits:** owner approval must name the batch, attempts/calls,
  wall time, concurrency and treatment of unknown native spend. A hard USD
  requirement blocks unpriced execution.
- **Pilot:** 4 cases x 2 profiles x 3 repeats = 24 scored trials is a proposed
  directional sample. Size, practical tolerances and observation needs remain
  TBD. A one-trial approval does not approve the pilot.

## Solution Outline

Compare current jig with thinner defaults initially backed by the existing
deterministic checks. Keep host, worker/reviewer identities and review policy
the same across profiles. Proposed worker Sol and evaluator Opus 5.5 are not
verified available IDs or a frozen rubric.

First prove one H02 application replay on current jig with a trusted score and
complete state/usage receipt. Retire execution, isolation and scoring risk
inside that path. Broader baselines, a profile prototype and the matrix wait.

### Vertical Scopes (delivery order)

Each scope produces an inspectable end-to-end result:

1. [125-01](../specs/125-v3-poc/slice-01-trusted-h02-replay.md): one isolated
   H02 current-jig candidate, trusted score and receipt after offline proof.
2. [125-02](../specs/125-v3-poc/slice-02-thin-h02-comparison.md): one thinner
   H02 comparison using the same checks, host, models and reviewer policy.
3. [125-03](../specs/125-v3-poc/slice-03-case-family-expansion.md): complete
   replay-to-score paths for the remaining independent families, with no
   profile-tuning exposure to their hidden checks.
4. [125-04](../specs/125-v3-poc/slice-04-pilot-decision-report.md): only the
   approved repeated pilot and a receipt-backed decision report.

## Risks / Rabbit Holes

- **Execution, unresolved:** standalone `copilot` was absent from the setup
  shell PATH. CLI selection, permission/auth readiness and actual model
  identities need preflight. An ID pin cannot freeze server-side behavior.
- **Isolation, unresolved:** worktrees alone cannot hide graders, solutions,
  personal configuration or future Git history. Self-hosted jig tasks also
  risk loading the very machinery under comparison or pre-fixing the target.
- **Scoring, unresolved:** independent case fixtures, calibration and rubric
  freeze are unbuilt. A model's completion claim is insufficient evidence.
- **Appetite, TBD:** small replay glue can grow into a general experiment
  platform. Stop at the bounded comparison; unknown spend needs a real limit
  policy before launch.
- **Interpretation:** H02 is development material; H04/H05 are one family.
  The tooling-heavy sample does not establish broad adoption or justify
  removing concurrency/governance protections. Human minutes need observation.
- **Host support:** installed servo refuses native agent-loop on Copilot.
  Standalone quality-gate is the supported external-driver boundary; that
  driver remains unbuilt. No silent host/model fallback.

## No-Gos

- No ground-up rewrite, new runtime language or pure-skills/no-scripts arm.
- No deletion or bypass of safeguards, including concurrency/governance checks.
- No production packaging/version change, remote mutation or live service/
  account operation in the experiment.
- No paid launch without explicit limits and rubric/model/reviewer freeze.
- No candidate access to hidden grading or future solutions; no hidden-test
  repair loop, selective success-only retries or invented usage zeroes.
- No silent Auto/model/host fallback or unsupported Copilot loop claim.

## Cutline

### Include

| Item | Evidence | Rationale |
|---|---|---|
| Two profiles with existing checks initially retained | Owner's confirmed direction; R-001 | Tests the interface question without deleting behavior first |
| One trusted H02 current-jig path first | 125-01 / C1-C3, future evidence | A broad comparison is not credible until execution and grading work |
| Frozen comparison and complete accounting | 125-02 to 125-04 / C4-C6, future evidence | Makes failure, false completion and effort visible |

### Defer

| Item | Evidence | Rationale |
|---|---|---|
| Production adoption and multi-host rollout | No adopter/host-equivalence evidence | A successful pilot only supports the next decision |
| Additional cases and H02 staged hold probe | Extracted drafts, not built fixtures | Expand only if evidence and appetite warrant it |
| Human usability conclusions | No observed people/minutes | Model proxies cannot supply this evidence |

### Split

| Item | Evidence | Rationale |
|---|---|---|
| H02 current path, then paired profile | 125-01 then 125-02 | Risk retirement precedes profile investment |
| Other independent families, then repetitions/report | 125-03 then 125-04 | Keeps each increment demoable |
| H05 reserve stays with H04's family | Case provenance in R-001 | Avoids leakage and inflated sample size |

### Risk-First

| Item | Evidence | Rationale |
|---|---|---|
| Offline execution/isolation and grader controls | 125-01 / C1-C2, unbuilt | Reject unsafe or unscoreable execution before a paid call |
| Exactly one approved current-jig replay | 125-01 / C3, unbuilt | Proves the full candidate-to-score path before expansion |
| Owner limits and freeze | Open O1/O2 in tasks.md | Prevents a draft plan becoming launch permission |

## JIG Handoff

[Spec 125](../specs/125-v3-poc/spec.md) contains four DRAFT slices.
[Start or resume](../specs/125-v3-poc/tasks.md) carries dependencies, draft
check contracts, owner gates and stop/report rules. JIG resolves the reversible
implementation proposals in [plan.md](../specs/125-v3-poc/plan.md); no architecture
decision is claimed here.

The next safe step under a later implementation assignment is offline 125-01
preparation after normal spec/frame review. Paid work waits for O1/O2; the
matrix also waits for O3. No lifecycle review or implementation has occurred.

### Architecture appetite

- **Investment posture:** at most a bounded proof of concept. Time and spend
  ceilings are TBD; no production architecture investment is committed.
- **Over-investment no-gos:** no ground-up rewrite, new runtime language or
  speculative platform work.
- **Early risk pointer:** [first replay risk retirement](../specs/125-v3-poc/slice-01-trusted-h02-replay.md).

## Release-Check Criteria

Desired future evidence, currently **not evaluated**:

- Required JIG slices complete with real independent review and reconciliation
  evidence; no documentation status stands in for implemented behavior.
- A calibrated first current-jig H02 replay, trusted final candidate/score and
  complete receipts before profile/matrix work.
- Frozen comparable profiles and identities; preserved existing behavior and
  explicit false-completion/intervention findings.
- All assigned attempts accounted for, including failures, operating-role usage,
  independent scoring overhead and unknown prices.
- A report against approved tolerances that separates H02 development evidence,
  independent held-out families, model proxies and any observed human evidence.
- An explicit owner decision on what follows. No automatic shipping claim.

No `.servo/` directory or matching v3-poc servo release signal was found.
No servo runtime was scaffolded. Release-check criteria remain advisory until
the required execution evidence exists; missing signals mean **not evaluated**.

_Last shaped: 2026-12-01_
