---
status: DONE
kind: feature
dependencies: [133-02, adr-0076]
frame_review: true
last_verified: 2026-12-09
---

## Slice 133-03 — Skip subagent stops

**Implements:** [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §1 fix.

**Goal:** The Stop hook no longer blocks subagents with spurious `NO_SUBJECT` or `UNCOMMITTED`, while the main agent's stop check is unchanged; and, if slice 02 found a working variant, Copilot shows the deny reason.

**Acceptance Criteria:**

1. If slice 02 found any reliable signal that marks a subagent (a field on the `agentStop` payload itself that holds for general-purpose subagents; no state carried between hooks): `stop()` returns no decision for a subagent stop, before running `check`. If `agentStop` no longer fires for subagents on the probed CLI version, close with a version note and no code.
2. A signal that needs stored state or a `subagentStop` correlation does not count (it does not fit the line cap). If slice 02 found no stateless signal: close this slice with no code change and a note; the blocks stay as accepted noise (ADR-0076 §1). `NO_SUBJECT` is never dropped in turn mode.
3. A test feeds a recorded subagent payload and expects no block.
4. A test shows the main-agent stop still blocks on `NO_SUBJECT`, `UNCOMMITTED` and `SECRET_COMMITTED`.
5. If slice 02 found that the exit-0 deny JSON shows the reason on Copilot and still denies, the Copilot `pre-tool-use` path uses it, selected by an explicit host marker in `copilot-hooks.json` (for example `hook pre-tool-use --host copilot`), never inferred from payload shape, with a test that the Claude Code path still exits 2; the Claude Code and Codex paths are unchanged.
6. Kernel growth ≤ 15 lines.

**Check:** `python3 -m unittest discover -s v3/tests -q`

**Anti-horizontal-phasing check:** Hook change plus its tests in one slice; the payload facts come from slice 02.

**DoD:**

- [x] Acceptance criteria met, with the test or probe evidence named.
- [x] `python3 -m unittest discover -s v3/tests -q` passes (includes the slice 01 size guard).
- [x] Fresh review recorded; `check-board` clean.

## Evidence

- AC1: `stop()` returns no decision when the payload has `agentId` or `parentAgentId` (`v3/plugin/jig/hook.py`, first statement of `stop()`, before `check` and the block counter). Signal from slice 02 `## Findings` (CLI 1.0.125-0): subagent `agentStop` carries `agentId`/`agentType`/`parentAgentId`; the main agent's carries none. No stored state.
- AC3: `test_stop_skips_a_subagent` (includes a payload pasted from slice 02 run 4, general-purpose subagent, with `cwd` swapped), `test_stop_skips_a_subagent_on_uncommitted_code_but_blocks_the_main_agent`, `test_stop_skips_a_subagent_even_with_a_committed_secret` in `v3/tests/test_hooks.py`. Witnessed red with the guard removed (4 failures), green with it.
- AC4: main-agent stop still blocks on `NO_SUBJECT` (`test_stop_skips_a_subagent`, plus existing `test_stop_blocks_code_without_evidence`), `UNCOMMITTED` and `SECRET_COMMITTED` (the two new tests name the reason code).
- AC6: kernel growth is 4 lines in `hook.py` (a 2-line comment, the condition and the return); two comment/docstring lines were reworded in place (net 0).
- Owner-requested fixture: `test_pre_tool_use_reads_tool_args_given_as_an_object` feeds `toolArgs` as an object (the shape slice 02 observed) and expects a deny.

## Reconciliation

### Deviation log

- AC5 closed WITHOUT a code change, by explicit owner decision (2026-12-09). Slice 02 showed the exit-0 deny JSON does show the reason (run 3), so the AC's trigger is literally met. But today's exit-2 path, which also prints the same JSON, shows the same reason (run 2), so the switch gains nothing and would add a host-specific branch and a `--host` marker. Exit 2 stays; no `copilot-hooks.json` change. ADR-0076 §3 is left unchanged (an Accepted ADR; the result is recorded here and in slice 02 `## Findings`).
- AC2's stated reason was corrected in place, by explicit owner approval (2026-12-09): "(it does not fit the line cap and misses general-purpose subagents)" became "(it does not fit the line cap)". The probe disproved the second clause: `subagentStop` does fire for general-purpose subagents (slice 02 `## Findings`). The criterion itself is unchanged.
- A subagent stop now skips every stop check, including `SECRET_COMMITTED`; the main agent's stop, `jig check` and CI still catch a committed secret. Deliberate (ADR-0076 §1).
- snake_case `agent_id` is deliberately not matched: Claude Code subagents fire `SubagentStop`, not this hook.
- Only four subagent types were probed (explore, general-purpose, code-review, rubber-duck); other types are unverified, though the CLI sets the field per subagent.
- Compliance review 1 returned `needs-changes` (AC4 had no main-agent `UNCOMMITTED` stop-hook test; stale `toolArgs` docstring and an unverified stderr comment in `hook.py`); fixed and re-reviewed to `pass`. The recorded verdicts are as returned. Craft: `pass` with three nits, all addressed (reason codes named, comment on its own lines, snake_case note).
- Unverified comment "Copilot CLI drops stderr on exit 2" reworded to match slice 02 (stderr-only was not isolated).
- The main-agent stop tests use synthetic payloads (`payload(cwd=...)`), not slice 02's recorded raw main-agent `agentStop` (a frame-critique suggestion not taken): the main-agent path ignores every field except `cwd` and `stop_hook_active`, and the recorded subagent payload is used for the signal itself.
- Size guard: kernel growth 4 lines, within the 15-line cap. No v2 files changed.

### Reconciliation sweep

| File | Disposition |
|---|---|
| `v3/plugin/jig/hook.py` | updated (guard, docstring, comment) |
| `v3/tests/test_hooks.py` | updated (three stop tests, one object-`toolArgs` test) |
| `v3/plugin/hooks/copilot-hooks.json`, `hooks.json` | deliberately unchanged (AC5 closed without code) |
| `docs/decisions/adr-0076-v3-architecture.md` §1/§3 | deliberately unchanged: Accepted ADR; results recorded in this slice |
| `v3/plugin/index.md`, `v3/plugin/skills/*/SKILL.md` | checked; only mention reviewer subagents, no stale claim |
| `docs/specs/133-v3-build-out/reviews/slice-03-*.md` | updated (review evidence: frame-critique, compliance, craft, reconciliation) |
| `docs/specs/README.md` | regenerated |

## Amendments

> Per [ADR-0010](../../decisions/adr-0010-amendment-scope-records-vs-live-prose.md): the original record above is preserved; dated entries below record later corrections.

- 2026-12-09 (owner-approved): The DoD tick "passes (includes the slice 01 size guard)" was not true when this slice closed — `v3/tests/test_size.py` was not yet in its base. Verified on the merged v3-poc tree at a4a0f23b: 159 tests OK, size guard included.
