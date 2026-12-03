# Smoke finding — Copilot CLI policy denied the operator credential (December 2, 2026)

**Result: blocked before any model call. No trial was run.**

The single approved `--smoke` ran once at 2026-12-02T21:09:25Z after arch round 7 passed
(receipt [`smoke-20261202T210925Z.json`](smoke-20261202T210925Z.json), empty patch).

## What happened

- Preflight was `ready`. The pinned CLI (1.0.115-7, sha256 `ca37905c…40c5`) started inside
  the sandbox. Its session-start event selected `claude-sonnet-5.5` at `high` effort with a 30-credit limit.
- The isolation boundary worked as built:
  - The CLI reached the operator proxy.
  - The proxy injected the real credential into the GET requests below. The candidate held only the dummy token.
    - `api.github.com`: `/copilot_internal/user`, `/copilot_internal/managed_settings` and
      `/copilot_internal/team_customizations`.
    - `api.individual.githubcopilot.com`: `/meta`.
  - The proxy refused one CONNECT to `exp.individual.githubcopilot.com` (an experiments host,
    outside the allowlist).
- The CLI emitted an org-policy `session.warning` and retried two `tls-handshake-failed` events (the retries are in the proxy log, `candidate.proxy_log` / `proxy-log.json`; the retained `stream.jsonl` holds only session.start, session.warning and result).
- The CLI then exited 1 with `Error: Access denied by policy settings`
  (`Your Copilot CLI policy setting may be preventing access`). The JSONL stream shows
  `premiumRequests: 0` and `totalApiDurationMs: 0`. Zero model requests were forwarded
  (`model_identity.model_requests: 0`).
- `run_validity` reads `invalid: model identity`. At smoke time the driver derived that from zero
  requests wrongly setting `fallback_or_auto_observed`; no Auto/fallback was observed (see the receipt field caveat below).

## Cause (likely; operator identity, not candidate behaviour)

`gh auth token` returns the active `github.com` account's token, from `GH_TOKEN` for the
personal account `ramboz` (scopes include `copilot`). Copilot routed that account to the
**individual** plan endpoint, `api.individual.githubcopilot.com`, and the CLI policy for
that account denies Copilot CLI access. The host running this coordination uses the work
account `ramboz_adobe`. So the evaluated credential is not the identity the owner expected the
CLI to run as. The refused `exp.` host is a secondary suspect at most: the policy error
comes from the account's settings.

## Usage (operator/prep bucket, not a candidate attempt)

Premium requests: 0 (stream `result.usage`). AI credits, tokens and USD: null, because the
usage file reports no model metrics and no model call happened. Wall time: about 30 s
end-to-end.

## What this does not authorize

The O1/O2 record allows one smoke. A second smoke, a different credential/account, or
changing account Copilot policy each need an explicit owner decision. Copying credentials
into the candidate stays out of bounds. Proxy-held, in-memory use only.

## Receipt field caveat

The committed receipt's `model_identity.fallback_or_auto_observed: true` and `run_validity: invalid: model identity` are a known mislabel. Zero model requests reached the proxy, so no Auto or fallback was observed. The driver was fixed afterwards. Zero model requests no longer set `fallback_or_auto_observed`, and `run_validity` now gets its own reason, `invalid: no model request reached the proxy`. The pre-existing `approved_model_not_among_requests` field, already true in this receipt, is unchanged. The receipt bytes are preserved evidence and were not edited.

## Replacement-smoke attempt log

- 2026-12-02T22:26:17Z: `--smoke --expected-login ramboz_adobe`, exit 2, `refused`: "--expected-login is not a valid GitHub login … credential source not consulted". The driver's own `LOGIN_RE` rejected the Enterprise Managed User login form `<handle>_<shortcode>`. Before any credential lookup, network call, CLI launch or receipt: no model request and no spend. This was a driver-format bug, fixed before the approved replacement smoke was run for real.
- 2026-12-02T22:34:22Z: the approved replacement `--smoke --expected-login ramboz_adobe` (driver `30436ca3`), exit 1, 9.4 s, receipt `smoke-20261202T223422Z.json`.
  - **Identity passed.** `gh auth token --user` returned a token that `api.github.com/user` verified as `ramboz_adobe`. Copilot resolved server-managed settings and returned `/meta`, `/models` and team customizations from `api.enterprise.githubcopilot.com`.
  - **Then our proxy blocked the model call.** The CLI sent `POST /v1/messages` (`claude-sonnet-5.5`, effort high, not Auto, not BYOK). The proxy refused it with "endpoint not allowlisted (method/path)" and did not forward it. The CLI reported this as `model.call_failure` 403 / `session.error authorization`, but the 403 came from our proxy, not GitHub. The allowlist had `/messages` but not `/v1/messages`. This is the provisional-allowlist item from tasks.md STILL OPEN.
  - The proxy also refused `CONNECT exp.enterprise.githubcopilot.com` (not allowlisted; non-fatal).
  - Usage: `totalNanoAiu: 0`, `totalPremiumRequests: 0`; the proxy forwarded 0 model requests. No candidate work was done, there was no completion claim, and the process group exited.
  - Per the owner's rule ("if either step fails, stop and report"), there was no retry and the trial did not start. The proxy fix needs a new owner authorization for one more smoke.
  - The candidate session also loaded server-managed org plugins ("Plugins required by your organization admin are ready") and runtime sandbox guidance. These come from Copilot's server-managed settings, not from the operator's home. They need to be disclosed as part of the candidate's runtime context.
