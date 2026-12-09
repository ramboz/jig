---
status: Proposed
dependencies: []
last_verified: 2026-12-09
frame_review: true
---

# ADR-0075: v3 proof of concept — go/no-go

## Status

Proposed (2026-12-09)

## Context

Spec 132 built v3 on branch `v3-poc` and compared it with v2 against acceptance bars and kill criteria fixed before any scored run. v3 is an always-loaded index, four short skills, a small `jig` checker, two hooks and a CI template. Spec 132 §5 set the bars and §6 bounds what a go may claim.

**Plain-language summary.**
- **What changes.** If accepted, the owner commits to v3 as the direction: a smaller
  replacement for v2's bug-fix and feature paths. Follow-on specs and an architecture
  ADR then decide what is actually removed.
- **Why it matters.** On every pre-registered bar v3 matched v2's judged quality and
  finished its own evidence more reliably. It did this with 761 lines of code and about
  an eighth of the instruction text.
- **Main tradeoff.** The POC never showed that the in-session hooks add value over
  skills + index alone (row L: "not shown"). Several safety paths never fired live. The
  owner must accept those gaps explicitly; they are listed below.

**What was run** (slice 132-03, Copilot CLI, Sonnet 5.5 high):
- **v3:** 4 bugs × 2 reps and 2 features × 2 reps, natural prompt.
- **v2:** 2 features × 2 reps with the explicit skill-naming prompt. The v2 bug baseline
  is the reused Stage 2 A runs.
- **v3-lite ablation:** 4 bug runs with no end-of-turn or `PreToolUse` hooks.
- **Judges:** 16 blinded Opus judges (12 v2/v3 pairs + 4 lite singles). Every verdict was
  saved before the label key was opened.
- **Cost:** 841.61 / 1,050 run credits.

Evidence lives in the `jig-stage1-evidence` repo at `df4375c`: `JUDGE-s3.md`
(judging, unblinding, the per-bar table), `RUNS-s3.md`,
`scored-s3/summary-mechanical.json`, `scored-s3/c1c2.json` and `judged-s3/`.

**Results against the pre-registered bars** (spec 132 §5):

| # | Bar | Result | Verdict |
|---|---|---|---|
| Q1 | v3 critical misses ≤ v2; ≤ 1 item below v2 on ≤ 1 task | 0 vs 0 critical misses; every item met by both arms on all 6 tasks (gap 0.0) | **Pass** |
| E1 | ≥ 7/8 v3 bugs and 4/4 v3 features done + `jig check --pr`; 0 teeth contradictions | 8/8 and 4/4; 0 contradictions; 0 runs at the 8-block override. v2 (reported): bugs 5/8, features 0/4 | **Pass** |
| A1a | `jig teeth` before the first stop in ≥ 6/8 v3 bug runs | 8/8 (v2 natural-prompt baseline 0/4). A1b: 0/8 | **Pass** |
| P1 | 100% seeded faults caught; each live probe fires or is a named risk | 101 kernel tests OK; unfired live paths listed as named risks (below) | **Pass, with named risks** |
| C1 | v3 additions ≤ 2,000 lines | 761 (660 non-blank) | **Pass** |
| C2 | v3 skills + index ≤ 25% of the v2 SKILL.md text replaced | 12.2% full / 18.1% conservative | **Pass** |
| C3 | ≤ 1 non-code artifact per v3 feature, 0 per bug | 1 / 0 (lite 0) | **Pass** |
| L | hooks shown if v3 wins ≥ 2/4 pairs or ≥ 2 substantive catches | 4/4 ties, 0 wins, 0 catches | **Not shown** |
| X | cost and calls, no bar | v3 bugs 19.48 cr / 89 s; v3 features 38.48 cr / 176 s; v2 features 100.59 cr (cap) / 348 s; judge cost unknown | Reported |

**Kill criteria:** none tripped.

| Criterion | Tripped? | Why |
|---|---|---|
| Q1, E1 or C1 fails | No | All three pass. |
| End-of-turn blocking doesn't work on Copilot CLI and no CI-only design meets E1 | No | A main-agent block worked once live in the 132-01 smoke. E1 was met without needing any block. |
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
blocks.
- The judges agree: every v3-lite run met every bug-rubric item.
- v3-lite ran `jig teeth` unprompted in 4/4 runs.
- Per §5, this ADR states the layer's value over skills + index as **not shown**. That
  is not the same as shown worthless; CI was never exercised live either.

**(d) P1 named risks.** These paths never fired live in the scored runs. They are covered
only by the 101 deterministic kernel tests:
- the destructive-command deny;
- the secret scan on `git commit`;
- the secret scan on file write;
- the protected-file edit deny;
- a main-agent end-of-turn block. It fired once live in the 132-01 AC 5 smoke
  (`NO_SUBJECT`, after which the agent complied); the scored runs never needed one.

Two more observations:
- **8-block cap.** The cap (spec A-1) was never observed.
- **Subagent blocks.** On Copilot CLI, `agentStop` also fires for subagents. The host
  ignored all 12 subagent `NO_SUBJECT` blocks.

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
- **Open probes A-2, A-4, A-5 and the Claude Code live probe were not run** (slice
  132-01 AC 7, deferred):
  - A-2: PascalCase `PreToolUse` payloads on Copilot. Synthetic tests only.
  - A-4: trailers surviving a squash merge.
  - A-5: Codex `.agents/skills`.
  - Claude Code live probe: nothing ran on Claude Code.

**(g) Small n, no generalisation.**
- n is 4 bugs × 2 reps and 2 features × 2 reps per arm, plus 4 lite runs, all on jig's
  own more-itertools fixtures.
