---
slice: 125-01 -- trusted-h02-replay
pass: arch
verdict: pass
reviewer: Opus 5.5 independent arch reviewer (round 3)
reviewed_at: 2026-12-02T02:37:34Z
prompt_source: review.py arch-review docs/specs/125-v3-poc/spec.md 125-01 <51 deliverables + plan.md + tasks.md> --richer-skill arch-review
substrate: non-interactive
---

VERDICT: pass

REASONING:
Owner decision A still holds. Both profiles still start from `lib/seatbelt_base.sb`, which is `(deny default)`, and the changes since round 2 (`112645b1..HEAD`) only narrow the allow rules. The Chrome user-temp scratch rules are now limited to processes running from the Chrome bundle (`seatbelt_chrome.sb:12-17`), and `op/` is read-only (`isolation.py:150-151`, `runner.py:89` → `read_only=`). `evidence/isolation.json` shows the new probes, `read-chrome-named-user-temp` and `write-chrome-named-user-temp`, refused with EPERM under both `seatbelt` and `seatbelt-exec-permitted`. The permissive control allows the same read, so the probe is not vacuous. The host-only endpoints and the shared 110 s grader time budget keep the grader's exit-code contract intact: the 110 s budget ends a stalled page as a candidate fault (exit 1) well before the 160 s Chrome kill and the 170 s watchdog (exit 2). The new `peeking-page` and `handshake-then-stall` controls both exit 1, and CDP calls have their own timeouts (`h02_grader.mjs:129-131`), so a locked page can't hang the grader. Round-2 status:
- **runtime-dirs-broad-bin:** resolved. `BROAD_DIRS`/`is_broad` cover `/usr/bin`, `/opt/homebrew/bin` and others, with a fallback that allows only the interpreter binary. `node_read_roots` does the same for node.
- **op-dir-exec-not-read-only:** resolved. The code and README.md:43-44 now agree.
- **tasks-status-stale:** resolved. The row at `tasks.md:52` now reflects the rework.
- **dual-profile-builders:** still open, a POC carry-over.
- **worker-drop-one-unautomated:** still open; `isolation_minimality.py` is unchanged.

Source-only review: Scout was not used, so these findings are UNINDEXED and Scout's impact and affected-test analyses are unknown.
round: 3 · open: dual-profile-builders (seatbelt.py, lib/cdp.mjs), worker-drop-one-unautomated (isolation_minimality.py) · searched: git diff 112645b1..HEAD (isolation.py, isolation_worker.py, seatbelt_base.sb, seatbelt_chrome.sb, host_server.mjs, h02_grader.mjs:30-160,222-400, variants.py, calibrate.py, common.py, export_h02.py, host_server_check.mjs, serve.mjs), runner.py:89, README.md:36-44, tasks.md:50-54, evidence/isolation.json, evidence/calibration.json

SPECIFIC ISSUES:
- [nit][impl] experiments/v3-poc/seatbelt.py:51-77 / lib/cdp.mjs:15-60 — the profile is still assembled in both Python and JS, so the two can drift apart. Carry over.
- [nit][impl] experiments/v3-poc/isolation_minimality.py — the automated drop-one proof still covers only the Chrome profile. Extend it to the worker profile before C3.
- [nit][impl] experiments/v3-poc/fixture_src/host_server.mjs:32-38 — `hostOnlyRefused` lets through a request that has neither `Origin` nor `Sec-Fetch-Site`. That is safe today, because Chrome always sends `Sec-Fetch-Site` on HTTPS and the worker never reaches the host double during grading. It depends on that layout, so note it as an assumption for C3.
- [nit][impl] experiments/v3-poc/grader/h02_grader.mjs:150-165 — the budget is only checked between waits, so one `until` iteration (up to about 11 s of CDP timeouts) can run past 110 s. It still finishes well under the 160 s Chrome kill, which is acceptable.
- [strength][impl] experiments/v3-poc/lib/seatbelt_chrome.sb:12-17 — limiting the user-temp scratch rules to processes running from the Chrome bundle closes the shared-fragment leak to python/node. A decoy named like a Chrome scratch entry checks this, and its write probe confirms on the host side that nothing landed.
- [strength][impl] experiments/v3-poc/grader/variants.py:60-92 + calibrate.py:34-35 — the new adversarial controls (a page that peeks at host-only endpoints, and one that stalls after the handshake) are pinned to their expected exit codes. This keeps the claims about host-only endpoints and the time budget falsifiable.

RECONCILIATION NOTES:
- Log as nits: the profile builder exists in two languages (drift risk); the worker profile still has no automated drop-one proof; `hostOnlyRefused` depends on requests with no headers coming only from the operator; budget checks happen only between waits.
- Resolved from round 2: broad runtime dirs are excluded, `op/` is read-only, the tasks.md:52 status is current.
- Carry-overs still pending for C3: the preflight CLI profile is still allow-default with deny rules; Chrome reaching LaunchServices is unprobed; the real CLI's sandbox needs are unknown until O1/O2; `sandbox-exec` is deprecated.
- C3 was not reviewed because it is owner-gated (O1/O2).