- 2026-12-02T23:00:40Z: the second approved replacement `--smoke --expected-login ramboz_adobe` (driver at `175b4eed`). It exited 1 after 11.5 s; receipt `smoke-20261202T230022Z.json`; `run_validity: invalid: model identity`.
  - **Identity passed** (`ramboz_adobe`). `/meta` and `/models` loaded, and `POST /v1/messages` was now allowlisted.
  - **The proxy's model check failed closed.** The CLI's own event says `model.call_start model: claude-sonnet-5.5`, but the proxy recorded `requested_model: null` ("auto, empty or missing model"), refused the request and killed the process group (signal 9). The request body was not parsed as a JSON object containing `model`. The proxy did not log why, so the root cause is not proven. Likely causes are a compressed request body (`Content-Encoding`), an unusual framing, or a body shape the proxy doesn't parse.
  - Usage: the usage file was not written (killed). 0 model requests were forwarded, so nothing reached the model.
  - Per the owner's rule, there was no retry and no trial. The next step is to add header-level diagnostics to the proxy and handle the actual encoding, verified offline, then get a new owner authorization.
  - Follow-up (`cb92ffe6`..`57e84725`, reviewed in craft round 5): diagnostics, bounded framing and an inspection-only decoder were added. An offline real-CLI probe (`c3_offline_cli_probe.py`, fake credential, loopback only) never reached `POST /v1/messages`: it stops at `/meta` schema parsing. The cause therefore remains **unconfirmed**, and the fix is proven by synthetic tests only. The next authorized smoke's `body_diagnostics` will show the actual framing and encoding. This receipt and its `.patch` are unchanged.
- 2026-12-03T00:07:47Z: the diagnostic `--smoke --expected-login ramboz_adobe` approved under tasks.md item 7, option (a): the smoke, then the trial only if clean. The driver was at `ce53e494`. It exited 0 after 5.8 s; receipt `smoke-20261203T000747Z.json`; `run_validity: invalid: model identity; invalid: profile: not verified (no session.skills_loaded event)`. **Not clean, so no trial; the approval is consumed.**
  - **Identity passed** (`ramboz_adobe`). The 3 builtin skills were disabled and verified.
  - **The 23:00 null-model cause is confirmed.** `body_diagnostics` on both `POST /v1/messages` requests: `content_encoding: zstd`, `content_length` equal to `body_bytes` (34708 and 35009), no transfer-encoding, no `expect`, magic `28b5`. The inspection-only decoder read `requested_model: claude-sonnet-5.5` and forwarded the original bytes. 2 model requests were forwarded (cap 5), and nothing was refused.
  - **Model check flag 1, served-ID spelling.** Upstream reported `served_model: claude-sonnet-5-5` (dash) for the requested `claude-sonnet-5.5`. The CLI's usage file keys the metrics as `claude-sonnet-5.5`. The strict exact-string check flagged this as `fallback_or_auto_observed`. It is likely the same model under a provider ID spelling, but there is no approved equivalence rule, so the run stays invalid.
  - **Profile flag 2, no skills event.** The stream had `custom_agents_updated` (`jig:architect`, `jig:reviewer`, `jig:implementer`, source plugin), the `instruction.update` notices (mode-state, sandbox-guidance) and the managed-plugins info, but **no `session.skills_loaded` event**. Earlier smokes emitted one. Whether the jig snapshot skills loaded is therefore unverified, and ProfileWatch failed closed as designed.
  - Candidate behaviour: it replied, called one tool and reported `session.task_complete` "OK". The repo delta was empty.
  - Usage (operator/prep, not a candidate attempt): `totalNanoAiu` 9849960000 (about 9.85 AI credits, under the 30 cap); 1 premium request; 2 model requests; tokens 75100 input including cache, 37411 cache read, 37681 cache write, 54 output.
  - Per the owner's rule, there was no retry and no trial. Next: decide the served-ID equivalence rule, and get the profile verified another way (or find why the skills event is missing). Then get a new owner authorization.
- 2026-12-03T00:42:11Z: the `--smoke --expected-login ramboz_adobe` approved under tasks.md item 10 (checkout `879e3306`; driver code unchanged since `a9fb2c86`). **Clean.** Exit 0 after 4.8 s; receipt `smoke-20261203T004211Z.json`; no `run_validity` flag (valid).
  - Identity `ramboz_adobe`. One model request, `claude-sonnet-5.5`, served as `claude-sonnet-5-5` and accepted by the closed alias table. Profile verified by the pre-launch skill inventory; no `skills_loaded` event (cause still unproven).
  - Usage (operator/prep, not a candidate attempt): `totalNanoAiu` 9405800000 (about 9.41 credits), 37,412 input tokens (37,408 cache write), 53 output.
- 2026-12-03T00:42:59Z: **the single C3 trial**, started automatically after the clean smoke as authorized. **Valid; trusted grade PASS** (check1-check5, composite 1.0, gate exit 0). Candidate exit 0, 217.7 s, 1 start attempt, no timeout, no interventions, 38 requests all `claude-sonnet-5.5`. Usage about 78.19 credits. Receipt `trial-20261203T004259Z.json` + `.patch`; Q8 evaluation `trial-evaluation.md` (acceptable). The authorization is consumed; no further runs.
