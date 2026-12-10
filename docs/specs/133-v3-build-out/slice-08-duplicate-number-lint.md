---
status: READY_FOR_IMPLEMENTATION
kind: feature
dependencies: [adr-0076]
frame_review: true
last_verified:
claimed_by:
---

## Slice 133-08 — Duplicate-number check

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §6 ADR-0015/0053 row.

**Goal:** A spec or decision number used twice fails `jig lint`. With "require branches to be up to date before merging" on, the PR head contains the base, so the colliding PR fails CI even though CI checks out the head, not the merge commit (`jig-check.yml:34`).

**Acceptance Criteria:**

1. `jig lint` with no paths checks `docs/specs/` and `docs/decisions/`, each if present (today it checks `docs/specs` only, `cli.py:41`).
1a. Numbers compare as integers (`064` equals `64`); directories without a numeric prefix are ignored; the check runs per root for default and explicit paths.
2. Two `docs/specs/NNN-*` directories with the same `NNN` give `LINT_DUP_NUMBER` naming both.
3. Two top-level `docs/decisions/adr-NNNN-*.md` files (not `reviews/` or other subdirectories; a fixture with `reviews/adr-NNNN-frame-critique.md` gives no finding) with the same `NNNN` give `LINT_DUP_NUMBER` naming both.
4. The `jig-check.yml` header's repo-settings list promotes the existing sentence to item (4), "require branches to be up to date before merging", with one line on why (the lint sees both numbers only if the head contains the base).
5. No reservation, ref or network call is added.
6. Kernel growth ≤ 12 lines.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Rule and tests in one slice.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
