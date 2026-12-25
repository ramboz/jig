---
status: DRAFT
skill: bug-fix
use_cases: [UC-7, UC-8]
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on first use and link the term to docs/memory/glossary.md (or jig's lexicon). See docs/workflow.md "Self-defining vocabulary". -->

# Spec 127: First-fix class search (review rules deferred)

> Implements [ADR-0072](../../decisions/adr-0072-diff-triggered-review-rules.md)
> (Proposed). Investigation record:
> [R-002](../../research/R-002-claude-code-verification-assessment.md).
> **Status: parked (owner, 2026-12-22)** — ADR-0072 stays Proposed and
> unaccepted after its fifth frame review found the class search would have
> caught none of jig's three recurrences; every slice, 127-04 included, is
> `DEFERRED` (127-04's resolution trigger says what re-opens it).
>
> **Reshaped 2026-12-22.** This spec first built R-002's review-rules loop
> (127-01 to 127-03). ADR-0072 now decides only a class search at a bug's
> first fix, which is the new slice 127-04. 127-01 to 127-03 are `DEFERRED`
> with their draft text kept. Their numbers and content are unchanged, so
> other specs' citations of them still name the rules loop.

## Overview

A standard or gnarly bug record answers a repository closure inventory before
`ROOT_CAUSED → FIXING` (ADR-0037, spec 091). It asks about reuse, not where
else the defect lives. Bug 039's inventory searched its gate only by the
literal `new_status == "FIXING"` and passed the gate and `bug-review`.
Meanwhile 042's gate, `if new_status == "READY_FOR_REVIEW":`, sat in
`workflow.py`, and was reported as its own bug seven weeks later. A search
for the class, `new_status\s*==` over `skills/`, lists 20 lines on the ref
039 was checked against, and 042's gate is one of them. Listing is not
catching: 039's author came close to that gate and did not flag it (ADR-0072
Context, Assumptions). The history support is weak; the step is cheap and
tested forward.

This spec builds that step:

- **127-04:** a `**Class searched:**` prompt in the inventory (the class, the
  search, and its hits triaged), a shape-only gate on it at `→ FIXING` for
  `closure_schema: 2` records, instances accounted for in the existing
  `## Call-site closure`, and three more questions in the `bug-review` prompt.

Deferred, all under one resolution trigger (ADR-0072, "Deferred"):

- **127-01** rules file, base-ref read and injection; **127-02** bug
  candidates and promotion; **127-03** fire record and pruning. By jig's
  history they would have caught none of its three recurrences.

**Decisions (ADR-0072 Recommended Decision 1–5, summarized).** Numbered from
D10 and A14 so the deferred slices' D1–D9 and A1–A13 keep their meaning:

- **D10 — class, not case, at the first fix.** The prompt asks for the class in
  one sentence, the search (terms or pattern, and paths), and its hits: each
  instance, and every other hit in a group with one reason it is not an
  instance.
- **D11 — instances use the existing accounting.** Each instance found is an
  affected call site. `## Call-site closure` says it was fixed here or left
  alone with a reason; a real defect left alone names its filed bug. The fix
  need not widen.
- **D12 — the gate checks shape; `bug-review` judges the class and triage.** The gate
  refuses only a missing or bare-negative answer, as ADR-0037's gate does.
  `bug-review` asks whether the class is wider than the instance, whether the
  paths cover where it can occur, and whether each group's reason holds.
- **D13 — compatibility by marker.** New records carry `closure_schema: 2`.
  Records marked `1`, and unmarked legacy records, keep today's gates.
- **D14 — nothing else.** No new artifact, pass, gate, bypass, reviewer change or
  base-ref read. ADR-0037 and spec 091 are not edited.

### What this spec does not claim

- **The review-rules loop.** Deferred, with 127-01 to 127-03 parked. Lessons
  in `docs/memory/learnings.md` still reach no reviewer.
- **Siblings written after the fix.** The search reads the base at fix time,
  so 028 → 046's shape, where the sibling merged after the first fix, is out
  of reach. Whether a first fix should also leave a class-level check is an
  open question in ADR-0072.
- **Siblings written another way.** A name search misses them (ADR-0037's
  residual gap).
- **Siblings.** Spec 126-02's rules arm, spec 148-03's use as 127-01's read
  path, and spec 149's mention of a `review_rules:` field all concern the
  deferred slices. 127-04 depends on none of them.

## Assumptions

- **A14 — the inventory and its gate (grounded).** `_record_text` emits the
  `## Repository closure inventory` section with four labelled prompts
  (`skills/bug-fix/bug.py:266-283`); `_INVENTORY_LABELS` lists them
  (`bug.py:626-631`). `_closure_inventory_gaps` (`bug.py:678-704`) checks each
  answer, and refuses a bare-negative equivalent-logic answer through
  `_is_bare_negative` (`bug.py:668-675`). It runs at `→ FIXING` for standard
  and gnarly records under `JIG_BUG_CLOSURE_GATE` (`bug.py:934-946`).
- **A15 — the marker is read for presence only (grounded).**
  `_is_closure_schema_record` returns true for any non-empty value
  (`bug.py:647-652`). A test pins the stamped value `1`
  (`skills/bug-fix/test_bug.py:1618-1623`). Reading the value is new code.
- **A16 — one repository-closure item in `bug-review` (grounded).**
  `build_bug_review_prompt` (`skills/independent-review/review.py:1065`) holds
  it at `review.py:1099-1111`.
- **A17 — call-site closure is accounting (grounded).** `skills/bug-fix/SKILL.md:286-291`
  lets a site be left alone with a reason, and the `→ REVIEWED` gate checks
  only that `Disposition per affected site` is answered (`bug.py:707-718`).
- **A18 — authors can state the class (not grounded).** 039's root cause
  names its class outright (`docs/bugs/039-reviewed-fixing-back-edge-rejected.md:77-82`),
  and one regex searches it. ADR-0072's kill criteria 1 and 2 read whether
  this holds on the first 20 `closure_schema: 2` records.
- **A19 — authors recognise a listed instance (not grounded).** 039's author
  recorded that `workflow.transition` has no ordered table and handled the
  frame-critique stage in the same fix, yet did not flag 042's gate
  (`039-…:117-121`, `:146-147`). The group reasons put a dismissal where
  `bug-review` can test it; ADR-0072's kill criteria 2 and 3 read whether
  that is enough.

A1–A13 belong to the deferred slices (see "Deferred" below).

## Decomposition

- **127-04** is one vertical slice: the record prompt, its gate, its review
  question and its documentation, all on the bug lifecycle. It is too small to
  split usefully.
- **Spike:** none. Whether authors state classes widely enough, and see the
  instances their search lists, is read from the records by ADR-0072's kill
  criteria, not tested ahead of time.

**Anti-horizontal-phasing.** 127-04 changes what a developer is asked before
fixing a bug, and what `bug-review` presses on.

## Deferred: the review-rules loop (127-01 to 127-03)

**Resolution trigger:** ADR-0072's "Deferred" trigger: (a) a later bug shares
the class of a `closure_schema: 2` bug and its defect merged after that bug's
class search ran, or (b) class searches list a live instance on at least 3 of
the first 20 `closure_schema: 2` bugs to reach `DONE`. Re-opening needs a new
ADR, or a revision of ADR-0072, that decides the loop, including whether one
occurrence is enough for a rule.

The deferred slices cite this spec's earlier decisions D1–D9 and assumptions
A1–A13, and ADR-0072's earlier sections, by number. Their full text is in
this directory's git history. In short:

- D1 one rules file, active rules only, candidates in bug records; D2 inject
  into craft and `bug-review` only; D3 read the file from the base ref through
  spec 148-03's seam; D4 the reviewer only reads; D5 no new pass or gate; D6
  `Paths` required, `Diff` narrows, globs name the class; D7 pruning reads
  events, not silence; D8 conventions win; D9 a new rule is swept once.
- A1 the reviewer never sees learnings; A2 the bug record's `## Learning`
  section; A3 the merge-base diff precedent (`_touched_files_block`); A4
  templates and `memory.py summary`; A5 optional verdict fields; A6
  `memory.py` owns `docs/memory/`; A7 the governance glob grammar; A8 spec
  148-03's seam contract; A9 reviewers apply injected checks (not grounded);
  A10 three recurrences exist; A11 closed records stay closed; A12 a class's
  next instance comes in a later diff (not grounded); A13 one read of a
  sweep's hits finds the live instances (not grounded).
- **Correction to A10 and D9.** Both said each later defect was already in
  the code or came in with the first fix. 046's line was not on `main` at
  028's fix; it merged with spec 096 afterwards (ADR-0072 Context).
- **Unsettled before re-opening.** A path-only rule whose globs name a class
  either fits its incidents' files or matches most diffs. 127-01 AC9's second
  seed rule, `copy-machinery-reads-project-values`, was never written.

## Slices

- [127-01 — rules-reach-the-reviewer](slice-01-rules-reach-the-reviewer.md) — **DEFERRED.** Structured `review-rules.md` + lint + template, base-ref read, diff selection, capped injection into craft / `bug-review`, `rules-sweep`, seed rules.
- [127-02 — bug-candidates-and-promotion](slice-02-bug-candidates-and-promotion.md) — **DEFERRED.** Optional candidate block on the bug →DONE edge, candidate listing and promotion at two occurrences after a sweep.
- [127-03 — fire-record-and-pruning](slice-03-fire-record-and-pruning.md) — **DEFERRED.** `review_rules:` stamp on verdict records, per-rule report, remove and revise proposals.
- [127-04 — first-fix-class-search](slice-04-first-fix-class-search.md) — **DEFERRED (parked).** `**Class searched:**` inventory prompt (class, search, hits triaged), shape-only `→ FIXING` gate for `closure_schema: 2`, instances through call-site closure, three class questions in `bug-review`.
