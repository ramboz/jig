---
status: DRAFT
kind: feature
dependencies: []
last_verified:
claimed_by:
---

## Slice 133-04 — Teeth timeout margin

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §2 Stop timeout row.

**Goal:** Two teeth legs plus git overhead always finish before the host kills the Stop hook, so a slow test blocks as `TEETH_ENV` instead of letting the stop through.

**Acceptance Criteria:**

1. The teeth leg timeout becomes a named constant in `teeth.py` and is lowered so that two legs leave at least 60 s spare inside the smallest Stop timeout in `hooks/hooks.json` and `hooks/copilot-hooks.json`.
2. A test reads both hook files and the constant and fails if the margin is under 60 s.
3. A test shows a leg that exceeds the timeout yields `TEETH_ENV` (`teeth.py:29-30`).
4. Kernel growth ≤ 5 lines.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Constant, its test and the timeout behaviour ship together.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
