---
slice: 125-01 -- trusted-h02-replay
pass: craft
verdict: needs-changes
reviewer: Opus 5.5 independent craft reviewer (round 3)
reviewed_at: 2026-12-02T02:38:59Z
prompt_source: review.py pr-review docs/specs/125-v3-poc/spec.md 125-01 ... --richer-skill pr-review
substrate: non-interactive
---

VERDICT: needs-changes

REASONING:
The round-2 direct-fetch leak is closed. `/__host/*` and `/__scenario` now return 403 to plugin.test, a `host-peek` record fails check5, and HTTP `/__scenario` is off in grader mode. The handshake-then-stall overrun is also closed: one shared deadline is armed after the canary, and the control scores `1`. But the leak's root cause is still open by another path. A candidate can iframe the operator's own da.live host page. That page reads `config.json` same-origin, applies the hidden `contextPatch` and posts the result into a nested candidate frame. No current control catches this.

SPECIFIC ISSUES:
- [blocker][impl] experiments/v3-poc/fixture_src/host_server.mjs:163 + fixture_src/host.js:12,25-26 — `host.html` is served for any da.live path with no `frame-ancestors`, `X-Frame-Options` or `Sec-Fetch-Dest`/`Sec-Fetch-Site` check. A plugin.test page can iframe `https://da.live/canvas#/a/b/c`, a hash it picks itself. host.js then fetches `/__host/config.json` same-origin, which `hostOnlyRefused` allows. It applies the current case's `contextPatch` and frames `cfg.pluginUrl`, the candidate again, sending `context = deriveContext('#/a/b/c') + patch`. The nested frame diffs that against its known base (`payload.mjs` is candidate-visible) and recovers the exact patch. It hands the patch to the outer frame through `window.parent.parent`, which is same-origin plugin.test. That rebuilds the round-2 exploit ("alert iff the patch has `set`, or deletes anything other than `view`") with no `host-peek`, no alien host, and no static-scan pattern hit (`location.`/`.hash`/`parent.location` aren't needed). README:111-114 records self-framing only as "harmless for forging". It misses this case-oracle use. Fix: send `Content-Security-Policy: frame-ancestors 'none'` (plus `X-Frame-Options: DENY`) on host pages, or refuse/log host-page navigations with `sec-fetch-dest: iframe` or a cross-site `sec-fetch-site`, and fail check5 on them. Add a `self-framing-oracle` calibration control that must score `1`.
- [nit][impl] experiments/v3-poc/grader/variants.py:60-81 + test_p6_calibration.py:215-223 — the `peeking-page` control shows the peek happened (`host_peeks`) and that check2 failed. It doesn't show check2 failed *because* of the refusal: a broken peek script would give the same result. A one-off counter-run with the gate disabled, scoring check2 green, would prove the control can tell the two apart.
- [nit][impl] experiments/v3-poc/grader/h02_grader.mjs:38,151-159 — `BUDGET_MS` (110 s) is counted from grader start. An honest candidate on a slow or loaded host that crosses it is now silently scored `1` instead of `2`. The known-good run time is never recorded: `calibrate.py:64` times only the trust-boundary controls, and `seconds` isn't in calibration.json. Record known-good time and headroom in the receipt.
- [nit][impl] experiments/v3-poc/grader/h02_grader.mjs:118-126,157-160 — the deadline is only checked between `until` iterations. One `evalPlugin` can still run up to 3 s per attached iframe plus 8 s past it. That's fine against the 160/170 s limits today, but the bound depends on the CDP per-call timeouts and on only direct-child OOPIFs being attached. Worth a comment.
- [strength][impl] experiments/v3-poc/fixture_src/host_server.mjs:30-39,125-130,149 — the host-only gate is keyed on browser-set `Origin`/`Sec-Fetch-Site`, logs refusals as evidence, and turns HTTP `/__scenario` into opt-in operator tooling (`serve.mjs` `scenarioHttp`). Unit coverage includes `scenario_after == 'none'` (host_server_check.mjs:51-65).
- [strength][impl] experiments/v3-poc/grader/h02_grader.mjs:150-160,225,243,278 — one shared deadline, armed only after a healthy canary, separates candidate stalls (exit `1`) from environment failure (exit `2`). The `handshake-then-stall` control asserts canary health, a `time budget` fault, no `env_error`, and under 150 s.
- [strength][impl] experiments/v3-poc/fixture_src/host_server.mjs:41,69,99-108,154,166 — all round-2 nits are closed with assertions: safe URI decode → 400, a 16 KiB `/__report` cap → 413, server-owned `t`, and `node_read_roots`/`is_broad` keeping `/usr/local` out of the grants (isolation.py:103-151).
- [strength][impl] experiments/v3-poc/test_p6_calibration.py:184-187 — this moves `if __name__ == "__main__"` to the end of the file. In round 2 the silent-page, forging-page and symlink tests sat inside that block, so unittest never collected them. They run now.

RECONCILIATION NOTES:
Round-2 blockers: the direct config/scenario peek (`peeking-page`) and the handshake-then-stall budget overrun (`handshake-then-stall`) are verified closed with calibrated controls. The case-oracle blocker stays open because the operator host page can be framed. Close it before C3 with framing refusal on the da.live host pages and a self-framing control. Also correct the README threat note so it covers the case-oracle risk, not just forging.

For the deviation log:
- The round-2 trust-boundary tests were dead code until this round (`__main__` placement). The calibration receipts existed, but the unittest assertions weren't running.
- `peeking-page` has no counter-control proving it can discriminate.
- Known-good run time and budget headroom are unrecorded.
- How far a single in-flight eval can overshoot the deadline is undocumented.

Strengths to repeat:
- Header-provenance gates that log every refusal as evidence.
- Opt-in operator-only endpoints.
- A shared post-canary deadline that cleanly splits candidate fault from environment error.
