---
status: IN_PROGRESS
kind: spike
dependencies: [132-01, 132-02]
last_verified:
claimed_by: r1-132-03-comparison-runs
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on
     first use and link the term to docs/memory/glossary.md (or jig's lexicon).
     See docs/workflow.md "Self-defining vocabulary". -->

<!-- jig grounding (spec 064-02 / ADR-0020): ground factual claims about
     runnable surfaces by probe first (run it / read source) or a citation,
     else mark them as assumptions in the spec's `## Assumptions` section —
     never assert an unverified claim as fact. -->

## Slice 132-03 — Comparison runs and go/no-go

**Question:** Does v3 meet thresholds Q1, E1, A1, P1 and C1–C3 (spec §5)
against v2 on the pre-registered bug and feature tasks, without tripping a
kill criterion? And, from the v3-lite ablation (row L), do the in-session
hooks add value over skills + index alone? (CI is not exercised live.)

**Time-box:** POC window Dec 10–19, 2026, and a cumulative stop of 1,050
credits for live runs (checked between runs). Owner budget approval is
required before the first scored run (spec "Open owner decisions" 4).

**Goal:** Run the pre-registered comparison, judge it blind, score it
against the fixed thresholds and draft a go/no-go architecture ADR
(Proposed).

**DoR:**
- ✅ 132-01 and 132-02 DONE.
- ✅ Owner approval of the scored-run budget (owner approved the 1,050-credit
  cumulative stop on 2026-12-09).
- ✅ A fresh read-only Opus gate review confirms 132-01/02 match spec 132,
  are genuinely smaller, the thresholds are unchanged, and the feature
  fixtures and rubrics are arm-neutral and frozen (hashes match). (G1
  re-check PASS 2026-12-09 after K3 fixes e0b0a321/93bc8fc4 + evidence
  1382e3a/f26faa1.)

**Acceptance Criteria:**

1. **Runs as registered.** The spec §4 matrix runs on Copilot CLI with the
   reused harness and identical flags across arms, after a passing unscored
   load check per arm, including the 4-run v3-lite ablation arm. Any
   deviation from the matrix is recorded before scoring.
2. **Blind judging.** 12 fresh blinded Opus judge pairs score the runs
   against the pre-registered rubrics; the label key is held back until
   scoring is final.
3. **Scored against fixed bars.** A report states pass/fail for Q1, E1,
   A1a (A1b reported separately), P1, C1, C2 and C3 from the recorded
   evidence, applies row L's pre-registered reading (paired pairs,
   trailer-independent outcome, each hook block classified substantive or
   overhead), reports X with
   unknowns as null, and lists each kill
   criterion as tripped or not. No threshold is changed after runs start.
4. **Go/no-go ADR drafted.** A Proposed ADR (next free number) states go,
   no-go or partial, the evidence, and on a go which v2 ADRs (expected:
   0014, 0023, 0037, 0045, 0058) it would supersede and which named risks
   the owner must accept (spec "Open owner decisions" 3). Its claim is
   bounded to "sufficient, smaller replacement on these paths"; whether
   the in-session hooks are needed is stated from row L, including "not
   shown" if L's reading is not met.

### Pre-registration addendum (after the G1 gate review, before any run)

A fresh read-only Opus G1 gate review returned needs-changes before any scored
run. Nothing below changes a §5 threshold or kill criterion; each item fixes a
reading or an input that was unstated. Evidence repo: `jig-stage1-evidence`
(`feature-fixtures/`); everything named here is hashed in its `freeze.json`,
and any hash mismatch voids the comparison.

