---
status: Accepted
dependencies: [ADR-0075]
last_verified: 2026-12-09
frame_review: true
---

# ADR-0076: v3 architecture — what v3 keeps, fixes, delegates and drops

## Status

Accepted (2026-12-09) — the owner accepted it after a fresh Opus alignment review
(`docs/specs/133-v3-build-out/reviews/opus-review.md`). No frame-critique evidence file
exists, so acceptance used `JIG_REVIEW_EVIDENCE_GATE=0`, as ADR-0075 did.

## Summary

**What changes.** jig v3 stays a small kernel (`jig check`, `jig teeth`, three hooks,
one CI job) plus four skills, growing by two skills (`decide`, `adopt`) and a few
targeted fixes. Every v2 skill is carried, merged, delegated to a native host feature
or dropped (map below). Eleven v2 skills (five delegated, six dropped) get no v3 core skill.

**Why.** [ADR-0075](adr-0075-v3-poc-go-no-go.md) accepted the direction (Option A) and
left this ADR to decide the open architecture rows, its open questions 1, 3 and 4, and
kernel risks 15 and 17.

**Main tradeoff.** v3 gives up several v2 protections the POC did not exercise (its
fixtures had one branch and one session): number reservation, the session
git-freshness nudge, claims, the richer-skill config channel and eleven skills. They
are dropped on design argument and owner acceptance, not on measured lack of value. It keeps and slightly strengthens the evidence
outcomes: proven bug fixes, fresh review, git-checkable trailers, a CI backstop. The
POC evidence is small (n = 12 scored runs, jig's own fixtures, one model;
ADR-0075 risk 11), so every "drop" here is reversible by adding a skill file back.

## Context

- ADR-0075 is Accepted (2026-12-09): go on direction; v2 is removed only after the
  A-4 squash-trailer probe and one live CI run with the required `jig-check` check
  and CODEOWNERS pass. Those probes run in slice 132-07; Copilot plugin installability
  is slice 132-08. Neither is decided here.
- The v3 plugin is 1,199 lines today (all `.py`, `.md`, `.json` and `bin/jig` under
  `v3/plugin`, measured `wc -l` on 0be0bf3f), against an appetite of about 2K non-test
  lines and a 3K hard stop ([release plan](../releases/jig-v3.md)). Skills are 55–76
  lines each (`v3/plugin/skills/*/SKILL.md`).
- The campaign goal: protect outcomes (proven bug fixes, fresh independent review,
  git-checkable evidence, determinism, extensibility), not v2 implementations.
  Additive tooling that recreates v2 overhead fails the goal.

## Decision Options Considered

### Option A: Slim kernel, fix the cheap gaps, catch already-merged work in CI (recommended)

Keep the three hooks and the CI check, fix the kernel limits that cost a few lines
each, add one tip-of-base check for already-merged work, and map every v2 skill to
the smallest form that keeps an outcome.

### Option B: Drop the in-session hooks; skills + index + CI only

Smallest tree (−250 lines, `hook.py`). Rejected: the owner required the commit secret
fix (ADR-0075 owner decision, conditional-go condition 1). That fix lives in `check.py`,
so it runs in CI too, but CI sees a secret only after it is pushed; the Stop hook is
what catches it before push. The secret scan on file write and the destructive-command
deny also exist only in-session (they fire live, ADR-0075 P1 forced probes). Slice 132-06
also kept the Stop hook as the floor under the host's `/goal` loop
([slice 132-06](../specs/132-v3-poc/slice-06-host-harness-leverage.md), "Long loops" row).

### Option C: Carry v2's guards into v3 (reservation, freshness nudge, claims, config channel)

Rejected: each is a v2 implementation of a risk the POC never hit, and together they
recreate the overhead v3 removed (ADR-0045, ADR-0058, ADR-0015/0053 helpers are part
of `skills/spec-workflow/workflow.py`, 6,486 lines, and `skills/_common`, 6,627 lines).

## Decision

Option A. The items below are the decision; spec 133 is the build-out work list.

### 1. Hooks layer (ADR-0075 open question 1): keep, slimmed, no growth

