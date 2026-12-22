---
status: DRAFT
dependencies: [adr-0070, 125-01]
last_verified: 2026-11-21
kind: feature
arch_review: true
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on
     first use and link the term to docs/memory/glossary.md (or jig's lexicon).
     See docs/workflow.md "Self-defining vocabulary". -->

<!-- jig grounding (spec 064-02 / ADR-0020): ground factual claims about
     runnable surfaces by probe first (run it / read source) or a citation,
     else mark them as assumptions in the spec's `## Assumptions` section —
     never assert an unverified claim as fact. -->

## Slice 129-01 — green-tests-before-review

**Goal:** before a reviewer subagent is spent on a slice, jig checks that the
full suite was green for the code about to be reviewed. The gate ships `off`;
jig runs it at `enforce` in its own config, and each refusal is written on the
slice with the code it saw, so a later green run shows whether the stop was
needed.

**Decision:** spec 129, "Which decision each slice extends" — a new gate on
spec 125's resolver, shipped `off`; jig runs it at `enforce` in its own
`scaffold.json` (ADR-0070 §3). ADR-0014 §5's shipped `REVIEWED` set is
unchanged unless the shipped default is later moved (ADR-0070 §5).

**DoR:**
- ⬜ ADR-0070 Accepted and 125-01 DONE (resolver, registry, header line).
- ✅ The green-tests check today runs only at landing
  (`skills/slice-land/land.py:322-367`), and the compliance pass is the first
  post-implementation prompt (`skills/spec-workflow/SKILL.md:523-537`,
  `review.py implementation`).
- ✅ `tdd.py run` records nothing (spec A1); a custom command's `{test}`
  token is dropped on a full run (`skills/tdd-loop/tdd.py:443`). In jig,
  `tdd.py run .` runs `python3 scripts/run_tests.py` through the tracked
  `.jig/test-command`, so it is jig's full suite (not probed for adopters,
  ADR-0070 §5); jig's contributor guide names the direct command instead
  (`CONTRIBUTING.md:210-216`, `:303-307`).
- ✅ `review.py` already writes the slice record when it builds an owner-review
  ask (`owner_review_asked_at`, `skills/independent-review/review.py:2240-2253`),
  and `workflow.py` already appends a dated log section to the slice it
  changes (`_append_release_log`, `skills/spec-workflow/workflow.py:5908-5915`).

**Acceptance Criteria:**

1. **A full run is recorded.** `tdd.py run <dir>` with no `--test` and no
   `--test-path`, where `<dir>` is the project root, writes
   `.jig/last-test-run.json` there: the exit code, the code identity captured
   before the run started, and the finish time, plus the identities of the
   last 20 green full runs, carried over from the previous record (AC5 reads
   them). A targeted run writes nothing. A failed write never changes
   tdd.py's output or exit code. The path joins
   the scaffold's runtime-state ignore block
   (`skills/scaffold-init/scaffold.py:3455` and neighbours) and jig's own
   `.gitignore`.
2. **Code identity.** A sha256 over the sorted list of every tracked or
   untracked, non-ignored file with its git blob id as on disk, leaving out
   the specs record tree (`project_layout.specs_dir`,
   `skills/_common/project_layout.py:144`), so that recording verdicts and the
   review flow's own slice edits do not make a green run stale, and the run
   record `.jig/last-test-run.json` itself, which a project scaffolded before
   129-01 does not ignore. The cost of leaving the specs tree out: a suite
   that reads it can go red on a specs-only edit while the record still reads
   `green` (jig's `scripts/test_board_integrity.py:94-98` fails on a stale
   `docs/specs/README.md`); `land.py prepare`'s own full run
   (`skills/slice-land/land.py:344-351`) is what catches that. The same gap
   makes a red caused by the specs tree, fixed by a specs-only edit, read as
   `false positive` in 125-02 (ADR-0070 §1). It depends on
   content only, not on `HEAD`: committing after a green run, with no content
   change, keeps the run green (test, commit, then review is jig's usual
   order). The record also keeps `HEAD` for AC9. This is
   129-01's own working-tree digest, not 149-02's deliverable-manifest helper:
   it identifies the tree a test run saw, not a set of named deliverables
   (spec A2).
