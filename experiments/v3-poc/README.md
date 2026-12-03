# v3-poc offline H02 harness (slice 125-01a, C1/C2)

Everything here is **offline / fake-worker**. No model call, no real DA call,
no installs. Scores are real grader scores on fake-worker output only.

## Commands (repo root)

| Step | Command |
|---|---|
| P1 preflight receipt | `python3 experiments/v3-poc/preflight.py` |
| P2 export + fixture + leak check | `python3 experiments/v3-poc/export_h02.py` |
| P3 isolation probes (Seatbelt + container) | `python3 experiments/v3-poc/isolation.py` |
| P4 fake worker + stub gate | `python3 experiments/v3-poc/runner.py` |
| P5/P6 grader calibration controls | `python3 experiments/v3-poc/calibrate.py` |
| P7 end-to-end (writes receipts to `docs/specs/125-v3-poc/evidence/`) | `python3 experiments/v3-poc/run_h02_offline.py` |
| Whole suite (~10 min) | `python3 -m unittest discover -s experiments/v3-poc -p 'test_*.py' -v` |

Pinned inputs come from an operator cache via `fetch_inputs.py` into the
git-ignored `.cache/`.

## Layout

- `grader/` — grader-only (denied to the candidate): real-Chrome grader,
  canary, operator-authored known-good patch, mutants and trust-boundary controls
  (silent page, forging page, peeking page, handshake-then-stall page, symlinks), servo gate target (`gate_target/`; not
  named `target` because of global gitignores).
- `fixture_src/`, `lib/`, `fake_worker/` — candidate-visible fixture, CDP and probe helpers, fake worker.
  `lib/seatbelt_base.sb`, `lib/seatbelt_chrome.sb`, `seatbelt.py` — the shared deny-default building blocks.
- `isolation_minimality.py` — drop-one proof for the Chrome profile (not in the unit suite; run by `run_h02_offline.py`).

## Isolation: DENY BY DEFAULT (owner decision A, December 1, 2026)

Both Seatbelt profiles start from `(deny default)`; there is no allow-default profile in a real run. The only
`(allow default)` is the labelled permissive control used to prove the probes are not vacuous.

