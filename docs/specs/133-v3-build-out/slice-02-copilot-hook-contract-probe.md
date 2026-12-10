---
status: READY_FOR_IMPLEMENTATION
kind: spike
dependencies: [adr-0076]
frame_review: true
last_verified:
claimed_by:
---

## Slice 133-02 — Copilot hook-contract probe

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §1 subagent fix, §3 deny reason, A-2.

**Goal:** Learn what Copilot CLI actually sends and shows, so slice 03 can skip subagent stops and risk 17 can be closed or accepted. Time-box: 6 live runs.

**Acceptance Criteria:**

1. Record the raw `agentStop` payload for a main-agent stop and for subagent stops (same session), using the subagent types that produced the POC blocks, general-purpose included. Note whether the documented `subagentStop` event fires and whether `agentStop` still fires for subagents. Log the order of `subagentStop` and `agentStop` within a stop. A signal counts only if it is on the `agentStop` payload itself (no state carried between hooks) and holds for every subagent type that blocked in the POC, general-purpose included; otherwise record the stops as indistinguishable noise. Name the signal and the CLI version.
2. Record whether Copilot shows the agent the `permissionDecisionReason` from a `preToolUse` deny (`hook.py:236-241`), with the transcript line, for today's exit-2 path and for a Copilot-only variant (exit 0 with the deny JSON). Record whether the variant still denies.
3. Record the `preToolUse` payload shape v3 receives through `copilot-hooks.json`, which closes A-2 for v3.
4. Write the findings and the raw payloads (secrets removed) into this slice under `## Findings`; update ADR-0076 §1/§3 only by noting the result, not by changing its decisions.
5. No plugin code changes are committed in this slice (the probe runs from an uncommitted scratch copy, reverted, with its diff pasted into `## Findings`: a stdin-dump shim that logs each payload before `jig hook ...`, a log-only `subagentStop` entry in the scratch hooks file, and the exit-0 deny variant). Installability and coexistence stay in slice 132-08.

**Check:** `python3 -m unittest discover -s v3/tests -q` plus `git diff --quiet <base> -- v3/plugin` (guards that no code changed; the spike's evidence is the `## Findings` section)

**Anti-horizontal-phasing check:** One question set answered end to end on the live host; slice 03 consumes the answer.

**DoD:**

- [ ] Acceptance criteria met, with the test or probe evidence named.
- [ ] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [ ] Fresh review recorded; `check-board` clean.
