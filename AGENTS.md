# jig — AI-Native Dev Scaffold

> The Codex skill pack that scaffolds AI-native development practices.
> We dogfood the workflow we build.

## Hot Cache

Always-loaded primer, kept lean per [spec 055/057](docs/specs/055-context-cost-discipline/spec.md) (orchestrator context × turns is the cost). This is an **index**: each **bold term** is a one-line claim + link; full definitions live in [docs/memory/glossary.md](docs/memory/glossary.md) + the lexicon.

### Project codenames / active work
- **jig** = this skill pack repo (the plugin itself).
- **Branch routing** — `main` is v2's released line: 1.x and the 2.0 multi-host work both shipped here (latest v2 tag `v2.18.1`). The legacy `v2` branch is closed — don't route work to it. New work goes to `v3-poc`, jig's integration branch for v3, and `main` takes only v2 bug fixes until 3.0, when v3 replaces v2 on `main` ([ADR-0086](docs/decisions/adr-0086-v3-replaces-v2-on-main-at-3-0.md)). See [docs/roadmap.md](docs/roadmap.md).
- **Active specs:** `python3 v3/plugin/bin/jig status` is the live source (v2-era, as of the frozen board: none in-flight; 088 `/jig:orient` skill shipped + closed; 091 bug-fix repository-closure shipped + closed). **Bug-fix repository closure** — [ADR-0037](docs/decisions/adr-0037-bug-fix-repository-closure-evidence.md) (Accepted) / [spec 091](docs/specs/091-bug-fix-repository-closure/spec.md) — two marker-keyed closure gates on the bug lifecycle; `JIG_BUG_CLOSURE_GATE=0`. Per-slice invariants live in the frozen v2 status-board Notes column. **Long-horizon-autonomy bridge (oh-my-cli follow-on):** spec 106 — autonomy governance plane & identity separation ([ADR-0051](docs/decisions/adr-0051-autonomy-governance-plane.md), Accepted) is **built**; spec 105 — durable failure-quarantine jig-half ([ADR-0050](docs/decisions/adr-0050-durable-failure-quarantine.md), Proposed) is still **recorded, not built**. servo halves live in `ramboz/servo` (servo specs 023/024/025, ADR-0029/0030) — not yet built. See [docs/specs/README.md](docs/specs/README.md). Deferred → [docs/refinement-todo.md](docs/refinement-todo.md).

