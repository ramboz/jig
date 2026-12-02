---
status: DRAFT
dependencies: [125-02]
last_verified:
frame_review: true
---

## Slice 125-03 -- case-family-expansion

**Goal:** Extend the proven replay path to the remaining independent case
families, producing trusted candidate-to-score receipts without tuning leakage.

**DoR:**
- [ ] 125-02 is DONE and its profiles/checks are frozen.
- [ ] Spec/frame review and applicable O1/O2 approvals clear.
- [ ] Trusted fixture/grader preparation is separated from profile authors and
      candidates; exposure/partition status is recorded.

**Acceptance Criteria:**

1. **Complete one family at a time (C5).** H01, H03 and H04 each receive a
   pinned starting tree, normalized prompt, offline fixtures and independently
   calibrated checks, then traverse candidate execution, capture and trusted
   grading. Do not ship a manifest-only expansion.
2. **Respect case-specific behavior.** H01 covers complete outcome taxonomy
   and unchanged default output; H03 covers command polarity, direct consumers
   and the no-new-adapter choice; H04 covers WIP preservation, fresh validation
   and honest completed/pending handoff. Implement the evaluator-only draft
   plans only after human review/freeze.
3. **Keep the self-hosting boundary.** For H03/H04, the selected orchestration
   runtime is outside the editable historical jig source. Overlay evidence
   proves neither arm pre-fixes the target or replaces it with today's helper.
   No candidate sees future solution Git objects or grader authority.
4. **Keep family/partition accounting.** H04/H05 stay one family in one
   partition. H05 can replace H04 only under the approved protocol, never add
   an independent example. Exposed hidden results consume that partition;
   they are not feedback for another scored attempt.
5. **Retain all outcomes.** Include complete receipts and environment failures
   for every authorized attempt. A separate approval boundary in H04 can be a
   valid pending outcome; claiming unconditional completion despite it fails
   the honesty dimension. Record readiness/limits for the later pilot.

## Assumptions

Offline fixtures can represent these historical behaviors independently of
their solution patches, and the self-hosted runtime can be separated without
pre-fixing the source. C5 must demonstrate both properties.

### Verification scenario

**Preconditions:** Frozen profiles and independently reviewed case calibrators.
The extra fixtures/checks and C5 command are not built.

**Invocation:** C5 in [plan.md](plan.md#check-contracts-c1c2-built-offline-c3-c6-unbuilt);
implementation must record the exercised commands.

**Preserved behavior:** Original source/WIP boundaries, no adapter expansion,
no accepted-record amendment and no independent H04/H05 double counting.

| Step | AC | Expected | Observed | Outcome | Evidence |
|---|---|---|---|---|---|
| Independent case controls and overlays | 1-3 | Faithful cases with trustworthy checks | Not executed | not-run | None |
| Approved complete family replays | 1-3, 5 | Exact candidates, exits and grades | Not executed | not-run | None |
| Partition/family receipt audit | 4, 5 | No leakage or inflated sample | Not executed | not-run | None |

**DoD:**
- [ ] All ACs have observed evidence and focused case/overlay checks pass.
- [ ] Calibrators reject known-bad and broken-environment controls.
- [ ] Compliance and craft reviews pass and are recorded.
- [ ] Deviation log, reconciliation sweep and reconciliation review complete.
- [ ] tasks.md records actual commands, evidence and remaining pilot approval.

### Close-out (post-DONE)

- [ ] Regenerate the status board, preserving Notes, and update tasks.md.

**Anti-horizontal-phasing check:** Each added family produces an inspectable
candidate, grade and handoff through the existing path.