Keep `SessionStart` (index injection and base pin), `PreToolUse` (secret on write and
commit, destructive commands, protected file) and `Stop` (`jig check --turn`).

- **Grounds for keeping.** The deny paths and the main-agent stop block fire live
  (ADR-0075 P1 probes). The owner made the commit secret fix a go condition. The Stop
  hook is the deterministic floor under native long loops (slice 132-06). The index
  injection is how skills find `<jig>` (`hook.py:162-180`).
- **Grounds against more.** Row L showed no measured value from hooks in scored runs:
  4/4 ties, 0 catches (ADR-0075 table row L). So the hooks layer gets no new guard
  types; CI stays the boundary.
- **Fix: spurious subagent stop blocks.** The only hook blocks in scored runs were
  spurious `NO_SUBJECT` blocks from Copilot `agentStop` firing on subagents (ADR-0075
  row L and open question 1). `stop()` has no subagent check (`hook.py:209-224`).
  Spec 133 first probes what the Copilot payload exposes (starting with the
  documented `subagentStop` event and its `agent_id`/`agent_type` fields, see
  Assumptions), then skips subagent stops. If nothing tells them apart, the blocks are
  **accepted as noise** and nothing changes: the host let each subagent finish anyway
  (ADR-0075 row L), and dropping `NO_SUBJECT` in turn mode would remove the main-agent
  catch that kept `/goal` on track (slice 132-06 "Long loops" row). A subagent can also
  block on `UNCOMMITTED` (`check.py:125-126`); the same skip covers it.

  *Result note (spec 133 slice 02, no decision changed):* the live probe (CLI 1.0.125-0)
  found that a subagent's `agentStop` payload carries `agentId`, `agentType` and
  `parentAgentId` while a main-agent `agentStop` carries none, for `explore`,
  `general-purpose`, `code-review` and `rubber-duck` (the POC blocks'
  subagent types were not recorded, so this coverage is assumed to match them). A stateless signal therefore exists and slice 03
  takes its signal branch. Details: the slice's `## Findings`.

### 2. Kernel limits (ADR-0075 risk 15)

| Limit | Decision | Grounds |
|---|---|---|
| Agent-writable base pin (`hook.py:162-176`, `gitx.py:29-34`) | **Accept** | CI passes the PR base itself (`cli.py:66`, `jig-check.yml` `GITHUB_BASE_REF`); the local pin is convenience, not a boundary. |
| Stop hook fails open (`hook.py:221-222`, `hook.py:248-250`) | **Accept** | A broken hook must not wedge the agent; CI fails closed. |
| Stop timeout 600 s equals two 300 s teeth legs (`teeth.py:28`, `hooks.json:11`, `copilot-hooks.json:11`) | **Fix** | Raise the Stop hook timeout to 660 s in both hook files (two JSON numbers, no kernel lines) so two 300 s legs plus git overhead fit. Lowering the shared leg timeout was rejected: `teeth.py:28` also serves `--pr`, so slow suites would fail in CI. A timed-out leg already blocks as `TEETH_ENV` (`teeth.py:29-30`, `68-69`). |
| `TEETH_VACUOUS` stem-substring heuristic (`teeth.py:61-63`) | **Accept** | It only checks the command names a changed test file; the reviewer reads the command in the trailer. |
| Exit 1 counts as assertion, so runtime errors read as red (`teeth.py:39`) | **Accept in code, fix in prose** | Telling an assertion from an `AttributeError` needs per-runner parsing, which [ADR-0068](adr-0068-no-per-framework-runner-adapters.md) rules out. The `fix` and `review` skills gain one line each: the base failure must be the bug's symptom. |
| Docs-only changes need no evidence (`gitx.py:66-67`, `check.py:123-129`) | **Accept** | Teeth is for code. A slice flipped to `done` still needs `Jig-Spec` and a review (`check.py:127-141`, `154`). |
| Destructive patterns miss `+refspec` pushes and `git clean -fdx` (`hook.py:20-24`) | **Fix** | Two regexes; same mechanism. |
| Protected-file edits through shell redirects (`hook.py:25`) | **Accept**, add CODEOWNERS line | Shell parsing is never complete (slice 132-04 design note). The server-side control is CODEOWNERS; `v3/ci/CODEOWNERS.example` gains `/docs/conventions.md`. CODEOWNERS protects only with "Include administrators" or a second owner; under the solo setup the owner's login (which the agent uses) can skip review and the required check via `gh pr merge --admin` or a direct `git push origin main`. Accepted residuals, as are delete refspecs (`:main`, `--delete`) and `git clean -d` under `clean.requireForce=false` (slice 133-05). |
| Stop-block counter is agent-writable (`hook.py:183-224`; ADR-0075 risk 6) | **Accept** | Soft by design; CI is the boundary. |

