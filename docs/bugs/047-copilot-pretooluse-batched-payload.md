---
status: DONE
tier: gnarly
severity: high
claimed_by: copilot-hook-adapter-pretooluse-fix
regression_test: skills/scaffold-init/test_copilot_hook_adapter.py::EnforcingModeTests
main_repro_checked_at: 2026-12-08
main_repro_ref: origin/main@a514ebf6
main_repro_result: reproduces
red_confirmed_at: 2026-12-08
green_confirmed_at: 2026-12-08
fix_class: structural_fix
security_surface: true
escalated_to:
closure_schema: 1
---

# Bug 047: copilot-pretooluse-batched-payload

## Symptom

Under Copilot CLI 1.0.123-2 with the jig plugin, every `--enforce PreToolUse` hook
(`jig-secret-scan.sh`, `jig-spec-gate.sh`, `copilot_permissions_floor.py`) silently
allows. A `create` of a file holding jig's synthetic AWS-key fixture was written
unblocked; a destructive bash command is allowed. Security defect: the enforcing
floor is inert on the Copilot host.

## Repro

Batched shape (what the CLI sends):
`{"sessionId":"s","cwd":"/p","toolCalls":[{"id":"c0","name":"bash","args":{"command":"<destructive rm, built from parts>"}}]}`
piped to `python3 skills/scaffold-init/copilot_hook_adapter.py --enforce PreToolUse skills/scaffold-init/copilot_permissions_floor.py`
-> rc 0 (allow). Flat `toolName/toolArgs` shape -> rc 2 (deny).
Regression suite: `cd skills/scaffold-init && python3 -m unittest test_copilot_hook_adapter.EnforcingModeTests`.

## Evidence

- Copilot session events (owner-observed, CLI 1.0.123-2): preToolUse input is `{sessionId, cwd, toolCalls:[{id,name,args}]}`; no `workingDirectory`; postToolUse stays flat.
- `translate_payload` read only `toolName`/`toolArgs`/`workingDirectory` -> `tool_name`/`tool_input` empty, hooks no-op. Witnessed red: 7 new tests fail on main a514ebf6.
- Copilot `create` uses `file_text`; `edit` uses `old_str`/`new_str`. `jig-secret-scan.sh` reads `content` (Write) / `new_string` (Edit). Spec gate and the floor read only `path`/`file_path` / `command`, which Copilot already names the same.
- Source for output contract: GitHub hooks reference (docs.github.com/en/copilot/reference/hooks-reference): command preToolUse hooks are fail-closed on non-zero exit (including 2), and `permissionDecision: deny` + `permissionDecisionReason` is the decision body. The docs and the installed 1.0.119 package (binary only, no SDK .d.ts shipped) document NO batched `toolCalls` input or batch-specific output shape; the batched shape is owner-observed only. We therefore emit the same single deny object + non-zero exit, with no per-call shape guessed.

## Hypotheses

- [ ] H1: hook scripts themselves fail on Copilot args only (field names), falsify by running them with the flat shape: the floor denies in flat shape, so the scripts are fine for `command`/`path`.
- [x] H2 (leading): the adapter does not understand the batched `toolCalls` shape (and `cwd`), so it forwards an empty tool_name/tool_input; confirm by the rc 2 vs rc 0 repro above.
- [ ] H3: the permissions floor mis-matches in batched mode, falsify: floor has no tool_name dependence; it only reads `tool_input.command`, which the adapter never populated.
Separate, additive cause: the secret-scan field-name mismatch (`file_text`/`new_str`) defeats it even in the flat shape.

## Root cause

Process cause, not output: `translate_payload` was grounded on the documented flat PreToolUse shape and Claude-named args. The CLI's actual preToolUse payload is batched (`toolCalls`, `cwd`), and Copilot's `create`/`edit` argument names differ from Claude's. The translation layer silently degraded (by design, fail-open) to an empty `tool_input`, which every enforcing script treats as nothing to block. Enumeration: the only code that reads Copilot payload fields for hooks is `copilot_hook_adapter.py` (`git grep -n "toolName\|workingDirectory" -- ':!docs' ':!hosts'`); hosts/* are generated copies of it.

