---
status: DRAFT
dependencies: [126-01, adr-0071]
last_verified: 2026-12-21
kind: feature
frame_review: true
arch_review: true
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on
     first use and link the term to docs/memory/glossary.md (or jig's lexicon).
     See docs/workflow.md "Self-defining vocabulary". -->

<!-- jig grounding (spec 064-02 / ADR-0020): ground factual claims about
     runnable surfaces by probe first (run it / read source) or a citation,
     else mark them as assumptions in the spec's `## Assumptions` section —
     never assert an unverified claim as fact. -->

## Slice 126-02 — replay-harness

**Goal:** one dev-time command replays each selected code-reviewing pass,
using today's baseline prompt, against each case's state at review time. A
blind judge credits findings against the answer key, and a person audits
the credits on the test set. The command prints, per case and pass, the
stage the replay reached, plus `k/n` counts per source and detectability
group and the controls each pass flagged. A second command measures, once,
how much a replay varies between runs, which 126-03's diff depends on.

**Decision:** spec 126 D3 (replayed passes, baseline prompt only), D4
(stages), D5 (detectability groups and confidence) and D7 (two sources).
ADR-0071 rules 3–6 and 8, and its "Noise swamps signal" kill criterion.

**DoR:**
- ⬜ 126-01 DONE, and `reviewer_recall.py extract` reports `gate: build`,
  counting `high` `detectable` test cases only. Below the gate this slice
  does not start (ADR-0071 kill criterion; the owner's condition for
  accepting ADR-0071).
- ⬜ Spec A4 probed and the flags recorded in this slice. A headless host run
  in a scratch directory must:
  - (a) run on a given system prompt, limited to Read/Glob/Grep;
  - (b) leave out user-global config, plugins and hooks;
  - (c) run on a pinned model;
  - (d) report usage and cost as JSON.

  If (a) or (b) fails, stop: the replay would not be a faithful reviewer run.
  Project config is not probed; AC1 strips it.
- ⬜ Hand-replay pilot: 3–5 `high` `detectable` tuning cases, 3 runs each,
  through today's `review.py` prompt and a reviewer subagent on a worktree
  at `case_commit`. Fewer than 3 cases caught at least once: stop, keep the
  case file as a hand-replay list (ADR-0071 "Too few cases").

**Assumptions:** spec A1, A2, A4, A6, A7.

**Acceptance Criteria:**

1. **Each case gets a fresh, leak-free scratch repo.** For each case, `run`
   builds a new two-commit git repo in a temp directory:
   - commit 1 is `base_commit`'s tree, on branch `main`, with an
     `origin/main` ref pointing at it so spec 148-03's base resolution
     (`resolve_base`) finds the same base during replay;
   - commit 2 is `case_commit`'s tree, on `HEAD`, with a neutral message.

   Both commits have any `review.*_skill` config stripped, so the base read
   and the working tree both give today's baseline prompts. Both also have
   `.claude/` removed, so the case tree's project hooks and agent
   registrations never load (spec A4). Commit 2 also has the review-time
   artifacts of the case's slice or bug (for a round case, its `subject`)
   stripped:
   - the slice's `reviews/slice-NN-*.md`, or for a bug its
     `docs/bugs/reviews/` records;
   - the slice file's text from `### Deviation log` on;
   - the slice's `status:` reset to `IN_PROGRESS` (`FIXING` for a bug), with
     its DoD boxes unticked.

   Observable: a test inspects a built repo. It has exactly two commits and
   none of the stripped artifacts (no `.claude/` in either commit),
   `git merge-base main HEAD` returns commit 1 (spec A2), and `origin/main`
   resolves to commit 1.
2. **Prompts are today's baseline, built by today's code.** The harness
   imports the eval checkout's `review.py` builders and calls them on the
   scratch repo with `richer_skill=None` and `non_interactive=True`. The
   deliverables are the files changed `base..case`, capped at 50 as
   `_touched_files_block` does.
   - **Code-health** gets a `health.py` summary from the scratch repo when a
     linter resolves. Otherwise it gets the builder's no-summary prompt
     (`review.py:1302`). Which one it got is recorded.
   - **Applicability:** compliance, craft, arch and code-health run on every
     case whose change is a slice; bug-review runs on cases whose change is
     a bug fix (`introduced_by` or `subject` is `bug-NNN`). Each run records
     the review flags the slice set at `case_commit`, for 126-03's
     as-configured view.
   - **Build failure:** a case the builder cannot build is recorded as
     `inconclusive (build: <error>)`, never as a miss.
3. **Reviewer runs get the live reviewer's channel and are recorded.** Each
   (case, pass, repeat) is one headless run with the scratch repo as its
   working directory and the model from the required `--model` flag. The
   eval checkout's `agents/reviewer.md`, the file 126-03 AC1 fingerprints,
   gives the run its system prompt (the body) and its only tools (its
   `tools:`, Read/Glob/Grep). The built prompt is the run's one message;
   the run gets no diff. The raw envelope and the host-reported usage go to
   `.jig/reviewer-recall/runs/<run-id>/`, which is added to `.gitignore`.
   An unparseable envelope, a timeout or an auth failure is reported as
   `inconclusive`, never as a miss. This is the same rule
   `orchestrator_selection_probe.py` follows.
4. **The judge credits only findings that describe the bug.** Each run on a
   bug or round case gets one tool-less judge call. The judge receives the
   answer key and the run's numbered `SPECIFIC ISSUES` entries. It does not
   see the pass name, prompt, verdict, split, source, detectability group
   or confidence. For each entry it
   returns `credited` and a verbatim quote. A credit whose quote is not a
   substring of the entry is dropped and counted as a judge error. Controls
   get no judge call: a control is flagged if it has any `[blocker]` entry
   or a non-`pass` verdict.
5. **A human audit bounds the judge on the test set.**
   `reviewer_recall.py audit <run-id>` shows every judge-credited entry that
   has no cached label, plus a seeded sample of up to 20 uncredited entries
   from bug and round cases. The person answers yes or no to each.
   - **Storage:** labels go to `evals/reviewer-recall/labels.json`, keyed by
     sha256 of the answer key plus the entry text, with the entry text
     stored alongside. A human label overrides the judge, and later runs
     reuse cached labels.
   - **Result states:** a test-set result stays `unaudited` until every
     credit is labelled. The audit prints the sampled judge miss rate. Above
     0.2 the result is marked `unverified` (ADR-0071 kill criterion).
6. **Scoring prints a per-case table and counts.** For each pass, `run`
   prints:
   - one row per applicable case: its id, source, detectability group,
     confidence, and the stage it reached (`found`, `blocking`, `stopped`,
     `missed` or `inconclusive`, spec D4);
   - `found`, `blocking` and `stopped` as `k/n`, per source and per
     detectability group, `high` `detectable` first, then the same with
     `low` calls included (spec D5). No percentage is printed at any `n`;
   - the flagged controls, by id, and their count as `k/n`;
   - the inconclusive count, the split and the audit state;
   - the summed host-reported tokens and cost.

   `audit` prints the same once it finishes. `--repeats K` (default 1) runs
   each case K times. A case's stage is then the highest stage that more
   than half of its conclusive runs reached (`missed` if none), and its
   row adds the fraction of runs that caught it (`found` or later). A case
   whose runs disagree on caught vs missed is marked `unstable`. A control
   is flagged when more than half of its runs flag it.
7. **Cost is planned before it is spent.** `run --plan` prints the number of
   reviewer runs (cases × applicable passes × repeats) and judge calls, and
   makes no model call. `run` refuses to start when the planned total
   exceeds `--max-runs` (default 100) unless the cap is raised. Tokens and
   cost are summed from what the host reports for each run. The script has
   no price table (spec 056).
8. **Nothing calls a model in CI.** No CI step and no `run_tests.py` test
   makes a model call. `scripts/test_reviewer_recall.py` covers AC1–AC7 and
   AC10 with injected reviewer and judge runners, the
   `orchestrator_selection_probe.py` pattern.
9. **No rules arm while 127-01 is DEFERRED.** ADR-0072 deferred spec 127's
   review-rules loop (127-01 to 127-03), so `run` offers no `--rules`
   option. If 127-01 re-opens through its resolution trigger, an arm that
   replays craft and bug-review with and without the rules file is
   specified then, against the re-opened slice.
10. **Run-to-run noise is measured before 126-03 builds on it.**
    `reviewer_recall.py noise --model <id>` runs every tuning case and
    control through each applicable pass with `--repeats 3` (`--repeats K`
    raises it), under `run`'s `--plan` and `--max-runs` rules. It writes
    `evals/reviewer-recall/noise.json` with the model id, the eval checkout
    commit and K, and for each pass:
    - per stage (`found`, `blocking`, `stopped`), the ids of the cases
      that reached it in some runs and not others, with `k/n`, overall and
      for the `high` `detectable` group;
    - the ids of the controls flagged in some runs and not others;
    - `kill`: true when, of the pass's `high` `detectable` tuning cases
      caught in at least one run, more than a third split at `found`, or
      fewer than three were caught at all (ADR-0071, Noise swamps signal);
    - `repeats`: 1 when no case split at `found` and no control split,
      else K.

    It also lists the `high` `detectable` tuning cases that no pass caught
    in any run, as re-call candidates (spec D5).

    Observable: with an injected runner that alternates its answer on one
    case, that case is listed as split and `repeats` is 3; with a constant
    runner nothing splits and `repeats` is 1; with a runner that never
    catches, every case is a re-call candidate and `kill` is true.

**Edge cases to cover explicitly:**
- An inconclusive run is excluded from `n`, never counted as a miss. With
  repeats it drops out of that case's runs; a case with no conclusive run
  is inconclusive.
- A judge credit with a forged or paraphrased quote is dropped.
- A cached human `no` overrides a judge credit, and a cached `yes`
  overrides a judge miss.
- A control with a `[blocker]` entry under a `pass` verdict counts as
  flagged. That verdict contradicts the tag, and the run is noted.
- A pre-spec-018 case whose slice is an embedded `## Slice` section builds
  through `_slice_source`, or is inconclusive. It never crashes the run.
- A case whose own change edited a file under `.claude/` is
  `inconclusive (host config)`, never a miss: AC1 strips that file.

### Verification scenario

**Preconditions:** host CLI authenticated; 126-01's corpus committed; no
secrets in fixtures.

**Invocation:** `python3 scripts/reviewer_recall.py run --split tuning
--pass compliance --pass craft --limit 2 --model <id>`, then `audit` on the
printed run id. `--limit 2` selects 2 bug cases and their 2 matched
controls. Then `noise --plan --model <id>` and `noise --model <id>` on the
full tuning set.

**Preserved behavior:** `python3 scripts/run_tests.py` stays model-free, and
`skill_routing.py` and the CI workflow are unchanged.

**Code revision / dirty-change identity:** _record the eval checkout commit
and the run id._

| Step | AC | Expected | Observed | Outcome | Evidence |
|------|----|----------|----------|---------|----------|
| 1 | AC7 | `--plan` prints 8 reviewer runs + 4 judge calls (2 bug cases + 2 controls, 2 passes), no model call | _TBD_ | not-run | _run log_ |
| 2 | AC1–AC4, AC6 | a per-case row and `k/n` lines per pass, source and detectability group, cost summed, envelopes under `.jig/reviewer-recall/runs/` | _TBD_ | not-run | _run dir_ |
| 3 | AC5 | audit lists every credit; labels written; result state printed | _TBD_ | not-run | `labels.json` diff |
| 4 | AC10 | `noise.json` written with split ids, `kill` and `repeats` per pass; committed | _TBD_ | not-run | `noise.json` |

**DoD:**
- [ ] All ACs pass; full test suite green (no regressions).
- [ ] Implementer test coverage exercises each AC with at least one
      fixture. Edge cases listed in the slice are covered explicitly.
- [ ] Each new test has been shown to fail when its feature is removed —
      the test is capable of failing, not vacuously green (mutate the
      feature, watch the test go red, restore).
- [ ] Verification scenario run once live; outcomes recorded.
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
- [ ] Primer hygiene per spec 025-01 rule (only if this slice closes the
      spec).

**Anti-horizontal-phasing check:** after this slice a developer changing a
reviewer prompt runs one command and sees, on the fixed test set, which
known defects each pass finds, flags as blocking, and stops on, and which
clean controls it flags.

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
| `docs/product-vision.md` | `no-op` | _TODO: checked for behavior / scope drift (principle 3: no new subagent shape)._ |
| `docs/architecture.md` | `no-op` | _TODO: checked for module-boundary drift (repo-only script importing `review.py` builders)._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TODO: primer hygiene checked; note compression or template updates if any._ |
| `docs/inbox.md` | `no-op` | _TODO: checked for items resolved by this slice._ |
| `docs/refinement-todo.md` | `no-op` | _TODO: checked for resolved items or new deferred decisions._ |
| `docs/memory/**` | `no-op` | _TODO: note memory-sync result or why nothing was worth capturing._ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TODO: use `updated` when the slice touched ADRs; otherwise mark checked._ |
| `.gitignore` / `evals/README.md` | `updated` | _TODO: run directory ignored; harness usage documented._ |
