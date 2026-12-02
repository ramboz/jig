---
status: IN_PROGRESS
dependencies: []
last_verified:
frame_review: true
arch_review: true
claimed_by: v3-poc-replay
blocked_by: arch escalation (see inbox); C3 owner gates O1/O2
---

## Slice 125-01 -- trusted-h02-replay

**Blocked:** (1) arch escalation — the built Seatbelt profiles are allow-default
plus denies, not the deny-default allowlist plan.md promises; owner picks A
(rebuild deny-default) or B (record the 01a posture, add `open`/`osascript`/
`pbpaste`/`security` escape probes and mach-lookup denies, carry deny-default into
O1). See [reviews/slice-01-arch.md](reviews/slice-01-arch.md). Waiting with it:
craft blockers (forgeable `/__report` handshake records, host-double symlink
escape, silent page scoring `2` not `1`) and compliance items. (2) C3 needs O1/O2.
Offline C1/C2 ran (fake worker only); not a model result, not DONE.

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
recorded O1/O2 approval. The driver and trusted grader are unbuilt.

**Invocation:** C1-C3 in [plan.md](plan.md#check-contracts-all-unbuilt);
concrete commands are to be recorded after implementation.

**Preserved behavior:** Legacy edit/omitted-view support and identity/path
rejections; no actual DA service operation.

| Step | AC | Expected | Observed | Outcome | Evidence |
|---|---|---|---|---|---|
| Fake-worker boundary and negative probes | 1, 3 | Safe path or explicit refusal | Not executed | not-run | None |
| Independent controls through production bootstrap | 2 | Distinguishable bad/good/environment results | Not executed | not-run | None |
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
