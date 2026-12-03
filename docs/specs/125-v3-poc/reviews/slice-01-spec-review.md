---
slice: 125-01 -- trusted-h02-replay
pass: spec-review
verdict: pass
reviewer: isolated Opus 5.5 reviewer subagents (round 1 needs-changes; round 2 pass, late/post-trial)
reviewed_at: 2026-12-03T01:5xZ (approximate; exact completion time not captured)
prompt_source: hand-built (review.py has no spec-review pass)
---

**Late, post-trial spec review.** Performed December 3, 2026, after the single real H02 trial (trial-20261203T004259Z) had already run. It judges the contract text and close-out readiness only. It does not and cannot establish that the slice was ready before implementation: the slice went from DRAFT straight to IN_PROGRESS (`8ec608a9`), skipping READY_FOR_REVIEW and READY_FOR_IMPLEMENTATION, and the round-9 frame critique is not a spec review. `review.py` has no spec-review pass, so the coordinator wrote the prompt by hand; the reviewer saw only the governing artifacts and repository, not the implementation conversation.

## Round 1 verdict, verbatim

VERDICT: needs-changes

## A. Spec review (late, post-trial)

This review happened after the trial (December 3, 2026). It judges the contract text only. It cannot show that the slice was ready before implementation: commit `8ec608a9` moved it from DRAFT straight to IN_PROGRESS, and the round-9 frame-critique is not a spec review.

**Fit to implement as written:** broadly yes. The Goal is clear and the slice is cut vertically: one input becomes one candidate, a trusted score and a handoff. AC1–AC3 can be tested and match plan.md's C1 and C2 contracts and the receipt contract. AC4 matches C3: exit 0/1 is scored, exit 2 is an environment error, and a failed candidate is not called fixed. But five ambiguities would have needed clarification first, and the first caused the real defect:

1. **AC4, completion claim.** AC4 says the claim is "retained" but not where. plan.md's receipt contract (State row) requires the "exact completion claim" in the durable trial record, so the receipt is the intended home. AC4 also doesn't define the claim: final message or task-complete event. That gap is exactly how the receipt ended up with an empty claim.
2. **AC4, "exact final tree/dirty delta".** It doesn't say whether this means the case repo only or the whole run workspace. This decides whether the unretained scratch file `ws/repro.mjs` is a gap.
3. **AC3, identity.** "Missing identity/access blocks launch" (checked before launch) is mixed with "actual model identities for every role/subagent" (only known after the run). Nothing says what happens when subagent identity isn't exposed.
4. **AC5, vague terms.** "Scoring commands" is undefined: it could mean standalone re-scoring of a retained candidate. "Starts before this end-to-end proof" doesn't say whether the proof is the trial or DONE, or whether "starts" includes drafting the B proposal.
5. **Slice vs spec.md on profile A.** spec.md defines A as jig pinned at `18afc406`. The trial actually ran on the installed 2.16.2 package snapshot `d80803ea`. spec.md notes this, but the slice's deviation log doesn't. tasks.md:97 also records that A shows "jig available, not engaged", and that is missing from the slice too.

**Verification scenario.** The Preconditions and Invocation text has been rewritten to describe what was built and run. It is honest, but it no longer reads as preconditions. The table's AC4 row honestly says "pass (grade); capture gap disclosed".

## B. Close-out readiness (per DoD box)

1. **All ACs have observed evidence; tests pass — not supportable yet.**
   - AC1–AC3 have evidence: `evidence/{isolation,worker-modes,calibration}.json`, and the trial receipt pins identities.
   - AC4 is unmet in the receipt. The receipt holds `"completion_claim": {"event_type": "assistant.message", "text": ""}` (trial json:37–40). This is not just a disclosed gap.
     - The real claim is copied verbatim into `trial-evaluation.md` with sha256 `c902c941…`.
     - Its only source is the stream in `artifacts.dir` under `.worktrees/studious-dollop/…/.cache` (gitignored, in another worktree). The receipt binds that stream's hash (`c1bfbcb7…`), but nothing in the repo lets anyone check the quoted claim against it.
     - So the claim's text is kept in the repo, but its provenance is not durable.
   - `ws/repro.mjs` is lost. This is acceptable only if "final tree" means the case repo; that needs an owner reading.
   - The full test suite has not been re-run since `4d8c4a55`. tasks.md says "full-suite count is re-measured at the next full run", and craft round 7 says the full `test_q5_driver` hasn't been rerun.
   - Fix (offline, no new run):
     - If a secret scan is clean, commit the raw `stream.jsonl` under `evidence/c3/`. Confirm its sha matches `c1bfbcb7…` and the summary matches `c902c941…`.
     - Or, if committing it is refused, add a sidecar file next to the receipt (receipt left unedited). It should record the stream sha, the event id and the claim sha, and the owner should explicitly accept AC4 as a deviation.
   - Also re-run the full unittest suite and `run_h02_offline.py`.

