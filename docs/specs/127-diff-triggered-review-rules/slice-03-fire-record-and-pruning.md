---
status: DEFERRED
dependencies: [adr-0072, 127-01, 127-02]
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

## Slice 127-03 — fire-record-and-pruning

**Resolution trigger:** (a) a later bug shares the class of a `closure_schema: 2` bug and its defect merged after that bug's class search ran, or (b) class searches list a live instance on at least 3 of the first 20 `closure_schema: 2` bugs to reach `DONE` (ADR-0072, "Deferred"). Then a new ADR, or a revision of ADR-0072, must decide the loop before this slice re-opens via DEFERRED → DRAFT.

> **Parked 2026-12-22.** ADR-0072 now defers the review-rules loop and decides only the
> first-fix class search (127-04). The ADR sections, kill criteria and spec D/A items
> this slice cites are from the earlier draft in git history (spec 127, "Deferred").
> The text below is kept as drafted.

**Goal:** every craft and `bug-review` verdict records which rules the reviewer
was shown. `memory-sync`'s routine reports, per rule, how often it was shown
and how often it produced a finding. It proposes removing a rule whose paths
or provenance are gone, and revising one whose class recurred in code added
while it was active. A recurrence in code older than the rule is listed as a
sweep miss. A quiet rule is never proposed for removal. Nothing is removed
without a reviewed edit.

**Decision:** [ADR-0072](../../decisions/adr-0072-diff-triggered-review-rules.md)
§6; spec 127 D7; extends the
[ADR-0014](../../decisions/adr-0014-review-evidence-model.md) §2 verdict
schema with one optional field.

**DoR:**
- ⬜ 127-01 is DONE (selection function, `[rule:<id>]` tag instruction).
- ✅ `record-review` already stamps an optional frontmatter line
  (`substrate:`, `review.py:2319-2336`). Slice records live at
  `<spec>/reviews/slice-NN-<pass>.md`; bug records live at
  `<docs>/bugs/reviews/bug-NNN-<pass>.md`
  (`skills/_common/review_evidence.py:249-262`, `:988-1001`).
- ✅ Findings already carry bracket tags that the shared parser reads
  (`_TAGGED_ENTRY_RE`, `review_evidence.py:506`).
- ⬜ Check whether spec 149-02 (a prompt-time sidecar holding the deliverable
  list; `reviewed_commit` and the digest are taken at `record-review`) has
  landed; AC1 rides its sidecar if so.
- ⬜ Check whether spec 126-01's `introduced_by:` bug field has landed; AC3's
  split (sweep miss, shown and missed, not shown) reads it if so, and
  reports `unknown` otherwise.
