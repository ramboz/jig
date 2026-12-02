---
status: DRAFT
dependencies: [125-01]
last_verified:
frame_review: true
arch_review: true
---

## Slice 125-02 -- thin-h02-comparison

**Goal:** Demonstrate one H02 comparison using thinner jig defaults and the
existing deterministic checks, with comparable receipts from both profiles.

**DoR:**
- [ ] 125-01 is DONE with a trusted C3 receipt.
- [ ] Spec/frame review clears; O1/O2 cover the proposed paired development
      work. A prior single-trial approval is insufficient.
- [ ] The profile author has only approved H02 development feedback, not the
      remaining families' hidden graders or solution history.

**Acceptance Criteria:**

1. **Change the interface, retain the checks.** Implement the smallest
   reversible thin-profile proposal after inspecting the first replay. Record
   exactly what instructions/defaults differ. Initially reuse the same pinned
   deterministic check behavior; no safeguard deletion, bypass or runtime
   rewrite is part of the profile.
2. **Comparable H02 pair (C4).** Both profiles use identical source/fixtures,
   host/runtime, worker identities, permissions, tool budget and in-task
   reviewer policy. Record actual subagent identities and total operating
   usage. Profile differences cannot silently change the scoring policy.
3. **Prove profile selection.** Isolation probes show old source/personal
   skills/hooks do not shadow either profile. Refusal and environment-error
   controls still work. Applying a profile does not change application source
   or the independently calibrated H02 grader.
4. **Honest comparison artifact.** Show each final candidate, trusted grade,
   completion discrepancy, preserved behavior, handoff and usage. Distinguish
   development attempts from scored pilot repetitions. Do not infer human
   time or general adopter benefit from model-only observations.
5. **Freeze before expansion.** Record profile/check/overlay hashes and the
   exact changes in plan.md/tasks.md before opening provisionally held-out
   case results. Any later change creates a new experiment revision.

## Assumptions

A thinner instruction surface can invoke the same check behavior without
loading conflicting source-tree machinery. C4 must establish this rather than
assuming that a shared skill format provides runtime equivalence.

### Verification scenario

**Preconditions:** Trusted first replay; approved H02 development scope and
review/scoring policy. C4 is currently unbuilt.

**Invocation:** C4 in [plan.md](plan.md#check-contracts-c1c2-built-offline-c3-c6-unbuilt), then the
recorded implementation command when it exists.

**Preserved behavior:** Same deterministic refusals, evidence semantics and
H02 safety/compatibility checks.

| Step | AC | Expected | Observed | Outcome | Evidence |
|---|---|---|---|---|---|
| Selected-profile and refusal controls | 1, 3 | Intended profile; unchanged check behavior | Not executed | not-run | None |
| Approved H02 paired development replay | 2, 4 | Comparable complete receipts | Not executed | not-run | None |
| Hash/freeze the selected proposal | 5 | Reproducible profile before expansion | Not executed | not-run | None |

**DoD:**
- [ ] All ACs have observed evidence; focused profile/behavior checks pass.
- [ ] Checks fail when profile selection or required refusals are broken.
- [ ] Compliance, craft and architecture reviews pass and are recorded.
- [ ] Deviation log, leanness/reconciliation sweep and reconciliation review
      are complete. No positive architecture claim exceeds the bounded need.
- [ ] tasks.md names real commands, evidence, remaining gates and next action.

### Close-out (post-DONE)

- [ ] Regenerate the status board, preserving Notes, and update tasks.md.

**Anti-horizontal-phasing check:** The profile is usable on a complete H02
replay and produces a comparison, rather than only a new prompt/template.
