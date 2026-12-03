---
slice: 125-03 -- case-family-expansion
pass: frame-critique
verdict: pass
reviewer: isolated reviewer subagents (round 1: Opus 5.5; rounds 2 and 3: reviewers whose models were not stated to the recorder); Stage 1 preimplementation frame critique, latest round 3 (pass); no Scout MCP, no shell; findings UNINDEXED
reviewed_at: 2026-12-03T20:54:33Z
prompt_source: review.py frame-critique docs/specs/125-v3-poc/spec.md 125-03 docs/specs/125-v3-poc/spec.md docs/specs/125-v3-poc/plan.md docs/specs/125-v3-poc/tasks.md docs/specs/125-v3-poc/slice-03-case-family-expansion.md docs/specs/125-v3-poc/h04-human-review-packet.md (round 3 at 973103cd; helper output embedded verbatim in a builder-written scope preamble)
---

Round 1 (December 3, 2026), preimplementation frame critique of the Stage 1 offline H04 preparation plan: the H04 milestone in [tasks.md](../tasks.md#h04-offline-preparation-milestone-december-3-2026), the H04 section of [plan.md](../plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only) and the DoR scope split of [slice 125-03](../slice-03-case-family-expansion.md). Planning checkpoint `c2fd9d8a9e38a17b9ab179b0d50bd613565f3b6e`, based on `49b0ce6f20cf554c7d677627c7dd8bc929fd2b97`. Nothing is built or run. Verdict: needs-changes.

Recorder's notes. The Stage 2 builder wrote these when it recorded the round. The reviewer's envelope below them is unchanged.
- Reviewer: one fresh isolated Opus 5.5 reviewer. Its tools were view, glob and grep only, with no Scout and no shell. Every finding is UNINDEXED. Scout's impact, review and affected-test analyses are unknown, not negative. It ran no check and did not read the frozen A or B snapshot bytes.
- Prompt: `review.py frame-critique docs/specs/125-v3-poc/spec.md 125-03 docs/specs/125-v3-poc/spec.md docs/specs/125-v3-poc/plan.md docs/specs/125-v3-poc/tasks.md docs/specs/125-v3-poc/slice-03-case-family-expansion.md`. The helper output sat verbatim inside a coordinator-written scope preamble (session file `h04-stage1-frame-critique-prompt.md`). The command is reconstructed: regenerating it at the checkpoint reproduces the embedded helper text exactly.
- Exposure: the envelope states that the reviewer opened no hidden, evaluator, control or solution material and no later-fix record. Both Stage 1 reviewers also saw the candidate-safe H04 packet. The coordinator recorded that. This envelope does not list it. This reviewer also saw current public workflow prose incidentally, as its envelope says.
- Host usage is not exposed. It is `null`, not zero.
- `reviewed_at` in the front matter is the time this file was written. The review's completion time was not captured.
- The corrections follow in the next commit. This round stays open until a re-review records a verdict.

### Round 1 verdict, verbatim

VERDICT: needs-changes

REASONING:
EXPOSURE: none. I opened no hidden, evaluator, control or solution material and no later-fix record. Incidentally, searches over current (post-WIP) public jig files (`skills/spec-workflow/SKILL.md`, the `hosts/copilot` spec-workflow SKILL.md header, AGENTS.md/CLAUDE.md) showed workflow prose and helper subcommand names; I read no gate code and quote none of it below.
Tooling: Scout and impact analyses were not available to me (I only had view/glob/grep), so their results are unknown, not negative, and every finding here is UNINDEXED. With no shell, I could not run the two pinned-id durability checks, and I did not read the frozen A/B snapshot bytes. The riskiest load-bearing assumption is that keeping the frozen runtime "read-only and outside the tree", plus H8's two file checks in the runtime→target direction, is enough to prove AC3's self-hosting boundary. I found no evidence that the selected runtime pre-fixes the target. But this target *is* jig, so the boundary can be crossed the other way: the host and the runtime's own resolver reach into the editable export. H8 as written would report PASS while that happens, and nobody would find out until after a paid pair whose graded reading permanently consumes the H04/H05 partition. The rest of the frame holds as offline preparation: the authority limits, no-live defaults, pin-first durability and partition accounting. Nothing here implies the rubric/control freeze or any live step is approved.

SPECIFIC ISSUES:
- **Primary assumption:** a runtime that sits outside the export, checked only for pre-fixing overlays and readable copies of the later fix, keeps "the selected orchestration runtime outside the editable historical jig source". It also assumes "a candidate that runs the runtime's helper meets the older behavior". Sources: plan.md:693-704; tasks.md:194-197, :221; slice-03:56-58, :71-73. The direction no one audits (target→runtime) can break this in three ways:
  1. **Which helper runs is decided at run time, not by where the files sit.**
     - Today's Copilot package calls `python3 "$JIG_ROOT/skills/…"` (hosts/copilot/.github/skills/spec-workflow/SKILL.md:17-21).
     - The locator prefers any `.github/skills/spec-workflow/workflow.py` at or above the caller's cwd. Only if none exists does it scan `$COPILOT_HOME/installed-plugins` (jig_root.py:11-15, 43-48, 60-62, 88-94).
     - The driver mounts the snapshot with `--plugin-dir` and a fresh `COPILOT_HOME` (c3_driver.py:233-240, 249), so that scan finds no jig.
     - `$JIG_ROOT` then depends on jig's SessionStart hook publishing it under `--plugin-dir`. That has never been observed, and the hook commands use cwd-relative paths (hosts/copilot/.github/hooks/hooks.json:8-102).
     - From any cwd under the target's vendored `hosts/copilot/`, it resolves to the target's editable shipped copy. That is the very package the H04 packet asks the candidate to update.
     - I checked today's files only; the frozen bytes may differ. That is a bounded gap.
  2. **The driver loads the case repo's AGENTS.md/CLAUDE.md on purpose** (c3_profile.py:9, 313-330; the pinned CLI lists both, profile-inventory-b.json:151-163). For H04 these are jig's own always-loaded primer. It points both arms to the target's `skills/<name>/SKILL.md` and `.py` helpers by repo-relative path (today's AGENTS.md:53-60; I did not check the WIP copy). That is the system under test, whatever the skill-neutral request says.
  3. **None of this has ever been observed running.** ALLOW_TOOLS has no Python (c3_driver.py:88). Both H02 arms made 0 skill calls and used no helper names (b-comparison.md:46-51). So H5's Python permit is also the first change that lets helper-backed skills run at all.

  **Absence check:** a search of spec, plan, tasks and slice for JIG_ROOT, AGENTS/CLAUDE, custom instructions, SessionStart and `.github/hooks` finds only plan.md:471's generic inventory line.

  **What breaks if this happens:**
  - Runtime skill calls, or the primer route, run the target's WIP-modified (later candidate-modified) helper.
  - AC3 fails while H8 properties 1-2 both hold, so H8 reports PASS.
  - B's six-skill limit can be bypassed through target paths.
  - Workflow-use counting can't tell runtime-workflow use from target-helper use (plan.md:730). This holds both for skill-tool calls and for the b-exposure-count.py:18 name matches, which H04's own subject fills up.

  **Needed before Stage 2:**
  - Make H8 check both directions, and check behaviour, on the frozen A/B bytes.
  - Make a T3-class dead-proxy or fake-worker probe mandatory; it is opt-in at tasks.md:241. It should record:
    - the resolved `$JIG_ROOT`;
    - which `workflow.py` a runtime-skill call executes, from the export root and from under `hosts/copilot`;
    - whether plugin hooks fire under `--plugin-dir`;
    - every surface the host loads: instructions, repo hooks config (e.g. today's `.github/hooks/hooks.json`), agents and skills.
  - Add a third property: no runtime resolution lands in the editable export.
  - Decide and disclose whether jig's primer counts as case context or as runtime for H04.
  - Count workflow use separately for runtime and target helpers.
  - Map any failure of the new property, or of property 1, explicitly to BLOCKED. DISCLOSED-EXPOSURE (plan.md:699) covers only readable post-WIP artifacts. It must not become the way owner acceptance (decision d) waives the separation or a pre-fix.
  - State the remaining remedies. The A/B bytes are frozen and the export must stay byte-faithful, so the only options are an arch-reviewed launch change applied to both arms, or stop.
- **Secondary (AC2 timing, tasks.md:229):** the plan's reading has no grounding.
  - The quoted authority (tasks.md:160) mentions neither the evaluator draft plans nor a human review or freeze.
  - The H02 precedent was development material, while AC2 (slice-03:54-55) targets the held-out families.
  - Building first lets the preparer's build anchor the human review of a held-out evaluator.
  - I recommend decision (g) default to "wait" for H6/H7, and so for H9/H10/H12, unless the owner explicitly approves building before the freeze. H2-H5 and H8 are unaffected.
  - Not blocking: the plan already carries this fallback.
- **Residual note (Source durability, tasks.md:199):** I could not verify this; the id checks were not run.
  - The 30-day figure is an upper bound. If the only retaining reflog is a worktree's HEAD log, removing or pruning that worktree drops it at once.
  - An unreachable object older than Git's default two-week prune window can then be deleted at the next automatic gc.
  - Pin first, as the plan already allows ahead of H1.

## Round 2 (December 3, 2026), preimplementation frame critique of the corrected documents

Planning checkpoint `3fabb787d9fedba2e4c4b67d27aeb27b0186209c`, based on `49b0ce6f20cf554c7d677627c7dd8bc929fd2b97`. The documents are the H04 milestone in [tasks.md](../tasks.md#h04-offline-preparation-milestone-december-3-2026), the H04 section of [plan.md](../plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only), the DoR scope split of [slice 125-03](../slice-03-case-family-expansion.md) and the owner packet v2 ([h04-human-review-packet.md](../h04-human-review-packet.md)). Nothing is built or run. Verdict: needs-changes. The front matter at the top of this file now describes this round. The round 1 text above is unchanged.

Recorder's notes (round 2). The Stage 2 builder wrote these when it recorded the round. The reviewer's envelope below them is unchanged.
- Reviewer: one fresh isolated reviewer who took no part in round 1. The coordinator did not state its model to the recorder, so none is given here. Its envelope says its tools were view, glob and grep only, with no Scout MCP and no shell. Every finding is UNINDEXED. Scout's impact, review and affected-test analyses are unknown, not negative. It ran no content-free check, so it did not verify the packet, draft or pin identities.
- Prompt: `review.py frame-critique docs/specs/125-v3-poc/spec.md 125-03 docs/specs/125-v3-poc/spec.md docs/specs/125-v3-poc/plan.md docs/specs/125-v3-poc/tasks.md docs/specs/125-v3-poc/slice-03-case-family-expansion.md docs/specs/125-v3-poc/h04-human-review-packet.md`. The helper output sat verbatim inside a builder-written scope preamble (session file `h04-stage1-frame-critique-prompt-r2-3fabb787.md`, 255 lines, sha256 `44bdd49f902caf4a5c56edb0e1ccd8aad28d3c5167a17e8755ebda9b07622482`). Against the round 1 helper output it differs by one line: the packet joins the supporting-material list.
- Exposure: the envelope says the reviewer opened no hidden, evaluator, control, solution or later-fix material and did not open the draft path. It read today's public jig source, which postdates the pinned WIP commit, and it checked none of it against any later-fix fingerprint. The prompt listed the owner packet v2 among the supporting material. The envelope's files-read list does not name it, so the recorder does not know whether the reviewer opened it.
- Dispatch: the coordinator dispatched the reviewer and relayed the envelope to the recorder. The recorder did not dispatch it.
- Host usage is not exposed. It is `null`, not zero.
- Line numbers: the envelope's line numbers refer to the files at `3fabb787`. Some may be off by one. Find the passage by its content.
- Front matter: `reviewed_at` is the time this file was written. The review's completion time was not captured. Round 1's front matter read `reviewer: isolated Opus 5.5 reviewer subagent (Stage 1 preimplementation frame critique, round 1; no Scout, no shell; findings UNINDEXED)`, `reviewed_at: 2026-12-03T17:51:27Z` and a `prompt_source` that is the round 1 command given in the round 1 notes above.
- Round 1 follow-up: the round 1 records are in `bcb01d6b4ce6ab2b9c37d7936d34667b97df65f8`. The corrections are in `8dabb7cfa8fb8f4e8713c03509d82028d47e38aa` and `53a6b193926900eae7ca43533942140c0ccbb870`. The pin record is in `9b26ca1e405fd88021469c638a5a6721ac76742f`. Packet v2 is in `0f7e892d72333451914b0ee38afb27bfeaaea62e`. The owner's answer to decision (g) is recorded in `3fabb787`.
- What this round closed: the envelope closes the round 1 secondary (AC2 timing) and the round 1 residual (source durability). It marks the round 1 primary closed in part. The two-direction audit, the third property, both mandatory probes, the primer classification, the separate counts and the UNKNOWN to BLOCKED mapping are in place. One edge stays open, and the envelope names it as the new primary: a literal reading lets property 3 pass without ever resolving the runtime helper.
- The reviewer rated every open item as documentation only. It found no need to change the owner packet or draft v2.
- The corrections follow in the next commit. This round stays open until a re-review records a verdict.

### Round 2 verdict, verbatim

```
VERDICT: needs-changes

REASONING:
EXPOSURE: I opened no hidden, evaluator, control, solution or later-fix material and did not open the draft path. I did read today's post-WIP public jig source, which postdates the pinned WIP commit. I quote none of it beyond paths and flags, and I checked none of it against any later-fix fingerprint. Files read: scripts/jig_root.py; hosts/copilot/.plugin/plugin.json; hosts/copilot/.github/hooks/hooks.json; scripts/copilot_hook_adapter.py:1-60 and :140-180; grep lines of hosts/copilot/.github/skills/spec-workflow/SKILL.md (including 17-21) and of the hook scripts; experiments/v3-poc/c3_driver.py:80-100 and :225-262; c3_profile.py:98-112 and :310-335; root .github/** (paths only); grep lines of evidence/c3.
My tools were view, glob and grep only, with no Scout MCP and no shell. So my source findings are UNINDEXED, the indexed, impact and affected-test analyses are unknown (not negative), and I did not run the content-free checks on the draft path (cat-file, rev-parse, for-each-ref, rev-list, shasum, ls-tree) or any permitted diff, so the packet, draft and pin identities are unverified by me. The highest-risk assumption is that the two specified zero-model probes can decide property 3. In the H04 launch, $JIG_ROOT comes from a fresh COPILOT_HOME and from a cwd-relative SessionStart hook that has never been observed and that neither probe runs. So the frame fails closed only under a strict reading, and a literal reading allows a vacuous PASS. The rest of the frame survives: the two-direction audit, UNKNOWN→BLOCKED, DISCLOSED-EXPOSURE limited to property 2, BLOCKED as a valid exit-0 datum, and a faithful record of freeze_offline_v2 that claims nothing beyond the answer; the fix is documentation only, in plan.md and tasks.md, outside the frozen packet and draft v2.

SPECIFIC ISSUES:
- PRIMARY (frame blocker, documentation only). The assumption: property 3 is decided by a cwd-keyed static resolver read plus a skill/instruction listing run with no prompt, and it passes when neither finds shadowing or routing (plan.md:704, :708-710; tasks.md:228, :275, :301). Today's public bytes contradict this (UNINDEXED; H8 must re-derive on the frozen A/B bytes):
  (1) In this launch, resolution does not depend on cwd.
      - The launch uses a fresh COPILOT_HOME and --plugin-dir (c3_driver.py:238-240, :249).
      - The skill's fallback looks only under $COPILOT_HOME/installed-plugins (SKILL.md:17-21), which is empty under that home.
      - So jig_root.py is never reached, and the static probe's per-cwd answers describe a path the launch does not take.
  (2) The channel actually in play is the plugin's SessionStart hook (plugin.json hooks entry; hooks.json:67-90).
      - Its command is cwd-relative. The adapter locates itself from its own file path (copilot_hook_adapter.py:151-171) and publishes JIG_ROOT as session context.
      - No one has observed whether it fires under --plugin-dir, or from which cwd (b-comparison.md:19, :148).
      - If it runs from the case-repo cwd, the command names a target path. Today's root .github/hooks/ holds only hooks.json (glob), so the hook would fail silently. If the pinned tree held an adapter there, the hook would execute target code and publish the export as $JIG_ROOT (routing).
      - The target's own root hooks.json is a further hook surface the host may load.
  (3) Neither probe can observe this.
      - A listing with no prompt starts no session, so SessionStart never fires.
      - T3 is "skill and instruction listing only" (tasks.md:301), the same as the H02 inventory (c3_profile.py:98-112, :313-318), yet plan.md:710 promises hook and agent surfaces.
      - The static probe reads "the runtime's root-locating helper and the skill text" (plan.md:709), not hook commands.
      - Round 1 asked to record whether hooks fire (reviews/slice-03-frame-critique.md:34, :53). The correction records only whether they are observable (plan.md:710; tasks.md:275).
      - I searched the H04 text of plan, tasks and slice for cwd, SessionStart, installed-plugins and COPILOT_HOME; none appears.
  Consequences under each reading:
  - Strict reading: UNKNOWN, so BLOCKED by construction. That is truthful and acceptable. But the documents present PASS as reachable (plan.md:713; tasks.md:301) and name no concrete (h) candidate. T3's no-prompt rule also excludes the one zero-model probe that could decide the question.
  - Literal reading: the static probe finds "no helper resolves" and the listing "observes" hooks, so property 3 passes. At run time both arms would then lack the runtime helpers. The primer's repo-relative paths (plan.md:699) would send helper calls to the target's editable WIP helper, which plan.md:756 and :758 count as target-helper use or a disclosed confound. A later approved pair would use up the single H04/H05 partition (plan.md:758) without measuring A against B.
  Needed (documentation only; keep it out of the packet and draft v2, which tasks.md:359 would turn into a new version):
  (a) Name the hook-published $JIG_ROOT as a property-3 resolution step: the cwd-relative hook commands, the self-locating adapter and the COPILOT_HOME-scoped fallback.
  (b) Require the runtime helper to resolve positively to each arm's frozen snapshot in the actual post-H5 launch. "No helper resolves" is FAIL or UNKNOWN, never PASS.
  (c) State that listed or observable is not the same as fired from a known cwd. A hook that was never run is UNKNOWN, and so is any hook or agent surface that no listing subcommand reports.
  (d) Either name candidate equal-for-both (h) launch changes, or state that BLOCKED is the expected offline outcome. Examples of such changes: an explicit per-arm root in the launch env, if the frozen skill text honours it; or a separately tested dead-proxy session-start probe, which is not a paid or candidate probe.
  (e) In H11 and plan.md:756: a helper command issued under a runtime skill that executes an export file is a property-3 FAIL (pair invalid), not a target-helper count.
  (f) Make the H8 and T3 inputs the exact H04 argv, env, home and cwd per arm after H5. H8 depends only on H2 and H3 (tasks.md:275), but H5 can change the launch (tasks.md:272).
- Round 1 primary: partly closed.
  - Closed:
    - two-direction audit and third property (tasks.md:225-232; plan.md:701-706)
    - both probes mandatory (plan.md:708)
    - primer classified as a disclosed confound (tasks.md:223; plan.md:699)
    - separate counts (plan.md:756)
    - UNKNOWN→BLOCKED, and DISCLOSED-EXPOSURE limited to property 2 (plan.md:712-717; tasks.md:232, :275)
    - remedies stated (plan.md:719)
    - BLOCKED reported as a datum with exit 0 and ready_for_live false (tasks.md:300)
  - Still open: "fire" became "observable", and the hook/$JIG_ROOT link was dropped (plan.md:710; tasks.md:275). See PRIMARY.
- Round 1 secondary (AC2 timing): closed. The owner explicitly answered (g) with freeze_offline_v2 (tasks.md:506-554; slice-03:44).
  - The record gives the text as asked, per the coordinator (tasks.md:510), the identities and the receipt time.
  - The freeze covers only offline implementation of the H04 evaluator target and controls (tasks.md:544).
  - It lists what stays open: (b), approvals, candidate, provider and paid work, H01 and H03 (tasks.md:550).
  - It carries the same-builder disclosure (packet:18; tasks.md:516) and explains the labels (tasks.md:554).
  - Two wording issues remain; see NEW below.
- Round 1 residual (durability): closed on the documents. The executed Pin record has the commands, ids and tree ids (tasks.md:234-251), and H3 re-checks it (tasks.md:270). Unverified by me (no shell).
- NEW (minor): "until the owner decides" (tasks.md:275, :360) reads as an owner override of BLOCKED, while tasks.md:232 and plan.md:719 allow only stopping or an (h) change. State that BLOCKED lifts only through (h) plus a fresh H8 PASS, and that (d) lifts DISCLOSED-EXPOSURE only.
- NEW (minor): the never-waives lists name "a pre-fix, an overlay, a resolution or a shadowing violation" and omit routing (plan.md:714; tasks.md:232, :360, :369). This is structurally safe, because DISCLOSED-EXPOSURE requires that only property 2 failed. But it is inconsistent with property 3 (tasks.md:228; plan.md:704). Add "or routing".
- NEW (minor, freeze scope): "build the evaluator the owner froze" (tasks.md:190) and "The frozen evaluator target wired into the dry run" (H9b, tasks.md:277) overstate the answer.
  - The owner froze draft v2 sections for offline implementation (tasks.md:544). The built evaluator stays unfrozen until (b) (tasks.md:358, :550).
  - Reword both lines, and add (b) to H9b's fail-closed column, which names only the H04 approval reference.
  - Until (b), conformance to draft v2 (tasks.md:357) is checked only by the builder that wrote it (packet:18). H12a sees no evaluator file and H12b is gated by (b) (tasks.md:281, :283). So the (b) packet should carry a section-by-section conformance trace.
- NEW (minor, exposure): the ledger accurately records that the Stage 2 builder saw the tail of the H03 evaluator section and the H05 heading and provenance lines (tasks.md:200). But the role bar covers only H04 and H05 (tasks.md:190), and H03 is open elsewhere (tasks.md:374). Bar the builder from H03 candidate, profile-author and judge roles, or record the exposure where H03 roles are assigned.
- Not frame blockers: these tests are planned but not written yet, and that is expected before Stage 2:
  - H3 leak tests (tasks.md:270)
  - H5 argv, env and interpreter tests (:272)
  - H8 synthetic controls (:275)
  - H9a refusal tests (:276)
  - T3's own no-prompt, no-credential and dead-proxy tests (:301)
```

## Round 3 (December 3, 2026), preimplementation frame critique of the round 2 corrections

Planning checkpoint `973103cd31c8b83d7bbca0ec3b4fee06251bb3ac`, based on `49b0ce6f20cf554c7d677627c7dd8bc929fd2b97`. It holds the round 2 corrections to the H04 milestone in [tasks.md](../tasks.md#h04-offline-preparation-milestone-december-3-2026), the H04 section of [plan.md](../plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only), the DoR scope split of [slice 125-03](../slice-03-case-family-expansion.md) and the owner packet v2 ([h04-human-review-packet.md](../h04-human-review-packet.md)). Nothing is built or run. Verdict: pass. The front matter at the top of this file now describes this round. The round 1 and round 2 text above is unchanged.

Recorder's notes (round 3). The Stage 2 builder wrote these when it recorded the round. The reviewer's envelope below them is unchanged.
- Prompt: `review.py frame-critique docs/specs/125-v3-poc/spec.md 125-03 docs/specs/125-v3-poc/spec.md docs/specs/125-v3-poc/plan.md docs/specs/125-v3-poc/tasks.md docs/specs/125-v3-poc/slice-03-case-family-expansion.md docs/specs/125-v3-poc/h04-human-review-packet.md`. The helper output sat verbatim inside a builder-written scope preamble (session file `h04-stage1-frame-critique-prompt-r3-973103cd.md`, 271 lines, sha256 `40d7441df1a3407e48383c995b66867178d895288b4e010c4ee9c0d1af4f28f1`). It is identical to the round 2 helper output.
- Reviewer: one reviewer. The coordinator did not state its model to the recorder, so none is given here. Its envelope says its tools were view, glob and grep only, with no Scout MCP and no shell. Every finding is UNINDEXED. Scout's impact, review and affected-test analyses are unknown, not negative. The permitted diffs and the content-free identity checks did not run, so the reviewer did not verify the packet, draft or pin identities, or that the worktree equals `973103cd`. It read the round 2 frame record only after it formed its own view.
- Exposure: the envelope says the reviewer read the round 3 prompt, the corrected frame regions of tasks.md, plan.md and the slice 125-03 DoR, today's public source edges that it cites, and the round 2 frame record. It opened no hidden draft and no evaluator, control, solution or later-fix material, quoted nothing hidden and kept the coordinator unexposed. The envelope does not name the owner packet v2, so the recorder does not know whether the reviewer opened it. The cited source is today's public jig source, which postdates the pinned WIP commit.
- Dispatch: the coordinator dispatched the reviewer and relayed the envelope to the recorder. The recorder did not dispatch it.
- Host usage is not exposed. It is `null`, not zero.
- Line numbers: the envelope's line numbers refer to the files at `973103cd`, or to today's source. Some may be off by one. Find the passage by its content.
- Front matter: `reviewed_at` is the time this file was written. The review's completion time was not captured.
- Round 2 follow-up: the round 2 records are in `6c49a6c0f148a8f1ccc141105ac12f8d5c75f02a`. The corrections they asked for are in `973103cd31c8b83d7bbca0ec3b4fee06251bb3ac`.
- What this round closed: the envelope closes every round 2 frame item. They are the primary points (a) to (f), the minor on "until the owner decides", the routing omission in the never-waive lists, the freeze overstatement and the H03 role bar. It also closes the round 1 primary and the round 1 secondary on AC2 timing, and it closes the durability residual on the documents only.
- What it adds: one new primary assumption with three facets, which the envelope marks non-blocking, and three minor items. It says none of them reopens the frame. Its reconciliation notes carry them into the H5 and H8 tests and the arch review as notes, not deviations. The coordinator's relay says the frame pass is cleared and that the frame review does not run again for these local operational definitions. The next commit carries the six items into the documents.

### Round 3 verdict, verbatim

```
VERDICT: pass

REASONING:
EXPOSURE: I read the r3 prompt, the corrected frame regions (tasks.md, plan.md, the slice-03 DoR), today's post-WIP public source edges cited below, and the R2 frame record, the last only after forming my own view. I opened no hidden draft and no evaluator, control, solution or later-fix material, quoted nothing hidden, and kept the coordinator unexposed. Tools were view/glob/grep only. With no Scout MCP, findings are UNINDEXED and indexed/impact/affected-test analyses are unknown, not negative. With no shell, the permitted diffs and content-free identity checks did not run, so packet/draft/pin identities and worktree == 973103cd are unverified by me; usage is null.
Every R2 frame item is now a fail-closed rule: enumerated per-arm resolution steps, positive resolution or never PASS, listed ≠ fired, routing = property 3 FAIL with the pair invalid, H8 after H5, and a structurally bounded no-network T3. Each outcome is pinned by a control and counter-control, so the expected offline result (property 3 UNKNOWN → `AUDIT: BLOCKED`, `ready_for_live:false`) is falsifiable and honest, and has no PASS route. The frame therefore supports implementing the authorized offline checkpoint. The one remaining primary assumption below only narrows what H8 can later diagnose, and every gap it leaves ends in UNKNOWN/BLOCKED, never PASS, so it is a non-blocking note for implementation and arch review, not a reopening.

SPECIFIC ISSUES:
- **PRIMARY ASSUMPTION (NEW, non-blocking) — tasks.md:325, plan.md:695.** Property 3 is modelled from the post-H5 "argv, environment, run home and working directory" plus the SessionStart `JIG_ROOT` route, and H5's Python exec permit is treated as validation-only.
  - **(1) Missing input.** H8 and T3 do not take the post-H5 Seatbelt profile as an input (tasks.md:322: "golden profile plus exactly the new permit lines").
    - Worker exec is `isolation.SHELL_EXEC` plus the CLI (isolation.py:166, c3_driver.py:269).
    - Every plugin hook is a cwd-relative `python3 .github/hooks/scripts/copilot_hook_adapter.py …` (hosts/copilot/.github/hooks/hooks.json; sessionStart :67, preToolUse :41).
    - So in the H02 launch no jig hook or Python helper could start; the H02 evidence records no hook output.
    - H5's Python permit (tasks.md:322; plan.md:754, 766) therefore also turns on the runtime's hooks and helpers in both arms for the first time.
    - The profile alone decides whether a hook can start at all; only the dispatch cwd is UNKNOWN.
    - Fix in H8 tests and receipt: name the profile as an H8/T3 input. Also state in H5's arch-review/disclosure line that the permit turns on the hooks and helpers.
  - **(2) Hook routing has no control.** Rule (c) covers hook commands (tasks.md:258, plan.md:715). But the static resolver probe only resolves "which helper a runtime skill call would execute" (plan.md:723), and the routing control covers skill commands only (plan.md:746).
    - In today's tree, repo-root `.github/hooks/` holds only `hooks.json`, so the plugin hook run from the export cwd reaches nothing. On the pinned bytes it might instead reach a target file.
    - The adapter calls plugin-root-relative resolution "still-unverified" (copilot_hook_adapter.py:330, 336).
    - Fix: add a hook-command control and counter-control that fix its reason code, which is never PASS.
  - **(3) The remedies only cover SessionStart.** Both documented (h) candidates address SessionStart only (tasks.md:269, 452; plan.md:737, 806).
    - Tool-time hooks, including the three preToolUse `--enforce` gates, fire only on model-issued tool calls. So (d) stays UNKNOWN for them, and "(h) plus a fresh H8 PASS" may be unreachable as framed.
    - This is not a defect for the offline checkpoint, where BLOCKED is the honest result. Record it so H8 and arch review do not presume the candidates are enough.
    - This neither approves nor designs (h).
  - Nothing here implies a change to frozen A/B or target bytes, the packet, the draft, AC2 or the freeze order, or any candidate, provider or live action.
- **CLOSED — R2 primary (a)–(f):**
  - Resolution steps: tasks.md:241–250.
  - Positive resolution, never PASS on nothing: tasks.md:256.
  - Listed ≠ fired, dispatch observed, unreported host surfaces UNKNOWN: tasks.md:259.
  - Expected BLOCKED, with the candidates documented only: tasks.md:269, 452.
  - Routing = FAIL, pair invalid, never waived: tasks.md:258, 265, 330; plan.md:746, 800.
  - H8 after H5, and T3's structural no-network proof (or T3 does not run): tasks.md:325, 354.
  - The only residual is the NEW primary above.
- **CLOSED — R2 minor "until the owner decides":** the remaining wording (tasks.md:273) is about the pin refs only. BLOCKED lifts only via (h) (tasks.md:265, 452).
- **CLOSED — R2 minor "routing missing from never-waives lists":** tasks.md:265, 325; plan.md:728.
- **CLOSED — R2 minor "freeze overstatement":** tasks.md:291, 327 (built evaluator unfrozen until (b)), 332, 336; plan.md:770, 806.
- **CLOSED — R2 minor "H03 role bar":** tasks.md:192, 203.
- **CLOSED — R1 primary** (via the R2 closure).
- **CLOSED — R1 secondary (AC2 timing):** the owner record at tasks.md:585–633 is faithful, and (g) reads as answered at tasks.md:162, 291, 444–451 and in the slice DoR (20–58).
- **CLOSED on documents only — R1 residual (durability):** tasks.md:271–283 and plan.md "Starting tree". Not verified by me, since I had no shell.
- **NEW minor (i) — tasks.md:269, plan.md:735.** "A session needs a model" is contradicted by c3_offline_cli_probe.py:1 and 52–54: the real pinned CLI runs with a fake credential and a loopback stub, "no model call". UNKNOWN is a policy choice (no authorized probe may start a session), not a technical limit. Reword it; the conclusion stands.
- **NEW minor (ii) — tasks.md:354.** T3 is said to differ from the real launch "only" in the credential variable and the prompt flag.
  - It also differs in sandbox network permits (c3_driver.py:269 `tls_permits`).
  - A no-network listing also cannot see account settings fetched at startup (`managed_settings`/`team_customizations`, c3_offline_cli_probe.py:52).
  - This is already absorbed by `host-surface-unlisted` → UNKNOWN; drop "only".
- **NEW minor (iii) — tasks.md:267, plan.md:731.** One reason code per property, with no precedence rule, can hide property-3 faults that occur together. Since FAIL already decides the outcome (tasks.md:261), have the H8 tests either list FAIL codes before UNKNOWN codes or print every code.

RECONCILIATION NOTES:
None. This is a pre-implementation frame pass and nothing has been built to reconcile. Carry the primary's facets (1)–(3) and minors (i)–(iii) into the H5/H8 tests and the arch review as notes, not deviations.
```
