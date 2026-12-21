# Release Plan: jig v3 — skills-first, fewer scripts

## Status

`committed`

Committed on 2026-12-13 by the owner's explicit decision, given in the same request
that closed slice 132-03. The go it rests on is
[ADR-0075](../decisions/adr-0075-v3-poc-go-no-go.md), Accepted on 2026-12-09 as "go on
direction" (Option A) with two removal gates.

Allowed statuses: `candidate`, `committed`, `shipping`, `shipped`, `dropped`.
Do not move a plan from `candidate` to `committed` without an explicit user decision.
## Problem / Baseline

- Current baseline: jig 2.18.1 (origin/main 6ec0d264) has about 45.4K non-test lines under skills/ (7.9K of them SKILL.md), 12.5K under scripts/ and 10.6K under hooks/, plus about 87K lines of tests. Problem: the owner sees other harnesses going full skill with no scripts and asks whether jig is overdoing it with the scripts. Agents often skip a workflow they must remember to call: the v2 bug-fix skill loaded 0/4 times on a natural prompt (Stage 1), and the reduced arm recorded its evidence in the commit only 6/8 times (Stage 2). Why now: hosts now ship skills, hooks, subagents and sessions natively, so much of jig's orchestration duplicates the host. Keep the core principles: some determinism, execution proofs and extensibility.
## Appetite

- POC: Dec 10-19, before the end-of-December shutdown, with a cumulative stop of 1,050 credits for live runs (build and judge cost unknown, not zero). Full 3.0: about January to March, only if the POC passes. Fixed: the core principles; v2 stays usable on main until 3.0. Variable: which add-on skills come along, Codex live parity, and the migration depth.
## Solution Outline

- Smallest useful shape: a few short core skills, plus a small deterministic check of execution proofs that runs whether or not the agent remembers to call it. Proof lives in git, not in agent-maintained bookkeeping. Main path: an agent fixes a bug or builds a small feature without naming a skill, and the proof is checked without trusting the agent. Non-goals: new orchestration, a new harness, adopter-facing migration before the POC passes.

### Vertical Scopes (delivery order)

Ordered thinnest-demoable-path-first. Each scope must deliver end-to-end,
demoable value on its own (not "just the data model" / "just the parser").

1. Bug fix on v3 end to end: a natural-prompt bug fix in a fixture repo ends with a checked execution proof, and a fix without proof is refused (spec 132-01).
2. Small feature on v3 end to end: spec, build, independent review, with the proof checked (spec 132-02).
3. Evidence that v3 holds: blinded comparison against v2 on fixtures, seeded faults and host probes, ending in a go/no-go ADR (spec 132-03).
4. Decisions and adoption on v3: record decisions and set up or migrate a v2 project (new spec, after the go).
5. jig dogfoods v3, v2 machinery removed from main, 3.0 released (new spec, after the go).
6. Beta reliability hardening from field use: stable `jig` command discoverability, robust `Jig-Review` trailer parsing/hints, clearer `covers:` semantics, and faster/progressive `jig check --turn` feedback.
## Risks / Rabbit Holes

- In-session enforcement is bounded: Copilot ends the turn after 8 consecutive blocks and a timed-out hook lets it end. Matters because in-session enforcement is not a guarantee. Retirement: CI is the backstop (132-07 ran it live; it is not yet a hard one, because the workflow comes from the PR head, ADR-0075 risk 8). The host's 8-block cap was not isolated in 132-01 or 132-03; since 132-05, jig lets the agent stop after 3 consecutive blocks (except `SECRET_COMMITTED`; verified on Claude Code only) and leaves the rest to `jig check` and CI.
- Removed concurrency protections (claims, reservations) are an accepted risk, not proven unnecessary. Retirement: owner accepts explicitly at the ADR; revisit if duplicate work recurs.
- Small samples (2 reps per cell) make the POC directional. Retirement: fixed thresholds and kill criteria before any run; no tuning and re-running.
- CI teeth re-run needs a runnable test environment. Retirement: where none exists, teeth falls back to attested, disclosed.
- `jig check --turn` can feel opaque/slow in large repos, and trailer parsing/coverage rules can fail in ways users read as brittle. Retirement: add progress/fast-path feedback and tighten parser/error hints before broad rollout.
## No-Gos

- Drop the core principles: determinism, execution proofs, extensibility.
- Build a new harness, runner or orchestration layer for the POC.
- Ship a router or a shorter front page over the same v2 process and call it simpler.
- Remove v2 from main before the POC passes and the ADR is accepted.
- Count unknown cost as savings.
## Cutline

### Include

