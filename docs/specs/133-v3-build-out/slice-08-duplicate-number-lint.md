---
status: DRAFT
kind: feature
dependencies: []
last_verified:
claimed_by:
---

## Slice 133-08 — Duplicate-number lint

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §6 ADR-0015/0053 row.

**Goal:** A spec or decision number used twice fails `jig lint`, so a collision from parallel branches fails CI once the branches meet.

**Acceptance Criteria:**

1. `jig lint` with no paths checks `docs/specs/` and `docs/decisions/`, each if present (today it checks `docs/specs` only, `cli.py:41`).
2. Two `docs/specs/NNN-*` directories with the same `NNN` give `LINT_DUP_NUMBER` naming both.
3. Two `docs/decisions/adr-NNNN-*.md` files with the same `NNNN` give `LINT_DUP_NUMBER` naming both.
4. No reservation, ref or network call is added.
5. Kernel growth ≤ 12 lines.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Rule and tests in one slice.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
