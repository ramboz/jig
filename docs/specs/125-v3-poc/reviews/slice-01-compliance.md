---
slice: 125-01 -- trusted-h02-replay
pass: compliance
verdict: needs-changes
reviewer: claude-opus-5.5 (independent read-only subagent)
reviewed_at: 2026-12-02T21:42:32Z
prompt_source: review.py implementation docs/specs/125-v3-poc/spec.md 125-01 <Q1-Q6 deliverables> + partial-125-01b scope note
---

Compliance pass, round 1, partial 125-01b (Q1–Q6 + preserved failed smoke; C3 and Q8 not run). Reviewed committed HEAD cf497bbc.

VERDICT: needs-changes

The Q1–Q6 deliverables are present and mostly meet their rows. test_q1_switch passed 6/6 and test_q3_cli_profile 5/5. test_q5_driver had 1 failure caused by a /tmp search that spans every run directory.

Findings:
- tasks.md:142: the Q5 row says the smoke has not run.
- tasks.md:99-107: the pre-C3 gap list is not updated for Q3/Q4/Q5/Q6, and the gaps that remain open are not named.
- tasks.md:152: C3 is described as blocked on O1/O2.
- tasks.md:50: test count "86 OK" is stale.
- README.md:85-87: says LaunchServices was not probed.
- docs/inbox.md:73: the round-6 escalation is still shown as open, though it was decided.
- c3_driver.py:579-581: `fallback_or_auto_observed: true` is set when the approved model is never requested, including when zero model requests happen. The smoke receipt therefore says a fallback was seen, contradicting the finding prose.
- test_q5_driver.py:473: the grading-wait test reads every /tmp/v3p-c3-* PID file; it must only read its own run's.

Reconciliation notes:
- Q6 was checked with a stand-in for the real CLI; the real-CLI header check is left for the trial.
- Q4 covers only an unregistered scheme.
- The dual profile builders and the missing worker drop-one test have no tracking entry.
- The committed calibration.json strips test_only_switches.
- The endpoint list stays provisional (tls-handshake retries; exp.* refused).
