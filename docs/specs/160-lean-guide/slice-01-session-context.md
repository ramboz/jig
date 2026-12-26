---
status: done
---

# 160-01: The session starts with the rules, the decisions and the open work

## Acceptance Criteria

1. In a project with `docs/decisions/` or `docs/specs/`, a new session gets the working rules, then one line for each decision whose
   status is `accepted`, in any letter case: `0014 The log is append-only`. It says once in which folder the files are.
2. A decision that is `superseded` or has another status is not listed. Proposed ones are counted and named in one line:
   `2 proposed, not in force: 0001, 0002`.
3. A decision file with no readable status is not dropped in silence: `status not readable: 0003, 0007`.
4. Slices that are `ready` are listed with id, title and path. `draft` and `done` ones are not.
5. On a branch whose last part is a slice id, such as `hopper/003-01` or `build/003-01`, that slice is named first as the current
   one, whatever its status. On `main`, or on a branch such as `hopper/999-01` that names no slice, there is no such line.
6. The text is the same after `startup`, `resume`, `clear` and `compact`, so a long session gets it back when its history is summarised.
7. The whole text is at most 9,000 characters. At 9,000 it is complete. When it would be 9,001, it lists only the first ten ready slices.
   If that is not enough, the oldest decisions are left out, and a line says how many, and where they are. The rules and the current slice are never cut.
8. With 300 decisions and 300 slices it takes under 2 seconds.
9. In a project with neither folder, or outside a git repo, it prints nothing and exits 0. On input it can't read, it exits 0 and
   says in one line that the decisions could not be loaded.
10. In a repo with `.jig/projects`, it shows the project around the session's folder, with ids as ADR-0088 has them (`one/007-02`).
11. Claude Code, Codex and Copilot CLI each get it in the form that jig v3 uses for them today.
12. The plugin `jig-lean` in `v3/lean/` has this as its only hook, and a session with it loads nothing of `v3/plugin/`. The files in
    `v3/plugin/` are unchanged.

## Notes

- The rules are the page that was tested (`bench/lean/arms/lean/RULES.md` in hopper). Changing them means testing them again (160-04).
- One change to that page. "Files in `acceptance/` are the owner's: never change them" was false for the `spec` skill, which writes
  them, so this follows it: "Only a plan does, with the `spec` skill." Outside the page, one line gives the `jig` command's path.
- The status is the frontmatter's. A file with none there, as in 22 of jig's older decisions, is read from its `## Status` section or `Status:` line.
  A word that is no known status, such as `acepted`, counts as not readable.
- A decision is any `.md` in `decisions/` with a number in its name, or with a status in its frontmatter. The list in jig's
  `lightweight-decisions.md` is not shown.
- From the top of a repo with several projects, all are shown, as `jig status` does. Decisions then carry the project's name too.
- When even no decision and ten slices are too long, such as with 1,600 proposed decisions, the end is cut and the text says so.
- Tried without a model call, with a local stand-in for GitHub: the plugin installs on Claude Code, Codex and Copilot CLI, and Claude Code
  runs the hook at the start of a session. Codex and Copilot CLI have not run the hook in a real session.
- Claude Code refuses a second marketplace named `jig-v3`, so whoever has that one at a tag uses the plugin's own:
  `claude plugin marketplace add https://raw.githubusercontent.com/ramboz/jig/v3-lean/v3/lean/.claude-plugin/marketplace.json`, then
  `claude plugin install jig-lean@jig-lean`. Others can use `ramboz/jig#v3-lean` and `jig-lean@jig-v3`.
- The Claude Code manifest has no version, so each commit on the branch counts as a new one.
- Reviewed by a fresh agent, which found that decisions named `ADR-0001-…` or `0001_…`, and accepted ones whose text mentions "superseded by", were
  left out in silence. Fixed with tests; jig's own names were never affected.