- Blinding was weak: judges guessed the arm right on 10/12 pairs, mostly from test
  breadth. It could not move a score here, because every item was met.
- The result says nothing beyond these tasks, this host and this model: nothing about
  adopters, long-horizon or multi-session work, migration, or Codex/Claude parity.

## Decision Options Considered

The pre-registered outcomes are go, no-go and partial (slice 132-03 AC 4).

### Option A: Go — v3 is a sufficient, smaller replacement on these paths
- **Pros:**
  - Every §5 pass bar is met and no kill criterion is tripped.
  - §6 defines exactly this outcome and bounds its claim.
- **Cons:**
  - The go rests on a small n, a ceiling rubric and a v2 feature baseline that never
    finished.
  - It says nothing about whether the hooks are needed (row L).

### Option B: Partial / conditional go — go only on the bug path, or only once open probes pass
- **Pros:** It would hedge the unfired P1 paths and open probes before any commitment.
- **Cons:**
  - It needs a condition the pre-registration did not set: either a bar that failed or a
    new bar. Neither exists here, and spec 132 forbids adding bars after the runs.
  - The probes and named risks are already routed to owner risk acceptance (below) and
    to the follow-on specs.

### Option C: No-go
- **Pros:** v2 stays as is, with no migration risk.
- **Cons:**
  - Contradicts the pre-registered reading: no Q1, E1 or C1 failure and no kill
    criterion.
  - Choosing it would reinterpret the bars after the fact.

## Recommended Decision

**Option A: go.** It follows mechanically from spec 132 §5, with no bar added or
reinterpreted. The claim is bounded exactly as §6 requires:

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
decides what v3 replaces. Each candidate below was checked for relevance:

| ADR | Status | Relevance to v3 | Expected fate |
|---|---|---|---|
| [ADR-0014](adr-0014-review-evidence-model.md) review-evidence model (verdict files gate the lifecycle) | Accepted | v3 replaces `reviews/*.md` verdict files and `transition` gates with one tree-bound `Jig-Review:` trailer checked by `jig check --pr`. Review stays attested in both. | **Superseded** |
| [ADR-0023](adr-0023-lifecycle-family-spine.md) lifecycle-family spine | **Proposed**, never accepted | v3 removes the 9-state lifecycles the spine was meant to unify. | Not formally supersedable (`adr.py supersede` needs Accepted): **withdraw / reject** instead |
| [ADR-0037](adr-0037-bug-fix-repository-closure-evidence.md) bug-fix repository closure evidence | Accepted | v3 replaces the bug record and closure gates with `jig teeth` (red on base by assertion, green on HEAD, fresh-main verdict) plus trailers. CI re-runs teeth against a base it computes itself. | **Superseded** |
| [ADR-0045](adr-0045-slice-claim-covers-active-lifecycle.md) slice claim covers the active lifecycle | Accepted | v3 has no `claimed_by:` and no claims. The owner already accepted removing the concurrency guards (spec 132 owner decision 3). | **Superseded** |
| [ADR-0058](adr-0058-cross-ref-lifecycle-state-check.md) ref-aware lifecycle checks + claim reservation | Accepted | v3 drops `refs/claims` and the cross-ref class B/C/D checks. Per owner decision 3, only "already-merged work is caught"; the architecture ADR must name the v3 mechanism for that or record its loss. | **Superseded** (Class A intent restated or dropped explicitly) |

Two more ADRs are affected and were not on §6's list. The architecture ADR should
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
  - Host trees: one plugin tree instead of three generated ones.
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
6. **End-of-turn enforcement thinly evidenced.** A main-agent stop block was seen live
   once (smoke). The 8-block cap was never observed. Subagent blocks are ignored by the
   host.
7. **P1 safety paths never fired live:** destructive deny, secret on commit, secret on
   write, protected-file edit. Only deterministic tests cover them.
8. **CI enforcement never exercised live.** CI is v3's only hard backstop (hooks can be
   disabled locally), yet only deterministic tests cover the template. CI teeth fall
   back to attested where no runnable test environment exists.
9. **Open probes A-2, A-4, A-5 and the Claude live probe.** A-4 bears directly on the
   evidence model: trailers must survive a squash merge.
10. **Feature-quality parity rests on capped v2 runs, a ceiling rubric and weak
    blinding.** It is not evidence that v3 matches a v2 feature run that finishes.
11. **Small n, jig's own fixtures, one host and one model, no adopter data.**
12. **Tree-bound review needs a re-review after any update from main.** Not hit in the
    POC.
13. **The always-loaded index costs context every turn.** The index is 2,573 bytes;
    the per-turn cost was not measured.
14. **Judge cost is unknown** (not zero) in the POC's cost total.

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
- A live run shows the end-of-turn hook cannot stop a main agent on Copilot CLI, and CI
  enforcement also fails live.
- Re-running the comparison at larger n, or with a rubric not at ceiling, shows v3
  failing Q1 against a v2 feature baseline that reached DONE.

## Open questions

1. Keep the in-session hooks layer, slim it, or drop it in favour of skills + index +
   CI? Row L gives no evidence either way. The follow-on architecture ADR must decide
   and state its grounds.
2. Run the deferred probes (A-2, A-4, A-5, Claude live) and a live CI exercise before
   any v2 removal, or after? A-4 is the most load-bearing.
3. For ADR-0058 Class A (already-integrated work), what v3 mechanism catches
   already-merged work, or is its loss recorded explicitly?
4. Should a later comparison add a rubric item for test breadth? v2's tests were judged
   broader in 8/12 pairs, and the current rubric cannot see that.
