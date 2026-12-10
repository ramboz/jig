---
status: DRAFT
kind: feature
dependencies: [133-02]
last_verified:
claimed_by:
---

## Slice 133-03 — Skip subagent stops

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §1 fix.

**Goal:** The Stop hook no longer blocks subagents with spurious `NO_SUBJECT` or `UNCOMMITTED`, while the main agent's stop check is unchanged; and, if slice 02 found a working variant, Copilot shows the deny reason.

**Acceptance Criteria:**

1. If slice 02 found a field in the `agentStop` payload that marks a subagent: `stop()` returns no decision for a subagent stop, before running `check`. If `agentStop` no longer fires for subagents on the probed CLI version, close with a version note and no code.
2. If slice 02 found nothing that tells them apart: close this slice with no code change and a note; the blocks stay as accepted noise (ADR-0076 §1). `NO_SUBJECT` is never dropped in turn mode.
3. A test feeds a recorded subagent payload and expects no block.
4. A test shows the main-agent stop still blocks on `NO_SUBJECT`, `UNCOMMITTED` and `SECRET_COMMITTED`.
5. If slice 02 found that the exit-0 deny JSON shows the reason on Copilot and still denies, the Copilot `pre-tool-use` path uses it, with a test; the Claude Code and Codex paths are unchanged.
6. Kernel growth ≤ 15 lines.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Hook change plus its tests in one slice; the payload facts come from slice 02.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
