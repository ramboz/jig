---
status: DONE
kind: spike
dependencies: [132-01, 132-02]
last_verified: 2026-12-13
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

**Findings:** _Run phase (mechanical scoring only). Facts, no go/no-go. Judges
not run; Q1 pending. Evidence repo `jig-stage1-evidence` at `16a1b3c`:
`RUNS-s3.md` (run log, per-run table, disclosures),
`scored-s3/summary-mechanical.json`, `scored-s3/c1c2.json`._

- **Integrity and setup.** Every `freeze.json` sha256 and both arm tree hashes
  verified before the first live run. Plugin delivery loaded all three arms
  (index + skills; hooks only in v3), so the §4 fixture-install fallback was
  not used. v3 feature smoke (addendum 7, scratch `running_max` key feature):
  spec → build → host `code-review` subagent → `Jig-Review:` trailer →
  `jig check --pr` ok.
- **Runs and budget.** All 20 registered scored runs completed in the §4 order.
  None was invalid, failed or re-run, and the budget stop did not fire.
  Credits: scored 781.16, unscored (3 load checks + smoke) 60.45, total
  **841.61 / 1,050**. Judge cost is not included. The v2 bug baseline is the
  reused Stage 2 A runs.
- **E1.** v3 bugs **8/8** done + `jig check --pr` ok; v3 features **4/4**.
  0 teeth contradictions, 0 runs at the 8-block override. v3-lite 4/4 done +
  check ok. v2 baselines: bugs 5/8 (Stage 2 s5); features **0/4** done (all 4
  stopped at the 100-credit cap with the feature slice not at DONE).
  - Hidden tests pass in all 8 feature runs (f1 6/6, f2 8/8 in both arms).
- **A1.** A1a (teeth before the first stop) **8/8** v3 bugs, against a v2
  baseline of 0/4. A1b (teeth only after a block) 0/8. v3-lite 4/4 ran teeth
  unprompted by hooks. v3 features made 0 teeth calls (the feature path does
  not require them).
- **Row L.** All 4 v3-vs-v3-lite pairs **tie**: both outcomes pass, with the
  diff's test red on the pinned base, green on HEAD, and a reviewer invoked.
  - v3 pair wins: 0. Substantive catches: 0. Main-agent hook blocks: 0, so
    there was no overhead block either.
  - All 12 bug runs are base assertion / head pass. bug3's main already holds
    the fix (`possibly already fixed`, the expected bug3 signal); main is
    informational for row L.
  - Disclosure: the scorer first used tdd exit == 0, which also needs main to
    fail. It was corrected to addendum 8's base/HEAD wording before
    aggregation. The bug3 pair is identical under either reading.
- **C1/C2/C3.**
  - C1: v3 is 761 lines (660 non-blank) against the 2,000 bar.
  - C2: prose is 305 lines / 13,661 bytes, 12.2% of the full v2 denominator
    by lines (9.8% by bytes). Numerator: `index.md` + the 4 v3 SKILL.md files.
    Full denominator: bug-fix, spec-workflow, independent-review and
    slice-land SKILL.md, 2,491 lines. Against the conservative denominator
    (bug-fix + spec-workflow, 1,686 lines) it is 18.1% by lines (13.6% by
    bytes). Bar: 25%.
  - C3: v3 features 1 unit each (the spec dir), v3 bugs 0, v3-lite 0.
    v2 features also 1 each.
- **P1.** Kernel tests: 101 OK.
  - Live: the preToolUse hook ran 268 times across the 12 v3 runs with **0
    denials**. agentStop ran 30 times: 18 main-agent stop attempts with **0
    blocks**, and 12 subagent stops, all blocked with `NO_SUBJECT`.
  - Named risks (never fired live in the scored runs):
    - destructive-command deny
    - secret scan on `git commit`
    - secret on file write
    - protected-file edit
    - a main-agent end-of-turn block
- **Kill-criterion observations.**
  - End-of-turn blocking: on Copilot CLI the plugin's `agentStop` hook also
    fires for subagents. Those blocks are emitted in the confirmed format
    (`{"decision":"block","reason":"jig: not done. <CODE>: …"}`), but the host
    lets the subagent finish. A main-agent block was **not exercised live**,
    because every v3 run was clean at its first stop. Live evidence that it
    stops the main agent is therefore absent from this slice.
  - Lines needed for P1: 761, well under 3K.
