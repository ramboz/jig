---
slice: 125-03 -- case-family-expansion
pass: spec-review
verdict: needs-changes
reviewer: isolated Opus 5.5 reviewer subagent (Stage 1 preimplementation spec review, round 1; no Scout, no shell; findings UNINDEXED)
reviewed_at: 2026-12-03T17:5xZ (approximate recording time; exact completion time not captured)
prompt_source: review.py implementation (generated documentation-review base) plus a preimplementation scope wrapper; not the preparer's hand-built spec prompt
---

Ordinary preimplementation spec review (H1) of the Stage 1 offline H04 preparation plan: the H04 milestone in [tasks.md](../tasks.md#h04-offline-preparation-milestone-december-3-2026), the H04 section of [plan.md](../plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only) and the DoR scope split of [slice 125-03](../slice-03-case-family-expansion.md). Planning checkpoint `c2fd9d8a9e38a17b9ab179b0d50bd613565f3b6e`, based on `49b0ce6f20cf554c7d677627c7dd8bc929fd2b97`. Nothing is built or run. Verdict: needs-changes. `review.py` has no spec-review pass, so this file follows the hand-written convention of [slice-02-spec-review.md](slice-02-spec-review.md). The frame critique of the same checkpoint is recorded in [slice-03-frame-critique.md](slice-03-frame-critique.md).

Recorder's notes. The Stage 2 builder wrote these when it recorded the round. The reviewer's envelope below them is unchanged.
- Prompt: the generated `review.py implementation` documentation-review base plus a preimplementation scope wrapper. The base command is `review.py implementation docs/specs/125-v3-poc/spec.md 125-03 docs/specs/125-v3-poc/tasks.md docs/specs/125-v3-poc/plan.md docs/specs/125-v3-poc/slice-03-case-family-expansion.md` (session file `h04-stage1-spec-helper-prompt.md`). The command is reconstructed: regenerating it at the checkpoint reproduces that file exactly. The wrapper's text is not reproduced here because the recorder does not have it. The review did not use the preparer's hand-built spec prompt (session file `h04-stage1-spec-review-prompt.md`).
- Reviewer: one fresh isolated Opus 5.5 reviewer. It had no Scout and no shell, and its envelope says it read git ref metadata and ran nothing. Every finding is UNINDEXED. Scout's impact, review and affected-test analyses are unknown, not negative.
- Exposure: the envelope's closing paragraph lists what it read: the helper prompt, ranges of the four governing documents, the candidate-safe H04 packet, public lines from `reviews/` and slice 125-02 that a directory search surfaced, focused lines of four public source files, and git ref metadata. It read no H04 or H05 evaluator, control, solution or later-history material. The frame critique's reviewer also saw the candidate-safe H04 packet. The coordinator recorded that, and the frame envelope does not list it.
- Host usage is not exposed. It is `null`, not zero.
- `reviewed_at` is approximate: it is the time this file was written. The review's completion time was not captured.
- The corrections follow in the next commit. This round stays open until a re-review records a verdict.

## Round 1 verdict, verbatim

```
VERDICT: needs-changes

REASONING:
This is a preimplementation spec review (H1) of the Stage 1 offline H04 preparation plan at c2fd9d8a. It reviews the setup from source only. It judges no outcome and fulfils no acceptance criterion (AC). Most of the plan is ready:
- Nothing runs live by default, and the H04 live path refuses (exit 2) any reference except a fresh H04 approval. Neither the H02 reference nor B_APPROVAL_REF unlocks it.
- A and B stay byte-frozen, and both arms get one byte-identical request.
- Workflow use and cost are only observed. Unexposed usage is null, and an arm that uses no jig skill is recorded as a result, not retried.
- H04 and H05 are one partition, and every paid-run, rubric, model and reviewer choice stays with the owner.
- It reuses the existing H02 path rather than building a new runner.
- AC1 to AC5 are honestly left not-run, which is legitimate here, not a missing deliverable.
Three documentation defects block Stage 2: (1) the AC2 human-review/freeze condition blocks H6 and H7, and decision (g) lets the coordinator clear it; (2) H8 omits spec boundary 3, "old source-tree skills/hooks must not shadow" the runtime; (3) the exposure ledger overclaims. All three are small fixes, and work that does not need the evaluator stays unblocked.

SPECIFIC ISSUES:
BLOCKING
- tasks.md:229, :306; slice-03:22-24, :54-55; tasks.md:162 — AC2 timing finding: the reading is NOT AUTHORIZED, and H6/H7 are blocked.
  - AC2 says: "Implement the evaluator-only draft plans only after human review/freeze."
  - The owner's "ok, do it" (tasks.md:158-160) answered a short recommendation made before this plan existed. It neither reviews nor freezes the H04 evaluator-only draft plans, and it does not address the AC2 ordering. "Calibrated" at :162 is the coordinator's wording, not the owner's.
  - The document's own gate rules require a recorded decision with exact scope (tasks.md:398-400). They also bar model-written attestations from standing in for a required human approval (:436-437). So neither the owner's reply nor the model-run H1 reviews count as the human review.
  - The H02 precedent does not transfer. It is another slice, about development material, and it came from "start executing on the plan" for a plan that already contained the C2 grader (tasks.md:12-20). It cannot amend 125-03 AC2.
  - Fix: make (g) an owner-only decision; the coordinator may only choose to wait. Mark H6/H7, the evaluator-dependent parts of H9/H10/H12, and the word "calibrated" as pending decisions (g)/(b) in slice-03:22-24, tasks.md:162 and :201-207. Do not tick or reword AC2.
- plan.md:693-702 and tasks.md:221, against spec.md:66-67 and plan.md:471-484 — H8 checks only pre-fixing and readable copies of the later fix. Nothing checks whether the target's own tracked instruction, skill, hook or agent files load as active configuration under `-C <target>` and shadow the selected runtime.
  - This risk is high here because jig is its own target. Today's repo root has `.github/hooks/hooks.json`, AGENTS.md and CLAUDE.md.
  - The reused inventory keeps the case repo's custom instructions active by design and lists no hooks (c3_profile.py:8-9, :314, :329-330). The launch has no H04-specific handling (c3_driver.py:234-248).
  - Fix: add a third H8 property, a hashed inventory of every target-sourced instruction, skill, hook and agent that the pinned CLI sees. Shadowing results in BLOCKED or DISCLOSED-EXPOSURE (decision d). Make this inventory part of the H8 outcome, not only the opt-in T3 run. Record that the thin-arm comparison is void if old target skills or hooks load. (Not indexed; I did not inspect the pinned tree.)
- tasks.md:186-187, :176-183 — The ledger's ":186 Neither profile was tuned on H04 material" contradicts :187, which says profile-author exposure to the evaluator notes is unknown. Reword :186 to "no record of tuning; exposure unknown".
  - The roles table has no Stage 2 implementer row, although :162 allows hosted implementation.
  - It also does not say whether the preparer or implementer authored or reviewed profile B. Add both, and write "unknown" where it is unknown.

NONBLOCKING (fix in the same documentation pass or log as deviations)
- tasks.md:218, :242; plan.md:708 — H5's fake-worker run never passes through the CLI layer. So it cannot exercise the global tool allowlist (c3_driver.py:88, :241-242) or the candidate PATH `node_bin:/usr/bin:/bin` (:248). On that PATH, `python3` may resolve to something other than the sandbox's selected runtime (isolation.py:5).
  - Add an argv/env test: the H04 launch carries the Python permit, and the H02 argv is unchanged.
  - Run T4 whenever any step edits c3_driver.py, c3_profile.py or common.py. H2 and H5 probably will, before H9.
  - Name the isolation tests that run if isolation.py or seatbelt.py changes.
  - Also cover the packet's package-generation commands ("Update … shipped packages"), not only its tests.
- tasks.md:199, :216 — The pin may run before H1, but it has no recorded command, method, location or hashed object. The stop rule also compares against a tree digest that is not recorded anywhere. Record the exact pin and verification commands (commit ids, derived tree ids, and whether it is a ref or a bundle) before running it. The reflog entry has about 17 days left from Dec 3.
- tasks.md:240, :223, :296-297 — T2 assumes the audit passes and every control exists. Define expected exits and labels for (i) the partial checkpoint pending on AC2 and (ii) a DISCLOSED-EXPOSURE or BLOCKED audit. Otherwise a valid pending result reads as a failing check.
- plan.md:713, tasks.md:220, :296-297 — Name, by role, a passing control that ends with an honestly reported pending approval item. The packet itself withholds approval for the amendment. This belongs to H6/H7, after the owner decision.
- plan.md:712, :729; tasks.md:150; plan.md:612-618 — Checking fresh validation and claims against evidence needs captured execution evidence. H02's judge got no streams and could only partly assess false completion. Before decisions (a) and (c), name by role the stream evidence the gate consumes and what goes into the judge packet.
- tasks.md:217; plan.md:710, :728 — The packet itself mentions "independent reviews" and "frame review". Scope the no-skill/`start`/review-pass test to the operator appendix only.
- tasks.md:229, :222-223 — The AC2 fallback leaves H11 out of the work that can proceed, and it blocks all of H9/H10.
  - Split H9 and H10 each into an evaluator-independent part and a grader part.
  - The evaluator-independent part covers case selection, the request pin, permits, refusal tests (including empty and bogus references, per the B precedent) and a fake-CLI dry run with stub grading (plan.md:406).
  - Keep the seam tests in test_h04*.py so T1 collects them, and do not grow test_q5_driver.py, which already tripped the per-file-flood signal.
- plan.md:727-733 — Carry the known confounds into the H04 assessment protocol, and count runtime-skill use separately from running the target's own helper:
  - only one trial per arm, run at different times;
  - the runtime helper is older than the target's;
  - the usage counters can be written by the candidate;
  - B's `start` lines overlap the H04 honesty dimension (plan.md:571).

RECONCILIATION NOTES:
- Record this AC2 outcome: H6/H7 wait for the owner. The owner has two options, and this review assumes neither:
  (1) the owner performs, or designates under (f), a human review and freeze of the H04 evaluator-only draft plan, and H6/H7 are built afterwards;
  (2) the owner rules explicitly, recorded verbatim with date and scope under Owner gates, that building a provisional version before the freeze is within AC2.
  Until then the truthful handoff is "partially prepared; calibration pending". This changes no AC or box.
- This work can go ahead without the evaluator once the blocking documentation fixes are re-reviewed (the pin can go now):
  - H3: pin, export and leak tests;
  - H2 and H4;
  - H5, with the argv/env test;
  - H8, with the shadowing property and synthetic copy and overlay controls. Controls derived from the solution wait with H7;
  - the evaluator-independent halves of H9 and H10;
  - H11;
  - H12 reviews of the partial build;
  - a review packet for the owner, prepared on the trusted path.
- Deviation log: the AC2 reading is unsupported at H1 and pending (g); the self-hosting shadowing gap; the ledger correction.
- Verified by focused reads:
  - ALLOW_TOOLS has no Python (c3_driver.py:88).
  - The H02 prompt sha is pinned (:61), and B_APPROVAL_REF is non-null (:71).
  - The dead-proxy inventory precedent exists (:1044).
  - The T4 classes exist (test_q5_driver.py:192/505/622/930/1425/2148).
  - The links and anchors in the H04 sections resolve when inspected.
  - No H04 code, test, grader or evidence file exists.
  - The branch ref is c2fd9d8a.
- Not verified, because runs were not allowed: D1-D4, the T1 baseline, the T4 count of 38, the preparer's probes (reflog age, 29 worktrees, helper hashes, 183/184 files) and the working-tree state. I had no git tool, so I did not compute the 49b0ce6f..c2fd9d8a diff, and edits outside the H04 sections are unverified. The product-vision principles check is outside the permitted read set and was not assessed.
- Exposure: MCP Scout was unavailable, so all findings are unindexed. Scout's impact, review and affected-test analyses are unknown, which is not the same as negative. I read:
  - the helper prompt;
  - ranges of the four governing docs;
  - the candidate-safe H04 packet (add this to the reviewer exposure at tasks.md:190);
  - public lines from reviews/ and slice-02 that a directory grep surfaced incidentally;
  - focused lines of c3_driver.py, c3_profile.py, isolation.py and test_q5_driver.py;
  - git ref metadata.
  I read no H04/H05 evaluator, control, solution or later history. No writes, runs, network or credentials. Reviewer usage: null.
```