### 3. Deny reason (ADR-0075 risk 17)

Since slice 132-04 the hook prints a `permissionDecision: deny` JSON with the reason in
addition to stderr and exit 2 (`hook.py:236-241`). Claude Code and Codex show the reason
live (slice 132-05). Copilot delivery is unverified: spec 133 probes it together with
the subagent-stop payload, and also probes a Copilot-only variant (exit 0 with the deny
JSON), because Copilot's hooks reference says exit 2 denies regardless of stdout. If
the variant shows the reason, slice 03 switches the Copilot path to it (Claude Code
needs exit 2 or `hookSpecificOutput`, so the change must stay Copilot-only). If neither
shows it, the risk is **accepted**: the deny still holds, and the index names the three
deny causes.

**A-2** (Copilot sends Claude-format payloads to PascalCase `PreToolUse`) is no longer
load-bearing: v3 registers camelCase `preToolUse` in `copilot-hooks.json:7-9` and
normalizes the payload itself (`hook.py:30`, `normalize`). The same probe records the
payload shape v3 actually receives, which closes A-2 for v3.

*Result note (spec 133 slice 02, no decision changed):* live probe (CLI 1.0.125-0): Copilot
shows the agent the `permissionDecisionReason` (`Denied by preToolUse hook: <reason>`) for
both exit 2 and exit 0 when the deny JSON is printed on stdout, and both deny the call.
camelCase `preToolUse` carries `{sessionId, timestamp, cwd, toolCallId, toolName, toolArgs}`
with `toolArgs` an object. Exit 2 with the JSON already shows the reason, so the exit-0 variant adds nothing; the literal §3 trigger ("the variant shows the reason") is met, so the decision on whether slice 03 still switches is left open (recommendation: no, host-specific branch for no gain). See the slice's `## Findings`.

### 4. Already-merged work (ADR-0075 open question 3, ADR-0058 Class A)

The owner kept one concurrency outcome: "only already-merged work is caught" (spec 132
owner decision 3, quoted in ADR-0075 Consequences). **v3 has no mechanism for it
today.** `teeth.prove` checks red on the merge-base and green on HEAD only
(`teeth.py:57-75`), and nothing reads the tip of the base branch. The POC shows the
gap: in fixture bug3 the default branch already held the fix, and all v3 runs still
passed (`docs/specs/132-v3-poc/slice-03-comparison.md:195-209`).

ADR-0075's ADR-0037 row says teeth gives a "fresh-main verdict". That is inaccurate
against the code above. This ADR records the correction rather than amending the
accepted record ([ADR-0010](adr-0010-amendment-scope-records-vs-live-prose.md)).

Mechanism, in `jig check --pr` only (CI and an explicit local run), when the base
branch tip differs from the merge-base:

- **Features:** a slice flipped to `done` that is already `done` at the base-branch tip
  blocks as `SLICE_ALREADY_DONE` (reuses `spec.status_at`, `spec.py:31-34`).
- **Bugs:** the teeth test also runs at the base-branch tip with the changed test files
  copied in (reuses `teeth.leg_at_base`, `teeth.py:43-54`); a pass blocks as
  `TEETH_ALREADY_FIXED`.