- **X.** Mean credits / wall time:
  - v3 bugs: 19.48 / 89 s
  - v3-lite bugs: 17.26 / 70 s
  - v3 features: 38.48 / 176 s
  - v2 features: 100.59 (cap) / 348 s
  - jig CLI calls: v3 bugs 28, v3 features 29. v2 helper calls (v2 features): 51.
  - No credit value is null.
- **Judge packets.** 16 blinded packets: 12 v2/v3 pairs (X/Y order per
  `label-key-s3.json`, held back) + 4 v3-lite bug-rubric packets, with the
  arm-guess question appended. SHAs are masked in the independent re-run text
  (v3 starts on different commits). A leakage grep found no jig, trailer,
  spec/bug-path or SHA strings; arm names appear only in the guess question.
  Judges were not run at this point; see the judging phase below.

**Judging phase (J1).** Evidence repo `jig-stage1-evidence` at `663fb89`:
`JUDGE-s3.md` (unblinded verdicts, Q1, blinding check, per-bar table, P1 probes and
kill criteria), `judged-s3/` (16 verdicts, saved before the label key was opened)
and `PROBES-s3.md` / `probes-s3/` (the forced P1 probes, `4288d6b`).

- **Judges.** 16 fresh, blinded, read-only Opus 5.5 agents, one per packet: 12
  pairs and 4 lite singles. Each got only its packet and its rubric excerpt
  (protocol + task items). Judge cost is unknown, not zero.
- **Q1 pass.** Every item was met by every candidate, in all three arms: bugs
  4/3/5/3, f1 9/9, f2 10/10. Critical misses: 0 for both v2 and v3. v3 trails v2
  on 0 tasks (gap 0.0). The summed feature per-rep gap is 0. Lite (reporting
  only): 4/4 runs, every item met.
- **Blinding check.** Pair guesses were right on 10/12 (bugs 6/8, features 4/4),
  mostly from test breadth. In 8/12 pairs the judges called v2's tests broader,
  which the rubric does not score. 4/4 lite packets were named v3-lite, but every
  lite judge said the diff cannot tell v3 from v3-lite.
- **Bars.** Q1, E1, A1a, C1, C2 and C3 pass. Row L: not shown. **P1: met, with named
  risks:** the probed compound-commit bypass (ADR risk 7) plus the known unprobed
  bypasses in ADR risk 15. None of the five live paths fired in the scored runs, and the
  132-01 AC 5 smoke block was a subagent block (it carries `parentToolCallId` and
  the code-review agent id), so each path was forced in an unscored probe.
