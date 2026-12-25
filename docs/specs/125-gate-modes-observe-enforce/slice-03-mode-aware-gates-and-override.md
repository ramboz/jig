---
status: DRAFT
dependencies: [adr-0070, 125-01, 125-02]
last_verified: 2026-12-21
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

## Slice 125-03 — mode-aware-gates-and-override

**Goal:** the other seven refusing CLI gates resolve their mode through the
shared resolver with the same events and messages as review-evidence, and a
lifecycle transition can pass one named gate with a written reason that
stays on the slice or bug record.

**Decision:** [ADR-0070](../../decisions/adr-0070-gate-modes-off-observe-enforce.md)
§1–§3, §6 (reasoned override; anti-stuck release stays unbuilt), §7; spec 125
D1–D3, D5, D6. Takes the preamble half of the `docs/refinement-todo.md` entry "unify
the cross-ref guard family (now FOUR sites)" (*"The obligation stands for the
next guard-touching slice."*).

**DoR:**
- ⬜ ADR-0070 Accepted; 125-01 and 125-02 `DONE`.
- ✅ Gate sites and escapes are in the spec's inventory table.
- ✅ Precedent for a reasoned per-action flag: `--release --reason` writes a
  dated `## Release log` line (`workflow.py:5908-5915`, flag at `:6155`);
  `--reopen` already logs as `env_var="--reopen"` (`workflow.py:5800-5802`).
- ✅ The bug-review prompt sends the reviewer to the bug record
  (`skills/independent-review/review.py:1080-1084`).
- ⬜ Re-run the inventory grep (spec A1); add any gate that landed since.
- ⬜ Re-read the guard-family entry; confirm which residuals are still open.

**Assumptions:** spec A1, A4, A6.

**Acceptance Criteria:**

1. **CLI gates on the resolver.** `scaffold-precondition` (`workflow.py:4814`,
   `adr.py:675`), `start-collision` (`workflow.py:5636`, `:5692`),
   `cross-ref` (`workflow.py:5799-5806`, `:5874-5880`, `land.py:215`) and the
   four bug gates (`bug.py:894-989`) resolve their mode through
   `gate_mode`, keep their env vars and defaults, print the 125-01 header
   line, and record `gate_bypassed` / `gate_blocked` as 125-01 and 125-02
   define. `bug.py`'s private `_DISABLE_VALUES` and
   `_gate_enabled` (`bug.py:95`, `:216-220`) are removed.
2. **Bug-diagnose keeps its tier split.** With no env or config mode,
   `bug-diagnose` refuses on `gnarly` and warns on `standard`, exactly as
   `bug.py:894-903` does today; the warning stays a printed warning and
   writes no event (ADR-0070 §3). An explicit mode applies to both tiers.
3. **Hook gates stay outside (spec 125 D6).** `jig-spec-gate.sh` and
   `jig-secret-scan.sh` are not registered and not changed: approval env var
   only, no config read, no new event. A test per hook sets
   `gates.conventions.mode` / `gates.secret-scan.mode` to `off` in
   `scaffold.json` and shows a match still refused with exit 2.
4. **Reasoned override on transitions.** `workflow.py transition` and
   `bug.py transition` accept `--override <gate> --reason "<why>"`:
   - it passes the named gate for this one transition when that gate is in
     `enforce` and would refuse; every other gate still applies;
   - it appends `- <date> — <gate> overridden at → <STATE>: <reason>` to a
     `## Gate override log` section on the slice or bug record (created if
     absent), mirroring `_append_release_log`;
   - `gate-stats` gains an `overridden` column, counted from the
     `## Gate override log` lines in the project's records as 125-02 counts
     block-log lines, and `--gate` lists them; no sink event is written;
   - `--override` without `--reason`, or naming an unknown gate, is refused
     before anything changes; naming a gate that did not fire prints a note
     and writes nothing.
   This gives `start-collision` a per-action escape, closing the `--reopen`
   asymmetry the guard-family entry names. `--reopen` keeps its meaning (a
   sanctioned re-open for cross-ref) and is not folded in.
5. **One guard preamble.** The four start-collision / cross-ref sites share
   one preamble for mode resolution, the event, and `--reopen` / `--override`
   handling, with tests pinning each site's current refusal first.
6. **Inventory documented, packages rebuilt.** `docs/architecture.md` lists
   every resolver-backed gate (config key, env var, default mode, rule
   source) and names the two hook gates as env-only (D6). Host packages are
   regenerated with `scripts/build_host_packages.py` and its drift check
   passes.
7. **Reviewers are sent to the override log.** `review.py bug-review` names
   the bug record's `## Gate override log`, and `review.py reconciliation`
   the slice's, in "What to read" when present. With no such section the
   prompts are unchanged.

**Edge cases to cover explicitly:**
- `JIG_CROSSREF_GATE=enforce` with `--reopen`: `--reopen` wins (no check
  run), as today.
- `--override cross-ref` when two cross-ref sites would both refuse: one
  override covers the gate, one log line.
- Two `--override` flags for two different gates on one transition: both
  logged.

**Not in this slice:** `observe` (ADR-0070 Option E); hook-gate modes
(D6); the anti-stuck release (ADR-0070 §6; no current gate qualifies);
`--override` on `adr.py accept`, `land.py execute` and `workflow.py new`
(ADR-0070, open question 4); the guard-family entry's `endswith`
branch-exclusion and ADR-evidence keying residuals.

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
      spec): `CLAUDE.md`'s Key-terms lines that name `JIG_*=0` bypasses may
      need the mode words.

**Anti-horizontal-phasing check:** after this slice, every CLI gate's mode
can be set per gate, every refusal says why, and passing a lifecycle gate on
purpose leaves a reason a reviewer can read on the record.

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
| `docs/architecture.md` | `updated` | _TODO: gate inventory (AC6)._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TODO_ |
| `docs/inbox.md` | `no-op` | _TODO_ |
| `docs/refinement-todo.md` | `updated` | _TODO: guard-family entry — preamble half done, residuals re-deferred._ |
| `docs/memory/**` | `no-op` | _TODO_ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TODO_ |
| Additional live prose / generated templates touched by this slice | `deferred` | _TODO_ |
