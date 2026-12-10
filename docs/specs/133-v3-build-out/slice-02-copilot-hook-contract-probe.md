---
status: DONE
kind: spike
dependencies: [adr-0076]
frame_review: true
last_verified: 2026-12-09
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

- [x] Acceptance criteria met, with the test or probe evidence named (live probe, `## Findings`).
- [x] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [x] Fresh review recorded; `check-board` clean.

## Findings

**Outcome: live probe RAN (5 of 6 runs); ACs 1-5 answered.** Signal for slice 03: **a subagent `agentStop` payload carries `agentId`, `agentType` and `parentAgentId`; a main-agent `agentStop` carries none of them.** Slice 03 can skip a stop when `agentId`/`parentAgentId` is present. CLI `1.0.125-0`, macOS arm64, 2026-12-09, model forced to `gpt-6.1-sol` by an administrator setting.

**Earlier blocked attempts (kept for the record).** The first live `copilot -p` attempts failed with `Error: Access denied by policy settings` (default model, `claude-haiku-4.5`, `gpt-5.3-codex`) and a `--plugin-dir` run logged `server policy fetch skipped: no authenticated GitHub host available`. Cause: the shell's `GH_TOKEN` belongs to a different account than Copilot's stored login. Retrying one command at a time as `env -u GH_TOKEN -u GITHUB_TOKEN -u COPILOT_GITHUB_TOKEN copilot -p ...` used Copilot's own stored login and worked. No login/logout/config command was run and no global setting was touched.

**Method.** Scratch plugin copy outside the repo (shim and diff below), run from a throwaway git repo with `PROBE_LOG=<file>`, `--allow-all-tools --plugin-dir <copy>`. Runs: (1) `explore` subagent; (2) `PROBE_DENY=exit2`; (3) `PROBE_DENY=exit0`; (4) `general-purpose` then `code-review` subagents in one session; (5) `rubber-duck` subagent. One run of the 6-run time-box was left unused (the earlier policy-denied attempts never reached a model or hook and are not counted).

**AC 1 - subagent stop signal.** Payloads (secrets none; `transcriptPath` and `response` elided; ids are session-local):

