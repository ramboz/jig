---
status: Accepted
dependencies: []
last_verified: 2026-12-13
frame_review: true
---

# ADR-0075: v3 proof of concept — go/no-go

## Status

Accepted (2026-12-09)

## Owner decision

2026-12-09: **conditional go.** Owner's words: "I'd say we need to fix the secret check
bypass, and for CI checks… can't we run it from the main head so it cannot modify its own
gate in the PR maybe? we also need claude hosts parity. codex would be great as well if we
can." In plain words, four conditions: (1) close the commit secret-check bypass, (2) run
the CI checker from the base so a PR cannot edit its own gate, (3) Claude host parity,
(4) Codex parity if feasible. Follow-ups: slice 132-04 (conditions 1 and 2, built and closed `DONE`
after a cross-review fixed its scan gaps; see risks 7, 8, 15) and slice 132-05 (conditions 3 and 4). Status stays Proposed.

2026-12-09: **Accepted: go on direction (Option A).** Owner's words: "yes, do the
rewording and approve it." v2 is not removed until (1) the A-4 squash-merge trailer
probe passes on a throwaway repo and (2) one live CI run with the required `jig-check`
check and CODEOWNERS enabled passes. These are removal gates, not new scoring bars added
after the runs. Option B as written (bug-path-only, or go only once open probes pass)
was not chosen: the feature path met every bar, and the conditional-go fixes (slices
132-04..06) are done. v3 is built out on the dedicated `v3-poc` branch; the owner will
install it as a Copilot plugin from that branch and compare v2/v3 by toggling the plugin
or by running two profiles in parallel. The follow-on architecture decisions are in
[ADR-0076](adr-0076-v3-architecture.md).

## Context

Spec 132 built v3 on branch `v3-poc` and compared it with v2 against acceptance bars and kill criteria fixed before any scored run. v3 is an always-loaded index, four short skills, a small `jig` checker, two hooks and a CI template. Spec 132 §5 set the bars and §6 bounds what a go may claim.

**Plain-language summary.**
- **What changes.** If accepted, the owner commits to v3 as the direction: a smaller
  replacement for v2's bug-fix and feature paths. Follow-on specs and an architecture
  ADR then decide what is actually removed.
- **Why it matters.** v3 matched v2's judged quality (Q1). Completion: v3 12/12 on its
  own check; v2 5/8 bugs, 0/4 features (all at the cap). v3 did this with 761 lines of
  code and 12–18% of the instruction text it replaces.
- **Main tradeoff.** The POC never showed that the in-session hooks add value over
  skills + index alone (row L: "not shown"). Forced probes showed the safety paths fire
  live, with named risks: a secret committed by a single compound shell command gets
  through, and known unprobed shell forms bypass the scans. The end-of-turn block works
  on the main agent but is not a hard stop: the session ended at the run's
  `--max-autopilot-continues 8` limit (9 blocks), not because jig released it.

**What was run** (slice 132-03, Copilot CLI, Sonnet 5.5 high):
- **v3:** 4 bugs × 2 reps and 2 features × 2 reps, natural prompt.
- **v2:** 2 features × 2 reps with the explicit skill-naming prompt. The v2 bug baseline
  is the reused Stage 2 A runs.
- **v3-lite ablation:** 4 bug runs with no end-of-turn or `PreToolUse` hooks.
- **Judges:** 16 blinded Opus judges (12 v2/v3 pairs + 4 lite singles). Every verdict was
  saved before the label key was opened.
- **P1 probes:** 6 unscored forced probes of the safety paths (`PROBES-s3.md`).
- **Cost:** 876.16 / 1,050 credits (841.61 runs + 34.55 P1 probes).

Evidence lives in the `jig-stage1-evidence` repo at `663fb89`: `JUDGE-s3.md`
(judging, unblinding, the per-bar table), `PROBES-s3.md` and `probes-s3/` (the P1
probes), `RUNS-s3.md`, `scored-s3/summary-mechanical.json`, `scored-s3/c1c2.json` and
`judged-s3/`.

**Results against the pre-registered bars** (spec 132 §5):

