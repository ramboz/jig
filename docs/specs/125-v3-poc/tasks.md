# Start or resume: Jig v3 proof of concept

**Branch: `v3-poc`. Documentation setup is complete. Implementation and
evaluation are not ready to run.** All four slices are DRAFT, with no review
verdicts, replay driver, approved rubric or trial results.

This is the single resume entry point. Read the work row you are taking, its
linked slice and the relevant [plan](plan.md) contract. A new full-project
orientation is unnecessary. The [candidate release](../../releases/v3-poc.md)
sets scope; [R-001](../../research/R-001-v3-poc.md) holds the research and case
packet. Do not mount that packet wholesale in a candidate.

## Next safe action

The current assignment ends after documentation checks and a local commit.
On a **later implementation assignment**, start 125-01 with offline preparation:
resolve the execution/isolation approach, prepare the public H02 fixture and
exercise the path with a fake worker. No provider invocation, installation,
credential copying, runtime scaffolding here or paid trial follows from this
setup.

Complete normal spec/frame review before implementation. Stop before the first
provider call until O1 and O2 are explicitly recorded. Do not start a broader
baseline or thinner-profile prototype until C3 proves one trusted H02 replay.

## Ordered work

Statuses below track work, not a second JIG lifecycle. Slice frontmatter remains
the lifecycle source. Update this list at each checkpoint.

| Item | Status | Depends on | Check / evidence | Next action |
|---|---|---|---|---|
| D0: durable documentation setup | Complete, documentation only | None | Setup receipt below; branch-local documentation commit | Later implementation assignment; no trial launch |
| [125-01a: offline H02 path](slice-01-trusted-h02-replay.md) | Not started | D0; later implementation assignment; spec/frame review | C1/C2, **unbuilt check contracts** | Prove isolation/calibration with stubs; record real entry/check commands |
| [125-01b: one current-jig H02 replay](slice-01-trusted-h02-replay.md) | Not started; paid gate closed | 125-01a; O1/O2 | C3, **unbuilt check contract** | One approved trial; trusted score plus complete receipt |
| [125-02: thinner H02 comparison](slice-02-thin-h02-comparison.md) | Not started | 125-01 DONE; applicable O1/O2 approval | C4, **unbuilt check contract** | Minimal profile change using the existing checks; pair on H02 |
| [125-03: remaining families](slice-03-case-family-expansion.md) | Not started | 125-02 DONE; profile frozen; applicable O1/O2 approval | C5, **unbuilt check contract** | Prepare/grade each additional family without tuning leaks |
| [125-04: repeated pilot and report](slice-04-pilot-decision-report.md) | Not started; pilot gate closed | 125-03 DONE; O1/O2/O3 | C6, **unbuilt check contract** | Only the approved assignments; complete decision report |
| O4: product/release decision | Not requested | 125-04 evidence | Explicit owner decision | Retain, revise, stop or commission further work; no automatic v3 release |

125-01a/01b are checkpoints within one vertical slice, not separate lifecycle
items. Offline checks do not mark 125-01 DONE. Its end-to-end result includes
one actual A replay and trusted score.

## Owner gates

Record the decision, date, exact scope and durable approval reference here
before relying on it. Silence and a general approval of simplification do not
clear a gate. Ask only the next necessary question.

| Gate | State | Required decision |
|---|---|---|
| O1: appetite and execution limits | **Open, TBD** | Time/attention allowance; specific permitted paid batch, maximum calls/attempts, wall time, concurrency, spend/credit policy and treatment of unpriced native work. A one-trial approval does not approve the pilot. |
| O2: model, review and scoring freeze | **Open, TBD** | Available worker/evaluator and every in-task reviewer identity; same host/policy across profiles; approved case fidelity/calibration, rubric/samples/cutoffs, profiles and isolation proof for the authorized batch. Renew for later batches; no need to invent B before the first A replay. Proposed Sol / Opus 5.5 are not frozen selections. |
| O3: pilot and decision criteria | **Open, TBD** | Approve or revise 4 cases x 2 profiles x 3 repeats = 24 scored trials; partitions, order, retry/replacement rules, practical outcome/cost tolerances and any real human-observation protocol. |
| O4: product/release direction | **Open, later** | Decide what the evidence warrants. No architecture rewrite, safeguard removal or semver v3 release is pre-approved. |

Any human approval required by servo's author/freeze flow remains required.
Do not use model-written passing attestations in place of it.

## Runnable documentation checks

These are real current commands from the jig root. They validate documents,
not implementation readiness:

```bash
python3 scripts/spec_lint.py docs/specs/125-v3-poc/spec.md --strict
python3 skills/spec-workflow/workflow.py check-board .
git diff --check
```

When records change, regenerate before checking:

```bash
python3 skills/spec-workflow/workflow.py status-board .
```

