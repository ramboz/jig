---
pass: compliance
verdict: needs-changes
reviewer: reviewer / gpt-6.1-sol / default
reviewed_at: 2026-12-07T23:31:41Z
reviewed_revision: 571a555dc08cda1f8368e9992c2d63b56e50d1ba
prompt_source: review.py implementation pattern, prospective S0-S5 adaptation
scope: adopter actual-entry increment only; no historical 125-03 gate
---

VERDICT: needs-changes

REASONING:
S3 is not cleared on `571a555`; all findings below are UNINDEXED because Scout is unavailable. Source and retained receipts support actual-entry 100/101 admission, 1800-second deadline wiring, pinned identities and soft-stop mechanics, but expose containment and native-runtime defects. Real CLI usage/dispatch exposure remains a legitimate first-run unknown, not grounds to reinstate the superseded strict-credit bound.

SPECIFIC ISSUES:
- [blocker][impl] `experiments/v3-poc/adopter_execution.py:1674` -> `experiments/v3-poc/c3_driver.py:495-506`: Candidate-created `.git` symlinks survive retention preparation. The reused helper then follows them while reading/removing hooks and config **outside the sandbox**, potentially disclosing or deleting trusted files. Integrity is checked before these operations. Reject symlinked Git paths and qualify with an external-canary control.
- [blocker][impl] `experiments/v3-poc/adopter_execution.py:293`: The candidate profile omits `/usr/bin/env`, required by the pinned npm executable's shebang. The green baseline explicitly permits it (`adopter_baseline_v2.py:52`); the stand-in controls never execute npm. Consequently, those passes do not establish that the actual entry supports `npm test`/lint.
- [blocker][impl] `experiments/v3-poc/adopter_execution.py:654-754`: Sampled ancestry plus argv/environment markers cannot terminate a rapidly reparented descendant that drops those markers before sampling. Such a process can outlive 1800 seconds while cleanup reports zero remaining. The documented escape limitation is not covered by the owner's soft-spending exception; the double-fork fixture's 400-ms intermediate and inherited environment avoid this case.
- [nit][impl] `experiments/v3-poc/test_adopter_execution_runs.py:354`: The wall-clock gate test schedules requests after 5.5 seconds, but SIGTERM ends the process around 3 seconds. Its zero-forward assertion passes even if gate closure is deleted; exercise an actual post-stop admission attempt.

RECONCILIATION NOTES:
Retain the accepted 150/20/320 soft targets, unknown in-flight overshoot and hosted usage `null`. Record actual native usage sources/timing, final overruns and exposed discovery/dispatch during the first authorized runs without retries. Preparation and candidate-safe, zero-network native-check commands still require preregistration; do not reuse the baseline helper wholesale on candidate output because it performs unsandboxed setup/Git operations. Scout impact/affected-test analyses remain unknown; the legacy suite is not green, and no historical 125-03 gate is cleared.
