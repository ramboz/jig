---
status: DRAFT
skill: spec-workflow
use_cases: [UC-4, UC-17, UC-20]
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on first use and link the term to docs/memory/glossary.md (or jig's lexicon). See docs/workflow.md "Self-defining vocabulary". -->

# Spec 125: Gate modes — off and enforce, per gate

> Reserved on 2026-11-21 via `workflow.py new --no-push` (local provisional —
> the number is not yet on `origin/main`).

## Overview

> Implements [ADR-0070](../../decisions/adr-0070-gate-modes-off-observe-enforce.md) (Accepted 2026-12-22). Investigation record: [R-002](../../research/R-002-claude-code-verification-assessment.md). **Status: recorded, not yet built** — the ADR is Accepted, so 125-01 can move past DRAFT through the normal review.

jig's refusing gates are on or off. Each is on by default and has one
deliberate escape, an env var such as `JIG_REVIEW_EVIDENCE_GATE=0`
([ADR-0011](../../decisions/adr-0011-spec-gate-model.md)), and spec 078 logs
when an escape is used. A project cannot set one gate's mode for itself, so a
new gate either ships enforcing, and its false positives land on adopters
first, or stays a nudge. The Claude Code team rolls their commit gate out
through an observe mode (R-002, item 11); jig protects adopters by shipping
new gates `off` and runs them at `enforce` in its own config (ADR-0070
defers `observe`, Option E).

This spec gives every CLI gate that can refuse two modes, `off | enforce`,
through one shared resolver and `scaffold.json` (the two hook gates keep
their env var only, D6), records refusals, reports
them for false-positive review, and lets a lifecycle transition pass one gate
with a written reason kept on the record. 129-01's refusals are written on
the slice record with the code identity the check saw, so `gate-stats` can
later estimate whether each stop was needed, in every clone. Defaults keep
today's behaviour exactly; a new gate ships `off`.
It is a mechanism for existing and future gates, **not a new gate**
([ADR-0055](../../decisions/adr-0055-leanness-lens-folds-into-existing-passes.md)).

### Gate inventory (probed 2026-11-21; line numbers re-checked 2026-12-21)

| Gate (config key) | Kind | Where it refuses | Escape today | Logs the escape today |
|---|---|---|---|---|
| `review-evidence` | CLI | `workflow.py:1168` transition, `adr.py:933` accept, `review_evidence.py:1011` bug evidence | `JIG_REVIEW_EVIDENCE_GATE=0` | transition only (`workflow.py:1175`) |
| `scaffold-precondition` | CLI | `workflow.py:4814` new, `adr.py:675` new | `JIG_SCAFFOLD_PRECONDITION=0` | no |
| `start-collision` | CLI | `workflow.py:5636`, `:5692` | `JIG_START_COLLISION_GATE=0` | yes |
| `cross-ref` | CLI | `workflow.py:5799-5806`, `:5874-5880`, `land.py:215` | `JIG_CROSSREF_GATE=0`, `--reopen` | yes |
| `bug-diagnose` | CLI | `bug.py:894` (refuses on `gnarly`, warns on `standard`) | `JIG_BUG_DIAGNOSE_GATE=0` | no |
| `bug-main-check` | CLI | `bug.py:917` | `JIG_BUG_MAIN_CHECK_GATE=0` | no |
| `bug-closure` | CLI | `bug.py:938`, `:982` | `JIG_BUG_CLOSURE_GATE=0` | no |
| `bug-test` | CLI | `bug.py:947`, `:989` | `JIG_BUG_TEST_GATE=0` | no |
| `conventions` | hook (PreToolUse, exit 2) | `jig-spec-gate.sh:61-81` | `JIG_CONVENTIONS_APPROVED=1` | yes (`:63-71`) |
| `secret-scan` | hook (PreToolUse, exit 2) | `jig-secret-scan.sh:192-203` | `JIG_SECRET_SCAN_APPROVED=1` | no (exits at `:31` before scanning) |

The two hook rows are inventory only: they get no config key and no resolver
(D6).

**Out of scope, nudges that never refuse:** entry gate (`JIG_ENTRY_GATE`,
`lib/entry_gate.py:321`), git freshness (`JIG_GIT_FRESHNESS`,
`lib/git_freshness.py:179`), boundary-change warn (`JIG_BOUNDARY_CHECK`,
`jig-boundary-change-warn.sh:113`), post-edit verify (`JIG_POST_EDIT_VERIFY`,
`jig-post-edit-verify.sh:53`), claim-check, context-check and the other
advisory hooks. They keep whatever opt-out they have; a nudge is already
"report, don't block". Host permission floors
(Claude `permissions.deny`, Copilot `jig-permissions-floor`) are not jig gates
and are untouched.

### Decisions

- **D1 — Reuse each gate's env var.** `=0` keeps meaning off; the same var
  also accepts `enforce`. No second name per gate (the guard
  family already complains about one: `refinement-todo.md`, "unify the
  cross-ref guard family").
- **D2 — No observe mode.** For a CLI gate an agent would likely act on a
  would-block note as on a refusal (not probed), so observe would cost what
  enforce costs, and adopters already see only the shipped `off` (ADR-0070
  Option E; owner, 2026-12-22). `observe` as a value warns and resolves to
  the gate's default. A hook-gate candidate is the trigger to revisit.
- **D3 — Override reasons and 129-01's refusals live on the record, not in
  telemetry.** The override reason (`## Gate override log`, 125-03) and each
  129-01 refusal (`## Gate block log`, written by 129-01 at both its check
  points) are dated lines on the slice or bug record, mirroring
  `--release --reason` (`workflow.py:5908-5915`). Each is in the record
  before the next status change, so it is committed with it and reaches
  every clone and worktree. `gate-stats` counts them from the records,
  parsing only each line's prefix and the `green at` sub-bullet under it;
  the diagnostics are free text. 129-01's lines carry its code identity, so
  `gate-stats` computes `false positive`, `caught` or `open` for them:
  estimates, read per line (ADR-0070 §1). Other gates' refusals are
  `gate_blocked` events in the 078 sink, which stays local, gitignored and
  content-free; their evidence is one checkout's (ADR-0070 §1).
- **D4 — Anti-stuck release is not sliced.** ADR-0070 §6 specifies it and
  explains why none of the ten gates should use it. It is built with its
  first consumer, which no current draft proposes (see Sibling specs).
- **D5 — New gates ship `off`; jig runs them at `enforce`.** A gate
  registered after this spec defaults to `off` unless its spec argues for
  `enforce` (ADR-0070 §3). A gate `off` by default records nothing and
  `gate-stats` shows it as `off (default)`. jig tries its own new gates by
  setting `gates.<name>.mode` to `enforce` in jig's `scaffold.json`.
  Promotion is per project: jig's trial evidence decides jig's config, and
  moving a shipped default to `enforce` also needs a transfer argument the
  owner judges (ADR-0070 §5). No channel for adopter evidence exists, so a
  gate may stay `off` for adopters.
- **D6 — The hook gates stay env-only.** `jig-spec-gate.sh` and
  `jig-secret-scan.sh` keep their approval env var, read no config and gain
  no event: a committed `off` would be the on-disk override ADR-0011 and
  ADR-0013 chose an env var to avoid, and the hooks' checks stay
  import-free (ADR-0070 §2). A hook-gate candidate is the trigger to
  revisit, as for D2.

### How this relates to deferred work

Quoted from `docs/refinement-todo.md`; none of these triggers is changed by
this spec unless stated.

- **"gate-bypass digest denominator"** — *"Resolution trigger: A maintainer
  wants to make a keep/retire decision on a gate from data …"*. Keeping,
  relaxing or retiring a gate tried at `enforce` **is** that decision, so
  125-02 meets the trigger and adds the fire counts. Resolves the entry when
  125-02 lands.
- **"unify the cross-ref guard family (now FOUR sites)"** — *"The obligation
  stands for the next guard-touching slice."* 125-03 touches all four sites,
  so it takes the preamble half (mode, event, override) and converges the
  `--reopen` asymmetry through the generic `--override`. The `endswith`
  branch-exclusion and ADR-evidence keying residuals are not mode work and
  stay on that entry.
- **"hard `PreToolUse` gate protecting `docs/decisions/**`"** — *"defer 3 for
  now until we see it explicitly hitting ADRs in a recurrent way."* Not built
  here, and not parked on rollout risk: it waits on recurrence and on what a
  path match can catch (`refinement-todo.md:159-160`). When the trigger
  fires it would be a hook gate, the trigger to revisit `observe` (D2) and
  a hook-gate config mode (D6).
- **"CI consumption of `check-reviews`"** and **"Code-staleness hard-gating
  for review evidence"** (*"staleness is at most a `check-reviews` warning,
  not a gate"*) — not built here. Spec 149-02 builds the staleness warning
  (149 D3); making it block would register it on this resolver, shipped
  `off` and run at `enforce` on jig first, when the entry's trigger fires.
  CI consumption gets the same route.
- **"hard write-boundary enforcement for unattended (servo-driven) jig runs"**
  / [ADR-0060](../../decisions/adr-0060-unattended-execution-write-boundary.md)
  (Proposed, acceptance deferred) — an executor could set a gate's env var to
  `enforce` for its runs. Who owns the hard-deny stays ADR-0060's call.

**Sibling specs (R-002):** [148](../148-base-anchored-gate-definitions/spec.md)
owns reading gate definitions from the base ref; ADR-0082 §2 lets other gates
opt in "when they gain a project-editable definition", and `gates.<name>.mode`
is one. Until 148 builds the seam, 125 reads the working tree and records
`mode_source`.
[149](../149-commit-bound-verification-evidence/spec.md) records verification
stamps and reports staleness, and leaves blocking on either to this spec. This
spec answers with the mechanism, not a gate: registering 149's staleness
report or an "unverified landing" check as a gate is its own decision, on this
resolver with D5's default, and would be the first user of the anti-stuck
valve. No artifact proposes that gate yet (R-002, open questions).
[127](../127-diff-triggered-review-rules/spec.md) owns say-why checks inside
existing review passes; pulling in an extra pass or a person stays open
(ADR-0072 open question 1). [129](../129-verification-loop-hardening/spec.md)
owns the three-round cap, the escalate-to-a-person counterpart of the
anti-stuck valve, and 129-01 registers a new `tests-before-review` gate on
this resolver: the one drafted gate that needs a per-gate mode now. Under D5
it ships `off` and jig runs it at `enforce` (129-01 AC4, AC8). Its `stale`
result names the changed paths (129-01 AC9), and 125-02's verification
scenario uses its two check sites and block-log lines, so 125-02 lands after
129-01. PR #230's rule `enforced` state maps onto `enforce`; its `advisory`
state has no gate counterpart (ADR-0070, open question 2). Its per-rule fire counts and 125-02's per-gate
counts both extend `gate-stats` and should share one table shape.

## Assumptions

- **A1 — every refusing gate is in the inventory (grounded).** `grep -rn
  'JIG_[A-Z_]*' skills hooks` excluding tests, plus `docs/architecture.md:185`
  ("two can block tool calls with exit-code 2"). A gate added between now and
  125-03 must be added to the registry.
- **A2 — dropped (2026-12-22).** It grounded hooks reading `scaffold.json`;
  under D6 no hook does.
- **A3 — jig's own repo has a `scaffold.json` (grounded).** It is a
  hand-authored sentinel at the repo root with no `gates` block, so jig keeps
  today's defaults unless someone adds one. D5 adds one when jig tries a new
  gate (129-01 AC8).
- **A4 — modes are host-neutral (follows from D6).** Every resolver-backed
  gate runs in the Python helpers; no hook gate changes, so each host's hook
  semantics are untouched.
- **A5 — the event sink is shared (grounded).** `gate_telemetry.py:38-40`
  writes `.claude/skill-usage.jsonl` and `gate_stats` reads the same path
  (`workflow.py:3497`) on every host, so they agree. Shared between writer
  and reader in one checkout only: the file is gitignored (`.gitignore:1`).
- **A6 — record lines reach the decision-maker; sink events do not
  (grounded for record lines, 2026-12-21).** Commands already append dated
  logs to committed records and those logs are committed:
  `git grep -c '^## Already tried' -- docs/bugs` lists 49 bug records, and
  `'^## Release log'` four (`skills/bug-fix/bug.py:499-504`, `:830-837`). The
  reconciliation prompt sends the reviewer to the slice file
  (`skills/independent-review/review.py:1782-1786`) and the bug-review prompt
  to the bug record (`:1080-1084`); 125-03 AC7 names the override log there.
  A line's paths do not tell a false positive from a true one: in jig a
  docs-only edit can turn the suite red
  (`scripts/test_readme_status_current.py:30` reads `README.md`). For
  129-01 the code identities on the line estimate it (ADR-0070 §1). 125-02's
  verification scenario checks, from a fresh clone of a fixture whose suite
  reads `README.md`, that two `stale` lines naming only `README.md` come out
  `false positive` and `caught`. Sink events reach no one outside their
  checkout (spec 078, `docs/specs/078-gate-bypass-telemetry/spec.md:39-42`).

## Decomposition

SPIDR, three vertical slices:

- **125-01 (Interfaces + Rules):** the shared resolver and the review-evidence
  gate on it, end to end. A project can set that gate `off` or `enforce`
  from its env var or committed config; refusals say why.
- **125-02 (Data):** recorded refusals (`gate_blocked`), the `gate-stats`
  report for false-positive review (record lines plus this checkout's sink,
  with 129-01's computed words counted), and the written per-project
  promotion rule. Lands after 129-01, whose block-log lines its verification
  scenario uses.
- **125-03 (Paths):** the other seven CLI gates on the resolver, plus the
  reasoned `--override` on lifecycle transitions.

**Anti-horizontal-phasing.** 125-01 alone lets a project set the most-used
gate per gate in config, with refusals that say why. 125-02 alone turns
refusals into a decision. 125-03 alone extends both to every CLI gate and
gives overrides a reason.

**Not sliced:** the anti-stuck release (D4); per-gate `--override` on
`adr.py accept`, `land.py execute` and `workflow.py new` (ADR-0070, open
question 4).

## Slices

- [125-01 — gate-mode-resolver](slice-01-gate-mode-resolver.md) — shared `off | enforce` resolver; review-evidence gate adopts it at all three sites; refusals say why.
- [125-02 — observe-report-and-promotion](slice-02-observe-report-and-promotion.md) — `gate_blocked` events, `gate-stats` refusal counts (record and local) and false-positive view, written per-project promotion rule.
- [125-03 — mode-aware-gates-and-override](slice-03-mode-aware-gates-and-override.md) — remaining seven CLI gates on the resolver; `--override <gate> --reason` on lifecycle transitions.