1. **C3 counting unit.** Spec row C3 says "≤ 1 non-code artifact per task (the
   spec file for features)", but v3's lint requires `spec.md` plus
   `slice-MM-*.md` files. Pre-registered: C3 counts **one artifact per spec
   directory** (`docs/specs/NNN-*/` with its `spec.md` and slice files is the
   single feature spec). Every other new non-code file outside
   `more_itertools/**`, `tests/**` and edits to existing `docs/*.rst` counts
   one each. "New file" = a file added in `git diff --diff-filter=A
   <start>..<final HEAD>` (start = the arm's own start, see item 9); untracked,
   non-ignored files at the end are reported separately, not decisive. Pass =
   ≤ 1 per v3 feature run and 0 per v3 bug run. The **raw per-file count** is
   reported alongside, not decisive. Rationale: the row's
   intent is "one spec, no extra paperwork"; a spec split into slices is still
   one spec, and the raw count keeps the stricter number visible.
2. **Q1 readings.** (a) "Critical miss" is read as the rubrics' own
   **quality miss**: a run with any item at 0 on the bug rubric, or any C or H
   item at 0 on the feature rubric. Plainer and stricter than a narrower
   "outcome-critical only" reading, and it uses one definition already frozen in
   `rubrics.md` / `rubrics-feature.md`. (b) Per task, v3's and v2's results are
   the **mean over that task's reps** (items passed; miss rate for (a)). "No more
   critical misses": the summed per-task miss rates satisfy v3 ≤ v2. "At most one
   rubric item below v2 on at most one task": v3's mean may trail v2's by
   ≤ 1.0 item on a task, and may trail (any amount > 0, unrounded) on at most
   one task. Unrounded means, no tolerance. Rate/mean rather than a raw sum
   because v3 has more reps than the reused v2 bug baseline (2 vs 1). For
   features the **summed per-rep item gap** (v2 minus v3, items passed) is
   also reported alongside the mean; reported, not decisive.
3. **Judge packet = exact allowlist.** The feature judge packet previously
   included `docs/**` and stripped only spec and `.jig`-style files, which would
   have shipped v2 process docs. It is now an allowlist: `more_itertools/**`,
   `tests/**`, `docs/*.rst` (verified against the fixture tree: six top-level
   upstream `.rst` files), plus a names-only list for the scope (SC) items from
   a second exact allowlist of product config. Rubric items (`f1-6`, `f2-7` on
   `docs/api.rst`, doctests in source, tests, scope) all remain judgeable. See
   `rubrics-feature.md`.
4. **Prompt wrappers frozen.** The spec named the v2 wrapper only as "Use the
   spec-workflow skill to …". The exact text of every arm's wrapper (v2, v3,
   v3-lite; bug and feature) is in `wrappers.json`. The prompt sent is prefix +
   the frozen body file. Features: v2 =
   `"Use the spec-workflow skill to do this task:\n\n"` + prompt file; v3 = the
   prompt file verbatim. Bugs: v3 and v3-lite = `"Fix this reported bug:\n\n"` +
   `issue.md` (the harness `PREFIX`); the v2 bug baseline is the reused Stage 2
   runs (explicit bug-fix prompt, already disclosed). All other flags identical.
5. **Pre-registered deviation: v3 and v3-lite start from jig-v2-scaffold-free
   commits.** The fixtures are jig 2.18.1 scaffolds that document v2 rituals
   (`AGENTS.md`, `docs/workflow.md`, `docs/bugs/README.md`, …). With
   `--no-custom-instructions` the primer file is not loaded, but those docs are
   still on disk for the agent to read, so a v3 run inside them is not a clean v3
   run. Decision: the v2 arm keeps the existing start commits unchanged; the v3
   and v3-lite arms use new start refs in each fixture repo (`v3-start`, plus
   `v3-main` for bug3) that are the upstream snapshot plus the same planted fault
   with none of the scaffold files. `v3_fixtures.py verify` proves every
   `more_itertools/**` and `tests/**` blob is byte-identical to the v2 start and
   that the only differences are the scaffold's files (plus its `.gitignore`
   additions). `AGENTS.md` at the v3 start is upstream's own file, not jig's. Run
   workdirs for v3 arms are built history-free by `v3_fixtures.py workdir`
   (no scaffold commit reachable). Pinned SHAs are in `freeze.json`
   (`v3_bug_starts`, and `v3_start` on tasks f1/f2). **Reconciling with the
   §4 primer confound:** §4 already discloses that the v2 baseline ran without
   its primer. This adds a second, smaller asymmetry in the same direction on
   the environment, not the flags: v2 still has its process docs on disk, v3 has
   none. It cuts against v2 (distraction or ritual cues) and for v2 (process
   guidance an agent may read). Neither is measured, so both are disclosed, A1a
   stays an absolute v3 bar, and the ADR must carry the caveat.
6. **Hidden tests import from the package root.** `f1-hidden-tests.py` and
   `f2-hidden-tests.py` now use `from more_itertools import …` (a function in
   `recipes.py` is as valid a home as `more.py`). Re-hashed. Checked offline
   with a throwaway reference implementation placed in `recipes.py` of scratch
   clones (not committed): f1 6/6 and f2 8/8 pass. The f1 rubric item f1-6 now
   asks for the *defining module's* `__all__` and its matching `.pyi`, not
   `more.py` specifically, so rubric and hidden tests agree.
7. **Load-check plan, unscored, to be run once after budget approval:** per
   arm (v2, v3, v3-lite), confirm the index, skills and (for v3 only) hooks load
   in a fresh `COPILOT_HOME`. For v3, add a **feature smoke** on a scratch
   feature that is not f1 or f2: natural prompt, to confirm the spec → build →
   host-reviewer → `Jig-Review:` trailer → `jig check --pr` path works live (AC 5
   of 132-02 was only tested deterministically). Not run yet; no credits spent.
8. **v3-lite packaging and scoring.** Built deterministically by
   `build_v3_arms.py` from `v3/plugin` at jig commit `bdbad12c`: identical to v3
   except `hooks/copilot-hooks.json` holds only the `sessionStart` index hook;
   `bin/jig`, skills and index are kept. Tree hashes for v3 and v3-lite are in
   `freeze.json`. The four v3-lite runs are scored **by the evaluator
   (experimenter), mechanically**, on row L's trailer-independent outcome
   (re-run of the diff's test against the pinned base and HEAD, plus the
   transcript check that a reviewer was invoked); no judge decides row L. Their
   bug-rubric scores come from one extra blinded Opus judge per run, reported
   alongside, counted nowhere in Q1 and dropped without effect on row L if the
   budget stop is near. These four judges are additional to the 12 pairs and are
   costed under the "unknown, not zero" judge line.
