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

**Goal:** a maintainer can see, per gate, how often it refused, would have
refused, and was bypassed, with each count marked as coming from the
project's records (the same in every clone) or this checkout's sink; list the
recent fires, each record line with the record that judges it, to check them
for false positives; and follow a written
per-project rule to move a gate from `observe` to `enforce` (or back).

**Decision:** [ADR-0070](../../decisions/adr-0070-gate-modes-off-observe-enforce.md)
§1 (where would-blocks are recorded), §3, §5; spec 125 D3, D5. Resolves the
trigger of the `docs/refinement-todo.md` entry "gate-bypass digest
denominator" (*"A maintainer wants to make a keep/retire decision on a gate
from data"*).

**DoR:**
- ⬜ ADR-0070 Accepted; 125-01 `DONE` (the resolver, `gate_would_block` and
  the `## Gate observe log` line exist).
- ⬜ 129-01 `DONE`: the verification scenario's false-positive case is its
  `stale` result with changed paths (129-01 AC9).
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
   `enforce` appends a `gate_blocked` event with the same fields as
   `gate_would_block` (gate, reason codes, spec ref, `mode_source`,
   timestamp). Fail-open: a failed write never changes the refusal.
2. **`gate-stats` counts fires.** For every registered gate, and any other
   gate name seen in the window, it prints `blocked`, `would-block` and
   `bypassed` counts plus the gate's current mode and source for this
   project (from the resolver, so a gate with no events still shows its
   mode, and a default-`off` gate shows `off (default)`). `would-block` is
   two numbers: `record`, the dated `## Gate observe log` lines in the
   project's slice and bug records (windowed by their date), and `local`,
   the `gate_would_block` events in this checkout's sink. `blocked` and
   `bypassed` come from the sink and are `local`. Pre-125 `gate_bypassed`
   rows count as `bypassed`; unknown event types, malformed sink lines and
   malformed record lines are skipped, as today. Only a record line's prefix
   is parsed (125-01 AC3); its diagnostics are kept as text.
3. **A false-positive view.** `gate-stats --gate <name>` lists that gate's
   most recent `gate_blocked` and `gate_would_block` events and observe-log
   lines, newest first, capped at 20: date or timestamp, source (`record`
   with the record's path, or `local`), event, spec ref, the diagnostics
   (record) or reason codes (local), and the mode source. Each `record` line
   also says where it is judged: that slice's deviation log, or the bug
   record (125-01 AC7, 125-03 AC8); a `local` line says it has no accounting.
   Read-only, exit 0, including for an unknown gate name (which says so).
4. **An honest legend.** The legend replaces the "no denominator" caveat
   (`workflow.py:3553-3558`): `blocked` + `would-block` are fires,
   `bypassed` is the escape being used, and a gate with zero fires "did not
   fire in the window", which is not a verdict that it is useless. It says
   that `record` counts travel with git and `local` counts are this
   checkout's only, with reason codes and no content (spec 078), and that a
   false positive is judged in the accounting a `record` line points to.
5. **A written promotion rule.** `docs/workflow.md` and
   `templates/docs/workflow.md.template` state it:
   - a new gate ships `off` unless its spec argues for `enforce`; a project
     opts a gate into `observe` by env var or `gates.<name>.mode`;
   - promotion is per project: a project promotes or demotes its own gates
     by its own config change;
   - promote to `enforce` after reviewing the gate's fires with
     `gate-stats --gate` and the accounting each `record` line points to,
     when every false positive found is fixed or accepted as a known
     exception; if the fires are only `local`, the decision says it rests on
     one checkout and on cases reproduced by hand;
   - demote to `observe` when a false positive blocks real work;
   - a change to a default jig ships rests on jig's own evidence (its
     records and its maintainer's checkout), and the decision says it is one
     project's data;
   - record each promotion or demotion as a lightweight decision
     (`decisions.py`) that cites the window reviewed. No automatic promotion.

**Edge cases to cover explicitly:**
- A sink with only pre-125 `gate_bypassed` rows renders as before plus zero
  fire columns.
- A gate configured `observe` with no events in the window still appears with
  its mode.
- `--gate` with more than 20 events shows the newest 20 and says how many
  were omitted.
- Events and record lines older than `--days` are excluded from both the
  table and `--gate`.
- A would-block written on a record is counted once: the transition sites
  write no sink event for it (125-01 AC3).
- A record line that does not match the 125-01 format is skipped, not
  counted, and the run still exits 0.
- A record line whose diagnostics contain `): ` or ` — ` is counted once and
  shown whole.
- Two lines of one gate whose diagnostics differ in shape (one with changed
  paths, one without, as before and after 129-01 AC9) are both counted and
  shown.

### Verification scenario

**Preconditions:** a temp git project with a passing test suite that
`tdd.py detect` finds and that never reads `README.md`; tracked `README.md`
and `src/app.py`; `scaffold.json` setting `gates.tests-before-review.mode`
and `gates.review-evidence.mode` to `observe`; two slices, A and B, each with
its `REVIEWED`-stage verdicts recorded; and one frame-flagged Proposed ADR
with no frame-critique verdict. This is a real false-positive case for
129-01, not a synthetic one: a docs-only edit after a green run is `stale`
though the tests would still pass.

**Invocation:** `tdd.py run .`, edit `README.md`,
`workflow.py transition <spec> A REVIEWED`; `tdd.py run .`, edit
`src/app.py`, `workflow.py transition <spec> B REVIEWED`;
`adr.py accept <n>`; `git commit -am …`, then `git clone <tmp> <clone>`. In
each of `<tmp>` and `<clone>`: `workflow.py gate-stats --project-dir <dir>`,
then the same with `--gate tests-before-review` and with
`--gate review-evidence`.

**Preserved behavior:** `gate-stats` on a project with no sink and no record
lines still exits 0 with a "not found" message (today's `no gate-bypass data
— … not found`, reworded only if the fire counts make "bypass" too narrow).
With record lines but no sink, as in a fresh clone, it shows the `record`
counts and says the sink is absent.

| Step | AC | Expected | Observed | Outcome | Evidence |
|------|----|----------|----------|---------|----------|
| 1 | AC2 | in `<tmp>`: `tests-before-review` row would-block `record` 2, `local` 0, mode `observe (config)`; `review-evidence` row `record` 0, `local` 1 | | not-run | |
| 2 | AC3 | in `<tmp>`: two `tests-before-review` `record` lines, each naming its slice record, `→ REVIEWED` and `stale`, and pointing to that slice's deviation log; one `review-evidence` `local` line naming the ADR, with no accounting | | not-run | |
| 3 | AC2, AC3 | in `<clone>`: the same `record` counts and lines; `review-evidence` `local` 0 (the sink did not travel) | | not-run | |
| 4 | AC3 | probe (spec A6): from `<clone>` alone, A's line can be told from B's. A's names only `README.md`, which no test reads (a false positive); B's names `src/app.py` (a real gap). Fails if the two lines do not separate the cases, e.g. both read only `stale` | | not-run | |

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
a gate in `observe` can open one report in any clone, read what it would have
refused and which of it only this checkout saw, and make and record the
promote-or-not call from that evidence.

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