Resolve `SHAPER_ROOT` with the installed Shaper skill's locator/bootstrap,
then run:

```bash
python3 "$SHAPER_ROOT/skills/release-slate/scripts/release_slate.py" --repo .
python3 "$SHAPER_ROOT/skills/scope-audit/scripts/scope_audit.py" --repo . --release v3-poc
python3 "$SHAPER_ROOT/skills/release-check/scripts/release_check.py" --repo . --release v3-poc
```

The last two are advisory. A candidate with only DRAFT work is not shippable;
missing servo signals mean not evaluated. Their warnings do not turn
documentation setup into a failed software trial.

Check relative Markdown targets/anchors in every changed document and scan new
artifacts for personal absolute paths, session references and account/auth
instructions. Existing repository link checks can be reused where applicable.
No new dependency or general-purpose validator is required by this setup.

## Future execution commands

**Not built.** C1-C6 in [plan.md](plan.md#check-contracts-all-unbuilt) are the
draft acceptance contracts. The first implementer records actual prepare,
offline-check, single-trial and score commands here after building and exercising
them. Do not paste a proposed `replay` command and mark it working.

For each command, record required inputs, whether it can spend, expected
0/1/2 or other exit semantics, timeout/limit enforcement, output paths and a
negative check. Keep prepared source, selected runtime and evaluator-owned
grading target separate. Do not invoke servo's unsupported Copilot loop.

## Local decisions and stop rules

Choose routine filenames, fixture layouts and reversible glue locally, using
existing repository conventions and the smallest implementation. Record the
choice/check in the plan. Escalate changes to another slice's contract,
approved scope, permissions, model/rubric policy, spend or an accepted record.
No new full-project design process is needed for an ordinary local choice.

### Stop rules

- Stop immediately for missing authority, unavailable required identity/runtime,
  unsafe isolation, hidden-data exposure, a live write requirement, an
  accepted/closed-record conflict or an unenforceable required budget.
- After three implementation attempts that do not improve the relevant check,
  preserve state and report `stuck`. Do not install tools, copy credentials,
  change host or bypass checks to manufacture progress.
- Scored trials stop according to their frozen limits, not a hidden-score
  improvement loop. Retain all failed attempts and consumed usage. Replacement
  requires the predeclared rule and remaining approval.
- Runtime/profile/rubric drift, missing receipts or leakage invalidates affected
  comparisons. Preserve the evidence and obtain a new revision/approval before
  continuing.

## Handoff/report format

After a checkpoint, update this work list, concrete commands and evidence links.
Then report once:

```text
passed | stuck | blocked; branch=<branch>; commit=<sha>;
item=<125-NN/checkpoint>; evidence=<durable paths>;
checks=<actual commands and exits>; gates=<still open>;
next=<one safe action>; reason=<one sentence>
```

`passed` describes the assigned checkpoint only. A passing documentation check
does not mean a replay, product hypothesis or release passed. Keep detailed
results in durable evidence, not session history. No push or PR is requested
for this setup.

## Setup receipt

Checked December 1, 2026:

| Check | Result |
|---|---|
| Strict spec lint, board generation and `check-board` | Pass; four DRAFT slices; existing board content/Notes unchanged apart from their four new rows |
| Frame-review derivation / owner-review-status | `true` / `not-applicable` for all four; no owner answer inferred |
| Installed Shaper slate | One candidate discovered; no JIG lifecycle state copied |
| Installed Shaper scope-audit / release-check | Both exit 0, advisory; release recommendation `stop and re-shape`, servo not evaluated |
| Focused relative-target/anchor, sanitization and scope checks | 18 Markdown documents, 455 local links checked; no introduced broken links; no personal/session paths or solution links in candidate inputs; docs-only changes |
| `git diff --check` | Pass |

The Shaper no-go matcher flags the prohibition on rewriting because the spec
also states that prohibition. This is a lexical false positive, not permission
to cross it. The release is still unready: nothing in scope is DONE, appetite
and freeze gates are open. Scope-audit also scans unrelated existing board work;
its orphan/overreach suggestions are not additions to this candidate.

The link scan found two unchanged baseline links in the status-board preamble:
`./adr-NNNN-<slug>.md` (a template example) and
`../../decisions/adr-0025-use-cases-breadth-layer.md`. They were not changed as
part of this setup. No helper change was needed.

Case checks, replay execution, rubric freeze, paid/model trial calls and human
observations: **not run**. There are no measured zeroes or inferred baseline
scores. Documentation checks do not constitute independent spec/frame review.

Spec 125 was allocated with the documented `--no-push` helper path. Its number
is local/provisional; check for collisions before any future integration.
Existing board Notes must survive regeneration. No existing ADR, closed record,
runtime configuration, version or package payload is part of this setup.
