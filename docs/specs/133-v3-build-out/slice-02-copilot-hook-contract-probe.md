---
status: IN_PROGRESS
kind: spike
dependencies: [adr-0076]
frame_review: true
last_verified:
claimed_by: solid-enigma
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

## Findings

**Outcome: live probe NOT RUN (blocked by the host); ACs 1-3 are unanswered, not passed.** Slice 03 must follow its AC 2 branch (no stateless signal established: close with no code change, subagent stops stay accepted noise per ADR-0076 §1) unless the owner re-runs the probe below on a working Copilot account first. Nothing here is a pass for the live questions.

**Environment.** Copilot CLI `1.0.125-0` (macOS, arm64). Date 2026-12-09.

**Why it did not run.** Every live `copilot -p` failed before the first model call, on three consecutive attempts across three models (default, `claude-haiku-4.5`, `gpt-5.3-codex`): `Error: Access denied by policy settings`. A `--log-dir` run with the scratch plugin loaded via `--plugin-dir` logged `server policy fetch skipped: no authenticated GitHub host available` and no hook fired (`sessionStart` included), so the scratch hooks never ran. The shell's `GH_TOKEN` belongs to a different GitHub account than the one Copilot is set up for; no account was switched, no global plugin or account setting was touched, and no credits were spent. Hence no raw `agentStop` / `subagentStop` / `preToolUse` payloads exist to paste.

**What the installed CLI documents (`copilot help hooks`, 1.0.125-0; declared contract, not observed).**

- A hook reads one JSON event on stdin: `sessionId`, `timestamp`, `cwd` plus event fields (`toolName`, `toolArgs` for tool events). "A tool call made by a subagent also has `agentId`, `agentType` and `parentAgentId`." That sentence is about tool-call events; the help text does not say `agentStop` carries those fields.
- Claude Code event names (`PreToolUse`, `Stop`, `SubagentStop`, ...) get snake_case fields (`session_id`, `tool_name`, `tool_input`, `agent_id`, `agent_type`, `parent_agent_id`). Other events (`SubagentStart`, `PermissionRequest`, `Notification`) keep camelCase, with `agent_id`/`agent_type`/`parent_agent_id` for a subagent. Both `agentStop` and a Claude-named `SubagentStop` are named as valid event names; a camelCase `subagentStop` is not listed in `copilot help hooks` (it appears in spec 113 slice 01's event list).
- "To respond, exit 0 and print JSON on stdout. A `preToolUse` hook blocks the call with `{"permissionDecision": "deny", "permissionDecisionReason": "why"}`." So the documented deny path is exit 0 plus JSON; v3's exit-2 path is not the documented one. "A `preToolUse` hook that fails denies the call; one that times out lets it run."

**Per AC.**

1. *Subagent stop signal: unanswered.* Not captured: main vs subagent `agentStop` payloads, whether `subagentStop` fires, event order, per-subagent-type coverage (general-purpose included). Second-hand only: the 132-03 comparison ([slice-03-comparison.md](../132-v3-poc/slice-03-comparison.md): "12 subagent stops, all blocked with `NO_SUBJECT`"; the 132-01 smoke block "carries `parentToolCallId` and the code-review agent id") suggests a subagent marker exists, but the raw payload was not retained, the field name differs from the documented `agentId`/`parentAgentId`, and it was seen for a code-review agent, not general-purpose. That does not meet the AC's bar (on the `agentStop` payload, every blocking subagent type), so no signal is named.
2. *Deny reason shown to the agent: partially known, not for the variant.* Exit-2 path: the 132-03 live runs recorded that a deny "shows the agent only 'hook exited with code 2'" (slice-03-comparison.md, P1 probes), i.e. the reason is not delivered today. Exit-0-with-JSON variant (the documented path): not run, so whether it shows the reason and still denies is unknown. The probe shim below emits both variants (`PROBE_DENY=exit2|exit0`) with the marker `PROBE-DENY-REASON-7f3a` to grep for in the transcript.
3. *`preToolUse` shape: documented, not observed.* For camelCase `preToolUse` (what `copilot-hooks.json` registers) the docs imply `{sessionId, timestamp, cwd, toolName, toolArgs}` with `toolArgs` a JSON string, matching the shape captured in the 132-01 smoke and the fixtures in `v3/tests/test_hooks.py` (`COPILOT_CAMEL`). v3 does not register PascalCase `PreToolUse` for Copilot, so A-2 does not apply to v3; "closed for v3" rests on the docs plus the 132-01 capture, not a fresh live capture.

**Local evidence that was possible.** The shim was exercised offline with synthetic payloads: it logs one JSON line per event, `PROBE_DENY=exit0` prints the deny JSON and exits 0, `PROBE_DENY=exit2` prints it and exits 2 (verified rc 0 / 0 / 2). This shows the probe is ready; it says nothing about Copilot's behaviour.

**To finish the probe (6 live runs max) on a working account.**

1. Apply the scratch diff below to a copy of `v3/plugin`, run `copilot -p ... --plugin-dir <copy> --allow-all-tools` from a throwaway git repo with `PROBE_LOG=<file>`.
2. Run 1-2: main-agent turn with one `task` subagent each of `general-purpose`, `explore`, `code-review`; read the log for `agentStop`/`subagentStop` payloads and order.
3. Run 3-4: `PROBE_DENY=exit2` then `PROBE_DENY=exit0` with a prompt that makes the agent run `ls`; grep the transcript for the marker and check whether `ls` ran.
4. Paste payloads here with secrets removed; revert the copy.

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
+        "bash": "python3 \"$COPILOT_PLUGIN_ROOT/probe/dump.py\" subagentStart",
+        "timeoutSec": 10
+      }
     ]
   }
 }
```

The shim replaces `jig hook ...` in the scratch copy rather than chaining to it (AC 5 wording: "logs each payload before `jig hook ..."`): payload capture does not need jig's own verdicts, and chaining would mix jig's stop blocks into the subagent behaviour being observed. Add a `python3 "$COPILOT_PLUGIN_ROOT/bin/jig" hook <event>` call after the dump if a re-run wants both.

**Closure decision (deviation from the DoD).** DoD item 1 ("Acceptance criteria met") is **not met** for ACs 1-3; AC 4 is met only for what could be recorded and AC 5 is met (no plugin change, scratch copy outside the repo). The slice is closed as a spike whose outcome is "host blocked, fallback applies": ADR-0076 §1 already says that with no signal the blocks stay accepted noise, and slice 03 AC 2 closes with no code in that case, so no later slice is stuck. The live questions stay open until the probe above is re-run on a working account; slice 133-03 or 132-08 may pick the re-run up. This is recorded as a deviation, not as a pass.

**ADR-0076.** §1 and §3 carry result notes (no decision changed). `v3/plugin` is untouched in this slice.
