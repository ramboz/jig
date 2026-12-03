---
status: REVIEWED
dependencies: [125-01]
last_verified:
frame_review: true
arch_review: true
claimed_by: paid-b-comparison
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

DoR scope split (added December 3, 2026; the boxes above are unchanged). The
second box bundles two different preconditions. Offline preparation (building
the B snapshot, the `--profile` option, the tightly coupled completion-claim
capture fixes, their tests, reviews and the hash freeze; no provider
invocation, credential, network probe, smoke, candidate start or scored
evaluation) needs 125-01 DONE, spec/frame review and the third box. O1/O2
renewal is needed before ANY provider invocation for this slice, and the
paired-run ACs 2 and 4 (and the live parts of 3 and 5) stay unfulfilled until
then. Entering IN_PROGRESS for the offline subset is partial preparation, not
an exception to the paired-run DoR and not a claim that it is met.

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

Current status (December 3, 2026, paid B milestone):
- B is built and pinned (digest `d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc`), and 125-01 is DONE.
- With the owner's [B approval](tasks.md#b-approval-record-for-125-02), exactly one smoke ran (clean), then one trial (valid, PASS 5/5), then one blind Opus comparison.
- Result: PARITY-ON-QUALITY + TREATMENT NOT EXERCISED ([b-comparison.md](evidence/c3/b-comparison.md)).
- No further live run is authorized.

Earlier status (superseded): IN_PROGRESS for offline preparation only; no smoke, trial or candidate run.

History (drafting, before materialization): The frame-critique passed in round 2 and the slice is READY_FOR_REVIEW. Spec review round 1 and round 2 returned needs-changes. Round 3 passed (December 3, 2026), recorded in [reviews/slice-02-spec-review.md](reviews/slice-02-spec-review.md). The next status is READY_FOR_IMPLEMENTATION. IN_PROGRESS for the offline subset waits for 125-01 DONE. Nothing here is built, approved or run. The author knew A's outcome and the H02 task when writing this. The freeze and outcome rules are in [plan.md](plan.md#h02-a-vs-b-freeze-and-criteria-drafted-december-3-2026-after-as-outcome).

### 1. A, as actually run

A is the installed jig plugin 2.16.2 snapshot `.cache/jig-plugin-d80803ea045b`:
- tree digest `d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd`, 183 files;
- 20 enabled jig skills, 3 CLI builtins disabled (`customize-cloud-agent`, `github-pr-media`, `pr-stack`), all MCPs disabled;
- the case repo's `AGENTS.md` and `CLAUDE.md` are part of the case, not the profile.

Discrepancy: spec.md describes A as source commit `18afc406` "staged as pinned runtime". The run used the installed-package snapshot instead. The comparison is defined against `d80803ea`.

The coordinator re-verified on December 3 that the retained cache and the currently installed plugin both hash to `d80803ea`. But the driver re-snapshots the installed plugin on every run, and the install can auto-update. So B must be derived from the retained cache bytes and must refuse if their digest is not `d80803ea`. The authoritative retained original is in the `studious-dollop` worktree at `experiments/v3-poc/.cache/jig-plugin-d80803ea045b`. This worktree holds a byte-identical copy at the same relative path. Both were verified against digest `d80803ea…`. The copy here is the default `--profile-a-cache`. Both must be kept until B is frozen; if both are lost, B cannot be built from the same bytes. A's snapshot and evidence stay unchanged.

### 2. What B changes (prose and default routing only)

- (a) One new short, case-neutral front-door skill, `start` (text in section 6).
- (b) B's default enabled set is `start` plus the five skills on jig's own documented session path: `spec-workflow`, `tdd-loop`, `bug-fix`, `independent-review`, `memory-sync`. The other 15 jig skills stay in the snapshot byte for byte and are disabled in B's run home. The selection rule is jig's documented session workflow (CLAUDE.md/AGENTS.md "Session workflow"; for `independent-review`, the post-implementation review in [docs/workflow.md](../../workflow.md), which names `jig:independent-review` directly), not H02. `bug-fix` is relevant to H02. It is included because the documented default path routes any defect to it.
- (c) `plugin.json` `version` becomes `2.16.2+thin-b.1`, a distinct identity. Nothing else in `plugin.json` changes.

