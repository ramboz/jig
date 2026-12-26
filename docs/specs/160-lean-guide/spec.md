---
status: ready
---

# Spec 160: jig as a small guide

## Why

A comparison on 2026-12-25 found that a page of rules, a list of the decisions in force and one skill did as well as jig v3
with servo v1, for less money and time, and was better at one thing: it stopped when a slice went against a decision
([ADR-0090](../../decisions/adr-0090-jig-guides-servo-judges.md) has the numbers and the limits of that evidence). This spec
makes jig that small guide. servo spec 055, on servo's `v1-lean` branch, builds the gate that takes over jig's checks.

## What jig is after this

- One hook. It loads the rules, the decisions in force, the slices ready to build and the slice of the current branch.
- Four skills: `spec`, `build`, `fix` and `decide`.
- `jig status` and `jig lint`.

## The contract with servo

They share files, not code. A slice names its acceptance tests in its frontmatter:

```
---
status: ready
tests: acceptance/test_004_01.py
---
```

`tests:` takes one file, or a list as `repos:` does: `[acceptance/test_a.py, acceptance/test_b.py]`. Statuses stay `draft`,
`ready` and `done`. `done` is set in the pull request that builds the slice, so the merge makes it true.

## Slices

| # | Slice | Depends on |
|---|---|---|
| 01 | [The session starts with the rules, the decisions and the open work](slice-01-session-context.md) | — |
| 02 | [Four short skills](slice-02-skills.md) | 01 |
| 03 | [`status` and `lint` know the acceptance tests](slice-03-status-and-lint.md) | — |
| 04 | [The gate leaves jig, and the result still holds](slice-04-remove-the-gate.md) | 01, 02, 03, servo 055-05 |
| 05 | [A plan says where a slice ends](slice-05-where-it-ends.md) | 02 |

## Where it is built

On `v3-lean`, cut from `v3-poc` at 9fc34ed. No tag, no release, and `v3-poc`, `v3-beta` and `main` don't change.

The guide is a new plugin, `jig-lean`, in `v3/lean/`, beside today's in `v3/plugin/`. Today's is at its limit of 3,000 lines and
stays as it is, checks and skills included, until slice 04 puts the new one in its place. Commits go straight to the branch. The
order of work across the four repos is in [the plan](../../lean/plan.md). A project uses one plugin or the other, never both.

## Not in scope

- The `adopt` skill and the upgrade from jig 2.x or the v3 beta: after the demo, step 7 of the plan. From slice 04 until then, this branch has no `adopt`.
- jig's v2 code on this branch (spec 137, slice 05).
- `v3/tools/cost.py`. gauge fetches it at a pinned commit; it goes when gauge no longer does.
- Work across several repos (spec 147, ADR-0080): parked.
- Marking old decisions of jig and servo as no longer in force. The list is only as good as their statuses, so that comes with
  the upgrade of each repo.

## What happens to open specs

With this spec approved, these no longer have anything to build, and the owner closes them: 137 slice 04 (the cycle
review), 140 slices 02 and 03 (the check's release channel), 158 (the suite once) and 159 (disputed blockers; servo 055-04
takes its rule over). 137 slices 05 to 08 stay until then. Slice 05, removing v2, was to start on 137 slice 04's outcome;
it then starts on the owner's word after 160-04. 157 slice 04 (the owner's check of subfolders) stays.

## Risks

- **Only `build` has been tried.** The other three skills are tested in slice 02.
- **The host cuts text at the start of a session at 10,000 characters** and shows only the first 2,000 of it
  ([Claude Code's hooks page](https://code.claude.com/docs/en/hooks), read 2026-12-25). Today's list would take about 7,100 in jig and
  7,200 in servo with file paths, about 3,100 and 3,400 without. Slice 01 sets a limit below the host's.
- **Decisions still marked proposed are not in force.** hopper's ADR-0001 and ADR-0002 are, although hopper is built on them.

## What the owner decided

2026-12-25: ADR-0090 and slices 01 to 03 are approved. Slice 04 waits until the owner has tried the demo. Merging a plan is its approval: the
plan's pull request sets its slices to `ready`, and that counts once the owner merges it. This changes how a slice
becomes `ready`, not who decides.

2026-12-26: "I'd also spend some time working on the gaps you identified so we improve the demo overall". The coordinator marked slice 05 `ready` under that line.
