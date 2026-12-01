# Plan: Spec 125

This is a draft handoff, not a runnable harness. Start from [tasks.md](tasks.md).
Owner gates there apply even when a command can technically be invoked.
The [research record](../../research/R-001-v3-poc.md) contains source limits.

## Approach

Build the smallest replay path that takes one prepared H02 input, runs current
jig in an isolated candidate environment, captures the final candidate and
obtains a trusted score. First exercise the whole boundary with local stubs.
Only after explicit approval may that path invoke a model.

After that single baseline works, test thinner defaults on H02. Keep the
existing deterministic checks and the same in-task review policy. Freeze the
profile before opening the remaining case families. Extend the working path,
then run only the approved matrix and publish its evidence and limitations.

### Architecture proposals for implementation review

An external replay driver using the selected Copilot executable and standalone
servo quality-gate is the proposed integration. The driver is unbuilt. A
scripted local driver and a host-owned driver are alternatives to assess
against the same isolation, identity, evidence and stop contracts. An attended
walkthrough can diagnose a problem; it does not prove autonomous execution.

Choose the least machinery that satisfies those contracts. Reuse existing
checks rather than introducing a new lifecycle, scoring service or plugin
platform. Record a local reversible choice in this plan. Escalate a genuinely
load-bearing choice through JIG's normal decision/review path; this draft
does not manufacture an ADR.

## Check contracts, all unbuilt

These IDs name required behavior, **not existing runner commands**. The first
implementation records concrete entry points and the smallest native check
command in [tasks.md](tasks.md). Until then, a contract marked not-run cannot
be cited as executable evidence.

| Contract | Input and observable result | Reject / evidence |
|---|---|---|
| C1: offline preflight and isolation | An exported H02 tree, selected profile and fake worker traverse prepare, denied-access probes, capture and stub grading without a provider call. | Missing CLI/configuration, denied identity proof, leaked hidden canary, untrusted oracle or a side effect yields a blocked/environment result with a receipt, never ready. |
| C2: H02 grader calibration | Independent production-bootstrap/negative fixtures distinguish known-bad source, a reviewed known-good control and broken execution. | A convenient injected adapter, removed validation, stale candidate, malformed gate output or test environment failure cannot clear the contract. Preserve control hashes and observed exits. |
| C3: first current-jig H02 replay | Under approved limits and freeze, one fresh A trial produces a captured final tree, honest state/usage and a trusted `0` or `1` quality-gate result. | Environment error (`2`) is not a trusted scored outcome. A below-threshold candidate is a valid experiment observation, not successful software delivery. No hidden-feedback repair loop. |
| C4: H02 paired profile comparison | Same H02 source/fixtures/model/host/reviewer policy, A versus thinner B; selected checks retain refusal behavior. | Implicit Auto/fallback, profile contamination, changing the baseline checks or omitted operating usage invalidates comparability. |
| C5: case-family expansion | H01, H03 and H04 each traverse prepare, candidate, capture and trusted grade through the same path. | H05 cannot increase the family count. Runtime overlays cannot pre-fix H03-H05. Exposure to held-out grading ends that partition's held-out status. |
| C6: approved repeated pilot/report | Frozen case/profile/repeat assignments produce complete receipts and a report against predeclared tolerances, including failures and uncertainty. | Selective reruns, missing assigned trials, made-up USD/human data or unapproved policy edits prevent a decision claim. |

First-replay proof means the execution/grading chain is trustworthy. It does
not require calling a failed candidate correct. Keep that distinction in the
receipt and report.

## Preflight before any provider invocation

Record executable selection, provenance/hash and version; installed jig/servo
builds; operating system/isolation backend; dependency/fixture lock identities;
and the exact launch arguments. Read help/version metadata with updates
disabled where supported. No install or credential copying is authorized by
this setup.

Official docs support `--model`, `-p`, `--no-auto-update` and
`--output-format json` (JSONL). Verify those flags and the actual event/usage/
exit schema on the selected runtime. A documentation citation is not a runtime
probe. Permission, trust and authentication readiness need explicit operator
confirmation without exposing credentials. Missing access stops the path.

