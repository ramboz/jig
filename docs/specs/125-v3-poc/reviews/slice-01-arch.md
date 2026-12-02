---
slice: 125-01 -- trusted-h02-replay
pass: arch
verdict: needs-changes
reviewer: Opus 5.5 independent arch reviewer (round 4, pre-dispatch C3 boundary)
reviewed_at: 2026-12-02T20:26:58Z
prompt_source: review.py arch-review docs/specs/125-v3-poc/spec.md 125-01 <20 C3 deliverables> --richer-skill arch-review --non-interactive + pre-dispatch focus section
substrate: non-interactive
---

VERDICT: needs-changes

REASONING:
Round 4 pre-dispatch clearance of the C3 CLI driver + credential-injecting TLS proxy. Egress design sound (sandbox only reaches the proxy port, no DNS, CONNECT-443-only allowlist, CONNECT host drives leaf cert/upstream/Host; CA key in an ungranted operator dir; real credential in proxy memory only). Three gaps block the paid smoke/trial: (1) proxy grants the operator's full GitHub authority on any method/path the dummy token reaches; (2) model-identity check cannot detect a fallback away from claude-sonnet-5.5 (bidirectional prefix match; approved model never compared); (3) trial receipt does not bind the grader to launch-time hashes as the owner record requires.
round: 4 · open: proxy-unscoped-authority (c3_proxy.py), model-identity-check-weak (c3_proxy.py, c3_driver.py), grader-not-hash-bound (c3_driver.py, grading.py), dual-profile-builders (seatbelt.py, lib/cdp.mjs), worker-drop-one-unautomated (isolation_minimality.py) · searched: c3_driver.py (full), c3_proxy.py (full), isolation.py:1-200, seatbelt.py, seatbelt_base.sb, grading.py, c3_prompts/h02-current-jig.md, tasks.md:167-189, transport-finding.md, q4-launchservices.json, test_q5_driver.py (greps), reviews/slice-01-arch.md

SPECIFIC ISSUES:
- [blocker][impl] experiments/v3-poc/c3_proxy.py:349-386 (proxy-unscoped-authority) — real `gh auth token` swapped in for any method/path on api.github.com; no per-host method/path allowlist; dummy-token confinement (--secret-env-vars, CLI dirs, sandboxed shell) untested. Fix: per-host method+path allowlist (copilot_internal/*, observed /meta), refuse+log rest; preflight probe that the dummy is unreadable from a sandboxed shell/CLI dirs.
- [blocker][impl] experiments/v3-poc/c3_proxy.py:51-53, c3_driver.py:452-458 (model-identity-check-weak) — `same_model` bidirectional prefix match (claude-sonnet-5 ≈ claude-sonnet-5.5); post-run check never compares to APPROVED model. Fix: exact/dated-suffix match; require APPROVED model among requests; other requested models must be declared by the pinned jig profile; else run_validity invalid.
- [blocker][impl] experiments/v3-poc/c3_driver.py:470-477 / grading.py:23-81 (grader-not-hash-bound) — no launch-time digest of grader/, servo gate.py, gate_target, START_PLUGIN; no re-verify before grading. Fix: digest into operator_prep, re-verify, refuse on drift.
- [nit][impl] c3_driver.py:425-436, 240-257 — setsid descendants survive process-group kill; post-kill communicate() unbounded.
- [nit][impl] c3_driver.py:621-626 — --prompt-file not hash-pinned.
- [nit][impl] c3_driver.py:332-333 — retained repo keeps candidate .git hooks/config.
- [nit][impl] c3_proxy.py:408-417 — per-chunk scrubbing; served-model detection only first 3 chunks.
- [nit][impl] c3_proxy.py:342-349 — chunked-body reader spins on mid-chunk close.
- [nit][spec] c3_proxy.py:372-381 — refused Auto request doesn't stop the run.
- [nit][impl] seatbelt.py:51-77 / lib/cdp.mjs (dual-profile-builders) — carried over.
- [nit][impl] isolation_minimality.py (worker-drop-one-unautomated) — carried over; TLS permits now drop-one proven.
- [strength][impl] c3_proxy.py:301-306, 186-189 — CONNECT-only 443 allowlist; CONNECT host drives cert/upstream/Host.
- [strength][impl] c3_proxy.py:111-125 — only run-minted tokens forwarded; unknown → 401.
- [strength][impl] c3_driver.py:388-399, 611-618 — CA key operator-only; credential read only after ready+approval; no numeric overrides; env -i, temp HOME/COPILOT_HOME, plugin snapshot, no builtin MCPs.
- [strength][impl] c3_driver.py:470-478 — grade only after process group gone; usage labelled candidate-writable; receipt scrubbed.

RECONCILIATION NOTES:
Nits above to the deviation log. Disclosed/proportionate: deprecated sandbox-exec; soft credit cap; candidate-writable usage.json; SecurityServer permit; Chrome LaunchServices protocol handlers unprobed; v2/token swap first exercised by --smoke. Frozen prompt carries no hidden/evaluator material.