| Item | Evidence | Rationale |
|---|---|---|
| Scopes 1-3 (POC) | Stage 1/2 bug-fix runs | Prove or kill the hypothesis before any migration cost |
| Scope 4 (decisions and adoption) | Built in spec 133: `decide` (133-09) and `adopt` (133-10) | The go was accepted ([ADR-0075](../decisions/adr-0075-v3-poc-go-no-go.md)) |
| Scope 5 (jig on v3, v2 machinery removed, 3.0) | Go accepted (ADR-0075); 132-07 ran the A-4 and live-CI probes behind its two v2-removal gates | [Spec 137](../specs/137-jig-on-v3/spec.md) (approved 2026-12-14; slices 01, 02 and 03 built; re-planned on 2026-12-20 by [ADR-0086](../decisions/adr-0086-v3-replaces-v2-on-main-at-3-0.md): built on `v3-poc`, with a `jig upgrade` command for v2 projects (slice 08), then lands on `main` as 3.0); the release check also requires jig's own work on v3 for a release cycle before v2 is deleted |
| Claude Code and Codex live parity | 132-05: Claude Code parity met; Codex works, with named gaps | Owner conditions 3 and 4 of the conditional go |
| Beta reliability hardening (scope 6) | Field findings from live use: missing `jig` discoverability; trailer paragraph/format sensitivity; `REVIEW_COVERS` surprise on historical bug IDs; slow/opaque turn checks | Directly reduces friction and "false-brittle" failures while preserving proof gates |

### Defer

| Item | Evidence | Rationale |
|---|---|---|
| _None now_ | Scopes 4-5 and Claude/Codex parity moved to Include after the go | |

### Split

| Item | Evidence | Rationale |
|---|---|---|
| _None yet_ | | |

### Risk-First

| Item | Evidence | Rationale |
|---|---|---|
| Enforcement without agent-called gates (scope 1 probes) | Settled by the go ([ADR-0075](../decisions/adr-0075-v3-poc-go-no-go.md), Accepted 2026-12-09): `jig teeth` ran before the first stop in 8/8 v3 bug runs (A1a; v2 natural-prompt baseline 0/4); E1 passed (8/8 bugs, 4/4 features with `jig check --pr`); P1 met with named risks. Stage 1 had shown 0/4 natural skill activation | Retired: the shape held. The hooks layer's own value was not shown (row L), so enforcement rests on `jig check` and CI, which is not yet a hard backstop (see Risks) |

## JIG Handoff

- Spec 132-v3-poc on branch v3-poc owned the architecture, the POC design, thresholds and scopes 1-3 (slices 132-01..03), plus follow-on slices 132-04..08 (conditional-go fixes 132-04 and 132-05, host-harness leverage 132-06, removal-gate probes 132-07, installable plugin 132-08). It is DONE: the go is [ADR-0075](../decisions/adr-0075-v3-poc-go-no-go.md) (Accepted) and the architecture is [ADR-0076](../decisions/adr-0076-v3-architecture.md). Scope 4 was built in spec 133; scope 6 landed as spec 135 and fixes on v3-poc. Scope 5 is [spec 137](../specs/137-jig-on-v3/spec.md), approved 2026-12-14. Draft spec 131 (reduced bug-fix workflow, unmerged branch) is superseded by this release.

### Architecture appetite

A leanness ceiling jig reads before drafting specs. Appetite / no-gos /
spike pointer only — shaper never names an ADR, module boundary, mechanism,
or design; jig decides those. This is the prospective half; jig's
leanness/YAGNI review lens is the retrospective complement, enforced at jig
review — not here.

- Investment posture (upper bound — "at most", never "at least"): At most about 2K non-test lines of deterministic code for the bug and feature paths (hard stop at 3K); core skill instructions at most about 150 lines each.
- Over-investment no-gos (over-builds to refuse): Per-host generated trees and drift scripts.; A stored status board or a multi-state lifecycle state machine.; Tests that pin SKILL.md wording.
- Spike (architectural risk to retire early): Whether execution proofs can be enforced on Copilot CLI without the agent having to call a gate (spec 132-01 probes, 132-03 runs). Retired by the go ([ADR-0075](../decisions/adr-0075-v3-poc-go-no-go.md)); see the Risk-First row.
## Release-Check Criteria

- Spec 132 thresholds Q1, E1, A1, P1, C1-C3 pass on the pre-registered runs.
- v3 architecture ADR accepted by the owner, with the named risks accepted explicitly.
- Test-breadth rubric item for the v2-removal comparison ([ADR-0076](../decisions/adr-0076-v3-architecture.md) §5): the change's tests cover the edge cases named in the report or the ACs, not only the reproduction.
- jig's own work runs on v3 for at least one release cycle before v2 machinery is deleted.
  - Cycle started 2026-12-21 at `v3-poc` 79d0a57b (#341), its tip when the owner armed the
    `jig-v3` ruleset on `v3-poc` (15:26 UTC): `jig-check` required and up to date, code-owner
    review, squash only, no force-push or deletion; the owner may bypass on pull requests only
    (spec 137 slice 03 AC 4). It ends at
    `v3.0.0-rc.1`, cut once slice 08 has merged (spec 137 decision 1).

_Last shaped: 2026-12-13_
