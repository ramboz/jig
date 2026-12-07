# Adopter launch repair receipts (December 7, 2026)

Offline only. No model call, no credential lookup, no provider request. Hosted preparation usage is unknown (null). Observed, not proven.
These are diagnostic receipts. Independent review of the code is R4, not claimed here. The earlier STOP receipts in `../` are untouched.

## What changed
- `experiments/v3-poc/adopter_launch.py` (new) and `test_adopter_launch.py` (new, 12 tests).
- `c3_driver.py`: optional `extra_path`, `extra_read_allow`, `extra_exec`. Defaults unchanged.
- Launch-owned overlay, same in both arms: `COPILOT_HOME/installed-plugins/_direct/jig` and `repo/skills`, both symlinks to the frozen snapshot. Seatbelt rules stop the candidate from unlinking, renaming or repointing them.

## Files
- `qualify-armA.json`, `qualify-armB.json`: R1 qualification receipts. Commands, profile digests, role paths before and after, controls.
- `baseline-armA.json` plus `baseline-armA-npm_*.log`: R2 receipts. Export trees are identical in both arms, so the baseline ran once.
- `control-unsandboxed-armA-npm_test.log`: same tests, no sandbox.
- `superseded/`: failed attempts, kept.
- `adopter_launch_qualify.py`, `adopter_baseline.py`: the scripts that ran.

## Observed
- Both arms, in the sandbox: literal helper routes and the locator exit 0. Nine negative controls denied. Snapshot and role paths unchanged.
- `npm run lint` exit 0. `npm test` exit 1: 6 of 2566 fail in the sandbox and 2 fail with no sandbox (no `.git` in the export).

## UNKNOWN
- Hook and agent dispatch. Whether a candidate uses the helpers. Credential absence beyond the supplied env keys.
