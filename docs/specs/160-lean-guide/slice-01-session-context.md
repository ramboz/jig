---
status: draft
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
12. All this holds in a project with a `servo.json` at its root, servo's new config. There the old Stop and PreToolUse hooks also do
    nothing. A project without that file gets exactly what jig gives it today, until 160-04.

## Notes

- The rules are the page that was tested (`bench/lean/arms/lean/RULES.md` in hopper). Changing them means testing them again (160-04).
- Criterion 12 is only for the pilot, where the old and the new gate would otherwise ask for different things. 160-04 removes it.