2. **New checks fail when the guarded behavior is removed — supportable, with gaps disclosed.**
   - Compliance round 3 removed the guard and saw the test fail. Craft round 7 found three of the four `4d8c4a55` tests fail on the old code; the fourth fails with a KeyError rather than an assertion. The calibration counter-controls are recorded.
   - The missing Q6 gate-off counter-control is a disclosed nit (deviation item 7).

3. **Compliance, craft and required architecture review pass — partly supportable.**
   - Compliance passed in round 3 (`be1d19a2`) and craft in round 7. Both used paraphrased prompts, which is disclosed.
   - The last arch pass is round 8 (2026-12-02T21:55Z, `reviews/slice-01-arch.md`). Several later boundary changes had no arch pass of their own: the `5c1f4686` allowlist change, the `cb92ffe6` proxy decoder/framing and profile pinning, and `70bc8273`/`a9fb2c86`. They were reviewed only inside craft rounds 4–5, as "combined … boundary" reviews.
   - The slice says arch passed in "rounds 7 and 8, and later" (DoR audit). No later arch record exists, so that claim is unsupported.

4. **Deviation log written and reconciliation passes — not supportable.**
   - The reconciliation pass covers the delta up to `f3b07661`. Later edits have not been reconciled:
     - the DoR audit and capture-limits section;
     - the late tick of the DoR provenance box;
     - spec.md's December 3 update;
     - plan.md's A-vs-B freeze;
     - the P1 milestone.
   - The deviation log leaves out the `18afc406` → `d80803ea` change to profile A and the "available, not engaged" caveat.
   - I saw no fabrication.

5. **Commands, receipt links and next safe action are durable — nearly supportable.**
   - Present: the C1/C2/C3 commands and the next safe action (tasks.md:33–77 and 269–281).
   - Defects:
     - tasks.md:285–286 points to the slice's `**Blocked:**` line, which no longer exists.
     - Stale counts: the table says 86 tests and 23 controls, while tasks.md:76 says 27/27 controls.
     - The C3 rows leave out the timeout/limit enforcement and negative check that the section itself requires (tasks.md:288–291).
     - There is no standalone command to re-score a retained candidate.
     - The receipt's `artifacts.dir` and patch path point into the `studious-dollop` worktree.
   - **AC5 judged against tasks.md:** met in substance. The commands and evidence paths are recorded, and the B work is drafting only (no B built or run). The stale lines above still need fixing.

**Remaining gates.** DONE also depends on the owner deciding the spec-review exception (option (a) or (b) in the DoR audit), since the DoR spec-review box is still unchecked. None of the fixes below needs a new model run.

## Required changes

- **`evidence/c3/` (new sidecar or committed stream) and the slice's AC4 / deviation item 10 — High.** Make the completion claim checkable from the repo without editing the receipt. Otherwise, record that the owner explicitly accepts AC4 as an unmet deviation.
- **Slice, DoR audit ("rounds 7 and 8, and later") and DoD box 3 — High.** Remove "and later", or run a late, read-only arch pass on the boundary changes after round 8 (`5c1f4686`, `cb92ffe6`, `70bc8273`, `a9fb2c86`, `4d8c4a55`) and record it.
- **`reviews/slice-01-reconciliation.md` — High.** Re-run reconciliation on the edits after `f3b07661`, and add them to the slice's Reconciliation sweep.
- **Slice deviation log — Medium.** Add the `18afc406` → `d80803ea` change to profile A and the "available, not engaged" caveat.
- **tasks.md "Next safe action" / test evidence — Medium.** Re-run the full offline unittest suite and `run_h02_offline.py`, then record the counts.
- **tasks.md "Future execution commands" — Low.** Fix the stale `**Blocked:**` pointer and the 86/23 counts. Add the limit/timeout and negative-check details to the C3 rows. Add, or explicitly rule out, a standalone re-score command. Note the worktree-specific paths in the receipt.
- **Slice ACs 3–5 wording — Low.** If the contract is reused (e.g. in 125-02), clarify where the claim lives and how it is derived, the scope of the final tree, how post-launch identity is checked, and what "starts" means.

## Reconciliation notes

- The slice's AC4 verification row says "pass (grade)", but the receipt doesn't meet the plan's "exact completion claim" requirement.
- The arch-coverage wording overstates the arch record.
- The reconciliation pass predates the DoR audit section.

## Round 2 (December 3, 2026, late, post-trial), isolated Opus 5.5, hand-built prompt — verdict verbatim

VERDICT: pass

**Scope.** I did this review on December 3, 2026, after the trial (`trial-20261203T004259Z`) had already run. It covers the contract text and how ready the slice is to close. It cannot show the slice was ready before implementation: commit `8ec608a9` moved it from DRAFT straight to IN_PROGRESS, skipping READY_FOR_REVIEW and READY_FOR_IMPLEMENTATION. The slice records that skip at line 215. My findings come from reading the files only; no Scout index was used. I could not run `git diff f70ebe28`, so I judged the round-1 responses from the current text.