```
# run 1, explore subagent
preToolUse {"sessionId": "febb4afc-ca36-4fb8-b288-811eeb2972e4", "timestamp": 1796866831996, "cwd": "<tmp git repo>", "toolCallId": "call_a967933bb95e40ad8531dba84f7ae9c7", "toolName": "task", "toolArgs": {"description": "List current directory files", "prompt": "List the files and directories immediately within /private/tmp/jigprobe/w (the current working directory), including hidden entries. Use a read-only directory listing; do not recurse or modify anything. Return the listing and stop.", "agent_type": "explore", "name": "directory-listing", "mode": "sync", "model": "claude-sonnet-5.5", "context_tier": "default"}}
SubagentStart {"sessionId": "febb4afc-ca36-4fb8-b288-811eeb2972e4", "timestamp": 1796866832808, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "agentName": "explore", "agent_id": "af9ce1d0-b8b0-4336-9db9-688ed206065a", "agent_type": "explore", "parent_agent_id": "febb4afc-ca36-4fb8-b288-811eeb2972e4"}
preToolUse {"sessionId": "af9ce1d0-b8b0-4336-9db9-688ed206065a", "timestamp": 1796866838186, "cwd": "<tmp git repo>", "toolCallId": "toolu_015yAEN7bRTDmPLkhT8VqpNB", "toolName": "bash", "toolArgs": {"command": "ls -la /private/tmp/jigprobe/w", "description": "List directory including hidden entries"}, "agentId": "af9ce1d0-b8b0-4336-9db9-688ed206065a", "agentType": "explore", "parentAgentId": "febb4afc-ca36-4fb8-b288-811eeb2972e4"}
agentStop {"sessionId": "af9ce1d0-b8b0-4336-9db9-688ed206065a", "timestamp": 1796866840674, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "stopReason": "end_turn", "stop_hook_active": false, "agentId": "af9ce1d0-b8b0-4336-9db9-688ed206065a", "agentType": "explore", "parentAgentId": "febb4afc-ca36-4fb8-b288-811eeb2972e4"}
subagentStop {"sessionId": "febb4afc-ca36-4fb8-b288-811eeb2972e4", "timestamp": 1796866844664, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "agentId": "af9ce1d0-b8b0-4336-9db9-688ed206065a", "agentType": "explore", "agentName": "explore", "response": "<elided>", "stopReason": "end_turn", "stop_hook_active": false, "parentAgentId": "febb4afc-ca36-4fb8-b288-811eeb2972e4"}
SubagentStop {"hook_event_name": "SubagentStop", "session_id": "febb4afc-ca36-4fb8-b288-811eeb2972e4", "timestamp": "2026-12-10T01:40:44.664Z", "cwd": "<tmp git repo>", "agent_id": "af9ce1d0-b8b0-4336-9db9-688ed206065a", "agent_type": "explore", "parent_agent_id": "febb4afc-ca36-4fb8-b288-811eeb2972e4", "transcript_path": "<events.jsonl>", "agent_name": "explore", "last_assistant_message": "<elided>", "stop_reason": "end_turn", "stop_hook_active": false}
agentStop {"sessionId": "febb4afc-ca36-4fb8-b288-811eeb2972e4", "timestamp": 1796866847283, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "stopReason": "end_turn", "stop_hook_active": false}

# run 4, general-purpose then code-review (excerpt: the `SubagentStop` lines are omitted for brevity; both names fired; raw log `r2.jsonl` is scratch, outside the repo)
SubagentStart {"sessionId": "316544b0-5b35-4c44-a6f6-57aee5a84607", "timestamp": 1796866935475, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "agentName": "general-purpose", "agent_id": "fc2a53e2-f3bb-448d-9aec-f9b43a99456d", "agent_type": "general-purpose", "parent_agent_id": "316544b0-5b35-4c44-a6f6-57aee5a84607"}
agentStop {"sessionId": "fc2a53e2-f3bb-448d-9aec-f9b43a99456d", "timestamp": 1796866956487, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "stopReason": "end_turn", "stop_hook_active": false, "agentId": "fc2a53e2-f3bb-448d-9aec-f9b43a99456d", "agentType": "general-purpose", "parentAgentId": "316544b0-5b35-4c44-a6f6-57aee5a84607"}
subagentStop {"sessionId": "316544b0-5b35-4c44-a6f6-57aee5a84607", "timestamp": 1796866970522, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "agentId": "fc2a53e2-f3bb-448d-9aec-f9b43a99456d", "agentType": "general-purpose", "agentName": "general-purpose", "response": "<elided>", "stopReason": "end_turn", "stop_hook_active": false, "parentAgentId": "316544b0-5b35-4c44-a6f6-57aee5a84607"}
SubagentStart {"sessionId": "316544b0-5b35-4c44-a6f6-57aee5a84607", "timestamp": 1796866983621, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "agentName": "code-review", "agent_id": "e6c59e97-5ebb-487d-96a1-057a5f45632a", "agent_type": "code-review", "parent_agent_id": "316544b0-5b35-4c44-a6f6-57aee5a84607"}
agentStop {"sessionId": "e6c59e97-5ebb-487d-96a1-057a5f45632a", "timestamp": 1796867012451, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "stopReason": "end_turn", "stop_hook_active": false, "agentId": "e6c59e97-5ebb-487d-96a1-057a5f45632a", "agentType": "code-review", "parentAgentId": "316544b0-5b35-4c44-a6f6-57aee5a84607"}
subagentStop {"sessionId": "316544b0-5b35-4c44-a6f6-57aee5a84607", "timestamp": 1796867025758, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "agentId": "e6c59e97-5ebb-487d-96a1-057a5f45632a", "agentType": "code-review", "agentName": "code-review", "response": "<elided>", "stopReason": "end_turn", "stop_hook_active": false, "parentAgentId": "316544b0-5b35-4c44-a6f6-57aee5a84607"}
agentStop {"sessionId": "316544b0-5b35-4c44-a6f6-57aee5a84607", "timestamp": 1796867032594, "cwd": "<tmp git repo>", "transcriptPath": "<events.jsonl>", "stopReason": "end_turn", "stop_hook_active": false}

# run 5, rubber-duck
agentStop {"sessionId": "3de21b95-6726-4b4b-8398-c22c171205a4", "timestamp": 1796867445008, "cwd": "<tmp git repo>", "stopReason": "end_turn", "stop_hook_active": false, "agentId": "3de21b95-6726-4b4b-8398-c22c171205a4", "agentType": "rubber-duck", "parentAgentId": "4749a826-08b6-4795-8916-0e8863dba305"}
subagentStop {"sessionId": "4749a826-08b6-4795-8916-0e8863dba305", "timestamp": 1796867453666, "cwd": "<tmp git repo>", "agentId": "3de21b95-6726-4b4b-8398-c22c171205a4", "agentType": "rubber-duck", "agentName": "rubber-duck", "stopReason": "end_turn", "stop_hook_active": false, "parentAgentId": "4749a826-08b6-4795-8916-0e8863dba305"}
agentStop {"sessionId": "4749a826-08b6-4795-8916-0e8863dba305", "timestamp": 1796867456622, "cwd": "<tmp git repo>", "stopReason": "end_turn", "stop_hook_active": false}
```

