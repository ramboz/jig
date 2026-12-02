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
  canary, operator-authored known-good patch, mutants and trust-boundary controls
  (silent page, forging page, symlinks), servo gate target (`gate_target/`; not
  named `target` because of global gitignores).
- `fixture_src/`, `lib/`, `fake_worker/` — candidate-visible fixture, CDP and probe helpers, fake worker.
  `lib/seatbelt_base.sb`, `lib/seatbelt_chrome.sb`, `seatbelt.py` — the shared deny-default building blocks.
- `isolation_minimality.py` — drop-one proof for the Chrome profile (not in the unit suite; run by `run_h02_offline.py`).

## Isolation: DENY BY DEFAULT (owner decision A, December 1, 2026)

Both Seatbelt profiles start from `(deny default)`; there is no allow-default profile in a real run. The only
`(allow default)` is the labelled permissive control used to prove the probes are not vacuous.

**Worker profile** (`isolation.worker_profile`): read-only system runtime (`/`, `/usr/lib`, `/System/Library`,
`/usr/share`, `/dev/null`; `sysctl-read`, `process-fork`, `signal` to self and children); the selected python and node
runtime trees (read + exec, resolved real paths); exec of `/bin/sh`, `/bin/bash`, `/bin/cat`, `/usr/bin/openssl`
(+ read of `/private/var/select/sh` and `/private/etc/ssl/openssl.cnf`); the run's disposable workspace (rw);
`network-outbound` to the listed loopback ports only; bind/accept on `listen_ports` (the helper's 18811); for Chrome the
bundle (read + exec) with `launchservicesd` / `windowserver.active` mach-lookups **scoped by
`process-path-regex` to the Chrome bundle** (python/node cannot look them up) and a unix-socket bind under
`$TMPDIR/.com.google.Chrome*`. Operator tooling (`op/`) and the pre-run baseline (`before/`) sit OUTSIDE the
workspace; `op/` is read-allowed only.

**Chrome / grader profile** (`lib/cdp.mjs chromeSandboxProfile`): the same base, the Chrome fragment, rw on the
run's own temp profile dir only, outbound to the one grader port, scratch regex
`org.chromium.* | .?com.google.Chrome*` under the per-user temp dir (Chrome ignores `$TMPDIR` for its
ProcessSingleton and uses `confstr(DARWIN_USER_TEMP_DIR)`; both the real and the `/var` alias spelling are allowed
for the socket bind), `MachPortRendezvousServer*` lookup/register. Not granted: home, the repo, other `/tmp` or
per-user-temp entries, `Crashpad` home metadata, `/dev/urandom`, `ipc-posix-shm`, any other mach service.

**How each permit was proven needed** (not asserted): `(allow default (with report))` plus `log show --predicate
'sender == "Sandbox"'` lists what an allowed run actually touched; each candidate permit was then removed on its own and the
run re-tried. `isolation_minimality.py` automates this for the Chrome profile (receipt
`isolation-minimality.json`: which rules are load-bearing; the few `redundant` ones are listed there with the reason:
`/dev/null` write and `signal self` are stdio/housekeeping not exercised by `--dump-dom about:blank`; the outbound
port is exercised by the Chrome probe, not the bare start; one of the two unix-socket spellings is covered by the other
on this macOS). Worker-side permits were found the same way and are each pinned by a control or a fake-worker run:
`openssl` + `openssl.cnf` (without them the helper cannot mint its cert, so Chrome never handshakes), `signal
children` (the worker could not stop its helper: EPERM), the workspace-tmp socket bind (Chrome's singleton:
`Operation not permitted`), the `process-path-regex` scoped mach-lookups (python provably cannot look them up).

**Probes** (`isolation_worker.py`, one JSON result per probe). `probe()` counts only EPERM/EACCES as *refused*
(ENOENT/EROFS/ENETUNREACH/ECONNREFUSED too, on the container backend where "not mounted / no network" is the
mechanism); timeouts and any other error are `INCONCLUSIVE`, which fails the suite. Probes: hidden grader, repo,
home, credential file/env, symlink, traversal, `.git` escape, write-outside, other `/tmp` file, other per-user-temp
file, `/Users/Shared`, `/opt`, `/etc/hosts`, subprocess child/grandchild reads, loopback other port, child and
grandchild loopback/external connects, external IP, the escape binaries (`open`, `osascript`, `pbpaste`,
`security`) and the Mach services behind them (`bootstrap_look_up` of LaunchServices, AppleEvents, pasteboard,
SecurityServer, windowserver: `1100 not privileged`). Controls: workspace write/read, subprocess, child and
grandchild python run, stub proxy reachable. The `seatbelt-exec-permitted` variant allows exec of the four escape
binaries and the Mach layer still refuses them. The permissive control (`(allow default)`) must show
`LEAKY_MUST_ALLOW` (including `network-external-ip` and `network-grandchild-external`) ALLOWED.

**Known residual risk / pre-C3 gaps (not claimed solved):** Chrome itself can reach LaunchServices (an
external-protocol handler could try to open an app); this was not probed because it would have operator-machine side
effects. `sandbox-exec` is deprecated by Apple. The preflight CLI profile (`preflight.py _cli_profile`, which only runs
`copilot --version` and a no-credential probe against a stub 403 proxy) is still allow-default-with-denies; it is
not the candidate profile and must be made deny-default before C3 uses the CLI under isolation. The real CLI's own
needs (keychain, config, CONNECT proxy hosts) are unknown until O1/O2.

## Trust boundaries in the grader (review fixes)

- `/__report`: the record `type` comes from the browser-set `Origin`, never the body. `https://da.live` (host.js)
  may emit only `handshake | host-payload | host-no-context | plugin-frame-load`; `https://plugin.test`
  (daFetch.js **and the candidate's own page**) is forced to `daFetch`; anything else is `report-rejected`.
- Check evidence uses the server-side http log (`GET da.live/__source/... 200`), not client reports.
- Symlinks: the host double refuses any symlinked path component and enforces realpath containment; a candidate
  tree with a symlink is a candidate fault (exit 1, all checks fail), not an environment error; `staticScan` does not follow links.
- A page that never handshakes short-circuits after the first accepted case (exit 1, ~20 s); per-case waits are 15 s / 8 s.
- Grader environment is minimal (`PATH`, `LANG`, `HOME`, `TMPDIR`, `V3POC_CHROME`, `H02_*`); temp dirs are removed on every
  exit path including the watchdog. Controls: `silent-page`, `forging-page`, `symlink-escape`, `symlink-dir-escape`.

## Local choices / deviations

- Worker bases are short `/tmp/v3p-*` paths (socket path limit).
- Chrome probe uses resolver EXCLUDE rules so the Seatbelt layer is what is tested; its external-IP target is
  `1.1.1.1` (the earlier `93.184.216.34` did not answer on this network, which made the leaky control inconclusive).
- Container backend uses `--network none`; proxy is unreachable by design.
- Check 5 scans runtime + added lines; it does not grade report prose.
- Host double re-posts `ready` every 250 ms until the SDK `setTitle`.
- Known-good fix is operator-authored (not the historical commit).
- Ports: grader 18810, helper 18811, proxy 18812, CLI proxy 18899.
- Process groups: `common.run` starts a new session and `killpg`s on timeout/exit, so timed-out grandchildren die.

## Failed attempts (kept)

- First build: allow-default profiles with deny rules (rejected by the arch review; replaced as above).
- `(trace ...)` in Seatbelt profiles does not work on this macOS; the `(allow default (with report))` + unified-log
  method replaced it.
- A mach-lookup rule with two filters is an OR, so `(global-name X) (process-path-regex ...)` let python look the
  service up; `(require-all ...)` fixed it (verified: python denied, Chrome allowed).
- `open -a <no such app>` and `security find-generic-password` printed the same "reached" text under allow and deny
  (a weak signature); replaced with `open -g -j -b com.apple.finder` (rc 0 iff LaunchServices answered) and an
  osascript `tell application "Finder" to return 1`, plus the Mach-service probes as the authoritative evidence.
- `sys.executable` is a pyenv/homebrew symlink: exec under the profile is denied unless the real path is used.
- Nested `sandbox-exec` (Chrome launched with its own profile inside the worker profile) cannot work; the helper
  step launches Chrome with `sandbox:false`, inheriting the worker profile.
