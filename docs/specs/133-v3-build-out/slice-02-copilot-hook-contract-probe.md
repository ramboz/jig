---
status: DRAFT
kind: spike
dependencies: []
last_verified:
claimed_by:
---

## Slice 133-02 — Copilot hook-contract probe

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §1 subagent fix, §3 deny reason, A-2.

**Goal:** Learn what Copilot CLI actually sends and shows, so slice 03 can skip subagent stops and risk 17 can be closed or accepted. Time-box: 6 live runs.

**Acceptance Criteria:**

1. Record the raw `agentStop` payload for a main-agent stop and for a subagent stop (same session), and name the field, if any, that tells them apart.
2. Record whether Copilot shows the agent the `permissionDecisionReason` from a `preToolUse` deny (`hook.py:236-241`), with the transcript line.
3. Record the `preToolUse` payload shape v3 receives through `copilot-hooks.json`, which closes A-2 for v3.
4. Write the findings and the raw payloads (secrets removed) into this slice under `## Findings`; update ADR-0076 §1/§3 only by noting the result, not by changing its decisions.
5. No plugin code changes in this slice. Installability and coexistence stay in slice 132-08.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** One question set answered end to end on the live host; slice 03 consumes the answer.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
