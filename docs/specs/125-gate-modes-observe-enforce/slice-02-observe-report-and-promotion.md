---
status: DRAFT
dependencies: [adr-0070, 125-01, 129-01]
last_verified: 2026-12-21
kind: feature
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on
     first use and link the term to docs/memory/glossary.md (or jig's lexicon).
     See docs/workflow.md "Self-defining vocabulary". -->

<!-- jig grounding (spec 064-02 / ADR-0020): ground factual claims about
     runnable surfaces by probe first (run it / read source) or a citation,
     else mark them as assumptions in the spec's `## Assumptions` section —
     never assert an unverified claim as fact. -->

## Slice 125-02 — observe-report-and-promotion

**Goal:** a maintainer can see, per gate, how often it refused and was
bypassed, with each count marked as coming from the project's records (the
same in every clone) or this checkout's sink; list the recent refusals, with
129-01's computed word for each of its lines, to check them for false
positives; and follow a written per-project rule to move a gate between
`off` and `enforce`.

**Decision:** [ADR-0070](../../decisions/adr-0070-gate-modes-off-observe-enforce.md)
§1 (where refusals are recorded), §3, §5; spec 125 D3, D5. Resolves the
trigger of the `docs/refinement-todo.md` entry "gate-bypass digest
denominator" (*"A maintainer wants to make a keep/retire decision on a gate
from data"*).

**DoR:**
- ⬜ ADR-0070 Accepted; 125-01 `DONE` (the resolver exists).
- ⬜ 129-01 `DONE`: the verification scenario uses its check at
  `review.py implementation` and `→ REVIEWED`, its `stale` result with
  changed paths (129-01 AC9), its `missing` result, and its
  `## Gate block log` lines with `code` and `green at` (129-01 AC5).
- ✅ Events append to `.claude/skill-usage.jsonl` through
  `_common/gate_telemetry.py:24-52` (fail-open, content-free).
- ✅ `workflow.py gate-stats` reads that file, filters on `event`, windows by
  `--days` (`workflow.py:3491-3561`, CLI at `:6210-6222`). It reads one
  path in one checkout (`:3497`); the file is gitignored (`.gitignore:1`).
- ✅ The specs and bugs trees are found through `project_layout`
  (`skills/_common/project_layout.py:144`; `bug.py:113-114`).
- ⬜ Check PR #230's state: if its per-rule fire counts in `gate-stats` have
  merged, share its table shape instead of adding a second one.

**Assumptions:** None beyond spec A5, A6.

**Acceptance Criteria:**

1. **Refusals are recorded.** Every refusal by a resolver-backed gate in
   `enforce` appends a `gate_blocked` event (gate, reason codes, spec ref,
   `mode_source`, timestamp; no file content), except 129-01's, which is a
   `blocked` line on the slice record instead (129-01 AC5). Fail-open: a
   failed write never changes the refusal.
2. **`gate-stats` counts refusals.** For every registered gate, and any other
   gate name seen in the window, it prints `blocked` and `bypassed` counts
   plus the gate's current mode and source for this project (from the
   resolver, so a gate with no events still shows its mode, and a
   default-`off` gate shows `off (default)`). `blocked` is two numbers:
   `record`, the dated `## Gate block log` lines in the project's slice
   records (windowed by their date), and `local`, the `gate_blocked` events
   in this checkout's sink. `bypassed` comes from the sink and is `local`.
   Pre-125 `gate_bypassed` rows count as `bypassed`; unknown event types,
   malformed sink lines and malformed record lines are skipped, as today.
   Only a record line's prefix and its `green at` sub-bullet (129-01 AC5)
   are parsed; its diagnostics are kept as text.
3. **A false-positive view.** `gate-stats --gate <name>` lists that gate's
   most recent `gate_blocked` events and block-log lines, newest first,
   capped at 20: date or timestamp, source (`record` with the record's path
   and site, or `local`), spec ref, the diagnostics (record) or reason codes
   (local), and the mode source. For `tests-before-review` each `record`
   line also shows its word, computed from the line's `code` and its
   `green at` sub-bullet: the same identity is `false positive`, a different
   one `caught`, none `open` (ADR-0070 §1); the view ends with the count of
   each over the window. Other gates' lines show no word, and the view says
   they are counted, not judged. Read-only, exit 0, including for an unknown
   gate name (which says so).
