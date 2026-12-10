---
status: READY_FOR_IMPLEMENTATION
kind: feature
dependencies: [adr-0076]
frame_review: true
last_verified:
claimed_by:
---

## Slice 133-04 — Teeth timeout margin

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §2 Stop timeout row.

**Goal:** Two teeth legs plus git overhead finish (while git overhead stays under 60 s) before the host kills the Stop hook, so a slow test blocks as `TEETH_ENV` instead of letting the stop through, without changing CI behaviour.

**Acceptance Criteria:**

1. The teeth leg timeout becomes a named constant in `teeth.py` (value unchanged, 300 s; it also serves `--pr`). The Stop hook timeout in `hooks/hooks.json` and `hooks/copilot-hooks.json` rises to 660 s.
2. A test reads both hook files and the constant and fails if two legs leave under 60 s spare inside either Stop timeout. The 60 s spare is a margin, not a bound: git calls have no timeout.
3. A test shows a leg that exceeds the timeout yields `TEETH_ENV` (`teeth.py:29-30`).
4. Kernel growth ≤ 5 lines.
5. One live Copilot run records that `timeoutSec: 660` is accepted (no error, hook still fires); if it is capped lower, the slice stops and reports the cap instead of lowering the leg timeout.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Constant, its test and the timeout behaviour ship together.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