### Key terms (one-line index — full defs in the glossary)
- **Configurable docs root** — [ADR-0033](docs/decisions/adr-0033-configurable-docs-root.md) / [spec 084](docs/specs/084-configurable-docs-root/spec.md) — `layout.docs_root` in scaffold.json (default `docs`); `.` = track-local adoption inside a larger repo; discovery sentinel-anchored; subtree push-mode refused. Read via `_common/project_layout.py`.
- **Subagent permission** — In this jig project, the user explicitly permits Codex to use subagents when they materially help implementation, review, reconciliation, or coordination work.
- **Lifecycle-family spine** — [ADR-0023](docs/decisions/adr-0023-lifecycle-family-spine.md) — spec-workflow / bug-fix / refactor share one C1–C7 gated-evidence spine; extract to `_common/lifecycle.py` only at the *third* `transition`. **PARKED — don't re-propose** the servo pluggable-oracle boundary ([ADR-0022](docs/decisions/adr-0022-pluggable-oracle-boundary.md) C5) without a real eval case / servo spec 006 / a built consumer.
- **Closed-spec drift** — [ADR-0010](docs/decisions/adr-0010-amendment-scope-records-vs-live-prose.md) (supersedes [ADR-0008](docs/decisions/adr-0008-closed-spec-drift-policy.md)) — closed records get `## Amendments`; live prose corrected inline; new ADR for decision changes. **Amending a record needs explicit owner approval** ([spec 102](docs/specs/102-amendment-authorization-guardrail/spec.md), issue #125): surface a canon-artifact conflict and stop; approving a behaviour ≠ authority to rewrite the record; read the whole criteria block before asserting a contradiction.
- **Spec-gate model** — [ADR-0011](docs/decisions/adr-0011-spec-gate-model.md) — `jig-spec-gate.sh` is a *deliberateness* gate on `conventions.md`, not human-only enforcement; real control is out-of-band.
- **Security floor** — [ADR-0013](docs/decisions/adr-0013-security-floor-policy.md) / [spec 052](docs/specs/052-security-scaffold/spec.md) — 5-part scaffolded floor; defense-in-depth, not a firewall.
- **Review-evidence gate** — [ADR-0014](docs/decisions/adr-0014-review-evidence-model.md) (spec 045) — `transition` gates REVIEWED/RECONCILED/DONE on recorded verdict artifacts; bypass `JIG_REVIEW_EVIDENCE_GATE=0`. Sibling **Lifecycle entry gate** — [ADR-0044](docs/decisions/adr-0044-lifecycle-entry-gate.md) / [spec 098](docs/specs/098-lifecycle-entry-gate/spec.md) — fail-open `PostToolUse` nudge on an out-of-lifecycle source edit (no live claim held by this checkout); reads `.jig/spec-ref` (slice + 098-04 `bug=NNN` arms) w/ a `.gitignore`/named-artifact boundary; `JIG_ENTRY_GATE=0`. Sibling **Session git-freshness** — [ADR-0048](docs/decisions/adr-0048-session-git-freshness-fetch-and-nudge.md) / [spec 103](docs/specs/103-session-git-freshness/spec.md) — fail-open `SessionStart` time-zero nudge: fetches (timeout-guarded, best-effort) the integration base, warns when `HEAD` is behind before a stale premise forms; smart-target resolution (non-own `@{upstream}` else `origin/main`→`origin/master`; own-remote guard = base drift, not own-branch advancement); `JIG_GIT_FRESHNESS=0`.
- **Worktree-aware reservation** — [ADR-0015](docs/decisions/adr-0015-worktree-aware-reservation.md) / [spec 051](docs/specs/051-worktree-aware-reservation/spec.md) — `new` routes on branch; off-main reserves via an ephemeral detached worktree at origin/main.
- **Context-cost discipline** — [spec 055](docs/specs/055-context-cost-discipline/spec.md) — cost ≈ orchestrator context × turns; delegate reads, keep the primer lean.
- **Thin-orchestrator** — [spec 057](docs/specs/057-thin-orchestrator/spec.md) — turn count + peak context are the top cost knobs.
- **Token-usage tracking** — [spec 056](docs/specs/056-token-usage-tracking/spec.md) — `usage.py report <spec>` per-spec token/$ totals; price via ccusage, never hand-rolled.
- **Slice-claim on working states** — [spec 049](docs/specs/049-slice-claim-on-in-progress/spec.md) / [ADR-0045](docs/decisions/adr-0045-slice-claim-covers-active-lifecycle.md) — `transition` stamps `claimed_by:` on WORKING states, releases on the pickup queue + terminal; blank ≠ free.
- **Solo→team re-detection** — [spec 050](docs/specs/050-solo-team-redetection/spec.md) — re-evaluates the team signal; nudges to bootstrap `people.md`.
- **Vocabulary barrier / lexicon** — [spec 065](docs/specs/065-lower-vocabulary-barrier/spec.md) / [ADR-0021](docs/decisions/adr-0021-lexicon-home-and-overlay.md) — on-demand jargon via `/jig:explain` + lexicon, off the hot path.
- **Status board** — [docs/specs/README.md](docs/specs/README.md), v2's board, frozen in slice 137-02; `python3 v3/plugin/bin/jig status` replaces it.
- **Use-case progress** — [ADR-0064](docs/decisions/adr-0064-use-case-progress-rollup-in-jig.md) / spec 116 — read-only `workflow.py progress [--summary]`, the one bounded exception to the PM out-of-scope line — a progress view, not a drift detector; *don't grow it here*.
- **SPIDR**, **Vertical slice**, **Dumb zone**, **Reconciliation**, **Reframe** (`/jig:reframe` — [ADR-0024](docs/decisions/adr-0024-reference-reframe.md)), **Tier 0/1/2**, **Hot Cache**, **Research note** (`docs/research/R-NNN`, [ADR-0054](docs/decisions/adr-0054-research-notes-artifact-convention.md)) — see [glossary](docs/memory/glossary.md).

## Key documents

| Document | When to read |
|---|---|
| [docs/product-vision.md](docs/product-vision.md) | What jig is; before any positioning discussion |
| [docs/workflow.md](docs/workflow.md) | v2's workflow, the product until 3.0 (jig's own work follows `v3/plugin/index.md`) |
| [docs/architecture.md](docs/architecture.md) | Plugin internals / module boundaries |
| [docs/conventions.md](docs/conventions.md) | Before authoring any skill / hook / agent |
| [docs/decisions/](docs/decisions/) | ADR index |
| [docs/specs/README.md](docs/specs/README.md) | v2's spec board, frozen (`jig status` is live) |
| [docs/bugs/README.md](docs/bugs/README.md) | v2's bug board, frozen (v3 records bugs as `Jig-Bug:` trailers) |
| [docs/roadmap.md](docs/roadmap.md) | Milestone / branch overlay |
| [docs/refinement-todo.md](docs/refinement-todo.md) | Deferred decisions |
| [docs/memory/glossary.md](docs/memory/glossary.md) | Domain terms (the on-demand home for the index above) |
| [docs/memory/learnings.md](docs/memory/learnings.md) | Dead ends and gotchas |
| [docs/inbox.md](docs/inbox.md) | Parked ideas |

