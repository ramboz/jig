# 125-01a evidence (offline / fake-worker; not a model result)

Produced by `python3 experiments/v3-poc/run_h02_offline.py` (exit 0, ~9m14s), with deny-by-default
Seatbelt profiles for the worker and Chrome.
Receipts: `preflight.json`, `export.json`, `isolation.json`,
`isolation-minimality.json`, `worker.json`, `worker-modes.json`, `grade.json`,
`calibration.json`, `summary.json`. Executable identities and
hashes (node, Chrome, Copilot CLI version, servo, Docker image digest,
Seatbelt profile sha256) are in `preflight.json` / `isolation.json`.

Result: fake worker -> stub gate 0; real H02 grader exit 1, composite 0.4
(checks 1, 3, 4 fail). Calibration controls all match expected (known-good
1.0, known-bad 0.4, canary-broken exit 2, transform exit 2, mutants < 1.0,
1e8216e5 pin gives same results; silent/forging/symlink controls exit 1, 0.0).

Trust-boundary controls (23 control runs in all): `peeking-page` exit 1, 0.6 (check2, check5: host-only endpoints refused
and flagged); `self-framing-oracle` exit 1, 0.6 (check2, check5: the host-page framing refused with 403 + CSP
`frame-ancestors 'none'` + `X-Frame-Options: DENY` and logged as `host-frame`; the oracle learns nothing);
`handshake-then-stall` exit 1, 0.0 (time-budget candidate fault after a healthy canary, ~110 s, never exit 2).
Test-only counter-controls with the gate disabled show the controls can discriminate: `peeking-page+gate-off` and
`self-framing-oracle+framing-off` both score 1.0 / exit 0. Known-good wall time and headroom against the 110 s grader budget are recorded per run in
`calibration.json` (`known-good.seconds` / `budget_headroom_ms`); this is gate wall time, so the real headroom is somewhat larger.

Threat note: the host-only and framing gates assume the browser sets `Origin`/`Sec-Fetch-*`; a non-browser client could
omit them, but none can reach the host server while grading (the worker's only outbound grant is its own helper port and
it has exited before the grade). See `experiments/v3-poc/README.md`; re-verify for C3. Receipts contain no home paths or tokens.
