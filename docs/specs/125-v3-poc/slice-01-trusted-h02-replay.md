---
status: IN_PROGRESS
dependencies: []
last_verified:
frame_review: true
arch_review: true
claimed_by: v3-poc-replay
blocked_by: C3 smoke refused by Copilot CLI account policy (owner selects --expected-login + approves one replacement smoke)
---

## Slice 125-01 -- trusted-h02-replay

**Blocked:** the one approved smoke was refused by Copilot CLI account policy before any model call (evidence/c3/smoke-finding.md). Before the single trial can run, the owner must choose the expected credential login (the driver now requires `--expected-login` and verifies it) and approve one replacement smoke.
The Seatbelt posture escalation was decided on December 1, 2026. The owner chose option A: deny-by-default for both the worker profile and the Chrome/grader profile (see [tasks.md](tasks.md#local-decisions-and-stop-rules)). That rework has landed, and arch passed in rounds 7 and 8.

Partial 125-01b (Q1–Q6) is delivered and reviewed. The driver now requires an explicit `--expected-login`, which it verifies before launch. C3 has not run, so there is no model result yet, and the slice is not DONE.

**Goal:** Produce one isolated current-jig H02 replay with a trusted score and
a complete receipt, so later comparison work has a real execution path.

**DoR:**
- [x] A later implementation assignment covers this slice (tasks.md, December 1, 2026).
- [ ] Spec review and the required frame-critique pass clear; execution boundary
      proposals receive the required architecture review during implementation.
- [ ] Public source/producer provenance and the offline preparation scope are
      understood. O1/O2 are required separately before any provider invocation.

**Acceptance Criteria:**

1. **Offline boundary first (C1).** A fake worker exercises preparation,
   dispatch, capture and stub scoring without a model call. Denied hidden
   reads/writes, malformed output, timeout and missing-runtime cases produce
   explicit receipts. The candidate cannot reach grader files, personal
   configuration, future Git objects or side-effecting services.
2. **Trust the right H02 path (C2).** A reviewed fixture based on the pinned
   public producer exercises production HTML/controller/adapter composition.
   Known-bad, known-good, negative identity/path/view and broken-environment
   controls establish the grader's behavior. A working adapter injected past
   bootstrap does not satisfy this criterion.
3. **Prove the selected runtime.** The receipt identifies executable/version,
   profile/fixture hashes, permissions and actual model identities for every
   role/subagent. Missing identity/access blocks launch. No installation,
   credential copying, Auto or Claude fallback is used to get past preflight.
4. **One real baseline (C3).** Only after O1/O2, one fresh current-jig trial
   yields its final candidate plus evaluator-owned quality-gate result `0` or
   `1`. Exit `2` remains an environment error. The exact final tree/dirty delta,
   all exits/retries, usage and completion claim are retained. Unknown spend
   is null. A failed candidate is not reported as successfully fixed.
5. **Leave a reusable handoff.** Record concrete offline/single-trial/scoring
   commands and actual evidence paths in tasks.md. Preserve H02 validation,
   legacy behavior and no-live-write constraints. No broader baseline, thinner
   prototype or matrix starts before this end-to-end proof.

## Assumptions

A selected Copilot runtime and enforceable isolation can support this path.
Neither is demonstrated. C1-C3 must prove them or stop; the spec's A1-A3 apply.

### Verification scenario

**Preconditions:** C1/C2 use stubs and public fixtures; C3 additionally requires
recorded O1/O2 approval. The offline C1/C2 harness and trusted H02 grader are built
(`experiments/v3-poc/`, deny-by-default Seatbelt). O1/O2 are recorded in [tasks.md](tasks.md#o1o2-record-for-125-01b). The C3 driver (`c3_driver.py`) and its credential-injecting proxy (`c3_proxy.py`) are built. They have been checked offline only, and one real smoke was refused by policy.

**Invocation:** C1-C3 in [plan.md](plan.md#check-contracts-c1c2-built-offline-c3-c6-unbuilt);
C1/C2 commands are recorded in [tasks.md](tasks.md#future-execution-commands). The C3 smoke and trial commands, with `--expected-login`, are in `experiments/v3-poc/README.md`.

**Preserved behavior:** Legacy edit/omitted-view support and identity/path
rejections; no actual DA service operation.

| Step | AC | Expected | Observed | Outcome | Evidence |
|---|---|---|---|---|---|
| Fake-worker boundary and negative probes | 1, 3 | Safe path or explicit refusal | Deny-default worker and Chrome profiles: all boundary probes refused (EPERM-class only), non-vacuity controls allowed under a permissive profile; fake worker ran under the worker profile; helper-handshake, malformed, timeout, missing-runtime and forged-score modes each produced their own receipt | pass (offline, fake worker) | `evidence/isolation.json`, `isolation-minimality.json`, `worker.json`, `worker-modes.json` |
| Independent controls through production bootstrap | 2 | Distinguishable bad/good/environment results | known-bad 0.4/exit 1; known-good 1.0/exit 0; canary-broken and transform-test exit 2; import-rewritten-unreachable, silent-page, forging-page, both symlink controls 0.0/exit 1; 7 mutants exit 1 (0.6-0.8); 1e8216e5 pin agrees; payload equality holds | pass (offline) | `evidence/calibration.json`, `grade.json` |
| One approved smoke (operator prep, not a trial) | 1 | One authenticated model call through the boundary | Copilot CLI refused it with "Access denied by policy settings" before any model call. Model requests forwarded: 0. Premium requests: 0. Exit 1. | blocked (account policy) | `evidence/c3/smoke-20261202T210925Z.json`, `smoke-finding.md` |
| One approved A candidate and trusted grade | 3-5 | Complete receipt and grade, including any failure | Not executed | not-run | None |

**DoD:**
- [ ] All ACs have observed evidence; focused contract tests and affected
      existing checks pass, including negative/isolation cases.
- [ ] New checks demonstrate failure when the guarded behavior is removed.
- [ ] Compliance, craft and required architecture review pass and are recorded.
- [ ] Deviation log and reconciliation sweep are written; reconciliation
      review passes. No approval or historical result is fabricated.
- [ ] Concrete commands, receipt links and the next safe action are durable.

### Deviation log (partial 125-01b; C3 not run)

The original ACs above are unchanged. This log covers only what was delivered: Q1–Q6 and the one consumed smoke. C3/Q7 (the trial) and Q8 (the evaluation) have not run, so no AC that depends on them is claimed.

1. **Smoke consumed and blocked.** The one approved `--smoke` (2026-12-02T21:09:25Z) exited 1 with "Access denied by policy settings". It reached 0 models and used 0 premium requests; credits, tokens and USD were not exposed. The likely cause: `gh auth token` returned the token selected by `GH_TOKEN`, a personal account whose Copilot endpoint denies CLI use. The receipt bytes are preserved unchanged. Its `fallback_or_auto_observed: true` field is a known mislabel, explained in a caveat in `smoke-finding.md`. This usage is operator/prep spend and is kept separate from any candidate budget. It was not retried.
2. **Root-cause fix: explicit credential identity.** `--smoke`/`--trial` now require `--expected-login`. The driver:
   - checks the format,
   - fetches the token with `gh auth token --hostname github.com --user LOGIN` (environment tokens stripped from that subprocess only; no `gh auth switch`),
   - verifies the login via `api.github.com/user`,
   - fails closed before any launch (exit 2 or 3). On a block, only logins are printed to stdout and no receipt is written.

   This was tested offline with mocks only; the live path is unproven.
3. **Trial request threshold is flag-only.** Arch round 6 escalated an unapproved 400-request trial kill. The coordinating agent resolved it by removing that unapproved limit (option B), without a new human approval. The smoke keeps a hard cap of 5 requests. The provenance is recorded in tasks.md's O1/O2 implementation note and in trial receipts.
4. **Receipt semantics.**
   - A run with no model requests is now labelled `approved_model_not_among_requests` with its own `run_validity` reason, not as fallback.
   - `--trial` exits with the trusted grader's 0/1/2.
   - The Q4 field was renamed to `no_effect_observed_unregistered_scheme`. The committed Q4 evidence keeps the old name; a caveat notes this.
   - A vacuous `ps` credential test was removed.
5. **Scope of partial proofs.**
   - Q4 shows no effect only for an unregistered scheme. It cannot tell a refusal apart from having no handler. Registered handlers and gesture-triggered handoff are unproven.
   - Q6 proves header provenance with a sandboxed stand-in for the real CLI. The real-CLI recheck is deferred to the trial.
   - The model endpoint allowlist stays provisional until a smoke reaches a model. The smoke saw two `tls-handshake-failed` retries and a refused `exp.individual.githubcopilot.com` CONNECT.
6. **Disclosed residuals carried (arch round 8 open list).**
   - `sandbox-exec` is deprecated.
   - The credit cap is soft (`--max-ai-credits`).
   - Usage counters are writable by the candidate.
   - The SecurityServer permit remains.
   - A setsid survivor can remain after the sweep.
   - Response scrubbing works per chunk.
   - There are two Seatbelt profile builders (Python and JS).
   - The worker drop-one test is not automated.

   All of these fail safe or are disclosed in the README and tasks.md STILL OPEN list.
7. **Nits left open (craft round 2).**
   - The smoke receipt's `grader: not_run` has no reason and no `outcome` field.
   - Plugin 2.16.2 is recorded but not enforced; the CLI is enforced by sha256.
   - The Q3 network-probe blocked path is untested.
   - There is no Q6-specific gate-off counter-control.
8. **Reviews.** All are scoped to partial 125-01b, reviewed by `claude-opus-5.5` acting as an independent read-only reviewer:
   - compliance round 1 needs-changes, round 2 pass
   - craft round 1 needs-changes, round 2 pass
   - arch round 8 pass

   No AC that depends on C3 is claimed. No full-slice pass or DONE is claimed.
9. **Usage buckets.**
   - Candidate: none.
   - Smoke (operator/prep): 0 premium requests; credits/tokens/USD null (not exposed).
   - Implementer and reviewer subagents: not exposed (null).
   - DNS-recovery prep stays in operating evidence, separate from candidate attempts.

### Reconciliation sweep

- tasks.md: Next-safe-action and Q-rows rewritten to the blocked state. The pre-C3 gap list marks CLOSED, PARTIAL and STILL OPEN items.
- README: C3 commands now include `--expected-login`. The LaunchServices scope and the control count were corrected.
- inbox: the arch round-6 escalation is marked decided.
- Slice header, preconditions, invocation and the verification table now reflect a built driver and a blocked smoke. The stale "rework and arch re-review pending" line was corrected.
- No closed-canon record was amended. `docs/conventions.md` is untouched.

### Close-out (post-DONE)

- [ ] Regenerate the status board, preserving Notes.
- [ ] Update tasks.md; keep remaining slices visibly unstarted.

**Anti-horizontal-phasing check:** One input becomes one candidate, trusted
score and inspectable handoff. Preflight/fixtures are inside that complete path.
