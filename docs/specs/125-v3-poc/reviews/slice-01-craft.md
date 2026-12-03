---
slice: 125-01 -- trusted-h02-replay
pass: craft
verdict: pass
reviewer: claude-opus-5.5 (independent read-only subagent, rounds 5a-5c)
reviewed_at: 2026-12-03T00:04:51Z
prompt_source: coordinator focused delta prompts, 4c3dd0d9..57e84725 (partial 125-01b)
substrate: non-interactive
---

Round 5 (December 2, 2026): a combined compliance/craft/boundary delta review of partial 125-01b, `4c3dd0d9..57e84725`, with C3 still unrun. It covers proxy body diagnostics, bounded fail-closed framing, an inspection-only stdlib decoder that forwards the original bytes, O2 profile pinning (`c3_profile.py`: builtin skills disabled in the temp COPILOT_HOME; streaming ProfileWatch with an early kill; inventory) and the offline real-CLI probe.

- 5a (`3d6375b3`): needs-changes. Blockers: ProfileWatch could fail open on malformed events or a missing `enabled` key; tasks.md still read as a live smoke approval; the README did not call server-managed settings and instruction.update notices residual O2 exposure.
- 5b (`43967be0`): needs-changes. All of 5a was resolved. A new blocker: the agent check dropped the `ns:` namespace, so `org:architect` would pass, contradicting the README.
- 5c (`57e84725`): pass. The namespace must equal the snapshot manifest name, and an unreadable name fails closed. The README matches the code.

Residual (disclosed, not blockers):
- An agent event with neither a namespace nor a path is matched by name + `source: plugin` only (not the real stream's shape, which is `jig:<name>`).
- The trusted namespace is the first readable manifest name among three snapshot locations.
- The head-too-large test does not assert the error class.
- Chunk-size `int()` parsing is laxer than RFC 9112 (re-framed upstream, so no smuggling).
- The decoder and framing fix are proven by synthetic tests only. The offline real-CLI probe stops at `/meta` parsing and never reaches `/v1/messages`, so the `requested_model: null` cause is UNCONFIRMED.

Tests: test_q5_driver.py 142 OK (522 s, implementer, at 57e84725); `--preflight-only` ready, exit 0. Reviewers worked source-only and did not run the suite.