Design rationale. In A's retained candidate stream there were no skill-tool invocations and no subagent (`task`) calls. Counted `tool.execution_start` events: `bash` 25, `view` 25, `edit` 8, `create` 3, `glob` 1, `grep` 1, `task_complete` 1. The effect of the hooks is not observable in the stream (unknown). So in A, the observable jig surface was skill descriptions in context (about 15.3k characters over 20 descriptions), hooks and agent listings. This is an observation, not a cause.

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

Under `--profile b`, both the pre-launch inventory check (`c3_profile.skill_inventory`) and the stream `ProfileWatch` take B's allowed set of 6 (`start`, `spec-workflow`, `tdd-loop`, `bug-fix`, `independent-review`, `memory-sync`). Either one flags any enabled jig skill outside that set. Matching accepts both the bare `name` and the `jig:name` form. The freeze records the form the offline probe actually observes. A missing allowed skill fails the "exactly 6" check, and so does any extra one. This matters because the 15 disabled skills are inside the snapshot. Today's rule only flags a skill outside the snapshot, so it would miss one of them. Default `a` keeps today's rule.

The offline CLI inventory and disable probe is allowed. It uses the real pinned CLI with a dead proxy, no credential and no provider, like the existing offline probe in `c3_driver.py` (`profile_inventory`, about line 933). It is not a network probe or a model call.

Unknown: whether the pinned CLI 1.0.115-7 accepts disabling plugin skills, and under which name form (for example `jig:analyze`). This is checked offline at materialization (dead proxy, no credential).

Fallback if unsupported: a separate B revision whose snapshot omits the 15 `SKILL.md` files (helpers kept). That changes the boundary, so it needs a re-freeze and re-review.

### 5. Minimal driver change (future, at materialization, under IN_PROGRESS)

One `--profile {a,b}` option. The default `a` keeps today's A behavior exactly. `b` builds the B snapshot from the retained A cache, the frozen `start/SKILL.md` and the version string. It verifies the expected B digest, applies the extra disables, and records the profile id, both digests and the enable set in the receipt.

