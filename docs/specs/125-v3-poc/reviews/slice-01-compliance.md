---
slice: 125-01 -- trusted-h02-replay
pass: compliance
verdict: needs-changes
reviewer: Opus 5.5 independent compliance reviewer (round 2)
reviewed_at: 2026-12-02T01:53:29Z
prompt_source: review.py implementation docs/specs/125-v3-poc/spec.md 125-01 <51 deliverables + plan.md + tasks.md>
---

VERDICT: needs-changes

REASONING:
The offline C1/C2 subset ("125-01a") is mostly met. Both Seatbelt profiles now deny by default, as the owner decided under option A. The permissive non-vacuity control, the exec-permitted variant, the Mach/keychain/pasteboard probes, process-group kill, the baseline kept outside the workspace, the distinct `missing_runtime` receipt, durable `worker-modes.json`, content-level fix detection in the exported tree, and the receipt leak scan are all in place. That clears most round-1 findings. The slice, evidence README and `summary.json` truthfully label everything offline/fake-worker, with `model_call_made: false` and C3 blocked on O1/O2. But one boundary gap is undisclosed: the worker can read and write the operator's live Chrome scratch entries in the per-user temp dir, which works against AC1. Some handoff text is also stale. This verdict covers the offline subset only, not full-slice compliance.

SPECIFIC ISSUES:
- experiments/v3-poc/lib/seatbelt_chrome.sb:13 — The per-user-temp rule (`org.chromium.*` / `.com.google.Chrome*`) is not scoped by `process-path-regex` the way the Mach rules at :8-9 are. The worker profile includes this fragment whenever Chrome is present (isolation.py:122), so python/node can read and write the operator's own running-Chrome entries. Several `com.google.Chrome.*` entries exist in `getconf DARWIN_USER_TEMP_DIR` on this machine. The `read-other-user-temp` probe (isolation.py:306) uses a `v3poc-other-` name, so it never covers this. This is a personal/side-effecting-state reach under AC1, and the README's residual-risk list (README.md:76-81) does not disclose it. Fix: scope the rule to the Chrome bundle by process, or point Chrome at a run-owned temp dir; add a probe against a `com.google.Chrome.*`-named decoy; or list this as a pre-C3 gap. (High)
- docs/specs/125-v3-poc/tasks.md (Ordered work, 125-01a row) — Still says "rework in progress for A", "54 tests OK" and "Implementer rebuilds both Seatbelt profiles deny-default". That contradicts the same file's P1-P7 status and command table (67 tests OK, deny-default built) and `summary.json`. AC5's handoff should have one current next action, which is now re-running compliance, craft and arch review. (High)
- docs/specs/125-v3-poc/plan.md:69 — "that is rejected and being rebuilt" is stale. The rebuild has landed (commits 99c4595f..54d019e5); this should say "rebuilt; arch re-review pending". (Medium)
- experiments/v3-poc/lib/seatbelt_base.sb:3-4 — Says "Every allow below was proven needed by drop-one runs". `isolation-minimality.json` lists `/dev/null` write and `signal self` from this file as redundant for Chrome. The README explains why, but the profile comment overclaims. (Medium)
- experiments/v3-poc/export_h02.py:~224-232 — `FIX_CONTENT_MARKERS` runs only over the tree's plugin directory. The P2 row in tasks.md asks that the fixture also contain no content from the historical fix 78add1fe, but the fixture is checked only for the SHA, hidden-note shingles and grader strings. (Medium)
- docs/specs/125-v3-poc/evidence/isolation-minimality.json — Contains a machine-specific `/private/var/folders/l6/...` path. It is not a home path, but it falls under the tasks.md rule to scan new artifacts for personal absolute paths. Use the same `<tmp>` placeholder the other rules in this receipt use. (Medium)

RECONCILIATION NOTES:
- Status of the round-1 findings:
  - Resolved: allow-default profiles (both now `(deny default)`, tested at test_p3_isolation.py:63-79); keychain/mach/pasteboard probes; Chrome write-outside-home; missing-runtime receipt (runner.py:72, test_p4:61); `.before` baseline outside the workspace; process-group kill (common.py:115-139); durable mode receipts; receipt leak scan (test_p2:126, test_p7:65); slice, plan and tasks.md headings now say "C1/C2 built offline"; the preflight `git_head` is now annotated.
  - Honestly deferred: the preflight CLI profile is still allow-default (README.md:78-80 and tasks.md); Chrome-to-LaunchServices side effects are unprobed; the real CLI's own sandbox needs are unknown until O1/O2.
- Record in the deviation log:
  - The missing-runtime receipt comes from a host-side pre-check and never reaches the sandbox.
  - The helper step launches Chrome with `sandbox:false`, inheriting the worker profile, because nested `sandbox-exec` fails.
  - Calibration controls were added beyond the plan (silent-page, forging-page and the two symlink controls).
  - The known-good fix is operator-authored.
- The C3 check contract is still unbuilt and gated on O1/O2. The DoR and DoD stay unticked, and the arch re-review is pending. Keep 125-01 IN_PROGRESS and out of DONE.
