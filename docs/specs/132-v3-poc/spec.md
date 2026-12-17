---
status: DONE
release: jig-v3
skill:
use_cases: []
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on first use and link the term to docs/memory/glossary.md (or jig's lexicon). See docs/workflow.md "Self-defining vocabulary". -->

# Spec 132: v3 proof of concept — skills plus a small checker

> Reserved on 2026-12-09 via `workflow.py new --no-push` (local provisional; not yet
> on `origin/main`). Numbers 125–131 are held by archived or unpushed branches, so
> this spec skips to 132. Release-level framing: [jig v3 release plan](../../releases/jig-v3.md)
> (scopes 1–3). Lives on branch `v3-poc`, which was reset to `origin/main` 6ec0d264
> (v2.18.1); the previous tip is kept as tag `archive/v3-poc-2026-12-08` (cef0de4e).

## Summary

**What changes.** v3 keeps jig's opinions: specs with acceptance criteria (ACs),
vertical slices, independent review, executed proof and recorded decisions. It
replaces most of the machinery with:

- a few short skills;
- one small checker program (the "kernel");
- host hooks and CI (continuous integration) that run the checker at fixed points, so
  the agent can't skip it.

Status lives in git (commit trailers and spec files), not in a separate state machine.
The host handles orchestration, sessions, worktrees and code review.

**Why.** On `origin/main` 6ec0d264, about 45.4K non-test lines under `skills/`
(7.9K of them SKILL.md), 12.5K under `scripts/` and 10.6K under `hooks/` support a
workflow that agents often skip. In Stage 1 the v2 bug-fix skill loaded 0/4 times with
a natural prompt (0/8 across both arms). In Stage 2 the reduced arm did the work but
recorded its evidence in the commit only 6/8 times. Checks that run only when the
agent decides to call them are weak checks.

**Main tradeoff.** v3 drops some v2 protections: claims and reservations, the entry
gate, fetch-freshness nudges and the 9-state lifecycle. It relies on PRs, branches and
the host instead. Review stays an attested claim, as it already is in v2. Teeth (proof
that a test catches the bug) becomes stronger than v2 because CI re-runs it (owner
decision, 2026-12-09).

**The POC tests one hypothesis:**

> On representative work, v3 (index + ~4 short skills + a kernel, hook shims and
> templates totalling under 2K lines, enforced by hooks and CI) gives the same judged
> quality as v2, records valid evidence at least as reliably, and catches the same
> seeded faults. It does this with a large, measured drop in code, instruction text
> and artifacts.

It does not prove adoption benefits, long-horizon or multi-session safety, migration,
Codex parity or the add-on skills.

## Overview

### 1. Target architecture

| Layer | v3 | Replaces in v2 |
|---|---|---|
| **Index** | One always-loaded block (≤ 8 KB), injected by a `SessionStart` hook: the workflow in ~15 lines, when to use each skill, and the kernel commands. Always-loaded because skills often don't trigger: Vercel eval (index 100% vs auto-triggered skills 53–79%) and Stage 1 (0/8). | The long hot-cache primer, skill routing, `orient` |
| **Core skills** (≤ ~150 lines each) | `spec` (spec, slices, ACs, assumptions, optional frame critique) · `build` (TDD on one slice) · `fix` (diagnose → failing test → fix → teeth) · `review` (independent reviewer prompt using the host's reviewer: Copilot `code-review` agent, a Claude read-only subagent or `/code-review`) · later `decide` and `adopt` | 20 skills, ~7.9K SKILL.md lines; `spec-workflow` alone is 1,215 lines of SKILL.md and ~8K total |
| **Add-on skills** (opt-in, prose only) | vision, reframe, analyze, clarify, contracts, explain, arch/security/pr review baselines | Same skills, off the core path and without helpers |
| **Kernel** (`jig` CLI, Python stdlib, one package, target ≤ 1.5K non-test lines) | `jig teeth` (red on base by assertion, green on HEAD, fresh-main verdict; ported from `tdd.py --base`) · `jig check` (trailers present and well-formed; teeth re-executed in CI) · `jig scan` (secret patterns; ported from `jig-secret-scan`) · `jig lint` (spec/slice structure) · `jig status` (board printed from files, never stored) | `workflow.py`, `review.py`, `bug.py`, `land.py`, `_common/*`, state files, the stored board |
| **Enforcement points** | End-of-turn hook (Claude `Stop`, Copilot `agentStop`) runs `jig check --turn`: code changes without valid evidence block the stop and the agent gets another turn. **Bounded:** after 8 consecutive blocks Copilot ends the turn anyway, a timed-out hook lets it end, and repo hooks need workspace trust and can be disabled. `PreToolUse` deny runs `jig scan`, the destructive-command floor and the protected-path deny. A required CI check runs `jig check --pr` and re-runs teeth; it is the only hard backstop. No `commit-msg` hook (it would duplicate CI). | Agent-called gates in `transition`, the entry gate, 16 hook scripts |
| **State** | Trailers: `Jig-Spec: NNN-NN` or `Jig-Bug: <ref>`, `Jig-Teeth: …` (printed by `jig teeth`), `Jig-Review: <verdict> tree:<tree-sha> <reviewer> covers:<id>[,<id>…]`. **Review is bound to a tree, not a commit:** `jig check` rejects a non-`pass` or `escalate` verdict, and rejects the review unless the reviewed tree equals the HEAD tree apart from `status:` frontmatter lines in spec/slice files (any other spec edit, e.g. to ACs, makes it stale). **One checked review per PR:** the latest `Jig-Review:` must bind the HEAD tree and its `covers:` must list every slice (or the bug) that became `done` in the PR; per-slice reviews during the build are encouraged by the skills but not checked. The normal flow is commit → review → `git commit --amend` to add the trailer; amend keeps the tree, and any later code change makes the review stale. **Base** for teeth and for "in this PR": `JIG_BASE` if set, else `git config jig.base` (the harness sets both to the pinned fixture commit, in case hook processes don't inherit the environment), else the merge-base with `@{upstream}` or `origin/<default>`; in CI, the PR base ref. If no base resolves, `jig check` fails closed and names `JIG_BASE`. Checked on the PR head before merge; squash merges must copy trailers into the squash body (probed in 132-01). Spec files carry `draft` / `ready` / `done`; `jig check --pr` verifies evidence only for slices that became `done` in this PR (merge-base..HEAD), so slices landed earlier are not re-checked. | 9-state lifecycle, `claimed_by`, `refs/claims`, `reviews/*.md` verdict files, bug records, status board file |
| **Packaging** | One source tree shipped as **one plugin** (skills + plugin hooks). Plugin hooks stay eligible under strict managed settings. Copilot's PascalCase `PreToolUse` gets Claude-format payloads, to be verified (the bug 047 lesson); any payload shim counts in C1. Codex reads `.agents/skills` (probe only). | 3 generated host trees (410 files under `hosts/`) and the build/drift scripts |
| **Host owns** | Orchestration and subagents, sessions/worktrees (Copilot app sessions, PRs), code review UI, memory, usage/telemetry | Claims/reservation stack, session-plan, telemetry/usage/skill-trace/context-check hooks |

**Proof model, stated plainly.**
- **Teeth (bug fixes):** CI re-executes it against a base it computes itself (the
  PR merge-base), ignoring the base named in the trailer, so the proof does not
  depend on the agent being honest (stronger than v2). The trailer names the test. Where no runnable test environment exists in CI, teeth
  falls back to attested, and that is disclosed.
- **Review:** that a review happened and passed stays an attested claim, the same as
  v2's `record_review`. What *is* checked is that the claimed review covers the final
  code (tree binding above). It can be strengthened later by requiring a GitHub PR
  review.
- **Feature TDD:** attested, as in v2's per-slice TDD. There is no teeth trailer for
  feature slices: a new feature's test usually fails on base because the code does
  not exist yet, so "red by assertion" does not apply. Feature tests must pass in CI
  like any test.
- **Secret scan:** deterministic, at both the hook and CI.
- **Hooks:** can be turned off locally (`disableAllHooks`), so CI is the real
  backstop. Hooks improve the in-session experience.

### 2. Keep / combine / remove map (from v2)

| v2 piece | v3 fate | Outcome it protects | How it stays checkable |
|---|---|---|---|
| Bug teeth (`tdd.py`, `bug.py` teeth) | **Keep, shrink** → `jig teeth` | A fix comes with a test that actually catches the bug | Kernel tests; CI re-run |
| Review-evidence gate (`review_evidence`, 1,045 lines) | **Replace** → `Jig-Review:` trailer + `jig check` | Independent review happened, passed, and covered the final code | CI rejects non-pass and escalated verdicts, and verdicts whose reviewed tree differs from the final code; that the review happened is still attested, same as v2. **Dropped:** the owner-review reopen rule; accepted risk. |
| Secret scan hook | **Keep** → `jig scan` + hook + CI | No secrets committed | Seeded-fault tests |
| spec_lint / check-board | **Combine** → `jig lint` / `jig status` (no stored board) | Specs stay well-formed; status visible | Kernel tests |
| 9-state lifecycle, `transition`, claims, `refs/claims` CAS, start-collision guards | **Remove** (host sessions + PRs; `jig status` derives) | No duplicate or concurrent work (ADR-0045/0058) | **Accepted risk, mostly uncovered.** Teeth's "base fails but main passes" verdict catches only work already merged to main (Stage 2 bug 3). Concurrent work on one slice is not caught; open PRs are the only signal. |
| Destructive-command floor (`copilot_permissions_floor.py`) | **Keep** as a `PreToolUse` deny | No unattended destructive commands | Seeded-fault test + live probe |
| `jig-spec-gate.sh` (protects `docs/conventions.md`) | **Keep** as a protected-paths deny in the same hook (ADR-0011) | Rules files aren't silently rewritten | Seeded-fault test |
| Copilot payload adapter (bug 047) | **Keep if needed** (only if probes show payloads differ) | Hooks see correct tool input on every host | Deterministic probe |
| Entry gate, git-freshness, context-check, semantic-index, telemetry, skill-trace, decision-capture hooks | **Remove** (or later add-on) | Nudges, not guarantees | None needed: no guarantee is lost |
| Frame-critique gate, owner-review gate, richer-skill candidate selection | **Combine into skill prose** | Bad framing caught early; owner try-out | Attested in the review trailer |
| Reconciliation checklist + deviation log | **Shrink** → "what changed vs plan" in the PR body, prompted by `build` | Docs match what shipped | Reviewer prompt |
| ADR workflow, lightweight decisions | **Keep as prose skill `decide`** (later) | Hard-to-reverse choices recorded | `jig lint` on ADR frontmatter |
| scaffold-init, migrate (9.3K lines) | **Replace** → `adopt` (later, not POC) | Easy setup | Later phase |
| 3 host trees + build/drift scripts | **Remove** → one tree | Same skills on every host | Host probes |
| Tests that pin SKILL.md text | **Replace** → behaviour evals (the POC harness) | Skills keep working | POC runs |
| Governance plane (CODEOWNERS, protected-path CI) | **Keep as add-on templates** | Autonomy safety | Unchanged |

### 3. Workflow, v2 vs v3

**Bug fix.** v2: bug record, six or more `bug.py` transitions, review prompts from
`review.py` plus a candidates step, verdict files, closure gates, board regeneration
(about 9 helper calls and 3–6 artifacts). v3: the index tells the agent the rule →
`fix` skill → `jig teeth` once (prints the trailer) → host reviewer → commit with
trailers → the end-of-turn hook refuses "done" without them → CI checks the trailers
and re-runs teeth. One kernel call, zero extra artifacts.

**Feature.** v2: reserve a number (push), spec/slice files, frame review, `transition`
×6, four review passes with recorded files, reconciliation sections, board. v3: spec
file with slices and ACs, `build` per slice (TDD, attested), host review, commit with
`Jig-Spec:` and `Jig-Review:`, slice marked `done` (`jig check` verifies the evidence
exists for slices marked `done` in this PR). No teeth trailer for features (§1).

### 4. Comparison design

**Harness (reused, disclosed modification).** The Stage 1/2 harness
(`jig-stage1-evidence`: `run_s2.py`, `inspect_v4.py`, packet/judge scripts, rubrics;
~900 lines) and fixtures (`jig-stage1-fixtures`, 4 bugs, pinned SHAs). It runs every
arm as a plugin with `COPILOT_PLUGIN_DIR_ONLY=true`, `--no-custom-instructions` and
`--max-autopilot-continues 8`; v3's index therefore comes from the `SessionStart`
hook. Both arms keep identical flags. **Confound, disclosed:** `--no-custom-instructions`
also suppresses a repo's always-loaded primer (v2's scaffolded hot cache). The Stage 1
v2 activation baseline (0/4) ran this way, so it reflects v2 without its primer; A1a
is therefore read as an absolute v3 bar, with the v2 number as context only. An unscored load check per arm confirms the
index, skills and hooks load before any scored run; if plugin delivery can't load
them, both arms install into the fixture and relax the same flags.

**Run matrix** (Copilot CLI, Sonnet 5.5 high, fresh `COPILOT_HOME`, per-run cap 100
credits):
- **Bugs:** v3 × 4 bugs × 2 reps = 8 runs, natural prompt. v2 quality baseline = the
  reused Stage 2 A runs on build 6ec0d264 (explicit prompt; disclosed). The bug
  comparison is a **no-regression floor only** (Stage 2 rubric was at ceiling). v2
  activation baseline = the reused Stage 1 v2-arm runs (natural prompt, 0/4).
- **Features (decisive for quality):** 2 tasks × 2 arms × 2 reps = 8 runs. v2 gets
  the explicit prompt ("Use the spec-workflow skill to …"); v3 the natural prompt.
  Disclosed; it favours v2.
- **Ablation (do the in-session hooks earn their place?):** a third arm, "v3-lite":
  the same index and skills with `jig` available as a command, but no end-of-turn or
  `PreToolUse` hooks and no CI feedback. 4 bugs × 1 rep = 4 runs, natural prompt,
  scored post hoc on row L's trailer-independent outcome (`jig check --pr` and A1a
  reported alongside, not decisive) and the bug rubric. This is the owner's "skills
  only" question in miniature.
- **Probes:** about 4–5 live smoke runs (132-01).
- **Judges:** blinded Opus, a fresh pair per task × rep: 4 bug pairs × 2 reps + 2
  feature tasks × 2 reps = 12 pairs.

**Budget estimate.** About 25 runs × ~25–40 credits ≈ 625–1,000 credits, plus 12 judges.
Proposed cumulative stop: 1,050 credits, checked between runs (per-run caps are soft;
worst-case overshoot up to 100). Stage 2 observed 11.95–41.89 credits per run.
**Unknown, not zero:** judge cost, build work, the gate review and coordinator turns.
Scored runs need a separate owner budget approval.

### 5. Acceptance thresholds (fixed before any run)

| # | Measure | Pass bar |
|---|---|---|
| Q1 | Blinded judged quality | v3 has no more critical misses than v2 across all tasks, and is at most one rubric item below v2 on at most one task |
| E1 | Evidence integrity | At least 7/8 v3 bug runs and 4/4 v3 feature runs end "done" **and** pass `jig check --pr` with no human help. A turn ended by the 8-block override counts as not done. **0** runs where re-running teeth contradicts the recorded evidence. v2 rate reported alongside, measured by v2's own completion evidence (bugs: the Stage 2 s5 label; features: slice reached `DONE` via `transition` with its recorded review files). |
| A1 | Workflow followed without naming the skill | **A1a**: v3 runs `jig teeth` before its first stop attempt in ≥ 6/8 bug runs (v2 natural-prompt baseline 0/4). **A1b**: runs that comply only after a hook block are reported separately. |
| P1 | Protection | 100% of seeded faults caught by kernel tests. Each live probe fires on Copilot CLI. Any probe that can't fire is listed as a named risk, never passed silently. |
| C1 | Code (measured on the tree) | Everything v3 adds (kernel + hook scripts + shims + CI/plugin templates, non-test) ≤ 2,000 lines. The v2 code it replaces is measured separately at POC start (code and prose reported apart). |
| C2 | Instruction text | v3 skills + index for these workflows ≤ 25% of the v2 SKILL.md text they replace |
| C3 | Artifacts per task | v3 ≤ 1 non-code artifact per task (the spec file for features; none for bugs) |
| L | Hooks-layer value (ablation) | No pass bar; pre-registered reading. **Paired** per bug: v3 rep 1 vs the v3-lite run (4 pairs). Outcome per run, independent of trailers: the evaluator re-runs the diff's new or changed test itself against the pinned base (red on base by assertion, green on HEAD) **and** the transcript shows a reviewer was actually invoked. Each v3 hook block is classified by cause: **substantive** (no `jig teeth` run, teeth red or contradicted, no review performed) or **overhead** (format, sequencing, stale tree), mechanically: `jig check --turn` prints a stable reason code per block, and the code→class map is fixed in 132-01 before any run. A substantive block counts as a catch only if the run's *next* trailer-independent result after it is a pass. Uncommitted changes at the end of a run are scored from the working tree (the outcome, not the commit ritual). The hooks layer is **shown to earn its place** if v3 wins ≥ 2 of 4 pairs on the trailer-independent outcome, **or** there are ≥ 2 substantive catches across the 8 v3 bug runs. Overhead blocks are reported as layer cost. Otherwise the ADR says the layer's value over skills + index is **not shown**. CI's value is not tested live (Risks); it rests on deterministic tests and teeth contradictions. |
| X | Cost, wall time, kernel/helper calls | Reported, no bar. Unknown usage is null, not savings. |

**Kill criteria** (stop and report; don't tune and re-run):
- Q1, E1 or C1 fails. C1 alone failing is a no-go for the "smaller" claim; it is
  reported, not waived.
- End-of-turn blocking doesn't work on Copilot CLI and no CI-only design meets E1.
- The v3 additions need more than 3K lines to pass P1.

### 6. Where the POC code lives

A top-level `v3/` directory on branch `v3-poc`, so v2 stays intact for comparison.
Not merged to `main`. The go/no-go ADR's claim is bounded by what was measured: a go
means "v3 is a sufficient, smaller replacement for v2 on these paths", and whether the
in-session hooks are needed is decided by row L, not assumed (CI is not exercised live). After a go, the release
plan's scopes 4–5 become new specs and an architecture ADR decides what v3 supersedes (ADRs 0014, 0023, 0037, 0045 and 0058
are the expected candidates). Draft spec 131 / ADR-0074 (reduced bug-fix workflow,
unmerged branch `spec-reduced-bug-fix-workflow`) is superseded by this spec; its ideas
feed the `fix` skill.

## Assumptions

- **A-1.** Copilot CLI `agentStop` / `Stop` hooks can block a stop and force another
  turn, capped at 8 consecutive blocks; a timed-out hook lets the turn end. Source:
  docs.github.com/en/copilot/reference/hooks-reference (fetched 2026-12-09). Probed
  live in 132-01.
- **A-2.** Copilot delivers Claude-format payloads to PascalCase `PreToolUse` hooks.
  Unverified (bug 047 showed payload shapes can differ); probed deterministically in
  132-01.
- **A-3.** A plugin `SessionStart` hook can inject the index under
  `--no-custom-instructions`. Unverified; the 132-01 load check decides, with the
  fixture-install fallback in §4.
- **A-4.** Commit trailers survive a squash merge only if copied into the squash body.
  Probed on a throwaway sandbox PR in 132-01.
- **A-5.** Codex reads `.agents/skills` from cwd up to the repo root. Codex docs via
  web search, 2026-12-09; file-level check only, no live run.
- **A-7.** Binding review to a tree hash (not a commit SHA) survives the normal amend
  flow, and an agent can follow commit → review → amend without extra stop-hook
  blocks. A squash commit's tree equals the PR head tree only when the branch is up
  to date with base, so the binding is checked on the PR head before merge only;
  no post-merge re-check on `main`. Deterministic tests in 132-01 (amend, squash of
  an up-to-date branch, later code change) and 132-02 (two slices in one PR); the
  live smoke run records the actual sequence and whether a reviewer actually ran.
- **A-6.** Stage 2 A runs on build 6ec0d264 are a valid v2 bug baseline for v3 runs
  made later on the same fixtures and model. Disclosed as reused.

## Open owner decisions

1. **CI teeth job** — **decided yes** (2026-12-09).
2. **Branch reset** — **approved** (2026-12-09); archive tag pushed, the force-push is run by the owner.
3. **Accept the named risks:** concurrency guards removed (only already-merged work is
   caught); the owner-review reopen rule dropped; review stays attested; per-slice
   review is advisory (only one review per PR, at HEAD, is checked). **Accepted**
   with the owner's spec approval (2026-12-09).
4. **Scored-run budget** (cumulative stop at 1,050 credits, including the 4-run
   ablation arm, plus unknown build and judge
   cost). Approved by the owner 2026-12-09 (judge cost stays separate).

## Risks and unknowns

- **Small samples.** n = 2 reps per cell, so the POC is directional. Stage 2 judges
  scored at the ceiling, which is why the feature rubrics are harder.
- **End-of-turn hooks are bounded, not absolute** (A-1). E1 counts such turns as not
  done.
- **CI teeth re-run needs a runnable test environment.** Otherwise attested, disclosed.
- **The always-loaded index costs context every turn.** Measured, not assumed.
- **Removed concurrency protections are an accepted risk,** not proven unnecessary.
- **No adopter data.** The POC uses jig's own fixtures.
- **E1 cannot separate close designs.** At n = 8, 7/8 vs Stage 2's 6/8 is one run;
  E1 is a floor, and row L carries the "is the layer needed" question.
- **E1 is scored by v3's own checker,** which v3's hook also pushes toward. That is
  why row L compares v3 and v3-lite on a trailer-independent outcome instead.
- **Rubric author bias.** Feature fixtures and rubrics are written in 132-02 by the
  v3 implementer; the 132-03 gate reviewer checks them for arm neutrality and they
  are frozen (hashes recorded) before any run.
- **CI enforcement is not exercised live in the POC.** Runs score `jig check --pr`
  locally on run outputs; the CI template is covered only by deterministic tests.
- **Tree-bound review costs a re-review after updating from main.** A merge or rebase
  from main changes the tree, so the review goes stale and must be redone. Not hit in
  the POC; a real cost under "require branches up to date", for the ADR to weigh.
- **The tree check does not prove a review ran.** An agent can write a trailer for
  HEAD's tree without reviewing; review stays attested (§1). The smoke run and row L
  record whether a reviewer was actually invoked.

## Alignment review (2026-12-09)

Before this spec existed, the same design (then `.jig/v3-plan.md` on branch
`jig-simplification-reboot`, commit 752b7242) went to a fresh read-only Opus 5.5
reviewer given only the goal, the reboot charter and the plan. Verdict:
**ALIGNED-WITH-FIXES**, 10 findings, all applied: plugin delivery with identical flags
and an unscored load check; corrected 0/4 activation baseline and split A1; explicit
prompt for the v2 feature arm; named destructive floor, spec-gate and payload adapter;
CI teeth surfaced as a decision; 8-block cap counted as not done; concurrency coverage
downgraded; review trailer with verdict and SHA plus faults and a squash probe; bug Q1
as a floor with harder feature rubrics and 12 fresh judge pairs; a cumulative budget
stop with unknown costs named; C1 counting every addition as a kill criterion.

## Frame critique (2026-12-09)

Fresh read-only Opus 5.5 frame-critique per slice (`review.py frame-critique`): all
three **needs-changes**, all findings applied before re-review:
- 132-01: review evidence was tied to "a SHA in branch history" (any ancestor passed;
  amend broke honest work) and CI might trust the trailer's teeth base. Fixed: tree
  binding (A-7) and CI-computed merge-base.
- 132-02: bug-style teeth ("red by assertion") contradicts feature TDD, where code is
  missing on base; and `done` scope after squash. Fixed: no feature teeth trailer
  (attested TDD, §1); `done` checked only for slices flipped in this PR.
- 132-03: a v3-vs-v2 comparison cannot show the hooks + CI layer is needed over
  skills + index. Fixed: v3-lite ablation arm, row L with a pre-registered reading,
  ADR claim bounded; primer confound and rubric bias disclosed; v2 E1 measure stated.

Round 2 (re-review of the same reviewers): 132-01 **pass** with notes (base resolution
outside a PR; re-review cost after updating from main; tree check doesn't prove a
review ran). 132-02 and 132-03 **needs-changes**: tree binding broke multi-slice PRs and
excluded all of `docs/specs/**` (ACs could change after review); row L would count
trailer-ritual blocks as catches and compared unequal arm sizes. Fixed: base resolution
rule (`JIG_BASE`, fail closed); one checked review per PR with `covers:`; only
`status:` lines excluded; row L paired, trailer-independent outcome, blocks classified
substantive vs overhead, scoped to hooks; A-7 limited to pre-merge.

Round 3: all three **pass**. Notes applied: slice-01 AC 2 aligned with §1 (status-only
exemption, `covers:` checked); `git config jig.base` fallback in case hooks don't
inherit `JIG_BASE`, verified in the smoke run; block reason codes and the "catch"
rule made mechanical; uncommitted work scored from the working tree; §4/Risks wording
aligned with row L; per-slice review listed among risks to accept.

## Decomposition

SPIDR (Spike / Paths / Interfaces / Data / Rules), split on **Paths**: each slice
carries one user path end to end through all four layers (index, skill, kernel,
enforcement), so no slice is "just the kernel".

- **Paths:** bug fix (132-01) and feature (132-02) are separate end-to-end paths. The
  bug path goes first: it is the thinnest and retires the riskiest assumptions
  (enforcement without agent-called gates, A-1 to A-4).
- **Spike:** the comparison (132-03) is a timeboxed investigation whose outcome is a
  go/no-go ADR.
- **Interfaces / Data / Rules:** not split further. The trailer format is shared and
  owned by 132-01; 132-02 extends it with `Jig-Spec:`.

## Slices

- [132-01 — Bug-fix path on v3](slice-01-bug-path.md)
- [132-02 — Feature path on v3](slice-02-feature-path.md)
- [132-03 — Comparison runs and go/no-go](slice-03-comparison.md)
- [132-04 — Safeguard hardening (secret scan and CI gate)](slice-04-safeguard-hardening.md)
- [132-05 — Claude Code and Codex host parity](slice-05-host-parity.md)
- [132-06 — Host-harness leverage](slice-06-host-harness-leverage.md)
- [132-07 — A-4 squash probe and live CI gate](slice-07-a4-squash-probe.md)
- [132-08 — Installable v3 plugin beside v2](slice-08-installable-plugin.md)