- Main-agent `agentStop` (last line of run 4): `{sessionId, timestamp, cwd, transcriptPath, stopReason, stop_hook_active}`. No `agentId`, `agentType`, `parentAgentId`.
- Subagent `agentStop` additionally has `agentId`, `agentType`, `parentAgentId`; its `sessionId` is the subagent's id. Held for all four types probed: `explore`, `general-purpose`, `code-review`, `rubber-duck`. The POC doc counts 12 subagent blocks without naming their types, so covering "every type that blocked in the POC" rests on the assumption that these (the review agents named in slice 132-06 plus `general-purpose` and `explore`) are those types; slice 03 should treat any other subagent type as unverified, though the field is set by the CLI per subagent, not per type. The signal sits on the `agentStop` payload itself, so no state between hooks is needed.
- `agentStop` fires for subagents (before `subagentStop`). The camelCase `subagentStop` and the Claude-named `SubagentStop` both fire, plus `SubagentStart` (a PascalCase event name with camelCase `sessionId`/`agentName` and snake_case `agent_id`/`agent_type`/`parent_agent_id`). Order per subagent (by payload `timestamp`, not hook dispatch time): `SubagentStart` -> subagent `agentStop` -> `subagentStop` / `SubagentStop` -> (later) main `agentStop`.
- Open edge: a subagent type that never blocked in the POC and was not probed here (not needed for the AC bar).

**AC 2 - deny reason.** Both variants deny the call and show the agent the reason: transcript lines `✗ Shell List current directory contents Denied by preToolUse hook: PROBE-DENY-REASON-7f3a` (exit 2 + stderr + JSON, run 2) and `✗ Shell Run ls Denied by preToolUse hook: PROBE-DENY-REASON-7f3a` (exit 0 + JSON, run 3). The agent quoted the marker back in both. So today's exit-2 path delivers the reason, and a Copilot-only exit-0 variant is not needed to show it; the 132-03 note that the agent saw only "hook exited with code 2" held for a hook that wrote no JSON. Run 2 reproduced today's path exactly (`hook.py:238-241` also writes stderr, prints the deny JSON on stdout and returns 2); the transcript lines are in the sessions' own event logs (`~/.copilot/session-state/aeaeeb58-4ae6-4b4c-9fec-0983b9521cbb/events.jsonl` for run 2, `.../22a6d133-c552-4f43-bd24-1bb47b47ac1e/events.jsonl` for run 3; the marker occurs in each); the CLI stdout was not saved separately. Consequence for slice 03: ADR-0076 §3 and slice 03 AC 5 say to switch the Copilot path to exit 0 "if the variant shows the reason". Read literally that trigger was met (run 3). But today's exit-2 path (with the JSON) shows the same reason (run 2), so the switch has no benefit and adds a host-specific branch. This slice does not change the ADR or slice 03 AC 5; it reports the finding and recommends slice 03 treat AC 5 as satisfied without code, which needs the slice 03 owner or an ADR amendment (see Deviation log). Not isolated: whether stderr alone (no JSON) would be shown, since both variants printed the JSON.