## A. Spec text (late)

All round-1 findings are resolved or honestly disclosed:

1. **AC4 completion claim: disclosed honestly, not resolved.**
   - The verification table says "not met in the receipt" (slice:90).
   - Deviation item 10 (slice:182ff) and capture limit 1 say the sidecar does not make the receipt meet plan.md:633 ("exact completion claim").
   - The receipt is unedited: `completion_claim.text: ""` (trial json:37–39).
2. **Sidecar binding.**
   - The retained stream exists at `studious-dollop/experiments/v3-poc/.cache/c3-runs/trial-20261203T004259Z/stream.jsonl`.
   - I have no shell, so I could not run the verify command. Instead I read stream line 6320 directly. It matches `trial-20261203T004259Z.task-complete.jsonl` text for text (same event id `db759091…`).
   - The receipt binds the stream sha the sidecar names, `c1bfbcb7…` (json:32 and json:85).
   - Unconfirmed: the sha256 values, and the excerpt's trailing newline, were not checked by hash.
   - Not committing the raw stream is a justified, disclosed deviation.
3. **Is accepting the deviation reserved to the owner? No.** I found no governing clause in spec.md, plan.md or tasks.md that requires owner acceptance of the AC4 deviation.
   - The only source of that requirement is round-1's own recommendation (spec-review.md:42 and :78).
   - plan.md:625 says "The concrete serialization is an implementation choice."
   - tasks.md:96 gives the DoD/DONE tick to the coordinator.
4. **Clarifications (slice:57).** They are dated December 3, 2026, post-trial, and say "original ACs unchanged". They are not backdated, and they cover all four ambiguity points round 1 raised.
5. **Profile A identity (`18afc406` → `d80803ea`) and "available, not engaged".** Added as deviation items 12 and 13.
6. **Arch coverage.**
   - The "and later" wording is gone.
   - Deviation item 14 (slice:199) and the DoR audit cite late arch round 9: `reviews/slice-01-arch.md:4–18`, verdict pass, reviewed 2026-12-03T01:59Z, covering the five commits.
   - Both say it did not gate the trial. Its nits are recorded as items 15–18.
7. **tasks.md fixes.**
   - The stale `**Blocked:**` pointer is gone.
   - The old 86/23 counts are now labelled historical.
   - The C3 rows now include limits and negative checks (tasks:280–281).
   - Re-scoring is explicitly ruled out (tasks:282).
   - The worktree paths in the receipt are disclosed (tasks:291).
8. **Record preserved.** The ACs, the verification table outcomes, deviation items 1–11, the round-1 verbatim verdict and the receipts appear intact.

Non-blocking:
- **tasks.md:115** still says "spec/frame review (passed round 9)" in the historical 125-01a row. The DoR audit explains it, but the row has no inline caveat. A pointer would help.
- **slice:204 (item 19).** The stale code and README wording is deferred to 125-02. That is acceptable, and it is disclosed.

## B. Close-out readiness (per DoD box)

1. **ACs evidenced and tests pass: pending, not blocking.**
   - AC1–AC3 and AC5 are met.
   - AC4 is met apart from the disclosed receipt-claim gap.
   - The full-suite count and `run_h02_offline.py` count are still `<re-measured …>` placeholders (tasks:73, 115, 278, 279). This must be filled in before the box is ticked.
2. **Negative checks: supportable.** The missing Q6 gate-off counter-control is disclosed (item 7).
3. **Compliance, craft and arch reviews: supportable.** Compliance round 3, craft rounds 3–6 and arch rounds 8 and 9 all passed. The paraphrased review prompts are disclosed.
4. **Deviation log and reconciliation: pending.** The sweep entry at slice:260 lists the edits since `f3b07661`, but it leaves several out. The reconciliation re-run must cover:
   - deviation items 14–19;
   - the arch round-9 record that overwrote `reviews/slice-01-arch.md`, with round 8 now only in git at `f70ebe28`;
   - the tasks.md command-table and receipt-path edits (tasks:278–291);
   - the Clarifications section;
   - the verification-table AC4 row rewording (slice:90);
   - the sidecar pair;
   - this spec-review round 2;
   - the DoR spec-review box.

   The box must not be ticked until reconciliation passes.
5. **Commands, links and next safe action: supportable** once the re-measured counts replace the placeholders.

**Remaining gates (owner/coordinator):**
- Tick the DoR spec-review box only on a passing re-review. Record it as late and post-trial; it does not show pre-implementation readiness.
- Run the fresh reconciliation.
- Fill in the re-measured counts.
- Then the DoD ticks and DONE.

Nothing I found misstates evidence, rewrites the record, or leaves an AC unmet without disclosure.
