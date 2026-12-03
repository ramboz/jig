---
slice: 125-01 -- trusted-h02-replay
pass: arch
verdict: pass
reviewer: isolated Opus 5.5 reviewer subagent (late, post-trial round 9)
reviewed_at: 2026-12-03T01:59:03Z
prompt_source: review.py arch-review --richer-skill none (late post-trial scope note)
substrate: non-interactive
---

**Late, post-trial arch round 9 (December 3, 2026).** Run after trial-20261203T004259Z had already used this code, so it did not gate that trial. Scope: the five boundary commits after round 8 (5c1f4686, cb92ffe6, 70bc8273, a9fb2c86, 4d8c4a55), which before the trial were reviewed only inside craft rounds. Helper prompt: `review.py arch-review --richer-skill none --non-interactive docs/specs/125-v3-poc/spec.md 125-01 c3_driver.py c3_profile.py c3_proxy.py c3_offline_cli_probe.py README.md` plus a late-scope note. The reviewer was read-only and reviewed current source rather than `git show`. Round 8 (pass, 2026-12-02T21:55:03Z) remains in git history at f70ebe28.

Verdict, verbatim:

VERDICT: pass

REASONING:
This is a late architecture pass, run after the trial (2026-12-03). It covers the five commits that landed after the round-8 arch record: 5c1f4686, cb92ffe6, 70bc8273, a9fb2c86 and 4d8c4a55. The only real trial already ran on these commits (valid, PASS 5/5), so this review did not gate that trial. I couldn't run `git show` because my access is read-only, so I reviewed the current state of the touched code instead. That covers the proxy allowlist and framing (c3_proxy.py:38-215, 446-705), all of c3_profile.py, and the driver's pin, verdict and claim logic (c3_driver.py:230-256, 505-680). The boundary is sound and fails closed. No blockers.
- **Credential reach:** the allowlist check runs before the real token is put on a request, and the new rule is exactly `POST /v1/messages`, with no wildcard.
- **Model check:** every allowlisted POST path matches the model-endpoint pattern, so every POST gets the requested-model check.
- **Request framing:** the proxy is the only parser of the request body. It sends upstream with fresh framing (`DROP` content-length and transfer-encoding), so the model it inspects is the model it forwards. Decoding rejects truncated or trailing data, and every framing error returns 400 without forwarding anything.
- **Profile pinning:** the pre-launch CLI calls run with no credential and a dead proxy. A failed disable, or any enabled non-jig skill in the inventory, refuses the launch. The stream watch is fail-closed too: anything it can't parse marks the profile unverified and kills the process group.
- **Forgery:** a candidate can only make the stream watch record more rows or violations; it cannot remove one. The completion claim is candidate-written by nature and only labels where the text came from. The grade still comes from the trusted grader on the candidate's tree.
- **Size of the change:** proportionate. There is one new module (`c3_profile.py`), the alias table is closed with no matching rules, and there are no new config options.

Status of the round-8 findings, checked after my own review:
- **per-chunk-scrub (c3_proxy.py):** still open, confirmed at :671-674.
- **setsid-survivor-residual, smoke-single-attempt, dual-profile-builders, worker-drop-one-unautomated, identity-block-no-receipt, stale-seatbelt-rework-line:** still open as carried items. These commits don't touch them and I didn't re-check them.

round: 9 · open: setsid-survivor-residual (c3_driver.py), per-chunk-scrub (c3_proxy.py), smoke-single-attempt (c3_driver.py), dual-profile-builders (seatbelt.py, lib/cdp.mjs), worker-drop-one-unautomated (isolation_minimality.py), identity-block-no-receipt (README.md), stale-seatbelt-rework-line (slice-01-trusted-h02-replay.md), partial-served-unobserved (c3_driver.py), unobserved-alias-entry (c3_proxy.py), stale-provisional-comments (c3_proxy.py, README.md), runtime-profile-drift (c3_profile.py) · searched: c3_proxy.py:36-215,277-395,446-720, c3_profile.py (full), c3_driver.py:225-258,505-680, README.md:108,114, test_q5_driver.py (grep), reviews/slice-01-arch.md