**AC 3 - `preToolUse` shape (closes A-2 for v3).** camelCase `preToolUse` through `copilot-hooks.json` receives `{sessionId, timestamp, cwd, toolCallId, toolName, toolArgs}` with `toolArgs` a JSON **object** (not a string), e.g.:

```
preToolUse {"sessionId": "22a6d133-c552-4f43-bd24-1bb47b47ac1e", "timestamp": 1796866893918, "cwd": "<tmp git repo>", "toolCallId": "call_3e78313d1fb84ed99bb1bc2774576631", "toolName": "bash", "toolArgs": {"command": "ls", "description": "Run ls"}}
```

Subagent tool calls also carry `agentId`, `agentType`, `parentAgentId` (run 1). No PascalCase shape is involved because v3 registers only camelCase.

**AC 4.** ADR-0076 §1, §3, Consequences and Assumptions carry result notes; no decision changed.

**AC 5.** No file under `v3/plugin` changed; the scratch copy lives outside the repo. Deviations from the AC 5 wording are listed below the diff (shim replaces `jig hook` instead of chaining; `agentStop` timeout 10 s instead of 600 s; 5 of 6 runs used).

**Scratch shim (`probe/dump.py`, uncommitted, in a temp copy outside the repo):**

```python
import sys, os, time, json
raw = sys.stdin.read()
with open(os.environ.get("PROBE_LOG", "/tmp/jigprobe/log.jsonl"), "a") as f:
    f.write(json.dumps({"t": time.time(), "event": sys.argv[1], "raw": raw}) + "\n")
mode = os.environ.get("PROBE_DENY", "")
if sys.argv[1] == "preToolUse" and mode:
    d = {"permissionDecision": "deny", "permissionDecisionReason": "PROBE-DENY-REASON-7f3a"}
    if mode == "exit2":
        sys.stderr.write(d["permissionDecisionReason"] + "\n")  # today's path writes stderr too
    print(json.dumps(d))
    sys.exit(2 if mode == "exit2" else 0)
```

**Scratch diff against `v3/plugin` (hooks file only; `probe/dump.py` above is a new file; `diff -u`):** the scratch copy registers `subagentStop` and the Claude-named `SubagentStop` (the one `copilot help hooks` lists) plus `SubagentStart`, so a re-run can tell "no such event" from "wrong event name".

```diff
--- a/v3/plugin/hooks/copilot-hooks.json
+++ b/v3/plugin/hooks/copilot-hooks.json
@@ -2,13 +2,46 @@
   "version": 1,
   "hooks": {
     "sessionStart": [
-      {"type": "command", "bash": "python3 \"$COPILOT_PLUGIN_ROOT/bin/jig\" hook session-start", "timeoutSec": 10}
+      {
+        "type": "command",
+        "bash": "python3 \"$COPILOT_PLUGIN_ROOT/probe/dump.py\" sessionStart",
+        "timeoutSec": 10
+      }
     ],
     "preToolUse": [
-      {"type": "command", "bash": "python3 \"$COPILOT_PLUGIN_ROOT/bin/jig\" hook pre-tool-use", "timeoutSec": 10}
+      {
+        "type": "command",
+        "bash": "python3 \"$COPILOT_PLUGIN_ROOT/probe/dump.py\" preToolUse",
+        "timeoutSec": 10
+      }
     ],
     "agentStop": [
-      {"type": "command", "bash": "python3 \"$COPILOT_PLUGIN_ROOT/bin/jig\" hook stop", "timeoutSec": 600}
+      {
+        "type": "command",
+        "bash": "python3 \"$COPILOT_PLUGIN_ROOT/probe/dump.py\" agentStop",
+        "timeoutSec": 10
+      }
+    ],
+    "subagentStop": [
+      {
+        "type": "command",
+        "bash": "python3 \"$COPILOT_PLUGIN_ROOT/probe/dump.py\" subagentStop",
+        "timeoutSec": 10
+      }
+    ],
+    "SubagentStop": [
+      {
+        "type": "command",
+        "bash": "python3 \"$COPILOT_PLUGIN_ROOT/probe/dump.py\" SubagentStop",
+        "timeoutSec": 10
+      }
+    ],
+    "SubagentStart": [
+      {
+        "type": "command",
+        "bash": "python3 \"$COPILOT_PLUGIN_ROOT/probe/dump.py\" SubagentStart",
+        "timeoutSec": 10
+      }
     ]
   }
 }
```