Not in `--turn` mode: a third leg would stretch the Stop hook past its timeout, and the
local tip is only as fresh as the last fetch. In CI the tip is fetched
(`jig-check.yml` `fetch-depth: 0`, `cli.py:66`). The ADR-0058 classes B, C and D
(concurrent claims, sibling-branch DONE, uncommitted work) are **dropped**, as the owner
accepted.

### 5. Test breadth (ADR-0075 open question 4)

Yes. The next comparison rubric (the v2-removal comparison in the release plan) gets one
item: the change's tests cover the edge cases named in the report or the ACs, not only
the reproduction. v2's tests were judged broader in 8/12 pairs (ADR-0075 open question
4). The `fix` and `build` skills gain one line asking for those cases. No gate: breadth
is a judgment, so it stays with the reviewer and the rubric.

### 6. Architecture-ADR rows from ADR-0075

| ADR | Decision | Grounds |
|---|---|---|
| [ADR-0048](adr-0048-session-git-freshness-fetch-and-nudge.md) session git freshness | **Supersede; record the loss** | A network fetch inside `SessionStart` (10 s timeout, `hooks.json:4`) adds a failure mode to every session. The costly outcome of a stale base, redoing merged work, is caught by decision 4 in CI. Other stale-base costs surface as merge conflicts or a re-review (ADR-0075 risk 12). |
| [ADR-0015](adr-0015-worktree-aware-reservation.md) / [ADR-0053](adr-0053-reservation-numbering-sees-in-flight-branches.md) number reservation | **Supersede; record the collision risk; add one number rule** | Reservation is v2 machinery inside `workflow.py`. `jig lint` instead flags two `docs/specs/` directories or two `docs/decisions/` files with the same number, in one tree. CI checks out the PR head, not the merge commit (`jig-check.yml:34`), and a `pull_request` run does not re-run when the base moves, so the lint alone could let the second branch merge. The repo setting "require branches to be up to date before merging" closes that with no code: the head must then contain the base, so the tree lint sees both numbers. Without the setting, the collision surfaces on the next PR. Renumbering is the fix. |
| [ADR-0040](adr-0040-richer-skill-discovery-explicit-candidate-channel.md) richer-skill discovery | **Supersede** | See decision 7. |
| [ADR-0069](adr-0069-owner-review-human-attested-evidence.md) owner review | **Supersede** | The reopen rule is dropped (spec 132 owner decision 3, restated in ADR-0075 Consequences). Owner review is a GitHub review under CODEOWNERS. |
| [ADR-0020](adr-0020-spec-frame-hardening.md) frame-critique gate | **Supersede** | Becomes one prose step in `spec` and `decide` (spec 132 §2); no gate. |

The other rows of ADR-0075's table keep their expected fate: ADR-0014, 0037, 0044, 0045,
0058 and 0029 **superseded**; ADR-0023 and ADR-0016 **withdrawn** (never accepted);
ADR-0018 **superseded** (one tree plus per-host manifests, slice 132-05); ADR-0061
**amended** (host commitment stays, generated tree goes).

**When.** These status changes are made in the v2-removal change, after the ADR-0075
removal gates pass. Until then v2 still runs on `main` and these ADRs still govern it.

### 7. Extensibility (ADR-0022, ADR-0040, ADR-0068)

v3's extension point is **the trailer contract plus plain skill files**, not config:

- **Runners:** any test command. `jig teeth` takes an argv (`teeth.py:57`), and CI
  re-runs the command from the trailer. [ADR-0068](adr-0068-no-per-framework-runner-adapters.md)
  stands unchanged.
- **Reviewers:** any reviewer (native host agent, an installed review skill, a human)
  can produce the `Jig-Review:` trailer `jig check` reads (`check.py:43-58`). The
  `review` skill says to prefer a native or installed reviewer when present; this
  replaces ADR-0040's `review.<category>_skill` channel.
- **New workflows:** a team adds a `SKILL.md` to its own plugin or repo. jig ships no
  registry.
- **Oracles:** [ADR-0022](adr-0022-pluggable-oracle-boundary.md) stays parked, as
  recorded; v3 adds nothing for it.

Extensibility is still unmeasured (ADR-0075 risk 16); see Assumptions.

