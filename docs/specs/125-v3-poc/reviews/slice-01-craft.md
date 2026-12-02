---
slice: 125-01 -- trusted-h02-replay
pass: craft
verdict: needs-changes
reviewer: claude-opus-5.5 (independent read-only subagent)
reviewed_at: 2026-12-02T21:23:52Z
prompt_source: review.py pr-review docs/specs/125-v3-poc/spec.md 125-01 <Q1-Q6 deliverables> + partial-125-01b scope note
substrate: non-interactive
---

Craft pass, round 1, partial 125-01b (Q1–Q6 + preserved failed smoke; C3 not run). Reviewed committed HEAD cf497bbc.

VERDICT: needs-changes

Blockers:
1. c3_driver.py `real_run` / c3_proxy.py `GhAuthToken`: real runs use whatever account the environment makes active (including GH_TOKEN). Nothing requires an expected login or checks it before launch. This is the root cause of the used-up smoke.
2. tasks.md: the resume prose is stale. It cites "86 OK" and "23/23 controls" (now about 189 tests and 27 controls). The pre-C3 gap list still describes allow-default, LaunchServices unprobed, and CLI sandbox needs unknown. Closed carry-overs aren't marked. The "stop before O1/O2" line is stale.

Nits (logged for the deviation log):
- README: LaunchServices "not probed" and "23 controls" are stale.
- Q4 probe can't discriminate; its field name overclaims.
- The `ps` credential test is vacuous.
- smoke-finding: the cause is stated as fact; it omits the org-policy session.warning and the two tls-handshake-failed retries.
- Smoke receipt: carries the trial provenance string; grader not_run has no reason; there is no outcome field.
- CLI version and plugin 2.16.2 are recorded but not enforced.
- The trial exit code ignores the grader verdict.
- MODEL_REQUEST_CEILING is dead.
- Q3 network-probe blocked path is untested.
- No Q6-specific gate-off counter-control.

Strengths:
- Two-layer Q1 fence and Q2 popup refusal.
- Guard counter-tests across Q5.
- Grader hash freeze; grading happens only after the process group is confirmed gone.
- Q6 refuses at the sandbox layer (EPERM).
- The smoke evidence is honest: zero model calls, kept in the operator/prep bucket.
