---
slice: 125-01 -- trusted-h02-replay
pass: arch
verdict: pass
reviewer: Opus 5.5 independent arch reviewer (round 2)
reviewed_at: 2026-12-02T01:53:48Z
prompt_source: review.py arch-review docs/specs/125-v3-poc/spec.md 125-01 <51 deliverables + plan.md + tasks.md> --richer-skill arch-review
substrate: non-interactive
---

VERDICT: pass

REASONING:
The rebuilt profiles carry out owner decision A. Both the worker profile (`isolation.py:113-144`) and the Chrome/grader profile (`cdp.mjs:50-66`) start from the shared `lib/seatbelt_base.sb` `(deny default)` and add only narrow allow rules, and the evidence backs this up. `evidence/isolation.json` shows every probe refused with EPERM under `seatbelt` and `seatbelt-exec-permitted`, including the Mach-service probes for LaunchServices, AppleEvents, pasteboard, SecurityServer and windowserver. The labelled `(allow default)` permissive control shows the same escape probes ALLOWED, so the probes are not vacuous. The Chrome probe refuses writes, home-file reads and other ports, while the unsandboxed control allows them. `isolation-minimality.json` lists 13 rules as needed and explains the 4 redundant ones in the README. Every round-1 finding is resolved; the leftover gaps (preflight CLI profile, Chrome reaching LaunchServices) are disclosed as pre-C3 items in README.md:78-82 and tasks.md:84-87, so these are honest deferrals rather than silent downgrades. This review used source files only; Scout was not used, so these findings count as UNINDEXED and Scout's impact and affected-test analyses are unknown.
round: 2 · open: runtime-dirs-broad-bin (isolation.py), op-dir-exec-not-read-only (isolation.py/README.md), dual-profile-builders (seatbelt.py, lib/cdp.mjs), tasks-status-stale (tasks.md) · searched: isolation.py:1-480, seatbelt.py, lib/seatbelt_base.sb, lib/seatbelt_chrome.sb, lib/cdp.mjs, host_server.mjs:140-163, runner.py:20-100, grading.py:37-49, README.md, plan.md:52-70, tasks.md:52,78-90,167, evidence/isolation.json, evidence/isolation-minimality.json

Round-1 status:
- **seatbelt-allow-default-vs-plan-allowlist: resolved.** Both profiles are now deny-by-default and the denials are shown by the probes. `test_p3_isolation.py:58` checks that no real profile uses allow-default. `plan.md:54-69` and `tasks.md:167` record decision A.
- **grader-symlink-escape: resolved.** `host_server.mjs:146-158` refuses any path component that is a symlink and checks that the resolved real path stays inside the real root. The calibration controls `symlink-escape` and `symlink-dir-escape` are recorded as exit 1 (`tasks.md:151`).
- **Minimal grader env (nit): resolved.** `grading.py:37-41` now passes an explicit, minimal environment.
- **`_op/` placement (nit): resolved.** Operator tooling now lives in `base/op`, outside the workspace (`runner.py:23-37`), with one caveat listed under SPECIFIC ISSUES.
- **Docstring (nit): resolved.** `isolation.py:114` now consistently says "DENY BY DEFAULT".

SPECIFIC ISSUES:
- [nit][impl] experiments/v3-poc/isolation.py:103-108 — `_runtime_dirs` leaves out the interpreter's own directory only for `/`, `/usr`, `/bin`, `/System`, `/Library` and home. If the operator runs a system Python whose real path is under `/usr/bin` (or `/opt/homebrew/bin`), the worker gets read and exec on that entire directory: every `/usr/bin` tool, including `osascript`, `security` and `curl`. The Mach-service and network denials still hold, but the exec list quietly gets wider. Add `/usr/bin`, `/bin`, `/usr/sbin` and `/opt/homebrew/bin` to the `broad` set, or allow exec of the single interpreter binary only.
- [nit][impl] experiments/v3-poc/isolation.py:131-132 vs README.md:47 — README.md:47 says `op/` is "read-allowed only", but the `read_allow` loop grants `file-read* process-exec*`, so `op/` is also executable. The candidate cannot tamper with it, but for C3 the real model can still read and run operator-authored files. Either reword the README or give `op/` a read-only rule.
- [nit][impl] experiments/v3-poc/seatbelt.py:51-77 and experiments/v3-poc/lib/cdp.mjs:15-44 — the profile is assembled in two places: ancestor-metadata walking, token substitution and the user-temp lookup all exist in both Python and JS. They share the `.sb` fragments, but the two can drift apart. Acceptable for a POC; record it as a carry-over.
- [nit][impl] experiments/v3-poc/isolation_minimality.py — the automated drop-one proof covers only the Chrome profile. The worker profile's allow rules are justified in the README and pinned by controls and fake-worker runs, which is honest but not automated. Worth extending before C3, since the worker profile is the one a real candidate runs under.
- [nit][spec] docs/specs/125-v3-poc/tasks.md:52 — the row still says "rework in progress for A" and "arch fail+ESCALATE", but the P1-P7 status block (tasks.md:79) and the evidence show the rework is done. Update it on reconciliation.
- [strength][impl] experiments/v3-poc/lib/seatbelt_base.sb + lib/seatbelt_chrome.sb — a single deny-default base and Chrome fragment are shared by both profiles. Each allow rule has a stated reason, and the window-server and LaunchServices lookups are limited to the Chrome bundle with `require-all`/`process-path-regex`. The README records the earlier OR-filter mistake.
- [strength][impl] experiments/v3-poc/isolation.py:205-226 — the `ExecPermittedBackend` variant shows the Mach layer refuses the escape binaries even when they are allowed to run, and `PermissiveControlBackend` proves the probes are not vacuous. Together they give two independent pieces of evidence rather than one asserted list.
- [strength][impl] experiments/v3-poc/README.md:56-69 — each allow rule's need is derived and documented (allow-with-report plus the unified log, then drop-one). Redundant rules are explained instead of silently kept, and the failed attempts are recorded.

RECONCILIATION NOTES:
- Nits to log:
  - widen the `_runtime_dirs` exclusion list to cover `/usr/bin` and similar;
  - fix the `op/` "read-only" wording, or make the rule read-only;
  - the profile is built in both Python and JS (drift risk);
  - the worker profile has no automated drop-one proof;
  - `tasks.md:52` status is stale.
- Carry-overs already disclosed for C3: the preflight CLI profile is still allow-default with deny rules; Chrome reaching LaunchServices is unprobed; the real CLI's sandbox needs are unknown until O1/O2; `sandbox-exec` is deprecated.
- Strengths: shared deny-default fragments; Mach lookups limited to the Chrome bundle; two independent pieces of evidence (exec-permitted variant and permissive control); allow rules derived and documented.
- C3 was not reviewed because it is owner-gated (O1/O2).
