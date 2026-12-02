---
slice: 125-01 -- trusted-h02-replay
pass: arch
verdict: needs-changes
reviewer: Opus 5.5 independent arch reviewer (round 5, pre-dispatch C3 boundary)
reviewed_at: 2026-12-02T20:44:15Z
prompt_source: review.py arch-review docs/specs/125-v3-poc/spec.md 125-01 <15 C3 deliverables> --richer-skill arch-review --non-interactive + pre-dispatch focus + diff 6c61cfee..10aa1563
substrate: non-interactive
---

VERDICT: needs-changes

REASONING:
Round 5. Round-4 blockers resolved: per-host method/path allowlist (ENDPOINT_RULES) with dummy-confinement preflight; exact/dated-suffix model match requiring the approved model with process-group kill on violation; grader freeze digested at launch and re-verified before grading (exit 2 env_error on drift). One new trusted-boundary hole: the allowlist and the model-identity check normalize the request path differently, so a sandboxed process holding the dummy token can send an uninspected model call. Small fix.
round: 5 · open: model-path-normalization-gap (c3_proxy.py), proxy-unmetered-direct-spend (c3_proxy.py), setsid-survivor-residual (c3_driver.py), per-chunk-scrub (c3_proxy.py), dual-profile-builders (seatbelt.py, lib/cdp.mjs), worker-drop-one-unautomated (isolation_minimality.py) · searched: c3_driver.py (full), c3_proxy.py (full), isolation.py:127-178, seatbelt_base.sb, grading.py:23-63, grader/h02_grader.mjs (port/integrity greps), c3_prompts/h02-current-jig.md (sha + greps), README.md:95-140, tasks.md:167-189, transport-finding.md (greps), preflight-only.json, reviews/slice-01-arch.md

SPECIFIC ISSUES:
- [blocker][impl] experiments/v3-poc/c3_proxy.py:57 vs :420 (model-path-normalization-gap) — endpoint_allowed strips ? and #, model check strips only ? then end-anchors; POST /responses#x passes allowlist, skips model identity (no refusal/log), forwarded with real credential. Fix: single normalization or refuse '#'; test.
- [nit][impl] experiments/v3-poc/c3_proxy.py:396-450 (proxy-unmetered-direct-spend) — no proxy-side model-request ceiling; direct proxy calls bypass --max-ai-credits until the 60-min kill. Add ceiling or disclose.
- [nit][impl] experiments/v3-poc/c3_driver.py:314-327 (setsid-survivor-residual) — disclosed README:113; fails safe (grader port 18810 vs helper 18811; integrity hash h02_grader.mjs:455-457 → exit 2).
- [nit][impl] experiments/v3-poc/c3_proxy.py:466-479 (per-chunk-scrub) — disclosed; CLI uses PAT directly, no session-exchange echo path.
- [nit][spec] experiments/v3-poc/c3_driver.py:735-790 — real model endpoint first exercised by --smoke; owner record allows one smoke; second smoke needs a decision.
- [nit][impl] seatbelt.py / lib/cdp.mjs (dual-profile-builders), isolation_minimality.py (worker-drop-one-unautomated) — carried over.
- [strength][impl] c3_proxy.py:47-64 — list-based allowlist, refuses .., //, %, \. Resolves proxy-unscoped-authority.
- [strength][impl] c3_proxy.py:73-94, c3_driver.py:478-491,551-563 — exact model + snapshot-declared set; violation kills group; run invalid. Resolves model-identity-check-weak.
- [strength][impl] c3_driver.py:296-311,576-584 — grader freeze + re-verify. Resolves grader-not-hash-bound.
- [strength][impl] c3_driver.py:52-58,737-750 — fixed constants, exact approval ref, pinned prompt sha, credential read only after ready.
- [strength][impl] c3_driver.py:358-383 — retained .git hooks/config inert; artifacts redacted after group gone.

RECONCILIATION NOTES:
Round-4 resolved: proxy-unscoped-authority, model-identity-check-weak, grader-not-hash-bound, prompt pin, .git hooks/config, chunked reader, refused-Auto-stops-run. Open/disclosed: setsid survivor (fail-safe), per-chunk scrub. Carried: dual-profile-builders, worker-drop-one-unautomated. Disclosed/proportionate: sandbox-exec deprecated, soft credit cap, candidate-writable usage.json, SecurityServer permit, first live session-token swap. Frozen prompt clean; personal config isolated.
