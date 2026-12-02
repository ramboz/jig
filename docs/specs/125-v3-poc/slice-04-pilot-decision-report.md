---
status: DRAFT
dependencies: [125-03]
last_verified:
frame_review: true
---

## Slice 125-04 -- pilot-decision-report

**Goal:** Execute only the approved repeated comparison and deliver a
reproducible decision report with its failures, cost limits and uncertainty.

**DoR:**
- [ ] 125-03 is DONE with calibrated family support and complete receipts.
- [ ] Spec/frame review clears; O1/O2/O3 explicitly cover the final matrix.
- [ ] Freeze includes sample/partitions, profiles, all role identities,
      rubric/tolerances, run order, limits and retry/replacement policy.
- [ ] Any required real human observation is arranged or marked unavailable;
      model proxies will not be labeled human measurements.

**Acceptance Criteria:**

1. **Approved assignments only (C6).** The proposed 4 x 2 x 3 = 24 scored
   trials run only if approved. If the owner changes the design, record the
   change before dispatch. Preserve every assigned trial and attempt,
   including failures, timeouts, retries and interventions.
2. **No hidden-feedback optimization.** Score captured final candidates under
   the frozen rubric, outside candidate authority. No improve-until-hidden-
   tests-pass loop or success-only retry selection. Drift or leakage marks
   affected evidence invalid and stops the relevant comparison.
3. **Separate the measures.** Report correctness, false completion, preserved
   behavior, scope/authority, handoff recovery, interventions and process
   adherence independently. Include all operating roles' usage, independent
   grader/setup totals separately, and unknown fields as null.
4. **Separate development and held-out evidence.** H02 gets its own results.
   State the remaining independent family count, held-out exposure and
   denominator. H05 never enlarges that count. No unobserved human minutes or
   broad adopter usability claims.
5. **Make a bounded decision possible.** Compare results with owner-approved
   practical tolerances, show uncertainty and missing evidence, and recommend
   retain/revise/stop/further measurement. Link reproducible sanitized receipts.
   Obtain O4 for any product/release change. The pilot itself authorizes no
   safeguard removal, rewrite or semver release.

## Assumptions

The selected runtime will continue exposing enough identity/usage evidence
through the approved batch to support comparison. Treat any loss or drift as
an evidence gap; an ID pin does not guarantee unchanged server behavior.

### Verification scenario

**Preconditions:** Recorded approval and freeze; enforceable limits. C6 and
the report do not exist yet.

**Invocation:** C6 in [plan.md](plan.md#check-contracts-c1c2-built-offline-c3-c6-unbuilt), using
concrete commands added by the earlier slices.

**Preserved behavior:** Frozen criteria, complete denominator and no live
service/remote writes.

| Step | AC | Expected | Observed | Outcome | Evidence |
|---|---|---|---|---|---|
| Assignment/freeze/limit audit | 1, 2 | Complete approved matrix before launch | Not executed | not-run | None |
| Approved dispatch and independent scoring | 1-4 | Every outcome retained under frozen policy | Not executed | not-run | None |
| Receipt-backed decision report | 3-5 | Honest bounded conclusion | Not executed | not-run | None |

**DoD:**
- [ ] All ACs have observed evidence; receipt completeness and accounting
      checks pass, including missing/failed-attempt negative controls.
- [ ] Compliance and craft review pass and are recorded.
- [ ] Deviation log, reconciliation sweep and reconciliation review complete.
- [ ] Research/release links reflect the actual evidence; no shipping or
      owner-decision claim is inferred from implementation completion.

### Close-out (post-DONE)

- [ ] Regenerate the board, preserving Notes; update tasks.md.
- [ ] Apply primer hygiene only if a real active-spec entry needs compression.
- [ ] Leave the candidate release unchanged until an explicit owner decision.

**Anti-horizontal-phasing check:** An approved assignment set becomes an
auditable comparison and decision report, with no separate report-only phase.