| # | Bar | Result | Verdict |
|---|---|---|---|
| Q1 | v3 critical misses ≤ v2; ≤ 1 item below v2 on ≤ 1 task | 0 vs 0 critical misses; every item met by both arms on all 6 tasks (gap 0.0) | **Pass** |
| E1 | ≥ 7/8 v3 bugs and 4/4 v3 features done + `jig check --pr`; 0 teeth contradictions | 8/8 and 4/4; 0 contradictions; 0 runs at the 8-block override. v2 (reported): bugs 5/8, features 0/4 | **Pass** |
| A1a | `jig teeth` before the first stop in ≥ 6/8 v3 bug runs | 8/8 (v2 natural-prompt baseline 0/4). A1b: 0/8 | **Pass** |
| P1 | 100% seeded faults caught; each live probe fires, and any probe that can't fire is a named risk | 101 kernel tests OK. Forced probes: main-agent stop block, destructive deny, secret on write and protected-file edit fire live; the pre-exec commit scan fires on a two-step commit; a compound write-add-commit command got through it (risk 7), now caught at Stop and in CI by 132-04; remaining unprobed bypasses are in risk 15. The Stop block is capped at 3 per loop (132-05), except `SECRET_COMMITTED`; the cap counter is agent-writable and verified on Claude Code only (risk 6) | **Met, with named risks** |
| C1 | v3 additions ≤ 2,000 lines | 761 (660 non-blank) | **Pass** |
| C2 | v3 skills + index ≤ 25% of the v2 SKILL.md text replaced | 12.2% full / 18.1% conservative | **Pass** |
| C3 | ≤ 1 non-code artifact per v3 feature, 0 per bug | 1 / 0 (lite 0) | **Pass** |
| L | hooks shown if v3 wins ≥ 2/4 pairs or ≥ 2 substantive catches | 4/4 ties, 0 wins, 0 catches; overhead: 8 spurious subagent blocks in the 8 v3 bug runs | **Not shown** |
| X | cost and calls, no bar | v3 bugs 19.48 cr / 89 s; v3 features 38.48 cr / 176 s; v2 features 100.59 cr (cap) / 348 s; judge cost unknown | Reported |

**Kill criteria:** none tripped.

| Criterion | Tripped? | Why |
|---|---|---|
| Q1, E1 or C1 fails | No | All three pass. |
| End-of-turn blocking doesn't work on Copilot CLI and no CI-only design meets E1 | No | Main-agent blocking works: the forced probe blocked the main agent 9 times, and each block sent it back for another turn. It is **not a hard stop**: the agent kept refusing, and the session ended at the run's `--max-autopilot-continues 8` limit (9 blocks); A-1's host 8-block cap was not isolated. The session ended with a block outstanding and the work uncommitted (disclosure d). The scored runs never needed a block: E1 was met without one. (The 132-01 AC 5 smoke block was a subagent block, not a main-agent one.) |
| v3 needs > 3K lines to pass P1 | No | 761 lines. |

### Disclosures that bound the reading

**(a) No v2 feature run reached DONE.** All 4 v2 feature runs stopped at the
pre-registered 100-credit cap before the slice reached `DONE`. Hidden tests passed in all
8 feature runs, v2 and v3 alike (f1 6/6, f2 8/8).
- **For Q1:** the judges compared v3's finished work with v2 code that v2's own process
  never took to DONE, scored from each run's final working tree. v2 may have produced
  more before review and reconciliation; equally, a process that cannot finish within
  the cap does not get credit for unfinished stages.
- **For E1:** v2's 0/4 reflects the cap, not code quality. It is reported alongside, as
  §5 requires, and does not enter the v3 bar.
- **Ceiling.** The feature rubric was at ceiling for both arms. In 8 of 12 pairs the
  judges called v2's tests broader (on f2, v2 also rejects NaN weights, which the task
  does not require). The rubric does not score test breadth, so a breadth gap would not
  show as a Q1 miss.

**(b) Start-state asymmetry.** v3 and v3-lite started from scaffold-free `v3_start`
fixtures; v2 started from the jig-scaffolded fixtures (slice 132-03 addendum item 5).
`v3_fixtures.py verify` showed source and tests byte-identical. The asymmetry cuts both
ways and was not measured. A1a is therefore an absolute v3 bar, with the v2 number as
context only.

