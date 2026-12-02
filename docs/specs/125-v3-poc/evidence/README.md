# 125-01a evidence (offline / fake-worker; not a model result)

Produced by `python3 experiments/v3-poc/run_h02_offline.py` (exit 0, ~4m15s).
Receipts: `preflight.json`, `export.json`, `isolation.json`, `worker.json`,
`grade.json`, `calibration.json`, `summary.json`. Executable identities and
hashes (node, Chrome, Copilot CLI version, servo, Docker image digest,
Seatbelt profile sha256) are in `preflight.json` / `isolation.json`.

Result: fake worker -> stub gate 0; real H02 grader exit 1, composite 0.4
(checks 1, 3, 4 fail). Calibration controls all match expected (known-good
1.0, known-bad 0.4, canary-broken exit 2, transform exit 2, mutants < 1.0,
1e8216e5 pin gives same results). Receipts contain no home paths or tokens.