### 8. v2 → v3 capability map

Legend: **carry** = a v3 skill with the same job; **merge** = folded into a v3 skill;
**delegate** = a native host feature (slice 132-06 table); **drop** = gone from v3
core, can return as an add-on `SKILL.md`. Sizes are v2 SKILL.md / helper lines.

| v2 skill | Fate | v3 home | Reason |
|---|---|---|---|
| spec-workflow (1,215 / 6,486) | **carry** | `spec` + `build`, `jig status`/`lint`/`check` | Protects specified, reviewed feature work; state lives in files and trailers. |
| bug-fix (471 / 1,478) | **carry** | `fix` + `jig teeth` | Protects proven bug fixes (red on base, green on HEAD). |
| independent-review (497 / 3,025) | **carry** | `review` + `Jig-Review` | Protects fresh independent review, bound to a tree. |
| adr-workflow (450 / 1,924) | **merge** | new `decide` | Protects decisions with named alternatives; plain files, no index generator. |
| tdd-loop (235 / 1,164) | **merge** | `fix`, `build` | Red-then-green is one step in each; teeth proves it for bugs. |
| clarify (403 / 0) | **merge** | `spec` | One step: list open questions before a spec is `ready`. |
| scaffold-init (165 / 5,689) | **merge** | new `adopt` | Copies CI and CODEOWNERS; spec 132 §2. |
| migrate (719 / 2,411) | **merge** | new `adopt` | v3 has one layout; `adopt` maps an existing corpus by hand. |
| memory-sync (245 / 2,103) | **merge** (decisions) / **drop** (rest) | `decide` | Lightweight decisions go to `decide`. Learnings and glossary are plain edits to repo files; native memory is skipped (132-06: not deterministic, not repo-shared). |
| slice-land (308 / 1,748) | **delegate** | host PR tools + `jig-check` CI | Landing is `git`/`gh`; the readiness check is `jig check --pr`. |
| pr-review (252 / 0) | **delegate** | native review agents | 132-06: Claude `/code-review`, Copilot `/review`, `codex review --base`; the agent still records `Jig-Review`. |
| arch-review (344 / 0) | **delegate** | native review agents (`/rubber-duck`) | Same 132-06 row; no evidence outcome of its own. |
| security-review (314 / 0) | **delegate** | native or installed security tools | The kernel keeps the secret scan; heuristic review adds no git-checkable evidence. |
| code-health (247 / 857) | **delegate** | the project's linters in its own CI | jig adds no evidence on top of ruff or eslint. |
| orient (352 / 0) | **drop** | `jig status`, `git log` | A briefing, not an outcome; `jig status` shows spec state. |
| analyze (402 / 0) | **drop** | `jig lint`, review | Fewer artifacts leave little to drift. |
| contracts (236 / 0) | **drop** | — | Nudge only; protects no named outcome. |
| explain (349 / 0) | **drop** | `index.md` | v3 vocabulary fits the 64-line index. |
| vision-elicitation (386 / 0) | **drop** | `spec` | Product framing is a conversation; no evidence outcome. |
| reframe (339 / 0) | **drop** | `decide` (supersede) | Rare; a superseding decision covers it. |

This narrows spec 132 §1, which planned the drop and delegate rows as prose-only add-on
skills. None of them protects a named outcome, so v3 core ships without them.

## Consequences

- v3 grows by two skills (`decide`, `adopt`, each ≤ 150 lines) and about 70 kernel
  lines (sum of the spec 133 slice caps). That stays under the 2K appetite.
- Already-merged work is caught in CI, not in-session. A local agent can still redo
  merged work and learn about it only at the PR. The `fix` skill gains one line: `git
  fetch` and start the fix branch from `origin/<default>`. The merge-base is then the
  tip, so teeth's existing `TEETH_VACUOUS` catches an already-fixed bug locally with no
  kernel change (`gitx.py:35` resolves any base to the merge-base).
