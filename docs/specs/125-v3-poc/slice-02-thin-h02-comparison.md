---
status: READY_FOR_REVIEW
dependencies: [125-01]
last_verified:
frame_review: true
arch_review: true
claimed_by: profile-b-prep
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

## B proposal (December 3, 2026; drafted after A's outcome was known)

The frame-critique passed in round 2 and the slice is READY_FOR_REVIEW (a spec review is still needed). Nothing here is built, approved or run. The author knew A's outcome and the H02 task when writing this. The freeze and outcome rules are in [plan.md](plan.md#h02-a-vs-b-freeze-and-criteria-drafted-december-3-2026-after-as-outcome).

### 1. A, as actually run

A is the installed jig plugin 2.16.2 snapshot `.cache/jig-plugin-d80803ea045b`:
- tree digest `d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd`, 183 files;
- 20 enabled jig skills, 3 CLI builtins disabled (`customize-cloud-agent`, `github-pr-media`, `pr-stack`), all MCPs disabled;
- the case repo's `AGENTS.md` and `CLAUDE.md` are part of the case, not the profile.

Discrepancy: spec.md describes A as source commit `18afc406` "staged as pinned runtime". The run used the installed-package snapshot instead. The comparison is defined against `d80803ea`.

The coordinator re-verified on December 3 that the retained cache and the currently installed plugin both hash to `d80803ea`. But the driver re-snapshots the installed plugin on every run, and the install can auto-update. So B must be derived from the retained cache bytes and must refuse if their digest is not `d80803ea`. That cache lives outside this worktree, in the `studious-dollop` worktree at `experiments/v3-poc/.cache/jig-plugin-d80803ea045b`. It must be kept until B is frozen; if it is lost, B cannot be built from the same bytes. A's snapshot and evidence stay unchanged.

### 2. What B changes (prose and default routing only)

- (a) One new short, case-neutral front-door skill, `start` (text in section 6).
- (b) B's default enabled set is `start` plus the five skills on jig's own documented session path: `spec-workflow`, `tdd-loop`, `bug-fix`, `independent-review`, `memory-sync`. The other 15 jig skills stay in the snapshot byte for byte and are disabled in B's run home. The selection rule is jig's documented session workflow (CLAUDE.md/AGENTS.md "Session workflow", [docs/workflow.md](../../workflow.md)), not H02. `bug-fix` is relevant to H02. It is included because the documented default path routes any defect to it.
- (c) `plugin.json` `version` becomes `2.16.2+thin-b.1`, a distinct identity. Nothing else in `plugin.json` changes.

Design rationale. In A's retained candidate stream there were no skill-tool invocations and no subagent (`task`) calls. Counted `tool.execution_start` events: `bash` 25, `view` 25, `edit` 8, `create` 3, `glob` 1, `grep` 1, `task_complete` 1. The effect of the hooks is not observable in the stream (unknown). So in A, jig's visible surface was skill descriptions in context (about 15.3k characters over 20 descriptions), hooks and agent listings. This is an observation, not a cause.

Parent audit caveat. A read-only audit of the retained A stream found 64 `tool.execution_start` events: bash 25, view 25, edit 8, create 3, glob 1, grep 1, task_complete 1. None of their serialized arguments contain SKILL.md, workflow.py, bug.py, tdd.py, review.py, jig:, .jig, skills/, spec-workflow, bug-fix, independent-review, AGENTS.md or CLAUDE.md (case-insensitive literal check). This is top-level invocation evidence only. It does not rule out implicit prompt loading, dynamic paths or other jig influence (hooks). So A shows that current jig was *available*, not that its lifecycle machinery was engaged. A single B result cannot measure the cost of the large spec-workflow body (about 61.5k characters) or jig's general rigidity, unless the exposure field (see plan) shows that machinery was engaged in A or B.

B hypothesis, stated honestly. B tests (i) a smaller always-visible skill-description surface (20 → 6 descriptions) and (ii) whether a short front-door description gets used. A's zero-invocation evidence makes (ii) uncertain. Read the result together with the exposure field. Skill delivery stays as is: no always-loaded instructions or other new mechanism. Switching the delivery mechanism would be a new B revision, with a re-freeze and review.

### 3. What stays byte-identical (fixed safeguards)

- Every file under `.github/hooks/` (`hooks.json` and scripts), `.github/scripts/`, `.github/agents/`, `.github/templates/` and `.github/skills/_common/`.
- Every helper (`.py` and any non-`SKILL.md` file) in every skill directory.
- The `SKILL.md` of every existing skill, enabled or not.

At materialization, enumerate every reference in the byte-fixed hooks and in the 6 enabled `SKILL.md` files to the 15 disabled skills (for example `jig-boundary-change-warn.sh` points to `/jig:adr-workflow`) and record the list in the freeze. Bytes stay fixed. This is disclosure only, so B's "thin" surface is described accurately.

The only byte differences from A are the new `.github/skills/start/SKILL.md` and the `plugin.json` version string. The disable list lives in the run's `COPILOT_HOME` settings (like the builtins), not in the snapshot.

### 4. Mechanism and open verification

Preferred: `copilot skill disable <name>` for each of the 15 skills in the run home. The pre-launch `skill list --json` inventory must then show exactly 6 enabled jig skills and 3 disabled builtins, and the run refuses otherwise.

Unknown: whether the pinned CLI 1.0.115-7 accepts disabling plugin skills, and under which name form (for example `jig:analyze`). This is checked offline at materialization (dead proxy, no credential).

Fallback if unsupported: a separate B revision whose snapshot omits the 15 `SKILL.md` files (helpers kept). That changes the boundary, so it needs a re-freeze and re-review.

### 5. Minimal driver change (future, at materialization, under IN_PROGRESS)

One `--profile {a,b}` option. The default `a` keeps today's A behavior exactly. `b` builds or uses the B snapshot from the retained A cache, the frozen `start/SKILL.md` and the version string. It verifies the expected B digest, applies the extra disables, and records the profile id, both digests and the enable set in the receipt.

Focused regressions: A default unchanged (same argv, env and profile); a B digest mismatch refuses; a B inventory with an extra enabled skill refuses; `ProfileWatch` stays fail-closed. No other driver expansion.

### 6. Proposed `start` SKILL.md text

Frozen at review. The author must not tailor it to H02.

```markdown
---
name: start
description: Default path for any code change, bug report or feature request. Understand the request, test first when practical, make the smallest change, run the checks, and report the evidence and what stays unverified. Points to the jig skills for defects, specs, review, learnings and the test loop.
---

# Start

Use this for any code change, bug report or feature request.

## Default path

1. Understand the request and its constraints. Read the relevant code and
   any repository instructions before editing.
2. Reproduce or specify the behavior. When practical, write a failing test
   first and watch it fail for the right reason.
3. Make the smallest change that fixes it or adds the behavior. Keep to the
   scope of the request. Do not remove or bypass existing checks.
4. Run the relevant tests and checks. Read the output.
5. Report exactly what changed, what the evidence shows and what remains
   unverified.

Do not claim the work is complete beyond what the evidence shows. If a check
did not run or could not run, say so.

## When to use another jig skill

- `bug-fix`: a reported defect that needs a root cause.
- `spec-workflow`: the work has several steps or needs a durable spec.
- `tdd-loop`: the test-first loop in step 2.
- `independent-review`: a review pass on finished work.
- `memory-sync`: record learnings or settled decisions.

The deterministic hooks and checks still run. This skill does not replace them.
```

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
