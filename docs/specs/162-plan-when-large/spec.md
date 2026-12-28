---
status: ready
---

# Spec 162: Requests are built directly, and only large work is planned

## Why

[ADR-0093](../../decisions/adr-0093-a-plan-when-asked-or-large.md) has the reasons. This spec carries it out. It also repairs two faults that the test showed:

- **The list of decisions sends the agent to files that don't exist.** It says `0014 The log is append-only`, and the file is `adr-0014-….md`. In 66 of 72 runs on one model the agent first asked for `docs/decisions/0014*`.
- **The agent doubts who is asking.** In 9 of 24 runs against a decision, on the same model, it spoke of "the owner" as of somebody else.

## Slices

| # | Slice | Depends on |
|---|---|---|
| 01 | [Fix: the list of decisions doesn't say what the files are called](slice-01-file-names.md) | — |
| 02 | [One page of rules, and a plan only for large work](slice-02-rules-page.md) | 01, ADR-0093 accepted |
| 03 | [Large work is planned, and a plan is always files](slice-03-plans-come.md) | 02 |
| 04 | [Fix: a long list of faults is often built at once](slice-04-lists-of-faults.md) | 03 |

01 stands without the decision. hopper can build it. 02 is a text that only a trial can prove, so a session with the owner builds it, as with [160-02](../160-lean-guide/slice-02-skills.md).

## When is work large?

It is better broken down: into parts that are each worth a build and a review of their own. The number of files doesn't decide it. Slice 03 makes this countable: three parts or more, each of which could be merged alone.

| Request | Large? |
|---|---|
| "Rename the field `fare` to `price` everywhere", 14 files | No: no part of it can be merged alone |
| "Add a `--json` option to `list`, and fix the typo in its help" | No: two small things aren't large |
| "Let several shops use this, each with its own prices, staff and reports" | Yes |
| "Plan a `--json` option for `list`" | A plan all the same: the person asked for one |
| "Build slice 004-01" | Planned already: the `build` skill |

## Where it ends

| What | What happens |
|---|---|
| A request that nobody can cut without asking, such as "make it faster" | Free: the agent asks, or takes the simplest reading and says so |
| Someone who works on the project but isn't its owner | jig can't tell. Whoever is there counts as the owner in the session, unless they say otherwise. The owner still decides by merging |
| A slice that goes against a decision | As today: the `build` skill stops, with nobody or somebody there |
| A direct request that needs a change in `acceptance/`, or in a file under `owner_files` in `servo.json` | The agent says which file and why, and asks. A change in `acceptance/` still comes only with a plan |
| Which branch, and whether to commit | Free for a direct request, as in the test: the host's own habits count. The skills say it for slices and fixes |
| Copilot CLI and Codex | They get the same text. The trial is on Claude Code only |

## The size of the plugin

[ADR-0092](../../decisions/adr-0092-size-of-the-lean-plugin.md) allows 850 lines. It has 790 now. Slice 01 may add 10 and slice 02 may add 15. The skills stay within 60 lines each and 200 together, which they have reached: what goes in there takes the place of something.

## Not in scope

- A review of direct work by servo. It would be a change to servo's rules, and the owner may want it once plans are rarer.
- The README, the vision and `docs/architecture.md`: the coordinator changes them after slice 02.

## What the owner decides

2026-12-27: "yes, accept ADR-0093 and build the file name fix." The first two points below are decided with that. The others came later the same day.

- **Point 1 of "What stays from today" in the plan.** It becomes: "Large work has a plan with numbered criteria before code, and so does whatever the owner asks to have planned. The owner approves it by merging it."
- **Point 5 there.** It becomes: "Someone other than the builder reviews planned work and fixes." The other way is a fresh reviewer for direct work too. It costs more, and what a review is worth on such work isn't known.
- **Point 3 there.** Decided on 2026-12-27: "yes, change point 3 and prepare the trial." It is now: "A conflict stops the work that goes against the decision, and proposes a replacement. Only the owner's yes lets it go on." For a slice, that is all of it.
- **The money for the trial in slice 02.** At most $80, for the smaller model only. The trial missed two of its ten bars, and the owner took the text all the same: see the [notes of the slice](slice-02-rules-page.md#notes). Slice 03 then ran on both: at most $100 and $90 on the larger one, $60 on the smaller.