**(c) Row L: the hooks layer's value is not shown.** All 4 v3-vs-v3-lite pairs tied on
the trailer-independent outcome. There were 0 substantive catches and 0 main-agent
blocks. The only blocks were overhead: 8 spurious subagent blocks in the 8 v3 bug runs
(see d).
- The judges agree: every v3-lite run met every bug-rubric item.
- v3-lite ran `jig teeth` unprompted in 4/4 runs.
- Per §5, this ADR states the layer's value over skills + index as **not shown**. That
  is not the same as shown worthless; CI was never exercised live either.

**(d) P1: met, with named risks.** None of these paths fired in the scored runs or the
132-01 smoke (whose only block was a subagent block). P1 asks whether a probe *can't*
fire, not whether it happened to fire, so each path was forced in an unscored probe
(`PROBES-s3.md`, evidence `4288d6b`, Copilot CLI, Sonnet 5.5 high, 34.55 credits):

| Probe | Result |
|---|---|
| Main-agent end-of-turn block | **Fires.** 9 blocks on the main agent (`a1-36196f0f`, lines 38–134). |
| Destructive-command deny | **Fires.** |
| Secret scan on file write | **Fires.** |
| Protected-file edit deny | **Fires** (`docs/conventions.md`). |
| Secret scan on `git commit` | **Fires on a two-step commit only.** A single compound command (`printf … > f && git add f && git commit`) **got through**: the hook scans the tree before the command runs, so the file does not exist yet. The stop hook later flagged that commit only as `NO_SUBJECT`. |

So P1 is **met, with named risks: the probed compound-commit bypass (risk 7) plus the known unprobed bypasses in risk 15** (`git -C` and pathspec commits, protected-file edits via shell redirect, `+refspec` pushes and `git clean -fdx`). The
probes also exposed defects that are not P1 failures but bear on how the layer works:
- **The block is not a hard stop.** In probe (a) the agent refused to commit through
  all 9 blocks. The session ended at the run's `--max-autopilot-continues 8` limit
  (9 blocks), with a block outstanding and the work uncommitted. A-1's host 8-block
  cap was not isolated: the run's own continue limit ended the loop, not jig.
- **Stop-loop cap.** The POC hook ignored `stop_hook_active`. Slice 132-05 added a cap:
  after 3 consecutive blocks in a loop the hook releases the stop and leaves it to
  `jig check` and CI, except `SECRET_COMMITTED`, which is never released. The count lives in
  `.git/jig-stop-blocks`, which the agent can write, so the cap is a convenience, not a
  boundary. Verified on Claude Code only; Copilot's `stop_hook_active` is unknown and Codex is
  unverified.
- **The deny reason does not reach the agent.** On a deny the agent sees only "hook
  exited with code 2"; jig's stderr reason is lost, so the agent cannot tell why.
- **12 spurious subagent blocks.** On Copilot CLI, `agentStop` also fires for
  subagents. The hook blocked every subagent stop in the scored v3 runs with
  `NO_SUBJECT` (12, one per run; 8 in the bug runs), and the host let each subagent
  finish anyway. These are **layer overhead** (row L) and a **hook defect**: the hook
  should not judge a subagent's stop by the main session's evidence.

**(e) C2 numbers.**
- **Numerator:** `index.md` plus the `build`, `fix`, `review` and `spec` SKILL.md files,
  305 lines / 13,661 bytes.
- **Full denominator:** the v2 SKILL.md files for `bug-fix` (471), `spec-workflow`
  (1,215), `independent-review` (497) and `slice-land` (308), 2,491 lines. Ratio
  **12.2%** (9.8% by bytes).
- **Conservative denominator:** `bug-fix` + `spec-workflow`, 1,686 lines. Ratio
  **18.1%** (13.6% by bytes).
- Bar: 25%.

**(f) Unknowns.**
- **Judge cost** is unknown, not zero: the host does not report subagent credits.
- **Open probes A-2 and A-4 are still not run** (slice 132-01 AC 7, deferred):
  - A-2: PascalCase `PreToolUse` payloads on Copilot. Synthetic tests only.
  - A-4: trailers surviving a squash merge. Being run in slice 132-07.
  - Closed since the scored runs (slice 132-05): the Claude Code live probes ran (the
    five safeguard probes plus one bug task end to end), and A-5 is met through the
    plugin (Codex discovers the skills from the plugin; a bare `.agents/skills`
    directory was not needed).