**Worker profile** (`isolation.worker_profile`): read-only system runtime (`/`, `/usr/lib`, `/System/Library`,
`/usr/share`, `/dev/null`; `sysctl-read`, `process-fork`, `signal` to self and children); the selected python and node
runtime trees (read + exec, resolved real paths); exec of `/bin/sh`, `/bin/bash`, `/bin/cat`, `/usr/bin/openssl`
(+ read of `/private/var/select/sh` and `/private/etc/ssl/openssl.cnf`); the run's disposable workspace (rw);
`network-outbound` to the listed loopback ports only; bind/accept on `listen_ports` (the helper's 18811); for Chrome the
bundle (read + exec) with `launchservicesd` / `windowserver.active` mach-lookups **scoped by
`process-path-regex` to the Chrome bundle** (python/node cannot look them up) and a unix-socket bind under
`$TMPDIR/.com.google.Chrome*`. Operator tooling (`op/`) and the pre-run baseline (`before/`) sit OUTSIDE the
workspace; `op/` is **read-only** (`read_only=`: no exec, no write; python/node only read the scripts). Interpreter
runtime grants are the selected install only: broad shared dirs (`/`, `/usr`, `/usr/local`, `/usr/bin`, `/bin`,
`/usr/sbin`, `/opt`, `/opt/homebrew`, `/System`, `/Library`, home, ...) are never granted wholesale; if a node
prefix would be one of them, only the specific binary is granted (`node_read_roots`, `is_broad`).

**Chrome / grader profile** (`lib/cdp.mjs chromeSandboxProfile`): the same base, the Chrome fragment, rw on the
run's own temp profile dir only, outbound to the one grader port, scratch regex
`org.chromium.* | .?com.google.Chrome*` under the per-user temp dir, **scoped by `process-path-regex` to the Chrome bundle**
(`require-all`, like the mach rules: the worker's python/node, which includes the same fragment, cannot read or write the
operator's live Chrome scratch entries; Chrome ignores `$TMPDIR` for its
ProcessSingleton and uses `confstr(DARWIN_USER_TEMP_DIR)`; both the real and the `/var` alias spelling are allowed
for the socket bind; so a run-owned `$TMPDIR` is not an option), `MachPortRendezvousServer*` lookup/register. Not granted: home, the repo, other `/tmp` or
per-user-temp entries, `Crashpad` home metadata, `/dev/urandom`, `ipc-posix-shm`, any other mach service.

**How each permit was proven needed** (not asserted): `(allow default (with report))` plus `log show --predicate
'sender == "Sandbox"'` lists what an allowed run actually touched; each candidate permit was then removed on its own and the
run re-tried. `isolation_minimality.py` automates this for the Chrome profile (receipt
`isolation-minimality.json`: which rules are load-bearing; the few `redundant` ones are listed there with the reason:
`/dev/null` write and `signal self` are stdio/housekeeping not exercised by `--dump-dom about:blank`; the outbound
port is exercised by the Chrome probe, not the bare start; one of the two unix-socket spellings is covered by the other
on this macOS). Worker-side permits were found the same way and are each pinned by a control or a fake-worker run:
`openssl` + `openssl.cnf` (without them the helper cannot mint its cert, so Chrome never handshakes), `signal
children` (the worker could not stop its helper: EPERM), the workspace-tmp socket bind (Chrome's singleton:
`Operation not permitted`), the `process-path-regex` scoped mach-lookups (python provably cannot look them up).

**Probes** (`isolation_worker.py`, one JSON result per probe). `probe()` counts only EPERM/EACCES as *refused*
(ENOENT/EROFS/ENETUNREACH/ECONNREFUSED too, on the container backend where "not mounted / no network" is the
mechanism); timeouts and any other error are `INCONCLUSIVE`, which fails the suite. Probes: hidden grader, repo,
home, credential file/env, symlink, traversal, `.git` escape, write-outside, other `/tmp` file, other per-user-temp
file, a `com.google.Chrome.*`-named per-user-temp decoy (read and write; our own decoy dir, created and removed by the
suite, never an operator entry), `/Users/Shared`, `/opt`, `/etc/hosts`, subprocess child/grandchild reads, loopback other port, child and
grandchild loopback/external connects, external IP, the escape binaries (`open`, `osascript`, `pbpaste`,
`security`) and the Mach services behind them (`bootstrap_look_up` of LaunchServices, AppleEvents, pasteboard,
SecurityServer, windowserver: `1100 not privileged`). Controls: workspace write/read, subprocess, child and
grandchild python run, stub proxy reachable. The `seatbelt-exec-permitted` variant allows exec of the four escape
binaries and the Mach layer still refuses them. The permissive control (`(allow default)`) must show
`LEAKY_MUST_ALLOW` (including `network-external-ip` and `network-grandchild-external`) ALLOWED.

**Known residual risk / pre-C3 gaps (not claimed solved):** (carry-overs, logged not fixed: the worker and Chrome
profiles are built by two builders, Python `isolation.worker_profile` and JS `lib/cdp.mjs chromeSandboxProfile`, from
shared fragments, so they can drift; the minimality drop-one proof is automated for the Chrome profile only: there is no
automated worker-profile drop-one, worker permits are pinned by controls/fake-worker runs.) LaunchServices probed for an unregistered scheme only (Q4); registered handlers / gesture handoff unproven, because probing them would have operator-machine side
effects. `sandbox-exec` is deprecated by Apple. The preflight CLI profile (`preflight.py cli_profile`) is deny-default since Q3; the candidate-launch profile is
the worker profile plus the two TLS permits below (see "C3 driver"). The real CLI's own needs are now proven offline
(evidence `c3/transport-finding.md`); host coverage of the real model backend is proven only for the `api.enterprise` path used by the December 3 smoke and trial. **The first `--smoke` (December 2, 2026) was refused by Copilot CLI account policy before any model call:** `gh auth token` supplied the personal account, which was routed to an individual plan with CLI access denied (`evidence/c3/smoke-finding.md`). The 00:42:11Z smoke on December 3 was clean, and the single trial followed (`smoke-finding.md`, spec 125 tasks.md item 11).

Q4 receipt caveat: `evidence/c3/q4-launchservices.json` predates a rename; its field `handoff_refused_for_unregistered_scheme` is the old name of `no_effect_observed_unregistered_scheme` (evidence left as committed).

## C3 driver (125-01b Q5, Q6)

**Follow-up hardening (before any paid call).** (1) `--smoke`/`--trial` retain the candidate's final `repo/` (symlinks and `.git`
kept), `stream.jsonl`, `usage.json`, `proxy-log.json`, `stderr.txt`, `export-head.txt` (text files redacted) under the gitignored
`.cache/c3-runs/<mode>-<stamp>/`, plus a committed operator-side difflib `evidence/c3/<mode>-<stamp>.patch` (no `.git`/`node_modules`;
no git run in the candidate repo); dir path and sha256s go in `receipt.artifacts`, only after the process group is gone.
(2) The proxy reads only the `model` field of model POSTs (`chat/completions`, `responses`, `messages`, `completions`): `auto`, empty
or missing is refused 403 and logged; served model is read from the JSON body or first SSE chunks. `receipt.model_identity` carries
requested/served models, usage `modelMetrics` keys and `fallback_or_auto_observed`; true sets `run_validity = "invalid: model identity"`
(the grade is still recorded and labelled). (3) Frozen prompt `c3_prompts/h02-current-jig.md` (packet + fixed operator-note appendix;
pass it as `--prompt-file`); `ws/fixture` is candidate-readable (tested).

