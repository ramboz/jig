---
status: DEFERRED
dependencies: [adr-0072]
last_verified: 2026-12-22
kind: feature
frame_review: true
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on
     first use and link the term to docs/memory/glossary.md (or jig's lexicon).
     See docs/workflow.md "Self-defining vocabulary". -->

<!-- jig grounding (spec 064-02 / ADR-0020): ground factual claims about
     runnable surfaces by probe first (run it / read source) or a citation,
     else mark them as assumptions in the spec's `## Assumptions` section —
     never assert an unverified claim as fact. -->

## Slice 127-04 — first-fix-class-search

**Resolution trigger:** a later bug whose sibling site a fresh reviewer, not told of the later bug, flags from the first fix's record and its search hits (a blind replay ADR-0037 does not object to). Then ADR-0072 is revised and re-reviewed before this slice re-opens via DEFERRED → DRAFT.

> **Parked 2026-12-22 (owner).** ADR-0072's fifth frame review found the class search would have caught 0 of jig's 3 recurrences: 039's author already had 042's gate in hand and recorded the premise that dismissed it, and `bug-review` passed it. Today's prompts already ask for sibling sites (`skills/bug-fix/SKILL.md:268`) and 042's record already triages grouped hits. The owner parked the ADR and this slice; nothing changes in bug-fix now. The text below is kept as the starting point.

**Goal:** before a standard or gnarly bug moves to `FIXING`, its record says
what class the defect belongs to, what search was run for that class, and
how each hit was triaged. Each other instance found is fixed or filed through
the existing call-site closure. `bug-review` judges whether the class is wider
than the instance and whether the triage holds.

**Decision:** [ADR-0072](../../decisions/adr-0072-diff-triggered-review-rules.md)
Recommended Decision 1–5; spec 127 D10–D14. Extends
[ADR-0037](../../decisions/adr-0037-bug-fix-repository-closure-evidence.md)
(spec 091) without editing it.

**DoR:**
- ⬜ ADR-0072 is Accepted.
- ✅ The inventory template, its labels, the `→ FIXING` gate and the
  bare-negative floor exist (spec A14).
- ✅ The marker is read for presence only today, and a test pins the value `1`
  (spec A15).
- ✅ The `bug-review` prompt has one repository-closure item to extend
  (spec A16).
- ✅ The `→ REVIEWED` call-site closure gate checks only that the disposition
  is answered (spec A17), so AC4 needs no gate change.

**Acceptance Criteria:**

1. **New records carry the prompt.** `bug.py new` stamps `closure_schema: 2`.
   Its `## Repository closure inventory` section has a fifth label,
   `**Class searched:**`, after `**Equivalent / convergent logic searched:**`.
   An HTML comment under the label asks for three parts:
   - the class: one sentence naming what another instance would share, not
     this instance's own values;
   - the search: the terms or pattern, and the paths, which cover where the
     class can occur and not only the touched file;
   - what it found: the hit count, each other instance as `path:line`, and
     every remaining hit in a named group with one reason it is not an
     instance.

   The comment carries 039's example from ADR-0072 Recommended Decision 1.
2. **The gate requires it on schema-2 records.** For a standard or gnarly
   record whose `closure_schema` value is an integer of 2 or more,
   `bug.py transition <id> FIXING` refuses when the `Class searched` answer is
   missing, empty once HTML comments are stripped, or a bare negative under
   `_is_bare_negative`. The refusal names the prompt and its three parts. Any
   other answer passes; the gate does not judge the class.
   `JIG_BUG_CLOSURE_GATE=0` bypasses it, as it does the other four prompts.
3. **Older records are unchanged.** A record marked `closure_schema: 1`, or
   with a marker that is not an integer, gates exactly as today and is not
   asked for the class. An unmarked legacy record stays exempt. No record in
   `docs/bugs/` is edited.
4. **Instances go through call-site closure.** The `## Call-site closure`
   comment in a new record says each instance the class search lists is
   accounted for there: changed in this fix, or left alone with a reason. A
   real defect left alone names the bug filed for it. The `→ REVIEWED` gate is
   unchanged.
5. **`bug-review` asks about the class.** The repository-closure item in
   `build_bug_review_prompt` gains three questions:
   - Is the stated class wider than this instance? Would the search list a
     sibling written for another state, value or file?
   - Do the searched paths cover where the class can occur, not only the
     touched file?
   - Is each instance accounted for in `## Call-site closure`, and does each
     group's reason hold for every hit in it?

   It says that a class search which only repeats the instance's own literal
   is a finding. The item says it applies to `closure_schema: 2` records. No
   other prompt changes.
6. **The skill documents it.** `skills/bug-fix/SKILL.md`'s
   "Repository-closure inventory" subsection describes the prompt with 039's
   example. It says the gate checks shape, not quality, like the other four
   prompts, and that the search reads the base at fix time, so a sibling
   written later is out of its reach. The teeth-gate table row for
   `ROOT_CAUSED → FIXING` names the prompt.
7. **Packages stay in sync.** The generated host packages are rebuilt, and
   `scripts/build_host_packages.py --check` passes.

**Edge cases to cover explicitly:**
- A schema-2 record whose `Class searched` label holds only the HTML comment:
  refused.
- `none`, `n/a` or `nothing found.` as the class answer on a schema-2 record:
  refused.
- A schema-2 record whose tier is not standard or gnarly: not gated, as
  today.
- A schema-1 record that has a `Class searched` answer anyway: not gated on
  it, and the answer is left as written.
- A schema-2 record with `JIG_BUG_CLOSURE_GATE=0`: transitions.
- `closure_schema: 2` with the other four prompts answered and the class
  prompt missing: the refusal lists only the class prompt.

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

**Anti-horizontal-phasing check:** after this slice, a developer fixing a
standard or gnarly bug is asked for its class, the search and the findings
before coding, and `bug-review` presses on whether the class is wider than
the instance.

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
| `skills/bug-fix/SKILL.md` | `updated` | _TBD — AC6._ |
| `docs/memory/glossary.md` | `updated` | _TBD — the ADR-0037 / spec 091 entry names the class prompt._ |
| `docs/refinement-todo.md` | `updated` | _TBD — an entry to sample the first 20 `closure_schema: 2` records for ADR-0072's kill criteria 1–2 and to check its deferred trigger (b)._ |
| ADR-0037 / spec 091 | `no-op` | _TBD — not edited; ADR-0072 extends them._ |
| `docs/bugs/README.md` | `no-op` | _TBD — board columns unchanged._ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TBD at close._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TBD at close; the bug record template lives in `bug.py`, not `templates/`._ |
