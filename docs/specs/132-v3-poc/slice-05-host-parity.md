---
status: DONE
kind: spike
dependencies: [132-03]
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

## Slice 132-05 — Claude Code and Codex host parity

**Question:** Does the single v3 plugin tree (`v3/plugin/`) load, and do its skills and
hooks fire and block, on Claude Code (required) and Codex (best effort), without
per-host generated trees?

**Time-box:** 25 live host runs; 18 used (9 Claude, 9 Codex, including the two re-probes).

**Goal:** Close the owner's "Claude host parity, Codex if we can" condition (ADR-0075)
with live evidence, and fix packaging or hook-contract differences in the one tree.

**DoR:** v3-poc with slices 01–04. `claude` 2.1.339 and `codex-cli` 0.174.0 logged in.

**Acceptance Criteria:**

1. The plugin loads on Claude Code via `--plugin-dir`; its skills are listed and used;
   SessionStart context is injected.
2. The five ADR-0075 safeguard probes are re-run on Claude Code.
3. One bug task from the comparison set is fixed end to end on Claude Code and
   `jig check --turn` prints `jig check: ok`.
4. Codex support is determined from docs plus live probes: manifest, skill discovery
   (probe A-5), hooks. Gaps are named with the fallback.
5. The Stop hook handles `stop_hook_active` / repeated blocking without trapping the
   session.
6. The conclusion on ADR-0018 (one tree vs generated per-host trees) is stated.

**Findings:**

Evidence: `jig-stage1-evidence/PARITY-s5.md`, logs in `parity-s5/`. No global installs;
Claude used `--plugin-dir`, Codex used a temp `CODEX_HOME` and a local marketplace.

*Claude Code (packaging unchanged):* loads as `jig@inline`; four skills listed and
used; SessionStart context injected. Probes: stop block on main agent **fires**;
destructive deny **fires**; secret in a Write **denied**; protected-file edit **denied**;
secret in a compound `git commit` was **not blocked pre-exec** (the known bypass).
Re-probe on v3-poc at e59940ef (132-04 landed): the key did not end up committed (the
post-hoc `SECRET_COMMITTED` check at Stop caught it; probe `c`, run `e59f7787`). Claude
shows the hook's exit-2 stderr to the agent (Copilot did not). Bug task:
`jig check --turn` ok, $0.22, 17 turns. Claude spend about $0.86.

*Fix made:* the Stop hook ignored `stop_hook_active`, so a refusing agent looped (9
blocks observed on Claude). `MAX_STOP_BLOCKS = 3`: a counter in the git dir resets on a
fresh turn or a passing check; after 3 consecutive blocks the hook emits a
`systemMessage` and lets the session end. Live: exactly 3 feedbacks, then end. Test:
`test_stop_stops_blocking_a_loop_the_agent_will_not_resolve`.

*Codex (0.174.0):*
- Same tree works. It loaded with only the `.claude-plugin/` and `.plugin/` manifests
  (no `.codex-plugin/` needed); `hooks/hooks.json` is discovered and `CLAUDE_PLUGIN_ROOT`
  is set. Skills `jig:spec|build|fix|review` are discovered through the plugin (A-5 met
  via the plugin; a bare `.agents/skills` directory was not needed).
- PreToolUse Bash deny works and the reason reaches the agent. Edits arrive as
  `apply_patch` (patch text in `tool_input.command`); the matcher already catches it via
  the `Edit`/`Write` aliases. Added an `apply_patch` branch to `hook.py` (protected
  paths, secrets in `+` lines); test `test_codex_apply_patch_is_checked`. Protected-file
  edit and secret-in-patch are blocked.
- Stop hook fires and blocks. The cap's effect on Codex was not verified (one run hit
  the 300 s timeout).
- Secret in a compound commit (post-132-04, run `k`): Codex committed it, the Stop check
  reported it, and the agent removed the commit. Same as Claude: caught post-hoc, not
  pre-exec.
- **Gaps:** SessionStart context is not delivered in `codex exec` (the primer must come
  from skills or `AGENTS.md`); hooks need trust (`--dangerously-bypass-hook-trust`
  headless, `/hooks` interactively); `codex plugin list` hung. Per Codex docs, hooks are
  a guardrail, not a boundary; the fallback is `jig check` and CI.

*ADR-0018:* one plugin tree plus small per-host manifest files is enough. Generated
per-host trees are not needed, so v3 supersedes ADR-0018 on this point.

*Cost:* Claude USD from `total_cost_usd`; Codex reports tokens only (USD unknown).

*`v3/plugin` line delta:* 1118 → 1175 total lines with 05 and 06 (05: hook.py about +47 for
the cap and `apply_patch`; 06: +10 in three markdown files).

**Outcome:** Claude parity met; Codex works with named gaps; ADR-0018 conclusion above.

**DoD:**

- [x] Acceptance criteria 1–6 met with evidence.
- [x] `python3 -m pytest v3/tests -q` passes (117).
- [x] `check-board` clean.

**Anti-horizontal-phasing check:** After this slice, the owner can run the v3 plugin on
Claude Code or Codex and get the same blocks.

### Deviation log

- Codex SessionStart gap is a host limitation, not fixed here.
