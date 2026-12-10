---
slice: 133-03 — Skip subagent stops
pass: craft
verdict: pass
reviewer: claude-opus-5.5 reviewer subagent
reviewed_at: 2026-12-10T02:23:56Z
prompt_source: review.py pr-review
substrate: not-shown
applied_skill: none
---

VERDICT: pass

REASONING: Two-line guard at the top of stop(), before check and the block counter; both new tests fail if it is removed and each keeps a main-agent control. No blockers.

SPECIFIC ISSUES:
- [nit][impl] v3/tests/test_hooks.py:214 — main-agent assertion should name the reason code.
- [nit][impl] v3/plugin/jig/hook.py:212 — inline comment makes the line ~130 chars; move it to its own line.
- [nit][impl] v3/plugin/jig/hook.py:212 — note that snake_case agent_id (SubagentStart/Stop) is deliberately not matched.
- [strength][impl] v3/plugin/jig/hook.py:212 — skip precedes _counter/_record_blocks so a subagent stop cannot disturb the main agent's block count.
- [strength][impl] v3/tests/test_hooks.py:196-216 — recorded payload shape, per-field subtests, main-agent controls.

RECONCILIATION NOTES: kernel growth 2 lines; AC5 closed without code; a subagent stop skips SECRET_COMMITTED too (deliberate; main stop and CI catch it); only four subagent types probed.