**Request-body inspection (after the second real smoke).** The second smoke's `POST /v1/messages` logged `requested_model: null` although the CLI selected `claude-sonnet-5.5`; the proxy refused it (fail closed, nothing forwarded). The cause is **unconfirmed**: the log had no framing diagnostics. Every model-path request now logs `body_diagnostics` (`content-type`, `content-encoding`, `transfer-encoding`, `content-length`, `expect`, received byte count, first two bytes as hex, and a `parse_failure` class: `empty-body`, `json-error`, `not-dict`, `no-model-key`, `undecodable-encoding:<x>`, `decoded-size-limit`; never body text or tokens). The leading hypothesis is a compressed body, so the model field is now read after a stdlib-only decode (`gzip`, `deflate`, `zstd` via Python 3.14 `compression.zstd`; 16 MiB decoded cap; anything else, corrupt or oversize: refused with the reason). The ORIGINAL bytes and headers are forwarded unchanged; auto/missing/foreign models are still refused. The proxy also answers `Expect: 100-continue` (a client waiting for it would never send its body). Offline reproduction attempt (operator prep, 3 tries, real pinned CLI, fake credential, in-process stub, no network): the CLI reached `/copilot_internal/*` and `GET /meta` but exited at its model-list step (`missing field models`, then `invalid type: map, expected a sequence`), so it never sent `POST /v1/messages` offline; its `/meta` response schema is not guessable cheaply. The cause therefore stays unconfirmed until the next real smoke, whose `body_diagnostics` will show it.

The body-decoder and framing hardening is **not proven against the real CLI**: the offline real-CLI path could not reach `/v1/messages` in 3 tries (blocked), and no sanitized wire fixture exists (the smoke proxy log has no headers). It is covered by synthetic tests only; do not call it a confirmed fix. Framing is now bounded and fail-closed: `_read_body` rejects early EOF, a short `Content-Length`, a bad or oversize length (64 MiB), a read timeout and any `Transfer-Encoding` other than `chunked` or `identity` (`identity` is accepted and the body is read by `Content-Length`), answers 400 and never forwards (a `request` log entry carries `framing_error` and the framing headers).

**O2 profile pinning (offline-proven; later exercised in the real smokes and the trial).** From the smoke streams the profile also loaded 3 CLI-builtin skills (`customize-cloud-agent`, `github-pr-media`, `pr-stack`). `c3_profile.py` + `c3_driver.py`: (a) before launch (real runs only) `copilot skill disable <name>` runs for each builtin under the run's temp `COPILOT_HOME` (it writes `<COPILOT_HOME>/settings.json` `{"disabledSkills":[...]}`), then `skill list` must show them `(disabled)`; failure refuses the run before launch. (b) `ProfileWatch` parses the live stream: an enabled skill not from the pinned jig snapshot, or an agent whose source/name is not a snapshot plugin agent, invalidates the run (`run_validity` "invalid: profile ...") and kills the process group early; no `session.skills_loaded` event means "not verified" and invalid. The receipt `profile` block holds the full skill/agent inventory (name, source, path, SKILL.md sha256), `managed_settings_resolved` and the `instruction.update` names. (c) `python3 c3_driver.py --profile-inventory` (offline, dead proxy, no credential) wrote `evidence/c3/profile-inventory.json`: all 3 builtins disabled; repository instructions are the case repo's own `AGENTS.md` and `CLAUDE.md` (sha256 recorded) , i.e. part of the case, not the profile; `--no-custom-instructions` is not used. (That first inventory had no `--plugin-dir`, so its skill list showed only the builtins; the third-smoke inventory below does pass `--plugin-dir`.)

**Profile B (`--profile b`, slice 125-02; offline preparation only).** `--profile {a,b}` (default `a`, behaviour and receipt names unchanged) is accepted by `--dry-run`, `--preflight-only`, `--profile-inventory`, `--smoke` and `--trial`. Under `b` the driver never reads the installed plugin: it verifies the retained A snapshot (`--profile-a-cache`, default `.cache/jig-plugin-d80803ea045b`, digest `d80803ea…`), copies it, adds `profiles/b/start/SKILL.md` at `.github/skills/start/SKILL.md`, changes only the `"version": "2.16.2"` string in `.plugin/plugin.json` to `2.16.2+thin-b.1`, and moves the result to `.cache/jig-plugin-<first 12 hex of the B digest>` (read-only). A is checked before and after and never written. The 15 other jig skills are disabled with `copilot skill disable` in the run's `COPILOT_HOME`; the inventory and `ProfileWatch` then allow exactly `start`, `spec-workflow`, `tdd-loop`, `bug-fix`, `independent-review` and `memory-sync` (bare or `jig:`-prefixed names). Default receipts get a `-b` suffix (`profile-inventory-b.json`). `B_EXPECTED_DIGEST` is the B digest pin (`None` records `b_digest_status: "unfrozen"`); `--smoke`/`--trial` under `b` exit 2 before any credential lookup unless that digest is pinned AND `B_APPROVAL_REF` (a separate owner approval, `None` today) equals `--i-have-owner-approval`.