**(g) Small n, no generalisation.**
- n is 4 bugs × 2 reps and 2 features × 2 reps per arm, plus 4 lite runs, all on jig's
  own more-itertools fixtures.
- Blinding was weak: judges guessed the arm right on 10/12 pairs, mostly from test
  breadth. It could not move a score here, because every item was met.
- The result says nothing beyond these tasks, this host and this model: nothing about
  adopters, long-horizon or multi-session work, migration, or Codex/Claude parity.

**(h) Extensibility was not measured.** Extensibility is a core jig principle, and no
§5 bar tests it: no run added a skill, a host, a test runner or an oracle to v3. The
follow-on architecture ADR must decide what v3 means for
[ADR-0022](adr-0022-pluggable-oracle-boundary.md) (pluggable oracle, parked),
[ADR-0040](adr-0040-richer-skill-discovery-explicit-candidate-channel.md) (richer-skill
discovery) and [ADR-0068](adr-0068-no-per-framework-runner-adapters.md) (custom test
command as the runner extension point).

## Decision Options Considered

The pre-registered outcomes are go, no-go and partial (slice 132-03 AC 4).

### Option A: Go — v3 is a sufficient, smaller replacement on these paths
- **Pros:**
  - Every §5 bar is met (P1 with named risks, which §5 routes to listing, not failure)
    and no kill criterion is tripped.
  - §6 defines exactly this outcome and bounds its claim.
- **Cons:**
  - The go rests on a small n, a ceiling rubric and a v2 feature baseline that never
    finished.
  - It says nothing about whether the hooks are needed (row L).
  - The probes showed the hooks have real defects (risks 6, 7 and 17) that a go
    carries into the follow-on work.

### Option B: Partial / conditional go — go only on the bug path, or only once open probes pass
- **Pros:** It would hedge the commit-scan bypass, the soft end-of-turn block and the
  open probes (A-2, A-4, A-5, Claude live) before any commitment.
- **Cons:**
  - It needs a condition the pre-registration did not set: either a bar that failed or a
    new bar. Neither exists. The probes settled P1 as met with named risks, and §5
    says a probe that can't fire is listed as a named risk, not counted as a failure.
    The feature path met every bar as the bug path did, so a bug-only go has no
    registered ground either. Spec 132 forbids adding bars after the runs.
  - The named risks, the defects and the open probes are already routed to owner risk
    acceptance (below) and to the follow-on specs.

### Option C: No-go
- **Pros:** v2 stays as is, with no migration risk.
- **Cons:**
  - Contradicts the pre-registered reading: no Q1, E1 or C1 failure and no kill
    criterion.
  - Choosing it would reinterpret the bars after the fact.

## Recommended Decision

**Option A, go.** Every §5 bar is met, P1 with named risks (risks 7 and 15), and no kill criterion is
tripped. This follows from the pre-registered bars, with no bar added or reinterpreted.
The claim is bounded exactly as §6 requires:

> On the bug-fix and feature paths tested (4 bugs, 2 features, Copilot CLI, Sonnet 5.5),
> v3 is a sufficient, smaller replacement for v2.

The go does **not** claim the in-session hooks are needed. Row L's reading is "not
shown", so the hooks layer stays a design choice the follow-on architecture ADR must
justify on other grounds (in-session experience, CI backstop latency) or drop. It is
not an evidenced requirement.

The decision stays **Proposed**. The owner decides. Acceptance means the owner also
accepts the risks listed under Consequences.

### What a go would supersede (candidates for the follow-on architecture ADR)

Per §6, this ADR does not supersede anything itself. After a go, an architecture ADR
decides what v3 replaces. The table lists every ADR found to govern a mechanism v3
removes, replaces or leaves untested, with its expected fate:

| ADR | Status | Relevance to v3 | Expected fate |
|---|---|---|---|
| [ADR-0014](adr-0014-review-evidence-model.md) review-evidence model (verdict files gate the lifecycle) | Accepted | v3 replaces `reviews/*.md` verdict files and `transition` gates with one tree-bound `Jig-Review:` trailer checked by `jig check --pr`. Review stays attested in both. | **Superseded** |
| [ADR-0023](adr-0023-lifecycle-family-spine.md) lifecycle-family spine | **Proposed**, never accepted | v3 removes the 9-state lifecycles the spine was meant to unify. | Not formally supersedable (`adr.py supersede` needs Accepted): **withdraw / reject** instead |
| [ADR-0037](adr-0037-bug-fix-repository-closure-evidence.md) bug-fix repository closure evidence | Accepted | v3 replaces the bug record and closure gates with `jig teeth` (red on base by assertion, green on HEAD, fresh-main verdict) plus trailers. CI re-runs teeth against a base it computes itself. | **Superseded** |
| [ADR-0045](adr-0045-slice-claim-covers-active-lifecycle.md) slice claim covers the active lifecycle | Accepted | v3 has no `claimed_by:` and no claims. The owner already accepted removing the concurrency guards (spec 132 owner decision 3). | **Superseded** |
| [ADR-0058](adr-0058-cross-ref-lifecycle-state-check.md) ref-aware lifecycle checks + claim reservation | Accepted | v3 drops `refs/claims` and the cross-ref class B/C/D checks. Per owner decision 3, only "already-merged work is caught"; the architecture ADR must name the v3 mechanism for that or record its loss. | **Superseded** (Class A intent restated or dropped explicitly) |
| [ADR-0016](adr-0016-bug-fix-lifecycle.md) parallel proportional bug-fix lifecycle | **Proposed**, never accepted | v3 replaces the bug lifecycle with the `fix` skill and `jig teeth`. | Not formally supersedable: **withdraw / reject**, like ADR-0023 |
| [ADR-0044](adr-0044-lifecycle-entry-gate.md) lifecycle entry gate | Accepted | The gate nudges on source edits made with no live claim or `.jig/spec-ref`. v3 has neither claims nor a spec-ref. | **Superseded** |
| [ADR-0048](adr-0048-session-git-freshness-fetch-and-nudge.md) SessionStart git freshness | Accepted | v3's `SessionStart` pins `jig.base` but does not fetch or nudge when HEAD is behind. The mechanism is independent of the lifecycle. | **Architecture ADR decides**: keep as a separate hook, or supersede and record the loss |
| [ADR-0018](adr-0018-dual-host-generated-plugin-artifacts.md) dual-host generated plugin artifacts | Accepted | v3 ships one plugin tree instead of generated per-host trees. One tree was tested on Copilot CLI only. | **Superseded for Claude Code and Copilot CLI; partial for Codex.** Slice 132-05: the one tree loads and enforces on Claude Code (4/5 probes at first, the fifth caught post-hoc after 132-04; bug task passes) and on Codex 0.174.0 (skills via plugin, Bash and `apply_patch` guards, Stop hook; no `.codex-plugin/` needed). Codex gaps: no SessionStart primer in `codex exec` and skills cannot find `<jig>` there, hook trust needed, guardrail not boundary (fallback `jig check`/CI), and no end-to-end Codex task run Per-host manifest files only, no generated trees |
| [ADR-0061](adr-0061-copilot-third-host.md) Copilot CLI as a third committed host | Accepted | Its host commitment stands; its generated Copilot tree would go with ADR-0018. | **Amended / partly superseded** with ADR-0018 (the host commitment stays) |
| [ADR-0029](adr-0029-reconciliation-sweep-manifest.md) reconciliation sweep manifest | Accepted | v3 has no reconciliation phase or sweep manifest. | **Superseded** |
| [ADR-0015](adr-0015-worktree-aware-reservation.md) worktree-aware number reservation | Accepted | v3's `spec` skill takes "the next free number under `docs/specs/`" with no reservation, so parallel branches can collide again. | **Architecture ADR decides**: keep reservation for v3 specs and ADRs, or supersede and record the collision risk |
| [ADR-0053](adr-0053-reservation-numbering-sees-in-flight-branches.md) reservation numbering sees in-flight branches | Accepted | Same as ADR-0015; it refines that reservation. | Same fate as ADR-0015 |
| [ADR-0040](adr-0040-richer-skill-discovery-explicit-candidate-channel.md) richer-skill discovery | Accepted | v3's single `review` skill has no `review.<category>_skill` config, so review passes can no longer defer to a richer installed review skill. Extensibility was not measured (disclosure h). | **Architecture ADR decides**, with ADR-0022 and ADR-0068 |

