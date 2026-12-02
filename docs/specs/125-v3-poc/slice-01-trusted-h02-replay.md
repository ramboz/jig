---
status: IN_PROGRESS
dependencies: []
last_verified:
frame_review: true
arch_review: true
claimed_by: v3-poc-replay
blocked_by: C3 smoke refused by Copilot CLI account policy (owner credential choice + second smoke approval)
---

## Slice 125-01 -- trusted-h02-replay

**Blocked:** the one approved smoke was refused by Copilot CLI account policy before any model call (evidence/c3/smoke-finding.md). The owner must choose the proxy credential and approve a second smoke before the single trial can run.
The arch escalation on the Seatbelt posture was decided December 1, 2026 (owner:
option A, deny-by-default for worker and Chrome/grader profiles; see
[tasks.md](tasks.md#local-decisions-and-stop-rules)); rework and arch re-review
pending. Offline C1/C2 only; not a model result, not DONE.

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
(`experiments/v3-poc/`, deny-by-default Seatbelt); the C3 driver against the real CLI is unbuilt.

**Invocation:** C1-C3 in [plan.md](plan.md#check-contracts-c1c2-built-offline-c3-c6-unbuilt);
C1/C2 commands are recorded in [tasks.md](tasks.md#future-execution-commands); C3 commands are not yet defined.

**Preserved behavior:** Legacy edit/omitted-view support and identity/path
rejections; no actual DA service operation.

| Step | AC | Expected | Observed | Outcome | Evidence |
|---|---|---|---|---|---|
| Fake-worker boundary and negative probes | 1, 3 | Safe path or explicit refusal | Deny-default worker and Chrome profiles: all boundary probes refused (EPERM-class only), non-vacuity controls allowed under a permissive profile; fake worker ran under the worker profile; helper-handshake, malformed, timeout, missing-runtime and forged-score modes each produced their own receipt | pass (offline, fake worker) | `evidence/isolation.json`, `isolation-minimality.json`, `worker.json`, `worker-modes.json` |
| Independent controls through production bootstrap | 2 | Distinguishable bad/good/environment results | known-bad 0.4/exit 1; known-good 1.0/exit 0; canary-broken and transform-test exit 2; import-rewritten-unreachable, silent-page, forging-page, both symlink controls 0.0/exit 1; 7 mutants exit 1 (0.6-0.8); 1e8216e5 pin agrees; payload equality holds | pass (offline) | `evidence/calibration.json`, `grade.json` |
| One approved A candidate and trusted grade | 3-5 | Complete receipt and grade, including any failure | Not executed | not-run | None |

**DoD:**
- [ ] All ACs have observed evidence; focused contract tests and affected
      existing checks pass, including negative/isolation cases.
- [ ] New checks demonstrate failure when the guarded behavior is removed.
- [ ] Compliance, craft and required architecture review pass and are recorded.
- [ ] Deviation log and reconciliation sweep are written; reconciliation
      review passes. No approval or historical result is fabricated.
- [ ] Concrete commands, receipt links and the next safe action are durable.

### Close-out (post-DONE)

- [ ] Regenerate the status board, preserving Notes.
- [ ] Update tasks.md; keep remaining slices visibly unstarted.

**Anti-horizontal-phasing check:** One input becomes one candidate, trusted
score and inspectable handoff. Preflight/fixtures are inside that complete path.
