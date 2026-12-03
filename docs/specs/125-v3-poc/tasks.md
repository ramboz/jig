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

## Ordered work

Statuses below track work, not a second JIG lifecycle. Slice frontmatter remains
the lifecycle source. Update this list at each checkpoint.

| Item | Status | Depends on | Check / evidence | Next action |
|---|---|---|---|---|
| D0: durable documentation setup | Complete, documentation only | None | Setup receipt below; branch-local documentation commit | Done |
| [125-01a: offline H02 path](slice-01-trusted-h02-replay.md) | Built and exercised offline (fake worker only); deny-by-default isolation (owner option A) built; reviews cleared for the offline subset only: compliance pass (round 3), arch pass (round 3), craft pass (round 4, after the self-framing case-oracle blocker was closed: host pages refuse framing, `self-framing-oracle` plus a counter-control). Not REVIEWED or DONE: C3 is unmeasured (blocked on O1/O2 at the time; historical, O1/O2 since recorded) | D0; implementation assignment (above); spec/frame review (passed round 9; that was the frame critique, not a spec review; the late post-trial spec review is in [reviews/slice-01-spec-review.md](reviews/slice-01-spec-review.md)) | C1/C2 per the [breakdown](#c1c2-work-breakdown): historical counts at `5d97fb5d` (superseded): 86 tests OK (661 s), end-to-end exit 0, `problems: []`, 23/23 controls. Current counts (re-measured December 3, 2026 on `8cc52263` plus the uncommitted doc-only edits, before any 125-02 code change): 268 tests OK (1230 s), `run_h02_offline.py` exit 0, `problems: []`, 27/27 control exits expected = observed; reviews in [reviews/](reviews/) (compliance r3 pass, arch r3 pass, craft r4 pass; craft r4 nits carried to pre-C3: record the test-only gate switch in the grader report, quote timing from the receipt) | Historical (superseded; O1/O2 since recorded): owner decision on O1 limits and an O2 frozen rubric for one C3 trial. Current gates: see the 125-01b row |
| [125-01b: one current-jig H02 replay](slice-01-trusted-h02-replay.md) | C3 ran once (item 11): the 00:42 smoke was clean, the single trial was valid and the deterministic grade was PASS 5/5; capture gaps are disclosed. Earlier smokes failed closed (item 8). DONE after the late close-out; no authorization is live | 125-01a; O1/O2 | C3 built and run once: `evidence/c3/trial-20261203T004259Z.json`, `trial-evaluation.md` | DONE (December 3, 2026, late, post-trial close-out: spec review r2, reconciliation r2); no further run authorized |
| [125-02: thinner H02 comparison](slice-02-thin-h02-comparison.md) | The paid B milestone ran once on December 3, 2026 (L1-L8 above): the smoke was clean, the single trial was valid with gate PASS 5/5, and one blind Opus comparison ran. Result: PARITY-ON-QUALITY + TREATMENT NOT EXERCISED. Earlier: spec review r3 pass; B pinned offline (digest `d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc`); offline-subset reviews passed | 125-01 DONE; the B approval (consumed) | C4 paired run: built and run once; [b-comparison.md](evidence/c3/b-comparison.md), [plan.md freeze and criteria](plan.md#h02-a-vs-b-freeze-and-criteria-drafted-december-3-2026-after-as-outcome) | DONE (December 3, 2026) after live-scope compliance, craft and reconciliation passes. No further live run is authorized; 125-03 needs its own owner approval |
| [125-03: remaining families](slice-03-case-family-expansion.md) | Not started | 125-02 DONE; profile frozen; applicable O1/O2 approval | C5, **unbuilt check contract** | Prepare/grade each additional family without tuning leaks |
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
