---
status: IN_PROGRESS
dependencies: [125-02]
last_verified:
frame_review: true
arch_review: true
claimed_by: h04-offline-preparation
---

## Slice 125-03 -- case-family-expansion

**Goal:** Extend the proven replay path to the remaining independent case
families, producing trusted candidate-to-score receipts without tuning leakage.

**DoR:**
- [ ] 125-02 is DONE and its profiles/checks are frozen.
- [ ] Spec/frame review and applicable O1/O2 approvals clear.
- [ ] Trusted fixture/grader preparation is separated from profile authors and
      candidates; exposure/partition status is recorded.

DoR scope split (added December 3, 2026; corrected after rounds 1 to 4 of
the preimplementation reviews). The boxes above, the acceptance criteria and the
DoD are unchanged and unticked. The owner confirmed offline preparation of one
H04-only setup. That increment is partial preparation. It satisfies no AC and
ticks no box. Round 5 of the spec review then passed, and on the coordinator's
instruction the slice moved from DRAFT to IN_PROGRESS in one helper transition,
with a local claim and no READY_FOR_IMPLEMENTATION step. It moves no further
here. The reviews cover the H04 offline subset only. They clear no DoR
for H01, H03 or the full C5. The increment covers a pinned H04 starting tree
with the WIP preserved, one byte-identical A/B request, faithful fixtures and a
validation environment, a runtime/target separation audit in both directions
with synthetic controls, an offline command that prints explicit PENDING and
BLOCKED labels, an assessment protocol proposal and independent setup reviews.
It works toward the third box: the exposure and partition record is in
[tasks.md](tasks.md#h04-offline-preparation-milestone-december-3-2026). It
needs the spec and frame review half of the second box. The O1/O2 approval
half, plus a fresh H04 approval reference, is needed before any provider
invocation. The increment involves no provider invocation, credential, network
probe, smoke, candidate start or scored evaluation. The CLI listing probe (T3
in tasks.md) starts the pinned binary only if its own tests show, structurally,
that it carries no candidate task, provider, credential or network path. That
means a deny-default profile with no network permit. A dead proxy variable is
not proof. Otherwise the probe does not run, and what it would show stays
UNKNOWN. H01 and H03 are outside it.
Candidate execution, capture and trusted grading (AC1), the observed H04
behavior (AC2), observed overlay evidence (AC3), the partition audit of real
receipts (AC4) and retained outcomes (AC5) stay open. AC2's human review and
freeze of the evaluator-only draft plans is an owner-only gate. The owner
answered it for draft plan v2 on December 3, 2026, for offline implementation
only, after reviewing the [human-review packet](h04-human-review-packet.md). The
verbatim record is in [tasks.md](tasks.md#owner-gates). The evaluator target and
its controls are built to that owner-frozen draft, on a trusted path outside the
H02 grader tree, and the build starts only once the setup reviews clear. The
built evaluator is unfrozen and unapproved until its own freeze. Offline
control runs of it can be reported as observed evidence, and nothing in this
increment is called calibrated. AC2 is not satisfied or reworded, and its
observed H04 behavior stays open. Any candidate or live use needs that second
freeze and a new approval. The slice declares `arch_review: true`, because the
setup touches the isolation and routing boundary. Its gated REVIEWED transition
then needs a passing arch verdict as well as compliance and craft. The proposed
design is in
[plan.md](plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only).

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