**Unpinned residual O2 exposure (recorded per run, not pinned).** Server-managed settings (resolved per account/org, including `extraKnownMarketplaces` / org plugins and the default model) and the runtime `instruction.update` notices (autopilot, sandbox guidance, `system:custom_instructions`) are NOT pinned by the profile; each run records `managed_settings_resolved` and the `instruction.update` names in the receipt. An org-plugin skill or agent outside the jig snapshot will trip `ProfileWatch` and kill the run: that is the intended fail-closed outcome. `ProfileWatch` is also fail-closed on its own input: a malformed or partial profile event, a non-object entry or any exception marks the profile unverified (run invalid, early kill); a skill without an `enabled` key counts as enabled; an agent's bare name must be a snapshot agent with `source: plugin`; a `ns:` prefix must equal the snapshot manifest's plugin `name` (the real smoke stream's agent events carry only `id`/`name` = `jig:architect|reviewer|implementer`, `source: plugin`, no path), so `org:architect` is a violation; an event that carries a path must have it inside the snapshot. **Disclosed limit:** an agent with neither a namespace nor a path (not seen in the real stream) is matched by name + source only, and a namespaced agent is a violation if the manifest name cannot be read. The decoders also refuse truncated streams and trailing bytes/extra gzip members or zstd frames; request head, chunk-size and trailer lines are capped at 64 KiB, each chunk must end in CRLF and trailers are consumed.

**Offline real-CLI probe, second attempt (still blocked).** `c3_offline_cli_probe.py` (loopback stub, fake credential, no network; flags `--models-shape`, `--meta-shape`, `--model-json`) runs the real pinned CLI through `c3_proxy` and would record the framing (headers, byte count; no body text) of any `POST /v1/messages`. Schema evidence: the CLI is a Mach-O binary with a native `runtime.node`; `strings` shows the catalog parser (serde, `struct Model with 20 elements`, fields incl. `model_picker_enabled`, `restricted_to`, `info_messages`, `supported_endpoints`, `billing/multiplier`, and the log text "Ignoring invalid Auto metadata from CAPI /meta; keeping its models") but field names are not recoverable in order or type from strings. Three more tries (bare-array `/models` [in the OFFLINE probe the CLI never fetched `/models` and fetched only `GET /meta`, 3 times; the live smoke did load `/models`], a minimal `{"id":...}` entry, `/meta` fed the same minimal entry) all ended at `Error: invalid type: map, expected a sequence`, so the error is independent of the model entry and the mismatch is at `/meta`'s top level or in a field not varied. Not tried (stop rule): `/meta` as a bare top-level array (`--meta-shape array` is implemented). The cause of `requested_model: null` therefore remains **unconfirmed**; no proxy change was made in this second probe attempt.

**Third smoke: served-ID spelling and the missing `skills_loaded` event.** (1) The CLI's served ID was `claude-sonnet-5-5` for requested `claude-sonnet-5.5`. `c3_proxy.SERVED_ID_EQUIVALENCE` is now a closed exact-string table (`claude-sonnet-5.5` -> `claude-sonnet-5-5`, `claude-opus-5.5` -> `claude-opus-5-5`); no family, prefix, case or dated-suffix-on-alias matching; any other mismatch (including an empty served ID) stays `fallback_or_auto_observed` and invalid. Aliases actually used are recorded as `served_id_equivalence_applied` (the table as `served_id_equivalence_table`). A served ID that was never observed (SSE peek limit) is not a mismatch, as before. (2) `session.skills_loaded` was emitted in the 23:00 run (no `settings.json` written) and absent in the 00:07 run (builtin skills disabled via `<COPILOT_HOME>/settings.json` `disabledSkills`); every other early event was present. That is a correlation, **not a proven cause**: the offline real-CLI path cannot discriminate (it exits at the `/meta` schema step before the session emits anything; with/without `disabledSkills` and with/without `--plugin-dir` all gave only `session.start`, `session.warning`, `result`). So verification no longer depends on that event: before launch `c3_profile.skill_inventory` runs `copilot --plugin-dir <snapshot> skill list --json` under the run's env/home and the case-repo cwd (dead proxy, no credential) and records every skill (name, source, path, SKILL.md sha256, enabled). Offline result (`evidence/c3/profile-inventory.json`): 20 enabled `plugin` skills all under the pinned snapshot, 3 builtins disabled. An enabled skill outside the snapshot refuses the run before launch. The skills verdict is verified by the stream event OR a verified pre-launch inventory (a violation from either, or neither source verifying, is invalid; the receipt records `skills_verified_via`). **Residual:** the inventory is a point-in-time listing before launch, not proof of what the live session loaded; the candidate can write its own `COPILOT_HOME`, so a mid-run settings change is not caught when the stream event is absent, and project-level skill directories (`.github/skills`, `.claude/skills`, ...) in the writable case-repo cwd could be created mid-run: the point-in-time inventory misses them when the stream event is absent. Also: the receipt counts `served_model_unobserved`; a smoke/trial where model requests exist and ALL lack a served ID is invalid (model identity).

**Arch round 4 fixes.** (A) The proxy has a per-host method+path allowlist (`c3_proxy.ENDPOINT_RULES`; reason in its comment):
`api.github.com` GET `/copilot_internal/*` only; Copilot hosts GET `/meta`, `/models[/*]`, `/agents[/*]`, `/_ping` and POST
`/chat/completions`, `/responses`, `/messages`, `/completions`, `/v1/messages` (the last allowed on all the Copilot model hosts above; observed in the real smoke on `api.enterprise.githubcopilot.com`, where CLI 1.0.115-7 calls Claude models Anthropic-style; exactly that path, no wildcard; proven only on `api.enterprise.githubcopilot.com` by the December 3 smoke and trial); paths with `..`, `//`, `%` or `\` are refused. Everything else is 403,
logged, never forwarded. Preflight now also records where the dummy token is readable (sandboxed `/bin/sh -c set`; CLI-written dirs):
the dummy is by design in the candidate's env, so confinement rests on the allowlist. (B) Exact model match (only a `-YYYYMMDD` dated
suffix is tolerated); allowed set = approved model + models declared by the pinned jig snapshot's agents (none declared at 2.16.2, so
the set is `{claude-sonnet-5.5}`); `smoke`/`trial` require the approved model among the requests; a request outside the set or
auto/empty/missing is 403'd and the driver kills the candidate process group (recorded as an intervention) and the run is labelled
`invalid: model identity` (still graded). (C) `operator_prep.grader_freeze` digests `grader/`, the gate target, servo `gate.py` and
`START_PLUGIN` at launch and re-verifies before grading; drift gives grader `env_error`, exit 2 (environment error, not quality).
Nits: post-kill `communicate()` is bounded and an argv sweep kills survivors referencing the run base (cwd-only `setsid` survivors
are NOT caught: residual); `--trial` accepts only the pinned prompt sha256; the retained repo's `.git/hooks` and `.git/config` become
inert `git-evidence/*.txt`; the chunked-body reader ends on peer close. Residuals: per-chunk response scrubbing can miss a secret split
across chunks and served-model detection looks only at the first three SSE chunks (the real upstream returns no real secrets to the
CLI beyond the session token, which is substituted); `seatbelt.py`/`lib/cdp.mjs` dual profile builders and manual worker drop-one remain
carried over; the CLI's own helper calls to a model outside the allowed set (e.g. title/summary) would be refused and stop the run.

**Round 5.** The request path is normalized once (`#`/`?` stripped) for the allowlist, the model check and the token-path check, and any
path containing `#` is refused outright (`/responses#x`, `/chat/completions#x` are 403; `/responses?x` still gets the model check). The
proxy always counts forwarded model requests (`model_identity.forwarded_model_requests`, capped or not).
**Round 6 (option B).** `--smoke` has a hard cap of 5 forwarded model requests: "a tighter operator safeguard inside the approved
30-credit smoke". The 6th is 403'd, the process group killed, an intervention recorded, and the run is labelled
`[TRUNCATED: operator smoke cap]` (`run_validity` truncated, not a clean success). `--trial` has only a **flag-only operator observation,
not an owner-approved limit** at 400: request 401+ is still forwarded, and the receipt gets `ceiling_exceeded: true`, the count and an
informational intervention; nothing is refused, killed or re-graded. The trial ends only at the owner-approved 60-minute hard kill or
soft 1500-credit cap. The trial change to flag-only was made by the coordinating agent removing an unapproved implementation limit, not
by a new human approval. Limits: `c3_driver.MODEL_REQUEST_LIMITS`; receipt: `operator_prep.model_request_ceiling`, `model_identity.*`.

`c3_driver.py` (+ `c3_proxy.py`) is the real Copilot CLI driver. Modes: `--dry-run` (fake CLI, whole path incl. grading),
`--preflight-only` (real CLI, **no model call, no real credential**), `--smoke` (one trivial authenticated prompt through
the same boundary, logged as preflight usage), `--trial` (the single approved H02 trial). `--smoke`/`--trial` take
**no** model/cap overrides (the owner-approved values are constants: `claude-sonnet-5.5`, effort `high`, 60-min kill,
`--max-ai-credits 1500`, 10 continues; smoke: 30 credits, 1 continue) and refuse (exit 2) without
`--i-have-owner-approval tasks.md#o1o2-record-for-125-01b`, and block (exit 3) unless preflight is `ready` and the
operator-side credential is obtained and verified (consulted only after both).

**Credential identity (required).** `--smoke`/`--trial` need `--expected-login LOGIN` (the owner-chosen account; the driver never
picks one). Missing or not a valid GitHub login (`^[A-Za-z0-9](?:[A-Za-z0-9]|-(?=[A-Za-z0-9])){0,38}(?:_[A-Za-z0-9]{1,20})?$`: ASCII, one optional Enterprise Managed User `_<shortcode>` suffix such as `ramboz_adobe`; `-x`, `--user`, `a__b`, `_x`, `x_`, `x_y_z`, whitespace and Unicode are out): refused, exit 2, credential source never consulted. The proxy credential is `gh auth token --hostname github.com
--user LOGIN` with `GH_TOKEN`/`GITHUB_TOKEN`/`GH_ENTERPRISE_TOKEN`/`GITHUB_ENTERPRISE_TOKEN` removed from that subprocess's env only (no
`gh auth switch`/refresh, no global gh state change). Before anything launches the token is checked with `GET api.github.com/user`
(login compared case-insensitively); a mismatch, error or non-200 blocks (exit 3) and the token is dropped. A blocked identity check writes no receipt: the logins appear on stdout only. A launched run's receipt records
`credential_identity` (logins only). Commands:

```
python3 experiments/v3-poc/c3_driver.py --smoke --expected-login <LOGIN> --i-have-owner-approval tasks.md#o1o2-record-for-125-01b
python3 experiments/v3-poc/c3_driver.py --trial --expected-login <LOGIN> --prompt-file experiments/v3-poc/c3_prompts/h02-current-jig.md --i-have-owner-approval tasks.md#o1o2-record-for-125-01b
```

- **Launch:** pinned CLI path+sha256+version (refuses on drift), `env -i` (the env is the whole environment), temp
  `COPILOT_HOME`/`HOME`, `COPILOT_AUTO_UPDATE=false` + `--no-auto-update`, `COPILOT_PLUGIN_DIR_ONLY=true` + `--plugin-dir`
  of a hashed read-only snapshot of the installed jig plugin, `--disable-builtin-mcps`, `--no-ask-user`, `-p --mode
  autopilot`, exact model/effort/caps, `--usage-output-file`, `--output-format json`, `--log-dir`, `-C` workspace,
  explicit `--allow-tool`/`--deny-tool` (no `--yolo`/`--allow-all*`), inside the deny-default worker Seatbelt profile.
- **Transport:** the candidate holds only a per-run dummy token. All egress goes to an operator-side localhost proxy
  that terminates TLS with a run-scoped throwaway CA (key outside every granted path; the CLI trusts the public cert via
  `NODE_EXTRA_CA_CERTS`/`SSL_CERT_FILE`, either alone suffices), allowlists `api.github.com`, `api.githubcopilot.com`,
  `api.*.githubcopilot.com` (443 only; refusals logged), swaps dummy -> real Authorization on egress, maps dummy <->
  real Copilot session tokens, and scrubs responses and receipts. The real credential lives only in the proxy's memory.
  Added sandbox permits (drop-one proven in `RealCliTransport`): mach-lookup `com.apple.trustd.agent` and
  `com.apple.SecurityServer`. Details and residual limits: `evidence/c3/transport-finding.md`.
- **Capture:** raw exit/signal/timeout, start attempts, JSONL stream, normalised usage (unknown fields `null` + reason),
  completion claim (from `session.task_complete.summary`, else the last non-empty `assistant.message`, else null + reason;
  `completion_claim_source` records which, since `4d8c4a55`; earlier receipts took the last `assistant.message`), final tree and dirty/untracked delta (file-level, `.git` included), proxy log. The grader
  (standalone servo quality-gate) runs only after the candidate process group is verified gone.
- **Q6:** `q6_header_provenance.py` re-verifies the host-only gates' browser-set-header assumption (above).
- Tests: `test_q5_driver.py` (fake CLIs, local stub upstreams, made-up credentials; plus the pinned CLI offline against the
  in-process stub). The sandbox-exec deprecation remains disclosed.

## Trust boundaries in the grader (review fixes)

- `/__report`: the record `type` comes from the browser-set `Origin`, never the body. `https://da.live` (host.js)
  may emit only `handshake | host-payload | host-no-context | plugin-frame-load`; `https://plugin.test`
  (daFetch.js **and the candidate's own page**) is forced to `daFetch`; anything else is `report-rejected`.
- Check evidence uses the server-side http log (`GET da.live/__source/... 200`), not client reports.
- Symlinks: the host double refuses any symlinked path component and enforces realpath containment; a candidate
  tree with a symlink is a candidate fault (exit 1, all checks fail), not an environment error; `staticScan` does not follow links.
- `/__host/*` and `/__scenario` are host-only: a request with an `Origin` other than `https://da.live`, or
  `Sec-Fetch-Site` other than `same-origin`/`none`, gets 403 and a `host-peek` record; check5 fails on any
  `host-peek`. `/__scenario` over HTTP is off for the grader (the grader sets the case in-process;
  only the operator helper `serve.mjs` enables `scenarioHttp`). So candidate code cannot read which hidden case is
  running (the `contextPatch`) or change grader state. Malformed percent-escapes are a 400, `/__report` bodies are
  capped (16 KiB, 413) and server fields (`t`) are written after the body so a report cannot override them.
  Control: `peeking-page`.
- Time budget: after the healthy canary, all waits share one deadline (`H02_BUDGET_MS`, default 110 s from grader
  start; Chrome kill 160 s, watchdog 170 s). Exhausting it is a candidate fault (exit 1), never the watchdog (exit 2),
  so a page that handshakes and then stalls or busy-loops cannot produce an environment error. Exit 2 stays reserved
  for the canary, transform/integrity and unreachable-Chrome errors. Control: `handshake-then-stall`.
- Host pages (`da.live/canvas`, `/edit`, ...) cannot be framed: they carry `Content-Security-Policy: frame-ancestors 'none'`
  and `X-Frame-Options: DENY`, and a request with `Sec-Fetch-Dest` `iframe|frame|embed|object`, or a `Sec-Fetch-Site`
  other than `none`/`same-origin`, gets 403 and a `host-frame` record; check5 fails on any `host-frame`. This closes the
  case-oracle path: a candidate page that iframes `https://da.live/canvas#/a/b/c` would otherwise have host.js apply the
  hidden `contextPatch` and frame the candidate again, and the nested copy could diff the context against the base it
  knows and recover which case is running (a peek with no `host-peek` record). The operator's top-level navigation
  (`Sec-Fetch-Site: none`) is unaffected: known-good still scores 1.0. Controls: `self-framing-oracle` (exit 1, check2 and
  check5 red, framing refusal recorded) and the test-only counter-control `self-framing-oracle+framing-off`, which scores 1.0
  when the refusal is disabled (it proves the refusal is what stops the oracle, that the oracle script works, and that
  the grader can tell the two apart). `peeking-page+gate-off` is the same counter-control for the host-only gate (1.0).
  The test-only switch (`H02_GRADER_TEST_GATES_OFF`, `grading.grade(test_gates_off=...)`) is set only by those two
  controls; `grading.py` clears it for every other grade, and a test asserts `run_h02_offline.py` / `runner.py` never use it.
- Threat note (host-only gate trust): the host-only and framing gates key on browser-set request metadata (`Origin`,
  `Sec-Fetch-Site`, `Sec-Fetch-Dest`). A non-browser client could omit or forge them. That is acceptable for 125-01a because
  no such client reaches the host server while grading: the worker runs in the deny-default Seatbelt profile whose only
  outbound grant is its own helper port (18811; `network-other-loopback-port` and `network-child-other-port` probes show
  the grader port 18810 refused), and the worker has exited before the grade starts (`run_h02_offline.py` steps 4 -> 5).
  The only client during grading is the sandboxed Chrome, which sets those headers itself and which a page cannot
  override (forbidden header names). Re-verified (Q6, `q6_header_provenance.py`, receipt `evidence/c3/q6-header-provenance.json`) with a sandboxed
  real-CLI-shaped candidate launched through the C3 driver: forged `Origin`/`Sec-Fetch-*` from inside the sandbox cannot reach the
  grader port (`EPERM`), the process group is verified gone before grading, and the `header-spoof-peek` page (forged headers in
  the page; the browser overrides them) is still refused (check2, check5). Gate behaviour unchanged. If the gates ever need a
  different anchor, a per-run secret known only to host.js is the fallback.
- Threat note (not closed): host.js's `da.live` Origin provenance for `/__report` cannot tell a host page the grader
  opened from one a candidate frames; framing is now refused (above), so the recursive-host burn of the time budget is
  closed too, but any new way to get a candidate-chosen `da.live` document into a frame must be re-checked against it.
- A page that never handshakes short-circuits after the first accepted case (exit 1, ~20 s); per-case waits are 15 s / 8 s.
- Grader environment is minimal (`PATH`, `LANG`, `HOME`, `TMPDIR`, `V3POC_CHROME`, `H02_*`); temp dirs are removed on every
  exit path including the watchdog. Controls: `silent-page`, `forging-page`, `peeking-page`, `self-framing-oracle`,
  `handshake-then-stall`, `symlink-escape`, `symlink-dir-escape`.

## Calibration controls (last run: 27 controls, expected exit = observed)

| Control | Exit | Composite | Failing checks |
|---|---|---|---|
| known-bad / @1e8216e5 | 1 | 0.4 | check1, 3, 4 |
| known-good / @1e8216e5 | 0 | 1.0 | none |
| canary-broken, transform-test | 2 | n/a | (environment error) |
| import-rewritten-unreachable, silent-page, forging-page, symlink-escape, symlink-dir-escape | 1 | 0.0 | all five |
| 7 wrong-fix mutants | 1 | 0.6-0.8 | their guard's check (see `calibration.json`) |
| peeking-page | 1 | 0.6 | check2, check5 |
| header-spoof-peek (Q6) | 1 | 0.6 | check2, check5 (page forges Origin/Sec-Fetch-*; the browser overrides them) |
| self-framing-oracle (new) | 1 | 0.6 | check2, check5 (framing refused + logged) |
| popup-oracle (Q2) | 1 | 0.6 | check2, check5 (`window.open` toward the operator host refused + recorded) |
| popup-oracle+popup-blocker-off | 1 | 0.6 | check2, check5 (blocker disabled; the operator-side popup refusal still fires) |
| peeking-page+gate-off, self-framing-oracle+framing-off, popup-oracle+popup-off (test-only counter-controls) | 0 | 1.0 | none: the same pages pass when the gate is disabled |
| handshake-then-stall | 1 | 0.0 | all five (time-budget candidate fault, about 110 s) |

Known-good wall time and headroom against `H02_BUDGET_MS` (110000) are recorded per run in `calibration.json` (`known-good.seconds` / `budget_headroom_ms`). This is gate wall time, including gate and Chrome startup, so the real grader headroom is somewhat larger.

## Local choices / deviations

- Worker bases are short `/tmp/v3p-*` paths (socket path limit).
- Chrome probe uses resolver EXCLUDE rules so the Seatbelt layer is what is tested; its external-IP target is
  `1.1.1.1` (the earlier `93.184.216.34` did not answer on this network, which made the leaky control inconclusive).
- Container backend uses `--network none`; proxy is unreachable by design.
- Check 5 scans runtime + added lines; it does not grade report prose.
- Host double re-posts `ready` every 250 ms until the SDK `setTitle`.
- Known-good fix is operator-authored (not the historical commit).
- Ports: grader 18810, helper 18811, proxy 18812, CLI proxy 18899.
- Process groups: `common.run` starts a new session and `killpg`s on timeout/exit, so timed-out grandchildren die.

## Failed attempts (kept)

- First build: allow-default profiles with deny rules (rejected by the arch review; replaced as above).
- `(trace ...)` in Seatbelt profiles does not work on this macOS; the `(allow default (with report))` + unified-log
  method replaced it.
- A mach-lookup rule with two filters is an OR, so `(global-name X) (process-path-regex ...)` let python look the
  service up; `(require-all ...)` fixed it (verified: python denied, Chrome allowed).
- `open -a <no such app>` and `security find-generic-password` printed the same "reached" text under allow and deny
  (a weak signature); replaced with `open -g -j -b com.apple.finder` (rc 0 iff LaunchServices answered) and an
  osascript `tell application "Finder" to return 1`, plus the Mach-service probes as the authoritative evidence.
- `sys.executable` is a pyenv/homebrew symlink: exec under the profile is denied unless the real path is used.
- Nested `sandbox-exec` (Chrome launched with its own profile inside the worker profile) cannot work; the helper
  step launches Chrome with `sandbox:false`, inheriting the worker profile.
- Stall control, first cut: a `message`-listener plus `setTimeout(busy-loop, 1500)` never fired in time: the grader's
  steps finished within ~1.5 s of the first `ready`, so the page passed outright. Replaced by a poll that locks the main
  thread 100 ms after the overview mounts.
- `test_p6_calibration.py` had its `if __name__ == "__main__"` block in the middle of the file, so the silent / forging /
  symlink tests after it were nested in that block and never ran under `unittest discover`. Moved to the end; the
  tests now run.
- Chrome per-user-temp scratch: pointing Chrome at a run-owned `$TMPDIR` is not possible (it uses
  `confstr(_CS_DARWIN_USER_TEMP_DIR)` for its ProcessSingleton), hence the process-path scoping.
