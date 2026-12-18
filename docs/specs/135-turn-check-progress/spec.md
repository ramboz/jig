---
status: DONE
release: jig-v3
---

# Spec 135: `jig check` says what it is doing

> The number is provisional and local (branch off `v3-poc`). Renumber on landing if `135` is taken.

## Why

The v3 release plan's beta-hardening scope lists slow, opaque turn checks as a field
finding. Beta.6 cached the secret scan, so a repeated check of the same commits no longer
re-reads history. The other half is still open: `jig check --turn` prints nothing until it
ends. A bug fix's check runs the fix's test twice (on the base and on HEAD), and each run
may take minutes, so a person or agent waiting on it cannot tell a slow test from a hang.
In session, the Stop hook runs the same check behind the host's generic spinner.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | Progress lines for `jig check` and `jig teeth`, and a status message on the Stop hook | `v3/plugin/jig/`, `v3/plugin/hooks/hooks.json` |

## Not in scope

- Making the checks themselves faster, such as reusing a passed teeth run. That changes what
  a check proves, so it needs its own spec.
- Progress from inside the Stop hook. Hook output is the host's channel to the agent; the
  hook stays silent apart from its decision.
- Copilot's hook config, which documents no status-message field.

## Assumptions

- Claude Code and Codex show a hook's `statusMessage` while it runs. jig v2 ships the field
  in its Codex hooks; a host that ignores it loses nothing.