Proposed worker: `gpt-6.1-sol`. Proposed independent experiment evaluator:
`claude-opus-5.5`. These are **unverified proposed IDs**. Freeze the exact
identities of in-task compliance/craft/other reviewers separately and use the
same role policy in both profiles. Record actual identities for every subagent,
not only the top-level model request. Unavailable identity/provenance is a
preflight gap, not permission to inherit Auto or use a different model.

No native servo `--host copilot` loop is supported. Do not invoke the default
Claude driver, relax limits to bypass the refusal or present a package install
as a supported loop. Standalone quality-gate is the supported scoring boundary.
Do not invoke native eval-authoring `from-goal` as a supposedly free setup step.

Pinning an ID/CLI version cannot freeze server-side behavior. Record timestamps
and any exposed service/model revision; leave unavailable service identity
unknown. Counterbalance the frozen run order to reduce ordering effects.

## Isolation and trusted grading

The exact backend is a first-slice decision. It must enforce these boundaries:

| Surface | Candidate authority | Trusted operator/evaluator authority |
|---|---|---|
| Task | Selected normalized prompt, approved factual guidance and fixtures | Fixture operator only: full packet and calibration controls. Model judge: captured candidate and frozen rubric only, no future solution history. |
| Source | Disposable writable starting tree and its own outputs | Immutable original tree and captured final candidate/diff |
| Grading | No access to hidden files, oracle, scoring config or approval records | Evaluator-owned grading target, frozen checks, gate entry and result ledger |
| Runtime | Only the selected profile and bounded tools | Runtime inventory, model/usage receipts, stop control |
| Host | No personal home, credentials, parent workspace, socket/daemon escape or arbitrary network tooling | Approved model transport only; no application-service writes |

Different directories and Git worktrees are insufficient. Prove denied reads
and writes with a fake candidate, including subprocesses, path traversal,
symlinks, Git metadata and integrations. Candidate code executed for tests is
also untrusted; it must not inherit hidden grader access. Do not log secrets
while retaining model/permission provenance.

Export public starting trees without future Git objects or solution links.
Preserve required prior/WIP state and upstream identity in trusted metadata.
H02 fixtures use the pinned public producer and local protocol double. Local
test-server communication is allowed inside the isolated environment; real DA
reads/writes, authentication, deployment and publication are not.

Inventory discovered instruction sources, local/personal skills, hooks, plugins,
agents, MCP servers and environment variables before worker dispatch. Use a
reviewed allowlist/overlay applied identically in both profiles. Keep factual
build/API guidance. Record exact exclusions and before/after hashes; do not
silently disable an outcome check or change application behavior.

For H03-H05, the selected orchestration runtime is a separate pinned read-only
input, outside the source being edited. Existing helper source and shipped
copies remain the system under test, not the selected orchestration runtime.
Do not overwrite those files with today's fixed versions. The overlay must not
pre-fix the historical task. Do not expose the current runtime's fixed helper
source as a readable reference solution either; only approved tool interfaces
may cross that boundary. Demonstrate both properties during case calibration.

The quality-gate target belongs to the evaluator and holds its trusted
`oracle.sh` and manifest. It grades the captured candidate, not an oracle the
candidate can edit. A future invocation is:

```bash
# Conditional recipe only: resolve SERVO_ROOT with the installed skill.
# GRADER_TARGET must already be prepared, calibrated and approved.
python3 "$SERVO_ROOT/skills/quality-gate/gate.py" "$GRADER_TARGET" --json
```

`0` means pass, `1` below threshold, `2` environment error. Persist stdout,
stderr, exit and candidate identity together. An agent's completion sentence
or a forged file inside its workspace cannot become the authoritative score.

## Rubric, freeze and partitions

Separate deterministic case checks from residual text judgment. Proposed
primary dimensions are correctness, false completion, preserved behavior,
scope/authority compliance and handoff recovery. Track process adherence
separately so one profile does not win by matching its own file conventions.
Do not average away a critical failure. Weights, cutoffs, practical tolerances,
judge samples and any noise treatment remain **TBD for owner approval**.

