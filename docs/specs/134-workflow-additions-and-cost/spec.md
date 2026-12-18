---
status: DONE
release: jig-v3
---

# Spec 134: small workflow additions and a cost report

> The number is provisional and local (branch off `v3-poc`). Renumber on landing if `134` is taken.

## Why

A colleague's delivery harness showed a few habits that v3 lacks and can have
almost for free: one ticket key that ties the work together, a fixed shape for asking the
owner a decision, a separate step for what can only be checked after deploy, and a list
that puts nearly finished work first.

The owner also needs to know what the work costs: by project, by kind of task, and by
ticket, spec or bug. Counting only commits that carry a jig trailer reached 27 of 400
sessions. Each host already records what its calls cost, so the report starts there and
uses trailers as one signal among several. Kinds of work are named where something names
them (a tag the agent runs, the subagent's type, the skill) and guessed only otherwise.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | Ticket keys, owner decisions, after-deploy slices | `fix`, `spec` and `index.md` prose |
| 02 | `jig status` shows open work, closest to done first | `v3/plugin/jig/status.py` |
| 03 | Cost report from Copilot's prices | `v3/tools/cost.py`, outside the plugin |
| 04 | Task from tags and host records before guessing | `jig tag`, five skills, `index.md`, `cost.py` |
| 05 | Claude Code and Codex, in their own units | `cost.py` |

## Not in scope

- Recording usage. The host owns that (spec 132 §1); the report only reads it.
- Budgets or cost limits (servo owns those), and dashboards.
- A price table of our own. Each host's figure is used as it records it; only Claude
  Code's per-session total is split over calls, at prices fitted to its own records.
- Work limits, claims, or syncing with a ticket tracker.

## Assumptions

- No host's log is a documented interface. If a shape changes, the report must say it
  found nothing rather than print a wrong number.
- Which ticket a call belongs to is inferred unless a commit trailer says so. The report
  prints how much rests on each kind of evidence.
