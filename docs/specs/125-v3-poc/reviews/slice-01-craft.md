---
slice: 125-01 -- trusted-h02-replay
pass: craft
verdict: pass
reviewer: claude-opus-5.5 (independent read-only subagent)
reviewed_at: 2026-12-02T22:58:29Z
prompt_source: review.py pr-review (+ round-4 delta scope 30436ca3,5c1f4686; combined compliance/boundary)
substrate: non-interactive
---

Round 4 delta review (combined compliance, craft and security-boundary) of only `30436ca3` (the EMU `--expected-login` format) and `5c1f4686` (`POST /v1/messages` allowlisted). Diffs: `50bdb4eb..30436ca3` and `89ab3112..5c1f4686`. 13 offline tests ran (V1Messages, Login, PathNormalization), all OK. No live run.

VERDICT: pass (no blockers).

Boundary: the only addition is a POST to one literal path on hosts that were already allowlisted. It matches with `fnmatchcase` and an exact method; case, trailing slash, sub-paths, `..`, `//`, `%` and `\` are refused. The path is model-classified, so identity enforcement (auto, missing and foreign models refused), the forwarded count and the hard cap all apply. The login is validated raw with `fullmatch`, must start with an alphanumeric, and is passed as a separate argv element (no shell). The account must also match before dispatch.

Findings:
- [nit][impl] test_q5_driver.py V1Messages `test_auto_missing_or_outside_model_is_refused` would still pass with the rule removed, because the allowlist 403 looks the same. It should assert the refusal reason ("model identity"). Coverage is still implied by the forwarded and hard-cap tests, which do fail without the rule. Logged; not fixed in this round.
- [nit][impl] Wording implied the path was allowed only on api.enterprise; tasks.md and README now say all Copilot model hosts. Fixed by the coordinator.
- [nit][impl] No test pins `/v1/messages?beta=true`, `/V1/messages` or `/v1/messages/`. The behaviour matches the existing paths. Logged.
- [nit][impl] The 60-char login maximum and the 20-char suffix cap are unsourced or undocumented. Not a security issue, because api.github.com/user verifies the login. Logged.
- [strength][impl] The matcher is tight; the forwarded and cap tests are non-vacuous; the login negatives cover `__`, a leading or trailing `_`, multiple suffixes, `-`, Unicode and newline.
- Info: the CONNECT refusal for `exp.enterprise.githubcopilot.com` is unchanged and non-fatal; nothing else was widened.