## Skills in this repo

jig's own work runs on v3 (spec 137, slice 03): use the skills in `v3/plugin/skills/`. A new feature goes to `spec`, a `ready` slice to `build`, a reported bug to `fix`, a finished slice or fix to `review` (a fresh reviewer records the verdict), and a settled design choice to `decide`; `adopt` sets a repo up. The session-start hook loads v3's rules (`v3/plugin/index.md`) with the exact `jig` command path, and `python3 v3/plugin/bin/jig status` lists open slices. v2's skills under `skills/` are the product this repo ships until 3.0 (slice 137-05), not its process: do not run v2's `workflow.py`, `bug.py`, `review.py`, `adr.py`, `land.py` or `memory.py` for new work. v2's spec, bug and ADR indexes are frozen (slice 137-02).

Host packaging details live in [docs/architecture.md](docs/architecture.md); Codex plugin packaging is built by `scripts/build_codex_plugin.py`, with `--install-codex-agents` for the explicit custom-agent TOML install step.

## Session workflow

1. Run `python3 v3/plugin/bin/jig status` and check open PRs. Route a reported defect to `fix`, a new feature to `spec`, and a `ready` slice to `build`.
2. Build test-first, then get a fresh `review` and record its `Jig-Review:` trailer, as `v3/plugin/index.md` says. `jig check --turn` must print ok before the work is called done.
3. Record a settled decision with `decide`; note a deviation in the slice file.

## Constraints for agents working on this repo

- Do not modify [docs/conventions.md](docs/conventions.md) without explicit human approval.
- Reviewer subagent is read-only (Read / Glob / Grep) — it cannot write to memory.
- [templates/AGENTS.md.template](templates/AGENTS.md.template) is the scaffold source — not this file.
- v2's product hooks (not this repo's own, which `.claude/settings.json` runs from `v3/plugin/bin/jig`) use host-rendered paths (`${CLAUDE_PLUGIN_ROOT}/hooks/scripts/...` in Claude plugin mode, `${CODEX_PROJECT_DIR:-$PWD}/.codex/hooks/scripts/...` in Codex scaffold mode); never rely on bare hook names. All hooks use Python 3 for JSON (never jq).
- ADRs → `docs/decisions/adr-NNNN-<slug>.md` (ADR-0004); slices → `docs/specs/NNN-<slug>/slice-NN-<short>.md` (spec 018, sibling files; `spec.md` is the overview).
- When a slice closes a spec, **compress** its Active-specs entry (spec 025-01); load-bearing per-slice invariants stay in the slice file, not AGENTS.md.
