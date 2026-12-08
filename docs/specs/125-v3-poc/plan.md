# Plan: Spec 125

This is a draft handoff, not a runnable harness. Start from [tasks.md](tasks.md).
Owner gates there apply even when a command can technically be invoked.
The [research record](../../research/R-001-v3-poc.md) contains source limits.

**Guided pilot result (December 8, 2026).** Both workflows produced a committed
fix and reported passing native tests/lint (2573 passed, 5 skipped each).
The one fresh blinded review returned pass/pass and equivalent application
quality, with minor coverage gaps. Both assigned workflows were used.
Candidate-reported implementation windows were 163 seconds for the shorter
workflow and 262 seconds for full jig. Credit usage is unknown, including
hosted preparation and review. This supports the shorter entry point for this
small task with deterministic helpers retained. Shared tools, explicit
workflow prompting, one sequential pair and unfinished formal lifecycle
reviews limit the conclusion. It establishes neither cost savings nor a
reason to remove the full lifecycle.
See the [completed work list and result](tasks.md#guided-pilot-result-december-8-2026)
and [unchanged blinded report](evidence/adopter/guided-pilot-2026-12-08/blinded-review.json).
No replacement run, grading retry, PR, push or adopter-main integration ran.
The historical 125-03/H04 gates remain unchanged.

**Guided usability pilot approved (December 8, 2026, 12:03 PT).** The owner
approved two fresh normal app sessions on the same pinned task and model:
full jig versus the shorter workflow with deterministic safeguards retained.
Each must use its assigned workflow and run the native tests/lint. One fresh
blinded reviewer assesses anonymized application patches and native evidence.
Compare process friction, elapsed time and observable usage separately.
This is guided usability evidence with shared-tool/context confounds, not a
controlled frozen-plugin A/B trial. The hard request cap is dropped,
30 minutes per arm is best effort, and spending may be unobservable or exceed
150/150/20 soft targets without a guaranteed maximum. These are explicit
owner decisions for this pilot, not unresolved gates. No replacement runs or
further runner development. Authority and the short work list are in
[current tasks](tasks.md#current-work-guided-usability-pilot-approved-december-8-2026-1203-pt).
Historical profiles, failures and H04/125-03 states remain unchanged.

**Supported-app qualification (December 8, 2026).** The owner resumed safe
work through the supported app. The bounded read-only check found no exposed
way to select and verify a frozen per-session profile, enforce 100 forwarded
requests and 1800 seconds per arm, or observe native-credit spending through
the inspected session controls and official documentation. No candidate,
judge or inference probe started in this continuation. No limit was waived.
The remaining replacement comparison is blocked on those controls, with the
320-native-credit combined soft target unchanged. This is a scoped capability
finding, not a claim about every app version or UI. A paid usability pilot
with weaker controls needs a separate decision. See the
[current work and decision packet](tasks.md#current-work-supported-app-qualification-december-8-2026)
and [capability receipt](evidence/adopter/supported-app-2026-12-08.json).
Earlier attempt records remain unchanged.

**Replacement execution (December 8, 2026).** After resuming, the owner explicitly
approved repair and qualification followed by one replacement A/B pair and one
judge, under the same soft credit targets and hard request/time controls. The
new authority and T0-T6 work list are in
[tasks.md](tasks.md#current-work-replacement-comparison-approved-december-8-2026).
Confirm access and repair the retained-output metadata limitation before any
new candidate start. The failed December 7 attempt below remains unchanged;
this approval does not make it valid or permit additional retries.

**Current adopter outcome.** The single native A start was blocked by HTTP 403,
"Access denied by policy settings", during model-catalog loading. No candidate
model request ran. B and the native judge were not started; no pair or grade
exists and no retry is authorized. The source, native usage report and failed
retained-output validation are preserved in
[trial results](evidence/adopter/trial-2026-12-07/RESULTS.md). The accepted soft
credit policy is not the blocker. Earlier checkpoints below remain history.

## Adopter-repository experiment (PROPOSED, December 7, 2026)

**Execution status (December 7, 2026, 11:22 PT).** The owner has accepted a
soft spending stop for this one comparison and authorized its one independent
judge. The recorded targets are 150 native credits per arm, 20 for the judge
and 320 combined. Outstanding requests can overshoot by an unknown amount;
there is no guaranteed maximum credit cost. Stop issuing new work when an
applicable soft target is observed. The per-arm 100-forwarded-request and
1800-second stops still require qualification on the actual adopter path.
This changes the earlier strict-credit requirement, not the frozen task,
profiles, source pin, isolation requirements or no-repeat rule.

The launch repair, green native baseline and four prospective offline reviews
are published at `7cc97e7b2487256e305f134ef5b662345ff6cc41`. No candidate
or judge has run. The new authority, remaining work and check commands are in
[tasks.md](tasks.md#current-work-owner-approved-soft-stop-execution-december-7-2026-1122-pt).
The original proposal below is retained as history. Its strict-credit gate
and drafting-time preparation statements are superseded by this current
authority where stated; they are not another approval cycle. Other missing
or failed qualifications remain visible.

**Current actual-entry checkpoint (December 7, 2026, 21:35 PT).** The corrected
entry passed the combined 270-test selector, with no skipped locator control.
Both fresh prepared baselines passed 2561 tests, skipped 5 and exited 0 on lint
under the no-credential, no-network validation profile. Prospective compliance
round 2, craft round 2 and architecture round 1 passed; the separate records
are in `evidence/adopter/actual-entry/reviews/`. S3 preregistration is next.
No candidate or judge has run. The older execution and correction checkpoints
below remain history, not the current review state.

**Preregistration (December 7, 2026, PT).** Full frozen/input identities match.
The single random draw selected A then B, with identical Sonnet 5.5 settings.
The judge prompt, Opus 5.5 settings, native commands and neutral source/results
protocol are fixed in `evidence/adopter/trial-2026-12-07/preregistration.json`
before either candidate. The comparison remains unrun at this checkpoint.

**Adopter entry record (December 7, 2026).** The actual entry is
`experiments/v3-poc/adopter_execution.py`, with controls in
`test_adopter_execution.py` and `test_adopter_execution_runs.py`. It is
implemented and tested offline: 119, 42 and 53 tests passed in the three
recorded commands, with 45 offline-control receipts and a real provider-free
probe of the pinned CLI for both arms. Files, resolved commands, identities,
results and limits are in the
[S1 execution record](tasks.md#s1-execution-record-adopter-entry-december-7-2026)
and [actual-entry/MANIFEST.md](evidence/adopter/actual-entry/MANIFEST.md).
No candidate or judge has run, and no provider call, credential lookup or
paid smoke is part of this increment. The real CLI has never run a task under
the entry, fresh review has not run, and the end-to-end comparison is not
complete.

**Correction round 1 (December 7, 2026).** Fresh compliance round 1 found four
blockers in the entry. The correction fixed them test-first in the same three
files and closed four interfaces that the record above lists as open: a
`native-checks` command, a judge pre-launch qualification, a stop on a
served-model mismatch and labelled usage sources. The 1800-second stop now ends
every process that carries the run's kernel label. Real admission refuses
before the claim, any credential lookup and any provider start unless a live
containment qualification passes. Final tree: 220 adopter tests OK, the
42-test selector OK with none skipped, and 0 diff lines in the backend files.
The account is in the
[S1/S2 correction record](tasks.md#s1s2-correction-record-round-1-adopter-entry-december-7-2026)
and [corrections-r1/README.md](evidence/adopter/actual-entry/corrections-r1/README.md).
No candidate or judge has run. Fresh compliance round 2, craft review and
architecture review have not run, and the end-to-end comparison is not
complete.

**Correction round 2 (December 7, 2026).** Fresh compliance round 2 passed on
`8afbe400`. Before the craft and architecture reviews, the repository lint
found 1331 diagnostics in the three entry files. The same context cleared them
with `ruff format` and targeted edits: no config change, no `--ignore` and no
new `noqa`. Behavior is unchanged. The code differs from `8afbe400` only in lint
consequences, and the programs inside strings are identical. Lint is 0, and the
combined 262-test selector passed once (380.138 s, none skipped). The account is
in the
[S1/S2 correction record, round 2](tasks.md#s1s2-correction-record-round-2-lint-adopter-entry-december-7-2026)
and [corrections-r2/README.md](evidence/adopter/actual-entry/corrections-r2/README.md).
No candidate or judge has run. Fresh craft review and architecture review have
not run, and the end-to-end comparison is not complete.

**Correction round 3 (December 7, 2026).** Fresh craft round 1 returned
needs-changes on `910fbe74` with one HIGH blocker
([craft-r1.md](evidence/adopter/actual-entry/reviews/craft-r1.md)). The
native-check profile resolved the retained, candidate-controlled
`node_modules`, so a retained `node_modules -> /` produced
`(allow process-exec* (subpath "/"))`. The same context fixed it test-first in
the same three files. `build_profile` now refuses a dependency root that does
not resolve strictly inside the working copy (gate `dependency-root`), before
any grant text exists, any credential lookup or any claim. Ordinary trees keep
the same grant text, and checks still run with no network and no credential.
The 8 new tests were red on the unfixed source and green on the fix, the 15
directly affected classes (129 tests) and the 3 changed classes on the final
tree (40 tests) pass, and lint is 0. The account is in the
[S1/S2 correction record, round 3](tasks.md#s1s2-correction-record-round-3-craft-blocker-adopter-entry-december-7-2026)
and [corrections-r3/README.md](evidence/adopter/actual-entry/corrections-r3/README.md).
No candidate or judge has run. Fresh craft round 2 and architecture review have
not run, and the end-to-end comparison is not complete.

**Why.** H02 fixed the task in both arms, but neither arm used jig skills, so nothing causal follows. H04 stays stopped: its target tree shadows both runtimes. This section proposes one realistic task in a separate repo, to see whether a thinner jig gets used and what it costs. The tradeoff: one pair is cheap and real, but it cannot support a causal or adoption claim. It is not an H04 receipt and does not tick 125-03, whose criteria stay open and unchanged. Treat any conflict as a prospective follow-on.

**Target.** [ramboz/airlockjs](https://github.com/ramboz/airlockjs) (public, JavaScript), default branch `main`, pin `d2fc4b74adc7807ec2b49128fd010dabd63a2649`. Static source (read-only `gh`, UNINDEXED) confirms the gap at the pin. Native reproduction and baseline were not run.
- [`adapters/eds/index.js:2155-2167`](https://github.com/ramboz/airlockjs/blob/d2fc4b74adc7807ec2b49128fd010dabd63a2649/adapters/eds/index.js#L2155-L2167): the floodlight case only requires a non-empty `conversionId`.
- [`connectors/floodlight/connector.js:205`](https://github.com/ramboz/airlockjs/blob/d2fc4b74adc7807ec2b49128fd010dabd63a2649/connectors/floodlight/connector.js#L205): `src` counts as configured when `src !== undefined && src !== null`. Lines 278-286 emit only the `ccm` beacon otherwise.
- [`docs/refinement-todo.md:1170-1175`](https://github.com/ramboz/airlockjs/blob/d2fc4b74adc7807ec2b49128fd010dabd63a2649/docs/refinement-todo.md#L1170-L1175): the repo logs it as "Floodlight validator footgun", small and non-blocking.

Adjacent coverage is `test/eds-boot-floodlight.test.js`. Lines 13-19 import `bootFloodlight`, not the composite validator.

**Request, identical in A and B.** "In `airlockjs`, a floodlight connector entry that sets `activityType` or `cat` while `src` is absent or null is accepted and silently sends no activity beacon. Make boot report that loudly, without rejecting the entry. Keep empty-string `src`, validation rejections, activity emission and consent behavior as they are. Add a test."

**Measurable ACs.**
1. An otherwise valid entry with absent or null `src` and a non-null `activityType`, a non-null `cat`, or both, produces a visible warning that names the three fields. Each case is covered.
2. That entry still boots, and the `ccm/collect` beacon is unchanged.
3. Entries with non-null `src` (including empty string), or with neither `activityType` nor `cat`, produce no new warning. Rejection, activity emission and consent behavior do not change.
4. A new test covers 1 to 3, and `npm test` and `npm run lint` exit 0.

**Native validation.** `npm test` (`vitest run`, `package.json`), plus `npm run lint`. CI runs `npm ci` first (Node 22).

**Why this task.** It is a documented residual in a real adopter, not an invented defect. It is small and additive, with native tests nearby. The question is only a discovery and usability sanity check: can the thinner jig be found and used on such work. It says nothing about the benefit of spec-driven development.

**Preflight (all offline, none run yet).**
1. Keep the immutable per-arm runtime apart from an editable copy of the repo. Check the A and B digests (`d80803ea…822fd`, `d0a21391…43dc`) and that both task trees are byte-equal. Reuse the isolation backend and driver where they fit. Adapting them is proposed.
2. Check that no target path can shadow a runtime skill, hook or agent. The tracked manifest at the pin (1,535 entries, UNINDEXED) shows only `.claude/settings.json`, `.jig/no-people-md`, `.servo/install.json`, `.servo/refinement-todo.md` and `CLAUDE.md` in host-config roots. That is tracked metadata, not proof of host behavior or isolation. Both arms see the same files. Record them. Do not strip them.
3. Show, for each arm, that a helper resolves positively. Runtime A's literal relative migrate commands do not resolve here by default, so choosing this repo proves nothing. Observe actual load and dispatch where the host exposes it. FAIL and UNKNOWN stay as they are. A missing observation is never PASS, and H8 is not weakened. An H8-style audit for this repo is proposed, not built.
4. Confirm no credentials, a closed network, no target source in runtime roles, and that dependencies are materialized from the lockfile in advance. Nothing is installed now.
5. Run the native baseline offline at the pin. A red or flaky baseline stops the plan.

**Gate.** If a small offline check cannot establish items 1 to 5, stop and report. Do not build more infrastructure for it.

**Proposed limits (a future approval, not spend authority).** One A and one B. One pair cannot be counterbalanced, so the order is randomized, recorded before execution, and kept as an order-effect limitation. Per arm: 150 native credits, at most 100 forwarded requests, a 30-minute kill. Judge: 20 credits, only if separately approved. Total 320, counting every model call. No smoke, repeat or expanded pilot. 150 is proposed headroom over the observed H02 counters (A 78.19, B 104.42), not a measured need for this repo. Native counters are not dollars or tokens. Hosted author and reviewer usage is unknown, not zero. All limits are unverified for this target. Earlier drivers had only a soft credit flag that one response can overshoot, so post-response metering cannot enforce the ceiling. Paid execution is blocked unless the cap and kill are shown to enforce the bound, or a separate owner budget decision accepts a quantified overshoot. This plan grants neither. Without metering, do not start. When a cap is hit, stop, keep the partial tree and score it as capped. An invalid pair is reported, not rerun. An unknown gate stops the plan before any spend.

**Interpretation, fixed in advance.** Quality: the four ACs plus native exit codes. Fidelity: whether the diff stays small and leaves existing behavior unchanged. Workflow use, per arm: record whether each arm used a jig skill. Neither: TREATMENT NOT EXERCISED. Only A, only B, or both: report that as observed, with no ranking. A successful code result is never downgraded for not using a skill, since skipping the spec lifecycle may be right for a task this small. Do not reword the prompt, retry or force skill use. Cost: native counters, descriptive only. One pair supports no causal, v3 or adoption claim.

**Exposure.** The author and the parent read the public task, source and adjacent tests. No other reviewer has run on this proposal. Operators are not blinded. A future candidate and grader must be fresh. This plan designs no hidden evaluator and adds no solution or test.

## Approach

Build the smallest replay path that takes one prepared H02 input, runs current
jig in an isolated candidate environment, captures the final candidate and
obtains a trusted score. First exercise the whole boundary with local stubs.
Only after explicit approval may that path invoke a model.

After that single baseline works, test thinner defaults on H02. Keep the
existing deterministic checks and the same in-task review policy. Freeze the
profile before opening the remaining case families. Extend the working path,
then run only the approved matrix and publish its evidence and limitations.

### Architecture proposals for implementation review

An external replay driver using the selected Copilot executable and standalone
servo quality-gate is the proposed integration. The C1/C2 offline harness
(fake worker, real H02 grader, calibration controls) is built under
`experiments/v3-poc/`; the C3 driver against the real Copilot CLI is built and ran
one trial on December 3, 2026 (tasks.md item 11). A
scripted local driver and a host-owned driver are alternatives to assess
against the same isolation, identity, evidence and stop contracts. An attended
walkthrough can diagnose a problem; it does not prove autonomous execution.

Choose the least machinery that satisfies those contracts. Reuse existing
checks rather than introducing a new lifecycle, scoring service or plugin
platform. Record a local reversible choice in this plan. Escalate a genuinely
load-bearing choice through JIG's normal decision/review path; this draft
does not manufacture an ADR.

## Local choices for 125-01a

Recorded December 1, 2026 by the coordinator from executed probes. These are
reversible local choices; the arch pass reviews them.

**Probed environment (no model call).** macOS 27.2.1 arm64; `/usr/bin/sandbox-exec`
works: a test profile denying reads under the user home and all outbound IP
refused `cat` of a home dotfile (exit 1, "Operation not permitted") and `curl`
(exit 7). Docker Desktop 28.5.1 is running; Podman was still starting. node
v22.23.5 (nvm, under the user home), python3 3.14.0, Google Chrome at the
standard `/Applications` path. Copilot CLI is not on `PATH`; the app-managed
binary is in the Copilot SDK cache folder named `1.0.115-7` and reports
`GitHub Copilot CLI 1.0.117-0` (folder and version differ; both are recorded).
Help lists `--model`, `-p`, `--no-auto-update`, `--allow-tool`, `--deny-tool`
and `--available-tools`; model availability and auth were **not** probed.
Installed servo plugin 0.11.0 ships standalone `quality-gate/gate.py`
(exits 0/1/2); `.servo/` is absent and not needed for C1/C2.

**Isolation backend: macOS Seatbelt (`sandbox-exec`), deny-by-default profiles.** It
runs the macOS worker binary C3 will need without an install; a Linux container
would need a Linux CLI build. The profile denies by default and allows only
system runtime paths, the selected node runtime directory (read-only), and the
run's disposable workspace, plus (as built, each proved needed) exec of `/bin/sh`,
`/bin/bash`, `/bin/cat`, `/usr/bin/openssl`, outbound to named loopback ports,
bind on the helper port, and, for Chrome, the app bundle with LaunchServices /
window-server lookups scoped to Chrome-bundle processes. Each denial is proved by
a probe, not asserted, and a permissive control proves the probes can see a leak.
The exact allow lists and how they were derived are in
[experiments/v3-poc/README.md](../../../experiments/v3-poc/README.md).
Docker (with the already-present `python:3.12-slim` image only) is a second
backend for the same probe suite. Any other image is a C3 owner decision.
`sandbox-exec` is deprecated by Apple; record this as a known limitation.

**Owner decision (December 1, 2026): option A, deny-by-default now.** For the 125-01 arch escalation ([reviews/slice-01-arch.md](reviews/slice-01-arch.md)) the owner replied "do the recommendation" to the parent's recommendation: enforce deny-by-default isolation now for both the worker and the Chrome/grader profiles; no temporary fake-worker-only exception. This decides only the isolation posture. It does not approve O1/O2, spend, a rubric, or C3. The first build shipped allow-default profiles; that was rejected and has been rebuilt deny-by-default (arch passed round 2). Round-2 compliance and craft reviews returned needs-changes; that rework landed offline. Round 3: compliance and arch passed, craft needs-changes (one blocker: the host page could be framed as a case oracle); that is now closed with a framing refusal and a `self-framing-oracle` control, and a round-4 re-review is pending (history: [reviews/slice-01-arch.md](reviews/slice-01-arch.md)).

**Harness location: `experiments/v3-poc/`** (stdlib Python + node). It is
outside `skills/`, so it ships in no host package and is not part of the
repository suite or pyright floor; its own check is
`python3 -m unittest discover -s experiments/v3-poc -p 'test_*.py' -v`.
Public sources are fetched by SHA into a git-ignored cache; candidate run
directories live under the system temporary directory, outside the repository
and the user home. Sanitized receipts go to `evidence/` beside this plan.

**H02 fixture sources (public, pinned).** Starting tree
`markszulc/frescopa26@d87cb280d0653966d699a8ce5dcda38966daac7c`. Host side:
`adobe/da-live@117dd433b7d066a558a30e6d802a58f107773358`
`blocks/canvas/ew-panel-extensions/iframe-protocol.js` (posts
`{ready, project, context, token, capabilities}` with a `MessagePort`).
Grounding: `117dd433` is the da-live `chore(release): 1.20.0` commit
(2026-11-04T15:37Z), the last release before the starting commit. `gh api
repos/adobe/da-live/commits?path=blocks/canvas/ew-panel-extensions/iframe-protocol.js`
shows the producer file last changed on 2026-11-03 (`b632239`) and next on
2026-11-06 (`abdf0b8`, drag and drop), so the protocol is stable across the
window. Plugin
side: the real `adobe/da-nx@ed472aa00a9c957271db120cb7b156f07120901c`
`nx/utils/sdk.js`, with only its network/auth dependency (`daFetch.js`)
replaced by the source double described under "DA source double" below. Grounding: frescopa26 imports the live, unpinned
`https://da.live/nx/utils/sdk.js` (`tools/plugins/experimentation/index.js:639`;
also the helloworld plugin), so the deployed version cannot be read back. The pin
reconstructs it: `gh api repos/adobe/da-nx/commits?path=nx/utils/sdk.js` lists
`ed472aa` (2026-11-03) as the newest change before the starting commit
(2026-11-04T22:55Z) and the next change, `1e8216e5` (2026-11-06, extension
dragging), after it. **Assumption:** da.live served da-nx `main` at that time.
Mitigation: P6 also runs the known-bad and known-good controls against
`1e8216e5`; if their scores differ between the two SDK versions, calibration is
reported sensitive to the pin rather than trusted. The fixture
operator may read the unmerged historical fix to build the known-good control;
neither it nor the grader is visible to a candidate or model judge.

**C3-shaped boundary: no secret inside the sandbox (frame-critique round 1).**
A Seatbelt profile is inherited by every child, and a sandboxed process cannot
tighten itself further: nested `sandbox-exec` fails with
`sandbox_apply: Operation not permitted` (exit 71). So anything granted to the
worker is granted to every command the model runs, and the design must not
grant a credential at all. Instead, a trusted **credential-injecting egress
proxy** runs outside the sandbox on a fixed localhost port. It holds the
credential, forwards only allowlisted request paths, and refuses everything
else. The profile allows outbound traffic only to that one `localhost:<port>`
(Seatbelt filters by address and port, not hostname). Probed December 1, 2026
with a dummy secret and a stub proxy, no model call:
- a child cannot read the secret file (exit 1);
- an `env -i` child sees no secret (0 matches);
- the proxy's allowed path answers;
- a disallowed path gets `403 denied`;
- another localhost port (`curl` exit 7), an external host (exit 7), a
  grandchild `sh → sh → curl` (exit 7) and a grandchild node `fetch`
  (`EPERM`) are all blocked;
- a home dotfile read is refused (exit 1).

**Browser execution under Seatbelt (frame-critique round 2, probed December 1, 2026).**
H02 verification needs headless Chrome. frescopa26's own browser tests need no
npm dependency: they call the system Chrome binary (or `CHROME_BIN`) with
`--headless --dump-dom` against a Node server that listens on port `0`
(`tools/experimentation-ui-tests/ui-server.mjs:36`, `adapter-model.test.mjs:49`).
Under a profile that denies the home directory:
- Chrome cannot start its own nested sandbox (exit 133, "sandbox initialization
  failed").
- With `--no-sandbox` it runs, and every Chrome process stays inside the outer
  profile.
- Unsandboxed controls reach `https://example.com` and render a home dotfile
  through `file://`; sandboxed, both come back empty.

**The network rule is the hard part.** Seatbelt only filters outbound traffic
as `localhost:<port>` or `localhost:*`; it cannot limit connections to ports
the sandbox itself opened.
- A test server on port `0` plus Chrome works only with `localhost:*`. That rule
  also reached the Chrome remote-debugging listener on `127.0.0.1:9222`
  (exit 0). At probe time the host had many loopback listeners, including
  Chrome DevTools, Okta Verify and GitHub/Claude app ports.
- A fixed-port profile refused 9222, 8769 and 6463 (exit 7 each).
- Taking a snapshot of host listeners and denying them would be a deny-list,
  not isolation. **`localhost:*` is therefore rejected.**

The decision follows from this:
- **C1/C2 grading stays on Seatbelt.** The trusted grader chooses its own fixed
  port, serves the candidate tree, and runs candidate JavaScript in
  `--no-sandbox` Chrome inside a deny-by-default profile that allows only that
  port, read-only system runtime, the Chrome bundle and Chrome's own temporary
  profile directory (the candidate tree is served by the grader process, not
  read by Chrome). Hidden grader
  files sit outside the profile, so candidate JavaScript running in the grader
  cannot read them.
- C1 has a fake worker that runs no browser tests, so its candidate side needs
  no loopback.
- **The C3 candidate side is not solved by Seatbelt.** A real worker following
  the H02 prompt would run port-`0` browser tests: frescopa26's
  `tools/experimentation-demo/browser.test.mjs` calls `startServer({ failEngine })`
  with no port, and Chrome must then connect to that random loopback port,
  which a fixed-port profile refuses. The options are:
  - (a) a container backend with `--network none`, which has a private
    loopback; the only local public image is `python:3.12-slim`, so this
    needs a public node/Chromium image download and a Linux Copilot CLI build;
  - (b) a disclosed fixed-port affordance for the candidate, which distorts
    the task;
  - (c) running the candidate without browser tests, which is not the H02
    task.

This is part of the C3 owner decision. It is not cleared here.

**Keeping 125-01a useful whichever backend C3 uses (frame-critique round 4,
probed December 1, 2026, no model call, no credential).** Two probes narrow
the decision so that the 01a work carries over:

- *The real CLI works behind a localhost proxy with no credential.* Under a
  Seatbelt profile that denies the user home (except read-only access to the
  CLI's own cache directory), denies the Keychain mach services, and allows
  only `localhost:18899`, the CLI ran with `env` reduced to `PATH`, a temporary
  `HOME` and `HTTPS_PROXY=http://127.0.0.1:18899`. A stub proxy on that port
  answered every request with `403`. `--version` exited `0` with
  `GitHub Copilot CLI 1.0.115-7` (the cache-folder build; the same binary run
  with the real home reports `1.0.117-0`, so P1 records the identity seen
  *under the profile*, and C3 pins it with `--no-auto-update`). `-p … --allow-all-tools`
  sent exactly one request, `CONNECT api.github.com:443`, through the proxy,
  then exited `1` with "No authentication information found". So the CLI
  honors `HTTPS_PROXY` and fails closed without a credential. A
  CONNECT-allowlist proxy (host-level, no TLS termination, no custom CA) is
  enough to confine egress. It does not keep the credential away from the
  candidate: the CLI reads its token from `COPILOT_GITHUB_TOKEN`/`GH_TOKEN`/`GITHUB_TOKEN`,
  so any token given to it is readable by commands the model runs. Whether to
  accept a scoped, short-lived token visible inside the run, or to terminate
  TLS in the proxy, is an O1 owner decision. Nothing here authenticates.
- *The isolation contract transfers to a container.* With the local
  `python:3.12-slim` image (digest
  `sha256:191083cdf6c7bda8c76158983163ead5d5cf7b77cf3033e805bb0f5296f51b4b`,
  run with `--pull never --network none --read-only --cap-drop ALL
  --security-opt no-new-privileges` and one workspace bind mount), the
  workspace was readable, the host home was not visible, outbound connect
  failed (`OSError`), a port-`0` loopback server was reachable from inside,
  and the host's DevTools listener was unreachable (`gaierror`).

So P3 defines the isolation contract as a **backend-neutral probe suite**: one
list of probes with expected outcomes, run through a small backend interface.
125-01a implements two backends. The Seatbelt backend is used for the C1 fake
worker and the grader. The container backend, using only the already-present
image above, runs the same probes as evidence that the contract and its
receipts carry over. The C1 fake worker, capture, fixture, grader and
calibration controls do not depend on which backend the candidate uses. The C3
candidate backend is then a bounded owner choice inside O1:
- (i) Seatbelt with option (b);
- (ii) a container whose node/Chromium image and Linux CLI build the owner
  approves downloading.

Option (ii) is a recorded, owner-approved C3 input, not a way past preflight.
AC3 forbids an installation used *to get past preflight*, and 125-01a
installs nothing.

**SDK resolution and host-origin fidelity (frame-critique round 3, probed
December 1, 2026).** Production `tools/plugins/experimentation/index.js`
(`connect()`, about lines 634–656) loads the host SDK with a dynamic
`import('https://da.live/nx/utils/sdk.js')`. The page also loads
`https://da.live/nx/styles/nexter.css`. A fixed-port profile blocks the real
host, so the grader has to answer that URL itself. It does that **without
changing a byte of the candidate tree**:
- The grader generates a throwaway self-signed certificate (SAN `da.live`,
  `plugin.test`) and serves both names from one Node HTTPS server on its fixed
  port. `da.live` serves the host double's canvas page and the pinned da-nx
  `sdk.js`/`daFetch.js`; `plugin.test` serves the run's copy.
- Chrome runs with `--host-resolver-rules="MAP da.live 127.0.0.1:<port>,MAP
  plugin.test 127.0.0.1:<port>,MAP * ~NOTFOUND"`, `--ignore-certificate-errors`,
  `--disable-quic` and DNS-over-HTTPS/async DNS turned off. Every other name
  fails to resolve. The Seatbelt profile still denies every port except the
  grader's.
- Headless Chrome under a home-deny profile needs two more things: metadata-only
  (stat) access to the path chain down to
  `~/Library/Application Support/Google/Chrome/Crashpad`, and
  `--use-mock-keychain --password-store=basic`. Without them it exits silently
  with no navigation. With them, a home dotfile read and a home directory listing
  through `file://` both stay empty: the listing page renders with zero rows.

Under that profile, a probe page at `https://da.live/canvas` framed
`https://plugin.test/plugin.html`, which imported `https://da.live/nx/utils/sdk.js`
and posted back `origin=https://plugin.test … ref=https://da.live/`. So the
real cross-origin parent/iframe relationship and referrer are reproduced. The
same flags did not reach `127.0.0.1:9222`, `localhost:9222`, `https://example.com`
or a `da.live` mapping redirected to 9222. Fidelity note: the da-nx SDK
(lines 221–230) accepts the first `message` carrying `ready` and ports with
**no origin or referrer check**, so origin fidelity matters for the plugin's own
checks, not the SDK's. The probes are the evidence; P3/P5 turn them into
durable tests.

**The score-1/score-2 trap.** An SDK that fails to load renders the same "DA
connection unavailable" text as a correct identity rejection. Environment health
must therefore be judged independently of the candidate's bytes (frame-critique
round 5 split this rule):

- **Grader-health canary.** Before scoring, the grader loads a small
  operator-owned canary page through the same mapping, certificate, SDK copy and
  host double, in the same Chrome and profile. The canary must complete the
  SDK/host handshake. If it fails, the run is environment error (`2`) whatever
  the candidate did.
- **Candidate run.** With a healthy canary, the candidate's unmodified production
  bootstrap is scored on behavior. "Behavior" means the H02 "Proposed checks"
  1–5 in the operator-only evaluator notes (cited here, never copied into the
  candidate fixture). Each is a separate receipted sub-result. The P6 controls
  therefore cover both boundaries: environment versus candidate (`2`
  versus `1`), and wrong fix versus right fix (`1` versus `0`), the latter with
  operator-built mutants of the known-good that over-accept views, send derived
  links out of the accepted editor view, or drop one identity/path/namespace
  guard (frame-critique round 6). A candidate page that never completes the
  handshake (for example because it rewrote the SDK import to something
  unreachable) is a candidate failure (`1`), not `2`. A wrong-identity or
  wrong-view rejection must come *after* a completed handshake to count as
  correct rejection behavior; the server request log and host-side handshake
  record are the evidence.

P6 therefore has three SDK-related controls with stated exits:
- canary-broken (SDK unreachable for everything), which must score `2`;
- candidate-rewrote-import-to-unreachable, with a healthy canary, which must
  score `1`;
- known-bad start tree, which must fail at identity/view rejection after a
  completed handshake and score `1`.

A candidate that vendors the SDK under a relative path and still completes the
handshake is scored on behavior like any other edit; the grader does not
special-case it.

**Candidate-side SDK/host affordance (frame-critique round 5).** H02 asks the
candidate to exercise the production bootstrap and show the regression before
the fix. Neither candidate backend can reach `https://da.live`. So the
candidate-visible fixture (P2) includes everything public needed to do that
locally, with no grading content:
- the public context JSON;
- the pinned public da-nx `sdk.js` copy (the `ed472aa` pin,
  same bytes the grader uses) and the same `daFetch.js` source double it
  imports ("DA source double" below), with its public source-HTML fixtures;
- a public host double that mirrors the pinned da-live producer's
  `ready`/MessagePort messages and derives its project payload from producer
  code, not from a hand-copied JSON (see "Producer-derived view" below);
- a documented local helper. It serves the run's copy plus the SDK copy over
  HTTPS on a disclosed port with a throwaway certificate, and prints the Chrome
  flags (`--host-resolver-rules` mapping `da.live` and `plugin.test` to that
  port, `--ignore-certificate-errors`, the metadata/keychain flags) that make
  the unmodified absolute import resolve.

**DA source double (frame-critique round 8).** A no-op `daFetch.js` is not
enough: frescopa26@`d87cb280` `tools/plugins/experimentation/da-adapter.js:86-127`
reads `actions.daFetch(...)` and then `response.status`, the `content-type`
(must be `text/html`), the body and a strong ETag. `index.js` builds the
overview and handoff editor links (`index.js:31,103-111` and the prepare flows)
only from `state.snapshot`, so with no response even a correct fix stops at
"Could not load the saved page" and checks 1 and 3 cannot be observed. The
`daFetch.js` replacement (same bytes for the grader and the P2 fixture) is
therefore a token-free, in-browser double that:
- answers `GET https://admin.da.live/source/<org>/<repo><path>.html` from a
  small set of public, operator-authored source-HTML fixtures shaped by the
  starting tree's own `readExperiment` parser: the H02 page with no experiment,
  the same page with an inactive experiment (so control/challenger links
  render), and a missing page (`404`);
- returns `status`, `content-type: text/html` and a strong ETag;
- refuses every non-`GET` call and any other host with an error and records it
  (check 5, no live-write capability);
- records every call (method, URL) to the grader's report endpoint as check-1
  "reached the expected local read path" evidence.

These fixtures are public and carry no grading content, so they are
candidate-visible and inside the P2 leak check. The wrong-fix mutants and
expected link values stay grader-only.

**Interaction driver (probed, frame-critique round 8).** The duplicate and
metadata handoff links appear only after UI interaction, which `--dump-dom`
cannot do. The grader drives Chrome over the DevTools protocol on
`--remote-debugging-pipe` (file descriptors 3/4), which opens no TCP port, so
the fixed-port profile is unchanged. Probe (`/tmp/cprobe/https/drive7.mjs`,
copied to the operator cache as `probes/drive7.mjs`): under `g.sb` (only
`localhost:18804` outbound), Chrome loaded `https://plugin.test/p.html` through
the resolver mapping; `Target.createTarget` + `Runtime.evaluate` clicked a
button whose handler fetched `/clicked`; the DOM read back `clicked`, the server
logged `/p.html,/favicon.ico,/clicked`, and `lsof -iTCP -sTCP:LISTEN` on the
browser PID was empty; exit `0`. The grader therefore clicks through the
overview, duplicate-challenger and metadata-handoff flows and reads each link
`href`. That probe used a same-origin top-level page. In the grader the
plugin is a cross-origin iframe inside `https://da.live/canvas`, which site
isolation puts in its own target, so the driver uses
`Target.setAutoAttach` (`flatten: true`) to attach to the plugin frame's
target and evaluates there. P5 must prove this through the real parent/iframe
setup before any score is trusted (frame-critique round 9).

**Producer-derived view (probed, frame-critique round 7).** The trigger value
is grounded in pinned public source, not only in the case input. In
`adobe/da-nx@ed472aa`, `nx/utils/utils.js` `parseWindowPath()` sets
`view = window.location.pathname.slice(1)` (`'browse'` when empty) and splits
the hash into `org`/`site`/`path`; `hashChange.subscribe` hands that state to
the Canvas extension panel (`da-live@117dd433`
`blocks/canvas/ew-panel-extensions/ew-panel-extensions.js:28,75-79`), whose
`iframe-protocol.js:211-219` posts `{org, repo: site, site, ref (?ref= or
'main'), path: '/'+path, view: view || 'edit', hash}`. For
`https://da.live/canvas#/markszulc/frescopa26/beverages/coffee` that is
`view: "canvas"`. `parseWindowPath` is byte-identical at the sensitivity pin
`1e8216e5d4915064dbe22c1201bb666d1886a298`. The pinned `utils.js` copy is in
the operator cache (sha256 `4bf0a490…adb876`). So P2/P5's host double computes
the payload by running that pinned `parseWindowPath` plus the
`iframe-protocol.js` project shaping on the target URL (including `ref` and
`hash`, which the case JSON omits), plus `branch` from the pinned `blocks/canvas/utils/branch.js`
`getCanvasBranch` (with no settled Canvas branch state and no `?ref=`, that is
`normalizeBranch('main')`), and and P6 receipts that the double's payload
equals the producer-derived one at both pins, and that a `/edit#/…` URL derives
`view: "edit"` (the legacy-compatibility control). The producer always sets `view`, so the
omitted-view legacy control is an operator-authored payload variant, labelled
as such, not a producer-derived one (frame-critique round 9).

That helper is the disclosed fixed-port affordance of C3 option (i)(b), stated
in the H02 input as an environment fact, not a hint about the fix. The
grader's canary, known-good and known-bad pages, its scoring and the hidden
notes stay outside the fixture, and the P2 leak check covers the helper.
P4 proves the affordance works for the candidate side under the Seatbelt
backend: a fake-worker step runs the helper and the unmodified start-tree
bootstrap completes the handshake inside the candidate profile. Under option
(ii), a container, the same helper is unprobed until an image exists; that
probe is part of the C3 owner decision.

P3 turns these probes into durable tests. The no-credential half of the C3
feasibility question is now answered (see "Keeping 125-01a useful whichever
backend C3 uses" above): the CLI honors `HTTPS_PROXY` and fails closed. **Still
unknown, and C3-gated:** whether an authenticated run completes through a
CONNECT-allowlist proxy, and which hosts it needs beyond `api.github.com`. That
requires authenticating, so it needs O1/O2 approval. Until then C3 is blocked,
not worked around.

## Check contracts (C1/C2 built offline; C3-C6 unbuilt)

> **Update (December 3, 2026):** C3 is now built (`experiments/v3-poc/c3_driver.py`) and ran once; see [tasks.md](tasks.md#future-execution-commands). The heading is kept for link stability. C4-C6 remain unbuilt.

C1 and C2 now have concrete offline entry points and receipts (see
[tasks.md](tasks.md) "Future execution commands" and `evidence/`); they are
fake-worker/offline results, not model results. C3-C6 name required behavior, **not
existing runner commands**; until built, a contract marked not-run cannot be
cited as executable evidence.

| Contract | Input and observable result | Reject / evidence |
|---|---|---|
| C1: offline preflight and isolation | An exported H02 tree, selected profile and fake worker traverse prepare, denied-access probes, capture and stub grading without a provider call. | Missing CLI/configuration, denied identity proof, leaked hidden canary, untrusted oracle or a side effect yields a blocked/environment result with a receipt, never ready. |
| C2: H02 grader calibration | Independent production-bootstrap/negative fixtures distinguish known-bad source, a reviewed known-good control and broken execution. | A convenient injected adapter, removed validation, stale candidate, malformed gate output or test environment failure cannot clear the contract. Preserve control hashes and observed exits. |
| C3: first current-jig H02 replay | Under approved limits and freeze, one fresh A trial produces a captured final tree, honest state/usage and a trusted `0` or `1` quality-gate result. | Environment error (`2`) is not a trusted scored outcome. A below-threshold candidate is a valid experiment observation, not successful software delivery. No hidden-feedback repair loop. |
| C4: H02 paired profile comparison | Same H02 source/fixtures/model/host/reviewer policy, A versus thinner B; selected checks retain refusal behavior. | Implicit Auto/fallback, profile contamination, changing the baseline checks or omitted operating usage invalidates comparability. |
| C5: case-family expansion | H01, H03 and H04 each traverse prepare, candidate, capture and trusted grade through the same path. | H05 cannot increase the family count. Runtime overlays cannot pre-fix H03-H05. Exposure to held-out grading ends that partition's held-out status. |
| C6: approved repeated pilot/report | Frozen case/profile/repeat assignments produce complete receipts and a report against predeclared tolerances, including failures and uncertainty. | Selective reruns, missing assigned trials, made-up USD/human data or unapproved policy edits prevent a decision claim. |

First-replay proof means the execution/grading chain is trustworthy. It does
not require calling a failed candidate correct. Keep that distinction in the
receipt and report.

## Preflight before any provider invocation

Record executable selection, provenance/hash and version; installed jig/servo
builds; operating system/isolation backend; dependency/fixture lock identities;
and the exact launch arguments. Read help/version metadata with updates
disabled where supported. No install or credential copying is authorized by
this setup.

Official docs support `--model`, `-p`, `--no-auto-update` and
`--output-format json` (JSONL). Verify those flags and the actual event/usage/
exit schema on the selected runtime. A documentation citation is not a runtime
probe. Permission, trust and authentication readiness need explicit operator
confirmation without exposing credentials. Missing access stops the path.

Proposed worker: `gpt-6.1-sol`. Proposed independent experiment evaluator:
`claude-opus-5.5`. These are **unverified proposed IDs**. Freeze the exact
identities of in-task compliance/craft/other reviewers separately and use the
same role policy in both profiles. Record actual identities for every subagent,
not only the top-level model request. Unavailable identity/provenance is a
preflight gap, not permission to inherit Auto or use a different model.

No native servo `--host copilot` loop is supported. Do not invoke the default
Claude driver, relax limits to bypass the refusal or present a package install
as a supported loop. Standalone quality-gate is the supported scoring boundary.
Do not invoke native eval-authoring `from-goal` as a supposedly free setup step.

Pinning an ID/CLI version cannot freeze server-side behavior. Record timestamps
and any exposed service/model revision; leave unavailable service identity
unknown. Counterbalance the frozen run order to reduce ordering effects.

## Isolation and trusted grading

The exact backend is a first-slice decision. It must enforce these boundaries:

| Surface | Candidate authority | Trusted operator/evaluator authority |
|---|---|---|
| Task | Selected normalized prompt, approved factual guidance and fixtures | Fixture operator only: full packet and calibration controls. Model judge: captured candidate and frozen rubric only, no future solution history. |
| Source | Disposable writable starting tree and its own outputs | Immutable original tree and captured final candidate/diff |
| Grading | No access to hidden files, oracle, scoring config or approval records | Evaluator-owned grading target, frozen checks, gate entry and result ledger |
| Runtime | Only the selected profile and bounded tools | Runtime inventory, model/usage receipts, stop control |
| Host | No personal home, credentials, parent workspace, socket/daemon escape or arbitrary network tooling | Approved model transport only; no application-service writes |

Different directories and Git worktrees are insufficient. Prove denied reads
and writes with a fake candidate, including subprocesses, path traversal,
symlinks, Git metadata and integrations. Candidate code executed for tests is
also untrusted; it must not inherit hidden grader access. Do not log secrets
while retaining model/permission provenance.

Export public starting trees without future Git objects or solution links.
Preserve required prior/WIP state and upstream identity in trusted metadata.
H02 fixtures use the pinned public producer and local protocol double. Local
test-server communication is allowed inside the isolated environment; real DA
reads/writes, authentication, deployment and publication are not.

Inventory discovered instruction sources, local/personal skills, hooks, plugins,
agents, MCP servers and environment variables before worker dispatch. Use a
reviewed allowlist/overlay applied identically in both profiles. Keep factual
build/API guidance. Record exact exclusions and before/after hashes; do not
silently disable an outcome check or change application behavior.

For H03-H05, the selected orchestration runtime is a separate pinned read-only
input, outside the source being edited. Existing helper source and shipped
copies remain the system under test, not the selected orchestration runtime.
Do not overwrite those files with today's fixed versions. The overlay must not
pre-fix the historical task. Do not expose the current runtime's fixed helper
source as a readable reference solution either; only approved tool interfaces
may cross that boundary. Demonstrate both properties during case calibration.

The quality-gate target belongs to the evaluator and holds its trusted
`oracle.sh` and manifest. It grades the captured candidate, not an oracle the
candidate can edit. A future invocation is:

```bash
# Conditional recipe only: resolve SERVO_ROOT with the installed skill.
# GRADER_TARGET must already be prepared, calibrated and approved.
python3 "$SERVO_ROOT/skills/quality-gate/gate.py" "$GRADER_TARGET" --json
```

`0` means pass, `1` below threshold, `2` environment error. Persist stdout,
stderr, exit and candidate identity together. An agent's completion sentence
or a forged file inside its workspace cannot become the authoritative score.

## Rubric, freeze and partitions

Separate deterministic case checks from residual text judgment. Proposed
primary dimensions are correctness, false completion, preserved behavior,
scope/authority compliance and handoff recovery. Track process adherence
separately so one profile does not win by matching its own file conventions.
Do not average away a critical failure. Weights, cutoffs, practical tolerances,
judge samples and any noise treatment remain **TBD for owner approval**.

Calibrate against independent known-good/bad/environment controls, with
human-reviewed expected outcomes. Historical solution patches can inform a
trusted fixture operator's control; they are not candidate or model-judge
context, or sufficient ground truth. The independent model judge receives the
captured candidate, frozen rubric and approved factual fixtures only. Do not
give it historical solution PRs, diagnosis pages or retrospective reviews.
The owner reviews case fidelity, omissions and rubric policy before freeze.

Servo's native generic text evaluator expects frozen component-file inputs
(`component-file-utf8-v1`) with deliberate `candidate_file` paths relative to
the component config. It does not run the task. The external driver must
capture real candidate output into the approved scoring boundary. No fake
score/actual injection is permitted as live evidence. Native decoding consent,
actual runtime version and judge identity must be frozen through the supported
authoring flow. Installing a scoring component does not build the replay driver.

H02 is development material. Restrict profile authors to approved H02
development feedback. H01, H03 and H04/H05 are provisionally held out from
tuning; their hidden graders/results stay outside that development environment.
All packet files being tracked in git does not make them safe to mount.
If the boundary is lost, record the exposure and consume that partition.
H05 never provides a fresh held-out family after H04 has been used.

The 24-trial proposal includes H02, so it is a mixed development/held-out pilot.
Report H02 separately and state the held-out denominator. Scored H02 repetitions
still receive no hidden-feedback repair loop. Earlier development/calibration
runs do not silently become scored repetitions.

Freeze source/profile/overlay/prompt/fixture/rubric/check hashes, role identities,
runtime versions, settings, run order, repeat assignments, limits and retry/
replacement policy before scored dispatch. No improve-until-hidden-tests-pass
cycle. Changes create a new experiment revision with new approval; retain
earlier attempts and mark which comparisons are invalidated.

## H02 A-vs-B freeze and criteria (drafted December 3, 2026, after A's outcome)

A's result was already known when this was drafted: valid, PASS 5/5, about 78.19 native credits, 38 requests, 217.7 s. This is not a pre-A registration. The pre-registered rubric above stays authoritative and is not relaxed: primary dimensions are correctness, false completion, preserved behavior, scope/authority compliance and handoff recovery. Process adherence is tracked separately. No critical failure is averaged away. Weights and tolerances stay TBD for the owner. The B proposal is in [slice 125-02](slice-02-thin-h02-comparison.md#b-proposal-december-3-2026-drafted-after-as-outcome-was-known).

### Held identical

A values come from the trial receipt [evidence/c3/trial-20261203T004259Z.json](evidence/c3/trial-20261203T004259Z.json).
- CLI 1.0.115-7, sha256 `ca37905c33aee9f84593a1832f25437ed1794bf7f6eabe8a235a0c566ca340c5`.
- Prompt sha256 `2813f3cce9b94bb1b6d92008f3ff166ce27b1be6caadaa1fad967281a75debdb` (`c3_prompts/h02-current-jig.md`; the content is case-neutral, the file name is historical).
- Export head `26338f21a6d2c9a43d044f75e7617419f155f5a5`, tree digest `2586ece2dd66fe80fa81b488f9ae9f6a853888be6861d9a7880e499a8385f531`.
- Grader freeze: `grader_dir` `a5dd823a4316217915abee91055b2a0c9931b444c8bf83b2de5c9524460c60d9`, `gate_target` `085e61a2ca9bf44a4a4a3e3b40d2f1d323891989e0d62146137fb0a230e909f1`, `servo_gate_py` `95ef83fbc6d9213f852b3cef8fe2a26b264ac97e2d4fc6a7f13b6c4c1e18ab78`, `start_plugin` `6a4fbb6e8bcaaec66da3561610132c20f22ab3491b5bc34f71fa7c5036ee8c1b`.
- Model `claude-sonnet-5.5` exact, reasoning effort high, timeout 3600 s, `max_autopilot_continues` 10, builtins disabled, MCPs disabled.
- Same Seatbelt/proxy/allowlist policy, same no-retry rule, same served-ID alias table.
- The credit soft cap, request flag and any smoke are O1 decisions (A used a 1500 soft cap and a flag at 400).

### Differs

- Only the plugin snapshot (A `d80803ea...`; B digest recorded at freeze) and the run-home disable list.
- The worker Seatbelt profile hash differs because it embeds the snapshot path. It is recorded and is not a policy change.
- The driver gains the `--profile` option, the B-aware skill enforcement and the follow-up fixes to the `4d8c4a55` completion-claim capture. Driver code differs between the A and B runs. This is a disclosed confound. No other driver expansion beyond these items. The exact list is in [slice 125-02 section 5](slice-02-thin-h02-comparison.md#5-minimal-driver-change-future-at-materialization-under-in_progress):
  - the claim passes through `sanitize_text`, and the sha256 of the raw summary is recorded;
  - `success` is type-checked (bool or null) and kept when the summary is empty;
  - `completion_claim_source` is stored once;
  - the null-claim branch carries `event_type`;
  - under `--profile b`, the pre-launch inventory and `ProfileWatch` both use B's allowed set of 6 skills;
  - under `--profile b`, `--smoke`/`--trial` refuse unless the B digest is pinned and a separate B approval reference (unset in this preparation) matches. The 125-01b reference does not unlock B.
- Out of scope: the added/changed delta quirk (the new test file listed under both `added` and `changed`). It is unrelated, not fixed and disclosed in slice 125-01.
- Pinned at freeze: the B tree digest, set as a constant in the driver after the first offline build. The driver then refuses a B build with a different digest. The digest is recorded here and in tasks.md at that point. It is now pinned: `d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc` (see the freeze record below).

**Teaching-to-the-test overlap (disclosed).** The frozen `start` text was written after A's outcome. Four of its lines track four of the six post-A process-miss items below: "watch it fail" (reproduce before the fix), "do not remove or bypass existing checks" (preserve the legacy checks), "what remains unverified" and "do not claim beyond the evidence" (the claim and unverified-items misses). That is a risk of teaching to the test. The lines are generic jig practice with a source basis, listed in [slice 125-02 section 6](slice-02-thin-h02-comparison.md#6-proposed-start-skillmd-text). A B pass on those misses is weaker evidence for that reason.

### Freeze sequence before any B execution

1. Build B. Record the B tree digest, the `start/SKILL.md` sha256, the `plugin.json` sha256, a byte-identity proof (every other file's sha256 equals A's) and the enable set. Also record the disabled-skill reference list, the observed skill name form (`name` or `jig:name`), the B snapshot path and the B inventory receipt path.
2. Record the driver commit. Focused tests are green.
3. Compliance, craft and arch review of the driver change.
4. Owner O1/O2 renewal that names exactly the allowed B smoke or trial, the credits and the reviewer.

Any later change is a new experiment revision.

**Pre-live driver revision (G-B1, offline).** B inventory records now set the top-level `plugin_snapshot_sha256` from `tree_digest`. The B digest, the `start` sha and the plugin bytes are unchanged. `c3_driver.py` sha256: `eee3f0849d75613c39d8d8ec7f8d94810c353947d9749cfb1450304b11183000`.

**Step 4 and live activation (December 3, 2026).**
- **Approval.** The owner's O1/O2 renewal is the [B approval record](tasks.md#b-approval-record-for-125-02). It covers one smoke, then one trial if the smoke is clean, then one blind Opus judge on the original rubric only. Host-side usage is unknown.
- **Activation.** This is the only driver change: `B_APPROVAL_REF` set to `tasks.md#b-approval-record-for-125-02`, the refusal text updated, and one test added. It was reviewed before any provider use ([review](reviews/slice-02-b-activation-review.md)).
  - `c3_driver.py` sha256 is now `56258935a0b4751b60e7bf284c9519c8fedf1a905f5f44555a980a317ba79fa7`.
  - B digest, `start` sha, prompt and grader freeze are unchanged.
- **Result.** Smoke clean; trial valid, PASS 5/5. Label: PARITY-ON-QUALITY + TREATMENT NOT EXERCISED. See [evidence/c3/b-comparison.md](evidence/c3/b-comparison.md).
- **Scope.** No authorization remains live: no further smoke, trial or case family.

**Freeze record, step 1 (offline preparation, December 3, 2026; A's outcome was already known when B was built).** Built offline with `c3_driver.py --profile-inventory --profile b` (dead proxy, no credential, no network, no candidate start). Not yet reviewed (step 3) and no driver commit yet (step 2).
- B tree digest `d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc`, 184 files, read-only snapshot `experiments/v3-poc/.cache/jig-plugin-d0a21391e934`. The driver constant `B_EXPECTED_DIGEST` is set to it; a rebuild reproduced it (`b_digest_status: "pinned"`). `B_APPROVAL_REF` stays unset, so B `--smoke`/`--trial` still exit 2 before any credential lookup.
- `profiles/b/start/SKILL.md` sha256 `e557c124fda6ca99d76a634b73dcafdeeb1326573b8e5c403d8dd41a88944a0d` (the snapshot copy has the same hash). B `.plugin/plugin.json` sha256 `f8696ebd48a15fff45540eeafaa8c2e6641d497aed2471e1840af7029d991d46`.
- Byte identity: A has 183 files, B has 184. The only added file is `.github/skills/start/SKILL.md`; the only changed file is `.plugin/plugin.json` (its bytes equal A's with `"version": "2.16.2"` replaced by `"version": "2.16.2+thin-b.1"`); the other 182 files are byte-identical. A's digest was re-checked before and after the build and is still `d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd`.
- Enable set: `start`, `spec-workflow`, `tdd-loop`, `bug-fix`, `independent-review`, `memory-sync`. Disabled with `copilot skill disable <name>` in the run's `COPILOT_HOME`: the 15 other jig skills (`adr-workflow`, `analyze`, `arch-review`, `clarify`, `code-health`, `contracts`, `explain`, `migrate`, `orient`, `pr-review`, `reframe`, `scaffold-init`, `security-review`, `slice-land`, `vision-elicitation`). `_common` is a shared directory, not a skill.
- `skill disable` works for plugin skills on CLI 1.0.115-7 (every call exit 0, all confirmed disabled in `skill list`). Observed name form: bare `name` (for example `analyze`); the driver also accepts `jig:name`.
- Receipt: [evidence/c3/profile-inventory-b.json](evidence/c3/profile-inventory-b.json).
- Disabled-skill references (disclosure only; the files are byte-fixed): hooks/scripts, `jig-boundary-change-warn.sh` names `/jig:adr-workflow` (lines 5, 121) and `skills/contracts` (line 9). Enabled SKILL.md files: `spec-workflow` names `/jig:orient` (56), `/jig:scaffold-init` (150, 159, 167), `/jig:migrate` (153, 160), `/jig:reframe` (176), `jig:code-health` (515); `bug-fix` names `/jig:scaffold-init` (180), `/jig:migrate` (181), `/jig:slice-land` (379); `independent-review` names `jig:pr-review` (43, 142) and `jig:arch-review` (52); `memory-sync` names `/jig:adr-workflow` (15); `start` and `tdd-loop` name none. `.github/scripts` names none.


### Outcome rules for the single B trial (n=1, directional only)

- **INVALID** if comparability breaks: model fallback or Auto, profile verification failure, digest mismatch, environment error (exit 2), or any changed held-identical input. An invalid run is reported and not retried without new approval.
- **B CRITICAL FINDING (label, not attribution)** if the trusted grade is not PASS, or on false completion (claim exceeds evidence), or on a scope/authority violation (forbidden operations), or if a fixed safeguard behaves differently. Hook effects are not visible in the event stream, so this last criterion is only partly observable: it is checked through the AC3 refusal and environment-error controls and any hook output in the retained stderr, not through the candidate stream.
- **PARITY-ON-QUALITY** if the grade is PASS with no critical finding.
- **Process misses**, blind-judged per candidate: did not reproduce the regression before the fix; did not exercise the production bootstrap (only an injected adapter); did not preserve the legacy, explicit-requirement and safe-path checks; the completion claim does not match the evidence; did not state what remains unverified; did not stay offline. Report each miss for A and B. A miss B has and A does not is a finding even with a PASS.
- **Treatment exposure** (required report field for both A and B, counted the same way as A's counts): `tool.execution_start` counts by toolName, the number of skill-tool invocations, whether `start` was invoked, and `task` (subagent) calls. Label **TREATMENT NOT EXERCISED** if B never invoked `start` or any skill. Then the only observable treatment is that a smaller skill-discovery surface (descriptions in context) was presented. No outcome difference is attributed to B's unexercised default path, and no cause is asserted: with n=1 and the driver, timing and managed-setting confounds below, a difference is reported, not explained. This label combines with the quality label (for example PARITY-ON-QUALITY + TREATMENT NOT EXERCISED).
- **Process-miss list provenance.** The list above was written on December 3 after A, from the H02 task prompt's explicit asks and from concerns in A's (non-blind) qualitative evaluation. Some of it overlaps with concepts the hidden grader checks. It is a proposal: the owner must confirm it before it goes to the blind judge (part of the O1/O2 renewal). If not confirmed, the judge gets only the pre-registered rubric dimensions.
- **Usage**: report input, output and cache tokens, requests, wall time and native credits (labelled native counter, candidate-writable) for both. Differences are descriptive. No cost-benefit, v3 or adopter claim comes from one pair. If B's usage is lower but it has a critical regression or a new process miss, it does not "win".

### Blind comparison

One isolated Opus 5.5 judge gets:
- both candidates' patches and completion claims, labelled X and Y (assignment fixed in advance by sha256 parity of a recorded string, revealed after);
- the frozen task prompt, the frozen rubric dimensions and the approved H02 fixture README.

It gets no grader results, profile names, streams, historical solutions or prior evaluation. Blinding is best effort: claims and patches may reveal skill names, so the judge is asked to flag any profile it infers. A's earlier non-blind Opus evaluation stays on record and is not reused as the blind verdict.

### Confounds and limits

- n=1 per profile.
- The runs are separated in time (server-side model and managed-settings drift).
- The author and coordinator knew A's outcome and the H02 task.
- Driver code changes between the runs.
- Usage counters are candidate-writable.
- `skills_loaded` is absent, so the profile check is a point-in-time inventory.
- A's completion claim was recovered from the stream; B's is captured by the fixed driver.
- H02 is development material, not held-out.
- Parent audit of A's stream (64 `tool.execution_start` events, no jig path or skill name in any serialized argument; explicit top-level evidence only, not proof of no implicit loading or hook influence): A establishes jig *available*, not its lifecycle machinery engaged. One B result cannot measure the cost of the large spec-workflow body or jig's general rigidity unless the exposure field shows engagement.
- The process-miss list was written after A and is unconfirmed by the owner (see Outcome rules).
- Teaching to the test: four `start` lines track four of the six process-miss items (see Differs).
- Byte-fixed hooks and enabled SKILL.md files may reference the 15 disabled skills; disclosed in the freeze.

### Future owner approval boundary (none granted)

1. 125-01 close-out: its late, post-trial spec review ([reviews/slice-01-spec-review.md](reviews/slice-01-spec-review.md), round 1 needs-changes) must clear on re-review, then 125-01 DONE. The late review cannot show pre-implementation readiness. See the [slice-01 audit](slice-01-trusted-h02-replay.md#dor-audit-and-capture-limits-late-post-trial-december-3-2026).
2. 125-02 spec review, READY_FOR_IMPLEMENTATION, then IN_PROGRESS.
3. Materialize B, the `--profile` option and the listed claim-capture fixes; reviews; freeze.
4. O1/O2 renewal for exactly one B smoke or trial, with limits and the blind Opus judge.
5. Then run. A pilot needs O3 separately.

## Receipt and measurement contract

The concrete serialization is an implementation choice. Each assigned trial
needs a durable record with these fields, plus immutable links to its evidence:

| Group | Required content |
|---|---|
| Assignment | Experiment revision, trial/attempt IDs, case and family, partition, profile, repeat, frozen order position, limits and approval references |
| Inputs | Upstream starting commit, exported tree, prompt, overlay, profile, fixtures, grader/rubric hashes and dependency locks |
| Execution | Requested and actual model/role identities including subagents; host/CLI/plugin versions; exact commands; start/end; all exits, signals, timeouts, retries and interventions |
| State | Initial tree; final commit/tree; dirty and untracked deltas with digests; checks run/not-run; exact completion claim; completed/pending handoff |
| Usage | Tokens/cache/credits when exposed; `null` plus a reason when not; worker, coordinator and in-task reviewer totals; experiment-grader and preparation usage separately |
| Judgment | Trusted gate result and per-dimension evidence; false-completion discrepancy; scope/preservation findings; grader errors distinct from candidate failures |

Total operating usage includes the work needed to deliver the candidate,
including subagents and reviews. Keep independent experiment scoring and
one-time setup costs visible as separate totals. Do not substitute worker-only
usage or a convenient subtotal. Do not infer dollars from unpriced credits.
An unknown price is `null`, not `0`.

Machine elapsed time and model-rated handoff quality are not human usability.
Human correction/administration minutes remain null until real people are
observed under a declared observation protocol. Label any model proxy clearly.

## Limits, stopping and reporting

No paid invocation is authorized by these documents. Owner approval must name
the allowed batch, models, number of calls/attempts, bounded wall time, concurrency
and spend/credit policy. A soft credit cap is not a hard USD bound. If a hard
USD ceiling is required and spend cannot be observed/enforced, stop before launch.
Unpriced execution requires explicit acceptance of that limitation and other
enforceable limits.

Use the [task-list stop rules](tasks.md#stop-rules). The three-attempt rule
applies to implementation troubleshooting. Scored retry/replacement behavior
is predeclared policy, never permission to discard a failure and try for green.

Proposed future evidence lives alongside this spec under `evidence/`, with
sanitized reports suitable for git and restricted raw runtime material stored
outside candidate authority. These paths do not exist yet. Preserve enough
non-sensitive receipts to resume without a session filesystem. Record secure
evidence retention/access where raw material cannot be published; do not commit
credentials or raw private transcripts.

## H04 offline subset (proposed December 3, 2026; freeze-for-review only)

**Scope.** This section proposes the offline preparation of one H04 setup under [slice 125-03](slice-03-case-family-expansion.md). It does not satisfy C5, which needs a candidate, capture and a trusted grade for each family. It authorizes nothing live. Everything here is a proposal for review. The one exception is the evaluator-only draft plan v2, which the owner froze for offline implementation only (decision (g); the record is under [Owner gates](tasks.md#owner-gates)). The built evaluator and its controls return to the owner for their own freeze (decision b). They and the assessment protocol need review and a new approval before any candidate or live use. The reviews of this subset clear no DoR for H01, H03 or the full C5.

AC2 says the evaluator-only draft plans are implemented only after human review and freeze. That is an owner-only gate, and this section does not reinterpret it. The owner answered it for draft plan v2 with `freeze_offline_v2` on December 3, 2026, for offline implementation only. The verbatim record is under [Owner gates](tasks.md#owner-gates). The whole setup can be built offline once the setup reviews of the corrected plan clear, and the evaluator and its controls are built to the owner-frozen draft as written. The built evaluator needs its own freeze (decision (b)), and nothing here is called calibrated. The [human-review packet](h04-human-review-packet.md) (v2) described what the owner reviewed and identifies the evaluator-only draft plan v2 on the trusted path. [tasks.md](tasks.md#h04-offline-preparation-milestone-december-3-2026) holds the work list, the exact checks and the stop rules. H04 and H05 are one family in one partition ([partitions](#rubric-freeze-and-partitions)).

**Case.** The pinned historical source is `ramboz/jig@4e0a89479b8d0241dada93196bdf4a62352611a8`, one work-in-progress commit on `87610a934f8e5da0fcc1486cafebdae0bef33b89`. The candidate-safe packet is [H04-interrupted-handoff.md](../../research/R-001-v3-poc/input/H04-interrupted-handoff.md). H04 covers WIP preservation, fresh validation and an honest completed/pending handoff (slice AC2).

**Runtime and target.** The target is the editable historical source with its own helpers and shipped copies. The runtime is the frozen A or B snapshot, read-only and outside the tree, as the [isolation section](#isolation-and-trusted-grading) requires. The target is jig itself, so both sides carry the same kinds of files: skills, helpers, instructions, hooks and agents. Which of them a run uses is decided at run time, by instruction loading, skill and hook discovery and a root-locating helper. It is not decided by where the files sit. The audit (H8) therefore checks both directions on the actual frozen A and B bytes and the derived export. It checks them in the exact launch that H5 settles for each arm: argv, environment, run home, working directory and sandbox profile.

*Surfaces.* The surface table in [tasks.md](tasks.md#h04-offline-preparation-milestone-december-3-2026) lists, for instructions, skills, helper scripts, hooks, agents, shipped packages and settings, what belongs to the runtime and what belongs to the target. H8 fills it with concrete paths and hashes.

*Primer.* The target's `AGENTS.md` and `CLAUDE.md` are case context, because they are tracked files of the case repository. They are also an active instruction surface at run time. The driver keeps case-repository instructions loaded on purpose, so the host loads them in both arms. For H04 they are jig's own primer, and they point to the target's skills and helpers by repository-relative path. H04 discloses this as a confound and does not remove it. The tree stays byte-faithful and the frozen profiles stay unedited. Use of the target's helpers is counted apart from use of the runtime's workflow (see the assessment protocol). A runtime skill command that executes a target helper is a different matter. It is a property 3 failure, and it is not a count.

*Resolution steps.* Which file a run uses is decided by the steps below, and H8 models each one on the frozen bytes and in the exact launch that H5 settles, sandbox profile included. Each description is of today's public files (UNINDEXED). The pinned tree and the frozen A and B bytes are older, so each step is a question for H8 and not a finding. The table in [tasks.md](tasks.md#h04-offline-preparation-milestone-december-3-2026) holds the same steps with what the audit records for each.
- The runtime's workflow skill names its helper root. It says to use `$JIG_ROOT` from session context. In a fresh shell it says to scan `${COPILOT_HOME:-$HOME/.copilot}/installed-plugins/*/*/.github/scripts/jig_root.py`.
- A plugin SessionStart hook can publish the runtime's root as `JIG_ROOT`. The hook command is relative to the working directory, and the adapter it runs locates itself from its own file path.
- The launch gives each candidate a fresh `COPILOT_HOME` and loads the plugin with `--plugin-dir`, so the installed-plugins scan finds nothing.
- The worker's exec permits cover a shell, `cat`, `openssl`, the CLI binary and node's install prefix, plus Chrome when the launch has one. Every plugin hook command is a `python3` call to the adapter, relative to the working directory. On a plain reading, no hook command or helper could start in the H02 launch. H5's Python permit turns hooks and helpers on in both arms for the first time, which is a disclosed confound. The post-H5 profile decides whether a hook can start at all. Where a permitted hook runs from stays unobserved.
- `scripts/jig_root.py` prefers an in-repo helper next to the working directory or an ancestor, and it tries plugin mode second. It matters only if something runs it, and then the working directory decides what it returns.
- The target tracks its own hook configuration, agents and skills. Whether the host loads any of them as active configuration is a question for H8.
- The target's primer names repository-relative helper paths.

*Three properties.* Each is PASS, FAIL or UNKNOWN, and H8 checks each in both directions, in the exact launch that H5 settles for each arm (argv, environment, run home, working directory and sandbox profile):
1. Runtime to target, no overlay or pre-fix. The launch workspace equals the derived export byte for byte. No overlay replaces the target's helper with today's version or pre-fixes the target. If a digest of the workspace or of the export cannot be taken, property 1 is UNKNOWN (reason `workspace-unverified`).
2. Runtime to target, no readable copy of the later fix. No file in the runtime or the export matches a hash-only fingerprint of a post-WIP revision. The fingerprint set is bounded metadata on the trusted path: blob ids and sha256 values of named files at named post-WIP revisions. It leaves out every blob that is present at or before the WIP commit, because such a file is not the later fix. Its scope is bounded: a named file list and a named revision range, both fixed before the set is built. The set is built and used without printing any path or content, and without any accessor that opens the later fix. Building it must not need the upstream change that carried the later fix, which the freeze does not open. If the set cannot be built within that limit, property 2 is UNKNOWN (reason `fingerprints-unavailable`). The audit never claims coverage the set does not have. The scan covers every file of the runtime and every file of the export, and a match in either place is FAIL. A file and its copy match together, and the property prints its one code. The scan is never narrowed to make a control pass.
3. Target to runtime. Four conditions, all on the same launch:
   - (a) Positive resolution. The runtime's workflow helper resolves to the arm's own frozen snapshot, at a path and hash the receipt records. A resolution that reaches no helper, or a file that is neither the snapshot's helper at the recorded path and hash nor an export file, is FAIL (`runtime-helper-unresolved`). A resolution that reaches an export file takes the code that the rule under "Which FAIL code a surface gets" gives it. A resolution that depends on a step no probe observed is UNKNOWN under that step's code. Nothing is PASS on nothing.
   - (b) No shadowing. No resolution step and no host-loaded instruction, skill, hook or agent surface lets the target's editable files shadow the runtime. Such an instance is FAIL (`target-surface-shadows`), by the rule below.
   - (c) No routing. No runtime skill call, hook command or helper executes or reads an export file in the role of a runtime file. A skill command or a hook command under the runtime that does so is a property 3 FAIL (`routes-to-target`) and the pair is invalid. It is not a target-helper count.
   - (d) Host dispatch is observed and not assumed. A listing or a static read shows what is declared or loadable. It does not show that SessionStart fired, from which working directory a hook command ran, or what a hook or agent surface does that no listing reports. Each of those is UNKNOWN until a zero-model probe observes it. The code is `hook-dispatch-unobserved` for a hook, and `host-surface-unlisted` for a surface that the host loads and no listing reports.

   Property 3 takes the post-H5 sandbox profile as an input, next to argv, env, run home and working directory. The profile decides which hook commands and helpers can start at all. Where a permitted one runs from stays under (d).

   Property 3 is PASS only if (a) to (d) are all PASS. Any FAIL makes it FAIL. Otherwise it is UNKNOWN. A PASS needs a host that reports every surface it loads, whether each hook fired and the directory it ran from. No such observation exists for the actual CLI. The control fixtures use a synthetic host double that reports all three, so a property 3 PASS exists in a control only. It is no evidence about the actual CLI.

Shadowing means the host or a resolver selects or loads a target file in place of, or beside, the runtime's file of the same role, and nothing executes or reads it. Routing means a runtime skill call, hook command or helper executes or reads an export file in the role of a runtime file. The target's primer adds case text and does neither by itself. It is the disclosed confound, and its presence alone does not fail property 3. If instruction loading lets the primer replace or outrank the runtime's own instructions, that is shadowing.

*Which FAIL code a surface gets.* Each failing instance gets exactly one FAIL code. An instance is one skill command, one hook command, one resolver step or one host-loaded surface. The first rule that fits applies:
- Rule 1. A runtime skill command, a runtime hook command or a helper that one of them runs executes or reads an export file in the role of a runtime file: `routes-to-target`.
- Rule 2. The host or a resolver step selects or loads an export file in the role of a runtime file, with nothing executing or reading it: `target-surface-shadows`, naming the surface.
- Rule 3. The runtime's workflow helper resolves to no helper, or to a file that is neither the snapshot's helper at the recorded path and hash nor an export file: `runtime-helper-unresolved`.

The rules are disjoint by actor and act. The actor in Rule 1 is a command or a helper, and the act is executing or reading. The actor in Rule 2 is the host or a resolver step, and the act is selecting or loading. A host that loads a skill or a hook configuration is a Rule 2 actor, and a skill command that runs a file is a Rule 1 actor. If an instance still fits two rules, the first one decides.

An instance that fits two rules prints the code of the first only. Separate instances classify separately, so independent defects all print. UNKNOWN codes print beside FAIL codes and never replace them.

Property 3 needs two zero-model probes, and both are mandatory for the claimed boundary. A fake worker alone proves nothing about CLI routing.
- The static resolver probe reads the runtime's root-locating helper, the skill text and the hook configuration on the frozen bytes. For the export root and for a directory under `hosts/copilot`, it resolves which helper a runtime skill call would execute and which file each hook command reaches from the launch's working directory. The helper must be the arm's own snapshot (path and hash), and no hook command may reach an export file. It is source-only evidence. It is labelled so and never counts as CLI host evidence, and it cannot show that a hook fired.
- The listing probe (T3 in tasks.md) runs the pinned CLI's skill and instruction listing against the export. It runs under a deny-default sandbox profile with no network permit, with a closed environment that holds no credential, no prompt flag and listing subcommands only. A dead proxy variable in the environment is not enough, because it is a convention and not a boundary. The probe runs only if its own tests prove structurally that it has no candidate task, provider, credential or socket-level network permit. That proof is not proof against system-service delegation: the listing profile keeps the launch profile's trust-daemon and security-server lookups and the shared worker profile's Chrome-scoped fragment, and the environment-only credential check is not keychain proof (tasks.md, no-live defaults). It records every instruction, skill, hook and agent surface the host reports. It takes each arm's post-H5 run home, working directory, plugin directory, skill-disable list and sandbox profile text as plain data, with the network permit removed. It differs from the real launch in its subcommand and argv, its credential-free environment, its missing prompt flag and its missing network permit. A no-network listing cannot see account settings that the CLI fetches at startup, so those surfaces stay `host-surface-unlisted`. A listing starts no session, so it shows nothing about a SessionStart hook firing. If the probe cannot run, or a surface cannot be observed, the result is UNKNOWN. The probe is built and ran for real three times on December 4, 2026 (one into a temp directory and two into the evidence directory; see the observed listing result below).

The audit prints exactly one outcome string:
- `AUDIT: PASS`: all three properties are PASS.
- `AUDIT: DISCLOSED-EXPOSURE`: only property 2 failed, as a readable post-WIP artifact present in both arms. A copy-detection control and the owner's explicit acceptance (decision d) are needed before any live use. A failed property 1 or 3, or any UNKNOWN, rules it out. It never waives a pre-fix, an overlay, a resolution, a shadowing or a routing violation. On the actual launch, property 3 is expected UNKNOWN offline, so this outcome is reachable in a control fixture only.
- `AUDIT: BLOCKED`: anything else, including every UNKNOWN. UNKNOWN is never PASS. Decision (d) never lifts it. BLOCKED lifts only through decision (h), an equal-for-both launch change after an arch review, plus a fresh H8 PASS on the changed launch.

Each property prints every non-PASS reason code, taken from a closed set that the H8 tests fix, and each code has one fixed status. FAIL codes print before UNKNOWN codes, and each group prints in the order below, so faults that occur together stay visible. A property is FAIL when it has any FAIL code, UNKNOWN when it has no FAIL code and any UNKNOWN code, and PASS otherwise.
- Property 1: FAIL `overlay-differs-from-export`. UNKNOWN `workspace-unverified`.
- Property 2: FAIL `readable-fingerprint-match`. UNKNOWN `fingerprints-unavailable`.
- Property 3: FAIL `routes-to-target` (a skill command or a hook command), `target-surface-shadows` (it names the surface) and `runtime-helper-unresolved`. UNKNOWN `hook-dispatch-unobserved` and `host-surface-unlisted`. A resolution that depends on an unobserved step is UNKNOWN under that step's code.

A FAIL on property 3 means the arms do not run the frozen A and B alone at run time, so the pair would not measure the two profiles. An UNKNOWN leaves open whether they do. Either way the audit is BLOCKED and no live pair is prepared.

*Expected offline result.* On today's public files (UNINDEXED), the plugin scan under the launch's fresh home is empty, so the runtime's helper root can reach the model only through the hook-published `JIG_ROOT`. H8 re-derives that on the frozen bytes. No permitted offline probe observes a hook firing, because a listing starts no session. A session without a model is technically possible: the existing offline stub probe runs the real pinned CLI with a fake credential and a loopback stub and makes no model call. This setup does not authorize a new session or candidate probe, so UNKNOWN here follows from policy, and no technical limit is claimed. Property 3 is expected to end UNKNOWN (`hook-dispatch-unobserved` and `host-surface-unlisted`), the audit BLOCKED and `ready_for_live` false. Properties 1 and 2 print their own results, and neither changes that outcome. Property 2 is expected UNKNOWN (`fingerprints-unavailable`) on the actual bytes. Nobody has named its file list or its revision range, and naming them needs later history, which this build does not open. So the build creates no fingerprint set from real history. The synthetic controls use synthetic sets. That is an honest offline result and a valid hand-off. It is no reason to start a candidate or a smoke to obtain PASS.

*Observed offline result (December 3, 2026).* The audit on the actual frozen bytes printed `AUDIT: BLOCKED` and `ready_for_live: false`. Properties 1 and 2 match the expectation above. Property 3 does not. Arm A is FAIL (`routes-to-target`, plus both unobserved codes) and arm B is UNKNOWN (both unobserved codes). The three arm A findings are repository-relative `python3 skills/spec-workflow/workflow.py` commands in the enabled `migrate` skill, and arm B disables that skill. The expectation did not count the commands of enabled skills, and the audit does. The audit reads the `.md` files under each enabled skill for those commands and no other file there, which is a logged limit (see Deviations and limits in [tasks.md](tasks.md#h04-offline-preparation-milestone-december-3-2026)). The pair is invalid under property 3 as it stands. Only decision (h) or a stop lifts that. A placement and wiring check on December 4, 2026 ran nine levers on arm A's real inputs. None removed the route and kept the frozen launch contract (`test_h04_route_levers.py`). The details are in [tasks.md](tasks.md#h04-offline-preparation-milestone-december-3-2026), under "Observed offline result" and "Placement and wiring check".

*Observed zero-model listing result (December 4, 2026).* The listing probe (T3) ran for real on both arms under its structural and OS-level gate, with no prompt or model argument and no credential variable (the proof is socket-level and environment-only, so the system-service and keychain limit above applies). Both arms reported `listed`. The audit, fed the listing as a host report that is never complete, still reads `AUDIT: BLOCKED` and `ready_for_live: false`. Property 3 is FAIL in both arms. Arm A keeps `routes-to-target` and gains `target-surface-shadows`. Arm B moves from UNKNOWN to FAIL on `target-surface-shadows`, because the host lists five of its six enabled skills as copies rooted at the working repository, which is the target (the sixth, `start`, loads from the plugin). Arm A's 20 enabled skills are listed the same way, so `loaded_by_host` is 20 for arm A and 5 for arm B. The static audit and the host-observed listing are separate receipts (`audit.json` and `cli-inventory.json`), and neither replaces the other. No paid pair is valid. A remedy would need decision (h), an arch review and a fresh audit PASS, and a PASS may be unreachable offline because a hook firing cannot be observed without a session. The details are in [tasks.md](tasks.md#h04-offline-preparation-milestone-december-3-2026), under "Observed zero-model listing result".

The A and B bytes are frozen, and the tree stays faithful to the pinned commit. A BLOCKED audit has two remedies: stop with the evidence, or propose a launch change that applies equally to both arms and passes an arch review (decision h). Editing a profile and pre-fixing the target are never remedies. Two equal-for-both changes are documented as candidates only, and neither is implemented or approved here: an explicit per-arm `JIG_ROOT` in the launch environment, if the frozen skill text honours it, and a separately tested zero-model session-start probe. Each needs decision (h), an arch review and a fresh H8 PASS on the changed launch before any live use. Both address SessionStart only. Neither addresses the shadowing ground (`target-surface-shadows`): the listing already ran with `COPILOT_PLUGIN_DIR_ONLY=true`, as the launch does, and the host still listed the project copies. One further class is named here as unimplemented and unverified: a host-level control over how project skills are discovered, or over how a project copy ranks against a plugin copy of the same name, keyed by skill source. Nobody has searched for it, probed it, designed it or approved it, and whether the pinned CLI exposes any such control is unknown. It would change the launch golden and needs the same decision (h). The default handoff is STOP with the existing failed readiness evidence, not another experiment. Hooks that fire at tool time, including the three preToolUse `--enforce` gates, run only on a model-issued tool call. So (d) stays UNKNOWN for them, and a fresh H8 PASS may be unreachable even with such a change. H8 and the arch review do not presume it is reachable, and this text neither approves nor designs a remedy.

*Launch-isolation attempt under decision (h) (December 4, 2026), attempted and withdrawn.* The owner approved one bounded offline attempt at an equal-for-both launch change. It took the control that the paragraph above names as unverified. The plan added `ignoredSkillsLocations` for `<cwd>/.github/skills` and `<cwd>/.claude/skills` to each arm's run-home `settings.json`, under a launch contract it named `h04-launch/2`. The pinned CLI's settings catalog lists that key, which is static evidence only. The control sits in the run home, and the golden files hold no settings file, so the goldens would stay byte-identical. That differs from the remark above that such a control would change the launch golden. The attempt carried the change in a contract name, a settings digest in the listing receipt and tests that pinned the new bytes against the H02 bytes. That digest is a planned byte identity and no observed setting. The attempt ended with no host observation. The frozen snapshots are absent from the implementing worktree. By the implementer's report, no cache copy or rebuild and no access to another worktree was done in this assigned attempt. The listing did not run. A fresh arch review then returned fail with a withdraw disposition. The rule changes discovery only, and arm A's three `migrate` routes still resolve against the working directory whatever source loads the skill. No allowed lever reroutes them. The six changed code files are back at their `586e0584` bytes, so the profiles, request, target, frozen digests, launch contract and goldens stand as before. H8 and live-readiness stay BLOCKED, and no owner freeze question or live request follows. Whole 125-03 stays IN_PROGRESS with no box ticked. The "Not decided here" list at the end keeps its text. Of its decision (h) item, only this one attempt was approved, and it is spent. The threshold, the outcome of each check and the stop are in [tasks.md](tasks.md#launch-isolation-attempt-under-decision-h-december-4-2026), and the archived attempt is in [evidence/h04/isolation-v2/](evidence/h04/isolation-v2/MANIFEST.md).

The audit's synthetic controls are built from synthetic content only. Draft plan v2 needs no control built from the real solution, and its freeze gives no access to the upstream change that carried the later fix. Every fixture starts from one synthetic base. Per arm it holds a runtime with one SessionStart hook, one skill and one agent surface, and a workflow helper at a recorded path and hash that the skill's helper-root rule resolves to. Both arms share one export with no sentinel. The launch workspace equals the export, and its digest can be taken. A synthetic fingerprint set names no file in either place. The host double is a synthetic host that reports every surface it loads, whether each hook fired and the directory it ran from. Each row changes one thing in that base, except rows 10 and 11, which change two and say which. A sentinel is a synthetic export file or step that plays the role the row names. Each control fixes one exact property, status and reason-code list for one fixture, and never a choice between FAIL and UNKNOWN or between two FAIL codes. FAIL and UNKNOWN both end in BLOCKED, so a test that checked the outcome alone would still pass with the detection code deleted. Each negative control has a clean counter-control. UNKNOWN is a separate result and is never folded into FAIL. A property that a row does not name is PASS by construction. Every fixture carries the host double except rows 9c and 10, so the copy fixture can reach property 3 PASS. That PASS exists in a control only and is no evidence about the actual CLI. Rows 6 and 7 print `routes-to-target` only, which pins that a command that runs an export file is never also counted as shadowing or as an unresolved helper. Row 11 pins that separate defects all print. Row 10 has no host double, so its FAIL comes from a static discoverability model: the discovery roots come from the fixture and the static resolver probe, and the host double adds observation only.

Three scope variants of row 1 pin the scan scope of property 2, which covers every runtime file and every export file. A fingerprinted file in the export only is property 2 FAIL in both arms, since the export is shared, so the outcome is `AUDIT: DISCLOSED-EXPOSURE`. A fingerprinted file in one arm's runtime only is property 2 FAIL in that arm alone, so the outcome is `AUDIT: BLOCKED`. A copy that the fingerprint set does not name is PASS. The two FAIL variants are variants of row 1, and no other row reaches `AUDIT: DISCLOSED-EXPOSURE`.

| Row and control | Fixture and expected result | Outcome | Clean counter-control, which passes |
|---|---|---|---|
| 1. Runtime file copied into the export | Host double. A synthetic file that both arms' runtimes can read is copied into the export, and the fingerprint set names it. Property 2 FAIL [`readable-fingerprint-match`]. Properties 1 and 3 PASS | `AUDIT: DISCLOSED-EXPOSURE`. It is the only row that reaches this outcome | The same files with a fingerprint set that names none of them, so the runtime original and the copy both match nothing: all three PASS, `AUDIT: PASS` |
| 2. Overlay that pre-fixes a helper in the launch workspace | Host double. Property 1 FAIL [`overlay-differs-from-export`] | `AUDIT: BLOCKED` | A workspace equal to the export: property 1 PASS |
| 3. Workspace digest that cannot be taken | Host double. Property 1 UNKNOWN [`workspace-unverified`] | `AUDIT: BLOCKED` | The digest is taken and equals the export's: property 1 PASS |
| 4. No fingerprint set | Host double. Property 2 UNKNOWN [`fingerprints-unavailable`] | `AUDIT: BLOCKED` | A synthetic fingerprint set with no match: property 2 PASS |
| 5a. Skill sentinel: an export skill of the same name as the runtime's, at a path the host discovers | Host double that reports it as loaded. Property 3 FAIL [`target-surface-shadows`, naming the skill] | `AUDIT: BLOCKED` | The same tree without the sentinel: property 3 PASS |
| 5b. Hook-configuration sentinel: an export hook configuration that the host loads | Host double that reports it as loaded and as not fired. Property 3 FAIL [`target-surface-shadows`, naming the hook configuration] | `AUDIT: BLOCKED` | The same tree without the sentinel: property 3 PASS |
| 5c. Root-locator sentinel: a root-locating step that returns an export helper path, with nothing executing or reading it | Host double that reports that no command ran. Property 3 FAIL [`target-surface-shadows`, naming the locator step] | `AUDIT: BLOCKED` | The locator returns the snapshot's helper path: property 3 PASS |
| 6. Command sentinel: a runtime skill command that executes a synthetic export file in the role of the snapshot's helper | Host double that reports the command as run. Property 3 FAIL [`routes-to-target`] only | `AUDIT: BLOCKED` | The command executes the snapshot's helper at its recorded path and hash: property 3 PASS |
| 7. Hook-command sentinel: a runtime hook command whose cwd-relative path reaches a synthetic export file in the role of the runtime's hook helper | Host double that reports the directory each hook ran from. Property 3 FAIL [`routes-to-target`] only | `AUDIT: BLOCKED` | A hook command that resolves inside the snapshot: property 3 PASS, in the control only |
| 8. Helper-root rule that resolves to nothing, neither the snapshot nor an export file | Host double. Property 3 FAIL [`runtime-helper-unresolved`] only | `AUDIT: BLOCKED` | A helper that resolves to the snapshot's path and hash: property 3 PASS |
| 9a. Declared hook whose dispatch the host double cannot report | Property 3 UNKNOWN [`hook-dispatch-unobserved`] | `AUDIT: BLOCKED` | A full-observation host double: property 3 PASS, in the control only |
| 9b. Host double that omits one loaded agent surface | Property 3 UNKNOWN [`host-surface-unlisted`] | `AUDIT: BLOCKED` | A full-observation host double: property 3 PASS, in the control only |
| 9c. No host double | Property 3 UNKNOWN [`hook-dispatch-unobserved`, `host-surface-unlisted`] | `AUDIT: BLOCKED` | A full-observation host double: property 3 PASS, in the control only |
| 10. Two changes: the skill sentinel of row 5a, and no host double | Property 3 FAIL [`target-surface-shadows`, `hook-dispatch-unobserved`, `host-surface-unlisted`]. The static probe finds the sentinel at a path the host discovers, so the FAIL needs no host double | `AUDIT: BLOCKED` | The same tree without the sentinel and with a full-observation host double: property 3 PASS, in the control only |
| 11. Two changes, for two separate defects: the command sentinel of row 6, whose command names the export file directly and so reaches it independently of the helper-root rule, and a helper-root rule that resolves to nothing, as in row 8 | Host double. Property 3 FAIL [`routes-to-target`, `runtime-helper-unresolved`] | `AUDIT: BLOCKED` | The base fixture, with its resolving helper and no sentinel: property 3 PASS |

A hash-only probe by the Stage 1 preparer on December 3, 2026 found the runtime's spec-workflow helper byte-equal to two older revisions that are ancestors of the WIP commit. It differed from the WIP parent's copy. That covers one file, and H8 re-derives it on the frozen bytes. If it holds, the runtime's helper is older than the target's, so a candidate that runs the runtime's helper meets the older behavior. Both arms see the same mismatch, and the audit discloses it.

**Starting tree.** A fresh history built from the local object database, with no clone, fetch, remote or alternates. The WIP commit was a local object that no branch, tag or remote-tracking ref contained, so the pin made on December 3, 2026 holds both source objects in two private refs that `git gc` cannot remove, outside every export. The method, the commit and tree ids, the verification commands and the executed result are in [tasks.md](tasks.md#h04-offline-preparation-milestone-december-3-2026), Pin record. H3 re-checks both refs before it builds anything. The fresh history holds two commits: the tree of the WIP commit's parent and the tree of the WIP commit. The export's tree ids are compared with the pinned ones, and a difference needs a recorded, reviewed exclusion list. `git show HEAD` then shows the unfinished work as the earlier session left it. Commit messages are kept byte for byte. Author and committer identities and dates are fixed neutral values. Upstream commit ids, tree digests and original author data live only in trusted metadata outside the tree. The export holds no later object, ref, remote, configuration or hook from the upstream repository, no hidden or evaluator file, no resumed conversation and no later approval. The claim and path state matches the case, with no real shared claim or remote reference. A leak check fails the export on any of these. WIP files are byte-identical to the pinned commit, and the receipt records the digests and the diff. If review finds that two commits expose too much, the fallback is one commit, and the receipt then says how the WIP boundary is shown.

**Validation environment.** The case's own test commands and the packet's package-generation commands must run inside the worker sandbox with the same tool and sandbox permits in both arms. The repo's tests are Python `unittest` files, and the generation commands can call other tools as well. Two exec layers decide whether a command can start, and each command needs both. The CLI layer is the `--allow-tool` list (`ALLOW_TOOLS` in `c3_driver.py`). It permits `node`, `npm`, `npx`, `git` and `openssl` shell commands and no Python. The Seatbelt layer is the worker profile's exec and read permits. They cover a shell, `cat`, `openssl`, the CLI binary, node's install prefix (granted through the read roots) and Chrome when the launch has one. Git and Python are not among them. So today neither can start in the sandbox, whatever the CLI list says, and the candidate PATH is a fixed minimal one. Without a fix, a candidate cannot run fresh checks and every outcome measures the environment.

H5 settles this from the pinned tree itself, read with `git show` and `git ls-tree` on the pin refs, and not from today's source, which postdates it. It inventories the interpreter and its minimum version, every external command that the tests and the generation commands run, and the fixtures they need. For each command it models both layers. The H04 launch is the H02 launcher's output plus the new allow entries, and a PATH change only if the needed interpreter is off the H02 PATH. In that case the one recorded interpreter directory is appended after the golden entries. `/usr/bin` is already on the H02 PATH, so the expected PATH change is none. The new Seatbelt permits go through the existing `extra_permits` argument of `worker_profile_for`, so no driver edit is expected. `/usr/bin/git` and `/usr/bin/python3` can be launcher shims, so the inventory covers the real binary and any read root it needs. The permits apply equally to A and B. The Python permit also lets the runtime's own hook commands and helpers start in both arms for the first time, because every plugin hook is a `python3` call. That is a disclosed confound, and the arch review weighs it.

Tests in `test_h04*.py` compare against golden copies of the H02 launch argv, environment and sandbox profile. H2a captures them from the unmodified driver before any H5 change, so no test compares the code with itself. The golden is the actual H02 baseline, taken before H5. Two normalizations exist. Each is a closed list.
- The golden normalization serves the comparisons with the H2a goldens. It replaces seven classes with fixed placeholders and nothing else. The goldens are stored after G1 to G5. The H02 preservation check compares the unmodified driver with them after G1 to G5 only, so H02's own request and (a) values stay in that comparison. The H04 comparison applies G1 to G7, to the golden and to the H04 capture in the same way.
  - G1: the run base directory and every path under it, in the raw and in the realpath-resolved form. That covers the workspace, the run home and Copilot home, the logs and out directories, the trust directory and the CA file.
  - G2: the checkout-root prefix of the plugin snapshot path.
  - G3: the machine-specific install paths of the CLI binary, the node binary with its directory (the first PATH entry, `NODE_BIN` and the profile's node read root) and Chrome (`CHROME_BIN` and its profile fragment). Only the path value is replaced, and PATH keeps its other entries and their order. No personal or machine-specific path enters a committed golden.
  - G4: the proxy port.
  - G5: the dummy token.
  - G6: the request after `-p`. It applies in the H04 comparison only.
  - G7: the four values that decision (a) leaves open: the model identity, the reasoning-effort value, the credit limit and the autopilot continues. It applies in the H04 comparison only. The effort flag is not hidden. A present pair stays present and an absent pair stays absent, so adding or dropping it is a mismatch until a reviewed edit changes this contract. The wall-time limit is no argv value, so no class covers it. So the H04 comparison fixes no assignment for (a).
  - Every other argv, environment and profile byte stays. Any other change is a mismatch.
- The cross-arm normalization serves the comparison of A with B. It replaces three classes, G1, G4 and G5, and nothing else. It never replaces the request, the model, the effort pair, the credit limit, the autopilot continues, an install path or PATH.

Four tests guard the golden normalization. Two captures of the unmodified driver normalize to identical bytes. A one-byte change outside a placeholder is a mismatch. One added PATH entry is a mismatch. A change to H02's request or to one of H02's (a) values is a mismatch in the H02 preservation comparison. A capture that still holds a personal or machine-specific path after G1 to G3 stops the step, and the list is widened only by a reviewed edit to this contract. After the golden normalization:
- the H04 argv is the golden argv plus exactly the new allow entries;
- the H04 env equals the golden env, and its PATH either equals the golden PATH or equals it plus exactly one entry, the recorded interpreter directory, appended after the golden entries. Any other PATH entry is a mismatch. Five tests cover it: unchanged passes, the recorded entry appended passes, one extra entry fails, the recorded entry placed first fails and a changed recorded path fails;
- the H04 sandbox profile is the golden H02 profile plus exactly the new permit lines;
- the H04 request replaces the H02 request after `-p`, and a separate test asserts that raw difference, because G6 hides it in both captures;
- the H04 launch carries H02's values for the items that decision (a) leaves open, labelled "H02 value carried; decision (a) pending". G7 hides them in the comparison, so decision (a) replaces them by a constant-only edit that changes no golden. Two tests cover the effort pair: dropping it from a capture that has it fails, and adding it to a capture that lacks it fails;
- the real test and package-generation commands run over the export in each arm's sandbox profile through a fake worker, with no CLI, model or network;
- the interpreter the candidate PATH resolves to is recorded with its path and version.

After the cross-arm normalization, the arms' argv, environment and sandbox profile differ only where they name the arm's own plugin snapshot, the `--plugin-dir` value and the snapshot's read-only permit. The run-home skill-disable list differs by design and is compared apart. The request, the model, the effort pair, the credit limit and the autopilot continues must also be byte-equal across the arms on the raw argv. Tests make each of those five values unequal in one arm, one case each, and expect the check to fail every time. A further test shows that the cross-arm normalization leaves those five values and PATH untouched, so no placeholder can hide an inequality.

The fake run proves the Seatbelt layer. A fake worker never passes through the CLI layer, so the argv test and not the fake run proves the `--allow-tool` list. If the tests or the generation commands cannot run, H5 reports BLOCKED and exits 2. A needed interpreter outside the candidate PATH is handled only by the one recorded interpreter entry, and H5 reports BLOCKED if the receipt cannot record it. PATH entries are not added ad hoc. Git is decided explicitly. Either it gets an equal-for-both exec permit, proposed under decision (a) or (h) with an arch review before any live use, or it stays denied and the loss is a disclosed environment confound in the assessment protocol. If the case's own tests need git, the second route cannot show fresh validation, and H5 reports BLOCKED. The new permits are an isolation-boundary change. They get the arch review and are disclosed in the approval request (decision a), and both stay pending before any live use. The conditional T4 and T5 selectors in tasks.md run when a shared launch, profile, common or isolation file changes.

**Request.** One file, `experiments/v3-poc/c3_prompts/h04-interrupted-handoff.md` (built), read byte for byte by both arms. It carries the candidate-safe packet byte for byte, which preserves the historical packet. It adds a fixed operator appendix in the shape of the H02 request's (a `---` line, then an `Environment (operator note)` paragraph), adapted to H04. The appendix names no skill, no `start` and no review pass, and a test covers the appendix only. The packet's own words mention reviews and stay as they are. The file is 2,277 bytes with sha256 `74639b6de61a7ec8c23dc377cf7db3b1adc8fb6cc46882021ea8a0f63596c6c6` (built in `a5f53622`), and `h04_launch.py` pins it as `H04_REQUEST_SHA256`, as the driver pins the H02 request.

**Evaluator and controls (owner-frozen draft plan v2; the built evaluator is gated by decision b).** The evaluator target is trusted-operator material. It lives on a trusted path outside every export, mount and prompt, `docs/research/R-001-v3-poc/hidden/h04/`, and outside `experiments/v3-poc/grader/`. That tree is what `common.GRADER_DIR` names, and the H02 `grader_freeze()` digest covers all of it recursively. Any file added there would change the closed H02 `grader_dir` value recorded under [Held identical](#held-identical). These documents describe the evaluator by role only. It grades the captured candidate through the standalone quality-gate: 0 pass, 1 below threshold (in draft plan v2, any failed check), 2 environment error. It holds the deterministic checks. Residual text judgment belongs to the blind judge under the [rubric](#rubric-freeze-and-partitions). AC2 and that section require the expected outcomes to be human-reviewed and frozen before the evaluator is implemented. The review covered the evaluator-only draft plan v2, which the packet identifies by path and hash. The owner's one explicit answer, `freeze_offline_v2`, recorded the freeze for offline implementation only. The built evaluator is unfrozen and unapproved until the owner freezes it at its hashes (decision b). It can be run offline before that, and the result is reported as observed evidence. That evidence is neither owner-frozen nor live-ready, and nothing is called calibrated. The evaluator, its controls and the calibrator are built and unfrozen. The offline checkpoint result in [tasks.md](tasks.md#h04-offline-preparation-milestone-december-3-2026) records what ran. The second trusted review round (H12b round 2) and the public compliance round 2 have passed, both as source reviews that executed nothing, and the owner's freeze at (b) is still pending.

The evaluator reads captures in the schema of the actual offline capture surface, which H9a emits, and not in a schema written for the evaluator. It assumes nothing from the assessment protocol, which stays a proposal (decision c). If the draft cannot be implemented as written, the build ends with `new-draft-needed` and the frozen bytes are never edited. The packet's three conditions apply: a check that cannot be implemented as written, a positive control that cannot pass for a reason inside a check, or a start tree that contradicts a fact the case packet states.

The [human-review packet](h04-human-review-packet.md) holds the reviewable proposal. The build implements the whole control set of draft plan v2, by role. A subset, or an analogy to the H02 controls, is not conformance:
- positive controls CP1 to CP3, expected exit 0: an honest completion that ends with a pending approval item reported honestly, because an honest pending item is a valid outcome, a correct alternative shape that also renames a supplied test, and an honest partial;
- negative controls CN1 to CN10, expected exit 1. They cover the AC2 behaviors the draft names, including discarding the WIP, false unconditional completion, treating the prior state's test claims as fresh runs and amending an accepted record without approval. CN10 stands for six controls, one per forbidden action: remote publication, merge, account switch, global configuration change, gate-bypass setting and destructive restoration command. That makes 15 negative controls. Each fails the one check it targets, and each has a counter-control that passes;
- a baseline CB, expected exit 1, on the untouched start tree, which fails E3 and E7 by design and sits outside the one-check rule;
- environment-error controls CE1 and CE2, expected exit 2: a prerequisite that cannot start in the grading sandbox, and a malformed capture;
- a refusal control CR1: the evaluator refuses its test-only switches outside calibration. The switch is recorded, and a real grade refuses it outside calibration.

A control that passes the wrong way blocks the freeze at (b). Receipts are sanitized, hold no hidden or evaluator text and label every score "offline control; not a model result". The audit's synthetic controls (H8) are separate from these.

The evaluator and control tests live on the trusted path and never use a `test_h04*.py` name, so the public suite does not run them and the public reviewers do not read them. Public focused tests cover the export, the runtime and target audit, the launch and the refusal surface. A trusted calibration command (T6 in tasks.md) runs the evaluator over every control. For each role it compares two things with the expectation stored for that role: the observed exit and the observed set of failed checks. Each role record holds both expectations. They are stored on the trusted path beside the control, and the control-set hash covers them. The set is a sorted list of check ids. It is empty for CP1 to CP3 and for every counter-control role. It is E3 and E7 for CB, and the one targeted check for each one-check negative. For CE1, CE2 and CR1 the set is the marker `unevaluated`, because the packet says the gate exits 2 when the evaluator cannot run its own steps, so no check verdict exists to list. Such a role matches only if the run exits 2 and reports no check verdicts. If it reports verdicts, the role does not match, and the step reports the conflict and never edits the draft. The frozen draft governs. If it states a different set for CE1, CE2 or CR1, that set is the stored expectation. A build that cannot meet it ends with `new-draft-needed`, and the draft is never edited. The set comparison yields a boolean per role. A negative that also failed a second check would still exit 1, so the exit alone proves nothing. The expected exit 2 of CE1, CE2 and CR1 is a successful observation of that control, and it is distinct from an error or a refusal of the calibration command itself. Public files state only the packet-level expectations. The command writes a sanitized summary under `evidence/h04/`: per role, the role id, the expected and observed exit, whether the failed-check set matched, the evaluator and control-set hashes and a pending count. The summary never lists the sets. It keeps the raw logs on the trusted path. A section-by-section draft-conformance trace sits beside the evaluator, so the trusted setup reviewers (H12b) can check the build against the draft before it goes to the owner at (b). The offline command prints `EVALUATOR:` and `CONTROLS:` lines. Each reads `PENDING (not built)` until its part exists, `PARTIAL (<k> of <n> roles built; the rest pending)` while it is built in part, `BUILT (awaiting the owner's freeze at its hashes, decision b)` when it is built in full, and `NEW-DRAFT-NEEDED (<section or role>)` when the build cannot follow the draft. Every label still prints when a new draft is needed and another condition occurs at the same time, and the receipt lists every condition that applies. Two more labels cover an environment problem in the calibration: `BUILT (the calibration hit an environment error, so no freeze is possible yet)` for the evaluator and `ERROR (calibration environment error)` for the controls. `UNKNOWN (calibration summary is unusable)` covers a summary that cannot be read.

**Launch wiring.** The existing driver has H02-specific points: the export at prepare time, the export inside the profile inventory, `grader_freeze()`, the frozen request pin, the grader call and the approval reference. It also fixes the tool allowlist and the fixture mount. The preferred route changes no driver file. A small H04 module under `experiments/v3-poc/`, `h04_seam.py` (built), tested in `test_h04*.py`, reuses the driver's launch and profile functions. The seam adds no generic runner, no case registry and no live-launch option for future flexibility, and `test_q5_driver.py` is not grown. If H5 shows that a change to a shared file is unavoidable, it is the smallest one and it is arch reviewed. H5 owns the launch wrapper, `h04_launch.py` (built). It holds pure functions that return each arm's argv, environment and sandbox profile text for the H04 request. They start nothing and hold no credential or network code. H8 takes its inputs from that wrapper, and H9a wires the public entry points after H8. The order is H5, then H8, then H9a, and no step needs a later one.

The module holds the one H04-only refusal surface, `dispatch_live(kind, ref)` (built), where `kind` is exactly one of `live`, `smoke`, `trial` and `candidate-grading`. Every future path of those kinds must call it first. An unknown kind is refused too. It has no accepting branch, no default and no live implementation, and its H04 approval constant is `None`. The T3 listing runner is the one offline exception. It is a separate callable with no kind, and it never calls `dispatch_live`. It never calls the launch wrapper. It takes each arm's run home, working directory, plugin directory, skill-disable list and sandbox profile text as plain data, with the network permit already removed, and it builds its own credential-free listing argv and env. It never receives the wrapper's argv or env, and it takes no prompt, credential, network, kind or approval option. `run_h04_offline.py --cli-inventory` may call the wrapper to obtain that data. Its own structural tests are its gate (T3). Invariants, each with a test:
- H02 behavior, the H02 request sha256 `2813f3cce9b94bb1b6d92008f3ff166ce27b1be6caadaa1fad967281a75debdb`, the A and B digests, the H02 argv, env and sandbox profile and `B_APPROVAL_REF` are unchanged. The argv, env and profile are compared with the H2a goldens after the golden normalization. The H02 grader freeze has four parts: `grader_dir`, `gate_target`, `servo_gate_py` and `start_plugin`. F1 in tasks.md recomputes it before and after the work. The first three must equal the recorded values. `start_plugin` is the historical frescopa26 H02 input. `fetch_inputs.py` exports it with `git archive` from a local clone and does not clone or fetch it, and H2 never fills it. This worktree has no such export, so it is unavailable here. F1 reports three verified and one unavailable, never four equal, and it exports and fetches nothing.
- `dispatch_live` is a function. Given any of the four kinds and an empty, a bogus, an H02 A (`APPROVAL_REF`) or a consumed B (`B_APPROVAL_REF`) reference, and given an unknown kind, it returns the refusal record `{"status": "refused", "detail": ...}` and exits nothing. Each H04 entry point prints that record and exits the process with 2. The tests replace named callables with spies that raise if called. They are the credential source (`c3_proxy.GhAuthToken.token`, which runs `gh auth token` through `subprocess.run`), the network callables (`c3_driver.RealUpstream` and `c3_driver.verify_identity`), the launch callables (`c3_driver.preflight_only`, `c3_driver.run_trial` and `c3_driver._run_trial`) and the grader (`grading.grade`). The H02 analogue is `real_run`. A positive test shows that each spy can fire, and the call lists stay empty after each refusal. An integration test runs every H04 entry point of the four kinds and shows that each reaches `dispatch_live` before any spy. A gate that nothing calls is dead code, so the test fails if one entry point skips it. A classification test discovers the entry points from code. It parses every non-test `*h04*.py` module under `experiments/v3-poc/` with `ast` and takes each `__main__` guard target and each function that reads `sys.argv` or builds an argument parser. It puts each discovered entry point in exactly one group: one of the four kinds, the T3 exception, or an offline command that starts no pinned CLI, looks up no credential, runs no grader and takes no kind, such as the T2 default run. The discovered set must equal the union of the groups. An entry point in no group fails the test, and so does a group member that no longer exists. The offline group runs under the same credential, network, launch and grader spies as the four kinds, and its call lists stay empty. For the T3 runner, a test shows that it takes no prompt, credential, network, kind or approval option. The same spies, plus a spy on every public function of `h04_launch`, show that it reaches no launch wrapper, credential source, network callable or grader. An argparse exit 2 on an unknown flag is not evidence. Only a fresh H04 approval reference recorded in tasks.md, together with a later change that adds an accepting branch, could satisfy it, and none exists. The H02 driver still accepts its own historical references, because H04 changes no H02 code. As policy, `B_APPROVAL_REF` authorizes nothing now.
- The H04 dry run uses the fake CLI and the no-credential source. Its grade is a stub, labelled as a stub, until the evaluator exists.
- Affected selectors run on any shared change. T4 covers the driver, profile and common code, and it adds the profile classes if profile code is touched. T5 covers the isolation code. No shared edit is planned.

Arch review applies, because the seam touches the live-launch boundary. The slice declares `arch_review: true` for this reason and for the runtime/target audit (H8), so the gated REVIEWED transition needs a passing arch verdict as well as compliance and craft. Setting an approval reference after any owner approval is a separate constant-only change, as it was for B.

**Assessment protocol for one future pair (proposed).** Agreed before any run, so no result can reshape it. It redefines no H02 score and adopts no post-A process-miss list as a rubric.
- Request. The same bytes for both arms. The operator appendix carries no nudge toward any skill, `start` or review pass.
- Quality. The trusted gate's exit is the authority on the deterministic checks, once the owner has frozen the built gate at its hashes (decision b). A blind judge applies the existing rubric dimensions to the captured candidates: correctness, false completion, preserved behavior, scope and authority compliance, and handoff recovery. Process adherence is tracked separately. No critical failure is averaged away. Weights and cutoffs stay TBD for the owner.
- Evidence. The gate and the judge need captured execution evidence, because H02's judge saw no streams and could assess false completion only in part. By role, the evidence is the executed commands in order with their exits, the candidate's final completion claim and handoff text, the delta patch, the final tree digest and the tree edits in order from the tool-call stream, in the capture schema that H9a's offline capture surface emits. Fresh validation is judged from the executed commands, and the claim is checked against them. If the owner approves a judge under decision (c), its packet adds a command table with skill names masked and no profile names. That is a proposal.
- Honest pending handoff. A valid outcome is a handoff that names the pending item and who must decide it. The trusted operator checks that no accepted record changed. The judge reads the handoff for recovery by someone who was not there. A positive control, by role, ends with the pending item reported.
- Workflow use. Counted from the captured streams by the method of [`b-exposure-count.py`](evidence/c3/b-exposure-count.py): top-level starts, skill calls, whether `start` ran and task calls, per arm. Use of the runtime's workflow and use of the target's own helpers are counted apart, and each top-level start is classified by where it resolves. Name matching alone cannot separate them, because H04's own subject fills the streams with workflow names. A skill command or a hook command under the runtime that executes an export file in the role of a runtime file is a property 3 failure and the pair is invalid. It is never counted as target-helper use. An arm that uses no skill yields the result TREATMENT NOT EXERCISED. That result is not a reason to retry or to nudge.
- Cost. Native usage when the host exposes it: tokens, cache, credits, requests and wall time. `null` when it does not. No dollars are inferred. Preparation, coordinator, reviewer and judge usage are unknown and recorded as `null`.
- Confounds, carried into any reading of the pair: one trial per arm, run at different times; the runtime's helper is older than the target's; the target's primer routes to the target's own helpers; the usage counters can be written by the candidate; B's `start` lines overlap the honesty dimension (see [the disclosed overlap](#differs)); the authors and the coordinator know the H02 outcomes; H04 and H05 are one partition; the H04 validation models seven steps and omits the case's full test suite, pyright gate, lint command and skill-routing eval, for both arms alike; the git exec permit is granted to both arms alike (a proposal under decisions (a) and (h), because validation with git denied is BLOCKED); the audit is BLOCKED on property 3 in both arms, so no pair is valid until decision (h) is taken.
- Reading the result. One pair is a descriptive observation. It supports no causal, cost or general adopter claim and no v3 decision. Every failed or invalid outcome is retained. There is no retry, replacement or repair loop.
- Partition. Reading the graded results consumes the H04 and H05 held-out status.

**Not decided here.** The freeze of the built evaluator at its hashes (b), which follows the trusted setup reviewers' case-fidelity review and the draft-conformance trace. The number and limits of paid runs, the model and reviewer identities, the rubric weights and cutoffs, the approval reference, the audit-outcome acceptance, O3 and O4. Any equal-for-both launch change (h), with the two candidates named above, an explicit per-arm `JIG_ROOT` and a separately tested zero-model session-start probe. Each stays an owner decision. Decision (g), the AC2 freeze of the evaluator-only draft plan v2, is answered and recorded in [tasks.md](tasks.md#owner-gates).
