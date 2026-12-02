---
slice: 125-01 -- trusted-h02-replay
pass: arch
verdict: fail
reviewer: Opus 5.5 independent arch reviewer (read-only subagent)
reviewed_at: 2026-12-02T00:23:58Z
prompt_source: review.py arch-review --richer-skill arch-review
substrate: non-interactive
---

VERDICT: fail

REASONING:
125-01a is architecturally well-shaped: one backend-neutral probe suite, trusted capture/gate-only scoring, a pipe-only fixed-port Chrome driver, and a fake-worker/grader/calibration layer independent of the C3 backend choice. Two boundary gaps remain. (1) Both Seatbelt profiles are `(allow default)` + a deny-list, not the deny-default allowlist the plan promises — a real posture downgrade the C3/O1 owner decision rests on, so it is escalated. (2) The trusted grader server follows candidate-controlled symlinks, breaking the plan's "candidate JS cannot read hidden grader files" claim — an implementer-fixable boundary bug.

SPECIFIC ISSUES:
- [blocker][spec] experiments/v3-poc/isolation.py:111 and experiments/v3-poc/lib/cdp.mjs:17 vs docs/specs/125-v3-poc/plan.md:51-55 — ESCALATE: plan says "allowlist profile… denies by default and allows only system runtime paths, the node runtime (read-only), and the run's workspace"; both built profiles are `(allow default)` then deny home + named paths. Consequences: non-home reads stay open (`/Users/Shared`, `/Volumes`, `/opt`, other `/tmp/v3p-*` run dirs); all IPC/mach-lookup and process-exec stay allowed, including LaunchServices (`open`), AppleEvents (`osascript`), pasteboard and Keychain mach services (the plan's round-4 CLI profile denied Keychain services); in cdp.mjs Chrome may write anywhere outside home, not only "Chrome's temporary profile" (plan "C1/C2 grading stays on Seatbelt"); no probe covers LaunchServices/AppleEvents escapes, so "each denial is proved by a probe" does not hold for these classes. Irrelevant for the fake worker, material for C3's real-model candidate. (options: A) rebuild both profiles as deny-default allowlists, possibly real effort to make Chrome/python start; B) amend plan.md to record allow-default+deny-list as the 01a posture, add escape probes (`open -a`, `osascript`, `pbpaste`, `security find-generic-password`) plus mach-lookup denies, and carry deny-default into the O1 decision)
- [blocker][impl] experiments/v3-poc/fixture_src/host_server.mjs:132-137 — root containment uses lexical `path.resolve` but `statSync`/`readFileSync` follow symlinks; the graded tree is copied with `symlinks=True` (runner.py:28,110); the host server runs outside the sandbox as the trusted grader. A candidate repo symlink (`x -> …/grader/h02_grader.mjs`, or a home credential file) is served to candidate JS at `https://plugin.test/x`, which can post it back via `/__report` into the grader report. Directly breaks plan.md "Hidden grader files sit outside the profile, so candidate JavaScript running in the grader cannot read them"; the Chrome profile's `denyPaths` does not help because the unsandboxed server does the read. Fix: realpath the target and check it against realpath(root), or refuse symlinks in the capture; add a probe planting a symlink to a grader file and expecting 403/404.
- [nit][impl] experiments/v3-poc/grading.py:37 — `{**os.environ, …}` passes the operator's whole environment to gate.py → grader → Chrome (spawn inherits env). Harmless in 01a (no credential), but in C3 the operator shell may hold `GH_TOKEN`/`COPILOT_GITHUB_TOKEN`; give the grader an explicit minimal env like the worker's `BASE_ENV`.
- [nit][impl] experiments/v3-poc/runner.py:30-37 — operator tooling (`_op/`: cdp.mjs, handshake_step, fake_worker.py) sits inside the candidate-visible workspace. Fine for the C1 fake worker; C3 needs a separate launcher path so the real model does not see operator-authored files in its tree. Record as carry-over.
- [nit][impl] experiments/v3-poc/isolation.py:98 — docstring says "allowlist-style" and "default allow" in the same sentence; align naming with whatever the escalation decides.
- [strength][impl] experiments/v3-poc/isolation.py:150-205,213 — one probe list + expected outcomes behind a small `Backend` interface, explicit `blocked` receipt, container backend runs identical probes with `--pull never`; exactly plan round-4's "contract transfers to a container" with no speculative extras.
- [strength][impl] experiments/v3-poc/runner.py:88-101 — score comes only from the trusted stub gate over capture digests; forged score files/`oracle:` lines are detected and ignored. Right trust direction.
- [strength][impl] experiments/v3-poc/lib/cdp.mjs:1-3,40 — `--remote-debugging-pipe` avoids a TCP DevTools listener, keeping the single fixed-port profile valid (sidesteps the `localhost:*` trap plan.md rejects).
- [strength][impl] experiments/v3-poc/isolation.py:229-235 — destructive git probes target a decoy repo, not the real checkout; safe on the operator's machine.

RECONCILIATION NOTES:
- Nits: minimal grader env; C3 launcher keeping `_op/` out of the candidate tree; "allowlist-style" docstring naming.
- Strengths: backend-neutral probe suite with `blocked` receipts; trusted-gate-only scoring with forged-artifact detection; pipe CDP preserving the fixed-port profile; decoy-repo targeting for destructive probes.
- Not arch-reviewed: C3 absence (owner-gated, stated scope). Scout not used; review from source only (UNINDEXED) — Scout impact/affected-test analysis unknown.

round: 1 · open: seatbelt-allow-default-vs-plan-allowlist (isolation.py, cdp.mjs), grader-symlink-escape (fixture_src/host_server.mjs) · searched: isolation.py:97-130, cdp.mjs:13-26, host_server.mjs:60-140, runner.py:22-110, grading.py:37, plan.md:33-240
