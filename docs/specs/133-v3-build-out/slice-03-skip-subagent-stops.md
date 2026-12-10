---
status: DRAFT
kind: feature
dependencies: [133-02]
last_verified:
claimed_by:
---

## Slice 133-03 — Skip subagent stops

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §1 fix.

**Goal:** The Stop hook no longer blocks subagents with spurious `NO_SUBJECT`, while the main agent's stop check is unchanged.

**Acceptance Criteria:**

1. If slice 02 found a subagent field: `stop()` returns no decision for a subagent stop, before running `check`.
2. If slice 02 found no such field: in `--turn` mode, `NO_SUBJECT` does not block the stop; `--pr` mode (CI) still raises it. ADR-0076 Consequences already records this fallback.
3. A test feeds a recorded subagent payload (or a turn-mode run with an untrailed commit, in the fallback) and expects no block.
4. A test shows the main-agent stop still blocks on `UNCOMMITTED` and on `SECRET_COMMITTED`.
5. Kernel growth ≤ 15 lines.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Hook change plus its tests in one slice; the payload facts come from slice 02.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