SPECIFIC ISSUES:
- [nit][impl] c3_driver.py:631-633 — A run is invalid only when **all** model requests lack a served ID. If only some requests lack one, the run stays valid, so a silent fallback on a request the 3-chunk peek misses would go undetected. The requested-model check still blocks every request, so this isn't a hole, but the served-side check is weaker than "fail closed". Fix: make any unobserved request a validity flag, or state the chosen threshold in the README (partial-served-unobserved).
- [nit][spec] c3_proxy.py:194-197 — The comment says the table holds spellings observed in the third smoke, which was only `claude-sonnet-5.5`. The `claude-opus-5.5 → claude-opus-5-5` entry was never observed, and an unobserved entry in a closed trust table is speculative. Fix: remove it, or mark it as assumed in the comment and README:114 (unobserved-alias-entry).
- [nit][impl] c3_proxy.py:47-49 — The comment says `/v1/messages` is provisional and "no model call has succeeded yet", which the trial has since disproved. README:108 still says "offline-proven, not yet real-run". Its point (b), that no `skills_loaded` event means invalid, conflicts with README:114, where a verified pre-launch inventory is enough. Fix: update both (stale-provisional-comments).
- [nit][impl] c3_profile.py:76-118, README:114 — Runtime profile drift: when the stream has no `skills_loaded` event, the profile verdict rests on the pre-launch inventory alone. That is a point-in-time listing, and the candidate can write its own `COPILOT_HOME` and project skill directories. The README discloses this, and it's acceptable for one trial. A later slice should add a post-run inventory taken under the same home and working directory before the profile is accepted (runtime-profile-drift).
- [nit][impl] c3_profile.py:28-30 — The pre-launch `skill`/`instruction` commands run outside sandbox-exec, with the case repo as the working directory. That is acceptable because the CLI binary is pinned, the candidate hasn't launched yet, there is no credential and the proxy is dead. Still, the README should state it as a trust assumption.
- [strength][impl] c3_proxy.py:586-594 — The endpoint allowlist runs before the token check and before the real credential is added. Refused requests are logged with `injected: False`, so the real token can reach only the listed method+path pairs.
- [strength][impl] c3_proxy.py:353-360, 525-584 — Body reads are bounded and fail closed, and requests are sent upstream with fresh framing. That removes any chance of the proxy and upstream reading the same request differently (request smuggling).
- [strength][impl] c3_profile.py:41-73, c3_driver.py:525-538 — The builtin skills are disabled with the CLI's own control. The pre-launch inventory acts as a backstop: if a new builtin isn't in the hard-coded list, it shows up as a violation and the launch is refused.
- [strength][impl] c3_proxy.py:194-207 — The served-ID alias table is a closed set of exact strings. Each applied alias and the table itself are written to the receipt.

RECONCILIATION NOTES:
- This arch pass took place after the trial (round 9, 2026-12-03). The five commits after round 8 were reviewed before the trial only in craft rounds, and the deviation log should say so plainly.
- Log as deviations:
  - The served-model check fails only when every request is unobserved, not on any unobserved request.
  - The alias table has an Opus entry that was never observed.
  - Skills can be verified by the pre-launch inventory alone, with runtime drift as a disclosed residual.
  - The pre-launch CLI commands run unsandboxed (pinned binary, offline, no credential).
- Doc fixes: the stale "provisional" and "not yet real-run" wording at c3_proxy.py:47-49 and README:108.
- The deferred 4d8c4a55 craft nits are not architectural, except one: the claim is unsanitized text that comes from the candidate. It is evidence only and never feeds the grade, so it isn't a boundary issue.
- Scout wasn't used, so these source-only findings are unindexed. Scout's impact and affected-test analyses are unknown, not negative.