3. **One check, six results.** A shared `_common` predicate returns:
   `green` (record for the current identity, exit 0); `red` (current
   identity, exit 1); `stale` (the latest record is for another identity);
   `missing` (no record); `no-runner` (no matching green or red record and
   `tdd.py detect` finds no runner — a docs-only change, treated like
   land.py's `warn`); `unknown` (identity cannot be computed, e.g. not a git
   checkout, or the tdd helper cannot be located — treated like land.py's
   `not_run`, `skills/slice-land/land.py:344, 351`).
4. **A registered gate at two points.** The gate is registered on 125-01's
   resolver as `tests-before-review`, env var `JIG_TESTS_BEFORE_REVIEW_GATE`,
   default `off`, rule "spec 129-01". `review.py implementation` calls it
   before printing the prompt, and `workflow.py transition … REVIEWED` calls it
   before the status write. No other prompt builder or transition calls it.
5. **Enforce records each refusal on the slice.** For `red`, `stale` or
   `missing`, `review.py implementation` exits 2 without printing a prompt,
   and `transition` refuses, each with 125-01's header line, the result and
   the fix (`tdd.py run .`); spec 125-03's reasoned `--override` passes a
   single transition when it exists. Before refusing, either point appends
   `- <date> — tests-before-review blocked at <site> (<mode> via <source>, code <id>): <diagnostics>`
   to a `## Gate block log` section on the slice (created if absent), as
   `_append_release_log` does. `<site>` is `implementation` or `→ REVIEWED`;
   `<id>` is the current code identity (AC2, 12 hex digits); the
   diagnostics name the result and, for `stale`, the paths (AC9), never
   file content. No `gate_blocked` sink event. The prefix up to `): ` and the
   `green at` sub-bullet below are the format 125-02 parses; the diagnostics
   are free text it shows and never parses. Tests pin both forms, and that a
   line whose diagnostics contain `): ` and ` — ` is written whole. A failed
   write prints a warning and changes neither the refusal nor the exit code.
   `green` and `no-runner` print nothing. `unknown` prints one note, records
   nothing and does not refuse. **Earlier lines are resolved** at both
   points, before the result is acted on: for each line of this gate on the
   slice with no sub-bullet, the check writes `  - green at <id>` under it,
   with the line's own identity if a green run of it is listed (AC1), else
   the current identity if the result is `green`; otherwise it leaves the
   line. 125-02 computes `false positive`, `caught` or `open` from these
   (ADR-0070 §1). The slice is outside the identity (AC2), so neither write
   changes the result.
6. **Off.** In `off`, the shipped default, nothing is checked; when `off`
   came from the env var or config, a `gate_bypassed` event is recorded
   (ADR-0070 §1).
7. **Docs.** spec-workflow SKILL.md "After implementation" says to run the
   full suite green with `tdd.py run .` before building the compliance
   prompt and names the gate and its mode; jig's `CONTRIBUTING.md` names
   `tdd.py run .` for the full run, since only it writes the record (a
   direct `python3 scripts/run_tests.py` leaves the result `missing` or
   `stale`); tdd-loop SKILL.md says a full run is recorded and why;
   slice-land SKILL.md says its own run stays the merge-time check;
   `docs/workflow.md` and `templates/docs/workflow.md.template` say the same
   in one line each.
8. **jig dogfoods it at enforce.** jig's own `scaffold.json` sets
   `gates.tests-before-review.mode: enforce`; a test pins that the shipped
   default stays `off` and that jig's config resolves to `enforce` with source
   `config`.