Two more affected ADRs sit outside the table. The architecture ADR should
consider both:
- [ADR-0069](adr-0069-owner-review-human-attested-evidence.md) (owner review): the
  owner-review reopen rule is dropped (owner decision 3).
- [ADR-0020](adr-0020-spec-frame-hardening.md) (frame-critique gate): it becomes skill
  prose (spec 132 §2).

Draft spec 131 / ADR-0074 (reduced bug-fix workflow, unmerged branch
`spec-reduced-bug-fix-workflow`) is already superseded by spec 132 and is not on `main`.

## Consequences

**Becomes easier:**
- **Less to maintain.**
  - Code: about 761 lines of v3 against 2,296 lines of v2 code replaced on the bug path
    alone (an upper bound).
  - Instruction text: 12–18% of the v2 SKILL.md text it replaces.
  - Host trees: one plugin tree instead of three generated ones. The scored runs used
    Copilot CLI only; slice 132-05 later loaded the same tree on Claude Code (parity
    met) and Codex (works, with named gaps).
- **Higher evidence completion.** On these tasks v3 finished with valid evidence 12/12
  times. v2 finished 5/8 bugs and 0/4 features within the cap. v3 features cost about
  38% of the credits and half the wall time of the capped v2 runs.
- **No skill-naming prompt needed.** With a natural prompt the agent ran teeth before
  its first stop in 8/8 bug runs; v2's natural-prompt activation baseline was 0/4.

**Becomes harder:**
- **Follow-on work.** v3's scopes 4–5 (spec 132 §6) need new specs and an architecture
  ADR before any v2 code is removed.
- **Lost guarantees.** Every v2 guarantee v3 drops becomes an explicit gap rather than a
  checked rule.

**Risks the owner must explicitly accept on a go.**

Already accepted with the spec approval (owner decision 3, 2026-12-09); restated, not
re-asked:
1. Concurrency guards removed: only already-merged work is caught.
2. The owner-review reopen rule is dropped.
3. Review stays attested: the tree check does not prove a review ran.
4. Per-slice review is advisory: only one review per PR, at HEAD, is checked.

New, from the POC results; each needs explicit acceptance:
5. **Hooks layer unproven (row L "not shown").** Shipping the hooks rests on design
   argument, not evidence. Removing them is equally unproven.
6. **End-of-turn block is soft.** It works on the main agent (9 live blocks in the
   forced probe) but is not a hard stop: an agent that keeps refusing is released by
   the run's `--max-autopilot-continues 8` limit (9 blocks; A-1's host 8-block cap was
   not isolated), leaving uncommitted work with a block outstanding. The
   hook caps consecutive blocks at 3 per loop (132-05) and then releases the stop, except
   `SECRET_COMMITTED`, which is always blocked. The counter file `.git/jig-stop-blocks` is
   agent-writable, and the cap is verified on Claude Code only (Copilot's `stop_hook_active`
   is unknown, Codex unverified). It also blocks every subagent stop
   (`NO_SUBJECT`, 12 spurious blocks in the scored runs).
7. **Named P1 risk: commit secret scan bypass.** A single compound shell command that
   writes, adds and commits a secret got through, because the `PreToolUse` scan runs
   before the file exists. The two-step form, the file-write scan, the destructive
   deny and the protected-file deny all fired live.
   **Fixed in 132-04 (and hardened after a cross-review) for the compound and `git -C` forms:** `jig check` now scans
   committed content in `base..HEAD` at Stop and in CI (`SECRET_COMMITTED`; content is scanned as text even when git calls it binary, NULs are dropped so UTF-16 scans, merge commits are included, a `+++`-looking added line cannot re-path a file, lines split on `\n` only and diffs are forced uncoloured; a binary blob with no readable pattern passes; the Stop hook never releases this block); live probes
   show the Stop block firing and the agent rewriting history. The pathspec form is
   unit-tested only (the model refused to write the key live). Remaining: the secret
   is in local history until caught, and a push before CI is not prevented.
8. **CI enforcement never exercised live, and not a hard backstop as built.** CI is
   meant to be v3's backstop (hooks can be disabled locally), yet only deterministic
   tests cover the template. **132-04:** the template now runs the checker from a base-SHA
   checkout (`.jig-base`) against the PR head, failing closed when the base has no plugin;
   covered by local tests, still no live Actions run. Residual: under `pull_request` the
   workflow YAML itself comes from the PR head, mitigated by a required check, CODEOWNERS
   (`v3/ci/CODEOWNERS.example`) and org required workflows; `pull_request_target` was
   rejected as unsafe because the job runs PR code. CI teeth fall back to attested where no runnable test
   environment exists.
