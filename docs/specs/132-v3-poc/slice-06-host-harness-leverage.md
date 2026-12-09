---
status: DONE
kind: spike
dependencies: [132-05]
last_verified:
claimed_by:
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on
     first use and link the term to docs/memory/glossary.md (or jig's lexicon).
     See docs/workflow.md "Self-defining vocabulary". -->

<!-- jig grounding (spec 064-02 / ADR-0020): ground factual claims about
     runnable surfaces by probe first (run it / read source) or a citation,
     else mark them as assumptions in the spec's `## Assumptions` section —
     never assert an unverified claim as fact. -->

## Slice 132-06 — Host-harness leverage

**Question:** Which native host features can v3 delegate to so the tree gets smaller
without losing a deterministic safeguard?

**Time-box:** 15 live runs; 5 used (all Claude).

**Goal:** A keep/delegate/skip table per feature per host, with sources and probe
results, and the small adoptions that pass.

**DoR:** 132-05 done.

**Acceptance Criteria:**

1. Each candidate has a decision per host with a citation or probe result.
2. Only verified, safe features are adopted; no gate relies on a model.
3. The `v3/plugin` line delta is reported.

**Findings:**

Sources: Claude docs (code.claude.com: plan mode, `/goal`, permissions, hooks), Copilot
CLI docs, Codex docs (learn.chatgpt.com/docs/hooks). Probes ran on Claude (evidence in
`parity-s6/`); Copilot and Codex cells are doc-only.

| Feature | Claude | Copilot | Codex | Decision |
|---|---|---|---|---|
| Plan mode as spec plan and approval | Probe: in plan mode `jig:spec` ran and wrote only a plan, nothing in the repo. Approval can't be shown headless. | Docs: `/plan`, a "safety net". | Docs: `/plan`; headless undocumented. | **Delegate** (one skill line; approval is a human act, not a gate). |
| Long loops | Probe: `/goal` ran headless with the jig condition; fix done, trailers present, `jig check --turn` ok, 16 turns, $0.31; the Stop hook blocked mid-run (no trailer yet) and the run recovered. | `/goal` = autopilot; the agent decides. | `/goal` documented; evaluator undocumented. | **Delegate the condition** (index snippet); **keep** the Stop hook as floor. |
| Side rail | n/a | Copilot App canvas only. | n/a | **Delegate**: host-conditional hint in `review`. |
| Native review agents | `/code-review` forked subagent. | `/review`, `/rubber-duck`. | `codex review --base`. | **Delegate** the reviewer; the agent still records `Jig-Review`. Not live-probed on Copilot/Codex. |
| Native permission rules vs the destructive-command hook | Probe: a native deny rule on `rm` blocked plain, `&&` and `bash -c` forms. Plugin-shipped deny is unverified. | `--deny-tool` flag; plugin config undocumented. | `.rules` files; plugin-shipped undocumented. | **Keep** the hook (only cross-host mechanism); suggest native deny as an owner-level extra. |
| Native todos vs `tasks.md` | Task tools. | Todos. | Plan list. | **Skip**: no gain for the v3 tree. |
| Native memory | Auto-memory. | Memory. | `/memories`. | **Skip**: not deterministic, not repo-shared. |
| Checkpoints / rewind | `/rewind`. | `/rewind`, `/undo`. | n/a | **Skip**: user tool. |
| Statusline with active slice | `statusLine` setting; plugin-shipped undocumented. | `/statusline`. | n/a | **Skip**: owner-level setting. |
| Prompt/agent hook types | Model-judged. | n/a | n/a | **Never a gate**; not adopted. |

Adopted: `spec` skill plan-mode step, `review` skill native-reviewer and side-rail hint,
`index.md` long-loop condition. `v3/plugin` delta for 06: +10 lines in three markdown
files (with 05: 1118 → 1175). No safeguard removed.

**Outcome:** Delegation limited to judgment-layer features; deterministic hooks kept. Slice 06 replaced no safeguard, and the `v3/plugin` tree grew by 10 lines (it did not shrink).

**DoD:**

- [x] Table complete; claimed adoptions probed on Claude.
- [x] Tests and `check-board` clean.

**Anti-horizontal-phasing check:** After this slice, the owner can run a v3 `/goal` loop
with a ready-made condition.

### Deviation log

- Copilot and Codex cells are doc-based, not live-probed.