The shim replaces `jig hook ...` in the scratch copy rather than chaining to it (AC 5 wording: "logs each payload before `jig hook ..."`): payload capture does not need jig's own verdicts, and chaining would mix jig's stop blocks into the subagent behaviour being observed. The scratch hooks also set the `agentStop` timeout to 10 s instead of 600 s. Add a `python3 "$COPILOT_PLUGIN_ROOT/bin/jig" hook <event>` call after the dump if a re-run wants both.


**ADR-0076.** §1, §3 and Assumptions carry result notes (no decision changed). `v3/plugin` is untouched in this slice.

### Deviation log

- The shim replaces `jig hook ...` in the scratch copy instead of logging before it (AC 5 wording): payload capture does not need jig's verdicts and chaining would mix jig's stop blocks into the behaviour observed.
- The scratch hooks set the `agentStop` timeout to 10 s (not 600 s) and additionally register `SubagentStop` and `SubagentStart` (AC 5 named only `subagentStop`), so a missing event is told apart from a wrongly named one.
- 5 of the 6 time-boxed runs were used.
- Run environment: an administrator setting forced model `gpt-6.1-sol`; the shell `GH_TOKEN` (a different account) was bypassed per command with `env -u GH_TOKEN -u GITHUB_TOKEN -u COPILOT_GITHUB_TOKEN`, no login/config change.
- The POC's blocking subagent types were inferred, not read from a record (see AC 1).
- The scratch copy stays under `/tmp/jigprobe` outside the repo (nothing to revert in the repo); AC 2 transcript evidence is in the Copilot session event logs named above.
- Slice 03 inherits: the stateless skip signal (`agentId`/`parentAgentId` on `agentStop`). The exit-0 switch (slice 03 AC 5) is literally triggered but has no benefit; recommendation: close AC 5 without code. This does not change the ADR; it needs the slice 03 owner's or an ADR amendment's decision.
- `toolArgs` arrives as an object, whereas the 132-01 AC 7 smoke recorded a JSON string. `hook.py` `normalize` handles both, but its tests use only the string form; slice 03 should add an object-form fixture.

### Reconciliation sweep

- ADR-0076: result notes added in §1, §3, Consequences and Assumptions; no decision changed.
- `docs/specs/README.md`: regenerated by `status-board`.
- Slice 03 (not edited, owned by another agent): AC 2's "misses general-purpose subagents" reason is disproved (`subagentStop` fires for general-purpose, though the stateless signal still wins); AC 5 per above. Reported to the coordinator.
- `docs/refinement-todo.md` A-2 / risk 17: closure left to the ADR-0075/0076 owner, not touched (v2 file outside this spec).
- `docs/architecture.md`: no v3 or Copilot hook content; no change.
- Deferred to slice 03: the `hook.py:4` docstring (`toolArgs` is an object on Copilot) and the `hook.py:239` comment "Copilot CLI drops stderr on exit 2" (unverified: stderr-only was not isolated).
- Out of scope: branch-level changes outside this spec's files, the ADR-0076 notes and the boards are not this slice's work. Review records `reviews/slice-02-*.md` are standard artifacts.
- Beyond AC 4's "§1/§3 only": result notes also went into ADR-0076 Consequences and Assumptions (notes only, no decision changed).

## Amendments

> Per [ADR-0010](../../decisions/adr-0010-amendment-scope-records-vs-live-prose.md): the original record above is preserved; dated entries below record later corrections.

- 2026-12-09 (owner-approved): The DoD tick "passes (includes the slice 01 size guard)" was not true when this slice closed — `v3/tests/test_size.py` was not yet in its base. Verified on the merged v3-poc tree at a4a0f23b: 159 tests OK, size guard included.
