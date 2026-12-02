---
slice: 125-01 -- trusted-h02-replay
pass: compliance
verdict: pass
reviewer: Opus 5.5 independent compliance reviewer (round 3)
reviewed_at: 2026-12-02T02:37:34Z
prompt_source: review.py implementation docs/specs/125-v3-poc/spec.md 125-01 <51 deliverables + plan.md + tasks.md>
---

VERDICT: pass (offline C1/C2 subset "125-01a" only)

REASONING:
All six round-2 compliance findings are fixed in commits 112645b1..HEAD.
- **Chrome temp files:** the rules for Chrome's per-user temp entries now apply only to processes running from the Chrome app bundle (`require-all` with a `process-path-regex`). New read and write probes against a decoy named like a Chrome entry are refused in all three suites in `isolation.json`, and the permissive control is allowed both probes.
- **Status text:** `tasks.md` and `plan.md` are current: 80 tests, round-3 re-review pending, C3 blocked on O1/O2.
- **Profile comment:** the `seatbelt_base.sb` comment no longer overclaims; it now names the redundant allows.
- **Fixture content check:** the fix-content markers now scan the fixture too, and a negative-control test proves it.
- **Machine paths:** the minimality receipt has no machine-specific temp path. The new `<tmp>` and `<tmp-parent>` placeholders are tested.

The new rework holds up. The host-only endpoints refuse requests that come from the candidate's page, and `/__scenario` is turned off for the grader. Oversized reports are rejected (413), malformed URL escapes return 400, and the server owns the timestamp. The shared 110 s time budget comes with two new calibration controls: `peeking-page` (exit 1, score 0.6) and `handshake-then-stall` (exit 1, score 0.0). All 20 calibration controls give the expected result, `summary.json` still has `model_call_made: false` and `problems: []`, and the slice stays IN_PROGRESS.

SPECIFIC ISSUES:
- `docs/specs/125-v3-poc/evidence/README.md:12-14` — The calibration summary still lists only the silent, forging and symlink controls. It doesn't mention the new `peeking-page` and `handshake-then-stall` controls, which are recorded in `calibration.json` and `tasks.md`. This is incomplete, not wrong. (Medium)
- `experiments/v3-poc/isolation.py:301-305` — `LEAKY_MUST_ALLOW` includes `read-chrome-named-user-temp` but not `write-chrome-named-user-temp`. The permissive control does allow the write in the recorded receipt, but the test doesn't require it, so the write probe's non-vacuity isn't enforced. (Medium)
- `experiments/v3-poc/fixture_src/host_server.mjs:33-38` — A request with no Origin and no `Sec-Fetch-Site` header gets through to the host-only endpoints. A real Chrome page always sends `Sec-Fetch-Site`, so this holds only for browser-originated requests. That assumption should be written down as a threat note. (Medium)

RECONCILIATION NOTES:
- Carry over the round-2 deviation-log items:
  - The `missing_runtime` receipt comes from a host-side pre-check and never reaches the sandbox.
  - The helper launches Chrome with `sandbox:false`, inheriting the worker profile, because nested `sandbox-exec` fails.
  - Calibration controls were added beyond the plan.
  - The known-good fix is operator-authored.
- Add to the deviation log:
  - The host-only endpoint gating and the `scenarioHttp` switch, which is operator-only.
  - The shared 110 s grader time budget and its two new controls.
  - The new `read_only` grant for operator tooling: it can be read but not executed.
  - The rule that a broad system directory is never granted as a runtime directory.
- Pre-C3 gaps stay as disclosed:
  - The preflight CLI profile still allows by default.
  - Chrome-to-LaunchServices side effects are unprobed.
  - Only the Chrome profile has an automated drop-one minimality proof.
  - The candidate-framing-`da.live` provenance limit is still open.
- C3 stays unbuilt and gated on O1/O2. The Definition of Ready and Definition of Done stay unticked, and 125-01 must not go to DONE.