- Known hole: once a feature branch is updated from the base (a merge or rebase), the
  tip equals the merge-base and the slice is already `done` there, so
  `SLICE_ALREADY_DONE` cannot fire and the duplicate feature passes. The bug side has no
  such hole: after the update the merge-base leg itself passes, giving `TEETH_VACUOUS`.
  Closing the feature hole would mean blocking every PR that names an already-done
  slice, which also blocks legitimate follow-ups; not done until a miss is seen.
  *Result note (spec 133 slice 06, no decision changed):* AC5 added a narrower own-flip
  rule, `log_flips` (`spec.py:46`, used at `check.py:129`), so `SLICE_ALREADY_DONE` now
  also fires when the PR itself flips a slice that is already `done` at the base tip
  after the branch is updated from the base. It does not block every PR that names a
  done slice. Its cost: a deliberate reopen-and-redo of a done slice
  (`done→ready→done` in `base..HEAD`) now blocks with no bypass (slice 06 deviation log
  item 4).
- v3 slices have three states (`draft`, `ready`, `done`; `spec.py:10`). v2's
  `DEFERRED`, `IN_PROGRESS` and review states have no v3 equivalent; `adopt`'s
  map-by-hand step decides where each one goes (jig's own corpus has `DEFERRED` and
  `IN_PROGRESS` slices).
- Spec and decision number collisions are caught at PR time, not when the number is
  chosen, and only reliably with "require branches to be up to date before merging"
  on (slice 10 tells the owner).
- No session git-freshness nudge: a stale base is found at merge time.
- Eleven v2 skills have no v3 core skill (five delegated, six dropped; slice-land and
  code-health also take their helper code with them). Users who relied on them add the skill back
  as an add-on, or use the native host feature named in the map.
- Copilot deny-reason delivery and the subagent-stop fix depend on a payload probe
  (spec 133 slice 02). If no subagent field exists, subagent stop blocks stay as noise.
  *Result note (spec 133 slice 02):* the probe found the subagent field (`agentId`/`parentAgentId` on `agentStop`), so slice 03 takes the signal branch.

## Assumptions

- The POC evidence generalizes to jig's own dogfooding. It was 12 scored runs on jig's
  own fixtures with one model (ADR-0075 risk 11). The POC did not exercise the dropped
  guards at all (one branch, one session), so the drops rest on design argument and
  owner acceptance, not on evidence of no value.
- The trailer contract is enough as an extension point. Untested (ADR-0075 risk 16):
  no added skill, host, runner or oracle was tried.
- Copilot exposes a separate `subagentStop` event with `agent_id`/`agent_type` fields,
  per the public Copilot hooks reference (docs.github.com, copilot hooks reference),
  which also says the built-in general-purpose agent emits no `subagentStop`, and
  registering it does not stop `agentStop` firing for subagents. Not checked against the
  CLI version the POC used; spec 133 slice 02 probes it.
  *Slice 02 note:* probed on CLI 1.0.125-0: `subagentStop` and `SubagentStop` both fire (including for `general-purpose`, contrary to the docs claim above), and `agentStop` still fires for subagents (before them); see §1 result note.
- Copilot accepts a Stop `timeoutSec` of 660. Unverified; slice 04 records it.
- A CI checkout with `fetch-depth: 0` has the base-branch tip for decision 4
  (`jig-check.yml`). The live CI run in slice 132-07 confirms the job runs at all.
- The ~70-line kernel estimate for spec 133 is the sum of the slice caps, a guess from
  the size of similar changes (slice 132-04: +85/−6).

## Open questions

1. Should any dropped prose skill come back as an add-on before v2 is removed?
   Trigger: a dogfood task where its absence costs a miss the rubric can see.

## Amendments

> Per [ADR-0010](adr-0010-amendment-scope-records-vs-live-prose.md): this ADR is a closed
> (Accepted) record, so later decisions are recorded here and the text above is not rewritten.

**2026-12-17 — the 2,000-line plugin cap is now 2,100** ([ADR-0077](adr-0077-raise-v3-plugin-line-cap.md),
the owner's decision). Only that number changes: the all-files measure, the per-skill cap
and the release plan's appetite and 3K hard stop stand.