- ⬜ 127-02 is DONE (AC4 lists recurrences while active: a bug carrying an
  active rule's id, diagnosed on or after its `Added` date).

**Acceptance Criteria:**

1. **Verdicts record the rules shown.** `record-review` for `--pass craft` on a
   slice, and for `--bug … --pass bug-review`, recomputes the 127-01 selection
   and stamps one of:
   - `review_rules: <id>, <id>` — the rules shown, in prompt order;
   - `review_rules: none` — selection ran and nothing matched;
   - `review_rules: unavailable (<reason>)` — selection could not run (127-01
     AC3: no base resolves, or not a git repository).

   When the cap cut rules, it also stamps `review_rules_overflow: <id>, …`.
   If spec 149-02's prompt-time sidecar exists when this slice is built, the
   ids are saved in it when the prompt is built and stamped from it,
   instead of being recomputed. Other passes get no field. Records without the field still parse and still
   clear the gate exactly as today (`verdict_clears` unchanged).
2. **The report counts shown and cited.** `memory.py rules-report` reads the
   working-tree `review-rules.md` and every slice and bug verdict record. For
   each active rule it prints: `Added`, distinct occurrences, times shown, times
   cited (a `[rule:<id>]` tag on a `SPECIFIC ISSUES` entry of a record that
   showed it), the last date shown (from `reviewed_at`), its `Sweep` and
   `Probe` lines, and its recurrences while active from 127-02's listing. Under
   each rule it lists every citation as the record's path and the cited
   entry's first line. It also prints the promotable candidates from that
   listing, and two totals across all rules: shown-and-missed recurrences
   (AC3) and citations. Those two totals are ADR-0072's kill criterion 2. The
   citation list is what the owner reads for its kill criterion 5.
3. **It proposes removals and revisions with a reason.**
   - **Remove** when none of the rule's `Paths` globs matches a file in
     `git ls-files`, or a provenance `bug NNN` record or `learning "…"`
     heading no longer exists.
   - **Revise** when the rule has a recurrence while active whose defect does
     not predate the rule. For each recurrence, read the bug's
     `introduced_by:`:
     - **Predates the rule:** it names a slice or bug whose craft or
       `bug-review` record has `reviewed_at` before the rule's `Added`, or a
       commit whose commit date is before `Added`. The report lists the bug
       under the rule as `sweep miss (predates rule)` and makes no Revise
       proposal for it. It is not counted as shown and missed.
     - It names a slice or bug whose record lists the rule in
       `review_rules:`: the reason reads `shown and missed`.
     - That record exists without the rule: `not shown (trigger missed)`.
     - Otherwise: `introducing review unknown`.
   - Low shown or cited counts are printed but are never a reason: a working
     rule and an ignored one both go uncited (ADR-0072 §6).

   Each proposal names the rule and the reason. The command exits `0`; it is
   advisory.
4. **The routine surfaces it; a person removes.** `memory-sync/SKILL.md`'s
   session-end consolidation runs `rules-report` when `review-rules.md` has at
   least one rule, and passes removal and revision proposals and promotable
   candidates to the user, who keeps, rewords or removes each rule. Removing
   or rewording a rule is a normal edit to the protected file, reviewed in a
   PR (git history is the audit trail). No command deletes a rule.
5. **It does not grow into the gated rollup.** `rules-report` counts rule ids
   only. It does not bucket findings by `[spec]`/`[impl]` or by `/jig:analyze`
   category, which is the rollup the refinement-todo entry "Instrument the
   review→learnings→clarify loop before building it" still gates. The skill
   text says so.

**Edge cases to cover explicitly:**
- A record that cites `[rule:x]` but did not show `x` (a reviewer slip): not
  counted as a citation; the report notes the mismatch once.
- A rule added after some records were written: only records dated on or
  after `Added` count toward "shown".
- An overflow rule is not counted as shown.
- A re-recorded verdict (ADR-0014 §4 overwrite) counts once, by its current
  file.
- A rule shown many times and never cited, with live paths and provenance and
  no recurrence: no proposal.
- A recurrence whose `introduced_by:` names a change with no craft or
  `bug-review` record: `introducing review unknown`, and not counted as
  shown and missed.
- A recurrence whose introducing review is dated before the rule's `Added`
  (the defect was in the code when the rule was swept): `sweep miss
  (predates rule)`, no Revise proposal.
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
- [ ] Primer hygiene per spec 025-01 rule: if this slice closes the spec,
      compress the Active-specs entry; otherwise leave it.

**Anti-horizontal-phasing check:** after this slice, the end-of-session
`memory-sync` run tells the developer which review rules point at files or
records that no longer exist, which classes got through in code added while
their rule was active, and which the sweep missed, with a reason for each. The rules file stays small without anyone
auditing it by hand.

### Deviation log (after reconciliation)

The original spec is preserved above. Implementation notes:

_TBD — not yet implemented (recorded, not built)._

### Reconciliation sweep

Record the drift-prone surfaces checked during reconciliation. The transition
gate only requires this subsection to exist; the reconciliation reviewer judges
whether coverage and rationales are honest.

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `docs/specs/README.md` | `updated` | _TBD — regenerate by `workflow.py status-board` at close._ |
| `skills/independent-review/SKILL.md` | `updated` | _TBD — the `review_rules:` field in the verdict schema description._ |
| `skills/memory-sync/SKILL.md` | `updated` | _TBD — AC4 / AC5._ |
| `docs/refinement-todo.md` | `no-op` | _TBD — confirm the review→learnings→clarify entry's count and trigger are untouched (AC5)._ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TBD at close._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TBD at close; if this slice closes spec 127, add a one-line Key-terms index entry._ |
