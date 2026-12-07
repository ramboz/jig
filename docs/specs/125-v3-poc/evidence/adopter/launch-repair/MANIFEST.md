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

## v2: git metadata, native tools, requalification, green baseline
- Receipts: `git-metadata.json`, `qualify-v2-armA.json`, `qualify-v2-armB.json`, `baseline-v2-armA.json`, `baseline-v2-armB.json`, `baseline-v2-arm*-npm_*.log`. Scripts: `adopter_git_metadata.py`, `adopter_launch_qualify_v2.py`, `adopter_baseline_v2.py`. v1 files are kept.
- All `.log` receipts named earlier are now tracked (`git add -f`, the operator's global ignore hides them).
- Common input including `.git`: `0b051e22d4500d0041c43fe03e19a56e716a362cd90a58243eab88b6a6efef0a`, equal in both arms.
- Observed: both arms qualify ok; `npm test` 2561 passed, 5 skipped and `npm run lint` exit 0, twice each, in the no-network sandbox. Pinned source unchanged.
- `?? skills` in `git status` is the launch overlay link.
- Network: `network_rules` is empty in both qualification receipts, so the sandbox has no port allowance at all. The legacy helper port is not granted. `c3_driver` gained `helper_port=False` for adopter launches; defaults are unchanged.
- Git is the Command Line Tools binary, exec-allowed with its git-core dir. `mkfifo` is exec-allowed. Nothing else was widened.
- UNKNOWN: hook and agent dispatch, helper use by a candidate, credential absence beyond supplied env keys, hosted preparation usage. The 36 `test_q5_driver` errors (missing cached H02 input in this worktree) are identical with and without this change. R4 review is not claimed.

## Rotated continuation checks

- `continuation-preservation-check.json`: all three archived members match the original `60d4be4a` Git blobs byte-for-byte. All 23 inherited adopter `.json` and `.py` receipts remain exact Git-blob matches to `ea4fa8b8`. The inherited launch module, driver and launch tests are also unchanged.
- `continuation-targeted-tests.json`: 42 real launch/default tests passed with the existing frozen A snapshot selected. No test was skipped. Both full profile digests matched their frozen values before and after.
- `r3-existing-proxy-tests.json`: four existing offline request-counter controls passed. These use fake credentials and local callback responses.
- `r3-request-100-101.json`: exact probe source, its SHA-256 and raw output. Response 100 stayed outstanding while request 101 was refused. Exactly 100 requests reached the inert callback.
- `r3-control-qualification.json`: current inspected-path findings and their limits. The strict 150-native-credit bound is UNKNOWN and blocks paid execution. The actual paid adopter bridge and its 1800-second stop are NOT RUN. The earlier `../control-contract-audit.json` is preserved, not promoted to current enforcement evidence.

No candidate or judge ran. Workflow exposure is not observed/not run in each
arm; no neither/A-only/B-only/both category is assigned. Native candidate and
judge usage is null, as is hosted preparation/review usage. These checks do
not complete the comparison or any 125-03 criterion.

**Review limits.** The executed v2 qualifier's printed `ok` is not a complete
gate: it omits some recorded outcomes, including inventory verification.
Read the individual helper, inventory and denial-control fields in both
receipts. Keep that executed script unchanged. The Git home-read unit
control accepts any command failure, so it alone does not establish a
filesystem-read denial. Neither it nor the environment-key inventory is
proof of credential absence. The fresh reviews did not read the
Scout-excluded base Seatbelt fragment or raw `.log` text; they inspected
composition and receipts, and independently verified archive bytes.

## Lossless archive of three raw logs
`baseline-armA-npm_test_1.log`, `baseline-armA-npm_test_2.log` and `control-unsandboxed-armA-npm_test.log` have trailing blank lines, which `git diff --check` rejects. They are stored byte-for-byte in `whitespace-raw-logs.tar`. `whitespace-raw-logs.map.json` has each original path, member, byte count and SHA-256, and the archive hash. Extracted bytes matched the originals before the text copies were removed. The v2 logs and every JSON receipt are unchanged.