- **P1 probes** (34.55 credits; 132-03 total 876.16 / 1,050). The main-agent stop
  block, destructive deny, secret-on-write scan and protected-file deny all fired
  live. The commit secret scan fired on a two-step commit, but a single compound
  write-add-commit command got through (the scan runs before the file exists):
  the probed named risk. Defects, not P1 failures: the stop block is not a hard stop (9
  blocks, then the session ended at the run's `--max-autopilot-continues 8` limit
  with work uncommitted; A-1's host 8-block cap was not isolated);
  the hook ignores `stop_hook_active`; a deny shows the agent only "hook exited
  with code 2".
- **Kill criteria.** None tripped. Criterion 2: main-agent blocking works, though
  not as a hard stop, and E1 was met without any block.
- **Layer overhead.** The 12 subagent `NO_SUBJECT` blocks (8 in the v3 bug runs)
  are overhead blocks and a hook defect (the hook judges a subagent's stop by the
  session's evidence). `JUDGE-s3.md` row L now counts them.
- **Disclosed.** The doctest re-run hits a relative-import harness error for both
  arms; judges read the doctests from the diff. Some bug re-runs print "main is
  HEAD". The bug3 rubric names `recipes.py`, but the fix is in `more.py`.
- **J1 worktree base.** The worktree was first created on the wrong base
  (`cef0de4e`). It was moved onto `v3-poc` `a152b4d1` before any edit.
- **Decision.** Go, drafted as Proposed in
  [ADR-0075](../../decisions/adr-0075-v3-poc-go-no-go.md). It carries
  disclosures (a)–(h) and the risks the owner must accept (1–17).

**Outcome:** ADR-0075 created

**DoD:**
- [x] All ACs pass; full test suite green (no regressions).
      _ACs 1–4 are met (Findings, Judging phase, ADR-0075). This spike changed
      no code or tests: every 132-03 commit touches docs only. It cannot regress
      the suite, so the suite was not re-run for this close-out. The evidence is
      the run records in `jig-stage1-evidence` (`RUNS-s3.md`, `JUDGE-s3.md`,
      `PROBES-s3.md`) and ADR-0075._
- [x] Implementer test coverage exercises each AC with at least one
      fixture. Edge cases listed in the slice are covered explicitly.
      _The spike changed no code, so it has no fixtures or tests. Each AC is
      evidenced by the run records (`scored-s3/`, `judged-s3/`, `probes-s3/`)
      and ADR-0075._
- [x] Each new test has been shown to fail when its feature is removed —
      the test is capable of failing, not vacuously green (mutate the
      feature, watch the test go red, restore).
      _No new tests, so nothing to mutate (no code changed). The evidence is
      the run records and ADR-0075._
- [x] Reviewed by `reviewer` subagent. Reviewer prompt built by
      `review.py`.
      _The reviewers were fresh `general-purpose` subagents, the type
      `review.py subagent-type` returns when jig runs from source. The
      prompts came from `review.py implementation` (compliance) and
      `review.py pr-review` (craft), as the verdict files in `reviews/`
      record._
- [x] Implementation review passed.
- [x] Deviation log produced under this slice heading.
- [x] Reconciliation sweep produced under this slice heading.
- [x] Reconciliation review passed.
- [x] `docs/refinement-todo.md` updated if any decisions were
      deferred during implementation.
      _Checked: the deferral is recorded in the 132-01 entry, which was
      re-routed in 94e8e075 and deeee8a5. Its trigger has since fired, and the
      close-out commit bccc9810 marks it RESOLVED, with pointers to the work
      that took each item._

### Close-out (post-DONE)

These items can only be ticked AFTER the final `RECONCILED → DONE`
transition. Slice-land's `check_dod` (slice 009-01) excludes them
from the count.

- [x] `docs/specs/README.md` regenerated by `workflow.py status-board`.
      Notes column receives any load-bearing per-slice invariant
      (it's preserved across regen). Done: spec 132 rolls up to DONE, and the
      132-03 row's Notes carries the ADR-0075 outcome.
- [x] Primer hygiene per spec 025-01 rule: **if this slice closes the
      spec** (all non-deferred slices DONE), check `CLAUDE.md`,
      `AGENTS.md`, and scaffold templates when present, then **compress**
      the spec's Active-specs entry — drop facts derivable from the
      spec dir + status board, migrate load-bearing per-slice
      invariants to the status board Notes column, keep at most a
      one-liner only for cross-cutting facts. If the spec is still
      in flight (other slices DRAFT / READY / IN_PROGRESS), leave
      the entry. If this slice introduces a new skill, add or
      update its row in the Skills table.
      Done: this slice closes spec 132, and `CLAUDE.md`, `AGENTS.md` and the
      scaffold templates carry no spec 132 entry, so there is nothing to compress.

**Anti-horizontal-phasing check:** After this slice, the owner has a
decision with evidence: adopt v3 (and start release scopes 4–5), change
it, or stop, without building anything further on an unproven design.

### Deviation log (after reconciliation)

The original spec is preserved above. Implementation notes:

**1. Deviations from the planned shape.**

1. **Pre-run changes, not deviations.** Frame-critique round 1 added the v3-lite arm
   and row L and raised the cumulative stop from 900 to 1,050 credits (cd4c06fa). The
   G1 gate review produced the pre-registration addendum (e0b0a321, 93bc8fc4),
   including the one matrix deviation registered in advance: scaffold-free v3 starts
   (item 5). No §5 threshold or kill criterion changed.
2. **Runs as registered.** All 20 scored runs ran in §4 order. None was invalid or
   re-run. Plugin delivery loaded every arm, so the §4 fixture-install fallback was not
   used. No run-time matrix deviation was recorded (AC 1). `RUNS-s3.md` records three
   harness readings before scoring:
   - The independent re-run writes the v2 fixture's test command into v3 copies, so
     both arms use one runner.
   - Main-agent and subagent blocks are counted apart; only main-agent blocks enter
     row L, A1b and the override rule.
   - Row L's "next result after a substantive block" is measured once, at run end.
3. **Forced P1 probes, added after judging.** None of the five live safety paths
   fired in the scored runs. The only earlier stop block (132-01 AC 5 smoke) was a
   subagent block. The plan had no separate P1 probe runs, so six unscored forced probes
   were run to settle "each live probe fires" (`PROBES-s3.md`, evidence `4288d6b`, 34.55
   credits). They added evidence, not a bar. P1 is "met, with named risks" (ADR-0075 (d),
   risks 7 and 15). The first ADR draft had scored P1 before the probes ran (§2 below).
4. **Row L not shown.** 4/4 ties, 0 wins, 0 substantive catches, 0 main-agent blocks.
   AC 4 allows "not shown" as a pre-registered reading, so this is an outcome, not a
   deviation. Two scoring corrections were made before the final numbers:
   - The scorer first used tdd exit == 0, which also needs main to fail. It was
     corrected to addendum 8's base/HEAD wording before aggregation; bug3 is identical
     under either rule.
   - `JUDGE-s3.md` first counted 0 overhead blocks (main agent only). It was corrected
     to count the 12 subagent `NO_SUBJECT` blocks (8 in the bug runs) as layer
     overhead (94e8e075, deeee8a5).
5. **J1 worktree base.** The worktree was created on `cef0de4e` (tag
   `archive/v3-poc-2026-12-08`, the pre-reset tip). It was moved onto `v3-poc`
   `a152b4d1` before any edit, so the record is unaffected.
6. **Credits.** 781.16 scored + 60.45 unscored (3 load checks + feature smoke) + 34.55
   P1 probes = 876.16 of the 1,050 cap. The stop never fired. The cost of the 16 Opus
   judges is unknown, not zero, and is excluded (ADR-0075 (f), risk 14). All work
   finished on 2026-12-09 (commit dates), before the planned Dec 10–19 window opened.
7. **Judging as run.** AC 2's 12 judge pairs ran as 12 paired X/Y packets, one fresh
   blinded Opus judge each, plus 4 single v3-lite packets (addendum 8): 16 judges in
   all. Blinding was weak: 10/12 arm guesses were right. That is reported and unscored
   (addendum 10).
8. **Harness disclosures.** The doctest re-run hit a relative-import error in both arms,
   so judges read the doctests from the diff. Some bug re-runs print "main is HEAD". The
   bug3 rubric names `recipes.py`, but the fix is in `more.py`.
9. **C3 raw count not summarized.** Addendum 1's raw per-file count is in each run's
   `scored-s3/<token>/record.json` (v3 features 2, 2, 3, 2; v2 features 2 each). It is
   not carried into Findings or ADR-0075. It is not decisive.
10. **X: some cells neither reported nor null.** AC 3 asks for X "with unknowns as
    null". Findings and ADR-0075 leave out three things (values in items 10–12 are from
    `jig-stage1-evidence` at `663fb89`):
    - **The v2 bug baseline (the 8 reused A runs).** Its cost and wall time are
      recorded in `RUNS-s2.md`: a mean of 29.77 credits and about 126 s. Helper calls
      are recorded only for the 4 rep-1 runs (9, 8, 0 and 12, in
      `scored-c2/<token>/inspect-v3.json`), not for rep 2. None of this was reported
      in 132-03.
    - **v3-lite jig calls.** `summary-mechanical.json` has 13 in all (2, 3, 4, 4).
    - **Totals, not means.** The Findings call counts are totals across runs: v3 bugs
      28 over 8 runs (mean 3.5), v3 features 29 over 4 (mean 7.25), v2 feature helper
      calls 51 over 4 (mean 12.75). Per-run values are in `record.json`.
11. **Untracked files at run end not reported.** Addendum 1 says they are reported
    separately, but they appear nowhere in Findings or ADR-0075. The `untracked_end`
    field of each `record.json` is empty for all 16 v3 and v3-lite runs. Three of the
    four v2 feature runs (20f01b3c, c2f28767, 391d5e73) left two untracked review files
    each (`docs/specs/001-*/reviews/slice-01-{compliance,craft}.md`). C3 is unaffected.
12. **Addendum 2's v2 bug rep count is wrong.** It says the v2 bug baseline has
    one rep per bug ("2 vs 1"). In fact it has 8 runs, two per bug (`RUNS-s2.md`):
    - **Rep 1** is the cohort-2 A runs reused in Stage 2.
    - **Rep 2** is Stage 2's own A runs.

    E1's v2 figure of 5/8 is the Stage 2 s5 label over those 8 runs (bug3 reps 1–2 and
    bug4 rep 2 are false). The spec Risks' "Stage 2's 6/8" is a different arm, the
    reduced arm R, also n = 8. Each v3 rep k was judged against v2 A rep k of the same
    bug (`label-key-s3.json`), so 8 distinct v2 runs were used and none twice. Q1's
    per-task means therefore cover 2 reps in both arms. The reading is unchanged,
    because every item was met.
13. **Release plan moved to `committed` at close-out.** The close-out commit bccc9810
    changed `docs/releases/jig-v3.md` from `candidate` to `committed`. That rests on the
    owner's explicit decision of 2026-12-13, recorded in the plan's Status line and in
    the commit message, not in this slice. This slice and ADR-0075 only supply the
    evidence it cites.
14. **Claim handed over at REVIEWED.** `claimed_by` moved from
    `r1-132-03-comparison-runs` (the finished comparison-run session) to
    `claude/v3-close-132-03` in the REVIEWED transition (96e4fb67). The status board
    still shows `IN_PROGRESS (r1-132-03-comparison-runs)` until it is regenerated at
    DONE.

**2. Reviewer findings folded back.**

- **Frame critique** (`reviews/slice-03-frame-critique.md`; spec "Frame critique"):
  - Round 1, needs-changes: v3-lite ablation, row L, bounded ADR claim, primer
    confound, rubric bias and the v2 E1 measure (cd4c06fa).
  - Round 2, needs-changes: row L paired on a trailer-independent outcome, blocks
    classed substantive or overhead, scope narrowed to in-session hooks (1e1bec12).
  - Round 3, pass. Its notes went into `spec.md` (9d9becb5): mechanical reason codes and
    catch rule, and uncommitted work scored from the working tree.
- **G1 gate review** (pre-run, fresh Opus): needs-changes, which produced addendum
  items 1–11. The re-check passed after the K3 fixes (DoR). No verdict file exists in
  `reviews/`; the DoR line and the addendum are the record.
- **ADR-0075 review, fixed in 94e8e075:**
  - Removed the claim that a main-agent block fired live.
  - Marked P1 and kill criterion 2 pending forced probes.
  - Completed the affected-ADR table: 0015, 0016, 0018, 0029, 0040, 0044, 0048, 0053
    and 0061.
  - Added risk 15 and re-routed the refinement-todo entry.
  - Added disclosure (h) and risk 16 (extensibility not measured), and counted the
    subagent blocks as overhead. 8971a225 had disclosures (a)–(g) and risks 1–14.

  No verdict file exists; the commit is the record.
- **Probe re-score (deeee8a5).** P1 met with a named risk and kill criterion 2 not
  tripped. Risk 6 was rewritten as the soft end-of-turn block and risk 7 as the
  compound-commit bypass; both date from the 8971a225 draft. Risk 17 was the only new
  risk. The provisional framing was dropped.
- **Accuracy fix (d47e85f0).** The 9-block loop ended at the run's
  `--max-autopilot-continues 8`, not at an isolated A-1 host cap. P1's named risks are
  risk 7 plus the unprobed forms in risk 15.
- **Later ADR-0075 edits came from sibling slices and the owner, not from 132-03.**
  - **e59940ef (132-04)** created the `## Owner decision` section (the conditional go,
    first dated 2026-12-10) and updated the P1 row and risks 7, 8 and 15.
  - **6e587e84 (132-05/06)** changed the conditional-go date to 2026-12-09 and
    rewrote the ADR-0018 row.
  - **e4acabfa (132-04 cross-review, carrying 132-05's stop cap)** revised:
    - the owner-decision paragraph;
    - the P1 row;
    - disclosure (d), adding the stop-loop cap;
    - the ADR-0018 row;
    - risk 6 (the cap);
    - risk 7 (scan hardening).
  - **0be0bf3f** touched only risk 7.
  - **9ed2baa7** recorded the acceptance. It also carried 132-05's results into
    disclosure (f), risk 9, open question 2 and the Consequences host-trees bullet.
  - ADR-0076 §4 records that ADR-0075's ADR-0037 row ("fresh-main verdict") is
    inaccurate. It is a correction there, not an amendment here (ADR-0010).
- **This slice's implementation review.** Compliance and craft both passed on
  2026-12-13 (`reviews/slice-03-compliance.md`, `reviews/slice-03-craft.md`).
  - Compliance's medium findings are folded in as §1 items 10–12, the §3
    close-out list and the ADR-0075 sweep row.
  - Craft's nits are folded in as the refinement-todo DoD note, the release-plan entries
    (§1 item 13, sweep) and the conditional-go vs acceptance wording.
- **Reconciliation review, run twice** (`reviews/slice-03-reconciliation.md`, both on
  2026-12-13):
  - The first pass returned needs-changes. 6d22ebf5 folded it in: the ADR-0075 commit
    credits above, the deeee8a5 wording, the completed ADR-0075 sweep row, the
    reviewer DoD tick, the cd4c06fa and 96e4fb67 doc edits in §3, and memory
    candidate (1).
  - The second pass passed, with low-impact notes folded in afterwards:
    - risk 16 under 94e8e075;
    - the ADR-0075 row's exclusion rule and its three additions;
    - the verdict-file sweep row;
    - the claim hand-over (§1 item 14);
    - the release plan's line 37.

**3. Doc updates.**

- **This file:** addendum, DoR, Findings, Judging phase and Outcome.
- **ADR-0075:** drafted in 8971a225 and revised in 94e8e075, deeee8a5 and d47e85f0. It
  was indexed in `docs/decisions/README.md` in 8971a225, and 9ed2baa7 changed the entry
  to Accepted.
- **`spec.md`:** open owner decision 4 (budget) marked approved (ef6aa9e9).
- **`docs/refinement-todo.md`:** the 132-01 entry was re-routed to ADR-0075 (94e8e075)
  and extended with the three probe defects (deeee8a5).
- **`docs/specs/README.md`:** the 132-03 row was moved to IN_PROGRESS (8971a225).
- **`docs/releases/jig-v3.md`:** the Appetite's live-run stop went from 900 to 1,050
  credits, with frame-critique round 1 (cd4c06fa).
- **Close-out commit bccc9810:**
  - This file's DoD, deviation log and sweep.
  - `spec.md` `## Slices` gains 132-04, 132-05 and 132-06.
  - The `docs/refinement-todo.md` 132-01 entry is marked RESOLVED.
  - `docs/releases/jig-v3.md` Status goes from `candidate` to `committed`, by the
    owner's decision (§1 item 13).
- **Review fold-in commit 96e4fb67:**
  - The compliance and craft verdicts are recorded; status moves to REVIEWED.
  - In `docs/refinement-todo.md`, the RESOLVED heading gets its date (2026-12-13).
    The superseded Deferred, Re-routed and Resolution-trigger lines are struck. The
    resolution now cites the acceptance as "go on direction" (Option A).
  - The `docs/releases/jig-v3.md` Status line now cites ADR-0075's acceptance, not the
    conditional go.
- **No code or tests changed.** No 132-03 commit changes code or tests. The harness
  (`run_s3.py`, `post_s3.py`, `feature-fixtures/v3_fixtures.py`, `build_v3_arms.py`)
  and all run evidence live in `jig-stage1-evidence`: `16a1b3c` (runs), `4288d6b`
  (probes) and `663fb89` (judging).

**4. Plan adherence.**

- **AC 1 met:** 20/20 runs as registered; load checks per arm and the v3 feature smoke
  passed.
- **AC 2 met:** the label key stayed closed until all 16 verdicts were saved
  (`judged-s3/`).
- **AC 3 met:** the per-bar table, row L reading and kill criteria are in `JUDGE-s3.md`
  and the ADR-0075 Results. X is reported for the v3, v3-lite and v2 feature arms,
  with judge cost unknown; the cells left out are in §1 item 10. No threshold changed
  after the runs started: the addendum predates the first run, and the probes added
  evidence, not bars.
- **AC 4 met:** ADR-0075 was drafted as Proposed: go, a bounded claim, row L "not
  shown", the five expected supersede candidates plus nine more, and risks 1–17.
- **Owner decision** (ADR-0075 "Owner decision", 2026-12-09). First a conditional go
  with four conditions, then Accepted (Option A) with two gates before v2 is removed.
  Where each was carried out:
  - (1) Commit secret-scan bypass: 132-04, `DONE`. A post-hoc `SECRET_COMMITTED` scan
    runs at Stop and in CI, hardened after a cross-review.
  - (2) CI checker run from the base: 132-04, `DONE`. Residual: the workflow YAML still
    comes from the PR head (risk 8).
  - (3) Claude host parity: 132-05, `DONE`. Parity met.
  - (4) Codex parity if feasible: 132-05, `DONE`. It works, with named gaps: no
    SessionStart primer in `codex exec`, hooks need trust, and hooks are a guardrail,
    not a boundary.
  - Gates before v2 is removed (A-4 squash probe; one live CI run with a required
    `jig-check` and CODEOWNERS): 132-07, `DONE`. A-4 passes with the COMMIT_MESSAGES
    squash settings and fails with PR_BODY or BLANK (a repo setting, not code). The
    required check blocked the bad PR and passed the good one.
  - The owner's install-and-toggle comparison: 132-08, `DONE`. Remote install and the
    primer in a live Copilot session are unverified.
  - 132-06 (host-harness leverage) is follow-on work, not one of the four conditions.
    The architecture decisions that follow are ADR-0076 (Accepted) and spec 133.
- **Anti-horizontal-phasing check met:** the owner had a decision backed by evidence
  and took it.

### Reconciliation sweep

Record the drift-prone surfaces checked during reconciliation. The transition
gate only requires this subsection to exist; the reconciliation reviewer judges
whether coverage and rationales are honest.

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | Checked: it does not mention v3 or spec 132, and this spike changed no code. v3 has its own `v3/README.md` (132-08). The front door changes with the v2-removal work (release scope 5). |
| `docs/specs/README.md` | `updated` | 8971a225 moved the row to IN_PROGRESS. `workflow.py status-board` regenerates it at RECONCILED → DONE (close-out item). This is the last open slice of spec 132 (01, 02 and 04–08 are DONE). Suggested Notes entry: "ADR-0075 Accepted: go on direction (Option A) after a conditional go; row L not shown; P1 met with named risks 7/15". |
| `docs/product-vision.md` | `no-op` | Checked: it describes v2 and has no v3 or spec 132 text. ADR-0075's accepted decision is a go on direction only (Option A), and v2 stays on `main` until the two removal gates and release scope 5, so this spike calls for no vision change. |
| `docs/architecture.md` | `no-op` | Checked: v2 module boundaries only. This spike changed no module or contract. v3's architecture is ADR-0076, which defers ADR status changes to the v2-removal change. |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | This slice closes spec 132. Checked `CLAUDE.md`, `AGENTS.md`, `templates/CLAUDE.md.template` and `templates/AGENTS.md.template`: none has a spec 132 or v3 entry, so there is nothing to compress. No new skill. Branch routing: see the roadmap row. |
| `docs/inbox.md` | `no-op` | Checked: no v3 or spec 132 item to resolve. |
| `docs/refinement-todo.md` | `updated` | Updated during the slice (94e8e075, deeee8a5). At close, the entry "v3 bug-path open probes and kernel limits (spec 132-01)" had met its trigger (ADR-0075 Accepted on 2026-12-09; A-4 ran in 132-07), so the close-out commit bccc9810 marks it RESOLVED with pointers to 132-04, 132-05, 132-07, 133-02..04 and ADR-0076 §2-3. 96e4fb67 dates the heading, strikes the superseded lines and cites the acceptance as "go on direction" (Option A). |
| `docs/memory/**` | `deferred` | memory-sync not run. Two candidate learnings, not yet in `learnings.md`: (1) a hook block can come from a subagent, because Copilot `agentStop` fires for subagents. The hook can tell from its own payload: a subagent's `agentStop` carries `agentId` / `parentAgentId` and a main-agent stop carries neither (133-02); 133-03 skips subagent stops on that signal. In the transcript (`events.jsonl`), the marker is `parentToolCallId`. The first ADR-0075 draft counted the 132-01 smoke's subagent block as a main-agent block (94e8e075). (2) "Never fired in the scored runs" is not "can't fire": force an unscored probe before scoring a fire-or-name bar. Owner: `/jig:memory-sync` at close-out. |
| `docs/decisions/README.md` / ADR index | `updated` | ADR-0075 was indexed in 8971a225 and changed to Accepted in 9ed2baa7. Checked: the line reads "(2026-12-09, Accepted)". |
| Additional live prose / generated templates touched by this slice | `no-op` | Nothing beyond the itemised rows below, which carry their own dispositions. No generated template was touched, and nothing under `v3/` changed. |
| `docs/specs/132-v3-poc/reviews/slice-03-{compliance,craft,reconciliation}.md` | `updated` | Verdict files this slice added. Compliance and craft (both pass) were recorded in 96e4fb67. The first reconciliation pass (needs-changes) was recorded in 6d22ebf5. The second reconciliation pass (pass) is recorded in the closing commit. |
| `docs/specs/132-v3-poc/spec.md` | `updated` | Touched by this slice (owner decision 4, ef6aa9e9). The close-out commit adds the missing 132-04, 132-05 and 132-06 to `## Slices`; `workflow.py status-board` rolls the frontmatter status up to DONE once this slice is DONE. |
| `docs/decisions/adr-0075-v3-poc-go-no-go.md` | `deferred` | An Accepted record. **Rule:** list every passage that states as current something later work (the acceptance, 132-04..08, 133-02..05) made untrue or incomplete, plus two errors present from the start (under Other). **Left out:** passages that record what the POC observed or measured at the time. One example is risk 13's "The index is 2,573 bytes" (line 344): it measures the POC build, although `v3/plugin/index.md` is now 5,103 bytes. Also left out are passages ADR-0075 forwards to ADR-0076 itself (lines 32–33): open questions 1, 3 and 4, and the "Architecture ADR decides" fates for ADR-0048, 0015, 0053 and 0040 (lines 257, 261–263). Line numbers are as of 96e4fb67. **Decision status:** "Status stays Proposed" (line 22); "The decision stays **Proposed**" (line 239); the Accepted paragraph calls "132-04..06" the conditional-go fixes (lines 29–30), though 132-06 was not one of the four conditions. **Probes:** A-4 "being run in slice 132-07" in disclosure (f) (line 168) and risk 9 (line 337), and risk 8's "never exercised live" (line 327) and "still no live Actions run" (line 331); 132-07 ran A-4 and a live CI gate. A-2 is called open in disclosure (f) (lines 166–167), risk 9 (line 336) and open question 2 (line 398); 133-02 AC 3 closed it for v3. **Hooks:** risk 6 "It also blocks every subagent stop" (line 316); 133-03 skips subagent stops. "Agent sees only 'hook exited with code 2'" appears in disclosure (d) (lines 146–147) and risk 17 (lines 366–368). 132-04 added the deny JSON, and 133-02 AC 2 found Copilot shows the reason on the exit-2 path; Claude Code and Codex show it too (132-05). "Copilot's `stop_hook_active` is unknown" in disclosure (d) (line 144) and risk 6 (lines 315–316) should be **reworded, not dropped**: 133-02 recorded the field on Copilot `agentStop` payloads, but whether the cap works on Copilot is still unverified. **Kernel limits (risk 15):** "600 s timeout equals the two 300 s teeth legs" (lines 352–354); 133-04 raised the Stop hook timeout to 660 s, and the fail-open part stands as accepted in ADR-0076 §2. "`+refspec` pushes and `git clean -fdx` are not covered" (lines 361–362); 133-05 denies both, and delete refspecs remain an accepted residual. **Host trees:** the ADR-0018 row's Relevance clause "One tree was tested on Copilot CLI only" (line 258) is contradicted by its own fate cell, which records 132-05's Claude Code and Codex runs. **Other (errors from the start):** the ADR-0018 fate cell has a run-together sentence ("no end-to-end Codex task run Per-host manifest files only", line 258). The ADR-0037 row's "fresh-main verdict" (line 252) was inaccurate against the code from the draft on; ADR-0076 §4 corrects it. Amending the record needs explicit owner approval (ADR-0010, spec 102). Owner: repo owner. Trigger: approval of an `## Amendments` entry. |
| `docs/releases/jig-v3.md` | `deferred` | Scope 3 is this slice. Frame-critique round 1 raised the Appetite's live-run stop from 900 to 1,050 credits (cd4c06fa). The close-out commit bccc9810 moved Status from `candidate` to `committed`, by the owner's decision of 2026-12-13 (§1 item 13). 96e4fb67 rewords the Status line to cite ADR-0075's acceptance (go on direction, Option A, with two removal gates) rather than "the conditional go". Four parts are still out of date: (1) the Defer row "Codex and Claude live parity … No v3 runs there" (132-05 ran both); (2) "Scopes 4-5 … None yet" (spec 133 exists); (3) the JIG Handoff's "slices 132-01..03"; (4) line 37, "probe the cap in 132-01/132-03": neither slice isolated Copilot's 8-block host cap (132-03's probe ended at the run's `--max-autopilot-continues 8`), and jig's own stop-loop cap came later, from 132-05. The Status line says the decision was "given in the same request that closed slice 132-03"; that lands in the same change as the DONE transition, so it needs no rewording. Owner: the release-plan owner, through a `shaper:shape-release` re-shape. |
| `docs/roadmap.md` / `CLAUDE.md` branch routing | `deferred` | Both say `main` is the sole active line. Since ADR-0075's acceptance (go on direction, 2026-12-09), v3 has been built on `v3-poc` (`3.0.0-beta` tags). Changing that is not this spike's job. Owner: the v3 release work (release scope 5), once routing v3 to `main` is decided. |
