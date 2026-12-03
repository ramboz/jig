---
slice: 125-01 -- trusted-h02-replay
pass: craft
verdict: pass
reviewer: claude-opus-5.5 (independent read-only subagent, rounds 6a-6b; earlier rounds preserved below)
reviewed_at: 2026-12-03T00:36:17Z
prompt_source: coordinator focused delta prompts, a14f2ed9..a9fb2c86 (partial 125-01b)
substrate: non-interactive
---

Round 6 (December 3, 2026), partial 125-01b, C3 still unrun. Two independent read-only Opus passes:
- **6a, `a14f2ed9..70bc8273`: pass, no blockers.** Covers the closed served-ID alias table (claude-sonnet-5.5↔claude-sonnet-5-5 and claude-opus-5.5↔claude-opus-5-5 only; recorded as `served_id_equivalence_applied`) and the pre-launch skill inventory (`skills_verified_via`), which applies when `session.skills_loaded` is absent. Every path traced fails closed, and a clean inventory cannot hide a stream violation. Its nits are fixed in `a9fb2c86`: inventory/stream parity (`source == "plugin"`), the `served_model_unobserved` count with all-unobserved invalid, the README residual for writable project-level skill dirs, failure-path tests, and masked inventory paths.
- **6b, `a9fb2c86`: pass, no blockers.** All five fixes verified, and no fail-open path. Remaining nits:
  - `same_model` also accepts `requested-YYYYMMDD`. This rule predates round 6 (`10aa1563`, reviewed) and is narrow.
  - The all-unobserved check runs only in smoke and trial modes.
  - Two partial-unobserved coverage gaps; the code is correct.
Tests: the implementer ran the full `test_q5_driver` (158 OK). The coordinator ran the focused ServedId/ServedUnobserved/SkillInventory/ProfileWatch/ProfilePin subset (35 OK).
Residual: the inventory is point-in-time. A candidate writing to `COPILOT_HOME`, or to project-level skill dirs mid-run, goes uncaught when the stream event is absent. The README discloses this.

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
