---
status: draft
release: jig-v3
---

# Spec 158: run the whole suite once per slice

## Why

`build` step 2 runs the whole suite after every acceptance criterion. The reviewer then runs it again, and so does CI. A
slice with six criteria costs six full runs before anyone reviews it, plus one for each round of review fixes.

Anthropic's guide for [Opus 5.6](https://claude.dev/blog/getting-the-most-out-of-opus-5-6/) (read 2026-12-23) says that the
model already checks its own work more than Opus 5.5 did, and that those checks take time. Its example rules run the tests
of the changed code once and the whole suite once at the end, with more checking for risky changes such as a migration.

The proof does not come from the repeated runs. It comes from seeing each test fail first, from breaking the new code on
purpose, from `jig teeth`, and from a review by someone else. All of those stay.

Read on `v3-poc` at 19ae5b8. The time this saves has not been measured.

## Slices

| # | Slice | Depends on |
|---|---|---|
| 01 | [`build` runs the whole suite once](slice-01-build-skill.md) | — |
| 02 | [Before and after, on the same work](slice-02-compare.md) | 01 |

## Not in scope

- `fix`. It already runs the suite once per fix, and `jig teeth` runs only the one test.
- The reviewer's own run. It is the independent check on what the builder says.
- What `jig check`, the Stop hook or CI run.
- Choosing the affected tests by tool. The agent picks them; ADR-0068 rules out an adapter for each runner.

## Limits

- **The plugin is at 2,992 of its 3,000 lines** (`v3/tests/test_size.py`). This spec changes lines rather than adding them.
  Spec 159, drafted at the same time, needs some of the same room.
- A later criterion can break an earlier one, and the agent finds out at the end of the slice instead of right away.
- A Claude worker that servo launched may run only the exact commands in `.servo/launch.json`. If that lists only the whole
  suite, such a worker cannot run less. The owner has to list the narrower commands there.

## Decisions

The owner answered on 2026-12-23:

1. **Built after `v3.0.0-rc.1`.** Spec 137 keeps new v3 features out of the release cycle, and this changes a core skill in
   the middle of the cycle that is testing it. The spec stays `draft` until then.
2. **Slice 02 may spend at most $20.** The owner was not sure of the figure, so confirm it with the plan that AC 1 asks for.
