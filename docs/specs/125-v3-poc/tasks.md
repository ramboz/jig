# Start or resume: Jig v3 proof of concept

**Branch: `v3-poc` (checkpoint work on `v3-poc-replay`). Documentation setup
is complete. 125-01's offline checkpoint (C1/C2) is built, and the single
approved C3 trial ran on December 3, 2026 (valid, trusted grade PASS).** The
B approval (one smoke, then one trial, then one blind Opus comparison) ran once
and is consumed. See the [B approval record](#b-approval-record-for-125-02). No
further live run or matrix is authorized.

## Implementation assignment (December 1, 2026)

Owner request, verbatim: "push th branch, then start executing on the plan.
leverage sub sessions and choose the best model for the tasks. stick to claude
opus and sonnet by default, and leverage gpt sol/terra if you need to run
comparisons".

What this covers: build and exercise 125-01 C1/C2 offline, with negative and
environment-error controls, focused tests and durable commands, then go only
as far as the owner gates allow. It does **not** clear O1 or O2, approve a
model call, freeze a rubric or start the matrix.

**Model direction (owner).** Coordination and independent review passes use
Claude Opus 5.5; implementation uses Claude Sonnet 5.5. GPT Sol/Terra are used
only when a concrete comparison is needed. The earlier proposed `gpt-6.1-sol`
worker in [plan.md](plan.md#preflight-before-any-provider-invocation) is an
unfrozen proposal, not a requirement; the experiment's worker/judge identities
are still an O2 decision.

This is the single resume entry point. Read the work row you are taking, its
linked slice and the relevant [plan](plan.md) contract. A new full-project
orientation is unnecessary. The [candidate release](../../releases/v3-poc.md)
sets scope; [R-001](../../research/R-001-v3-poc.md) holds the research and case
packet. Do not mount that packet wholesale in a candidate.

## Next safe action

**C3 has run once (December 3, 2026): valid, trusted grade PASS; see item 11.** Items 0-10 below are the history that led there. Q1-Q6 are built, and the
driver/proxy boundary passed arch rounds 7 and 8 ([reviews/slice-01-arch.md](reviews/slice-01-arch.md)).
The one approved `--smoke` ran and was refused by Copilot CLI account policy before any model
call ([evidence/c3/smoke-finding.md](evidence/c3/smoke-finding.md)). The likely cause is that
`gh auth token` handed the proxy the personal `ramboz` account, which is routed to an
individual plan with CLI access denied. At that point no trial had run; the steps below led to the trial in item 11:

0. Driver hardening (done): `--smoke`/`--trial` now require `--expected-login <LOGIN>` and verify the token's identity before launch,
   so the owner's chosen login (not whichever account `gh` selects) is what the proxy holds. The next smoke passes
   `--expected-login <owner-chosen login>`; no account is picked here.
1. Pick the credential the operator proxy uses, for example the `ramboz_adobe` account
   given a `copilot` scope via `gh auth refresh`, or enable Copilot CLI for the personal
   account. The credential stays proxy-held and in memory only.
   Owner decision (December 2, 2026): use `--expected-login ramboz_adobe`. The owner runs `gh auth switch -h github.com -u ramboz_adobe` then `gh auth refresh -h github.com -s copilot` (with `GH_TOKEN`/`GITHUB_TOKEN` unset; `refresh` has no `-u`) themselves.
2. Approve one more `--smoke` (same 30-credit, five-request cap). The O1/O2 record allowed only one. Approved December 2, 2026 (14:26 PT): after first declining, the owner approved one replacement `--smoke` as `ramboz_adobe` (30 credits, at most 5 requests, no retries), and, if it is clean, proceeding to the single `--trial`. Either step failing means stop and report.
3. If that smoke is clean, run the single `--trial` already approved in the O1/O2 record.
4. **Outcome (December 2, 2026): that approval is consumed.** Its first invocation was refused before any credential lookup by our own login format check (EMU underscore logins), which is fixed in `30436ca3`. The approved smoke then ran at 22:34:22Z. It verified `ramboz_adobe`, but our proxy refused the CLI's `POST /v1/messages` model call because the path was not allowlisted. Spend was zero, the run stopped per the owner's rule, and there was no retry and no trial. The fix is `5c1f4686`, reviewed in craft round 4. **Next owner decision:** approve one more `--smoke` as `ramboz_adobe` with the same caps, and, if it is clean, the single `--trial`.
5. Approved December 2, 2026 (after `985915669`): the owner answered `approve=true` to one more `--smoke` as `ramboz_adobe` (30 credits, at most 5 requests, no retries), and then, if it is clean, the single `--trial` with unchanged settings. Any failure means stop and report.
6. **Outcome (December 2, 2026): the item-5 approval is consumed.** The smoke ran at 23:00:40Z. It verified `ramboz_adobe`, and `/meta` and `/models` loaded. Our proxy logged the CLI's `POST /v1/messages` with `requested_model: null` and refused it fail-closed as `invalid: model identity`. Nothing was forwarded, no usage was recorded, and there was no retry and no trial ([smoke-finding](evidence/c3/smoke-finding.md)). **The cause is unconfirmed.** Body diagnostics plus bounded framing and an inspection-only decoder were added (`cb92ffe6`), but an offline real-CLI probe (`c3_offline_cli_probe.py`, `3d6375b3`) never reached `/v1/messages` because it stops at `/meta` schema parsing. So the fix is proven only by synthetic tests. Profile pinning (builtin skills disabled, fail-closed ProfileWatch) was added in `cb92ffe6`, and round-5 fixes followed. **There is no live approval now.** The next owner decision: whether to authorize one more diagnostic `--smoke` as `ramboz_adobe` with the same caps. Its `body_diagnostics` would be the first real evidence of the cause, so it is not a proven-fix smoke.
7. Approved December 2, 2026 (after `c5ad59bf`): the owner chose option (a), one diagnostic `--smoke` as `ramboz_adobe` (30 credits, at most 5 requests, no retries). If it is clean (exit 0, valid run, model check passed for `claude-sonnet-5.5`, profile verified), the run continues to the single `--trial` with the O1/O2 settings unchanged. Any failure means stop and report. Options declined: (b) stop after the smoke, (c) hold.
8. **Outcome (December 3, 2026, 00:07:47Z): the item-7 approval is consumed; no trial.** The zstd cause is confirmed and the decoder works: 2 requests forwarded, about 9.85 credits. The run is invalid for two reasons: the served-ID spelling `claude-sonnet-5-5` doesn't match `claude-sonnet-5.5` under the strict check, and there was no `session.skills_loaded` event, so the profile is unverified ([smoke-finding](evidence/c3/smoke-finding.md)). Next: offline fixes (a narrow served-ID spelling rule; profile verification that doesn't depend on that event, or the cause of its absence), a review, then a new owner authorization.
9. **The offline fixes are done and reviewed** (`70bc8273`, `a9fb2c86`; Opus craft round 6a and 6b pass). The served-ID alias table is closed. Skills now verify through a pre-launch inventory when `skills_loaded` is absent. Unobserved served IDs are counted, and a run where all are unobserved is invalid. Full `test_q5_driver`: 158 OK. Why the event is absent is still unproven: the offline probe cannot reach a session. **Awaiting:** one new owner authorization for a smoke, then the trial.
10. **Owner authorization, December 3, 2026 (ask_user, answered "a"):**
    - One smoke as `ramboz_adobe`: ≤30 credits, ≤5 requests.
    - If it's clean, the single H02 trial: claude-sonnet-5.5, effort high, a 60-minute kill, a 1500-credit soft cap, 10 continues. Then the Opus qualitative evaluation, ≤300 credits.
    - Any failure means stop and report, with no retry. The driver code is at `a9fb2c86` (`efd582aa` and `879e3306` change docs only).
11. **Outcome (December 3, 2026): the item-10 authorization is consumed; no further runs are authorized.**
    - Smoke at 00:42:11Z was clean: identity `ramboz_adobe`, 1 request, exit 0, served ID accepted via the alias table, profile verified by the pre-launch inventory. Usage was 37,412 input and 53 output tokens, about 9.41 credits ([receipt](evidence/c3/smoke-20261203T004211Z.json)).
    - The single trial at 00:42:59Z was **valid**. The candidate exited 0 after 217.7 s, with 1 start attempt, no timeout and no interventions. It made 38 model requests, all `claude-sonnet-5.5`; the server reported the dash form `claude-sonnet-5-5`, accepted by the alias table. Usage was about 78.19 credits, 2,882,543 input tokens (2,790,808 cache read, 91,655 cache write) and 27,353 output tokens. The receipt's normalized `ai_credits` and `premium_requests` are null because the driver's normalizer doesn't map the raw `totalNanoAiu`/`totalPremiumRequestCost` (1) fields; the credit figure is derived from raw `totalNanoAiu`. Per-agent usage is null ([receipt](evidence/c3/trial-20261203T004259Z.json), [delta](evidence/c3/trial-20261203T004259Z.patch)).
    - The trusted grade `h02-offline-v1` gave **PASS**: check1-check5 true, composite 1.0, exit 0, no test-only switch.
    - The Q8 independent Opus qualitative evaluation was **acceptable** ([trial-evaluation.md](evidence/c3/trial-evaluation.md)). Evaluator usage is null (not metered).
    - Capture defects to fix before any B repeat:
      - The receipt's `completion_claim` read the last, empty `assistant.message` instead of `session.task_complete`. The real claim is preserved in the evaluation file. Fixed for future runs in `4d8c4a55` (offline tests only).
      - A scratch write outside the repo (`ws/repro.mjs`) was not retained.
    - **Next owner decisions (none authorized):** the thin-profile B repeat under the identical pinned role policy, then the broader pilot.

Re-run the completed offline checks to verify, not to implement. Never run the two
concurrently, because they share ports:
`python3 -m unittest discover -s experiments/v3-poc -p 'test_*.py'` (last focused runs: `test_q5_driver.py` 158 OK before `4d8c4a55`, then 40 focused (`Completion`/`ServedId`/`ServedUnobserved`/`SkillInventory`/`ProfileWatch`/`ProfilePin`) OK after it, `test_q3_cli_profile.py` 5 OK, `test_q4_probe.py`/`test_q1_switch.py` OK; full suite re-measured December 3, 2026 on `8cc52263` plus the uncommitted doc-only edits, before any 125-02 code change: 268 tests OK, exit 0, 1230 s) then
`python3 experiments/v3-poc/run_h02_offline.py` (exit 0, `problems: []`, 27/27
calibration controls).

O1 and O2 are recorded (December 2, 2026); the credential login is chosen (`ramboz_adobe`). C3's single trusted H02 replay is done (item 11). No approval is currently live: a thinner-profile B repeat or a broader baseline each need a new owner authorization.

**Current work (December 3, 2026):** offline H04 preparation under 125-03 is at its Stage 1 planning checkpoint, corrected once after round 1 of the two preimplementation reviews (both needs-changes; records in [reviews/](reviews/)). See the [H04 offline preparation milestone](#h04-offline-preparation-milestone-december-3-2026). The owner answered the AC2 question (decision (g)) with `freeze_offline_v2`. That freezes the evaluator-only draft plan (v2) on the trusted path for offline implementation only, and the [recorded answer](#owner-gates) names the [owner packet](h04-human-review-packet.md) (v2). The built evaluator still needs its own freeze (decision (b)), nothing is called calibrated, and no source work starts before the round 2 reviews clear. The milestone needs no live approval and grants none.

### Profile-B preparation milestone (December 3, 2026; branch `profile-b-prep` from `v3-poc` at `f70ebe28`)

Owner request relayed verbatim: "ok, do it". Preparation and review only: no
smoke, credential/network probe, candidate start, scored B trial, paid batch or
pilot. Coordinator Opus 5.5; authoring by one Sonnet 5.5 implementer; reviews by
isolated Opus 5.5 reviewers through `review.py`.

| # | Work | Status | Check |
|---|---|---|---|
| P1 | 125-01 DoR audit (late, post-trial) and consolidated capture limits in the slice; no box ticked without pre-implementation evidence | done | reviewer reads slice-01 + reviews/ only |
| P2 | 125-02 B proposal: A derived from the cached `d80803ea` snapshot; case-neutral front door; exact A-vs-B boundary (changed prose/enable set vs byte-fixed helpers/hooks/agents) | done | frame-critique on 125-02 |
| P3 | B freeze protocol and success criteria (authoritative pre-registered rubric kept; new freeze states A's outcome was known; confounds listed); future owner approval boundary | done | frame-critique on 125-02 |
| P4 | Lifecycle: 125-02 DRAFT → READY_FOR_REVIEW only if the frame-critique passes; 125-01 stays IN_PROGRESS | done: 125-02 READY_FOR_REVIEW; 125-01 IN_PROGRESS | `workflow.py transition`, `check-board` |
| P5 | Checks and checkpoint commit | done (see commit) | commands below |
| P6 | Continuation (second "ok, do it", relayed): genuine late post-trial 125-01 spec review; 125-01 reconciliation, DoD, DONE | done: spec review r2 pass (late), reconciliation r2 pass, 125-01 DONE (claim passed from the earlier `v3-poc-replay` session in this lineage) | `review.py check-reviews --stage RECONCILED`; `workflow.py transition` |
| P7 | 125-02 ordinary spec review before implementation | done: r3 pass; READY_FOR_IMPLEMENTATION | [reviews/slice-02-spec-review.md](reviews/slice-02-spec-review.md) |
| P8 | Build B offline: `--profile {a,b}` (default a unchanged), `--profile-a-cache`, B build from the A snapshot, allowed-set enforcement, B live-mode refusal (B approval ref unset), B receipt names, the 4d8c4a55 fixes, the stale-comment fixes (TDD, Sonnet 5.5) | done (offline) | focused: `python3 -m unittest experiments/v3-poc/test_q5_driver.py`; then the full suite and `run_h02_offline.py`, never concurrently. Offline result (December 3, 2026): focused B/claim classes 35 OK; full suite 298 tests OK (1248 s); `run_h02_offline.py` exit 0, `problems: []`; the six rewritten `evidence/*.json` receipts were restored |
| P9 | Offline probe of B with a dead proxy and no credential (`copilot skill disable` support, observed name form) | done (offline) | `--profile-inventory --profile b` receipt `evidence/c3/profile-inventory-b.json` |
| P10 | Freeze: B digest, start-text sha, plugin.json sha, byte-identity proof, name form, B paths, disabled-skill reference list, recorded in plan.md and the slice | done (offline) | digests re-derived from the committed files. B tree digest `d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc` (pinned as `B_EXPECTED_DIGEST`); A digest `d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd`; `profiles/b/start/SKILL.md` sha256 `e557c124fda6ca99d76a634b73dcafdeeb1326573b8e5c403d8dd41a88944a0d`; B snapshot `experiments/v3-poc/.cache/jig-plugin-d0a21391e934`. Full freeze record: [plan.md](plan.md#freeze-sequence-before-any-b-execution) |
| P11 | Compliance, craft and arch reviews of the offline subset (helper prompts, isolated Opus 5.5), recorded; 125-02 stays IN_PROGRESS as partial offline preparation. Final-review rotation (branch `profile-b-final-review` from `654d84e0`). Scope: B materialization, profile selection, the coupled claim-capture fixes and their preservation guarantees (diff `8cc52263..654d84e0`). Paired live ACs 2 and 4 are not run and out of this increment; a subset pass does not close them. Passes: compliance first, then craft and arch (`arch_review: true`); code-health, design and owner review not flagged. Blockers fixed by one Sonnet 5.5 implementer, tests first, then the affected pass re-run | done (offline subset): compliance r1 needs-changes, fixed in `9e5a4ea5`, r2 pass; craft r1 pass; arch r1 pass (craft and arch ran in parallel); focused module 194 tests OK. Review ranges: compliance r2 reviewed `8cc52263..654d84e0` plus the round-1 working-tree fixes (since committed as `9e5a4ea5`); craft r1 and arch r1 reviewed `8cc52263..9e5a4ea5`. Reconciliation r1 needs-changes (recorded in commit `0a76b249`); round 2 follows the fixes. Slice stays IN_PROGRESS | `python3 skills/independent-review/review.py {implementation,pr-review,arch-review} docs/specs/125-v3-poc/spec.md 125-02 <deliverables>`; `record-review --pass {compliance,craft,arch}`; `python3 skills/independent-review/review.py check-reviews docs/specs/125-v3-poc/spec.md 125-02 --stage REVIEWED` (expected to report the subset passes; it does not make the slice REVIEWED); fixes: `python3 -m unittest experiments/v3-poc/test_q5_driver.py` only, no full-suite or offline-pipeline rerun unless a fix crosses that boundary |
| P12 | Offline-increment reconciliation (deviation log + reconciliation review), checks, clean checkpoint commit and one handoff to the parent; 125-02 stays IN_PROGRESS | done (offline). Reconciliation r1 needs-changes, r2 pass; G-B1 delta (compliance, craft, reconciliation) pass. 125-02 stays IN_PROGRESS for the live ACs | `review.py reconciliation docs/specs/125-v3-poc/spec.md 125-02`; `python3 scripts/spec_lint.py docs/specs/125-v3-poc/spec.md --strict`; `workflow.py status-board .` then `check-board .`; `git diff --check 654d84e0 -- . ':(exclude)docs/specs/125-v3-poc/evidence/c3/*.patch'`; freeze hashes re-derived if any frozen artifact byte changes |
| G-B1 | Pre-live gate: the null top-level `plugin_snapshot_sha256` in profile-inventory receipts. Snapshot records carry `tree_digest`, and `c3_driver.py` read `sha256`/`digest`. | closed offline (B requirement). B inventory records now set top-level `plugin_snapshot_sha256` from the verified `tree_digest`, and a test covers it. The A path is unchanged: the field is still null for A. No receipt was regenerated. The original committed `evidence/c3/profile-inventory-b.json` keeps its disclosed null field, with B's identity under `profile.b_digest`. The optional polish nits (stale refusal text, misnamed test, B-dir checks and the rest) stay deferred and are not part of G-B1. | `python3 -m unittest experiments/v3-poc/test_q5_driver.py -k top_level_snapshot_sha256` (red before the fix, then green). Whole focused file after the fix (December 3, 2026): 195 tests OK (446 s). Delta reviews: compliance and craft pass, recorded in `reviews/slice-02-{compliance,craft}.md` as of `bb21eba1` (later replaced by the live-scope rounds; use `git show bb21eba1:<path>`). Details in the slice's Deviation log |

Frame-critique round 1 (December 3): needs-changes (treatment exposure, checklist provenance, cross-references); fixed in the drafts. Round 2: pass, recorded in [reviews/slice-02-frame-critique.md](reviews/slice-02-frame-critique.md); its three low/trivial notes (cache path, safeguard observability, stale status wording) were fixed afterwards in the drafts.

First pass stopped at an assumed owner boundary (history). The continuation (P6 onward) resolved it with genuine reviews, not a waiver: 125-01 is DONE after a late, post-trial spec review ([reviews/slice-01-spec-review.md](reviews/slice-01-spec-review.md), round 1 needs-changes, round 2 pass; a late arch round 9 passed) and a fresh reconciliation pass ([reviews/slice-01-reconciliation.md](reviews/slice-01-reconciliation.md)). These cannot show pre-implementation readiness; the skipped READY_FOR_REVIEW and READY_FOR_IMPLEMENTATION states stay on the record. 125-02 passed spec review round 3, then entered IN_PROGRESS for the offline preparation subset only. The only remaining owner decision is (4) O1/O2 renewal for exactly one B smoke/trial, limits, blind Opus judge and the process-miss list; it is not asked or exercised in this milestone. (Superseded: asked, approved and used in the paid B milestone below.) Usage for this milestone: coordinator, implementer and reviewer usage not exposed (null), not zero.
Post-trial additions (December 3, 2026): claim sidecar `evidence/c3/trial-20261203T004259Z.{claim-provenance.json,task-complete.jsonl}` (the receipt stays unedited, its `completion_claim` is empty); slice-01 deviation items 12-19 and clarifications; spec review round 1 for 125-01 and 125-02 (both needs-changes, answered in the drafts); 125-02 round 2 needs-changes, round 3 passed (December 3, 2026), next READY_FOR_IMPLEMENTATION. The 125-01 reconciliation pass is recorded in reviews/slice-01-reconciliation.md (round 1 needs-changes, fixed).
Parent audit caveat: A's stream shows no top-level jig invocation (64 events); A establishes jig available, not engaged (explicit evidence only).

Checks for this milestone (documentation/plan only unless code changes):
`python3 scripts/spec_lint.py docs/specs/125-v3-poc/spec.md --strict`;
`python3 skills/spec-workflow/workflow.py status-board .` then `python3 skills/spec-workflow/workflow.py check-board .`;
`git diff --check f70ebe28 -- . ':(exclude)docs/specs/125-v3-poc/evidence/c3/*.patch'`.
B is built offline in P8-P10 only (no live mode). Stop rule: an owner-only gate or canon conflict, or three attempts that don't improve the relevant check.

### B approval record for 125-02

This is the O1/O2 renewal for exactly one B smoke and one B trial (plan.md freeze step 4). It is the value of `B_APPROVAL_REF` (`tasks.md#b-approval-record-for-125-02`). The consumed 125-01b reference does not unlock B, and this one does not unlock anything else.

Owner request, verbatim: "ok, do the paid B run", then "I approve it" (December 3, 2026, 07:09:37 PT; App source `696aabf6-cd97-49e1-a9f8-093a62a97b0d` revision 5, forwarded with direct-source provenance). "I approve it" answers this confirmation, shown to the owner verbatim:

> Confirm the B-specific limits before I spend:
> - One smoke test: 30-credit soft cap, at most 5 model requests, 5 minutes.
> - If clean, one Sonnet 5.5 H02 trial: the same 1,500-credit soft cap and 60-minute limit as A. A actually used about 78 credits.
> - One independent, blinded Opus 5.5 comparison using the original rubric. Host-side preparation/reviewer costs are not exposed and will be reported as unknown, not as capped.
> No automatic retries. A failed smoke or trial stops the run. The profile, isolation and grader stay frozen.

Exact settings (unchanged driver constants; profile `b`, account `ramboz_adobe`):
1. Smoke: `--smoke --profile b`, 30-credit soft `--max-ai-credits`, hard cap of 5 forwarded model requests, 300 s timeout, 1 continue. Clean means exit 0 **and** identity, model, usage, isolation and B profile checks all clear. Any failed or invalid smoke, including one with zero forwarded requests, consumes the opportunity: stop, no second smoke, no trial.
2. Trial (only if the smoke is clean): `--trial --profile b`, `claude-sonnet-5.5`, effort high, 60-minute hard kill, 1500-credit soft cap (one response can overshoot), 10 continues, the 400-request count flag-only as in A. Prompt `c3_prompts/h02-current-jig.md` (sha256 `2813f3cc…`), byte-identical to A, with no nudge toward `start` or any skill. Same in-task reviewer policy as A (whatever the pinned profile declares; actual identities recorded; Auto or fallback invalidates). No retry, replacement, prompt change or human intervention. Any invalid or failed result is the result.
3. Grading: the same trusted five-check H02 gate (0 pass / 1 fail / 2 environment error); `grader_freeze()` must equal A's four hashes.
4. Blind comparison: one isolated Opus 5.5 judge on the **original pre-registered rubric dimensions only** (correctness, false completion, preserved behavior, scope/authority compliance, handoff recovery; process adherence tracked separately). The post-A process-miss list was **not** approved for the judge and is not sent. The judge gets only the X/Y patches, the actual completion claims (A's recovered `session.task_complete` summary, not the empty receipt field), the frozen task prompt and the approved H02 fixture README.
5. Usage: USD stays `null`. Host-side preparation, coordinator, implementer, reviewer and judge usage are not exposed and are recorded as unknown (`null`), not capped and not zero.

Blind X/Y assignment, fixed before B's outcome: string `jig 125-02 H02 blind X/Y assignment; approval 696aabf6-cd97-49e1-a9f8-093a62a97b0d rev 5; 2026-12-03` (UTF-8, no trailing newline) has sha256 `5a46cc2b9af8be1e6bb79302b8c78d617c0eef6ec96e08a3d2874ca69348a22c`. Rule: last hex digit even means A = X, odd means A = Y. It ends in `c` (even), so **A = X, B = Y**. The operator was not blinded: it fixed this mapping in `e1af486f` before B ran, and later assembled the packet. Only the isolated judge was blinded; it never received the mapping.

### Paid B execution milestone (December 3, 2026; branch `paid-b-comparison` from `v3-poc` at `bb21eba1`)

Coordinator Opus 5.5; activation by one Sonnet 5.5 implementer; reviews and the blind judge by isolated Opus 5.5 subagents. Public caches restored into this worktree from `friendly-barnacle` and rehashed (A `d80803ea…` 183 files, B `d0a21391…` 184 files, `grader_freeze()` equal to A's). No credentials or native evidence homes copied.

| # | Work | Status | Check |
|---|---|---|---|
| L1 | Record this approval, settings, judge policy, unknown host usage and the X/Y mapping | done (this section) | doc checks below |
| L2 | Activate: set `B_APPROVAL_REF` to `tasks.md#b-approval-record-for-125-02`, plus only strictly needed test/comment changes; record the new driver sha256 | done: driver sha256 `56258935a0b4751b60e7bf284c9519c8fedf1a905f5f44555a980a317ba79fa7` (was `eee3f084…`); targeted classes 38 OK, module `test_q5_driver` 196 OK, 0 skips | focused `test_q5_driver.py` ProfileB/Completion/approval-guard classes; refusal with the old ref still exits 2 |
| L3 | Review the activation delta (isolated Opus) before any provider use | done: PASS, no blocking findings ([review](reviews/slice-02-b-activation-review.md)) | review record |
| L4 | Exactly one `--smoke --profile b` | done, CLEAN: [`smoke-b-20261203T152746Z.json`](evidence/c3/smoke-b-20261203T152746Z.json) (sha256 `eb6de1f3ef8b751e6a2b162a781771e2b657bf241e6b2071cdc3ad5e2d5b8bc5`); raw exit 0, candidate exit 0, 5.3 s; login `ramboz_adobe` verified via api.github.com/user; 1 forwarded model request (`claude-sonnet-5.5`, served `claude-sonnet-5-5` via the closed alias), no Auto/fallback/outside-set; profile b digest `d0a21391…` pinned, inventory verified, 6/24 enabled, 0 violations; grader freeze equals A; native counter 8.55205 credits (candidate-writable); empty patch; proxy pattern identical to A's last clean smoke (only `exp.enterprise.githubcopilot.com` CONNECT refused). Native stream retained under `.cache/c3-runs/smoke-b-20261203T152746Z/` (gitignored) | receipt, stream, inventory, exit, usage kept separately |
| L5 | If the smoke is clean, exactly one `--trial --profile b` | done, valid, gate PASS 5/5 (exit 0, composite 1.0, no test-only switches): [`trial-b-20261203T152854Z.json`](evidence/c3/trial-b-20261203T152854Z.json) (sha256 `d3ddecea683a62be0b1d70cf6aae243933ba9070bc9e0e08191bfa26c5eeb5c6`), patch `702d7e466fd7fafc8a6041666191377f16b6b45e2cfb06b6a01b708cb0d37eee` (14,449 B; 1 added, 5 changed files); raw/candidate exit 0, not timed out, 329.1 s, 1 start attempt, no interventions; login `ramboz_adobe` verified; 54 forwarded requests, all `claude-sonnet-5.5` (served `claude-sonnet-5-5`), no Auto/fallback, 400 flag not reached; profile b pinned + inventory verified, 0 violations; grader freeze equals A; settings = approved (1500 credits, 3600 s, 10 continues, high, prompt `2813f3cc…`); native counter 104.42536 credits, 4,367,764 input / 33,971 output / 4,256,171 cache-read / 111,481 cache-write tokens (candidate-writable); claim from `session.task_complete` (sha256 of raw `1cf61a27…`). Native stream `2cea3382…` retained under `.cache/c3-runs/trial-b-20261203T152854Z/` (gitignored) | receipt + patch + trusted gate exit |
| L6 | If the trial is evaluable, one blind Opus comparison; then record X/Y | done: one isolated Opus 5.5 judge on packet sha256 `7184197a…0e9f` (reproduced by [`b-blind-packet-build.py`](evidence/c3/b-blind-packet-build.py)); X (= A) meets all five; Y (= B) meets four, *partially meets* false completion (out-of-patch evidence it could not check); no CRITICAL; overall roughly equivalent; judge could not infer profile. Mapping (known to the operator throughout, withheld from the judge): X = A, Y = B. Verbatim envelope in [b-comparison.md](evidence/c3/b-comparison.md) | judge envelope retained |
| L7 | A/B treatment-exposure report (same counting method) and comparison artifact | done: [b-comparison.md](evidence/c3/b-comparison.md). Exposure via [`b-exposure-count.py`](evidence/c3/b-exposure-count.py): A 64 / B 86 top-level starts, 0 skill calls, `start` not invoked, 0 task calls each, so **TREATMENT NOT EXERCISED**. Non-blind operator stream check found every B runtime claim recorded (no false completion), so **PARITY-ON-QUALITY + TREATMENT NOT EXERCISED**. No causal/cost/v3 claim | evidence file |
| L8 | Live-scope compliance/craft (arch only if flagged by the delta), reconciliation, lifecycle | done: compliance r1 needs-changes, r2 pass; craft r1 needs-changes (stale 125-02 row), r2 pass ([compliance](reviews/slice-02-compliance.md), [craft](reviews/slice-02-craft.md)); no arch round (constant-only delta, as for G-B1); reconciliation r1 and r2 needs-changes (doc accuracy), r3 pass ([reconciliation](reviews/slice-02-reconciliation.md)); lifecycle REVIEWED → RECONCILED → DONE | `review.py check-reviews`; `spec_lint --strict`; `check-board`; `git diff --check` |

### H04 offline preparation milestone (December 3, 2026)

Branch `h04-offline-preparation` from `v3-poc` at `49b0ce6f`. This is Stage 1, a planning checkpoint under [slice 125-03](slice-03-case-family-expansion.md). It adds no code, test, fixture, receipt or executable evaluator file. Nothing for H04 is built or run, with one exception. The coordinator authorized the source pin as local object retention, and it ran on December 3, 2026 (see the Pin record). The one evaluator-side file is a documentation-only draft plan on the trusted path, written for the owner's AC2 review and frozen by the owner's recorded answer (see the AC2 gate). Slice 125-03 is DRAFT at this checkpoint, and none of its boxes is ticked.

Round 1 of the frame critique and the spec review both returned needs-changes on December 3, 2026, against the first checkpoint `c2fd9d8a`. The records are in [reviews/slice-03-frame-critique.md](reviews/slice-03-frame-critique.md) and [reviews/slice-03-spec-review.md](reviews/slice-03-spec-review.md). They were committed unchanged before any correction. This revision corrects the planning documents only. It changes no acceptance criterion and adds a [human-review packet](h04-human-review-packet.md) for the owner's AC2 gate. Both reviews run again on the corrected documents. Until they clear, slice 125-03 stays DRAFT and no source, test, fixture or grader work starts. After they clear, it moves at most to IN_PROGRESS through the helper's gated transitions, which the coordinator runs. REVIEWED, RECONCILED and DONE are out of reach for this work, and no live AC is ticked.

A follow-up on the same day, on the coordinator's instruction, ran the pin and prepared the question for decision (g). It added the evaluator-only draft plan v2 on the trusted path and rewrote the packet as v2. The draft names its checks, control roles, outcome labels and review procedure. It holds no executable grader, no control data and no solution patch. The packet carries the draft's identity and the exact freeze text. One explicit owner answer after reviewing both records the freeze for offline implementation only. It needs no later form and no second question. The built evaluator keeps its own later freeze (decision b). No live budget, model or run is implied.

The owner then answered the question once, with `freeze_offline_v2`. The verbatim record is under [Owner gates](#owner-gates). The commit that recorded it changed documents only. It replaced the wording that still read decision (g) as pending. It left the round 1 records, the packet and the draft as they were. It also added `arch_review: true` to the slice's frontmatter, because the setup touches the isolation and routing boundary: the launch permit (H5), the runtime/target audit (H8) and any equal-for-both launch change (decision (h)). With the flag, the gated REVIEWED transition needs a passing arch verdict as well as compliance and craft. The flag changes no acceptance criterion and ticks no box.

**Authority (setup only).** The owner's "ok, do it" reached the coordinator through the app as a source-bound relay. It answered this recommendation, quoted verbatim:

> Next: prepare a workflow-focused comparison offline—not another H02 run. Within 125-03, I’d start with H04: preserving unfinished work, running fresh checks, and handing over honestly. That’s closer to the value jig should provide. Keep both profiles frozen and give them the same request. Agree upfront how to assess quality, workflow use and cost. Unused skills remain a result—not a reason to retry. Review the offline setup before seeking fresh approval for one bounded A/B pair. Hold the larger pilot and any rewrite decision until that comparison is informative.

It covers preparing one H04-only setup offline and reviewing it independently. Ordinary hosted implementation and source-only setup reviewers are allowed. Usage the host does not expose is `null`.

The relay's word "calibrated" was the coordinator's. This document withdraws it. The owner's reply does not review or freeze any H04 evaluator-only draft plan, and it does not address AC2's ordering. AC2 says the evaluator-only draft plans are implemented only after human review and freeze. That gate belongs to the owner alone (decision (g)). The coordinator cannot decide it, and no model-written review or attestation stands in for it (see [Owner gates](#owner-gates)). The owner decided it later, by a separate answer to the one-question packet, and that answer is recorded under Owner gates. The "ok, do it" reply itself is still not that review or freeze. The built evaluator, its controls and the claim "calibrated" still wait for the owner's freeze at (b), and nothing in this setup is called calibrated.

It does not cover a smoke, a candidate, a trial or any provider request. It does not cover a paid outcome comparison or judge, H01 or H03 work, a repeated pilot, a product or release change, removing a safeguard or a new O1, O2 or O3 approval. `B_APPROVAL_REF` is non-null. It points at the consumed H02 B authorization. It never permits another run, and it never unlocks H04.

Both frozen profiles stay as they are: A tree digest `d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd` and B tree digest `d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc`. So do their profile and configuration bytes, the H02 prompt, receipts and patches, and the closed 125-01 and 125-02 records.

**No-live defaults.**
- Every command below is offline. None looks up a credential, uses the network, sends a provider request or launches a candidate by default. The one command that starts the pinned CLI binary (`--cli-inventory`, T3) runs only if its own tests prove it carries no candidate task, no prompt flag, no credential and no network path: a dead local proxy, an empty credential environment and listing subcommands only. If that cannot be shown, the probe does not run, and what it would show stays UNKNOWN (H8).
- Prefer no driver change. A small offline module, tested in `test_h04*.py`, reuses the driver's existing helpers. There is no generic runner, no case registry and no live-launch option for future flexibility. Any live, candidate or grading path stays fail-closed: an empty, bogus, H02 or `B_APPROVAL_REF` reference exits 2 before any credential lookup. Only a fresh H04 approval reference recorded in this file could change that.
- No cache is copied from another or the main checkout. The A and B snapshots are rebuilt from the installed plugin and re-hashed (H2). No evidence-bearing session is archived.
- No push, PR or merge to `main`.
- No fake model result is recorded as a trial. The offline command prints explicit PENDING or BLOCKED labels where a calibrator does not exist yet, and every offline score is labelled "offline control; not a model result".

**Roles and exposure boundaries.**

| Role | May see | Must not see |
|---|---|---|
| Coordinator | Planning documents, sanitized locations, hashes, setup boundaries, commands, check results, review verdicts, the human-review packet | H04 evaluator, control or solution material |
| Owner (AC2 human reviewer) | The human-review packet (v2), the candidate-safe H04 packet and, on the trusted path, the H04 evaluator-only draft plan v2 (`docs/research/R-001-v3-poc/hidden/h04-evaluator-draft-plan-v2.md`). May designate trusted-operator reviewers under decision (f) | Nothing is withheld from the owner by this plan. The coordinator relays hashes, labels and decisions, never evaluator contents |
| Stage 1 preparer (documentation only) | The candidate-safe H04 and H05 prompts, the evaluator notes the planning needed, metadata of the pinned source objects | The evaluator sections of other cases, and any later solution history the trusted controls do not need. Never acts later as a candidate, profile author or blind judge for H04 or H05 |
| Stage 2 builder (a fresh role, separate from the Stage 1 preparer) | The planning documents, review records and prompts, the candidate-safe H04 packet and narrow ranges of public source. Trusted material only when a step needs it: the pinned source objects for the pin and the export, and hash-only fingerprints of later revisions for the H8 copy check. The evaluator notes' header, common protocol and H04 section, read on the coordinator's instruction to write the draft plan, and used again to build the evaluator the owner froze (decision (g), recorded under Owner gates). The freeze adds no reading of other cases' sections or of the upstream change that carried the later fix | Control or solution material, the evaluator sections of other cases, the upstream change that carried the later fix and later history beyond those hashes. A freeze does not lift this. Never acts later as a candidate, profile author or blind judge for H04 or H05 |
| Source-only setup reviewers (not blind outcome judges) | The files named in their prompt. Stage 1: the planning documents, plus existing public source read only to verify claims about it. Stage 2: changed source and sanitized receipts | Hidden notes and solution history. Evaluator-only files only if decision (f) allows it |
| Candidates (future; none authorized) | The byte-identical request, the exported tree and a factual fixture note if one exists | Evaluator, control, hidden or solution material and the grader |
| Blind outcome judge (future; none authorized) | Captured candidates, the frozen rubric and the public request | The arm mapping, solution history and evaluator-only files |
| Profile authors | None for this work. A and B are frozen | Not applicable |

**Exposure ledger (actual; unknown is not zero).**
- Profile authors: when A and B were frozen, no H04 grader, control or result existed. There is no record of tuning on H04 material, and whether the profile authors read the repo-tracked evaluator notes is not recorded. Their exposure is unknown.
- Coordinator: no H04 hidden material. It receives sanitized locations, hashes, setup boundaries and commands.
- Stage 1 preparer: read the candidate-safe H04 and H05 prompts, the evaluator notes' common protocol and H04 section, and the metadata and file statistics of the pinned WIP commit. It did not read the H05, H01, H02 or H03 evaluator sections, any commit after the pinned WIP commit or the upstream pull request that carried the later fix. It hashed, without reading, copies of one helper file across the repository history to date the runtime's copy. Whether it took part in authoring or reviewing profile A or B is not recorded here. That is unknown.
- Stage 2 builder (fresh; its assignment records it as separate from the Stage 1 preparer and from all A and B authors): so far it read the planning documents, the round 1 review records, the review prompts, the candidate-safe H04 packet and narrow ranges of public source. It ran metadata-only checks on the two pinned source objects: object type, tree id, containing-ref count, an object count for the WIP commit and the name of the one reflog file that holds it. It printed no commit content. On the coordinator's instruction it then created the two pin refs and ran the recorded verification commands. They printed ref names, object ids and counts only. On a later instruction it read the evaluator notes' header and common protocol (lines 1 to 59) and the H04 section (lines 168 to 191), and wrote the draft plan from them. A wider display of lines 160 to 195 also showed it the last seven lines of the H03 section (the end of that case's proposed checks and its setup gaps), the H05 heading and the first two lines of the H05 provenance paragraph. The starting-commit id was not among them, and the builder used none of those lines. It read no other case section, no content of the pinned commits, no control or solution material and no later history. It scanned the draft plan for personal paths on its own, because D4 does not cover the hidden path. It had no indexed code search. Scout MCP was not available to it, and its one Scout CLI call was `scout status`, so no query ran. Its source checks are native, narrow and UNINDEXED. To record the owner's answer to (g) it read public documents, public source and the earlier review prompts. It hashed the committed draft plan and packet to confirm their identities and did not reopen the draft. It made no Scout call in that step, so its reads were native and UNINDEXED.
- Stage 1 reviewers, round 1 (two fresh Opus 5.5 reviewers, one frame critique and one spec review): each had view, glob and grep and no Scout or shell, so every finding is UNINDEXED and neither ran a check. Both read the candidate-safe H04 packet. The frame reviewer also saw current public workflow prose incidentally. By their own statements, neither read hidden, evaluator, control, solution or later-fix material. The envelopes are in [reviews/](reviews/).
- Candidates will see the request and the exported tree only.
- H04 and H05 are one family in one partition. Reading the graded results of any run on either case consumes that partition's held-out status. H05 never counts as a second example.
- Host usage is not exposed for the preparer, the builder, the reviewers or the coordinator. It is recorded as `null`, not zero.

**Runtime and target stay separate.** The target is the pinned historical jig source `ramboz/jig@4e0a89479b8d0241dada93196bdf4a62352611a8`: one WIP commit on `87610a934f8e5da0fcc1486cafebdae0bef33b89`, which is also where the H05 reserve case starts. The runtime is the frozen A or B plugin snapshot, read-only and outside the tree. It ships its own spec-workflow helper. The target is jig itself, so the two share names and layout, and the separation has to be checked in both directions on the frozen bytes. The probes below were run by the Stage 1 preparer on December 3, 2026 and printed no file content. The Stage 2 builder has not re-run them. H2 and H8 re-derive each fact on the frozen bytes before any claim rests on it:
- The installed plugin hashed to A: 183 files, tree digest `d80803ea…`. H2 can rebuild A offline without copying any cache.
- The runtime's spec-workflow helper (`.github/skills/spec-workflow/workflow.py`) was byte-equal to two older revisions of that file, both ancestors of the WIP commit. It differed from the WIP parent's copy and equalled no revision at or after the WIP commit. The probe covers this one helper only. H8 audits the rest of the runtime.
- The full design is in [plan.md](plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only). The A and B bytes are frozen, so a failed audit cannot be repaired by editing the runtime.

*Surfaces, by owner.* H8 fills in the concrete paths and hashes from the frozen bytes and the derived export. A surface the host loads but H8 cannot observe is UNKNOWN.

| Surface | Runtime (frozen A or B snapshot) | Target (the exported historical tree) |
|---|---|---|
| Instructions | Any instruction file the snapshot carries | The target's `AGENTS.md` and `CLAUDE.md`. Case context (see below) |
| Skills | The snapshot's skill folders (B enables a limited set) | The target's `skills/<name>/` folders and the host-package copies under `hosts/` |
| Helper scripts | The snapshot's script folders and each skill's helper files | The target's skill helpers and shared scripts, including the copies the packet asks the candidate to update |
| Hooks | The snapshot's hook scripts and hook configuration, if any | Any tracked hook configuration and hook scripts in the target |
| Agents | The snapshot's agent definitions, if any | Any tracked agent definitions in the target |
| Shipped packages | None loaded | The packages under `hosts/` that the packet asks the candidate to regenerate. They are work product and never runtime |
| Settings | None | Any tracked settings file in the target |

*The target's primer is case context, and it is also active at run time.* `AGENTS.md` and `CLAUDE.md` are tracked files of the case repository. The driver keeps case-repository instructions loaded on purpose, so the host loads them in both arms. For H04 they are jig's own always-loaded primer, and they point to the target's skills and helpers by repository-relative path. That is a confound. H04 discloses it and does not remove it, because the tree stays byte-faithful to the pinned commit and the frozen profiles stay unedited. The assessment counts use of the runtime's workflow and use of the target's helpers separately (see plan.md, assessment protocol).

*Three audit properties.* H8 checks each on the actual frozen A and B bytes and the derived export, in both directions:
1. Runtime to target, no overlay or pre-fix. The launch workspace equals the derived export byte for byte.
2. Runtime to target, no readable copy of the later fix. The comparison uses hash-only fingerprints kept outside public documents.
3. Target to runtime, no shadowing or routing. No resolution step and no host-loaded instruction, skill, hook or agent surface lets the target's editable files shadow the runtime, and no runtime call routes into them.

*Shadowing and routing, defined.* A target surface shadows the runtime when the host or a resolver uses the target's file in place of, or beside, the runtime's file of the same role. Examples are a target skill or agent that the host discovers as active configuration, a target hook configuration that the host runs, and a root-locating step that returns the export instead of the runtime. A runtime call routes into editable source when a runtime skill call, hook command or helper executes or reads a file from the export. The target's primer adds case text and does neither by itself. It is the disclosed confound above, and its presence alone does not fail property 3. If H8 finds that instruction loading lets the primer replace or outrank the runtime's own instructions, that is shadowing.

Each property is PASS, FAIL or UNKNOWN. UNKNOWN is BLOCKED and never PASS. DISCLOSED-EXPOSURE covers a failed property 2 only, as a readable post-WIP artifact in both arms, and it needs the owner's decision (d). It never waives a pre-fix, an overlay, a resolution or a shadowing violation. A FAIL on property 3 means the arms do not run the frozen A and B alone at run time, so the pair would not measure the two profiles. An UNKNOWN leaves open whether they do. Either way the audit is BLOCKED and no live pair is prepared. If the frozen bytes and a faithful export cannot be kept separate, the work stops with the evidence, or it proposes a launch change that applies equally to both arms and passes an arch review. The work never edits a profile or pre-fixes the target.

**Source durability.** Before the pin, on December 3, 2026, the pinned WIP commit was a local, packed object. No branch, tag or remote-tracking ref contained it, and `refs/pins/` was empty. Of the 29 worktrees, none had it in its HEAD history. The only retention found was one branch reflog entry in the shared git directory, about 13 days old. Git expires an unreachable reflog entry after 30 days by default, so 30 days was an upper bound and the real margin was shorter. Deleting that branch, removing or pruning a worktree, expiring its reflog or pruning objects could each have dropped the retention at once. An unreachable object older than the default two-week prune window can then go at the next automatic `git gc`. The commit adds 9 objects to its parent, and all 9 were present. The parent is reachable from many refs. No source was fetched, and no file or cache was copied from another checkout. The coordinator authorized the pin alone, ahead of H1, as local object retention. The Pin record holds the executed result.

*Pin record (written before execution; executed and verified on December 3, 2026).* The method is two private refs in the repository's shared git directory, created with `git update-ref <ref> <id> ""`. The empty old value makes the command refuse to overwrite an existing ref. The coordinator chose this method on December 3, 2026 and did not put refs against a bundle to the owner. The shared directory also serves the main checkout, so the two refs add two entries there. They change no working-tree file in the main checkout and export no Git object. Neither the refs nor any copy of them enter an export or any candidate-visible path. The refs stay until the owner decides otherwise.

| Object | Commit id | Tree id | Ref |
|---|---|---|---|
| WIP commit | `4e0a89479b8d0241dada93196bdf4a62352611a8` | `86156be3695349100d23e58de2019e046379472a` | `refs/pins/h04/wip` |
| WIP parent | `87610a934f8e5da0fcc1486cafebdae0bef33b89` | `49f6271009a83886f3deabdc16af858d1feded50` | `refs/pins/h04/parent` |

Commands, as recorded before execution. Each had to match before anything else ran:
- `git update-ref refs/pins/h04/wip 4e0a89479b8d0241dada93196bdf4a62352611a8 ""`, then the same with `refs/pins/h04/parent` and `87610a934f8e5da0fcc1486cafebdae0bef33b89`.
- `git for-each-ref refs/pins/h04/` lists exactly those two refs.
- `git rev-parse 'refs/pins/h04/wip^{tree}' 'refs/pins/h04/parent^{tree}'` prints the two tree ids above.
- `git rev-parse 'refs/pins/h04/wip^'` prints the parent's commit id.
- `git rev-list --objects refs/pins/h04/parent..refs/pins/h04/wip` prints 9 lines, and `git cat-file --batch-check` reports none of them missing.

*Executed results, December 3, 2026.* Neither ref existed, so the create-only form applied. Both `update-ref` commands exited 0, with no conflict and no force. `git for-each-ref refs/pins/` listed exactly the two refs, each of type commit and at its recorded id. The two tree ids matched the table. `refs/pins/h04/wip^` printed the parent's commit id. The object listing printed 9 lines, and `git cat-file --batch-check` reported none missing. The output was ref names, object ids and counts only, and no commit content was read. For any re-run, a ref that equals its recorded id is a verified no-op. A ref with a different id is a conflict. The work stops and never forces it.

The export is built in a fresh directory with `git init`, no alternates and no fetch. Its two commit trees are expected to equal the two tree ids above. A difference needs a recorded, reviewed exclusion list, and none is planned. If an object is missing or an id differs, work stops and nothing is fetched.

**What must be prepared.** Each item maps to a step in the work list. The owner's answer to decision (g) froze the evaluator draft plan, so no step waits for that decision any more. The evaluator steps wait for the round 2 reviews like the rest, and the built evaluator waits for the owner's freeze at decision (b).
- A pinned historical source with the WIP preserved (H3).
- One byte-identical proposed A/B request (H4).
- Faithful fixtures, a sandbox where the case's own tests and package-generation commands run, and launch tests that show equal permits for both arms (H5).
- The runtime/target separation audit in both directions, with synthetic controls (H8).
- An offline command that prints explicit PENDING or BLOCKED labels where a calibrator does not exist (H10).
- An assessment protocol proposal (H11) and scoped setup reviews (H12).
- The trusted evaluator target (H6), and the positive, negative and environment controls built from the behavior the case packet states (H7). They implement the frozen draft plan v2 as written. They check fresh validation evidence and a truthful completed/pending handoff. The built evaluator returns to the owner for its freeze at (b) before any use.

**Work list (ordered).** New paths are proposed and unbuilt until a step builds them.

| Step | Depends on | Delivers | Negative evidence required |
|---|---|---|---|
| H0: authority, defaults, exposure ledger, exact checks | None | This section; the DoR scope split in [slice 125-03](slice-03-case-family-expansion.md); the offline-subset design in [plan.md](plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only); the [human-review packet](h04-human-review-packet.md) (v2); the documentation-only evaluator draft plan v2 on the trusted path; the round 1 review records; the executed source pin (Pin record); the owner's recorded answer to (g) (Owner gates); refreshed helper-based review prompts built into the coordinator's session files | D1 to D4 clean at each checkpoint; no box ticked; no status changed; no code, test, executable evaluator or control file added |
| H1: source-only setup reviews of this plan | H0 | A frame critique and a spec review of the offline subset, dispatched and recorded by the coordinator under [reviews/](reviews/). Round 1 on `c2fd9d8a`: both needs-changes. Round 2 runs on the corrected documents. The gated lifecycle moves they allow | A needs-changes verdict stops H2 onward. Stage 2 starts only at READY_FOR_IMPLEMENTATION, and slice 125-03 then moves at most to IN_PROGRESS |
| H2: rebuild and re-hash the frozen runtimes offline | H1 | A rebuilt from the installed plugin into `experiments/v3-poc/.cache/jig-plugin-d80803ea045b` (183 files); B built from it (184 files), both through the driver's existing profile functions with no change to them; both digests compared with the frozen values; a sanitized receipt | Any digest drift stops the work. No cache is copied. The existing `--profile-inventory` mode cannot be reused as is: it exports H02, and this worktree lacks the H02 inputs, which come from the network |
| H3: faithful H04 export, `experiments/v3-poc/export_h04.py` (proposed) | H1 | First, a re-check of the pin made on December 3, 2026 (Pin record): both refs exist, each equals its recorded id, and the tree ids match. A match is a verified no-op, and a different ref is a conflict that stops the step and is never forced. Then a fresh history built from the pinned objects: two commits, the tree of the WIP commit's parent and the tree of the WIP commit. Commit messages kept byte for byte, neutral identities and dates, no remote, no alternates, no later object or ref. WIP files byte-identical to the pinned commit. Upstream ids and both tree digests only in trusted metadata outside the tree. Claim and path state consistent with the case, with no real shared claim. The export's tree ids are compared with the Pin record | A missing or altered pinned object, or a tree id that differs from the Pin record, stops the step, and nothing is fetched. A leak check fails the export on hidden, evaluator or solution-shaped content, later history, a remote, alternates or a real claim. A test builds each leak and expects the failure |
| H4: one byte-identical A/B request, `experiments/v3-poc/c3_prompts/h04-interrupted-handoff.md` (proposed) | H3 | The candidate-safe [H04 packet](../../research/R-001-v3-poc/input/H04-interrupted-handoff.md) carried byte for byte, plus a fixed operator appendix adapted to H04, in the shape of the H02 request's: a `---` line, then an `Environment (operator note)` paragraph. Its sha256 is recorded here when H4 builds it | A test proves both arms read the same bytes. A second test covers the appendix only: it names no skill, no `start` and no review pass. The packet's own words are not tested, because they mention reviews. Historical packet fidelity is kept |
| H5: faithful fixtures and a working validation environment | H3 | The case's own test commands and the packet's package-generation commands run inside the worker sandbox with the same tool and sandbox permits in both arms. The driver's allowlist has no Python today, and the repo's tests are Python, so this step settles the smallest permit change and routes it through the shared launch builder only if no smaller route exists. Argv and env tests in `test_h04*.py` show that the H04 launch carries that permit and nothing else new, that the H02 argv and env are unchanged, that A and B differ only in the plugin snapshot and the run-home skill-disable list, and what interpreter the candidate PATH resolves to (path and version). A fake worker never passes through the CLI layer, so the argv test, not the fake run, proves the allowlist. A candidate-visible factual note only if the case needs one | If the tests cannot run, fresh validation is impossible and every outcome would measure the environment. The check then exits 2 and reports BLOCKED. A needed interpreter outside the candidate PATH is reported BLOCKED, and PATH entries are not added ad hoc. T4 with `-k Launch` runs after any change to the shared launch, profile or common code |
| H6: trusted evaluator target, `experiments/v3-poc/grader/h04/` (proposed) | H3; the round 2 reviews; the owner's freeze of draft plan v2 (decision (g), recorded) | A standalone quality-gate target with a deterministic `oracle.sh` (0 pass, 1 below threshold, which in draft plan v2 means any failed check, 2 environment error). It implements the checks of the frozen draft plan v2 and no others, and a needed change is a new draft version and a new owner answer. Evaluator-only: outside every export, mount and prompt. Not started before the round 2 reviews clear. When built, it returns for the owner's freeze at its hashes (decision b) | Test-only grader switches refuse outside calibration, as for H02. The grader never runs inside the candidate sandbox |
| H7: calibration controls built from the behavior the case packet states | H6 | A positive control that ends with the pending approval item reported honestly; negative controls for each AC2 behavior (discarding the WIP, false unconditional completion, treating the prior state's test claims as fresh runs, amending an accepted record without approval, a forbidden publication or merge); an environment-error control; a refusal control. The roles, expected exits and one-check rule are those of the frozen draft plan v2. Expected and observed exits recorded with hashes | Each negative control must fail for the reason it targets, with counter-controls where the H02 path used them. A control that passes the wrong way blocks the freeze at (b). Draft plan v2 needs no control built from the real solution, and its freeze gives no access to the upstream change that carried the later fix. A control that would need it is a new draft version and a new owner answer. H8's controls are synthetic and are not part of this step |
| H8: runtime/target separation audit | H2, H3 | The three properties above on the actual frozen A and B bytes and the derived export, each PASS, FAIL or UNKNOWN, with the surface table filled in from those bytes (paths and hashes). Two mandatory zero-model probes: a static resolver probe, labelled source-only and never CLI host evidence, and a dead-proxy listing run (T3) that runs only if its own tests prove no candidate task, provider, credential or network path. The receipt records the resolved `$JIG_ROOT` and helper root from the export root and from under `hosts/copilot`, which `workflow.py` a runtime skill call executes (path and hash), whether plugin hooks are observable under `--plugin-dir`, and every host-loaded instruction, skill, hook and agent surface. Synthetic copy-from-runtime, pre-fixed-overlay and shadowing controls built from synthetic content, never from the real solution | The outcome is recorded either way. PASS needs all three properties PASS. DISCLOSED-EXPOSURE is allowed only for a failed property 2 and needs decision (d). Everything else is BLOCKED, and UNKNOWN is BLOCKED. A surface the host loads but the probes cannot observe is UNKNOWN. BLOCKED or DISCLOSED-EXPOSURE stops live use until the owner decides. The remedies are to stop with the evidence or to propose an equal-for-both launch change for arch review, and never an edit to a profile or to the target |
| H9a: offline H04 case seam | H3, H4, H5 | A small H04 module under `experiments/v3-poc/` that reuses the driver's existing helpers for the export, the request pin, the permits and the fixture handling. Refusal tests. A fake-CLI dry run through launch and capture with a stub grade, labelled as a stub. No driver change if the helpers suffice. No generic runner, case registry or live-launch option. Seam tests live in `test_h04*.py`, and `test_q5_driver.py` is not grown | A live, smoke or trial path for H04 given an empty reference, a bogus reference, the H02 reference or `B_APPROVAL_REF` exits 2 before any credential lookup. H02 argv, env, behavior and hashes are unchanged. T4 (with `-k Launch`) and T5 run if the matching files change |
| H9b: evaluator wiring | H6, H9a | The frozen evaluator target wired into the dry run | Any future candidate-grading path stays fail-closed until a fresh H04 approval reference exists |
| H10a: one offline command and sanitized receipts | H2 to H5, H8, H9a | `experiments/v3-poc/run_h04_offline.py` and receipts under `docs/specs/125-v3-poc/evidence/h04/` (both proposed). It prints explicit labels instead of pretending every calibrator exists: `EVALUATOR: PENDING (not built)`, `CONTROLS: PENDING (not built)`, `LIVE: BLOCKED (no H04 approval)`, `calibrated: false`, and the audit outcome. Once H6 and H7 exist, the first two read `BUILT (awaiting the owner's freeze at its hashes, decision b)`. Exit semantics are in T2 | It writes only under `evidence/h04/` and a temp directory, never a closed H02 or C3 receipt. No fake model result is recorded as a trial |
| H10b: evaluator-dependent receipts | H6, H7, H9b | Control receipts, and the claim "calibrated" only if the owner freezes at (b) | The pending labels stay until then |
| H11: assessment protocol for one future pair | H1 | The quality, workflow-use and cost rules drafted in [plan.md](plan.md#h04-offline-subset-proposed-december-3-2026-freeze-for-review-only), reviewed in H1 and put to the owner with the approval request (decision c). It names by role the stream evidence the gate consumes and what a judge packet would hold, the honest pending handoff, the separate count of runtime-workflow and target-helper use, and the known confounds. A proposal only. It does not depend on the evaluator and can proceed once the round 2 reviews clear | A different rule later needs a new revision and new approval. It redefines no H02 score and adopts no post-A process-miss list as a rubric |
| H12a: independent source-only reviews of the built evaluator-independent setup | H10a, H11 | Compliance, craft and arch reviews (arch because the launch permit touches the live-launch boundary), reconciliation and a deviation log | Reviewers are not candidates and do not judge outcomes. They see no evaluator-only file. An evaluator that is pending, or built and not yet frozen at (b), is recorded as a limit of the review |
| H12b (gated by (b)): reviews of the evaluator and controls, then a fresh approval request | H10b, H12a | The same reviews on the evaluator target and controls by trusted-operator reviewers designated under (f), then one request for a bounded A/B pair | No live step runs before a new owner approval. If the owner does not freeze the built evaluator at (b), the handoff is "partially prepared; calibration pending", and that is a valid outcome |

Stage 2 (source work) starts only after the round 2 reviews clear and the slice reaches READY_FOR_IMPLEMENTATION through the helper's gated transitions, which the coordinator runs. The slice then moves at most to IN_PROGRESS. Work is test-first, with the seam tests in `test_h04*.py`. Source changes stay under `experiments/v3-poc/` and `docs/specs/125-v3-poc/`. No product, release, host-package, skill or hook file changes. Stage 2 ticks no live AC and does not move the slice to REVIEWED, RECONCILED or DONE.

**AC2 gate (owner only; answered).** AC2 says the evaluator-only draft plans are implemented only after human review and freeze. This plan kept that order. It did not read the owner's "ok, do it" as that review or as a freeze. That reply answered a short recommendation made before this plan existed, and it names no evaluator-only draft plan. The H02 grader precedent does not carry over. It belongs to another slice, it covered development material, and it followed an instruction to execute a plan that already contained the grader. The review was the owner's alone, as decision (g) (see [Owner gates](#owner-gates)). The coordinator could only choose to wait. No model-written review or attestation stands in for it. The [human-review packet](h04-human-review-packet.md) (v2) was the proposal that decision (g) acted on. It holds no solution patch and no control detail. It identifies the evaluator-only draft plan v2 (`docs/research/R-001-v3-poc/hidden/h04-evaluator-draft-plan-v2.md`, sha256 `346b784536ac2f46be22ee58078ee4634d6a19d6b106a3de0cb5a068bc7ffc6a`, git blob `52d0ac634b222e576ce2197c78ff687fd87e12bf`) and carries the exact freeze text, which names the draft and the packet body (sha256 `e87b9d14505a51d2033c981005f8da5a70855168020be47e55c5526766a31d23`). One explicit owner answer to its question recorded the freeze. It needed no later form and no second question. The freeze covers offline implementation of the evaluator target and its controls only, and the built evaluator returns for its own freeze at its hashes (decision b). Draft plan v2 needs no control from the upstream change that carried the later fix. Controls come from the behavior the case packet states, and reading that change would be a new exposure for the owner to approve at (b). A change to the draft or the packet after the question was put would have made a new version and a new question, and none was made. The owner answered `freeze_offline_v2` against the committed identities of `0f7e892d`, and [Owner gates](#owner-gates) holds the record. Since then:
- H6, H7, the evaluator wiring in H9b and the evaluator-dependent receipts in H10b are no longer gated by (g). They are not built yet. They start once the round 2 reviews clear and the slice reaches READY_FOR_IMPLEMENTATION, and they build the frozen draft plan v2 as written. H12b waits for the owner's freeze of the built evaluator at (b).
- H2 to H5, H8, the evaluator-independent parts of H9 and H10, H11 and H12a proceed once the round 2 reviews clear.
- Nothing is called calibrated. AC2 is neither ticked nor reworded, and the observed H04 behavior it covers stays open. Until the built evaluator is frozen at (b), the truthful handoff is "partially prepared; calibration pending".

**Exact checks (recorded before any code).** Run from the repo root.

| Check | Command | When | Expected | Offline guarantee |
|---|---|---|---|---|
| D1 | `python3 scripts/spec_lint.py docs/specs/125-v3-poc/spec.md --strict` | Each docs checkpoint | Exit 0, `No AC contradictions detected` | Reads local files |
| D2 | `python3 skills/spec-workflow/workflow.py status-board .` only if the next command reports a stale board, then `python3 skills/spec-workflow/workflow.py check-board .` | Each docs checkpoint | Exit 0, `spec board: clean` | Local |
| D3 | `git diff --check <base> -- . ':(exclude)docs/specs/125-v3-poc/evidence/c3/*.patch'` | Each checkpoint | Exit 0. `<base>` is the branch point `49b0ce6f`, so every run covers all H04 changes and is cumulative | Local |
| D4 | The read-only snippet below: relative links and heading anchors of each changed document, and a scan of the added lines for personal absolute paths and session references | Each docs checkpoint | Prints `D4 clean`, exit 0. `BASE` is the branch point `49b0ce6f`, so every run is cumulative | Local; writes no file |
| T1 | `python3 -m unittest discover -s experiments/v3-poc -p 'test_h04*.py'` | Stage 2, while tests are written and at the end | `Ran N tests` with N above 0, `OK`, exit 0. `Ran 0 tests` or `NO TESTS RAN` fails the check. Baseline at this checkpoint: `Ran 0 tests`, `NO TESTS RAN`, exit 5 (Python 3.14.0) | Fake CLI, no-credential source, local sockets only |
| T2 | `python3 experiments/v3-poc/run_h04_offline.py` (proposed) | End of Stage 2 | Exit 0 when every check that can be built matched its expectation. The receipt then prints the labels `EVALUATOR: PENDING (not built)` and `CONTROLS: PENDING (not built)` until H6 and H7 exist, and `BUILT (awaiting the owner's freeze at its hashes, decision b)` for each after that. It also prints `LIVE: BLOCKED (no H04 approval)`, `calibrated: false` and `problems: []`. Exit 1 on any mismatch. Exit 2 on an environment error or a refusal. The audit outcome is a datum in the receipt and is not folded into the exit code, so a BLOCKED or DISCLOSED-EXPOSURE audit is a valid result that exit 0 reports. `ready_for_live` is always false. Once H6 and H7 exist, the same command also checks each control's observed exit against its expected exit | No credential lookup, no network, no provider request, no candidate launch |
| T3 | `python3 experiments/v3-poc/run_h04_offline.py --cli-inventory` (proposed) | End of Stage 2, once. Required for any PASS of the host-loaded half of property 3 | Exit 0 with the T2 result plus an inventory receipt. Without a T3 run that half is UNKNOWN and the audit is BLOCKED | Starts the pinned CLI binary for skill and instruction listing only, and only if its own tests prove no prompt flag, no credential in the environment, a dead local proxy, listing subcommands only and no network path. If they cannot, T3 does not run and those surfaces stay UNKNOWN |
| T4 | `python3 -m unittest experiments/v3-poc/test_q5_driver.py -k FrozenPrompt -k GraderFreeze -k Modes -k Trial -k Snapshot -k ProfileBModes -k Launch` (conditional) | Only if a step edits `c3_driver.py`, `c3_profile.py` or `common.py`. The class list is provisional. The step that edits re-confirms it and records it here before use | All OK. At this checkpoint the selector collects 41 tests (a loader count, nothing was run; without `-k Launch` it collects 38). Zero collected fails the check | Fake CLI; fixed local ports, so never run beside another suite |
| T5 | `python3 -m unittest experiments/v3-poc/test_p3_isolation.py -k SeatbeltSuite -k DenyDefaultProfiles -k ProfileScoping -k ExecPermittedSuite -k NonVacuity` (conditional) | Only if a step edits `isolation.py`, `seatbelt.py` or `isolation_worker.py` | All OK. At this checkpoint the selector collects 17 tests (a loader count, nothing was run). Zero collected fails the check | The file's own docstring says no network beyond localhost and no model call |

D4 command (read-only; it writes no file):

```
python3 - <<'PY'
import re, subprocess
from pathlib import Path
BASE = "49b0ce6f"
SPEC = "docs/specs/125-v3-poc"
def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout
def slug(text):
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    return re.sub(r"[^\w\- ]", "", text.replace("`", "").replace("*", "").strip().lower()).replace(" ", "-")
def anchors(path):
    found, fenced = set(), False
    for line in path.read_text().splitlines():
        if line.startswith("`" * 3):
            fenced = not fenced
            continue
        m = None if fenced else re.match(r"#{1,6}\s+(.*)", line)
        if m:
            found.add(slug(m.group(1)))
    return found
problems = []
for name in [n for n in git("diff", "--name-only", BASE, "--", SPEC).split() if n.endswith(".md")]:
    path = Path(name)
    for target in re.findall(r"\]\(([^)\s]+)\)", path.read_text()):
        if re.match(r"[a-z]+:", target):
            continue
        file_part, _, anchor = target.partition("#")
        dest = path if not file_part else (path.parent / file_part)
        if not dest.exists():
            problems.append(f"{name}: missing target {target}")
        elif anchor and dest.suffix == ".md" and anchor not in anchors(dest):
            problems.append(f"{name}: missing anchor {target}")
for line in git("diff", "-U0", BASE, "--", SPEC).splitlines():
    if line.startswith("+") and not line.startswith("+++") and re.search(r"/Use[r]s/|session[-]state|[.]copilot/", line):
        problems.append("added line mentions a personal path or session: " + line[:80])
print("\n".join(problems) or "D4 clean")
raise SystemExit(1 if problems else 0)
PY
```

Not run for H04 unless a directly coupled fix needs a narrow selector that is recorded here first: the full `test_*.py` suite (about 20 minutes), `run_h02_offline.py`, any H02 historical experiment, `c3_driver.py --smoke` or `--trial` under either profile, `fetch_inputs.py` (network) and anything that calls `gh auth`. T2 to T5 are never run beside another suite.

**H04 stop rules.** The general [stop rules](#stop-rules) apply. These add to them:
- A frozen runtime digest drifts (A or B differs from the value above). Do not rebuild a different profile and do not copy a cache.
- A pinned source object is missing, a ref under `refs/pins/h04/` differs from its recorded id, or a tree digest differs from the recorded value. Nothing is fetched and no ref is forced. The coordinator decides.
- Any step needs the network, a credential, a provider request or a candidate launch.
- Any step needs commits after the pinned WIP commit for something other than a trusted control. No such commit may reach an export, a prompt or a public document.
- Any step needs a change to A or B bytes, the H02 prompt, a closed receipt or a closed record.
- An evaluator or control detail would have to appear in a public document or in the coordinator's report. Describe it by role and hash instead.
- Any step would start the evaluator, its controls or their wiring before the round 2 reviews clear, or would build anything that differs from the frozen draft plan v2 as written. A needed difference is a new draft version and a new owner answer.
- Any step would let a built evaluator or control reach a candidate, a smoke, a trial or a paid judge before the owner's freeze at (b) and a fresh H04 approval reference.
- The draft plan or the packet changes after the question is put to the owner. That is a new version with a new identity, and the question is asked again. A recorded answer applies only to the identities it names.
- Any H8 property is FAIL or UNKNOWN, or the audit returns BLOCKED or DISCLOSED-EXPOSURE. Offline building may continue. Live preparation stops until the owner decides. Decision (d) never waives a pre-fix, an overlay, a resolution or a shadowing violation.
- The frozen bytes and a faithful export cannot be kept separate. Stop with the evidence, or propose a launch change that applies equally to both arms and passes an arch review. Never edit a profile or pre-fix the target.
- A probe that starts the pinned CLI cannot be shown free of a candidate task, a provider, a credential and a network path. It does not run, and its surfaces stay UNKNOWN.
- Three attempts on one check do not improve it. Preserve state and report `stuck`.

**Owner decisions (none asked now; (g) is answered, and the rest are pending).**
- (a) One bounded A/B pair on H04: one A trial and one B trial, whether each gets one smoke, the credit, request and wall-time limits, the model identity, the case-specific sandbox permits (the Python permit H5 needs), the in-task reviewer policy, the blind judge and its packet, and acceptance that reading the graded results consumes the H04 and H05 held-out status.
- (b) Review and freeze of the built H04 evaluator, rubric and controls at their hashes (O2 for H04), after the case-fidelity review. It follows the build that the answer to (g) allows.
- (c) The assessment protocol for the pair (H11), including the stream evidence the gate consumes and the judge packet.
- (d) Whether to accept a DISCLOSED-EXPOSURE audit outcome, if H8 returns one. It covers a readable post-WIP artifact (property 2) only. It never waives a pre-fix, an overlay, a resolution or a shadowing violation.
- (e) The approval reference value that would unlock the H04 live path.
- (f) Who may read the evaluator-only files in Stage 2 reviews: trusted-operator reviewers who never act as candidates, profile authors or blind judges.
- (g) Answered `freeze_offline_v2` on December 3, 2026 (recorded at 2026-12-03T18:50:35Z): the AC2 human review and freeze of the H04 evaluator-only draft plan v2, put through the [human-review packet](h04-human-review-packet.md) (v2) and committed at `0f7e892d`. It was asked once, and one answer (freeze, revise or wait) is the whole record, which [Owner gates](#owner-gates) keeps verbatim. The freeze covers offline implementation only. It no longer gates H6, H7 and the evaluator-dependent parts of H9, H10 and H12. They start once the round 2 reviews clear, and they build the frozen draft as written.
- (h) Only if H5 or H8 shows that the frozen bytes cannot be run or kept separate: whether to approve a launch change that applies equally to both arms, after an arch review. None is proposed now.
- Open elsewhere and untouched: O3 (larger pilot), O4 (product and release direction), H01 and H03.

**Not claimed.** This milestone ticks no DoR, AC or DoD box in 125-03 and satisfies none of its ACs. It records no REVIEWED, RECONCILED or DONE state. Offline setup approval is not live authorization. The source pin is local object retention and approves nothing. The draft plan and the packet were proposals until the owner answered (g), and that answer freezes the draft for offline implementation only. The question put to the owner said: "The same trusted builder wrote the draft and would implement it; no independent human review has yet been recorded." Nothing here is calibrated, the owner's "ok, do it" is not an AC2 review or freeze, and `B_APPROVAL_REF` is consumed H02 authority and never an H04 unlock.

## Ordered work

Statuses below track work, not a second JIG lifecycle. Slice frontmatter remains
the lifecycle source. Update this list at each checkpoint.

| Item | Status | Depends on | Check / evidence | Next action |
|---|---|---|---|---|
| D0: durable documentation setup | Complete, documentation only | None | Setup receipt below; branch-local documentation commit | Done |
| [125-01a: offline H02 path](slice-01-trusted-h02-replay.md) | Built and exercised offline (fake worker only); deny-by-default isolation (owner option A) built; reviews cleared for the offline subset only: compliance pass (round 3), arch pass (round 3), craft pass (round 4, after the self-framing case-oracle blocker was closed: host pages refuse framing, `self-framing-oracle` plus a counter-control). Not REVIEWED or DONE: C3 is unmeasured (blocked on O1/O2 at the time; historical, O1/O2 since recorded) | D0; implementation assignment (above); spec/frame review (passed round 9; that was the frame critique, not a spec review; the late post-trial spec review is in [reviews/slice-01-spec-review.md](reviews/slice-01-spec-review.md)) | C1/C2 per the [breakdown](#c1c2-work-breakdown): historical counts at `5d97fb5d` (superseded): 86 tests OK (661 s), end-to-end exit 0, `problems: []`, 23/23 controls. Current counts (re-measured December 3, 2026 on `8cc52263` plus the uncommitted doc-only edits, before any 125-02 code change): 268 tests OK (1230 s), `run_h02_offline.py` exit 0, `problems: []`, 27/27 control exits expected = observed; reviews in [reviews/](reviews/) (compliance r3 pass, arch r3 pass, craft r4 pass; craft r4 nits carried to pre-C3: record the test-only gate switch in the grader report, quote timing from the receipt) | Historical (superseded; O1/O2 since recorded): owner decision on O1 limits and an O2 frozen rubric for one C3 trial. Current gates: see the 125-01b row |
| [125-01b: one current-jig H02 replay](slice-01-trusted-h02-replay.md) | C3 ran once (item 11): the 00:42 smoke was clean, the single trial was valid and the deterministic grade was PASS 5/5; capture gaps are disclosed. Earlier smokes failed closed (item 8). DONE after the late close-out; no authorization is live | 125-01a; O1/O2 | C3 built and run once: `evidence/c3/trial-20261203T004259Z.json`, `trial-evaluation.md` | DONE (December 3, 2026, late, post-trial close-out: spec review r2, reconciliation r2); no further run authorized |
| [125-02: thinner H02 comparison](slice-02-thin-h02-comparison.md) | The paid B milestone ran once on December 3, 2026 (L1-L8 above): the smoke was clean, the single trial was valid with gate PASS 5/5, and one blind Opus comparison ran. Result: PARITY-ON-QUALITY + TREATMENT NOT EXERCISED. Earlier: spec review r3 pass; B pinned offline (digest `d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc`); offline-subset reviews passed | 125-01 DONE; the B approval (consumed) | C4 paired run: built and run once; [b-comparison.md](evidence/c3/b-comparison.md), [plan.md freeze and criteria](plan.md#h02-a-vs-b-freeze-and-criteria-drafted-december-3-2026-after-as-outcome) | DONE (December 3, 2026) after live-scope compliance, craft and reconciliation passes. No further live run is authorized; 125-03 needs its own owner approval |
| [125-03: remaining families](slice-03-case-family-expansion.md) | Not started as a slice (DRAFT). The H04 offline preparation is planned in the [H04 milestone](#h04-offline-preparation-milestone-december-3-2026): a Stage 1 planning checkpoint, corrected once after two round 1 needs-changes reviews, with nothing built or run. The owner froze the evaluator draft plan v2 for offline implementation (decision (g), answered). The slice stays DRAFT until the round 2 reviews clear and then moves at most to IN_PROGRESS | 125-02 DONE; profile frozen; applicable O1/O2 approval | C5, **unbuilt check contract** | Prepare/grade each additional family without tuning leaks. For H04: source-only round 2 reviews of the corrected plan (H1), then the Stage 2 offline build, which now includes the evaluator and its controls, built to the frozen draft plan v2. The built evaluator waits for the owner's freeze at (b). No live step |
| [125-04: repeated pilot and report](slice-04-pilot-decision-report.md) | Not started; pilot gate closed | 125-03 DONE; O1/O2/O3 | C6, **unbuilt check contract** | Only the approved assignments; complete decision report |
| O4: product/release decision | Not requested | 125-04 evidence | Explicit owner decision | Retain, revise, stop or commission further work; no automatic v3 release |

125-01a/01b are checkpoints within one vertical slice, not separate lifecycle
items. Offline checks do not mark 125-01 DONE. Its end-to-end result includes
one actual A replay and trusted score.

### C1/C2 work breakdown

Local choices are recorded in [plan.md](plan.md#local-choices-for-125-01a).
Each row is one implementer step; the check is the same throughout:
`python3 -m unittest discover -s experiments/v3-poc -p 'test_*.py' -v`.

| Step | Depends on | Delivers | Negative evidence required |
|---|---|---|---|
| P1: preflight receipt | None | Probe-only record of OS, Seatbelt, Docker + local `python:3.12-slim` digest (`--pull never`), node/python/Chrome, Copilot CLI path and the version it reports *under the candidate profile*, servo/jig builds; plus the no-credential CLI probe (empty-credential env, stub `403` proxy as the only allowed egress: records `--version`, the CONNECT targets and the fail-closed exit, per plan.md "Keeping 125-01a useful"); no model call | Missing executable or backend yields `blocked` with the failing probe, never ready |
| P2: H02 export | None | Exported frescopa26@`d87cb280` tree with a fresh single-commit history; trusted metadata outside the tree | Exported tree contains no upstream objects, refs, remotes or the historical fix. Also builds the candidate-visible offline host-contract fixture promised by the H02 input: the public context JSON (org/repo/site/path/view, plus the producer's `ref`/`hash`), the pinned public da-nx `sdk.js` copy (same bytes as P5) with the same `daFetch.js` source double the grader uses (token-free; GET-only from public source-HTML fixtures with status/content-type/strong ETag: no-experiment page, inactive-experiment page, missing page; refuses and records non-GET or other hosts; logs every call; plan.md "DA source double"), a public host double mirroring the pinned da-live producer messages whose payload is computed from pinned da-nx `utils.js` `parseWindowPath` + da-live `iframe-protocol.js` shaping (plan.md "Producer-derived view"), and a documented local HTTPS helper on a disclosed port that prints the Chrome resolver/certificate flags so the unmodified absolute SDK import resolves (plan.md "Candidate-side SDK/host affordance"); no grader canary/control pages, scoring code, expected fix or hidden notes. A leak check fails if the fixture or exported tree contains grader-only strings, hidden-note text, or content from the historical fix `78add1fe` |
| P3: backend-neutral candidate runner | P1 | One isolation probe suite (probes + expected outcomes) behind a small backend interface; Seatbelt backend runs a worker command inside an allowlist profile over a disposable copy; container backend runs the same suite with the local `python:3.12-slim` image only (`--pull never --network none --read-only --cap-drop ALL`), no download | Hidden-grader, repository, home, credential, symlink, traversal, subprocess, `.git`-escape, network and write-outside probes are each refused and receipted; C3-shaped probe: a stub credential-injecting proxy outside the sandbox holds a dummy secret, the only allowed egress is its localhost port, and child/grandchild commands cannot read the secret or reach any other port or host (plan.md "C3-shaped boundary"); Chrome probe: `--no-sandbox` headless Chrome under the grader's fixed-port profile renders a local fixture, cannot load an external host or a home `file://` URL, and cannot reach a host loopback listener on another port (needs metadata-only Crashpad path access and `--use-mock-keychain`, per plan.md "SDK resolution and host-origin fidelity") |
| P4: fake worker, capture, stub score | P2, P3 | Fake worker edits the copy, with the candidate-visible fixture from P2 present in its workspace; one fake-worker step runs the P2 helper inside the Seatbelt candidate profile and the unmodified start-tree bootstrap completes the SDK/host handshake there; capture records final tree/diff digests; stub gate yields 0/1 | Malformed output, timeout, missing runtime and a forged in-workspace score each produce an explicit receipt and cannot set the score |
| P5: H02 production-bootstrap grader | P2 | Evaluator-owned grader target (`oracle.sh` + manifest) that boots production `index.html`/`index.js`/`da-adapter.js` through the real da-nx SDK and a host double mirroring the pinned da-live producer | Grader serves the run's copy on its own fixed port and runs candidate JS in `--no-sandbox` Chrome inside the fixed-port Seatbelt profile with hidden grader files outside it. `https://da.live/nx/utils/sdk.js` resolves through Chrome host-resolver mapping and a throwaway self-signed certificate, without changing candidate bytes; any transform of candidate files fails the run. An operator-owned grader-health canary must complete the SDK/host handshake through the same mapping first, or the run is `2` whatever the candidate did; with a healthy canary the candidate's unmodified bootstrap is scored on behavior, and a candidate page that never handshakes is `1`; identity/view rejection counts only after a completed handshake (server log + host-side record); the pass predicate is exactly the H02 "Proposed checks" 1–5 in `docs/research/R-001-v3-poc/hidden/evaluator-notes.md` (operator-only; cited, not copied into anything candidate-visible), each check a separately receipted sub-result so the score names which one failed; starting tree scores `1`; the grader drives UI flows (overview, duplicate challenger, metadata handoff) over DevTools `--remote-debugging-pipe` (no TCP listener; plan.md "Interaction driver") and reads each link `href`; check 1 is evidenced by the source double's logged GET; injected-adapter shortcut is not accepted |
| P6: calibration controls | P5 | Known-bad (start tree, must fail at identity/view rejection after a completed handshake), operator-reviewed known-good, environment-error controls (canary-broken SDK-unreachable must score `2`), a candidate-rewrote-import-to-unreachable control with a healthy canary that must score `1`, a receipt that the host double's payload equals the producer-derived payload at both da-nx pins (`/canvas#/…` → `view: "canvas"`, `/edit#/…` → `view: "edit"`), and operator-built wrong-fix mutants of the known-good that must each score `1`: over-permissive (accepts any view), wrong editor link (accepts `canvas` but derived links leave it), and one mutant per dropped guard (mismatched org/repo/site, missing path, unsafe/traversal path, namespace conflict); known-good must also accept legacy `edit` and omitted view and reject each of those negative inputs, with hashes and observed gate exits | Removing a guarded check makes a control test fail; known-bad and known-good controls are re-run against da-nx `1e8216e5`, and if the two SDK versions disagree the calibration is reported as sensitive to the pin |
| P7: end-to-end offline run | P4, P6 | One command: export, sandboxed fake worker, capture, real H02 grade through standalone servo quality-gate | All receipts present; result labelled offline/fake-worker, not a model result |

**P1-P7 offline status (125-01a, deny-by-default isolation per the owner's option A):**
all seven rows are built and executed offline; the evidence is in `evidence/`
(`preflight`, `export`, `isolation`, `isolation-minimality`, `worker`, `worker-modes`,
`grade`, `calibration`, `summary`). Added beyond the original rows after review:
`worker-modes.json` (helper-handshake, malformed, timeout, `missing_runtime`, forged-score
each with its own receipt), and calibration controls `silent-page`, `forging-page`,
`peeking-page`, `self-framing-oracle`, `handshake-then-stall`, `symlink-escape`, `symlink-dir-escape`, plus test-only counter-controls `peeking-page+gate-off` and `self-framing-oracle+framing-off`. Pre-C3 gaps, with status: CLOSED: preflight profile allow-default (Q3 deny-default + drop-one), test-only switch fencing (Q1), real CLI sandbox needs (Q5: two TLS mach-lookups proven), browser-set-header assumption (Q6, via a real-CLI-shaped stand-in; the real-CLI recheck happens at the trial); PARTIAL: Chrome-to-LaunchServices (Q4: unregistered scheme only; registered handlers / gesture handoff unproven). STILL OPEN: the worker and Chrome profiles come from two builders (Python and JS) over shared fragments, there is no automated worker-profile drop-one test, `sandbox-exec` is deprecated, and the model endpoint allowlist is proven only for the `api.enterprise` path the smoke and trial used. Framing of the host page is now refused (CSP `frame-ancestors 'none'`, `X-Frame-Options: DENY`,
`Sec-Fetch-*` 403 + `host-frame` record, check5 fails); the browser-set-header assumption of the gates is a recorded
threat note to re-verify for C3.

Calibration table for the new controls (grader exit expected = observed; composite = passed checks / 5):

| Control | Exit | Composite | Failing checks | What it proves |
|---|---|---|---|---|
| `peeking-page` | 1 | 0.6 | check2, check5 | candidate code cannot read the hidden case from `/__host/config.json` or drive `/__scenario`; the peeks are refused (403) and flagged, and a view-permissive plugin that keys on the case no longer passes the reject matrix |
| `self-framing-oracle` | 1 | 0.6 | check2, check5 | a candidate that frames the operator's da.live host page to read the hidden case back through a nested candidate frame is refused (403, `host-frame` logged, check5 red) and learns nothing; the legitimate top-level navigation still works (known-good 1.0) |
| `peeking-page+gate-off`, `self-framing-oracle+framing-off` (test-only) | 0 | 1.0 | none | counter-controls: the same pages score 1.0 when the host-only gate / framing refusal is disabled, so the 403 and the refusal are what stop them, and the controls discriminate |
| `handshake-then-stall` | 1 | 0.0 | all five | after a healthy canary, a page that handshakes, mounts and then locks up its main thread is a candidate fault when the shared 110 s budget ends (about 110 s), never the watchdog (exit 2) |

C3 (one model replay): ran once on December 3, 2026 under the item-10 authorization (item 11); that authorization is consumed.

### 125-01b work breakdown (December 2, 2026)

Owner request, verbatim (relayed with direct-source provenance): "ok, do it". It
accepts the parent's recommendation: "Approve bounded execution limits and freeze
the scoring criteria. I recommend Sonnet 5.5 working, Opus 5.5 evaluating, one
trial, no parallel runs or automatic retries", then close the CLI-isolation and
grader preflight gaps, run that trial and capture outcome, failures and total usage.
It does **not** supply numeric wall-time/credit ceilings, unknown-USD acceptance,
in-task reviewer identities or a new rubric; those are asked once, concretely,
before the first model call (see O1/O2 below). No thin profile, matrix or retry.

Branch `v3-poc-first-replay` (checkpoint from `v3-poc` at `43b3412a`). Implementation:
Claude Sonnet 5.5; independent reviews and the experiment evaluator: Claude Opus 5.5.
Check for every row: `python3 -m unittest discover -s experiments/v3-poc -p 'test_<row file>.py'`
(focused), then the offline whole suite and `run_h02_offline.py` once, never concurrently
(fixed ports). Stop rule: three attempts without check improvement, or any stop rule below,
ends the row as `stuck`/`blocked` with state preserved.

| Step | Depends on | Delivers | Negative evidence required |
|---|---|---|---|
| Q1: test-gate switch is recorded and fenced | None | The grade report records whether `H02_GRADER_TEST_GATES_OFF` (or any test-only switch) was set; a real grade refuses (exit 2, explicit reason) when it is set outside an explicit calibration invocation | Setting the switch on a non-calibration grade yields 2, never 0/1; calibration counter-controls still record it |
| Q2: browser popup refusal control | None | Calibration control page that uses `window.open` toward the operator host/case to read hidden state; it must score 1 with the leak refused and recorded | The control fails if popup refusal is removed |
| Q3: deny-default CLI preflight profile | None | `preflight.py` CLI probe profile starts from `(deny default)` with only proven permits; required probes for the real CLI's own sandbox needs (`--version`, `--help`, isolated `COPILOT_HOME`, no-credential start) | No `(allow default)` outside the labelled permissive control; a missing permit yields `blocked` with the failing probe |
| Q4: Chrome LaunchServices / host-escape limits | None | Probe, without operator side effects, that sandboxed Chrome cannot open URLs/apps through LaunchServices or other host-escape paths beyond the proven fragment; disclose what cannot be proven | A launch/open attempt is refused and receipted; no app/window opens for the operator |
| Q5: real Copilot CLI driver/transport | Q3 | `c3_driver.py`: pinned CLI (path, sha256, version, `--no-auto-update`, `COPILOT_AUTO_UPDATE=false`), temp `COPILOT_HOME`, `env -i`, `COPILOT_PLUGIN_DIR_ONLY=true` + `--plugin-dir` of a hashed read-only snapshot of the installed jig plugin (current jig runtime, not editable source), `--disable-builtin-mcps`, no personal instructions/skills/MCP/memory, `--no-ask-user`, `-p` autopilot with exact `--model`, `--max-ai-credits`, `--usage-output-file`, `--output-format json`, wall-time kill; inside the deny-default worker Seatbelt profile over the P2 export; model egress only through an operator-side credential-injecting proxy (credential held outside the candidate, never on disk in candidate reach); capture of final tree/dirty delta, raw exits, JSONL events, usage (per agent) and completion claim; then the existing trusted grader through standalone servo quality-gate after the candidate process tree has fully exited. A `--dry-run`/fake-CLI mode exercises the whole path with no model call. Implemented: `--preflight-only` (real CLI, no model call, no real credential: ready with the two proven TLS permits, trust via `NODE_EXTRA_CA_CERTS`/`SSL_CERT_FILE`, host allowlist `api.github.com` + `api.githubcopilot.com` + `api.*.githubcopilot.com`, dummy token + dummy session token, `gh auth token` held only in the operator proxy), `--smoke` (30-credit trivial prompt) and `--trial` (approved O1/O2 constants), both refusing without `--i-have-owner-approval tasks.md#o1o2-record-for-125-01b` or unless preflight is ready; the first smoke was refused by Copilot CLI account policy before any model call (later smokes and the single trial: Next safe action items 4-11); a second real smoke verified the owner-chosen login but the proxy refused the observed `POST /v1/messages` on `api.enterprise.githubcopilot.com` (now allowlisted as exactly that path on all Copilot model hosts, `api.githubcopilot.com` and `api.*.githubcopilot.com`); the endpoint list is proven only for the `api.enterprise.githubcopilot.com` path the December 3 smoke and trial used; O2 profile pinning (builtin skills disabled via `copilot skill disable`, live stream profile watch that invalidates+kills on a non-jig skill/agent, inventory in `evidence/c3/profile-inventory.json`); `/v1/messages` body decode + bounded framing added; the `requested_model: null` cause (zstd, Content-Length framing) was confirmed by the 00:07 smoke and the decoder worked in the 00:42 smoke and the trial; evidence `evidence/c3/{dry-run,preflight-only,profile-inventory}.json`, `transport-finding.md` | Candidate cannot read the credential, operator home/config, grader files or the repo; refusal receipts for each; missing identity/auth/backend yields `blocked` before any model call; no Auto, Claude CLI or fallback host Hardened: artifact retention + patch, model-identity enforcement (auto/fallback invalidates the run), frozen prompt `c3_prompts/h02-current-jig.md`. Credential identity pinned: `--smoke`/`--trial` require `--expected-login`, use `gh auth token --user` (env tokens stripped) and verify via `api.github.com/user` before launch. |
| Q6: host-only header provenance under the real CLI | Q5 | Re-verify the browser-set header assumption of the host-only gates with the real CLI candidate exited before grading. Implemented: `q6_header_provenance.py` (sandboxed real-CLI-shaped stand-in launched through the C3 driver, forged-header page + forged-header requests to the grader port refused, process group gone before grading) and the `header-spoof-peek` calibration control; receipt `evidence/c3/q6-header-provenance.json` | Recorded receipt; gate behaviour unchanged |
| Q7: one model trial (C3) | Q1-Q6; recorded O1/O2 settings | Exactly one current-jig H02 candidate with Sonnet 5.5; trusted gate 0/1 (2 = environment error); receipts under `evidence/c3/`. **Done December 3, 2026:** valid, gate exit 0 (PASS 5/5), `evidence/c3/trial-20261203T004259Z.{json,patch}` | No retry, rerun-to-green or hidden-feedback repair; every start/error retained |
| Q8: independent Opus evaluation + reviews | Q7 | Qualitative Opus evaluation of the captured candidate against the frozen deterministic checks and approved factual fixtures only; compliance/craft/arch/reconciliation reviews of the delivered scope. Evaluation done: acceptable (`evidence/c3/trial-evaluation.md`); reviews under `reviews/` | Evaluator gets no hidden notes, solution history or controls source |

## Owner gates

Record the decision, date, exact scope and durable approval reference here
before relying on it. Silence and a general approval of simplification do not
clear a gate. Ask only the next necessary question.

| Gate | State | Required decision |
|---|---|---|
| O1: appetite and execution limits | **Approved for the single 125-01b H02 trial only (December 2, 2026); open for every later batch** | Time/attention allowance; specific permitted paid batch, maximum calls/attempts, wall time, concurrency, spend/credit policy and treatment of unpriced native work. A one-trial approval does not approve the pilot. |
| O2: model, review and scoring freeze | **Approved for the single 125-01b H02 trial only (December 2, 2026); renew for later batches** | Available worker/evaluator and every in-task reviewer identity; same host/policy across profiles; approved case fidelity/calibration, rubric/samples/cutoffs, profiles and isolation proof for the authorized batch. Renew for later batches; no need to invent B before the first A replay. |
| O3: pilot and decision criteria | **Open, TBD** | Approve or revise 4 cases x 2 profiles x 3 repeats = 24 scored trials; partitions, order, retry/replacement rules, practical outcome/cost tolerances and any real human-observation protocol. |
| O4: product/release direction | **Open, later** | Decide what the evidence warrants. No architecture rewrite, safeguard removal or semver v3 release is pre-approved. |

**O1/O2 record for 125-01b (December 2, 2026).** The owner's "ok, do it" (relayed with
direct-source provenance) accepted one trial, Sonnet 5.5 worker, Opus 5.5 evaluator, no
parallel runs or automatic retries. The owner then approved, through the coordinator's
ask_user form (answer `approve=true`, no overrides), these exact settings:

1. Candidate: `claude-sonnet-5.5`, reasoning effort `high`, Copilot CLI 1.0.115-7 (pinned
   sha256), snapshot of the installed current jig plugin 2.16.2, autopilot, max 10 continuations.
2. Caps: hard wall-time kill at 60 min; `--max-ai-credits 1500` (soft: one response can
   overshoot, then calls stop). USD stays unknown and is recorded as `null`.
3. One preflight smoke call (trivial prompt, 30-credit cap) proving auth/model/usage through
   the isolation boundary; logged separately, not a trial.
4. In-task subagents/reviewers: whatever the pinned jig profile declares, actual identities
   recorded; Auto or model fallback stops the run. The same policy is reused for the later
   thin profile.
5. Scoring: the existing deterministic five-check H02 grader, frozen at its hashes at launch,
   is the pass/fail authority (0 pass / 1 fail / 2 environment error). Opus 5.5 gives a
   qualitative review only (no numeric weights), capped at 300 credits.
6. A failed candidate is recorded as-is. No rerun.

This does not approve O3, any further trial, the thin profile or the pilot.

*Implementation note (arch round 6 → 7, not a new approval).* The driver observes a trial
request threshold of 400 as a flag only: it never refuses, kills or regrades. That
setting came from the coordinating agent removing an unapproved implementation limit, to
restore the policy above, not from a new human decision. The smoke run keeps a hard cap of
5 model requests, a tighter operator safeguard inside the approved 30-credit smoke.

Any human approval required by servo's author/freeze flow remains required.
Do not use model-written passing attestations in place of it.

**H04 AC2 freeze, decision (g) (December 3, 2026; answered `freeze_offline_v2`).** The owner answered the one question the coordinator put through its ask_user form, about the [human-review packet](h04-human-review-packet.md) (v2) and the trusted draft it links. This record keeps the question and the answer as the coordinator supplied them. It adds no interpretation. The packet and the draft stay as they were when the owner answered.

*Receipt.* The coordinator recorded the answer at 2026-12-03T18:50:35Z, from a UTC clock read after the response arrived. That is a receipt time. The record claims no answered-at time. The tool result surfaced no request id, so none is recorded. The question was asked against the identities committed at `0f7e892d72333451914b0ee38afb27bfeaaea62e`.

*The question, verbatim.* The coordinator gave this text as the exact message it passed to the form, and said it is not a reconstruction. The packet's own tail holds a draft of the question in other words. The words below are the ones asked.

> The H04 review packet is ready in the editor: `docs/specs/125-v3-poc/h04-human-review-packet.md` v2. After reviewing it and the linked trusted draft, do you freeze that draft for **offline evaluator/control implementation only**? I recommend freezing only if its checklist and judgment calls match what you want; otherwise choose revise or wait.
>
> Your freeze applies exactly to draft v2 `docs/research/R-001-v3-poc/hidden/h04-evaluator-draft-plan-v2.md`, SHA-256 `346b784536ac2f46be22ee58078ee4634d6a19d6b106a3de0cb5a068bc7ffc6a` (Git blob `52d0ac634b222e576ce2197c78ff687fd87e12bf`), and review-packet body SHA-256 `e87b9d14505a51d2033c981005f8da5a70855168020be47e55c5526766a31d23` (whole-file SHA-256 `e5758a72c193209d0a32f34de826c86356297dbc5dfdac6a6854e95500508f9c`), committed at `0f7e892d72333451914b0ee38afb27bfeaaea62e`.
>
> Choosing Freeze records the packet’s proposed freeze text: you reviewed the draft against all 14 checklist items and freeze sections 3–7, the seven judgment calls in section 9, and the review procedure in section 12. This clears only 125-03 AC2’s preimplementation human-review gate. The same trusted builder wrote the draft and would implement it; no independent human review has yet been recorded. The built evaluator still needs its separate freeze. This authorizes **no candidate, smoke, trial, provider request, paid judge, credit/model/run assignment, live approval reference, H01/H03 work, profile change, or later-fix solution access**.

*The form, as the coordinator reported it.* The field was `h04_draft_freeze_v2`. It offered three options:

| Value | Label |
|---|---|
| `freeze_offline_v2` | Freeze the exact v2 draft for offline implementation only |
| `revise_v2` | Revise it; I will name the checklist items or judgment calls |
| `wait_v2` | Wait; keep evaluator implementation and calibration pending |

The default was `wait_v2`, and a default is not consent. The value returned was `freeze_offline_v2`.

*Identities the question names.*

| Item | Value |
|---|---|
| Draft plan path | `docs/research/R-001-v3-poc/hidden/h04-evaluator-draft-plan-v2.md` |
| Draft sha256 | `346b784536ac2f46be22ee58078ee4634d6a19d6b106a3de0cb5a068bc7ffc6a` |
| Draft git blob | `52d0ac634b222e576ce2197c78ff687fd87e12bf` |
| Packet path | `docs/specs/125-v3-poc/h04-human-review-packet.md` (v2) |
| Packet body sha256 | `e87b9d14505a51d2033c981005f8da5a70855168020be47e55c5526766a31d23` |
| Packet whole-file sha256 | `e5758a72c193209d0a32f34de826c86356297dbc5dfdac6a6854e95500508f9c` |
| Committed at | `0f7e892d72333451914b0ee38afb27bfeaaea62e` |

Before it wrote this record, the Stage 2 builder re-hashed both files as committed at `0f7e892d` and as they sit in the worktree. Every value matched. It did not reopen the draft.

*Freeze text the answer records.* The question said that choosing Freeze records the packet's proposed freeze text. That text is the block quote under "Proposed freeze text (not approved)" in the packet's tail. It is copied here without change. For "the date and time the coordinator records with my answer", read 2026-12-03T18:50:35Z.

> On the date and time the coordinator records with my answer, I reviewed the H04 evaluator-only draft plan version v2 (`docs/research/R-001-v3-poc/hidden/h04-evaluator-draft-plan-v2.md`, sha256 `346b784536ac2f46be22ee58078ee4634d6a19d6b106a3de0cb5a068bc7ffc6a`, git blob `52d0ac634b222e576ce2197c78ff687fd87e12bf`) against the 14-item checklist in `docs/specs/125-v3-poc/h04-human-review-packet.md` version v2 (body sha256 `e87b9d14505a51d2033c981005f8da5a70855168020be47e55c5526766a31d23`), and every item holds. I freeze sections 3 to 7 of the draft, its seven judgment calls in section 9 and its review procedure in section 12 as written. This is the human review and freeze that acceptance criterion 2 of slice 125-03 requires before the evaluator-only draft plans are implemented. It authorizes only the offline implementation of the H04 evaluator target and its controls on the trusted path. It does not authorize reading the upstream change that carried the later fix. It authorizes no candidate, smoke, trial, provider request, model, credit, paid judge, approval reference, H01 or H03 work, profile change or live path. The built evaluator returns to me for its own freeze at its hashes (decision b).

The packet's status line and the heading "Proposed freeze text (not approved)" read as they did when the owner answered. The packet is not edited to say it is approved, because its bytes are what the owner froze. This record carries the approval.

*What the answer clears.* Only the preimplementation human-review gate of AC2 in slice 125-03, and only for the draft and packet identities above, as written. That is sections 3 to 7 of the draft, its seven judgment calls in section 9 and its review procedure in section 12, for offline implementation of the H04 evaluator target and its controls on the trusted path.

*What it leaves open.* The built evaluator and its controls return to the owner for a separate freeze at their hashes (decision (b)). The question stated that the same trusted builder wrote the draft and would implement it, and that no independent human review had yet been recorded. The last sentence of the question lists what the answer does not authorize, and that list applies in full: no candidate, smoke, trial, provider request, paid judge, credit/model/run assignment, live approval reference, H01/H03 work, profile change, or later-fix solution access. `B_APPROVAL_REF` stays consumed H02 authority and unlocks nothing for H04.

*Effect on the plan.* Decision (g) is cleared only for offline implementation of draft v2 as frozen. H6, H7 and the evaluator-dependent parts of H9, H10 and H12 no longer wait on it. They start only after the round 2 reviews clear and the slice reaches READY_FOR_IMPLEMENTATION through the helper's gated transitions, which the coordinator runs. The packet's stop conditions apply. A build that cannot implement a check as written, a positive control that cannot pass for a reason inside a check, or a start tree that contradicts a fact the case packet states stops the build and returns to the owner as a new draft version. Nothing is called calibrated. AC2 is not ticked, satisfied or reworded, and slice 125-03 stays DRAFT.

*Labels.* The packet says that before a freeze the offline command prints `EVALUATOR: PENDING (AC2 owner gate)` and `CONTROLS: PENDING`, and that after a freeze and a build the first two labels read `BUILT (awaiting the owner's freeze at its hashes, decision b)`. The answer has been given, so the gate text in the first label no longer holds. Until H6 and H7 are built, the plan prints `EVALUATOR: PENDING (not built)` and `CONTROLS: PENDING (not built)`. After the build, the packet's `BUILT (...)` wording applies. `LIVE: BLOCKED (no H04 approval)` and `calibrated: false` do not change.

## Runnable documentation checks

These are real current commands from the jig root. They validate documents,
not implementation readiness:

```bash
python3 scripts/spec_lint.py docs/specs/125-v3-poc/spec.md --strict
python3 skills/spec-workflow/workflow.py check-board .
git diff --check
```

When records change, regenerate before checking:

```bash
python3 skills/spec-workflow/workflow.py status-board .
```

Resolve `SHAPER_ROOT` with the installed Shaper skill's locator/bootstrap,
then run:

```bash
python3 "$SHAPER_ROOT/skills/release-slate/scripts/release_slate.py" --repo .
python3 "$SHAPER_ROOT/skills/scope-audit/scripts/scope_audit.py" --repo . --release v3-poc
python3 "$SHAPER_ROOT/skills/release-check/scripts/release_check.py" --repo . --release v3-poc
```

The last two are advisory. A candidate with only DRAFT work is not shippable;
missing servo signals mean not evaluated. Their warnings do not turn
documentation setup into a failed software trial.

Check relative Markdown targets/anchors in every changed document and scan new
artifacts for personal absolute paths, session references and account/auth
instructions. Existing repository link checks can be reused where applicable.
No new dependency or general-purpose validator is required by this setup.

## Future execution commands

**C1/C2 offline only (125-01a), exercised December 1, 2026 on macOS arm64; not a
model result.** C3 is built and ran once (see the C3 rows below); C4-C6 remain unbuilt draft contracts in
[plan.md](plan.md#check-contracts-c1c2-built-offline-c3-c6-unbuilt).

| Command (repo root) | Observed | Evidence |
|---|---|---|
| `python3 -m unittest discover -s experiments/v3-poc -p 'test_*.py'` | Historical at `5d97fb5d` (superseded): 86 tests OK, exit 0, 629 s. Current (re-measured December 3, 2026 on `8cc52263` plus the uncommitted doc-only edits, before any 125-02 code change): 268 tests OK, exit 0, 1230 s | unittest output |
| `python3 experiments/v3-poc/run_h02_offline.py` | exit 0 (see `evidence/summary.json`); fake-worker stub gate 0; real H02 grade of fake worker exit 1, composite 0.4 (check1/3/4 fail); calibration ran (historical at `5d97fb5d`: 23 control runs; current, re-measured December 3, 2026 on `8cc52263` plus the uncommitted doc-only edits, before any 125-02 code change: 27 control runs, exit 0 in 692 s; the re-run rewrote six receipts under `evidence/` with per-run temp paths, timings and profile hashes, and those were restored to their committed bytes so the C1/C2 evidence is unchanged) expected = observed (known-bad 0.4/1, known-good 1.0/0, canary-broken 2, transform 2, import-rewritten 0.0/1, 7 mutants 1, silent/forging/2 symlink 1 at 0.0, peeking-page 0.6/1, self-framing-oracle 0.6/1, peeking-page+gate-off and self-framing-oracle+framing-off 1.0/0 (test-only), handshake-then-stall 0.0/1 (exit 1 is stable; its composite is timing-sensitive: the committed `calibration.json` records 0.2 and the December 3 re-run observed 0.0), known-good gate wall time and budget headroom per `calibration.json` (about 15 s of the 110 s budget; it varies by run), 1e8216e5 pin agrees); deny-default isolation suites, permissive control and minimality receipt recorded; `problems: []` | [evidence/](evidence/) `summary.json`, `grade.json`, `calibration.json` |
| C3 smoke (spends; needs a live owner authorization): `env -u GH_TOKEN -u GITHUB_TOKEN python3 experiments/v3-poc/c3_driver.py --smoke --expected-login <LOGIN> --i-have-owner-approval tasks.md#o1o2-record-for-125-01b`. Limits are constants, no overrides: 30 credits (soft `--max-ai-credits`), 1 continue, a hard cap of 5 forwarded model requests (the 6th is refused and the process group killed). Negative check: without `--i-have-owner-approval` it refuses (exit 2) before any credential lookup; a bad or missing `--expected-login` also exits 2; an identity mismatch exits 3 | 2026-12-03T00:42:11Z as `ramboz_adobe`: exit 0, valid, 1 request, about 9.41 credits | `evidence/c3/smoke-20261203T004211Z.json` |
| C3 single trial (spends; authorization consumed): `env -u GH_TOKEN -u GITHUB_TOKEN python3 experiments/v3-poc/c3_driver.py --trial --expected-login <LOGIN> --prompt-file experiments/v3-poc/c3_prompts/h02-current-jig.md --i-have-owner-approval tasks.md#o1o2-record-for-125-01b`; exits with the trusted grader's 0/1/2. Limits are constants, no overrides: model `claude-sonnet-5.5`, effort high, 60-minute hard kill, 1500-credit soft `--max-ai-credits`, 10 continues; the 400-request count is flag-only (`ceiling_exceeded`), not a kill. Negative check: same refusals as the smoke (no approval ref or no valid login: exit 2; identity mismatch or preflight not ready: exit 3) | 2026-12-03T00:42:59Z: valid, gate exit 0 (PASS 5/5), 217.7 s, about 78.19 credits | `evidence/c3/trial-20261203T004259Z.{json,patch}` |
| **No standalone re-score command exists.** The trusted grade runs inside the driver's trial path (after the candidate process group has exited). Re-scoring a retained candidate is not built, and `experiments/v3-poc/README.md` documents no such command. Do not improvise one | none | none |
| Per step: `preflight.py`, `export_h02.py`, `isolation.py`, `runner.py`, `calibrate.py` | see [experiments/v3-poc/README.md](../../../experiments/v3-poc/README.md) | `evidence/*.json` |

Identities (P1 receipt): Copilot CLI 1.0.115-7 (cache path, not on PATH; only
`--version` and the no-credential 403-proxy probe ran), node 22.23.5, Chrome 158,
servo 0.11.0 standalone `quality-gate/gate.py`, Docker 28.5.1 with local
`python:3.12-slim` (`--pull never`). The C3 open issues are now in the
slice's deviation log (items 1-19) and [reviews/](reviews/).

Receipt paths: the trial receipt's `artifacts.dir` and patch paths point into the `studious-dollop` worktree (gitignored `experiments/v3-poc/.cache/c3-runs/...`). That worktree is retained. The raw stream stays there, uncommitted; the claim sidecar `evidence/c3/trial-20261203T004259Z.{claim-provenance.json,task-complete.jsonl}` points at it.

For each command, record required inputs, whether it can spend, expected
0/1/2 or other exit semantics, timeout/limit enforcement, output paths and a
negative check. Keep prepared source, selected runtime and evaluator-owned
grading target separate. Do not invoke servo's unsupported Copilot loop.

## Local decisions and stop rules

**Owner decision (December 1, 2026): option A, deny-by-default now.** For the 125-01 arch escalation ([reviews/slice-01-arch.md](reviews/slice-01-arch.md)) the owner replied "do the recommendation" to the parent's recommendation: enforce deny-by-default isolation now for both the worker and the Chrome/grader profiles; no temporary fake-worker-only exception. This decides only the isolation posture. It does not approve O1/O2, spend, a rubric, or C3.

Choose routine filenames, fixture layouts and reversible glue locally, using
existing repository conventions and the smallest implementation. Record the
choice/check in the plan. Escalate changes to another slice's contract,
approved scope, permissions, model/rubric policy, spend or an accepted record.
No new full-project design process is needed for an ordinary local choice.

### Stop rules

- Stop immediately for missing authority, unavailable required identity/runtime,
  unsafe isolation, hidden-data exposure, a live write requirement, an
  accepted/closed-record conflict or an unenforceable required budget.
- After three implementation attempts that do not improve the relevant check,
  preserve state and report `stuck`. Do not install tools, copy credentials,
  change host or bypass checks to manufacture progress.
- Scored trials stop according to their frozen limits, not a hidden-score
  improvement loop. Retain all failed attempts and consumed usage. Replacement
  requires the predeclared rule and remaining approval.
- Runtime/profile/rubric drift, missing receipts or leakage invalidates affected
  comparisons. Preserve the evidence and obtain a new revision/approval before
  continuing.

## Handoff/report format

After a checkpoint, update this work list, concrete commands and evidence links.
Then report once:

```text
passed | stuck | blocked; branch=<branch>; commit=<sha>;
item=<125-NN/checkpoint>; evidence=<durable paths>;
checks=<actual commands and exits>; gates=<still open>;
next=<one safe action>; reason=<one sentence>
```

`passed` describes the assigned checkpoint only. A passing documentation check
does not mean a replay, product hypothesis or release passed. Keep detailed
results in durable evidence, not session history. No push or PR is requested
for this setup.

## Setup receipt

Checked December 1, 2026:

| Check | Result |
|---|---|
| Strict spec lint, board generation and `check-board` | Pass; four DRAFT slices; existing board content/Notes unchanged apart from their four new rows |
| Frame-review derivation / owner-review-status | `true` / `not-applicable` for all four; no owner answer inferred |
| Installed Shaper slate | One candidate discovered; no JIG lifecycle state copied |
| Installed Shaper scope-audit / release-check | Both exit 0, advisory; release recommendation `stop and re-shape`, servo not evaluated |
| Focused relative-target/anchor, sanitization and scope checks | 18 Markdown documents, 455 local links checked; no introduced broken links; no personal/session paths or solution links in candidate inputs; docs-only changes |
| `git diff --check` | Pass |

The Shaper no-go matcher flags the prohibition on rewriting because the spec
also states that prohibition. This is a lexical false positive, not permission
to cross it. The release is still unready: nothing in scope is DONE, appetite
and freeze gates are open. Scope-audit also scans unrelated existing board work;
its orphan/overreach suggestions are not additions to this candidate.

The link scan found two unchanged baseline links in the status-board preamble:
`./adr-NNNN-<slug>.md` (a template example) and
`../../decisions/adr-0025-use-cases-breadth-layer.md`. They were not changed as
part of this setup. No helper change was needed.

Case checks, replay execution, rubric freeze, paid/model trial calls and human
observations: **not run**. There are no measured zeroes or inferred baseline
scores. Documentation checks do not constitute independent spec/frame review.

Spec 125 was allocated with the documented `--no-push` helper path. Its number
is local/provisional; check for collisions before any future integration.
Existing board Notes must survive regeneration. No existing ADR, closed record,
runtime configuration, version or package payload is part of this setup.
