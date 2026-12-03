---
status: DONE
dependencies: []
last_verified: 2026-12-02
frame_review: true
arch_review: true
---

## Slice 125-01 -- trusted-h02-replay

**C3 ran once (December 3, 2026).** After four failed-closed smokes, a clean smoke at 00:42:11Z led to the single approved trial. The trial was valid and the trusted grade passed (5/5, gate exit 0); the independent Opus evaluation was acceptable ([trial-evaluation.md](evidence/c3/trial-evaluation.md)). The authorization is consumed.
The Seatbelt posture escalation was decided on December 1, 2026. The owner chose option A: deny-by-default for both the worker profile and the Chrome/grader profile (see [tasks.md](tasks.md#local-decisions-and-stop-rules)). That rework has landed, and arch passed in rounds 7 and 8.

125-01b (Q1–Q8) is delivered. The slice is not DONE. The late spec review (round 2 passed, December 3, 2026, post-trial) is why the DoR spec-review box was checked late. What remains is the recorded reconciliation pass, the DoD ticks and REVIEWED→RECONCILED→DONE. The deviation log lists the AC gaps (see item 10).

**Goal:** Produce one isolated current-jig H02 replay with a trusted score and
a complete receipt, so later comparison work has a real execution path.

**DoR:**
- [x] A later implementation assignment covers this slice (tasks.md, December 1, 2026).
- [x] Spec review and the required frame-critique pass clear; execution boundary
      proposals receive the required architecture review during implementation.
      (checked late on December 3, 2026, post-trial: the frame critique passed
      before implementation; the spec review passed only late, in round 2 of
      [reviews/slice-01-spec-review.md](reviews/slice-01-spec-review.md); arch
      round 9 on the post-round-8 boundary commits is also late. This does not
      show pre-implementation readiness, and the skipped READY_FOR_REVIEW and
      READY_FOR_IMPLEMENTATION states stay on the record)
- [x] Public source/producer provenance and the offline preparation scope are
      understood. O1/O2 are required separately before any provider invocation.
      (checked late on December 3, 2026, post-trial, on the pre-invocation
      evidence cited in the DoR audit; not inferred from the trial result)

See [DoR audit and capture limits](#dor-audit-and-capture-limits-late-post-trial-december-3-2026).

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

### Clarifications (December 3, 2026, post-trial; original ACs unchanged)

These came from the late spec review. They record how the ACs were read in practice. They do not edit the ACs.

- **AC4, completion claim.** The claim is the `session.task_complete` summary. If there is none, the fallback is the last non-empty `assistant.message`. Its home is the receipt. Capture was fixed offline in `4d8c4a55` for future runs. The one real trial's receipt has an empty claim (item 10).
- **AC4, "final tree".** This means the case repo. The scratch file `ws/repro.mjs` outside it was not retained. That is disclosed.
- **AC3, identity.** Missing identity or access blocks launch before the run. The served model identities are recorded after the run. A subagent identity the CLI does not expose is recorded as null.
- **AC5, "scoring commands".** These are the documented grade path. The grade runs inside the driver's trial path. There is no standalone re-score command, and re-scoring a retained candidate is not built.
- **AC5, "starts".** This means building or running B. Drafting a B proposal is not a start.

## Assumptions

A selected Copilot runtime and enforceable isolation can support this path.
Neither is demonstrated. C1-C3 must prove them or stop; the spec's A1-A3 apply.

### Verification scenario

**Preconditions:** C1/C2 use stubs and public fixtures; C3 additionally requires
recorded O1/O2 approval. The offline C1/C2 harness and trusted H02 grader are built
(`experiments/v3-poc/`, deny-by-default Seatbelt). O1/O2 are recorded in [tasks.md](tasks.md#o1o2-record-for-125-01b). The C3 driver (`c3_driver.py`) and its credential-injecting proxy (`c3_proxy.py`) are built and have run one real smoke-then-trial.

**Invocation:** C1-C3 in [plan.md](plan.md#check-contracts-c1c2-built-offline-c3-c6-unbuilt);
C1/C2 commands are recorded in [tasks.md](tasks.md#future-execution-commands). The C3 smoke and trial commands, with `--expected-login`, are in [tasks.md](tasks.md#future-execution-commands) (also `experiments/v3-poc/README.md`).

**Preserved behavior:** Legacy edit/omitted-view support and identity/path
rejections; no actual DA service operation.

| Step | AC | Expected | Observed | Outcome | Evidence |
|---|---|---|---|---|---|
| Fake-worker boundary and negative probes | 1, 3 | Safe path or explicit refusal | Deny-default worker and Chrome profiles: all boundary probes refused (EPERM-class only), non-vacuity controls allowed under a permissive profile; fake worker ran under the worker profile; helper-handshake, malformed, timeout, missing-runtime and forged-score modes each produced their own receipt | pass (offline, fake worker) | `evidence/isolation.json`, `isolation-minimality.json`, `worker.json`, `worker-modes.json` |
| Independent controls through production bootstrap | 2 | Distinguishable bad/good/environment results | known-bad 0.4/exit 1; known-good 1.0/exit 0; canary-broken and transform-test exit 2; import-rewritten-unreachable, silent-page, forging-page, both symlink controls 0.0/exit 1; 7 mutants exit 1 (0.6-0.8); 1e8216e5 pin agrees; payload equality holds | pass (offline) | `evidence/calibration.json`, `grade.json` |
| One approved smoke (operator prep, not a trial) | 1 | One authenticated model call through the boundary | Copilot CLI refused it with "Access denied by policy settings" before any model call. Model requests forwarded: 0. Premium requests: 0. Exit 1. | blocked (account policy) | `evidence/c3/smoke-20261202T210925Z.json`, `smoke-finding.md` |
| Later approved smokes (operator prep) | 1, 3 | Valid authenticated call | 22:34 proxy allowlist refusal; 23:00 null model (zstd) refusal; 00:07 invalid (served-ID spelling, no skills event); 00:42 clean | 3 fail-closed, then pass | `evidence/c3/smoke-finding.md`, `smoke-*.json` |
| One approved A candidate and trusted grade | 3-5 | Complete receipt and grade, including any failure | Valid run; candidate exit 0, 217.7 s, 38 requests all `claude-sonnet-5.5`; trusted grade PASS 5/5, gate exit 0; receipt `completion_claim` empty (capture defect; deviation from plan.md's receipt contract). The exact claim is in the repo (quoted in the evaluation, plus the verbatim `session.task_complete` line in a sidecar) and checkable against the retained stream (see item 10) | pass (grade); capture gap disclosed, not met in the receipt | `evidence/c3/trial-20261203T004259Z.{json,patch}`, `trial-20261203T004259Z.claim-provenance.json`, `trial-20261203T004259Z.task-complete.jsonl`, `trial-evaluation.md` |

**DoD:**
- [x] All ACs have observed evidence; focused contract tests and affected
      existing checks pass, including negative/isolation cases.
      (ticked December 3, 2026, late, post-trial): AC4's receipt `completion_claim` is
      empty, a disclosed deviation (item 10, capture limit 1); the exact claim is
      bound by the sidecar. Full suite 268 OK and `run_h02_offline.py` exit 0,
      27/27 control exits as expected, re-measured December 3.
- [x] New checks demonstrate failure when the guarded behavior is removed.
      (ticked December 3, 2026, late, post-trial); the missing Q6 gate-off
      counter-control stays a disclosed nit (item 7).
- [x] Compliance, craft and required architecture review pass and are recorded.
      (ticked December 3, 2026, late, post-trial); arch round 9 on the
      post-round-8 boundary commits is late and did not gate the trial.
- [x] Deviation log and reconciliation sweep are written; reconciliation
      review passes. No approval or historical result is fabricated.
      (ticked December 3, 2026, late, post-trial): reconciliation pass in
      [reviews/slice-01-reconciliation.md](reviews/slice-01-reconciliation.md).
- [x] Concrete commands, receipt links and the next safe action are durable.
      (ticked December 3, 2026, late, post-trial).

### Deviation log (125-01b; C3 run once)

The original ACs above are unchanged. Items 1-9 were written while C3 was blocked and are kept as history, except the usage list in item 9, which is current. Item 10 covers the trial.

1. **Smoke consumed and blocked.** The one approved `--smoke` (2026-12-02T21:09:25Z) exited 1 with "Access denied by policy settings". It reached 0 models and used 0 premium requests; credits, tokens and USD were not exposed. The likely cause: `gh auth token` returned the token selected by `GH_TOKEN`, a personal account whose Copilot endpoint denies CLI use. The receipt bytes are preserved unchanged. Its `fallback_or_auto_observed: true` field is a known mislabel, explained in a caveat in `smoke-finding.md`. This usage is operator/prep spend and is kept separate from any candidate budget. It was not retried.
2. **Root-cause fix: explicit credential identity.** `--smoke`/`--trial` now require `--expected-login`. The driver:
   - checks the format,
   - fetches the token with `gh auth token --hostname github.com --user LOGIN` (environment tokens stripped from that subprocess only; no `gh auth switch`),
   - verifies the login via `api.github.com/user`,
   - fails closed before any launch (exit 2 or 3). On an identity-check block, only logins are printed to stdout and no receipt is written; a preflight-not-ready block still writes a `<kind>-blocked-<utc>.json` receipt.

   This was tested offline with mocks only; the live path is unproven. The login-format check (`LOGIN_RE`) and its tests came in `1642e296`, after the round-2 verdicts were recorded in `986b3db1`. That delta was reviewed in compliance and craft round 3 (see item 8).
3. **Trial request threshold is flag-only.** Arch round 6 escalated an unapproved 400-request trial kill. The coordinating agent resolved it by making that unapproved trial limit flag-only (inbox option B), without a new human approval. The smoke keeps a hard cap of 5 requests. The provenance is recorded in tasks.md's O1/O2 implementation note and in trial receipts.
4. **Receipt semantics.**
   - Zero model requests no longer set `fallback_or_auto_observed`. `run_validity` now gets its own reason (`invalid: no model request reached the proxy`, or `invalid: approved model not among the requests`). The existing `approved_model_not_among_requests` field is unchanged.
   - `--trial` exits with the trusted grader's 0/1/2.
   - The Q4 field was renamed to `no_effect_observed_unregistered_scheme`. The committed Q4 evidence keeps the old name; a caveat notes this.
   - A vacuous `ps` credential test was removed.
5. **Scope of partial proofs.**
   - Q4 shows no effect only for an unregistered scheme. It cannot tell a refusal apart from having no handler. Registered handlers and gesture-triggered handoff are unproven.
   - Q6 proves header provenance with a sandboxed stand-in for the real CLI. The real-CLI recheck is deferred to the trial.
   - The model endpoint allowlist stays provisional until a smoke reaches a model (superseded: proven for the `api.enterprise` path only, item 10). The smoke saw two `tls-handshake-failed` retries and a refused `exp.individual.githubcopilot.com` CONNECT.
6. **Disclosed residuals carried.**

   Arch round 8 open list (`reviews/slice-01-arch.md`):
   - setsid-survivor-residual (README "Nits" paragraph)
   - per-chunk-scrub (README residuals)
   - smoke-single-attempt (now gated on the owner approving one replacement smoke)
   - dual-profile-builders and worker-drop-one-unautomated (README isolation section; tasks.md STILL OPEN)
   - identity-block-no-receipt (README wording fixed in `1642e296`)
   - stale-seatbelt-rework-line (fixed in this slice header)

   Other carried limits, and where each is disclosed:
   - `sandbox-exec` deprecation: README and tasks.md STILL OPEN.
   - The soft `--max-ai-credits` cap: README O1/O2 section.
   - The `com.apple.SecurityServer` TLS permit: README and `evidence/c3/transport-finding.md`.
   - Candidate-writable usage counters: only in `c3_driver.py` (comments near the usage capture) and in receipts; not in the README or tasks.md.
   - The provisional endpoint allowlist: tasks.md STILL OPEN.
7. **Nits left open (craft round 2).**
   - The smoke receipt's `grader: not_run` has no reason and no `outcome` field.
   - Plugin 2.16.2 is recorded but not enforced; the CLI is enforced by sha256.
   - The Q3 network-probe blocked path is untested.
   - There is no Q6-specific gate-off counter-control.
8. **Reviews.** All are scoped to partial 125-01b, reviewed by `claude-opus-5.5` acting as an independent read-only reviewer:
   - compliance round 1 needs-changes, round 2 pass, round 3 pass (delta `1642e296` only)
   - craft round 1 needs-changes, round 2 pass, round 3 pass (delta `1642e296` only)
   - arch round 8 pass
   - reconciliation round 1 needs-changes (doc accuracy), round 2 pass (nits fixed)

   Carried round-3 nits:
   - The grader-exit test's `ge=0` case doesn't distinguish the new path from the old one.
   - The test stub assumes a Content-Length body (no chunked requests).
   - `--expected-login` is stripped before validation, which is undocumented.
   - Regenerated evidence JSON adds churn to the diff.
   - The tests pass the login only as `--expected-login=` (the joined form).

   Round 4 (December 2, after reconciliation round 2): the combined compliance/craft/boundary delta of `30436ca3` (EMU login format) and `5c1f4686` (`POST /v1/messages` allowlisted) passed, recorded in the craft file. Its nits: the model-refusal test doesn't assert the refusal reason; there is no test for the `?beta=true`, case or trailing-slash forms; the login length caps are unsourced. The host wording was fixed. The round-3 "stripped login" nit is superseded: `30436ca3` validates the raw value.

   Round 5 (December 2, after the 23:00 smoke failed closed on `requested_model: null`): the delta `4c3dd0d9..57e84725` added proxy body diagnostics, bounded fail-closed framing, an inspection-only decoder that forwards the original bytes, and O2 profile pinning (`c3_profile.py`). It went 5a needs-changes, then 5b needs-changes, then 5c pass, recorded in the craft file. Fixes along the way: ProfileWatch now fails closed on malformed events, a missing `enabled` key counts as enabled, and the agent namespace is pinned to the snapshot manifest name. Disclosed residuals:
   - An agent with neither a namespace nor a path is matched by name + source only.
   - The decoder and framing are proven only by synthetic tests. The offline real-CLI probe stops at `/meta` parsing, so the null-model cause is **unconfirmed**.
   - Unpinned residual O2 exposure: server-managed settings (default model `gpt-6.1-sol`, overridden by `--model` and proxy enforcement; `extraKnownMarketplaces` org marketplace, from which no plugin loaded in the smoke), the `instruction.update` notices (autopilot, sandbox guidance), and the case repo's own `AGENTS.md`/`CLAUDE.md` as custom instructions (part of the case, hashed in `evidence/c3/profile-inventory.json`). The three CLI builtin skills are now disabled per run.

   Round 6 (December 3, after the 00:07 diagnostic smoke). The smoke confirmed the zstd null-model cause. It was invalid on two counts: the served-ID spelling, and no `skills_loaded` event. `70bc8273` adds a closed exact served-ID alias table and a pre-launch skill inventory that applies when the event is absent. `a9fb2c86` adds plugin-source parity, served-model-unobserved accounting, failure-path tests and masked paths. Opus 6a and 6b both passed. Residuals:
   - Why the event is absent is unproven.
   - The inventory is point-in-time and does not catch mid-run `COPILOT_HOME` or project-level skill writes.
   - The rule accepting `requested-YYYYMMDD` predates round 6 (`10aa1563`).

   No AC that depends on C3 is claimed. No full-slice pass or DONE is claimed.
9. **Usage buckets.**
   - Candidate (the single trial, 2026-12-03T00:42:59Z): `totalNanoAiu` 78190830000 (about 78.19 credits), 38 model requests; tokens 2,882,543 input including cache (2,790,808 cache read, 91,655 cache write), 27,353 output. The receipt's normalized `ai_credits`/`premium_requests` are null because the normalizer doesn't map raw `totalNanoAiu`/`totalPremiumRequestCost` (1); the credit figure comes from the raw field, and the stream `result` reported `premiumRequests: 1`. Per-agent usage null. Wall time 217.7 s.
   - Clean smoke (operator/prep, 2026-12-03T00:42:11Z): `totalNanoAiu` 9405800000 (about 9.41 credits), 1 model request; tokens 37,412 input (37,408 cache write), 53 output.
   - Q8 evaluator (independent Opus subagent): not exposed (null); cap 300 credits.
   - Smoke (operator/prep): 0 premium requests; credits/tokens/USD null (not exposed).
   - Replacement smoke as `ramboz_adobe` (operator/prep, 2026-12-02T22:34:22Z): `totalNanoAiu` 0, 0 premium requests, 0 model requests forwarded (refused by our proxy allowlist); there was also one pre-credential refusal (login format, no network). Neither is a candidate attempt.
   - Second replacement smoke as `ramboz_adobe` (operator/prep, 2026-12-02T23:00:40Z): 0 model requests forwarded (refused by our proxy, `requested_model: null`); the run was killed, so no usage file was written (credits null). Not a candidate attempt.
   - Diagnostic smoke as `ramboz_adobe` (operator/prep, 2026-12-03T00:07:47Z): `totalNanoAiu` 9849960000 (about 9.85 credits), 1 premium request, 2 model requests; tokens 75100 input / 37411 cache read / 37681 cache write / 54 output. Not a candidate attempt.
   - Offline real-CLI probes (`c3_offline_cli_probe.py`, fake credential, loopback only, about 7 runs including the coordinator's 2): no model calls, no spend.
   - Implementer and reviewer subagents: not exposed (null).
   - DNS-recovery prep stays in operating evidence, separate from candidate attempts.

10. **The trial (C3/Q7) and evaluation (Q8).**
   - AC3: the receipt pins the CLI sha256/version, plugin snapshot, profile inventory and model identities. The one role is `claude-sonnet-5.5`, with no subagent models declared and no fallback. The 5-5 dash spelling is accepted only by the closed alias table. The `skills_loaded` event was absent, so the profile is verified by the pre-launch inventory (point-in-time; residual).
   - AC4: the receipt holds exactly one candidate start, its exits, the final tree/delta and usage, and gate exit 0. **Gap:** the receipt's `completion_claim` captured the last, empty `assistant.message`, not the CLI's `session.task_complete` summary. The true claim is preserved verbatim with its hash in `trial-evaluation.md`. The receipt is not edited. **Sidecar (December 3, 2026, post-trial):** `evidence/c3/trial-20261203T004259Z.claim-provenance.json` and `trial-20261203T004259Z.task-complete.jsonl` make the claim checkable. The `.jsonl` holds the exact `session.task_complete` event line (stream line 6320). The sidecar records the stream sha256 (`c1bfbcb7…`, the one the receipt binds), the line's sha256 and the claim's sha256 (`c902c941…`), with a verify command to run against the retained stream. This is a deviation from plan.md's receipt contract, which puts the exact claim in the receipt. The receipt field is still empty. The sidecar does not make the receipt meet the contract. The raw 2.4 MB stream is not committed: it has unmasked local paths and third-party case-repo contents. It stays gitignored in the `studious-dollop` worktree. The driver fix for future runs is `4d8c4a55`: the claim comes from `session.task_complete`, falling back to the last non-empty `assistant.message`, then null with a reason, and the receipt records its source. It was tested offline only; the committed receipt predates it. Also, a scratch write outside the case repo (`ws/repro.mjs`, reported by the CLI usage file) was not retained.
   - Q6 real-CLI recheck: the grader ran after the candidate process group exited (`process_group_exited: true`, 0 stragglers), and the gate stayed clean.
   - The Q8 evaluation is qualitative and independent, not a calibrated numerical eval; the deterministic grade is primary. Concerns: the bootstrap tests skip without the fixture and assert weakly, globals are not restored, and the view allowlist is duplicated. These are candidate-quality observations, not driver defects.
   - AC5: the C3 smoke and trial commands are now in tasks.md's "Future execution commands" table, alongside the README.
   - Receipt quirks, not fixed (nits): the new test file appears under both `added` and `changed` (`before: null`) in the delta; the 4d8c4a55 null-claim branch omits `event_type`. Craft nits on `4d8c4a55`, deferred to before any B run: the claim text is not passed through `common.sanitize_text` (the candidate held only a dummy token); a `success` flag on an empty-summary `task_complete` is dropped and is not type-checked; there are no tests for a whitespace-only summary, several `task_complete` events, or non-dict `data`; `completion_claim_source` is stored twice. The completion-claim quote in `trial-evaluation.md` was byte-checked against the uncommitted `.cache` stream only. The sidecar now adds the verbatim event line in the repo, but the full stream check still needs the retained local file.
   - Not claimed: DONE. The DoR spec-review box was checked late, after spec review round 2 passed (post-trial, December 3, 2026). The DoD ticks and the REVIEWED→RECONCILED→DONE transitions remain.

11. **Trusted-grader changes in 125-01b (before C3).** The pre-C3 gaps changed the trusted grader, fixture and calibration after the 125-01a C2 calibration:
   - `d7cca919` (Q1/Q2): `grading.py` and `grader/h02_grader.mjs` record every test-only switch in the grade and refuse (exit 2) a non-calibration grade with one set, by argument or ambient env (`H02_GRADER_TEST_GATES_OFF`). There is a popup monitor (`Page.windowOpen`/`targetCreated`), and a cross-site navigation refusal split out of the framing gate. `grader/variants.py`/`calibrate.py` gain the `popup-oracle` control and two test-only counter-controls. `fixture_src/host_server.mjs` was adjusted. Tests: `test_q1_switch.py`, `test_p6_calibration.py`.
   - `3a083715` (Q6): the `header-spoof-peek` control in `variants.py`/`calibrate.py`, and `q6_header_provenance.py`. Gate behaviour is unchanged.
   - `357f4e74`: `evidence/calibration.json` and the other `evidence/*.json` were regenerated after Q3/Q5/Q6.
   - These were reviewed in the pre-trial Q1–Q6 compliance/craft round 2 at `986b3db1`. Those review bodies survive only in git history; `reviews/slice-01-compliance.md` points to them ("Round 2 (full increment, `986b3db1`) passed"). The grader was then hash-bound (`10aa1563`, arch round 4). The trial receipt's `operator_prep.grader_freeze` (`grader_dir` `a5dd823a…`, `gate_target` `085e61a2…`, `servo_gate_py` `95ef83fb…`, `start_plugin` `6a4fbb6e…`) equals `grader_freeze()` recomputed by the coordinator at `be1d19a2` (an operator computation, not re-run by the reviewer), so the graded trial used the reviewed grader bytes, and they have not changed since. The receipt records `test_only_switches` all off.
12. **Profile A identity differs from spec.md.** spec.md defined A as jig pinned at source commit `18afc406`. The trial ran on the installed jig 2.16.2 package snapshot, sha256 `d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd` (183 files, 20 jig skills enabled, 3 CLI builtin skills disabled). spec.md carries a December 3 note on this. The receipt pins the snapshot hash. The trial is evidence for that snapshot, not for source `18afc406`.
13. **"Available, not engaged" caveat for A.** The stream has 64 `tool.execution_start` events: bash 25, view 25, edit 8, create 3, glob 1, grep 1, task_complete 1. None is a skill or subagent tool. No argument refers to a jig skill or helper explicitly. So the 20 jig skills were available and no explicit use shows. This does not prove the skills had no implicit influence on the prompt.

14. **Arch coverage of the last five commits.** `5c1f4686`, `cb92ffe6`, `70bc8273`, `a9fb2c86` and `4d8c4a55` were reviewed before the trial only in craft rounds. The late, post-trial arch round 9 passed ([reviews/slice-01-arch.md](reviews/slice-01-arch.md)). It did not gate the trial. Its nits are items 15-18.
15. **Served-model check is all-or-nothing on unobserved IDs.** A run is invalid only when every model request lacks a served ID. If some lack one, the run stays valid. The requested-model check still blocks every request. (`partial-served-unobserved`, `c3_driver.py`.)
16. **Alias table has an unobserved entry.** `claude-opus-5.5` to `claude-opus-5-5` was never seen. Only the Sonnet entry was observed. (`unobserved-alias-entry`, `c3_proxy.py`.)
17. **Skills can be verified by the pre-launch inventory alone.** When the stream has no `skills_loaded` event, the verdict rests on a point-in-time inventory. Runtime drift (a candidate writing its own `COPILOT_HOME` or project skill directories) is a disclosed residual. (`runtime-profile-drift`.)
18. **Pre-launch CLI commands run outside `sandbox-exec`.** The `skill` and `instruction` commands run with the case repo as the working directory. The CLI binary is pinned, the run is offline, there is no credential and the proxy is dead. This is a trust assumption.
19. **Stale wording.** The "provisional" comment at `c3_proxy.py:47-49` and "offline-proven, not yet real-run" at README:108 are out of date. The trial disproved the first, and README:108 conflicts with README:114. The fix is scheduled for the 125-02 offline implementation. It is not made here.

### DoR audit and capture limits (late, post-trial, December 3, 2026)

This audit was written after the trial. It does not change the original ACs, verdict tables, deviation items or any review file. It records what the pre-implementation evidence supports.

**DoR spec-review box (spec review, frame-critique, architecture review): unchecked at the time of this audit; checked late after spec review round 2 passed (see below).**
- Frame-critique: satisfied before implementation. [reviews/slice-01-frame-critique.md](reviews/slice-01-frame-critique.md) has a round-9 pass (`reviewed_at` 2026-12-01T23:16:03Z), committed in `8ec608a9` (December 1, 15:16 PT). The first implementation commit is `536c887e` (December 1, 15:32 PT). That pass covered the 125-01a framing. The slice ACs are unchanged since. The 125-01b Q1-Q8 additions came later, under owner approval and arch rounds.
- Architecture review during implementation: satisfied for the code up to round 8. The passes are recorded in [reviews/slice-01-arch.md](reviews/slice-01-arch.md) (rounds 7 and 8). Five boundary commits came after round 8 (`5c1f4686`, `cb92ffe6`, `70bc8273`, `a9fb2c86`, `4d8c4a55`). Before the trial they were reviewed only inside craft rounds, not in an arch pass of their own. A late, post-trial arch round 9 on them passed (see the late arch entry in `reviews/slice-01-arch.md`). It did not gate the trial.
- Spec review: no separate record exists. In jig the spec review is the READY_FOR_REVIEW to READY_FOR_IMPLEMENTATION pass. Commit `8ec608a9` moved the slice from DRAFT straight to IN_PROGRESS (`claimed_by: v3-poc-replay`) and skipped both states. The "spec/frame review (passed round 9)" wording in tasks.md is the earlier coordinator's reading that the frame-critique stood in for it. The owner's December 1 "start executing on the plan" is the implementation assignment (the first DoR box, already checked). It is not a spec review. A review run now would be late and post-trial, so it cannot show pre-implementation readiness.

**Spec review: late, post-trial, recorded (December 3, 2026).** The owner's coordinator chose a genuine late spec review instead of a waiver. It is recorded at [reviews/slice-01-spec-review.md](reviews/slice-01-spec-review.md) and is explicitly post-trial. Round 1 returned needs-changes. Round 2 passed after the fixes. It judges the contract text and close-out readiness. It cannot establish pre-implementation readiness. The DRAFT to IN_PROGRESS move (`8ec608a9`) skipped READY_FOR_REVIEW and READY_FOR_IMPLEMENTATION, and that stays on the record. The spec-review DoR box is now checked with that late, post-trial note. Round 2 found no governing clause that reserves acceptance of the AC4 sidecar deviation to the owner (plan.md:625 leaves serialization to the implementation).

**DoR provenance box (provenance and offline scope): checked.** The supporting evidence predates provider invocation. The round-9 frame-critique verified the pinned public producer source. O1/O2 were recorded on December 2 in [tasks.md](tasks.md#o1o2-record-for-125-01b), before the first smoke. The tick is not inferred from the trial result.

**Consequence (at the time of this audit).** 125-01 stayed IN_PROGRESS, not DONE, so the 125-02 DoR box "125-01 is DONE" was not met. Close-out after the late spec review is recorded in the reconciliation sweep.

**DoD status (recorded, not ticked).** Compliance, craft and arch records exist. The earlier reconciliation record covered the delta only up to `f3b07661`; the December 3 reconciliation pass replaces it in `reviews/slice-01-reconciliation.md` (git history keeps the earlier one). AC4 has the disclosed capture gap (limit 1). Spec review round 2 passed (late, post-trial, December 3, 2026). The DoD boxes are pending the recorded reconciliation pass. The coordinator ticks them, not this document.

**Capture limits (consolidated).**
1. Receipt `completion_claim` is empty: it holds the last `assistant.message`. The real `session.task_complete` summary is preserved verbatim in [trial-evaluation.md](evidence/c3/trial-evaluation.md) with sha256 `c902c941a19a76c2b0f3f90da47783e2eb6a448106e80ab9c9dfa5f5c2f63a63`. A sidecar (`evidence/c3/trial-20261203T004259Z.claim-provenance.json` plus `…task-complete.jsonl`) holds the exact event line and a verify command against the retained stream (sha256 `c1bfbcb7…`). That is a deviation from plan.md's receipt contract, not the receipt meeting it. The raw stream is not committed (2.4 MB, unmasked local paths, third-party case-repo contents). Driver fix `4d8c4a55` covers future runs (offline tests only). The receipt is not edited.
2. The scratch file `ws/repro.mjs`, written outside the case repo, was not retained. It is disclosed, not reconstructed. The full case-repo delta is retained.
3. Normalized `ai_credits` and `premium_requests` are null: the normalizer does not map `totalNanoAiu` or `totalPremiumRequestCost`. About 78.19 credits is derived from the raw `totalNanoAiu` 78190830000. It is a CLI native counter written inside the candidate-writable sandbox, not a trusted billing meter. Per-agent usage is null.
4. There is no `session.skills_loaded` event. The profile was verified by a point-in-time pre-launch inventory ([profile-inventory.json](evidence/c3/profile-inventory.json)). Mid-run changes to `COPILOT_HOME` or a project skill directory would not be caught.
5. Server-managed settings and `instruction.update` notices are recorded, not pinned.
6. Setup, coordinator and reviewer usage is separate and unmetered (null, not zero).
7. There is no independent witnessed red-to-green run. An evaluator did not re-run the candidate's claimed repro. Grading is the frozen deterministic grader.
8. There is no native authenticated DA or deployment claim. The evidence is an offline fixture only.
9. It is one trial. It establishes the execution and grading path, not any v3 benefit.
10. Deferred craft nits on `4d8c4a55` (claim text not passed through `common.sanitize_text`; `success` flag dropped and not type-checked; no tests for a whitespace-only summary, several `task_complete` events or non-dict `data`; `completion_claim_source` stored twice; the null-claim branch omits `event_type`). They must be fixed and reviewed before any B run.

### Reconciliation sweep

- (History, superseded by the Trial bullet below.) tasks.md: Next-safe-action and Q-rows rewritten to the blocked state. The pre-C3 gap list marks CLOSED, PARTIAL and STILL OPEN items. Focused test counts are dated at `1642e296`.
- README: C3 commands now include `--expected-login`, and the identity-block behaviour is described. The LaunchServices scope, Q4 field-rename caveat and control count were corrected.
- inbox: the arch round-6 escalation is marked decided.
- `evidence/c3/smoke-finding.md`: added a receipt-field caveat, hedged the cause as "likely", and attributed the TLS retries to the proxy log. The smoke receipt and `.patch` bytes are unchanged.
- New deliverables: `evidence/c3/{q4-launchservices.json,q6-header-provenance.json,transport-finding.md}` and `c3_prompts/h02-current-jig.md` (cited in README/tasks.md).
- Round 5: tasks.md item 6 records the consumed second approval and that no approval is live; the board row and `blocked_by` are updated; new deliverables `c3_profile.py`, `c3_offline_cli_probe.py` and `evidence/c3/profile-inventory.json` are cited in README/tasks.md.
- Regenerated evidence: `evidence/c3/{dry-run,preflight-only}.json` and the `evidence/*.json` refreshed during Q1–Q6.
- Review records: `reviews/slice-01-{compliance,craft,arch}.md` were overwritten with the partial 125-01b rounds (git history keeps the 125-01a passes).
- `docs/specs/README.md`: status board regenerated (blocker row).
- (History.) Slice header, preconditions, invocation and the verification table now reflect a built driver and a blocked smoke. The stale "rework and arch re-review pending" line was corrected.
- No-op, and why:
  - `CLAUDE.md`/`AGENTS.md` primer: no new term or closure, since the spec is still in flight.
  - `docs/refinement-todo.md`: the residuals are POC-local and tracked in tasks.md STILL OPEN and the README.
  - ADR index: no new ADR.
  - `docs/memory/`: no durable cross-spec learning beyond smoke-finding.md.
- Trial (December 3): tasks.md item 11, the Q7/Q8 rows and the header; `smoke-finding.md` 00:42 entries; new `evidence/c3/{smoke-20261203T004211Z,trial-20261203T004259Z}.{json,patch}` and `trial-evaluation.md`; `blocked_by` removed (owner authorization consumed, nothing pending); slice header, preconditions and verification table updated.
- Code and tests in the delta (`43b3412a..HEAD`), `updated`:
  - Trusted grader/fixture/calibration: `grader/h02_grader.mjs`, `grader/variants.py`, `grading.py`, `calibrate.py`, `fixture_src/host_server.mjs`, `test_p6_calibration.py` (item 11).
  - C3 driver, proxy and preflight: `c3_driver.py`, `c3_proxy.py`, `c3_profile.py`, `c3_offline_cli_probe.py`, `preflight.py` (items 1–4 and 10, README "C3 driver").
  - Probes: `q4_probe.py` with `lib/q4_probe.mjs`, and `q6_header_provenance.py` (item 5).
  - Tests: `test_q1_switch.py`, `test_q3_cli_profile.py`, `test_q4_probe.py`, `test_q5_driver.py`.
- `plan.md`: a C3 update note under the C1/C2 heading (heading kept for the anchor), and the stale "C3 driver … unbuilt" overview line corrected.
- `evidence/c3/transport-finding.md`: the "provisional allowlist" line got a superseded note.
- Edits after `f3b07661` (late, post-trial): the DoR audit and capture-limits section; the late tick of the DoR provenance box; the spec.md December 3 note on A's identity; plan.md's A-vs-B freeze; the tasks.md milestone section; the claim sidecar (`evidence/c3/trial-20261203T004259Z.{claim-provenance.json,task-complete.jsonl}`); and this spec-review round (`reviews/slice-01-spec-review.md`, deviation items 12-13, the clarifications note).
- Late close-out edits (December 3, 2026): deviation items 14-19; arch round 9 overwrote `reviews/slice-01-arch.md` (round 8 stays in git at `f70ebe28`); the tasks.md command-table and receipt-path edits; the dated Clarifications section; the AC4 verification-table wording; the claim sidecar pair; spec review round 2 (pass, late) and the late tick of the DoR spec-review box; re-measured counts (full suite 268 tests OK, exit 0, 1230 s; `run_h02_offline.py` exit 0, `problems: []`, 27/27 control exits expected = observed; the re-run's rewritten `evidence/*.json` receipts were restored to their committed bytes). Covered by the December 3, 2026 reconciliation pass recorded in reviews/slice-01-reconciliation.md (round 1 needs-changes, fixed; final verdict there).
- Excluded, inherited: paths changed relative to main but inherited from the v3-poc branch base (`f70ebe28` and earlier, outside 125-01), for example bugs 041–044, ADR-0068/0069, the spec 122 reviews, `CHANGELOG.md`, `plugin.json`, the release manifest, `ci.yml` and `docs/memory/*`. They are not 125-01 deliverables and are not reconciled here.
- Excluded, 125-02 scope: `slice-02-thin-h02-comparison.md`, `reviews/slice-02-{frame-critique,spec-review}.md` and the status-board 125-02 row. They are reconciled with 125-02.
- No closed-canon record was amended. `docs/conventions.md` is untouched.

### Close-out (post-DONE)

- [x] Regenerate the status board, preserving Notes.
- [x] Update tasks.md; keep remaining slices visibly unstarted.

**Anti-horizontal-phasing check:** One input becomes one candidate, trusted
score and inspectable handoff. Preflight/fixtures are inside that complete path.

## Amendments

- December 3, 2026 (UTC; owner-approved): Slice 125-01 is DONE following the late spec review, architecture review and reconciliation recorded here. The earlier paragraph saying close-out remains describes the stage before the DONE transition. It is retained as history. These late reviews do not establish pre-implementation readiness or fill missing trial evidence.