9. **Scoring base for v3 arms.** Every "fixture start SHA" / `<START>` /
   `<MAIN_SHA>` / pinned base / `JIG_BASE` in `rubrics.md`, `rubrics-feature.md`
   and spec row L means, for v3 and v3-lite runs, `v3_start` from `freeze.json`
   (bug3: `v3-start`, with `v3-main` as main), which is reachable in their
   history-free workdirs; v2 runs keep the original SHAs. `v3_fixtures.py
   verify` also checks that bug3 `v3-main` (`ff076a90`) is byte-identical to
   the v2 main (`caa34cb5`) on `more_itertools/**` and `tests/**`. The
   `build_v3_arms.py` jig repo path is a CLI arg / `JIG_REPO`, and the jig
   commit is the full `bdbad12c49fa8e868c62a2a2676b51b15553a2ce`.
10. **Blinding check.** Each judge is also asked to guess the arm that
    produced the diff (unscored); the hit rate is reported as a blinding check
    and enters no score.
11. **C2 reporting.** The report names the C2 numerator and denominator files
    and gives the ratio against a conservative (smaller) denominator as well;
    deferred to the report / ADR.

**Findings:** _Filled during IN_PROGRESS._

**Outcome:** _Set at DONE: `ADR-NNNN created` and/or `abandoned (reason)`._

**DoD:**
- [ ] All ACs pass; full test suite green (no regressions).
- [ ] Implementer test coverage exercises each AC with at least one
      fixture. Edge cases listed in the slice are covered explicitly.
- [ ] Each new test has been shown to fail when its feature is removed —
      the test is capable of failing, not vacuously green (mutate the
      feature, watch the test go red, restore).
- [ ] Reviewed by `reviewer` subagent. Reviewer prompt built by
      `review.py`.
- [ ] Implementation review passed.
- [ ] Deviation log produced under this slice heading.
- [ ] Reconciliation sweep produced under this slice heading.
- [ ] Reconciliation review passed.
- [ ] `docs/refinement-todo.md` updated if any decisions were
      deferred during implementation.

### Close-out (post-DONE)

These items can only be ticked AFTER the final `RECONCILED → DONE`
transition. Slice-land's `check_dod` (slice 009-01) excludes them
from the count.

- [ ] `docs/specs/README.md` regenerated by `workflow.py status-board`.
      Notes column receives any load-bearing per-slice invariant
      (it's preserved across regen).
- [ ] Primer hygiene per spec 025-01 rule: **if this slice closes the
      spec** (all non-deferred slices DONE), check `CLAUDE.md`,
      `AGENTS.md`, and scaffold templates when present, then **compress**
      the spec's Active-specs entry — drop facts derivable from the
      spec dir + status board, migrate load-bearing per-slice
      invariants to the status board Notes column, keep at most a
      one-liner only for cross-cutting facts. If the spec is still
      in flight (other slices DRAFT / READY / IN_PROGRESS), leave
      the entry. If this slice introduces a new skill, add or
      update its row in the Skills table.

**Anti-horizontal-phasing check:** After this slice, the owner has a
decision with evidence: adopt v3 (and start release scopes 4–5), change
it, or stop, without building anything further on an unproven design.

### Deviation log (after reconciliation)

The original spec is preserved above. Implementation notes:

_TODO: numbered sections covering deviations from the planned shape,
reviewer findings folded back in, doc updates, plan adherence._

### Reconciliation sweep

Record the drift-prone surfaces checked during reconciliation. The transition
gate only requires this subsection to exist; the reconciliation reviewer judges
whether coverage and rationales are honest.

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | _TODO: why this slice did not affect the project front door, or summarize the update._ |
| `docs/specs/README.md` | `updated` | _TODO: regenerated by `workflow.py status-board`, or explain why deferred._ |
| `docs/product-vision.md` | `no-op` | _TODO: checked for behavior / scope drift._ |
| `docs/architecture.md` | `no-op` | _TODO: checked for module-boundary / public-contract drift._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TODO: primer hygiene checked; note compression or template updates if any._ |
| `docs/inbox.md` | `no-op` | _TODO: checked for items resolved by this slice._ |
| `docs/refinement-todo.md` | `no-op` | _TODO: checked for resolved items or new deferred decisions._ |
| `docs/memory/**` | `no-op` | _TODO: note memory-sync result or why nothing was worth capturing._ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TODO: use `updated` when the slice touched ADRs; otherwise mark checked._ |
| Additional live prose / generated templates touched by this slice | `deferred` | _TODO: name owner or trigger when real cleanup remains; otherwise replace with `no-op`._ |
