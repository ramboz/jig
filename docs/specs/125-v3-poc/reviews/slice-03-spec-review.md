---
slice: 125-03 -- case-family-expansion
pass: spec-review
verdict: pass
reviewer: isolated reviewer subagents (round 1: Opus 5.5; rounds 2 to 5: reviewers whose models were not stated to the recorder); Stage 1 preimplementation spec review, latest round 5 (pass); no Scout MCP, no shell; findings UNINDEXED
reviewed_at: 2026-12-03T22:3xZ (round 5, approximate, the time this file was written; round 4 was 2026-12-03T21:4xZ, round 3 was 2026-12-03T20:56Z, round 2 was 2026-12-03T19:47Z and round 1 was 2026-12-03T17:5xZ, approximate; exact completion times not captured)
prompt_source: review.py implementation (generated documentation-review base) plus a preimplementation scope wrapper (round 1), a builder-written scope preamble (rounds 2 and 3) or a short builder-written scope note (rounds 4 and 5); not the preparer's hand-built spec prompt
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

## Round 2 (December 3, 2026), preimplementation spec review of the corrected documents

Ordinary preimplementation spec review (H1, round 2) of the corrected H04 offline preparation plan: the H04 milestone in [tasks.md](../tasks.md#h04-offline-preparation-milestone-december-3-2026), the H04 section of [plan.md](../plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only), the DoR scope split of [slice 125-03](../slice-03-case-family-expansion.md) and the owner packet v2 ([h04-human-review-packet.md](../h04-human-review-packet.md)). Planning checkpoint `3fabb787d9fedba2e4c4b67d27aeb27b0186209c`, based on `49b0ce6f20cf554c7d677627c7dd8bc929fd2b97`. Nothing is built or run. Verdict: needs-changes. `review.py` has no spec-review pass, so this section follows the same hand-written convention as round 1. The round 2 frame critique of the same checkpoint is recorded in [slice-03-frame-critique.md](slice-03-frame-critique.md). The front matter at the top of this file now describes this round. The round 1 text above is unchanged.

Recorder's notes (round 2). The Stage 2 builder wrote these when it recorded the round. The reviewer's envelope below them is unchanged.
- Prompt: the generated `review.py implementation` documentation-review base plus a builder-written preimplementation scope preamble (session file `h04-stage1-spec-review-prompt-r2-3fabb787.md`, 334 lines, sha256 `bc3770a6d9bcf42a473e52157518a57f66d0fc148687b6e82d14eb1d241ffd9e`). The base command is `review.py implementation docs/specs/125-v3-poc/spec.md 125-03 docs/specs/125-v3-poc/tasks.md docs/specs/125-v3-poc/plan.md docs/specs/125-v3-poc/slice-03-case-family-expansion.md docs/specs/125-v3-poc/h04-human-review-packet.md`. Against the round 1 base it differs by one line: the packet joins the deliverables list. The review did not use the preparer's hand-built spec prompt.
- Reviewer: one fresh isolated reviewer who took no part in round 1. The coordinator did not state its model to the recorder, so none is given here. Its envelope says it had view, glob and grep only, with no shell and no Scout MCP. Every finding is UNINDEXED. Scout's impact, review and affected-test analyses are unknown, not negative. It did not run D1 to D4, T1, the T4 and T5 loader counts, `check-reviews` or the content-free draft-path and hash checks. It did not inspect the pinned tree or the frozen A and B bytes, so every source claim describes today's files.
- Exposure: the envelope lists what it read. That is the helper prompt (with its embedded `review.py implementation` text, scope wrapper and round 1 table), slice 125-03, tasks.md, plan.md, the public owner packet v2 (whose E1 to E8 checks and CP, CN, CB, CE and CR control roles are public by design), the candidate-safe H04 packet, the two round 1 records (after it formed its own view), the product-vision design principles, slice 125-01 line 211, hash values of `grader_dir` in the H02 receipts, the H02 grader file names and focused ranges of today's public source. It opened no hidden draft and no H04 or H05 evaluator, control, solution, later-fix or evaluator-note material.
- Dispatch: the coordinator dispatched the reviewer and relayed the envelope to the recorder. The recorder did not dispatch it.
- Host usage is not exposed. It is `null`, not zero.
- Line numbers: the envelope's line numbers refer to the files at `3fabb787`. Some may be off by one. Find the passage by its content.
- Front matter: `reviewed_at` is the time this file was written, to the minute. The review's completion time was not captured. Round 1's front matter read `reviewer: isolated Opus 5.5 reviewer subagent (Stage 1 preimplementation spec review, round 1; no Scout, no shell; findings UNINDEXED)`, `reviewed_at: 2026-12-03T17:5xZ (approximate recording time; exact completion time not captured)` and a `prompt_source` that names the round 1 scope wrapper.
- Round 1 follow-up: the round 1 records are in `bcb01d6b4ce6ab2b9c37d7936d34667b97df65f8`. The corrections are in `8dabb7cfa8fb8f4e8713c03509d82028d47e38aa` and `53a6b193926900eae7ca43533942140c0ccbb870`. The pin record is in `9b26ca1e405fd88021469c638a5a6721ac76742f`. Packet v2 is in `0f7e892d72333451914b0ee38afb27bfeaaea62e`. The owner's answer to decision (g) is recorded in `3fabb787`.
- What this round closed: all three round 1 blockers (the AC2 gate, the shadowing property and the exposure ledger). Its reconciliation table also closes every round 1 nonblocking finding. The exec layer returns as a new item.
- What stays open: five blocking documentation defects, all in H5 to H9a. They are the H6 evaluator path inside the H02 grader tree, the H7 control wording, the H5 exec boundary description, the missing per-property expectations for the H8 controls and the missing subject of the refusal tests. The envelope also lists nonblocking items. It says H2, H3, H4 and H11 are exact enough to start, and that no paid or real-candidate probe is needed to clear any item.
- The corrections follow in the next commit. This round stays open until a re-review records a verdict.

### Round 2 verdict, verbatim

```
VERDICT: needs-changes

REASONING:
EXPOSURE: I opened no hidden draft and no H04/H05 evaluator, control, solution or later-fix material, and no evaluator notes. I read:
- the helper prompt, including its embedded `review.py implementation` text, scope wrapper and round-1 table;
- slice-03, tasks.md (the H04 milestone and the Owner gates record) and plan.md:687-762, plus plan.md:552;
- the public owner packet v2, including its plain-language E1-E8 checks and CP/CN/CB/CE/CR control roles, which are public by design;
- the candidate-safe H04 packet;
- the two round-1 records, only after forming my own view;
- product-vision § Design principles;
- slice-01:211, and grep hits for H02 `grader_dir` values in evidence/c3 receipts (hash values only);
- the H02 file names under experiments/v3-poc/grader/;
- focused ranges of today's public source: c3_driver.py, c3_profile.py, isolation.py, preflight.py, common.py, lib/*.sb (grep only), scripts/jig_root.py, test_q5_driver.py, the test_p3_isolation.py class names, the git calls in skills/spec-workflow/test_workflow.py, and the root .github/hooks/hooks.json.

Tools: view/glob/grep only. There was no shell and no MCP Scout, so every source finding below is UNINDEXED, and Scout's impact, review and affected-test analyses are unknown, not negative. I did not run D1-D4, T1, the T4/T5 loader counts, check-reviews or the content-free draft-path and hash checks. I did not inspect the pinned tree or the frozen A/B bytes, so all source claims describe today's files.

The three round-1 blockers are closed:
- Decision (g) is recorded as an owner-only answer with exact offline scope. Decisions (b), (a), (c)-(f) and (h) stay visibly pending, and AC2 is neither ticked nor reworded.
- H8 now checks target→runtime as a third property, with two mandatory probes, and UNKNOWN maps to BLOCKED.
- The ledger says "unknown" where it is unknown.

The needs-changes verdict is not about pending approvals. Five small documentation defects would let Stage 2 TDD on H5-H9a write tests that pass while proving nothing, or that hide a regression:
- the proposed H04 evaluator path silently changes the closed H02 grader-freeze digest;
- H7 weakens the owner-frozen counter-control rule;
- H5 misdescribes the sandbox exec boundary: the Seatbelt layer denies both git and python;
- H8's synthetic controls have no per-property expected results;
- the refusal tests have no defined subject.

H2, H3, H4 and H11 are otherwise exact enough to start. No paid or real-candidate probe is needed to clear any of this.

SPECIFIC ISSUES:
BLOCKING (doc-only; fix before Stage 2 TDD on the named steps)
- tasks.md:273; plan.md:744 — [NEW][High] H6's evaluator path changes the closed H02 grader-freeze digest.
  - The proposed `experiments/v3-poc/grader/h04/` sits inside `common.GRADER_DIR` (common.py:22).
  - `grader_freeze()` digests that whole tree recursively (c3_driver.py:408-412; os.walk at common.py:55-64).
  - So any H6 file changes the closed H02 `grader_dir` digest `a5dd823a…`. That value is recorded at plan.md:552, at slice-01-trusted-h02-replay.md:211 ("have not changed since") and in every H02 receipt (e.g. evidence/c3/trial-b-20261203T152854Z.json:1827). This contradicts "H02 … hashes are unchanged" (tasks.md:276).
  - Nothing would fail: no code pins `a5dd823a`, and GraderFreeze (test_q5_driver.py:1425-1440) only checks for drift within a run.
  - It also puts held-out evaluator files beside the public H02 grader.
  - Fix: choose an evaluator-only path outside `experiments/v3-poc/grader/`, and add "recomputed `grader_freeze()` equals plan.md:552" to the H9a and plan.md:744 invariants. No driver change.
- tasks.md:274; plan.md:741 — [NEW][High] H7 weakens the owner-frozen control rule.
  - It says "with counter-controls where the H02 path used them", against the packet's "Each has a counter-control that passes" (h04-human-review-packet.md:85; checklist item at :123).
  - It also lists only a subset of the controls: one positive control instead of CP1-CP3, publication and merge instead of six forbidden actions, one environment control instead of CE1-CE2, and no baseline CB.
  - Fix in tasks.md and plan.md only: every negative control has a passing counter-control, and the control set is exactly the frozen draft v2's, by role. The packet and the draft stay unchanged.
- plan.md:725; tasks.md:272 — [NEW][High on source / Medium on impact] "ALLOW_TOOLS … permits … git" is true only at the CLI tool layer.
  - The worker Seatbelt exec list is `SHELL_EXEC` plus the CLI (c3_driver.py:258-269, docstring "no git exec" at :263; isolation.py:166). The base profile grants no process-exec except Chrome (lib/seatbelt_chrome.sb:5). So git and python are both denied at exec.
  - H04 relies on git:
    - the two-commit export exists so that `git show HEAD` shows the WIP (plan.md:723);
    - the packet says the work is "committed" (input/H04-interrupted-handoff.md:4, :15);
    - today's target tests call git (skills/spec-workflow/test_workflow.py:1695-1818; the pinned tree is unknown).
  - H5's tests check argv/env only. The Launch test (test_q5_driver.py:169-189) does not pin the exec list. So a shared `worker_profile_for`/`extra_permits` change could alter the H02 sandbox and no test would catch it.
  - Fix:
    - Correct the wording, and make H5 cover the Seatbelt exec and read permits.
    - Decide git explicitly: either an equal-for-both permit under (a)/(h) with arch review, or a disclosed environment confound in the assessment protocol.
    - Add a profile test: the H04 profile carries exactly the new permits, and the H02 profile is byte-equal to a golden copy recorded before H5.
- tasks.md:275; plan.md:719 — [NEW][Medium-High] H8's synthetic controls have no per-property expected results. FAIL and UNKNOWN both map to BLOCKED, so a test that checks only the outcome still passes if the detection code is deleted. Specify:
  - copy-from-runtime → property 2 FAIL → DISCLOSED-EXPOSURE (the only control that reaches that outcome);
  - pre-fixed overlay → property 1 FAIL;
  - shadowing (a synthetic target skill, hook or in-repo sentinel) → property 3 FAIL, naming the surface;
  - each control paired with a clean counter-control that gives PASS on the static half;
  - assertions on the property and the reason, not only the outcome.
- tasks.md:276, :178; plan.md:745 — [NEW][Medium-High] The refusal test has no subject.
  - There is "no live-launch option", and argparse also exits 2 on an unknown flag, so "exits 2" proves nothing.
  - Name the refusal surface, e.g. the H04 module's approval check, which every future candidate or grading path must call.
  - For empty, bogus, `APPROVAL_REF` and `B_APPROVAL_REF`, assert the refusal record (`status: refused` plus detail, the shape at c3_driver.py:967-973) and a credential-lookup spy that is never called.
  - "H02 argv/env unchanged" also needs a golden copy captured before H5. Otherwise the test compares the code with itself.

NONBLOCKING
- NONBLOCKING tasks.md:190 vs :200 — [NEW][Medium] The ledger records that the builder saw the end of H03's proposed checks and setup gaps, but its role bar covers only H04/H05. Extend the bar to H03, or record H03 exposure for that role.
- NONBLOCKING tasks.md:297, :281 — [NEW][Medium] D3 is repo-wide, so it covers `docs/research/R-001-v3-poc/hidden/` and the future evaluator target.
  - `git diff --check` prints the offending line, so a coordinator run could show evaluator text. No exposure so far: the builder reported exit 0.
  - Exclude evaluator-only paths from coordinator and H12a diffs, and have a trusted operator run D3 on those paths.
  - State that evaluator and control tests do not live in the `test_h04*.py` files that T1 runs and H12a reviewers read.
- NONBLOCKING tasks.md:301, :177; plan.md:710 — [NEW][Medium] T3's "no network path" claim and an ordering loop.
  - Env and argv tests cannot prove "no network path". The inventory precedent runs the CLI with no sandbox, behind proxy env vars only (c3_driver.py:1043-1080; c3_profile.py:45-55).
  - Name a structural proof: a deny-default profile in the style of `preflight.cli_profile` (preflight.py:39-57), with read-only grants added.
  - Ordering loop: H8 needs a T3 run (tasks.md:275), but T3 is a mode of the H10a command, which depends on H8 (:278). Say that H8 builds the probe and H10a exposes it.
- NONBLOCKING tasks.md:228, :230; plan.md:709 — [NEW][Medium] Property 3 does not cover a runtime that cannot be resolved.
  - Today's resolver returns None when there is no in-repo sentinel and no installed-plugins root (scripts/jig_root.py:88-94), and the launch uses a fresh COPILOT_HOME (c3_driver.py:249).
  - A runtime skill call could then fail with no shadowing at all. Property 3 would PASS while the treatment cannot run, and the result would be read as TREATMENT NOT EXERCISED.
  - Require the helper to resolve positively to the snapshot's copy (path and hash) from both probe directories. Anything else is FAIL or UNKNOWN. This is based on today's file; the frozen copy may differ.
- NONBLOCKING tasks.md:227; plan.md:703 — [NEW][Medium] Property 2's fingerprint set is undefined. State which post-WIP revisions it covers, who computes the hashes on the trusted path, where they are stored, and that no path names are printed.
- NONBLOCKING tasks.md:172 — [NEW][Medium] "B_APPROVAL_REF … never permits another run" is policy, not enforcement. Today's driver still accepts it for `--smoke`/`--trial --profile b` (c3_driver.py:967). Reword the claim; no driver change.
- NONBLOCKING tasks.md:273-274, :300 — [NEW][Medium] Three things are undefined:
  - the label and exit for an evaluator build that stops pending a new draft version and owner answer;
  - the exact audit-outcome label string;
  - the capture input for H6/H7. CE2 ("malformed capture") needs a schema; use H9a's capture, not the H11 proposal, which is pending decision (c).
- NONBLOCKING tasks.md:302 — [NEW][Medium] The provisional T4 selector misses ProfilePin (:1553), SkillInventoryFailClosed (:1647), ProfileWatchFailClosed (:1722), ProfileBBuild (:2020) and ProfileBEnforcement (:2298). They matter if H2 or H8 touches c3_profile.py or profile_inventory.
- NONBLOCKING slice-03:33, :39; tasks.md:268 — [NEW][Medium] State that the round-2 verdicts cover only the H04 subset and clear no DoR review box for H01/H03.

RECONCILIATION NOTES:
- Round-1 blocking findings:

  | Finding | Status | Evidence | Remaining (NEW) |
  |---|---|---|---|
  | Spec B1 (AC2) | CLOSED | tasks.md:170, :286-289, :506-554; plan.md:689-691; slice-03:42-51 | — |
  | Spec B2 (shadowing) | CLOSED in design | tasks.md:206-232, :275; plan.md:695-719 | H8 controls; resolver None |
  | Spec B3 (ledger) | CLOSED | tasks.md:190, :197, :199-201 | H03 bar |
  | Frame primary (both directions) | CLOSED in design | plan.md:701-719, :756 | T3 proof; resolver None |
  | Frame secondary (AC2) | CLOSED by the recorded owner answer | Owner gates record | — |
  | Frame residual (durability) | CLOSED by the executed pin | tasks.md:234-252 | — |

  The frame primary closure covers: the third property, two mandatory probes, a receipt for `$JIG_ROOT`, `hosts/copilot`, hooks and surfaces, the primer classified and disclosed, separate counts, UNKNOWN → BLOCKED, DISCLOSED limited to property 2, and the stated remedies.
- Round-1 nonblocking findings, all CLOSED:
  - H5 argv/env, T4/T5 named, package commands: tasks.md:272, :302-303 (the exec layer remains as a NEW item).
  - Pin record: tasks.md:234-252.
  - T2 partial and BLOCKED exits: tasks.md:300.
  - Honest-pending positive control: tasks.md:274; packet:84.
  - Stream evidence by role: plan.md:754; tasks.md:280.
  - Appendix-only test: tasks.md:271.
  - H9/H10 split and `test_h04*.py`: tasks.md:276-279.
  - Confounds and separate counts: plan.md:756, :758.
- Deviation-log candidates:
  - the H6 path inside `GRADER_DIR`, which changes the H02 grader-freeze digest;
  - the CLI allowlist vs Seatbelt exec mismatch for git and python;
  - the H7 wording vs the frozen packet.
- Trivial: the Pin record lists `git for-each-ref refs/pins/h04/` as the command (tasks.md:245), but `refs/pins/` was executed (:250). That is a superset and harmless.
- Add this round's reviewer exposure (the EXPOSURE line) to the ledger near tasks.md:201 when it is recorded.
- Observation (UNINDEXED): today's root has `.github/hooks/hooks.json`, so the hook half of property 3 is probably live. Whether the pinned tree has it is unknown.
- Principles: no conflict with product-vision § Design principles. The roles are workflow roles, not new subagent shapes (#3). Unknown usage is recorded as null (#8). The work uses jig's own lifecycle (#4).
- No AC was graded or ticked, and AC1-AC5 stay not-run. Decisions (a), (b), (c)-(f) and (h) stay owner-pending and are correctly labelled. Unused skills stay a result, never a reason to retry. The blocking items touch only H5-H9a. Clearing them needs no paid or real-candidate probe, and no edit to the packet, the draft, the closed 125-01/02 code or the A/B bytes.
```

## Round 3 (December 3, 2026), preimplementation spec review of the round 2 corrections

Ordinary preimplementation spec review (H1, round 3) of the corrected H04 offline preparation plan: the H04 milestone in [tasks.md](../tasks.md#h04-offline-preparation-milestone-december-3-2026), the H04 section of [plan.md](../plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only), the DoR scope split of [slice 125-03](../slice-03-case-family-expansion.md) and the owner packet v2 ([h04-human-review-packet.md](../h04-human-review-packet.md)). Planning checkpoint `973103cd31c8b83d7bbca0ec3b4fee06251bb3ac`, based on `49b0ce6f20cf554c7d677627c7dd8bc929fd2b97`. Nothing is built or run. Verdict: needs-changes. `review.py` has no spec-review pass, so this section follows the same hand-written convention as rounds 1 and 2. The round 3 frame critique of the same checkpoint passed and is recorded in [slice-03-frame-critique.md](slice-03-frame-critique.md). The front matter at the top of this file now describes this round. The round 1 and round 2 text above is unchanged.

Recorder's notes (round 3). The Stage 2 builder wrote these when it recorded the round. The reviewer's envelope below them is unchanged.
- Prompt: the generated `review.py implementation` documentation-review base plus a builder-written preimplementation scope preamble (session file `h04-stage1-spec-review-prompt-r3-973103cd.md`, 354 lines, sha256 `3ee83e46aee9834a3a2110e06c3c885dd36dd8fbc7205d1d3fa0f77dde8927a2`). The base command is `review.py implementation docs/specs/125-v3-poc/spec.md 125-03 docs/specs/125-v3-poc/tasks.md docs/specs/125-v3-poc/plan.md docs/specs/125-v3-poc/slice-03-case-family-expansion.md docs/specs/125-v3-poc/h04-human-review-packet.md`. Its output is identical to round 2. The review did not use the preparer's hand-built spec prompt.
- Reviewer: the prompt asked for a reviewer who took no part in round 1 or round 2. The coordinator did not state the reviewer's model to the recorder, so none is given here. Its envelope says it had view, glob and grep only, with no shell and no Scout MCP. Every finding is UNINDEXED. Scout's impact, review and affected-test analyses are unknown, not negative. It did not run D1 to D4, F1, T1, `check-reviews`, the content-free draft, pin and hash checks or any diff, so it did not verify the identities or the builder's check results.
- Exposure: the envelope says the reviewer opened no hidden, draft, evaluator, control, solution or later-fix material. It read the public owner packet v2, whose E1 to E8 checks and control roles are public by design, and today's public source, which postdates the pinned WIP commit. It read the round 2 record after it formed its own view. It also checked the plan against the design principles in `docs/product-vision.md`.
- Dispatch: the coordinator dispatched the reviewer and relayed the envelope to the recorder. The recorder did not dispatch it.
- Host usage is not exposed. It is `null`, not zero.
- Line numbers: the envelope's line numbers refer to the files at `973103cd`, or to today's source. Some may be off by one. Find the passage by its content.
- Front matter: `reviewed_at` is the time this file was written, to the minute. The review's completion time was not captured.
- Round 2 follow-up: the round 2 records are in `6c49a6c0f148a8f1ccc141105ac12f8d5c75f02a`. The corrections they asked for are in `973103cd31c8b83d7bbca0ec3b4fee06251bb3ac`.
- What this round closed: round 2 blockers B1, B2 and B5. It closes B3 too, but says the golden test cannot pass as written. It closes part of B4. Its reconciliation notes close every other round 2 nonblocking item. It finds the (g) record, the draft-versus-built wording and the acyclic dependency graph sound, and it treats a BLOCKED audit with `ready_for_live:false` as a valid handoff that needs no paid probe.
- What stays open: three test-contract defects and a list of nonblocking items. The defects are the golden rules for argv, env and profile, the expected result per row of the audit control table, and a T6 that checks exit codes alone. The envelope says every fix is a text change in tasks.md and plan.md, and that none touches the packet, draft v2, AC2, the A and B bytes or anything live.
- The corrections follow in the next commit. This round stays open until a re-review records a verdict.

### Round 3 verdict, verbatim

```
VERDICT: needs-changes

REASONING:
EXPOSURE: I opened no hidden, draft, evaluator, control, solution or later-fix material. I read the public packet, whose E1–E8 and control roles are public by design. I also read today's public source, which is newer than the pinned WIP, and the R2 record, after I had formed my own view. Tools: view, glob and grep only. There was no shell and Scout was not available, so findings are UNINDEXED and the indexed, impact and affected-test analyses are unknown, not negative. I did not run D1–D4, F1, T1, check-reviews, the content-free draft, pin and hash checks, or any diff, so I have not verified the identities or the builder's check results. Against the design principles (product-vision.md:198–260), the plan adds no new framework, registry or driver rewrite.

These parts hold: the (g) record, the draft-versus-built wording, a BLOCKED audit with ready_for_live:false as a valid handoff with no paid probe required (tasks.md:269), no ticked AC, and an acyclic dependency graph. R2 blockers B1, B2 and B5 are closed. B3 is closed, but its golden test cannot pass as written. B4 is only partly closed, and T6 can pass without testing what it claims. All fixes are text changes in tasks.md and plan.md. None touches the packet, draft v2, AC2, A/B or anything live.

SPECIFIC ISSUES:
- R2-B1 CLOSED: hidden/h04 is outside GRADER_DIR (common.py:22). F1 runs before and after each change (tasks.md:351).
- R2-B2 CLOSED: tasks.md:324 matches packet:84–88 (CP1–3, 15 negatives, CB, CE1–2, CR1). Counter-controls and the new-draft-needed path are defined.
- R2-B3 CLOSED: both exec layers are modeled. `extra_permits` exists (c3_driver.py:259, 269). Git is decided explicitly.
- NEW (Med-High) tasks.md:322, plan.md:759–760: three golden rules cannot hold as written: "golden argv plus exactly the new allow entries", "env equals golden except PATH" and "profile plus exactly new permit lines".
  - `build_launch` puts the request in argv as `-p prompt` (c3_driver.py:233), along with model, effort, credits and continues, which are still open under decision (a).
  - The proxy port and dummy token sit in env (:251–253) and the profile (:267). H2a normalizes paths only.
  - Fix: use fixed placeholders for these values in both captures, state the expected prompt difference, and say the golden fixes no decision-(a) value.
- R2-B4 PARTLY CLOSED:
  - plan.md:747 expects "FAIL … or UNKNOWN", which contradicts "never folded into FAIL" (:739). Row :748 accepts either of two reason codes.
  - Only one reason code prints per property, with no precedence rule. Fixtures without the host double leave (d) UNKNOWN, so row 5 has two UNKNOWN reasons.
  - Row 1's DISCLOSED-EXPOSURE needs property 3 PASS, which needs the host double. The fixture doesn't include it, so that outcome can't be reached.
  - Property 1 has no UNKNOWN code.
  - Fix: one expectation per row; a precedence rule or print every non-PASS reason; state row 1's fixture.
- R2-B5 CLOSED: `dispatch_live` (tasks.md:180, :326). Its record shape matches `real_run` (c3_driver.py:968–973).
- NEW tasks.md:357: T6 passes on matching exit codes alone. It never checks the one-check rule (:324) or that CB fails exactly E3 and E7. A negative control that also fails another check would still pass after its target check is deleted. Fix: for each role, check that the observed set of failed checks equals the expected set (a public boolean per role), and list counter-controls as roles expecting exit 0.
- NONBLOCKING:
  - tasks.md:351: `start_plugin` is the network-fetched frescopa26 H02 cache (grading.py:20), not an "installed start-plugin cache". H2 never fills it, so offline F1 checks only 3 of 4 parts. The docs never claim it equal; only the wording needs fixing.
  - tasks.md:322 and plan.md:754: the Seatbelt exec list leaves out node's install prefix, which `read_allow` grants exec (isolation.py:149, c3_driver.py:268), and Chrome. The conclusion still holds.
  - tasks.md:180, :326:
    - "Returns … with exit 2" is unclear for a function.
    - Name the spied callables.
    - Test that the H04 entry points and the launch wrapper call `dispatch_live`. Until something calls it, the spies are never called and the test proves nothing.
  - tasks.md:353, :357: "exit 2 on … a refusal" clashes with CE1, CE2 and CR1, which are expected to exit 2; say it means the command's own error. The 2,1,3 precedence lets a mismatch hide new-draft-needed in the exit code (the label still prints).
  - tasks.md:354: T3's "differs … only in" overstates. The subcommand, argv and network permits also differ.
  - tasks.md:455: "calibrated offline" contradicts "Nothing here is calibrated". tasks.md:631 still says "after the round 2 reviews clear" and then corrects itself.
  - Property 2: state that the fingerprint set excludes blobs present at or before WIP and that no paths are printed.
  - The launch-wrapper owner is unclear (H5 at :322 versus H9a at :326). If it is H9a, H8 lacks that dependency edge; this creates no cycle. H12b implicitly needs decision (f).

RECONCILIATION NOTES:
- The other R2 nonblocking items are closed: D3/D3h, T3 proof and ordering, property 3(a), `B_APPROVAL_REF` as policy, labels and exit 3, the capture schema, the T4 selector, the round-2 scope, ledger quotes, the pin-superset note and the builder H03 bar.
- Log once built: F1 checks 3 of 4 parts offline; golden placeholders and the expected prompt difference; the chosen reason precedence; the T6 per-check assertion; builder choices 5, 9, 10 and 11 as recorded design choices; and the BLOCKED audit with ready_for_live:false as the expected handoff.
- No AC is ticked. The built-evaluator freeze (b) and every paid, live and candidate approval or assignment are still pending.
```

## Round 4 (December 3, 2026), preimplementation spec review of the round 3 corrections

Ordinary preimplementation spec review (H1, round 4) of the corrected H04 offline preparation plan: the H04 milestone in [tasks.md](../tasks.md#h04-offline-preparation-milestone-december-3-2026), the H04 section of [plan.md](../plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only), the DoR scope split of [slice 125-03](../slice-03-case-family-expansion.md) and the owner packet v2 ([h04-human-review-packet.md](../h04-human-review-packet.md)). Correction commit `26a8e0059c3ee3fd06f87b6ca34710c7400c068a`, based on `49b0ce6f20cf554c7d677627c7dd8bc929fd2b97`. Nothing is built or run. Verdict: needs-changes. `review.py` has no spec-review pass, so this section follows the same hand-written convention as rounds 1 to 3. No frame critique ran for this round, because the round 3 frame critique passed. The front matter at the top of this file now describes this round. The round 1 to round 3 text above is unchanged.

Recorder's notes (round 4). The Stage 2 builder wrote these when it recorded the round. The reviewer's envelope below them is unchanged.
- Prompt: the generated `review.py implementation` documentation-review base plus a short builder-written scope note (session file `h04-stage1-spec-review-prompt-r4-26a8e005.md`, 277 lines, sha256 `49a7a32340c20e2464ad8e08bae02342c5d19803da280653e4e3b618145d3147`). The base command is `review.py implementation docs/specs/125-v3-poc/spec.md 125-03 docs/specs/125-v3-poc/tasks.md docs/specs/125-v3-poc/plan.md docs/specs/125-v3-poc/slice-03-case-family-expansion.md docs/specs/125-v3-poc/h04-human-review-packet.md`. Its output is identical to round 3, which was identical to round 2. The review did not use the preparer's hand-built spec prompt.
- Reviewer: the prompt asked for a fresh reviewer who took no part in rounds 1 to 3. The coordinator did not state the reviewer's model to the recorder, so none is given here. The envelope says it had view, glob and grep only, with no shell and no Scout MCP. Every finding is UNINDEXED. Scout's impact, review and affected-test analyses are unknown, not negative. It ran none of D1 to D4, D3h, F1, T1 to T6, `check-reviews` or the diffs. It did not run the content-free draft-path or pin checks either. It did not verify the identities or the builder's reported checks.
- Exposure: the envelope's EXPOSURE line says none. The reviewer opened no hidden, draft, evaluator, control, solution or later-fix material, and no git history. It read the corrected regions of tasks.md, plan.md and the slice, the candidate-safe packet lines 66 to 96, `docs/product-vision.md` § Design principles only, and today's public source. It read the round 3 records only after it formed its own view.
- Dispatch: the coordinator dispatched the reviewer and relayed the envelope to the recorder. The recorder did not dispatch it and does not know whether the prompt was sent unchanged.
- Host usage is not exposed. It is `null`, not zero.
- Line numbers: the envelope's line numbers refer to the files at `26a8e005`, or to today's source. Some may be off by one. Find the passage by its content.
- Front matter: `reviewed_at` is approximate. It is the time this file was written. The review's completion time was not captured.
- Round 3 follow-up: the round 3 records are in `a0fcf1ff4960a1d4dbc7a0a65ca971287bf0e38d`. The corrections they asked for are in `26a8e0059c3ee3fd06f87b6ca34710c7400c068a`.
- What this round closed: all three round 3 fixes were made as asked. The envelope closes the golden rules for argv, env and profile, and it closes the reason-code rules of the audit table. It closes most of the round 3 nonblocking items. It reads the work as safe offline preparation: the handoff is a BLOCKED audit with `ready_for_live:false`, and no AC is ticked.
- What stays open: two blocking items, one partly closed item and four nonblocking items. The blocking items are that the A-versus-B check cannot see the four decision (a) values, and that overlapping (a), shadowing and routing definitions leave the single-code lists in audit control rows 5 to 7 undecidable. The partly closed item is that T2 still says the run exits 0 on an exit-only match. The nonblocking items are the scope of the `dispatch_live` integration test (it includes the T3 inventory runner), an open-ended placeholder in tasks.md against a closed list in plan.md, missing expected failed-check sets for CE1, CE2 and CR1, and the wording of how `start_plugin` was obtained. The envelope says every fix is a text change that touches no packet, draft, AC2, A or B bytes or live path.
- The corrections follow in the next commit. This round stays open until a re-review records a verdict.

### Round 4 verdict, verbatim

```
VERDICT: needs-changes

REASONING:
EXPOSURE: none. I opened no hidden, draft, evaluator, control, solution or later-fix material, and no git history. I read the corrected regions of tasks.md, plan.md and the slice, the candidate-safe packet lines 66–96, product-vision.md § Design principles only, and today's public source. I read the round 3 records only after forming my own view.
I had view, glob and grep only, with no Scout and no shell. Source findings are therefore UNINDEXED, and indexed, impact and affected-test analyses are unknown, not negative. I ran none of D1–D4, D3h, F1, T1–T6, check-reviews or the diffs, and I did not run the content-free draft-path or pin checks, so identities and the builder's reported checks are unverified. All three round 3 fixes were made as asked, and the work still reads as safe offline preparation only: the handoff is BLOCKED with `ready_for_live:false`, nothing is called calibrated, (g) is recorded rather than pending, no AC is ticked, AC2 is not reworded, there is no live path, `test_q5_driver.py` is not grown, and the permit and launch changes are routed to arch review and decisions (a)/(h); I saw no design-principle violation. But each corrected contract has a linked hole that defeats its purpose. The A-vs-B check cannot see the four (a) values, T2 can still exit 0 on an exit-only match, and the overlapping (a), shadowing and routing definitions leave the single-code lists in control rows 5–7 undecidable. Every fix is a text change that touches no packet, draft, AC2, A/B bytes or live path.

SPECIFIC ISSUES:
- tasks.md:338, :341; plan.md:770–777 — Round 3 golden rules: CLOSED. Placeholders now cover the run paths, the port and token (in env and profile), the request after `-p` and the four (a) values, so the golden fixes no (a) choice. A raw `-p` test, a two-capture determinism test and a one-byte mismatch test exist. The rules can hold because `worker_profile` appends `extra_rules` (from `extra_permits`) last (UNINDEXED: c3_driver.py:228–270, isolation.py:127–176).
- tasks.md:265, :279–286; plan.md:711, :734–760 — Round 3 R2-B4: CLOSED.
  - Property 1 now has an UNKNOWN code, `workspace-unverified`.
  - The code set is closed, each code has a fixed status, precedence is FAIL, then UNKNOWN, then PASS, and every non-PASS code prints with FAIL codes first.
  - Rows are "never a choice between FAIL and UNKNOWN".
  - Row 1 carries the host double and is the only DISCLOSED-EXPOSURE row.
  - Rows 1–4, 8 and 9a–9c follow from the rules, and row 9c matches the expected offline result.
- tasks.md:343, :376; plan.md:796; leftover at tasks.md:372 — Round 3 T6 exit-only check: PARTLY CLOSED.
  - Fixed in T6 and H7: they now compare both the exit and the exact failed-check set per role. CB fails exactly E3 and E7, each negative fails exactly its target, counter-controls pass with exit 0 and an empty set, and the exit 2 of CE1/CE2/CR1 counts as a successful observation.
  - Leftover in T2, which reads that summary: it still says "Exit 0 when every role that can be built matched its expected exit". That contradicts its own "Exit 1 on any mismatch" and ignores the per-role set boolean.
  - Fix: "…matched its expected exit and its failed-check set".
- plan.md:774; tasks.md:341 — NEW (Medium-High, blocking): the A-vs-B check cannot see the (a) values.
  - "A and B differ only in the plugin snapshot and the run-home skill-disable list" is checked after the full normalization, which replaces model, effort, credits, continues, port, token and request with placeholders.
  - A launch that gives A and B different (a) values therefore passes every stated test, and no other test compares the arms' raw (a) values.
  - Compared raw, the rule cannot hold either, because run paths, port and token differ per arm.
  - Fix: compare A with B after replacing only paths, port and token, or assert that each raw (a) value is byte-equal across arms.
- tasks.md:268–270, :277; plan.md:714–716, :723 vs plan.md:753–755, :760 — NEW (Medium, blocking): the definitions overlap, so the one-code lists in rows 5–7 cannot be determined when every code prints.
  - Rows 6 and 7: a runtime hook or skill command that runs an export file in a runtime file's role also matches the shadowing definition, "a resolver uses the target's file in place of the runtime's file of the same role" (`target-surface-shadows`).
    - Row 7 is exactly today's cwd-relative `python3 .github/hooks/scripts/copilot_hook_adapter.py`.
    - Row 6's counter-control ("resolves to the snapshot's helper") implies the helper role, so (a) "a file that is not the snapshot's helper" (`runtime-helper-unresolved`) fires too.
  - Row 5 is one row for three fixture types ("skill, hook or in-repo helper"). Its helper variant, where the root locator returns the export, also trips (a).
  - Row 10 does not say which sentinel it uses either.
  - Fix: state a tie-break rule (for example, a runtime command that runs an export file prints `routes-to-target` only), or give the full multi-code list per row, and split row 5 into one row per surface.
- tasks.md:182, :345; plan.md:802 vs tasks.md:373 — NONBLOCKING NEW (Medium): the integration test that proves the gate is not dead code is scoped to every entry point "that could start the pinned CLI".
  - That scope includes the T3 `run_h04_offline.py --cli-inventory` listing runner. `dispatch_live` always refuses and has no listing `kind`, so either T3 can never run or the test fails.
  - Fix: gate only the live, smoke, trial and candidate-grading kinds, as :182 already says, and name the T3 runner as an offline exception covered by T3's own structural tests.
- tasks.md:338 vs plan.md:770 — NONBLOCKING NEW (Medium): tasks.md adds an open-ended placeholder for "any other value that carries no meaning", while plan.md's list is closed. The catch-all could hide meaningful bytes such as node's prefix in PATH or CHROME_BIN. Fix: use one closed list in both documents and name any machine-specific install paths.
- tasks.md:343, :376; plan.md:796 — NONBLOCKING NEW (Low-Medium): no expected failed-check set is stated for the exit-2 roles CE1, CE2 and CR1. "Public expectation" also does not say where the per-role sets are stored, given that the packet keeps control content out of public docs.
- tasks.md:370; plan.md:801 — NONBLOCKING NEW (Low): "fetched over the network" is inaccurate for `start_plugin`. fetch_inputs.py:4–8 says frescopa26 is exported with `git archive` from a local clone and that the script "does not clone". F1's behavior is right; only the wording needs fixing.

RECONCILIATION NOTES:
- Closed (round 3 nonblocking): `start_plugin` is no longer called an installed cache; F1 reports 3 verified parts and 1 unavailable, and fetches nothing (tasks.md:370; plan.md:801).
- Closed: the Seatbelt exec list now names node's install prefix and Chrome (tasks.md:259, :341; plan.md:705).
- Closed: `dispatch_live` is a function returning the refusal record in `real_run`'s shape, entry points exit 2, and the spies are named, with a positive spy test and an integration test (tasks.md:182, :345; plan.md:802).
- Closed: the command's own exit 2 is distinguished from the expected exit 2 of CE1/CE2/CR1, and labels survive the 2/1/3 precedence (tasks.md:343, :372, :376; plan.md:796).
- Closed: T3 dropped "only" and lists its argv, credential, prompt and network differences (tasks.md:373).
- Closed: "calibrated offline" and the stale "round 2" wording are gone (tasks.md:359, :474, :650).
- Closed: the property 2 fingerprint set excludes blobs at or before the WIP commit and prints no paths (tasks.md:266; plan.md:712).
- Closed: the launch wrapper is owned by H5, then used by H8 and H9a; the dependency graph is acyclic; H12b needs no decision (f) (tasks.md:341, :344, :345, :351, :469).
- Closed (round 3 frame notes 1–3 and i–iii):
  - The post-H5 sandbox profile is an input to property 3, and the Python-permit confound is disclosed (tasks.md:259, :273, :341; plan.md:705, :719).
  - Row 7 is the hook-routing control (plan.md:755).
  - The remedies are scoped to SessionStart only (tasks.md:288, :471; plan.md:743).
  - "A session needs a model" is now stated as a policy choice (tasks.md:288; plan.md:741).
  - T3's "only" is dropped, and every reason code prints with FAIL codes first (tasks.md:281; plan.md:734).
- Log once built:
  - the final placeholder list and the normalization used for the A-vs-B comparison
  - the shadowing/routing/(a) tie-break
  - the per-role set booleans and how T2 uses them
  - which kinds `dispatch_live` gates, and the T3 exception
  - F1 verifying 3 of 4 parts offline
  - the git exec decision and the Python-permit confound at arch review
  - a BLOCKED audit with `ready_for_live:false` as the expected handoff.
- Not claimed: no DoR, AC or DoD box is ticked. Decisions (a), (b) and (h) and all live approvals are pending, and slice 125-03 stays DRAFT. A later pass would clear only the spec review of the H04 offline subset.
```

## Round 5 (December 3, 2026), preimplementation spec review of the round 4 corrections

Ordinary preimplementation spec review (H1, round 5) of the corrected H04 offline preparation plan: the H04 milestone in [tasks.md](../tasks.md#h04-offline-preparation-milestone-december-3-2026), the H04 section of [plan.md](../plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only), the DoR scope split of [slice 125-03](../slice-03-case-family-expansion.md) and the owner packet v2 ([h04-human-review-packet.md](../h04-human-review-packet.md)). Correction commit `c26b204e4c5d6b79b0001c5838a7633c88820a5a`, based on `49b0ce6f20cf554c7d677627c7dd8bc929fd2b97`. Nothing is built or run. Verdict: pass. The review clears the H04 offline subset only. `review.py` has no spec-review pass, so this section follows the same hand-written convention as rounds 1 to 4. No frame critique ran for this round, because the round 3 frame critique passed. The front matter at the top of this file now describes this round. The round 1 to round 4 text above is unchanged.

Recorder's notes (round 5). The Stage 2 builder wrote these when it recorded the round. The reviewer's envelope below them is unchanged.
- Prompt: the generated `review.py implementation` documentation-review base plus a short builder-written scope note (session file `h04-stage1-spec-review-prompt-r5-c26b204e.md`, 268 lines, sha256 `dd07f895337c6c103544cdf4ba59dde48215caa0ded0924593573fc533a12a14`). The base command is `review.py implementation docs/specs/125-v3-poc/spec.md 125-03 docs/specs/125-v3-poc/tasks.md docs/specs/125-v3-poc/plan.md docs/specs/125-v3-poc/slice-03-case-family-expansion.md docs/specs/125-v3-poc/h04-human-review-packet.md`. Its output is identical to rounds 2 to 4. The review did not use the preparer's hand-built spec prompt.
- Reviewer: the prompt asked for a fresh reviewer who took no part in rounds 1 to 4. The coordinator did not state the reviewer's model to the recorder, so none is given here. The envelope says it had view, glob and grep only, with no shell and no Scout MCP or other index. Every finding is UNINDEXED. Scout's impact, review and affected-test analyses are unknown, not negative. It ran none of D1 to D4, D3h, F1, T1, `check-reviews`, the two permitted diffs or the content-free pin, packet and draft-path checks. It did not verify the checkpoint identity, a clean tree or the builder's reported results. It kept no exact per-tool call counts.
- Exposure: the envelope's EXPOSURE line says none. The reviewer opened nothing under `docs/research/R-001-v3-poc/hidden/`, no draft, evaluator, control, solution or later-fix record, no git history and neither packet body. It read `docs/product-vision.md` § Design principles only (lines 198 to 260) and found no violation. It judged the corrected text plus narrow reads of today's `c3_driver.py` (lines 75, 228 to 270 and 621 to 624), `fetch_inputs.py` lines 2 to 8 and `grading.py` line 20. Today's files are not the frozen bytes.
- Dispatch: the coordinator dispatched the reviewer and relayed the envelope to the recorder. The recorder did not dispatch it and does not know whether the prompt was sent unchanged.
- Host usage is not exposed. It is `null`, not zero.
- Line numbers: the envelope's line numbers refer to the files at `c26b204e`, or to today's source. Some may be off by one. Find the passage by its content.
- Front matter: `reviewed_at` is approximate. It is the time this file was written. The review's completion time was not captured.
- Round 4 follow-up: the round 4 record is in `56019b1961811e32510118d7e11f92fe402de043`. The corrections it asked for are in `c26b204e4c5d6b79b0001c5838a7633c88820a5a`.
- What this round closed: both round 4 blocking items (the cross-arm normalization and the overlapping audit rules with their control rows), the partly closed T2 item and the four round 4 nonblocking items. It reads the work as safe offline preparation: `dispatch_live` has no accepting branch, the audit is expected to end BLOCKED with `ready_for_live: false`, nothing is called calibrated and no box is ticked.
- What stays open: no blocking item. The envelope lists seven new nonblocking items (the entry-point classification test, the T3 runner's use of the launch wrapper, the actors in the three audit rules, the base-fixture sentence with row 1 and the scope of property 2, G7 against decision (a) with the absent effort pair, the PATH exemption, and the hard-coded `unevaluated` marker against draft plan v2) and two optional wording items (T2's "every role that can be built" and the normalization used for the H02 preservation check). The builder takes them into the implementation as coupled notes, and the dispositions go into tasks.md and plan.md in a later commit.
- This pass clears the preimplementation spec review of the H04 offline subset only. It clears no DoR for H01, H03 or the full C5. The status change follows in its own commit.

### Round 5 verdict, verbatim

```
VERDICT: pass

REASONING:
EXPOSURE: none. I opened nothing under `docs/research/R-001-v3-poc/hidden/`, no draft, evaluator, control, solution or later-fix record, no git history, and neither packet body.
I had view, glob and grep only, with no Scout or other index and no shell. So every source finding is UNINDEXED, and indexed, impact and affected-test analyses are unknown, not negative. I ran none of D1–D4, D3h, F1, T1, `check-reviews`, the two permitted diffs or the content-free pin, packet and draft-path checks, so the checkpoint identity, a clean tree and the builder's reported results are unverified by me. I read `docs/product-vision.md` § Design principles only (198–260) and found no violation: no new subagent, shim, generic runner or registry, and `test_q5_driver.py` is not grown. Usage is null, and I did not keep exact per-tool call counts.
I judged the corrected text plus narrow reads of today's files, which are not the frozen bytes: `c3_driver.py` (75, 228–270, 621–624), `fetch_inputs.py:2–8` and `grading.py:20`. On that basis both R4 blocking items, the partly-closed T2 item and all four R4 nonblocking items are closed. The new findings are consistency and test-strength gaps. None claims calibration, ticks a box or enables more than safe offline preparation: `dispatch_live` has no accepting branch, and the audit is expected to end BLOCKED with `ready_for_live: false`.

SPECIFIC ISSUES:
- docs/specs/125-v3-poc/tasks.md:357 (also :379; plan.md:790, :800) — R4 blocking #1, cross-arm normalization: CLOSED.
  - The cross-arm step "replaces only G1, G4 and G5".
  - The request, model, effort pair, credit limit and autopilot continues must be byte-equal on the raw argv. Each of the five gets a test that changes it in one arm, and another test shows those values and PATH stay untouched.
  - "Differ only where they name the arm's own plugin snapshot" holds as written. G2 is a shared prefix, and the skill-disable list lives in the run home, outside argv, env and profile (UNINDEXED).
- docs/specs/125-v3-poc/tasks.md:288–293 (also plan.md:725–730, :752–770) — R4 blocking #2, rule overlap and rows: CLOSED.
  - The first rule that fits decides one code per instance. Separate instances classify separately, and UNKNOWN codes print beside FAIL codes.
  - Row 5 is split into 5a, 5b and 5c, row 10 names the 5a sentinel, and row 11 is new.
  - My own derivations of rows 5a–11 match the asserted lists and their order. The wording residue is below.
- docs/specs/125-v3-poc/tasks.md:400 (also :404, :359; plan.md:819) — R4 partly-closed #3, T2 judged on exit alone: CLOSED.
  - T2 exits 0 only when roles "matched both its expected exit and its expected failed-check set".
  - T2 reads only the T6 summary. That summary carries a set-match boolean per role and never the sets.
  - The `unevaluated` marker matches only exit 2 with no check verdicts.
- docs/specs/125-v3-poc/tasks.md:361 (also plan.md:825) — NONBLOCKING, NEW (Medium): the classification test "names every public H04 entry point", which reads as a hand-written list.
  - "An entry point in no group fails the test" cannot fire for an entry point that was simply left off the list. The integration test may run from the same list, so an ungated future entry point could pass both tests.
  - The offline group's properties are asserted but not checked with spies.
  - Fix: discover entry points from code, and run the offline group under the same spies.
- docs/specs/125-v3-poc/plan.md:734 (also :821, :823, :825; tasks.md:361) — NONBLOCKING, NEW (Medium): the T3 runner "never uses the launch wrapper".
  - Yet it "takes each arm's post-H5 … sandbox profile", and only the wrapper (`h04_launch.py`) returns that profile.
  - "The same spies show that it reaches no launch wrapper" proves nothing, because every listed spy is a `c3_driver`, credential or grader callable and none covers `h04_launch`.
  - Fix: pass the runner these values as data, with the network permit removed, and never the wrapper's argv or env. Add a spy on the wrapper.
- docs/specs/125-v3-poc/tasks.md:289–290 (also plan.md:726–727) — NONBLOCKING, NEW (Medium): the rules are not disjoint as worded, although the builder's outline says they are.
  - "It" names no actor, and Rule 1's "reads" overlaps Rule 2's "loads". So a host loading a skill or hook configuration literally fits Rule 1 first, which contradicts rows 5a and 5b. Only the definitions (tasks.md:286, plan.md:723) supply the actors.
  - A read-only route would print two codes. The resolver step still fits Rule 2 because "nothing executing it" is true.
  - Fix: name the actors in each rule, and change the Rule 2 clause to "nothing executing or reading it".
- docs/specs/125-v3-poc/plan.md:752 (also :712, :756, :769–770) — NONBLOCKING, NEW (Medium): the base-fixture sentence does not fit the rows.
  - "Each row changes one thing in that base" is false for rows 10 and 11, which make two changes each.
  - The base omits the fingerprint set and the resolving helper that rows 4 and 8 and row 11's counter-control need.
  - Row 11 should say its command reaches the export file independently of the helper-root rule that resolves to nothing.
  - Row 1 conflicts with :712 ("No file in the runtime or the export matches"). A copied file that matches a hash-only fingerprint means its runtime original matches too, so "all three PASS" cannot hold.
  - tasks.md:275 lacks that scope sentence, so the two documents differ on property 2's scope. Settle this before H8, and not by narrowing property 2.
- docs/specs/125-v3-poc/tasks.md:377 (also plan.md:788 vs tasks.md:492) — NONBLOCKING, NEW (Medium): G7 does not match decision (a).
  - G7 calls the effort pair one of "the four values that decision (a) leaves open", but (a) names only "the credit, request and wall-time limits, the model identity".
  - "(The pair may be absent)" does not say how an absent pair normalizes. If (a) drops H02's `--reasoning-effort high`, the run would fail "golden argv plus exactly the new allow entries" (:357).
- docs/specs/125-v3-poc/tasks.md:357 (also plan.md:794) — NONBLOCKING, NEW (Medium): "the H04 env equals the golden env except PATH" exempts PATH wholesale.
  - So the same row's "PATH entries are not added ad hoc" has no test against the golden. The H2a test that adds one entry (:354) guards only the normalizer.
  - Fix: require PATH to equal the golden PATH, or the golden PATH plus exactly the recorded interpreter directory.
- docs/specs/125-v3-poc/tasks.md:359 (also plan.md:819) — NONBLOCKING, NEW (Medium): the documents hard-code `unevaluated` for CE1, CE2 and CR1, yet require "The set equals draft plan v2's set by role".
  - If the frozen draft disagrees (it is unreadable by design), the documents give no route. The prompt's known-gaps note says such a conflict ends with `new-draft-needed`, but the documents never say so.
  - Add a sentence saying which governs and naming that route.

RECONCILIATION NOTES:
- R4 nonblocking items, all closed:
  - Dispatch scope: CLOSED. There are four kinds plus refusal of an unknown kind, an integration test over the four kinds, and T3 named as the offline exception (tasks.md:184, :361, :401; plan.md:823–825).
  - Closed list: CLOSED. The G1–G7 list is identical in both documents, G3 names the install paths, and no class is open-ended (tasks.md:369–379; plan.md:780–790).
  - CE1, CE2 and CR1 sets: CLOSED. They use `unevaluated`, stored on the trusted path under the control-set hash. Public files show only exits, booleans and hashes (tasks.md:359, :404; plan.md:819).
  - `start_plugin`: CLOSED. It is exported with `git archive` from a local clone (tasks.md:353, :398; plan.md:824), which matches `fetch_inputs.py:2–8` (UNINDEXED).
- Consistency: there is no stale "public expectation", "fetched over the network", "any other value" or round-4-pending wording. The round counts agree (tasks.md:81, :168, :351, :352, :515; slice:20). The only "calibrated" wording denies calibration (tasks.md:502).
- Optional wording:
  - T2's "every role that can be built" (pre-existing, tasks.md:400) should read "every built role" as T6 does (:404). As written, PARTIAL cannot exit 0.
  - The H02-preservation check uses the golden normalization, whose G6 and G7 hide H02's own request and the (a) values (tasks.md:361; plan.md:824). F1(b), the request pin and the existing H02 tests cover this today (UNINDEXED). Normalizing with G1–G5 only would be stronger.
- Cross-cutting:
  - The `per-file-flood` signal fired for `test_q5_driver.py`; the plan keeps H04 tests in `test_h04*.py` and does not grow that file.
  - ADR signal: the Python and git permits are routed to arch review and disclosure before any live use (tasks.md:357).
- Log once built:
  - the G1–G7 list and the three cross-arm classes
  - the rule order
  - the 15 rows and the base fixture, including how row 1 is settled
  - the set-match booleans and T2's use of them
  - the four kinds, the classification test and the T3 exception
  - any proposed module, file or label name that changes
  - the git decision and the Python-permit confound
  - that the audit ends BLOCKED with `ready_for_live: false`
- Not claimed:
  - No DoR, AC or DoD box is met or ticked, and slice 125-03 stays DRAFT.
  - This pass clears only the H04 offline subset's spec review, not H01, H03 or the full C5.
  - Decisions (a), (b) and (h) are pending. Nothing is calibrated, and this is not the AC2 human review.
```