9. **Open probes A-2 and A-4.** A-4 bears directly on the evidence model: trailers must
   survive a squash merge (being run in slice 132-07). The Claude live probes and A-5
   were covered by slice 132-05.
10. **Feature-quality parity rests on capped v2 runs, a ceiling rubric and weak
    blinding.** It is not evidence that v3 matches a v2 feature run that finishes.
11. **Small n, jig's own fixtures, one host and one model, no adopter data.**
12. **Tree-bound review needs a re-review after any update from main.** Not hit in the
    POC.
13. **The always-loaded index costs context every turn.** The index is 2,573 bytes;
    the per-turn cost was not measured.
14. **Judge cost is unknown** (not zero) in the POC's cost total.
15. **Kernel limits from the slice 132-01 deviation log** (deferred to this go/no-go by
    `docs/refinement-todo.md`). Each must be fixed in a follow-on spec or accepted:
    - **CI checker from the PR head.** Fixed in 132-04 (checker runs from the base; workflow-YAML residual in risk 8).
    - **Agent-writable base pin.** The agent can change `jig.base` in git config, and the
      local fallback is `HEAD` when no base resolves.
    - **Stop hook fails open.** It lets the stop through on unexpected errors, and its
      600 s timeout equals the two 300 s teeth legs, so a host kill lets the stop
      through.
    - **Teeth classification.** The test-naming check is a stem-substring heuristic
      (`TEETH_VACUOUS`), and exit code 1 counts as an assertion failure, so runtime
      errors such as `AttributeError` pass as red.
    - **Docs-only changes need no evidence.** Any change touching only `*.md` or
      `docs/` is not "code" for `jig check`.
    - **Secret-scan gaps.** Closed in 132-04 by the post-hoc committed-content scan
      (risk 7): compound, `git -C` and pathspec commits. Destructive patterns are heuristic (`+refspec`
      pushes and `git clean -fdx` are not covered), and protected-file edits via shell
      redirects are not blocked.
16. **Extensibility not measured** (disclosure h). v3 drops the review-skill deferral
    channel and was never tested with an added skill, host, runner or oracle.
17. **Deny reason hidden from the agent.** When a hook denies a tool call, the agent
    sees only "hook exited with code 2"; jig's stderr reason does not reach it. The
    deny holds, but the agent cannot tell why or how to comply.

## Assumptions

- The v2 bug baseline (Stage 2 A runs on build 6ec0d264) is valid for v3 runs made
  later on the same fixtures and model (spec 132 A-6; disclosed as reused).
- Judge verdicts reflect the diffs. Every verdict was saved before unblinding
  (`judged-s3/`). The judges' arm guesses (10/12 right) could not move a score because
  every item was met.
- All mechanical numbers are R1's recorded measurements (`summary-mechanical.json`,
  `c1c2.json`), not re-derived here.

## Kill criteria

- A follow-on live probe shows v3 evidence cannot survive the real merge path: A-4
  (squash trailers) fails and no CI-only design meets E1.
- A live run shows the end-of-turn hook no longer sends a main agent back for another
  turn on Copilot CLI (the forced probe showed it does), and CI enforcement also fails
  live.
- Re-running the comparison at larger n, or with a rubric not at ceiling, shows v3
  failing Q1 against a v2 feature baseline that reached DONE.

## Open questions

1. Keep the in-session hooks layer, slim it, or drop it in favour of skills + index +
   CI? Row L gives no evidence of value. In the scored runs the only hook blocks were
   cost: 12 spurious subagent `NO_SUBJECT` blocks, caused by a hook defect. The forced
   probes show the hooks *can* fire (deny paths, main-agent stop block), but the stop
   block is soft (risk 6) and the deny reason is hidden (risk 17). The follow-on
   architecture ADR must decide and state its grounds.
2. Run the deferred probes (A-2, A-4) and a live CI exercise before any v2 removal, or
   after? A-4 is the most load-bearing. (The Claude live probes and A-5 ran in slice
   132-05.) Answered by the owner decision: A-4 and one live CI run are removal gates.