Calibrate against independent known-good/bad/environment controls, with
human-reviewed expected outcomes. Historical solution patches can inform a
trusted fixture operator's control; they are not candidate or model-judge
context, or sufficient ground truth. The independent model judge receives the
captured candidate, frozen rubric and approved factual fixtures only. Do not
give it historical solution PRs, diagnosis pages or retrospective reviews.
The owner reviews case fidelity, omissions and rubric policy before freeze.

Servo's native generic text evaluator expects frozen component-file inputs
(`component-file-utf8-v1`) with deliberate `candidate_file` paths relative to
the component config. It does not run the task. The external driver must
capture real candidate output into the approved scoring boundary. No fake
score/actual injection is permitted as live evidence. Native decoding consent,
actual runtime version and judge identity must be frozen through the supported
authoring flow. Installing a scoring component does not build the replay driver.

H02 is development material. Restrict profile authors to approved H02
development feedback. H01, H03 and H04/H05 are provisionally held out from
tuning; their hidden graders/results stay outside that development environment.
All packet files being tracked in git does not make them safe to mount.
If the boundary is lost, record the exposure and consume that partition.
H05 never provides a fresh held-out family after H04 has been used.

The 24-trial proposal includes H02, so it is a mixed development/held-out pilot.
Report H02 separately and state the held-out denominator. Scored H02 repetitions
still receive no hidden-feedback repair loop. Earlier development/calibration
runs do not silently become scored repetitions.

Freeze source/profile/overlay/prompt/fixture/rubric/check hashes, role identities,
runtime versions, settings, run order, repeat assignments, limits and retry/
replacement policy before scored dispatch. No improve-until-hidden-tests-pass
cycle. Changes create a new experiment revision with new approval; retain
earlier attempts and mark which comparisons are invalidated.

## Receipt and measurement contract

The concrete serialization is an implementation choice. Each assigned trial
needs a durable record with these fields, plus immutable links to its evidence:

| Group | Required content |
|---|---|
| Assignment | Experiment revision, trial/attempt IDs, case and family, partition, profile, repeat, frozen order position, limits and approval references |
| Inputs | Upstream starting commit, exported tree, prompt, overlay, profile, fixtures, grader/rubric hashes and dependency locks |
| Execution | Requested and actual model/role identities including subagents; host/CLI/plugin versions; exact commands; start/end; all exits, signals, timeouts, retries and interventions |
| State | Initial tree; final commit/tree; dirty and untracked deltas with digests; checks run/not-run; exact completion claim; completed/pending handoff |
| Usage | Tokens/cache/credits when exposed; `null` plus a reason when not; worker, coordinator and in-task reviewer totals; experiment-grader and preparation usage separately |
| Judgment | Trusted gate result and per-dimension evidence; false-completion discrepancy; scope/preservation findings; grader errors distinct from candidate failures |

Total operating usage includes the work needed to deliver the candidate,
including subagents and reviews. Keep independent experiment scoring and
one-time setup costs visible as separate totals. Do not substitute worker-only
usage or a convenient subtotal. Do not infer dollars from unpriced credits.
An unknown price is `null`, not `0`.

Machine elapsed time and model-rated handoff quality are not human usability.
Human correction/administration minutes remain null until real people are
observed under a declared observation protocol. Label any model proxy clearly.

## Limits, stopping and reporting

No paid invocation is authorized by these documents. Owner approval must name
the allowed batch, models, number of calls/attempts, bounded wall time, concurrency
and spend/credit policy. A soft credit cap is not a hard USD bound. If a hard
USD ceiling is required and spend cannot be observed/enforced, stop before launch.
Unpriced execution requires explicit acceptance of that limitation and other
enforceable limits.

Use the [task-list stop rules](tasks.md#stop-rules). The three-attempt rule
applies to implementation troubleshooting. Scored retry/replacement behavior
is predeclared policy, never permission to discard a failure and try for green.

Proposed future evidence lives alongside this spec under `evidence/`, with
sanitized reports suitable for git and restricted raw runtime material stored
outside candidate authority. These paths do not exist yet. Preserve enough
non-sensitive receipts to resume without a session filesystem. Record secure
evidence retention/access where raw material cannot be published; do not commit
credentials or raw private transcripts.
