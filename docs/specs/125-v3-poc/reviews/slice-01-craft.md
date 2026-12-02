---
slice: 125-01 -- trusted-h02-replay
pass: craft
verdict: needs-changes
reviewer: Opus 5.5 independent craft reviewer (read-only subagent)
reviewed_at: 2026-12-02T00:24:37Z
prompt_source: review.py pr-review --richer-skill pr-review
substrate: non-interactive
---

VERDICT: needs-changes

REASONING:
The offline harness is well-built, with real non-vacuity controls and trusted-capture-only worker scoring. The H02 grader has two candidate-influenceable paths: unauthenticated "host-side" handshake/source-read reports via `/__report`, and a silent never-handshaking page that overruns the grader budget and scores `2` instead of `1`. The host double also follows candidate symlinks out of the tree. None show in current receipts (fake worker + operator controls); all go live once C3 sends real model output through the grader.

SPECIFIC ISSUES:
- [blocker][impl] experiments/v3-poc/fixture_src/host_server.mjs:85-89, h02_grader.mjs:211,229,311,324,350 — handshake, `host-payload` and `daFetch` records all come from `POST https://da.live/__report`: no origin check, `access-control-allow-origin: *`, `text/plain` body (no preflight), record built as `{type:'report', ...JSON.parse(body)}` so a posted `type` overrides. Candidate JS on `plugin.test` can forge the completed-handshake precondition (check1, check2 rejections, check4) and check1's source read. Endpoint is named in candidate-visible `fixture/daFetch.js`. Fix: accept `handshake`/`host-payload` only from `Origin: https://da.live`, never let the body override `type`, evidence check1's source read from the server-side `/__source/…` HTTP log.
- [blocker][impl] experiments/v3-poc/grader/h02_grader.mjs:73,194,220,303 — worst-case budget for a never-alerting/never-mounting candidate (syntax error in `index.js`, hung bootstrap) is ~15s canary + 4×20s + 8×12s ≈ 191s, beyond Chrome `killAfterMs: 165000` and the 170s watchdog, so the run ends `finish(2)`. P5 requires a never-handshaking page score `1`; `import-rewritten-unreachable` passes only because the start tree alerts quickly. Fix: short-circuit once a case shows no handshake, or fit timeouts to the budget; add a silent/never-handshakes control that must score `1`.
- [blocker][impl] experiments/v3-poc/fixture_src/host_server.mjs:132-137 — lexical `path.resolve` containment while `statSync`/`readFileSync` follow symlinks; candidate symlink (e.g. `-> ~/.ssh/…`) is served by the unsandboxed host double, bypassing Chrome's Seatbelt home-deny (worker can create links; `runner.py:110` copies `symlinks=True`). Also forces `2` (served vs `symlink:` digest mismatch; `staticScan` `:401-402` EISDIR on dir links). Fix: realpath vs realpath(root), refuse symlinks, score symlinks as candidate fault `1`.
- [nit][impl] experiments/v3-poc/run_h02_offline.py:108 — only `exit == 2` is a problem; a gate timeout (`exit None`) writes a score-less grade.json and exits 0.
- [nit][impl] experiments/v3-poc/common.py:108-121, runner.py:81, grading.py:45 — timeout kills only the direct child; serve.mjs:18811 / grader node / Chrome:18810 orphaned, next run hits a busy fixed port. Use `start_new_session=True` + process-group kill.
- [nit][impl] experiments/v3-poc/grader/h02_grader.mjs:178 — `certDir` (throwaway private key) never removed; watchdog `finish(2)` skips `browser.close()`, leaking `h02-cdp-*`.
- [nit][impl] experiments/v3-poc/isolation_worker.py:21-26, test_p3_isolation.py:72 — any exception incl. timeout counts as "refused"; leaky control doesn't assert `network-external-ip`/`network-grandchild-external`, so offline hosts can't fail those. Accept only EPERM-class or add to `must`.
- [nit][impl] docs/specs/125-v3-poc/evidence/isolation.json:51ff — details truncated to 80 chars before `sanitize()`, leaking a `/private/var/folders/…` per-user prefix; `test_receipts_have_no_home_paths` checks only `Path.home()`.
- [nit][impl] experiments/v3-poc/preflight.py:120 — CLI timeout leaves the no-credential probe `ok`; `model_call_made: False` hard-coded, not observed.
- [nit][impl] experiments/v3-poc/test_p4_worker.py:63 — missing-runtime accepts `worker_error`, indistinguishable from a crash.
- [nit][impl] experiments/v3-poc/isolation.py:230-232 — `StubProxy` fixed-port bind before `try`; busy port raises a traceback instead of a `blocked` receipt.
- [strength][impl] experiments/v3-poc/runner.py:100-107 — score only from trusted stub gate over capture digests; forge test would fail without the guard.
- [strength][impl] experiments/v3-poc/test_p3_isolation.py:19-74, test_p6_calibration.py:34-44 — real non-vacuity controls (guard-free profile must show ALLOWED, stale-mutant apply must raise, unsandboxed Chrome reachability).
- [strength][impl] experiments/v3-poc/grader/h02_grader.mjs:369-378 — served-bytes + candidate-tree integrity turns grader-side transforms into `2`, calibrated by the transform-test control.

RECONCILIATION NOTES:
Nits for the deviation record: gate-timeout pipeline exit, process-group cleanup, cert/work-dir leaks on watchdog, exception-as-refusal, truncated temp-path leak, preflight timeout status, missing-runtime receipt, unguarded StubProxy bind. Strengths: trusted-capture-only score, leaky-profile non-vacuity, transform control, dual-pin sensitivity. All three blockers are on the candidate→grader trust boundary and must close before C3.