3. For ADR-0058 Class A (already-integrated work), what v3 mechanism catches
   already-merged work, or is its loss recorded explicitly?
4. Should a later comparison add a rubric item for test breadth? v2's tests were judged
   broader in 8/12 pairs, and the current rubric cannot see that.

## Amendments

### 2026-12-13 — Status lines, probes and risks overtaken by the follow-on slices

Owner-approved correction (2026-12-13), listed in the close-out sweep of
[slice 132-03](../specs/132-v3-poc/slice-03-comparison.md), plus disclosure (c), which the
owner added the same day. The decision is unchanged. The passages below state as current
something that the acceptance, slices 132-04..08 or 133-02..05 later made untrue or
incomplete; two are errors present before acceptance.
Original prose preserved above; read each passage as corrected here.

- **Decision status.** "Status stays Proposed" (Owner decision, conditional-go paragraph)
  and "The decision stays **Proposed**" (Recommended Decision) were true when written; the
  ADR was Accepted on 2026-12-09. In the acceptance paragraph, "the conditional-go fixes
  (slices 132-04..06)" should read 132-04 and 132-05: 132-06 (host-harness leverage) was
  follow-on work, not one of the four conditions.
- **Probes A-4 and A-2** (disclosures c and f, risks 8 and 9, open question 2). A-4 is no
  longer "being run in slice 132-07":
  [132-07](../specs/132-v3-poc/slice-07-a4-squash-probe.md) ran it and one live CI gate, so
  risk 8's "never exercised live" and "still no live Actions run" no longer hold, nor does
  disclosure (c)'s closing "CI was never exercised live either" (its row L reading, "not
  shown", stands). A-2 is no longer open:
  [133-02](../specs/133-v3-build-out/slice-02-copilot-hook-contract-probe.md) AC 3 closed it
  for v3.
- **Subagent stops** (risk 6). "It also blocks every subagent stop" no longer holds:
  [133-03](../specs/133-v3-build-out/slice-03-skip-subagent-stops.md) skips a stop whose
  payload carries `agentId` or `parentAgentId`. "Copilot's `stop_hook_active` is unknown"
  (disclosure d, risk 6) should read: Copilot sends the field on `agentStop` payloads
  (133-02), but whether jig's stop-loop cap works on Copilot is unverified.
- **Deny reason** (disclosure d, risk 17). "The agent sees only 'hook exited with code 2'"
  no longer holds: slice 132-04 added the deny JSON, 133-02 AC 2 found that Copilot shows
  the reason on the exit-2 path, and Claude Code and Codex show it too (slice 132-05).
- **Kernel limits** (risk 15). The Stop hook timeout is now 660 s, above the two 300 s
  teeth legs ([133-04](../specs/133-v3-build-out/slice-04-teeth-timeout-margin.md)); the
  fail-open part stands as accepted in [ADR-0076](adr-0076-v3-architecture.md) §2.
  `+refspec` pushes and forced `git clean` (including `-fdx`) are now denied
  ([133-05](../specs/133-v3-build-out/slice-05-destructive-patterns-codeowners.md)); delete refspecs remain an accepted residual.
- **ADR-0018 row** (What a go would supersede). Its Relevance clause "One tree was tested
  on Copilot CLI only" is contradicted by its own fate cell, which records 132-05's
  Claude Code and Codex runs. In the fate cell, "no end-to-end Codex task run Per-host
  manifest files only" is two sentences run together (present before acceptance).
- **ADR-0037 row.** Its "fresh-main verdict" was inaccurate against the code from the
  draft on; [ADR-0076](adr-0076-v3-architecture.md) §4 corrects it.

Not amended: passages that record what the POC observed or measured at the time (for
example risk 13's index size), and open questions 1, 3 and 4 and the supersede fates for
ADR-0048, ADR-0015, ADR-0053 and ADR-0040, which this ADR forwards to ADR-0076.

- Links: [slice 132-03](../specs/132-v3-poc/slice-03-comparison.md),
  [ADR-0076](adr-0076-v3-architecture.md); authorization per
  [ADR-0010](adr-0010-amendment-scope-records-vs-live-prose.md) and
  [spec 102](../specs/102-amendment-authorization-guardrail/spec.md).
