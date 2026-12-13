---
status: DRAFT
---

## Slice 137-03 — jig's sessions on v3; the cycle starts

**Goal:** a session in this repo runs v3's hooks and skills only, its agents are told to
use them, and the release cycle starts with its review rules already fixed.

`.claude/settings.json` registers 19 hook commands from 16 v2 scripts under
`hooks/scripts/` (among them the git-freshness nudge, the entry gate, the spec gate and
the claim check), plus an inline one that exports `CLAUDE_PLUGIN_ROOT` to every Bash
call. `.claude/skills/` links all 20 v2 skills, whichever plugin is installed. Left on,
they would compete with v3's `fix` on natural prompts, and the git-freshness nudge, one
of the protections v3 dropped, would keep firing, so the cycle could not see its
absence.

**Acceptance Criteria:**

1. A session in this repo loads no v2 hook, skill or agent from the repo's own config:
   `.claude/settings.json` registers no v2 hook (none under `hooks/scripts/`, and not
   the inline `CLAUDE_PLUGIN_ROOT` export), and `.claude/` exposes no v2 skill or agent.
2. `CLAUDE.md` and `AGENTS.md` route new specs, bugs, reviews and decisions to v3's
   `spec`, `build`, `fix`, `review` and `decide` skills. Neither tells an agent to run
   v2's `workflow.py`, `bug.py`, `review.py`, `adr.py`, `land.py` or `memory.py` for new
   work.
3. Before this slice merges, slice 04's file states the review rubric (with ADR-0076 §5's
   test-breadth item) and the rule that picks the v2-era baseline. Neither changes after
   the cycle starts.
4. Each open PR to `main` that predates this spec (today 99, 230 and 256) is merged,
   closed or reworked by the owner before `jig-check` becomes required.
5. The release plan records the date and the merge commit that start the cycle.
6. The owner has set the repo settings `adopt` names: `jig-check` required, code-owner
   review, branches up to date before merging, and the squash default message on
   `COMMIT_MESSAGES`.

**Check:** `python3 -m unittest discover -s v3/tests -q`; ACs 4 and 6 are owner checks on
GitHub.