4. **An honest legend.** The legend replaces the "no denominator" caveat
   (`workflow.py:3553-3558`): `blocked` is refusals, `bypassed` is the
   escape being used, and a gate with zero refusals "did not fire in the
   window", which is not a verdict that it is useless. It says that `record`
   counts travel with git and `local` counts are this checkout's only, with
   reason codes and no content (spec 078), and that 129-01's words are
   estimates computed from code identities: either can be wrong, so read
   the lines, not only the counts (ADR-0070 §1).
5. **A written promotion rule.** `docs/workflow.md` and
   `templates/docs/workflow.md.template` state it:
   - a new gate ships `off` unless its spec argues for `enforce`; a project
     sets a gate's mode for itself by env var or `gates.<name>.mode`;
   - promotion is per project: a project promotes or demotes its own gates
     by its own config change;
   - decide a gate's mode after a trial at `enforce` in the project's own
     config, reviewing its refusals with `gate-stats --gate`. For
     `tests-before-review`, the decision cites the
     `false positive`, `caught` and `open` counts, says they are estimates,
     and rests on the owner reading the listed lines: whether its catches
     are worth the stops it cost, and whether every false-positive cause the
     gate could avoid is fixed or accepted as a known exception. Any other
     gate has no split (ADR-0070 §1): the decision is the owner's judgement
     on its refusal, override and bypass counts, and says so. If the
     refusals are only `local`, it says it rests on one checkout and on
     cases reproduced by hand;
   - relax a gate to `off` when a stop blocks work its fix cannot clear, or
     when the owner judges, from the same lines, that its stops were mostly
     not needed;
   - a project's evidence decides that project's config. A proposal to move
     a default jig ships from `off` to `enforce` also states a transfer
     argument: each `false positive` and `caught` cause in the lines it
     cites, classed jig-specific or general, and an answer to each known jig
     bias ADR-0070 §5 lists for the gate. The move stays the owner's
     judgement on that argument. No channel for adopter evidence exists, so
     a gate may stay `off` for adopters;
   - record each promotion, demotion or decision to keep a gate at its
     trial mode as a lightweight decision (`decisions.py`) that cites the
     window reviewed. No automatic promotion.

**Edge cases to cover explicitly:**
- A sink with only pre-125 `gate_bypassed` rows renders as before plus zero
  fire columns.
- A gate configured `enforce` with no events in the window still appears
  with its mode.
- `--gate` with more than 20 events shows the newest 20 and says how many
  were omitted.
- Events and record lines older than `--days` are excluded from both the
  table and `--gate`.
- A refusal written on a record is counted once: 129-01 writes no sink
  event for it (129-01 AC5).
- A record line that does not match the 129-01 format is skipped, not
  counted, and the run still exits 0.
- A `tests-before-review` line with no `green at` sub-bullet, or one that
  does not parse, shows and counts as `open`; a line with no `code` shows
  no word.
- A record line whose diagnostics contain `): ` or ` — ` is counted once and
  shown whole.
- Two lines of one gate whose diagnostics differ in shape (a `stale` with
  changed paths, a `red` without) are both counted and shown.

### Verification scenario

**Preconditions:** a temp git project modeled on jig: tracked `README.md`
and `src/app.py`, and a suite that `tdd.py detect` finds, with a test of
`src/app.py` and a test that reads `README.md` and fails if it contains
`TODO`, as `scripts/test_readme_status_current.py:30-37` fails on stale
phrases in jig's `README.md`; `.jig/last-test-run.json` ignored and absent;
`scaffold.json` setting `gates.tests-before-review.mode` to `enforce`;
slices A, B, C and D, each with its `REVIEWED`-stage verdicts recorded; and
one frame-flagged Proposed ADR with no frame-critique verdict. A docs-only
edit after a green run is `stale` whether or not the suite still passes, and
a green run outside `tdd.py` is `missing`.

