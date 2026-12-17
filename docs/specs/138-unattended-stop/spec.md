---
status: DONE
release: jig-v3
---

# Spec 138: the Stop hook in an unattended run

> The number is provisional and local (branch off `v3-poc`). Renumber on landing if `138` is taken.
> Linked by hand to the [jig-v3 release plan](../../releases/jig-v3.md) (scope 6, beta
> reliability hardening from field use). Status stays `DRAFT` until done, for the same
> reason as spec 137: v2's board and v3's lint share only `draft` and `done`.

## Why

The owner is putting jig v3 in an "AI software factory" next to servo v1 (evaluation) and a
small dispatcher, hopper. hopper wakes on a host schedule, claims the next ready slice with a
branch push, runs `servo ready check` and launches the capped command servo prints. Nobody
watches that session. servo's `ready launch` marks it by setting `PEGBOARD_UNATTENDED=1`.

Two things in the Stop hook assume a person is there:

1. Its block and repeat-block messages tell the agent to ask the user before spending a new
   review. In an unattended run there is no one to ask, so the agent either waits on nobody
   or takes the line as a reason to stop without leaving its work in a reviewable state.
2. servo v1's own Stop hook fires on the same event. How the two compose (which reason the
   agent sees, and how jig's 3-block release meets servo's plateau and 20-turn cap) is
   written down nowhere.

A servo field finding (servo `docs/research/servo-v1-poc-plan.md`, entry of 2026-12-10) also
reported jig 3.0.0-beta.1's Stop hook blocking a servo coordinator session with `NO_SUBJECT`
over 61 commits. Slice 02 records what fixed it.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | In an unattended run, no Stop hook message asks for the user | `v3/plugin/jig/hook.py` |
| 02 | How jig's Stop hook composes with servo v1's; the `NO_SUBJECT` finding | `v3/README.md`, tests |

## Not in scope

- Claims, dispatch, scheduling. hopper owns them; ADR-0076 dropped claims from jig.
- Changing the hook's strength. It stays soft and fail-open; the required CI check
  (`jig check --pr`) stays the hard gate.
- Machine-readable `jig status` / `jig check` and a `release:` link: draft
  [spec 139](../139-factory-readouts/spec.md), outside this release's line budget.
- The static session context (`index.md`) and the skills. Skills ask the owner only while
  writing a spec or adopting jig, which a dispatcher does not run unattended.

## Assumptions

- `PEGBOARD_UNATTENDED` is a proposal the owner may rename. jig reads it in one constant.
  Only the value `1` turns the mode on; anything else, or unset, is today's behaviour.
- "Leave the work on the branch for review and stop" is what v3's rules imply with no one
  present: the hook is not permission to spend a new review (spec 135 follow-up, #284), and
  CI, not the session, decides whether the work lands.
