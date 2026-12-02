---
slice: 125-01 -- trusted-h02-replay
pass: arch
verdict: fail
reviewer: claude-opus-5.5 (independent read-only subagent, round 6)
reviewed_at: 2026-12-02T20:54:34Z
prompt_source: review.py arch-review docs/specs/125-v3-poc/spec.md 125-01 ... --richer-skill arch-review + pre-dispatch focus (diff 10aa1563..bd329b67)
substrate: non-interactive
---

VERDICT: fail

REASONING:
Round 6. The round-5 blocker `model-path-normalization-gap` is resolved: `#` is refused outright (c3_proxy.py:57), and one normalized path now drives the allowlist, model check and token-path check (:413, :426, :467). At HEAD bd329b67 the rest of the boundary holds. The real credential lives only in proxy memory, and the candidate gets dummy PAT and session tokens. Egress is CONNECT-only on port 443 to allowlisted hosts, and the upstream is pinned to the CONNECT host. All allowlisted POSTs are model-checked. The CA key is outside every profile grant. Constants can't be overridden, and grading happens only after the group is gone and the grader freeze is re-verified. The new problem is the fix for proxy-unmetered-direct-spend. It adds a 400-request trial ceiling that kills the process group, which is a run-ending limit the owner record does not contain, on a trial that cannot be rerun. That choice needs the owner.
round: 6 · open: ceiling-unapproved-trial-limit (c3_driver.py), ceiling-run-unmarked (c3_driver.py), forwarded-count-unmetered-when-uncapped (c3_proxy.py), setsid-survivor-residual (c3_driver.py), per-chunk-scrub (c3_proxy.py), dual-profile-builders (seatbelt.py, lib/cdp.mjs), worker-drop-one-unautomated (isolation_minimality.py), smoke-single-attempt (c3_driver.py) · searched: diff 10aa1563..bd329b67, c3_proxy.py (full), c3_driver.py:1-640, isolation.py SHELL_EXEC, transport-finding.md (keychain greps), tasks.md:160-190, dry-run.json, reviews/slice-01-arch.md

SPECIFIC ISSUES:
- [blocker][spec] experiments/v3-poc/c3_driver.py:54,786 / tasks.md:167-189 (ceiling-unapproved-trial-limit) — ESCALATE: the owner approved a 60-minute hard kill plus a soft `--max-ai-credits 1500`, and "No rerun". The driver now also SIGKILLs the trial after 400 forwarded model requests (c3_proxy.py:449-462 → c3_driver.py:487-494). That cap is labelled "NOT an owner-approved spend policy" and could end the only paid trial before the approved limits are reached. (options: A — the owner approves 400 (or another number) as part of the trial config and it is added to the O1/O2 record; B — the ceiling becomes log-only for `--trial` (record and flag, no kill) and stays enforcing for `--smoke`; C — remove the ceiling and rely on the 60-minute kill and the soft credit cap, with the direct-spend residual disclosed.)
- [nit][impl] experiments/v3-poc/c3_driver.py:563-590 (ceiling-run-unmarked) — a run killed by the ceiling is graded with no `run_validity` mark and no label suffix. The truncation shows only in `candidate.interventions`. Add a "[TRUNCATED: operator ceiling]" label or a validity flag.
- [nit][impl] experiments/v3-poc/c3_proxy.py:449-452,515-516 (forwarded-count-unmetered-when-uncapped) — `_forwarded_models` only increments when a ceiling is set, so `forwarded_model_requests` reports 0 for uncapped runs. Count always and cap separately.
- [nit][impl] experiments/v3-poc/c3_driver.py:314-327 (setsid-survivor-residual) — carried. Disclosed, and fails safe.
- [nit][impl] experiments/v3-poc/c3_proxy.py:486-496 (per-chunk-scrub) — carried and disclosed. Response headers are also not scrubbed. Low risk, since no known path echoes a token in a header.
- [nit][spec] experiments/v3-poc/c3_driver.py:735-790 (smoke-single-attempt) — carried. The owner record allows one smoke, so a second smoke needs a decision.
- [nit][impl] seatbelt.py / lib/cdp.mjs (dual-profile-builders), isolation_minimality.py (worker-drop-one-unautomated) — carried.
- [strength][impl] experiments/v3-poc/c3_proxy.py:56-60,411-427 — fragment refusal plus one normalized path. Tests cover `#`, `?` and the guard-removed counterfactual (test_q5_driver.py:900-935). Resolves model-path-normalization-gap.
- [strength][impl] experiments/v3-poc/c3_proxy.py:449-462 — the ceiling counts under a lock, refuses the request before the upstream call, and is kept separate from identity violations (`fallback_or_auto_observed` stays false). The mechanism is sound; only its trial-time enforcement needs owner sign-off.
- [strength][impl] experiments/v3-poc/c3_proxy.py:322-331,48-53 — CONNECT-only on port 443, the upstream is bound to the CONNECT host (`RealUpstream` sets the Host header), there are no bare POST paths outside MODEL_PATH, and api.github.com is GET-only.
- [strength][impl] experiments/v3-poc/c3_driver.py:477-481,573-590 — the CA key sits outside every profile grant; grading is gated on the group being gone and on the freeze re-check; artifacts are redacted.

RECONCILIATION NOTES:
Resolved this round: model-path-normalization-gap (fixed and tested). proxy-unmetered-direct-spend is replaced by the new ceiling, which has its own escalation. New nits: ceiling-run-unmarked, forwarded-count-unmetered-when-uncapped. Still open and disclosed: setsid-survivor-residual, per-chunk-scrub (header scrub noted), smoke-single-attempt. Still carried: dual-profile-builders, worker-drop-one-unautomated. Proportionate and disclosed POC limits: deprecated sandbox-exec, soft credit cap, candidate-writable usage.json, the SecurityServer mach permit (no exec of security, gh, ps or sysctl, and no keychain file reads), and the first live session-token swap at smoke. The frozen prompt was not re-examined this round; round 5 found it clean. Personal-config isolation is confirmed: `env -i` env, temp COPILOT_HOME, plugin-dir-only read-only snapshot, `--disable-builtin-mcps`. Once the escalation is decided, nothing else here stands in the way of the smoke and trial.
