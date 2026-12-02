---
slice: 125-01 -- trusted-h02-replay
pass: craft
verdict: pass
reviewer: Opus 5.5 independent craft reviewer (round 4)
reviewed_at: 2026-12-02T03:30:40Z
prompt_source: review.py pr-review docs/specs/125-v3-poc/spec.md 125-01 ... --richer-skill pr-review (+ round-4 carry-forward)
substrate: non-interactive
---

VERDICT: pass
round: 4

REASONING:
The round-3 case-oracle blocker is closed. Host pages now get a server-side 403 whenever Sec-Fetch-Dest is `iframe|frame|embed|object` or Sec-Fetch-Site isn't `none`/`same-origin`. Every refusal is logged as `host-frame` and fails check5. Served pages also carry CSP `frame-ancestors 'none'` and `X-Frame-Options: DENY`. I checked these routes, and each one ends in a logged 403 or teaches the candidate nothing:
- **Iframe, `<object>`, `<embed>`:** refused by Sec-Fetch-Dest.
- **`window.open` popups and non-fragment top-level navigation:** dest `document` but site `cross-site`, so refused.
- **`/__host/*` loaded as a frame or fetched:** caught by the host-only gate.
- **Fragment-only top navigation:** host.js has no `hashchange` handler, so it doesn't re-run.
- **Redirects:** plugin.test is a static server with no redirects.
- **Referrer:** under the default policy it exposes only the da.live origin.

The operator's own top-level navigation (`site: none`) still works: known-good scores 1.0 and check1 passes in `self-framing-oracle`. The test-only gate-off switch can't reach the candidate. `grading.py` builds the grader environment from a literal dict, so the variable only appears when `test_gates_off` is passed. Both counter-controls really discriminate: with the gate off they score 1.0 with check2 green, and the framing-off run shows two `host-payload` events per case, so the nested host page really ran.

SPECIFIC ISSUES:
- [nit][impl] experiments/v3-poc/grader/h02_grader.mjs:40 + grader/gate_target/oracle.sh:13 — `H02_GRADER_TEST_GATES_OFF` is cleared only on the `grading.grade` path. Running `gate.py`/`oracle.sh` directly inherits it from the shell. The grader report also never records which gates were off, so a gates-off grade looks the same as a real one. Before C3, write `report.test_gates_off` into the report and have `run_h02_offline.py` assert it's empty (or fail closed with exit 2 unless a calibration flag is set).
- [nit][impl] experiments/v3-poc/test_p6_calibration.py:274-277 — `test_test_only_gate_switch_is_off_for_every_real_grade` only greps two files for a string. It would still pass if another call site turned the switch on. The report-field assertion from the previous nit would make this a behavioural guard.
- [nit][impl] experiments/v3-poc/README.md ("Known-good wall time 15.2 s … headroom 94.8 s"), docs/specs/125-v3-poc/evidence/README.md:20-21, docs/specs/125-v3-poc/tasks.md:164 — these quote 15.2 s / 94.8 s. The committed `calibration.json` says `seconds: 14.5`, `budget_headroom_ms: 95500`. Quote the receipt, or point to it instead of copying the number.
- [nit][impl] experiments/v3-poc/calibrate.py:58-62 — known-good `seconds` is gate wall time, which includes `gate.py` and Chrome startup. The grader's budget starts at grader start, so the recorded headroom understates the real figure. That's the safe direction, but the label should say so.
- [nit][impl] experiments/v3-poc/lib/host_server_check.mjs:73-86 — popup and `<object>`/`<embed>` refusal is covered only by header-level unit cases (`document_cross_site`, the dest list), not by a browser control. Optional pre-C3 work: add a `window.open` variant to the calibration controls.
- [strength][impl] experiments/v3-poc/fixture_src/host_server.mjs:39-48,175-182 — the server refuses on browser-set fetch metadata and also sends the anti-framing headers, including on the 403. It logs the refusal as evidence that fails check5. This is defence in depth that doesn't depend on Chrome honouring XFO/CSP.
- [strength][impl] experiments/v3-poc/test_p6_calibration.py:235-264 — round 3 asked for counter-controls, and these go further than that. Gate-off scores 1.0 with check2 green. Framing-off asserts `host-payload` count == 2, proving the nested host page ran. The refusal run asserts at most one `host-payload` per case and check1 still green. Together these show the attack script works, the gate stops it, and legitimate navigation is unharmed.
- [strength][impl] experiments/v3-poc/grader/variants.py:63-80 — the `peeking-page` script was fixed (it blocks only source reads, and the alert is delayed until after the handshake) so that its counter-control can actually go green. Without that fix the round-3 nit would have been closed by a control that could never pass.
- [strength][impl] experiments/v3-poc/grader/h02_grader.mjs:130-131,155-159 — the deadline-overshoot bound is now written down, along with what it depends on: per-call CDP timeouts and only direct-child OOPIFs (out-of-process iframes) being attached.

RECONCILIATION NOTES:
Round-3 blocker (self-framing case oracle) verified closed with a refusal control (`self-framing-oracle`: exit 1, 0.6, check2 and check5 red, `host_frames` recorded) and a counter-control (`self-framing-oracle+framing-off`: exit 0, 1.0). The round-3 nits are closed: the peeking-page counter-control, known-good timing and headroom in `calibration.json`, and the deadline-overshoot comment. The three compliance Mediums are closed: the evidence README lists the new controls, `write-chrome-named-user-temp` was added to `LEAKY_MUST_ALLOW`, and the no-header threat note is written down, with a C3 re-verify flag.

For the deviation log:
- The test-only gate switch isn't recorded in the grader report, and its guard is a source grep.
- The known-good timing quoted in README/tasks (15.2 s) disagrees with `calibration.json` (14.5 s).
- Known-good headroom is measured as gate wall time, which understates it.
- Popup refusal is checked only at header level.

Strengths to repeat: server-side refusal plus browser headers plus a logged check5 failure, and attack controls paired with gate-off counter-controls, so each defence is shown to work rather than assumed.
