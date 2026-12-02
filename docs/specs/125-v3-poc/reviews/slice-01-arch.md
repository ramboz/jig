---
slice: 125-01 -- trusted-h02-replay
pass: arch
verdict: pass
reviewer: claude-opus-5.5 (independent read-only subagent)
reviewed_at: 2026-12-02T21:55:03Z
prompt_source: review.py arch-review docs/specs/125-v3-poc/spec.md 125-01 <Q1-Q6 deliverables> + partial-125-01b round-2 scope note
substrate: non-interactive
---

VERDICT: pass

Arch round 8 confirms the credential-identity boundary added in d32b9420, after the round-7 pass. Check order: required --expected-login (exit 2 before the credential source is touched), then preflight ready, then `gh auth token --user` with the env tokens stripped from that subprocess only, then GET api.github.com/user. A mismatch, error, non-200, non-JSON response or missing login blocks with exit 3, and run_trial is never called. The token lives only in the proxy's CredentialSource. The candidate env is an allowlist with a dummy token. Logs and receipts carry logins only. 7 offline identity tests passed, including counter-tests that remove the guard.

Round-7 findings: stale-blocked-by, unconditional-provenance and dead-ceiling-constant are resolved. These are still open, carried and disclosed: setsid-survivor-residual, per-chunk-scrub, smoke-single-attempt (now gated on the owner approving a replacement smoke), dual-profile-builders, worker-drop-one-unautomated.

round: 8 · open: setsid-survivor-residual (c3_driver.py), per-chunk-scrub (c3_proxy.py), smoke-single-attempt (c3_driver.py), dual-profile-builders (seatbelt.py, lib/cdp.mjs), worker-drop-one-unautomated (isolation_minimality.py), identity-block-no-receipt (README.md), stale-seatbelt-rework-line (slice-01-trusted-h02-replay.md) · searched: diff cf497bbc..HEAD, c3_driver.py:160-175,500-590,776-876, c3_proxy.py:130-160,231-267, test_q5_driver.py:627-705, README.md, tasks.md, inbox.md, smoke-finding.md, slice-01-trusted-h02-replay.md:1-20, reviews/slice-01-arch.md

SPECIFIC ISSUES:
- [nit] README credential-identity paragraph says the receipt records credential_identity when the check blocks, but a blocked check writes no receipt; the logins go to stdout only (identity-block-no-receipt).
- [nit] slice-01:14-17 still says the Dec 1 Seatbelt "rework and arch re-review pending", but the rework landed and the review passed (stale-seatbelt-rework-line).
- [nit] The carried POC residuals above are disclosed and fail safe.
- [strength] The identity check is a pure function with the upstream injected, and it is checked before launch. The upstream that verified the token is the same one used for the trial.
- [strength] The env scrub applies only to the gh subprocess; there is no gh auth switch.
- [strength] "No model request" and "approved model not among requests" are now kept separate from fallback/Auto.

There is no architecture reason to hold back an owner-selected-login replacement smoke once the owner authorizes it. C3 and Q8 were not judged because neither has run.
