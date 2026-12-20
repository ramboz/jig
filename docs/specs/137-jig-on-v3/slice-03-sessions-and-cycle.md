---
status: ready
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

> **ACs 1 to 3 built on `v3-poc` (2026-12-20), ahead of slice 01, the owner's choice.**
> `.claude/` now registers v3's three hooks against `v3/plugin/bin/jig` and links v3's six skills;
> v2's hooks, skill links and agents are gone, and the installed `jig` and `jig-v3` plugins are
> off for this project so no hook runs twice. `CLAUDE.md` and `AGENTS.md` route new work to v3's
> skills. Slice 04's file has the rubric and baseline rule, for the owner to approve before merge.
> The owner approved the rubric and baseline rule as written (2026-12-20, #337).
>
> **Re-planned on 2026-12-20 (ADR-0086).** The cycle runs on `v3-poc`, not `main`. It starts
> at `v3-poc`'s tip when the owner arms its protection (slice 01 AC 2), which AC 4 records.
> The old ACs 4 and 6 moved: the pre-spec PRs to `main` to slice 07, the branch settings to
> slice 01. The slice stays `ready` until AC 4 is recorded.

### Deviation log

- Built before slice 01; under ADR-0086 the cycle's start is read as above.
- `.claude/` turns off the installed `jig-v3` plugin as well as v2's `jig`, as v2's adapter did:
  sessions run the branch's own v3 code. A developer can turn it back on in
  `.claude/settings.local.json`.
- The primers' v2-era Key-terms index stays (it names v2 features, not this repo's process);
  slice 06 rewrites the docs. Its pointers to `/jig:explain` are gone, since no v2 skill loads here;
  the glossary still holds the definitions.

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
4. The release plan records the date and the `v3-poc` commit that start the cycle: its tip
   when the owner has armed slice 01 AC 2's protection, with this slice merged.

**Check:** `python3 -m unittest discover -s v3/tests -q`; AC 4 is an owner check on
GitHub.