## Repository closure inventory

**Equivalent / convergent logic searched:** `git grep -n "toolName\|toolArgs\|workingDirectory\|file_text\|new_str"` across skills/, hooks/, scripts/; only the adapter translates Copilot payloads. hosts/{claude,codex,copilot} carry generated copies of the adapter.

**Relevant history inspected:** `git log --oneline -- skills/scaffold-init/copilot_hook_adapter.py` (113-04/05 built it from SDK types for the flat shape; bug 036 added the root publisher). No prior batched handling.

**Affected call sites:** adapter `translate_payload` / `project_dir_from_payload` / `main` enforcing branch; enforcing consumers jig-secret-scan.sh, jig-spec-gate.sh, copilot_permissions_floor.py; generated host copies.

**Reuse decision:** extend the adapter in place (canonical hook scripts stay byte-identical across hosts); map Copilot arg names in the adapter, not in the shared scripts.

## Fix class

structural_fix

## Fix

Adapter (`skills/scaffold-init/copilot_hook_adapter.py`): `translate_payloads` fans a batched `toolCalls` payload into one flat payload per call; `cwd` maps to `CLAUDE_PROJECT_DIR`; Copilot arg names are mapped (`file_text`->`content`, `new_str`->`new_string`, `old_str`->`old_string`, Copilot name wins over a benign Claude-named key). Enforcing mode runs the hook per call and denies on the first non-zero exit; a present-but-unusable `toolCalls` (empty, non-list, malformed entry) is denied (exit 2) rather than allowed. Non-JSON input stays fail-open. Host copies regenerated.

Assumption (residual risk): the batched input shape is owner-observed (CLI 1.0.123-2), not in the GitHub hooks reference; a differently-named variant would still fall to the flat path. The deny output is the documented single `permissionDecision: deny` body plus non-zero exit; no batch-specific output shape is documented.

## Call-site closure

**Disposition per affected site:**

- `copilot_hook_adapter.py` (translate/project_dir/main): **changed**; tested in `EnforcingModeTests`.
- Generated copies under hosts/{claude,codex,copilot}: **changed** via `scripts/build_host_packages.py` (no hand edits).
- `jig-secret-scan.sh`: **left alone** (canonical, byte-identical across hosts); the adapter now maps `file_text`/`new_str`; tested (batched create, flat create, batched edit).
- `jig-spec-gate.sh`: **tested** (batched edit of docs/conventions.md denied); reads `path` already.
- `copilot_permissions_floor.py`: **tested** (batched destructive command denied); unchanged.
- Protected-paths / boundary-warn scripts: **left alone**; read `file_path`/`path` only, fixed by shape handling.

## Already tried

First applied the fix before the red test; reverted it so red was witnessed on unfixed code.

## Regression test

`skills/scaffold-init/test_copilot_hook_adapter.py::EnforcingModeTests` (10 new tests: batched/flat destructive, any-call-denied, safe batch, secret-scan create/edit field names, spec-gate, cwd, unusable toolCalls, arg-name precedence).

## Proof

Red: 7 of the first 8 tests failed on main a514ebf6. Green: 109 tests in test_copilot_hook_adapter + test_copilot_permissions_floor pass; hooks/scripts/test_jig_secret_scan.py passes. Original repro (batched destructive bash via adapter + floor) now rc 2 (flat also rc 2). Verified: original reported repro re-run clean on the fixed tree (attested).

## Learning

See docs/memory/learnings.md (bug 047).

## Main recheck

- 2026-12-08 - `origin/main@a514ebf6` -> reproduces: batched toolCalls payload through adapter --enforce + permissions floor on main a514ebf6 returns rc 0 (allow); flat returns rc 2