**Invocation,** in this order (`impl <X>` is `review.py implementation
<spec> <X> src/app.py`; `run` is `tdd.py run .`; `rev <X>` is
`workflow.py transition <spec> <X> REVIEWED`): C: run the suite with its
own runner, not `tdd.py`; `impl C` (refused, `missing`); `run` (green);
`impl C`; `rev C`. A: add a line to `README.md`; `impl A` (refused,
`stale`); `run` (green); `impl A`; `rev A`. D: add `TODO` to `README.md`;
`impl D` (refused); `run` (red); remove the `TODO`; `run` (green); `impl D`;
`rev D`. B: edit `src/app.py`; `impl B` (refused);
`JIG_TESTS_BEFORE_REVIEW_GATE=0 impl B`; `rev B` (refused). Nobody writes
under any line. Then `adr.py accept <n>` (refused by review-evidence);
`git commit -am …`; `git clone <tmp> <clone>`. In each of `<tmp>` and
`<clone>`: `workflow.py gate-stats --project-dir <dir>`, then the same with
`--gate tests-before-review` and with `--gate review-evidence`.

**Preserved behavior:** `gate-stats` on a project with no sink and no record
lines still exits 0 with a "not found" message (today's `no gate-bypass data
— … not found`, reworded only if the refusal counts make "bypass" too narrow).
With record lines but no sink, as in a fresh clone, it shows the `record`
counts and says the sink is absent.

| Step | AC | Expected | Observed | Outcome | Evidence |
|------|----|----------|----------|---------|----------|
| 1 | AC1, AC2 | in `<tmp>`: `tests-before-review` row blocked `record` 5, `local` 0 (no `gate_blocked` event), bypassed `local` 1 (B), mode `enforce (config)`; `review-evidence` row blocked `record` 0, `local` 1 | | not-run | |
| 2 | AC3 | in `<tmp>`: five `tests-before-review` `record` lines, each naming its slice record, site, result and computed word (C `implementation` `missing` `false positive`; A `implementation` `stale` `false positive`; D `implementation` `stale` `caught`; B `implementation` `stale` `open`; B `→ REVIEWED` `stale` `open`), then the counts `false positive` 2, `caught` 1, `open` 2; one `review-evidence` `local` line naming the ADR, with no word | | not-run | |
| 3 | AC2, AC3 | in `<clone>`: the same `record` counts, lines and words; `review-evidence` `local` 0 and `bypassed` 0 (the sink did not travel) | | not-run | |
| 4 | AC3 | probe (spec A6): from `<clone>` alone, A's and D's lines both name only `README.md`, so the paths do not say which stop was needed; the identities do: A's green re-run was at its own identity, D's only after the fix. Fails if either line does not name `README.md`, or A is not `false positive` and D `caught` | | not-run | |
| 5 | AC3 | `missing` reaches the record: C's line is there, at `implementation`, `false positive`; the line alone does not say the suite ran outside `tdd.py`. Fails if C has no line | | not-run | |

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

**Anti-horizontal-phasing check:** after this slice, a maintainer running
a gate at `enforce` in their own config can open one report in any clone,
read what it refused and which of it only this checkout saw, and make and
record the promote-or-not call from that evidence.

### Deviation log (after reconciliation)

The original spec is preserved above. Implementation notes:

_TODO: numbered sections covering deviations from the planned shape,
reviewer findings folded back in, doc updates, plan adherence._

### Reconciliation sweep

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | _TODO_ |
| `docs/specs/README.md` | `updated` | _TODO_ |
| `docs/product-vision.md` | `no-op` | _TODO_ |
| `docs/architecture.md` | `no-op` | _TODO_ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TODO_ |
| `docs/inbox.md` | `no-op` | _TODO_ |
| `docs/refinement-todo.md` | `updated` | _TODO: mark "gate-bypass digest denominator" resolved by this slice._ |
| `docs/memory/**` | `no-op` | _TODO_ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TODO_ |
| Additional live prose / generated templates touched by this slice | `deferred` | _TODO_ |
