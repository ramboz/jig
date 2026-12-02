# v3-poc offline H02 harness (slice 125-01a, C1/C2)

Everything here is **offline / fake-worker**. No model call, no real DA call,
no installs. Scores are real grader scores on fake-worker output only.

## Commands (repo root)

| Step | Command |
|---|---|
| P1 preflight receipt | `python3 experiments/v3-poc/preflight.py` |
| P2 export + fixture + leak check | `python3 experiments/v3-poc/export_h02.py` |
| P3 isolation probes (Seatbelt + container) | `python3 experiments/v3-poc/isolation.py` |
| P4 fake worker + stub gate | `python3 experiments/v3-poc/runner.py` |
| P5/P6 grader calibration controls | `python3 experiments/v3-poc/calibrate.py` |
| P7 end-to-end (writes receipts to `docs/specs/125-v3-poc/evidence/`) | `python3 experiments/v3-poc/run_h02_offline.py` |
| Whole suite (~10 min) | `python3 -m unittest discover -s experiments/v3-poc -p 'test_*.py' -v` |

Pinned inputs come from an operator cache via `fetch_inputs.py` into the
git-ignored `.cache/`.

## Layout

- `grader/` — grader-only (denied to the candidate): real-Chrome grader,
  canary, operator-authored known-good patch, mutants, servo gate target
  (`gate_target/`; not named `target` because of global gitignores).
- `fixture_src/`, `lib/`, `fake_worker/` — candidate-visible fixture, CDP and probe helpers, fake worker.

## Local choices / deviations

- Seatbelt profile is allow-default + denies + workspace-only writes, not deny-default.
- Worker bases are short `/tmp/v3p-*` paths (socket path limit); Chrome scratch regex allow.
- Chrome probe uses resolver EXCLUDE rules so the Seatbelt layer is what is tested.
- Container backend uses `--network none`; proxy is unreachable by design.
- Check 5 scans runtime + added lines; it does not grade report prose.
- Host double re-posts `ready` every 250 ms until the SDK `setTitle`.
- Known-good fix is operator-authored (not the historical commit).
- Ports: grader 18810, helper 18811, proxy 18812, CLI proxy 18899.