9. **`stale` names what changed.** The run record (AC1) also keeps each path
   that differs from `HEAD` when the run starts (tracked, or untracked and
   not ignored; the specs tree left out as in AC2), with a sha256 of its
   content. A `stale` result
   computes the same list now against the recorded `HEAD` and names the paths
   added, removed or changed between the two lists, sorted, at most ten plus
   `+N more`; if the recorded `HEAD` cannot be read it says
   `changed paths unknown`. The refusal and the block-log line carry the
   paths, never content. They are context, not the verdict: jig's suite
   reads its docs, so a docs-only `stale` can still be red; a later green
   run's identity decides the word (ADR-0070 §1). Tested:
   a green full run, then an edit to `README.md` only, gives `stale` naming
   `README.md` and nothing else; a further edit to a source file adds that
   file.

**Edge cases to cover explicitly:**
- Green full run, then a source edit: `stale`.
- Green full run, then a commit of exactly those changes: still `green`.
- Green full run, then `record-review` writes verdicts under the spec's
  `reviews/`: still `green`.
- A targeted green run after a full red run: still `red`.
- A record whose run started before an edit made during the run: `stale`
  (identity is captured at the start).
- Two worktrees of one repository: each has its own `.jig/` record, as with
  `.jig/spec-ref`.
- `stale` at `review.py implementation`: the line is on the slice before
  the command exits, and a `tdd.py run .` right after gives `green` (the
  line is in the specs tree, left out by AC2).
- A green full run outside `tdd.py` (in jig, `python3 scripts/run_tests.py`)
  and no record: `missing`.
- `stale` at `implementation`, then a green run, a source edit, another
  green run and `review.py implementation` again: the line gets `green at`
  its own identity, not the later one.
- `stale` at `→ REVIEWED`: one `blocked` line, no sink event; after a red
  run, a code fix and a green run, the retry passes and writes `green at`
  the new identity under it.
- A refusal at `implementation`, then `JIG_TESTS_BEFORE_REVIEW_GATE=0` for
  the next `review.py implementation`: the prompt prints, one
  `gate_bypassed` event, and the line keeps no sub-bullet (`open`).

### Behavioral rules (optional)

| Rule | Operation/control | Actor | State/precondition | Outcome | Rationale | AC |
|------|-------------------|-------|--------------------|---------|-----------|----|
| BR-1 | Build compliance prompt / `→ REVIEWED` | Orchestrator | Result `green` or `no-runner` | Proceeds, no note; resolves earlier lines | Nothing cheap is left to run | 3, 5 |
| BR-2 | Same | Orchestrator | `red` / `stale` / `missing`, mode `enforce` | Refused (exit 2) with result and fix; a `blocked` line with the code identity | Cheap checks before paid review; a later green run shows whether the stop was needed (ADR-0070 §1) | 5, 9 |
| BR-3 | Same | Orchestrator | Mode `off` | Proceeds; nothing checked | The shipped default (ADR-0070 §3) | 6 |
| BR-4 | Same | Orchestrator | `unknown` | Proceeds; one note | A check that could not run is not evidence of red (land.py precedent) | 3, 5 |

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
- [ ] Primer hygiene per spec 025-01 rule (only if this slice closes the
      spec).

**Anti-horizontal-phasing check:** after this slice, an agent in jig that
asks for a compliance review without a green run of the current code is
refused with the fix and, for `stale`, the changed paths. Each refusal lands
in the slice's `## Gate block log`; spec 125-02's `gate-stats` reads them
later for jig's own keep-or-relax call (ADR-0070 §5).

### Deviation log (after reconciliation)

The original slice is preserved above. Implementation notes:

_TODO: numbered sections covering deviations from the planned shape,
reviewer findings folded back in, doc updates, plan adherence._

### Reconciliation sweep

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | _TODO_ |
| `docs/specs/README.md` | `updated` | _TODO_ |
| `docs/product-vision.md` | `no-op` | _TODO_ |
| `docs/architecture.md` | `no-op` | _TODO: likely `updated` — new gate in the inventory._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TODO_ |
| `docs/inbox.md` | `no-op` | _TODO_ |
| `docs/refinement-todo.md` | `no-op` | _TODO: 006-03's trigger unchanged._ |
| `docs/memory/**` | `no-op` | _TODO_ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TODO_ |
| Additional live prose / generated templates touched by this slice | `deferred` | _TODO_ |
