---
slice: 125-03 -- case-family-expansion
pass: frame-critique
verdict: needs-changes
reviewer: isolated Opus 5.5 reviewer subagent (Stage 1 preimplementation frame critique, round 1; no Scout, no shell; findings UNINDEXED)
reviewed_at: 2026-12-03T17:51:27Z
prompt_source: review.py frame-critique docs/specs/125-v3-poc/spec.md 125-03 docs/specs/125-v3-poc/spec.md docs/specs/125-v3-poc/plan.md docs/specs/125-v3-poc/tasks.md docs/specs/125-v3-poc/slice-03-case-family-expansion.md (helper output embedded verbatim in a coordinator-written scope preamble)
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
