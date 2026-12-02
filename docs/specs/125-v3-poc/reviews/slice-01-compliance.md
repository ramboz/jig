---
slice: 125-01 -- trusted-h02-replay
pass: compliance
verdict: needs-changes
reviewer: Opus 5.5 independent compliance reviewer (read-only subagent)
reviewed_at: 2026-12-02T00:24:37Z
prompt_source: review.py implementation
---

VERDICT: needs-changes

REASONING:
The offline P1–P7 path functions and its negative controls are real (leaky profile caught, missing tools `blocked`, canary-broken/transform → 2, unreachable import → 1, all mutants fail, forged worker score ignored). Receipts are correctly labelled offline/fake-worker, `model_call_made: false`; nothing claims C3 or full-slice. But plan text overstates isolation (both profiles allow-default, not deny-default), the P2 leak check and P4 missing-runtime receipt are narrower than contracted, and slice/plan/tasks still say the offline path is unbuilt/not-run, so AC5 commands and evidence paths are not recorded where the spec requires.

SPECIFIC ISSUES:
- docs/specs/125-v3-poc/plan.md:53 — says the worker profile "denies by default and allows only…"; actual is `(allow default)` + denies (experiments/v3-poc/isolation.py:111), docstrings say "allowlist" (isolation.py:4, :99). mach-lookup (Keychain/securityd, pasteboard, Apple Events), process-exec and reads outside home/repo allowed; no probe for keychain/mach; AC1 "cannot reach personal config / side-effecting services" only partly proven. preflight.py:47 denies SecurityServer for the CLI probe but the worker profile does not.
- docs/specs/125-v3-poc/plan.md:141 — Chrome profile claimed to allow only the port, copy, runtimes and temp profile; experiments/v3-poc/lib/cdp.mjs:17-20 is `(allow default)` with home/listed denies, so Chrome can write anywhere else incl. os.tmpdir where grader cert/key, CDP dir and report sit (grading.py:33 mkstemp).
- experiments/v3-poc/export_h02.py:164-194 — `leak_check` searches the fixture only for the historical-fix SHA marker (:172), not content from fix 78add1fe; P2 asks for content-level detection.
- experiments/v3-poc/test_p4_worker.py:63 — accepts `worker_error` for missing runtime; runner.py:87 emits `missing_runtime` only on a FileNotFoundError outside the sandbox, so no explicit missing-runtime receipt is proven.
- experiments/v3-poc/runner.py:47,77 — `.before` baseline sits in the worker-writable workspace (worker can forge `diff_sha256`; tree digest holds). Timeout kills only the direct child.
- docs/specs/125-v3-poc/evidence/worker.json — only the edit-mode run is durably receipted; helper-handshake, malformed, timeout, missing-runtime and forged-score receipts are transient test results.
- docs/specs/125-v3-poc/evidence/grade.json and experiments/v3-poc/grader/h02_grader.mjs — share 14 eight-word phrases with docs/research/R-001-v3-poc/hidden/evaluator-notes.md in check descriptions; fine for operator-only grader code, but the committed receipt carries hidden-note text and the leak check doesn't scan receipts. Matters before C3 if the worker can see repo docs.
- docs/specs/125-v3-poc/tasks.md:52,134 — still "Assigned; frame review next … unbuilt" / "Not built."; AC5 commands and evidence paths live only in experiments/v3-poc/README.md.
- docs/specs/125-v3-poc/slice-01-trusted-h02-replay.md:56,66-67 — still "driver and trusted grader are unbuilt", fake-worker/controls rows "Not executed / not-run"; DoR unticked.
- docs/specs/125-v3-poc/plan.md:22,381 — "driver is unbuilt", "Check contracts, all unbuilt".
- Minor: evidence/preflight.json `jig_build.git_head` is bea21224 not 01dde511 (generated pre-commit; note it).

RECONCILIATION NOTES:
Isolation wording: tighten toward deny-default or reword plan/docstrings/receipts to "allow-default with targeted denies"; add keychain/mach/pasteboard and Chrome write-outside-home probes or list as known pre-C3 gaps (AC1). Move grader report and cert/key out of Chrome-writable dirs. P2: content-check fixture against the historical-fix diff; extend leak scan to committed receipts. P4: distinct missing-runtime receipt, `.before` outside workspace, process-group kill, durable receipts for all modes. Docs/AC5: update tasks.md, slice Preconditions/Verification table and plan headings to "offline C1/C2 executed" with the two commands and evidence paths. C3 (125-01b) remains open and blocked on O1/O2; no overclaim found; keep out of DONE. Sound: P6 mutants cover all required guards (missing path→path-from-hash, namespace→drop-site-guard, traversal→drop-normalize, org/repo→drop-name-guard); known-bad handshake-then-reject asserted; sensitivity pin and payload equality at both pins asserted.