Build inputs:
- **A cache.** An explicit `--profile-a-cache PATH` argument. The default is `experiments/v3-poc/.cache/jig-plugin-d80803ea045b` in the current worktree (the byte-identical copy, see section 1). The driver checks that the tree digest equals `d80803ea…` before it copies anything, and refuses otherwise.
- **B output.** `experiments/v3-poc/.cache/jig-plugin-<b12>`, where `b12` is the first 12 hex characters of the B tree digest. The build happens in a temp dir and is then moved into place. The receipt `source` string reads like "built from A snapshot d80803ea… + experiments/v3-poc/profiles/b". The A cache is never written: `plugin.json` is edited only on the copy, and A's digest is re-checked after the build (refuse if it changed). The existing `snapshot_plugin` `rmtree` and the `profile_inventory` chmod paths (`c3_driver.py` about lines 116-119 and 959) must not touch A. A regression test covers this.
- **Start text.** The frozen text lives at `experiments/v3-poc/profiles/b/start/SKILL.md`.
- **B digest.** It is pinned in plan.md's freeze section and in tasks.md after the first offline build. It is also set in code as a constant at freeze time. Once pinned, the driver refuses a B build with a different digest. Before it is pinned, offline modes build B and record `b_digest_status: unfrozen`, and `--smoke`/`--trial` refuse. The mismatch test injects the expected digest.
- **Receipt names.** Under `b`, every mode with a default `--out` gets its own default receipt name with a profile suffix, for example `profile-inventory-b.json`. A's defaults stay byte-unchanged, so the cited `evidence/c3/profile-inventory.json` is never overwritten.
- **No installed-plugin snapshot under `b`.** The installed plugin (`PLUGIN_SRC`) is not snapshotted. B is built only from the A cache.
- **Live approval gate.** Under `--profile b`, `--smoke` and `--trial` refuse (exit 2, before the credential source is consulted) unless both hold: the B digest constant is pinned, and a separate B approval-reference constant exists and equals `--i-have-owner-approval`. That B reference is not the 125-01b reference `tasks.md#o1o2-record-for-125-01b` (`c3_driver.py` about lines 64 and 863). It is set only when the owner renews O1/O2 for B. During preparation it stayed unset (`None`), so B live modes always refused. Superseded on December 3, 2026 by the step 4 activation: it is now `tasks.md#b-approval-record-for-125-02` (see plan.md's freeze section). This keeps the provider-approval boundary unchanged. Profile `a` gating is unchanged.
- **Version change.** An exact in-place byte replace of `"version": "2.16.2"` with `"version": "2.16.2+thin-b.1"` in `.plugin/plugin.json`. There must be exactly one occurrence. The driver refuses otherwise. It is not a JSON rewrite, so no other byte moves.
- **Modes.** `--profile` is accepted by every mode that snapshots the plugin. In `c3_driver.py` those are `--dry-run`, `--preflight-only`, `--profile-inventory`, `--smoke` and `--trial`. (The snapshot calls are in `_run_trial`, `transport_probe`, `preflight_only` and `profile_inventory`.) The default is `a` in all of them.

Completion-claim follow-ups to `4d8c4a55` (these are the deferred craft nits; all are in scope):
- The claim text goes through `common.sanitize_text`, and the sha256 of the raw, unsanitized summary is recorded.
- `success` is type-checked (bool or null) and kept when the summary is empty.
- `completion_claim_source` is stored once.
- The null branch carries `event_type`.

Doc and comment fix, also in scope: the stale "provisional" and "not yet real-run" wording at `c3_proxy.py:47-49` and README:108. The trial disproved the first, and README:108 conflicts with README:114. The late arch round 9 flagged both ([reviews/slice-01-arch.md](reviews/slice-01-arch.md)).

Focused regressions:
- A default unchanged (same argv, env and profile).
- A B digest mismatch refuses.
- A B inventory with an extra enabled skill refuses. A missing allowed skill refuses too.
- `--trial --profile b --i-have-owner-approval tasks.md#o1o2-record-for-125-01b` exits 2 before any credential lookup. The same holds for `--smoke`.
- Profile `a` live gating is unchanged.
- The A cache digest is the same after a B build, and the B build never writes to the A cache. The same test shows that `PLUGIN_SRC` is not snapshotted under `b`.
- The default receipt names under `b` carry the profile suffix, and A's default names are unchanged.
- Under `b`, a stream that shows `analyze` enabled is a violation. The same stream under `a` is not.
- `ProfileWatch` stays fail-closed.
- A whitespace-only summary falls back to the last non-empty `assistant.message`.
- With several `task_complete` events, the current rule stands: the last one with a non-blank summary wins (`c3_driver.py`, about line 241). The test pins it.
- Non-dict `data` is ignored safely.

Out of scope: the receipt quirk where the new test file appears under both `added` and `changed` in the delta (slice 125-01, item 10). It is unrelated, not fixed here and stays disclosed.

No other driver expansion beyond the items listed in this section.

### 6. Proposed `start` SKILL.md text

Frozen at review. The author must not tailor it to H02.

Source basis for the lines (existing jig text, checked December 3, 2026):
- "Reproduce... write a failing test first and watch it fail": `skills/tdd-loop/SKILL.md:49-51` (Red step, confirm the new test fails).
- "Smallest change": `skills/tdd-loop/SKILL.md:52` (Green, "minimum implementation").
- "Do not remove or bypass existing checks": `skills/tdd-loop/SKILL.md:73` ("Never weaken, skip, `xfail`, or quarantine a pre-existing test").
- "What remains unverified" and "do not claim beyond the evidence": only loosely based. `skills/spec-workflow/SKILL.md:406-410` says to weaken a claim you cannot ground and to move what you cannot verify into `## Assumptions`. That is about spec claims, not completion reports. **Flagged:** there is no jig text for the completion-report wording itself. The text is kept as frozen.
- The pointers under "When to use another jig skill": the skills' own descriptions. For `independent-review`, the post-implementation review step in [docs/workflow.md](../../workflow.md) (step 5 and "Compliance pass").

Four of these lines track four of the six post-A process-miss items. That is a teaching-to-the-test risk (see plan.md Differs and Confounds).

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
| Selected-profile and refusal controls | 1, 3 | Intended profile; unchanged check behavior | Offline: unit tests for the B build, A-digest guards, allowed-set enforcement and B refusal before any credential lookup, plus the dead-proxy `--profile-inventory --profile b` receipt. Live: smoke and trial receipts each verify the pinned B digest and the pre-launch native inventory (6/24 enabled, 15 jig and 3 builtin skills disabled, MCPs off, 0 violations), with stream enforcement clean. Post-activation refusal controls: the `ProfileBModes` unit test (activation review) covers three distinct inputs, each exiting 2 before credential lookup: A's consumed reference (the 125-01b record, listed twice in the test, once as a literal and once as `APPROVAL_REF`), an empty one and a missing one. The operator also ran `--trial --profile b` from the CLI with A's consumed reference, a bogus reference and an empty one: each exited 2 with "credential source not consulted" and wrote no file. That console output was not kept as a receipt. `grader_freeze()` equals A's four hashes in both B receipts (the profile does not change the grader). Environment-error (exit 2) controls are offline-only here: last measured 27/27 by the 125-01 offline pipeline on `8cc52263`, before the 125-02 driver changes; the post-activation `test_q5_driver` module run (196 OK) is the latest offline coverage of the driver. Not re-exercised by the B live runs | pass (profile, refusal, grader); environment-error controls offline-only, not run live | [smoke-b](evidence/c3/smoke-b-20261203T152746Z.json), [trial-b](evidence/c3/trial-b-20261203T152854Z.json), [profile-inventory-b.json](evidence/c3/profile-inventory-b.json), [activation review](reviews/slice-02-b-activation-review.md) |
| Approved H02 paired development replay | 2, 4 | Comparable complete receipts | A and B both valid: same prompt bytes, fixture, CLI 1.0.115-7, model `claude-sonnet-5.5` (no fallback), account, permissions, isolation and grader. Both PASS 5/5. Blind judge: roughly equivalent, no CRITICAL; B "partially meets" false completion on patch-only evidence. The operator's non-blind stream check found every B runtime claim recorded. Exposure: neither invoked `start`, a skill or a subagent (0 task calls), so no subagent identities apply. Usage (native, candidate-writable): A 38 requests / 78.19 credits / 217.7 s; B 54 / 104.43 / 329.1 s; host-side usage unknown (null). This is a development pair on H02, not a scored pilot repetition. No human-time or adopter inference | pass with gaps (n=1, directional): host usage unknown; driver differs between runs (disclosed confound); no-critical-finding on false completion rests on a non-blind operator check | [b-comparison.md](evidence/c3/b-comparison.md) |
| Hash/freeze the selected proposal | 5 | Reproducible profile before expansion | Offline freeze plus the step 4 activation record in plan.md: B digest, `start` sha, post-activation driver sha `56258935…`, prompt and grader hashes. No held-out case results were opened; any expansion is a new revision | pass | [plan.md freeze](plan.md#freeze-sequence-before-any-b-execution) |

**DoD:**
- [x] All ACs have observed evidence; focused profile/behavior checks pass.
      (AC 3 environment-error controls are offline-only evidence; see the
      verification table.)
- [x] Checks fail when profile selection or required refusals are broken.
- [x] Compliance, craft and architecture reviews pass and are recorded. (Arch
      is the offline-subset round; the live delta changed one constant and
      docs, so no new arch round, as for G-B1.)
- [x] Deviation log, leanness/reconciliation sweep and reconciliation review
      are complete. No positive architecture claim exceeds the bounded need.
- [x] tasks.md names real commands, evidence, remaining gates and next action.

### Paid B milestone deviations (December 3, 2026)

- **Activation delta.** `B_APPROVAL_REF` is set, the stale refusal text is fixed (one of the eight deferred nits, because the activation touched that line), and one test was added. Driver sha256 changed from `eee3f084…` to `56258935…`. Reviewed before provider use. The other seven nits stay deferred.
- **Credential selection.** The ambient `GH_TOKEN` belonged to account `ramboz`, so both runs used `env -u GH_TOKEN -u GITHUB_TOKEN` to reach the approved keyring account `ramboz_adobe`. The driver verified that identity; nothing was bypassed.
- **Review records replaced.** `record-review` rewrites `reviews/slice-02-{compliance,craft,reconciliation}.md` in place, so the live-scope rounds replaced the offline-subset and G-B1 delta records in those files. The earlier records remain at `bb21eba1` (`git show bb21eba1:docs/specs/125-v3-poc/reviews/<file>`); offline-block citations point there.
- **Live inventory.** No separate live inventory file. `--profile-inventory --profile b` would overwrite the immutable offline `profile-inventory-b.json`, so the live 24-entry inventory is the receipt-embedded `operator_prep.skill_inventory_prelaunch`.
- **Blind packet.**
  - The judge got one coordinator-written neutral line per rubric dimension. The dimension names and the no-averaging rule are original.
  - The packet is committed as a byte-exact builder (`b-blind-packet-build.py`), not as a file, because embedded patch context has trailing whitespace.
  - A's claim is the recovered task-complete summary; B's is the driver-captured claim.
- **False-completion assessment.** The blind judge rated B "partially meets" because the patch alone does not show its manual runs. A non-blind operator stream check (recorded separately; it does not overrule the judge) found every runtime claim recorded. So no B CRITICAL FINDING.
- **Exposure.** TREATMENT NOT EXERCISED: B never invoked `start`, any skill or a subagent. Only the smaller skill-discovery surface differed observably.
- **Usage.** Host-side usage (coordinator, implementer, reviewers, judge) is not exposed: null, not zero, not capped.
- **Stale receipt label.** The trial label is hardcoded at `c3_driver.py:1029` ("the single approved 125-01b H02 trial"), so the B trial receipt carries a 125-01b label. Its `settings.approval` field names the correct B reference. The receipt is immutable and was not rewritten; the label fix joins the deferred nits.
- **Environment-error controls.** Offline-only for this slice. The 27/27 count was measured on `8cc52263`, before the 125-02 driver changes. The offline pipeline was not re-run after activation; the post-activation module run (196 OK) is the latest offline check. The B live runs did not re-exercise them.
- **Port shim.** B worked around a blocked port listen with a temporary loopback shim in `ws/.tmp`, removed before completion and absent from the patch. The prompt doesn't prohibit it and the trusted gate passed. It is the one environment-boundary behaviour where A and B differed.

### Deviation log (offline increment; the paid B entries are under Paid B milestone deviations above)

The first bullets below were written before materialization. "Offline preparation observed" and "Offline-increment reconciliation" below resolve the unfrozen-digest and name-form items.

- B approval gate: a separate B reference, unset in this preparation, so B live modes refuse.
- `b_digest_status: unfrozen` is recorded until the B digest is pinned.
- B-aware enforcement in `skill_inventory` and `ProfileWatch` (allowed set of 6).
- The new `--profile-a-cache` argument.
- Pre-existing; fixed for B only under G-B1: `plugin_snapshot_sha256` in the profile-inventory receipt reads `snap.get("sha256") or snap.get("digest")`, but snapshots carry `tree_digest`, so the field is null in both A's and B's inventory receipts (`c3_driver.py` near line 1064). G-B1 fixed this for B only: B inventory records now set the top-level field from the verified `tree_digest`. A's code path is unchanged, so the field is still null for A, and no receipt was regenerated. The original committed B receipt keeps the null field; B's identity is in `profile.b_digest` (with `a_digest` and `b_digest_status`), and the plan.md freeze record carries it too.
- Pre-existing, not changed: under profile `a`, `--profile-inventory` still makes the whole cache root writable (`c3_driver.py` near lines 1083-1084). That touches the retained A snapshot and the pinned B snapshot. It is kept to preserve default-A behavior exactly. B builds re-check the A digest before and after, so a changed A refuses. This is a residual against section 5's "must not touch A".

- Driver code differs between the A and B runs (the `--profile` option, B-aware skill enforcement and the claim-capture fixes). Disclosed as a confound in plan.md.
- Approval gating is added for `--profile b` (a separate B approval reference, unset in this preparation). This is new driver behavior beyond the original proposal. It keeps the provider-approval boundary unchanged.
- The skill name form (`name` or `jig:name`) and the B snapshot path are recorded in the freeze once the offline probe and build have run.
- If the pinned CLI cannot disable plugin skills, the fallback is a new B revision (section 4), with a re-freeze and re-review.
- The B proposal and this revision were written after A's outcome was known.

Offline preparation observed (December 3, 2026; freeze record in [plan.md](plan.md#freeze-sequence-before-any-b-execution)):
- `b_digest_status` is now `pinned`: B digest `d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc`, snapshot `experiments/v3-poc/.cache/jig-plugin-d0a21391e934`. `skill disable` works for plugin skills on CLI 1.0.115-7 and the name form is bare `name`, so no fallback revision was needed.
- The pre-launch inventory ignores `_common` (a shared directory with no `SKILL.md`, not a skill); the B build derives the 15 disabled skills from directories that hold a `SKILL.md`.
- `completion_claim_source` is now stored only on the claim object (the duplicate candidate-level key is gone); the claim also records `raw_sha256` of the unsanitized summary. Earlier receipts keep the old shape.
- Under `--profile b`, `--profile-inventory` returns a blocked record instead of raising when the build or the disable step refuses.
- Not done: no smoke, trial or candidate run; the paired-run rows stay not-run. No DoD box is ticked and AC 2 and AC 4 are not claimed.

Offline-increment reconciliation (December 3, 2026; reviews of the offline subset only):
- Review ranges: compliance r2 reviewed `8cc52263..654d84e0` plus the round-1 working-tree fixes (since committed as `9e5a4ea5`). Craft r1 and arch r1 reviewed `8cc52263..9e5a4ea5`. Reconciliation r1 returned needs-changes (recorded in commit `0a76b249`); this block and tasks.md answer it, and round 2 follows these fixes.
- Reviews: compliance round 1 needs-changes (doc status, the missing tasks.md digest, the freeze row, a `start`-collision test; answered in `9e5a4ea5`), round 2 pass. Craft round 1 pass and arch round 1 pass, run in parallel rather than in sequence. All are isolated Opus 5.5 reviewers working from source only (no Scout index). Records: compliance and craft as of `bb21eba1` (`git show bb21eba1:docs/specs/125-v3-poc/reviews/slice-02-compliance.md`, and likewise `slice-02-craft.md`; the live-scope rounds later replaced those files, see Paid B milestone deviations), [arch](reviews/slice-02-arch.md). `check-reviews --stage REVIEWED` reports these passes as clear, but they cover the offline subset only, so the slice stays IN_PROGRESS.
- Not run, not passed: AC 2 and AC 4, the live parts of AC 3 (isolation and refusal controls on a real run) and AC 5 (freeze before held-out results are opened). B live modes refuse while `B_APPROVAL_REF` is `None`.
- Claim-capture details: in the null branch, the claim's `event_type` key is present with value `None` (`c3_driver.py:339`); it does not carry the type of the last `task_complete` event. When a whitespace-only summary falls back to `assistant.message`, the claim mixes two sources, because `success` still comes from the last `task_complete`.
- Under `--profile b`, preflight and transport probes don't apply the 15 skill disables (`pin_profile` runs only in live modes). This matches A.
- `--profile-inventory --profile b` returns a blocked record where profile `a` raises (see above).
- Logged nits, not fixed, so A's code path and receipts stay unchanged: the B refusal message still says "neither is set" although the digest is now pinned (`c3_driver.py` near 969); `test_a_missing_or_start_collision_refuses` only covers a missing A; an existing B directory is checked by digest but not for read-only mode, and a non-directory there raises a raw `OSError`; the `profile` parameter in `run_trial` is later rebound; the `a_cache` default is computed in two places; callers repeat the `_snapshot`/`snapshot_plugin` branch and pass ad-hoc profile kwargs; B's constants are split between `c3_driver.py` and `c3_profile.py` (`B_ALLOWED`); for B, the G-B1 line sets `plugin_snapshot_sha256` twice (`c3_driver.py` 1064 then 1067) with no comment on why A and B differ (craft delta nit). The null `plugin_snapshot_sha256` for B was fixed under the pre-live gate G-B1 in [tasks.md](tasks.md#ordered-work). G-B1 covers only that field. All eight logged nits above stay deferred and are outside G-B1. (Superseded in part: the activation delta fixed the refusal-text nit; see Paid B milestone deviations.)
- Beyond section 5's minimal driver change: the B approval gate (a separate `B_APPROVAL_REF`) and the `--profile-inventory --profile b` blocked-record behaviour. Both are logged. The leanness sweep found no other over-build.
- Unchanged frozen bytes: the B digest `d0a21391…`, the start text sha `e557c124…` and the four A hashes (receipt, patch, profile inventory, prompt) were re-derived and match. No prep or reviewer usage was exposed by the host (null, not zero).

### G-B1 pre-live driver revision (offline)

A small driver revision before any live B run. In the `--profile b` branch of `profile_inventory()`, the top-level `plugin_snapshot_sha256` is now set from the verified `tree_digest`. A's path and results are unchanged. One focused test covers it; the implementer saw it fail before the fix (`AssertionError: None != 'bbbb…'`) and pass after. That red run was observed in the session, not kept as a repo artifact. No receipt was regenerated, and the B digest, the `start` sha and the plugin bytes are unchanged. `c3_driver.py` sha256: `eee3f0849d75613c39d8d8ec7f8d94810c353947d9749cfb1450304b11183000`.

The code delta is `390e74f3..2786125d`. The later commits up to this one are doc and review-record only. The coordinator checked the driver sha256 and that `evidence/`, `profiles/` and `c3_prompts/` are unchanged in the range; the isolated reviewers could not hash files. Delta reviews: compliance pass, craft pass, reconciliation pass (records at `bb21eba1`: `git show bb21eba1:docs/specs/125-v3-poc/reviews/slice-02-<pass>.md`). No arch delta was run: a one-line field fix inside an existing branch does not change module boundaries.

### Reconciliation sweep (offline increment)

Checked with `git diff --name-only 8cc52263 HEAD`. Slice-01 files and the trial claim sidecar in that range belong to the closed 125-01 record and are excluded.
- `experiments/v3-poc/c3_driver.py`: updated (`--profile`, B build, B approval gate, claim-capture fixes). G-B1 fix: B inventory top-level `plugin_snapshot_sha256` from `tree_digest`. The logged nits stay deferred, outside G-B1.
- `experiments/v3-poc/c3_profile.py`: updated (B allowed set, B build helpers).
- `experiments/v3-poc/c3_proxy.py`: updated (stale "provisional" comment fixed).
- `experiments/v3-poc/profiles/b/start/SKILL.md`: updated (new, frozen text, sha unchanged since the freeze).
- `experiments/v3-poc/test_q5_driver.py`: updated (focused B and claim tests; G-B1 test for the B inventory field, with A still null).
- `experiments/v3-poc/README.md`: updated (stale wording at line 108 fixed).
- `docs/specs/125-v3-poc/evidence/c3/profile-inventory-b.json`: updated (new B receipt, offline, not edited since).
- `docs/specs/125-v3-poc/plan.md`: updated (freeze record agrees with tasks.md P10).
- `docs/specs/125-v3-poc/tasks.md`: updated (P8-P12, next action, gate G-B1).
- `docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md`: updated (this log).
- `docs/specs/125-v3-poc/reviews/slice-02-*.md`: updated (spec, compliance, craft, arch and reconciliation records).
- `docs/specs/README.md`: updated (status board, regenerated by `workflow.py status-board`).
- `docs/inbox.md`: no-op, unchanged in the range. Nothing new to park.
- `docs/refinement-todo.md`: no-op, unchanged. Nothing new to park.
- `docs/memory/`: no-op, unchanged. Not written by the implementer; memory-sync owns it.
- `CHANGELOG.md`: no-op, unchanged. The change is experiment-local with no product impact.
- `docs/decisions/README.md` (ADR index): no-op, unchanged. No ADR impact.

### Reconciliation sweep (paid B increment)

Checked with `git diff --name-only bb21eba1 HEAD`.
- `experiments/v3-poc/c3_driver.py`: updated (`B_APPROVAL_REF` set; refusal text names the required reference). sha256 `56258935…7fa79fa7`. The receipt label at line 1029 still names 125-01b; deferred and disclosed.
- `experiments/v3-poc/test_q5_driver.py`: updated (the B approval-gate test; the older digest-only test pins `B_APPROVAL_REF=None`). Module run: 196 OK, 0 skips.
- `evidence/c3/smoke-b-*.json`, `smoke-b-*.patch` (empty), `trial-b-*.json`, `trial-b-*.patch`: updated (new, immutable receipts of the single smoke and trial).
- `evidence/c3/b-comparison.md`, `b-blind-packet-build.py`, `b-exposure-count.py`: updated (new comparison record and its reproducible methods; the packet builder reproduces sha `7184197a…`, the exposure script reproduces A 64 / B 86).
- `reviews/slice-02-b-activation-review.md`: updated (new activation review). `slice-02-compliance.md`, `slice-02-craft.md`: replaced, not appended (`record-review` rewrites the file). They now hold only the live-scope rounds 1-2 with verbatim envelopes; the offline-subset and G-B1 delta records remain at `bb21eba1`. `slice-02-reconciliation.md`: replaced the same way by this increment's reconciliation rounds 1-3 (r1, r2 needs-changes; r3 pass); the G-B1 reconciliation record remains at `bb21eba1`.
- `plan.md`: updated (step 4 activation record in the freeze section).
- `tasks.md`: updated (approval record, L1-L8, the 125-02 status row, the header).
- `slice-02-thin-h02-comparison.md`: updated (status, verification, DoD, live deviations, this sweep).
- `docs/specs/README.md`: deferred to close-out; regenerated by `workflow.py status-board` after DONE (the Close-out checkbox below).
- `docs/inbox.md`, `docs/refinement-todo.md`, `docs/memory/`, `CHANGELOG.md`, `docs/decisions/README.md`: no-op, unchanged. The result is experiment-local with no product or ADR impact; the deferred nits (seven offline nits plus the 125-01b label, eight in total) stay listed in this slice.
- 125-01's closed record: unchanged.
- Leanness: the only code change is the approval constant, the refusal string and one test. No new mechanism was added for the live run.

### Close-out (post-DONE)

- [ ] Regenerate the status board, preserving Notes, and update tasks.md.

**Anti-horizontal-phasing check:** The profile is usable on a complete H02
replay and produces a comparison, rather than only a new prompt/template.
