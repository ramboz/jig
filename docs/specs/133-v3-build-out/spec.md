---
status: DONE
release: jig-v3
skill:
use_cases: []
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on first use and link the term to docs/memory/glossary.md (or jig's lexicon). See docs/workflow.md "Self-defining vocabulary". -->

# Spec 133: v3 build-out

> Number provisional and local only (branch off `v3-poc`, not pushed). Renumber on
> landing if `133` is taken on `main`.

## Summary

**What changes.** The ordered work list that builds what
[ADR-0076](../../decisions/adr-0076-v3-architecture.md) decides: a size guard, the
Copilot hook-contract probe and the subagent-stop fix, three small kernel fixes, the
already-merged-work check in CI, a duplicate-number rule, and two new skills
(`decide`, `adopt`) plus a few skill-prose lines.

**Why.** [ADR-0075](../../decisions/adr-0075-v3-poc-go-no-go.md) accepted the v3
direction; ADR-0076 says what v3 keeps, fixes, delegates and drops.

**Main tradeoff.** Each slice is small and adds code only where a named outcome needs
it. The whole spec should add about 70 kernel lines and two skills of ≤ 150 lines; the
size guard (slice 01) fails the suite if v3 grows past the appetite.

## Scope

In scope: slices 01–11 below, all under `v3/` plus the release plan's rubric line.

Out of scope (dependencies or later work, not slices here):

- Copilot plugin installability and v2/v3 coexistence: slice 132-08.
- The A-4 squash-trailer probe and the live CI run: slice 132-07. Both are ADR-0075
  removal gates.
- v2 removal, the ADR status changes ADR-0076 §6 lists, and the dogfood comparison:
  a later spec, after the removal gates pass and one release cycle on v3.

## Slices

| # | Slice | Kind | Depends on |
|---|---|---|---|
| 01 | Size guard | feature | — |
| 02 | Copilot hook-contract probe | spike | — |
| 03 | Skip subagent stops | feature | 02 |
| 04 | Teeth timeout margin | feature | — |
| 05 | Destructive patterns and CODEOWNERS | feature | — |
| 06 | Already-done slice check (CI) | feature | — |
| 07 | Already-fixed bug check (CI) | feature | 06 |
| 08 | Duplicate-number check | feature | — |
| 09 | `decide` skill | feature | 08 |
| 10 | `adopt` skill | feature | 05, 08 |
| 11 | Skill prose and rubric lines | feature | — |

Every slice's check command is `python3 -m unittest discover -s v3/tests -q` (about
3 minutes; pytest is not installed). Each slice ends with that command green, which
includes the size guard from slice 01.

## Acceptance bar for the spec

1. All 11 slices `DONE` with their ACs met.
2. `v3/plugin` non-test lines ≤ 2,000 and every v3 `SKILL.md` ≤ 150 lines (slice 01).
3. No v2 file is changed except this spec, the release plan's rubric line (slice 11)
   and the status boards.

## Assumptions

- ADR-0076 is accepted before slices move to `READY_FOR_IMPLEMENTATION`. Until then
  the slices stay `DRAFT`.
- Slice 02 can load v3 into Copilot CLI the same way slice 132-01 did, without
  waiting for slice 132-08's installability work.

## Amendments

**2026-12-17** — the Definition of Done's 2,000-line plugin bound is now 2,100 by
[ADR-0077](../../decisions/adr-0077-raise-v3-plugin-line-cap.md) (the owner's decision); see
the same entry on [slice 133-01](slice-01-size-guard.md).
