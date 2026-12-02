# 125-01a evidence (offline / fake-worker; not a model result)

Produced by `python3 experiments/v3-poc/run_h02_offline.py` (exit 0, ~5m51s), with deny-by-default
Seatbelt profiles for the worker and Chrome.
Receipts: `preflight.json`, `export.json`, `isolation.json`,
`isolation-minimality.json`, `worker.json`, `worker-modes.json`, `grade.json`,
`calibration.json`, `summary.json`. Executable identities and
hashes (node, Chrome, Copilot CLI version, servo, Docker image digest,
Seatbelt profile sha256) are in `preflight.json` / `isolation.json`.

Result: fake worker -> stub gate 0; real H02 grader exit 1, composite 0.4
(checks 1, 3, 4 fail). Calibration controls all match expected (known-good
1.0, known-bad 0.4, canary-broken exit 2, transform exit 2, mutants < 1.0,
1e8216e5 pin gives same results; silent/forging/symlink controls exit 1). Receipts contain no home paths or tokens.
