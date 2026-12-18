---
status: DONE
release: jig-v3
---

# Spec 139: readouts for a dispatcher and a release link

> **Approved by the owner on 2026-12-17** ("Raise jig line limit"), which also made it
> `ready`. The plugin line cap moves from 2,000 to 2,100 for it
> ([ADR-0077](../../decisions/adr-0077-raise-v3-plugin-line-cap.md)). Drafted on a branch off
> `v3-poc` beside spec 138, and linked to the [jig-v3 release plan](../../releases/jig-v3.md)
> (scope 6). The number is provisional and local.

## Why

hopper, the owner's planned dispatcher, picks the next `ready` slice, claims it with a branch
push and launches it through servo. A reporting dashboard reads the same state. Today both
would have to scrape `jig status`, whose text is written for people and may change.

Separately, v3's specs 132-137 link to `docs/releases/jig-v3.md` by hand. shaper writes
release plans to `docs/releases/<slug>.md`; nothing checks that a spec's link resolves.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | `jig status --json`: one stable, documented object per slice | `v3/plugin/jig/status.py`, `cli.py`, `v3/README.md` |
| 02 | `jig check --json`: the result and block code as one object | `v3/plugin/jig/cli.py` |
| 03 | `release: <slug>` frontmatter that `jig lint` resolves | `v3/plugin/jig/spec.py` |

## Not in scope

- Picking or claiming the next slice. hopper does that; ADR-0076 keeps claims out of jig.
- Any change to the text output of `jig status` or `jig check`.
- A stored status file or board. The JSON is computed on each call, like the text.

## Open questions for the owner

1. Budget: settled by ADR-0077 (about 26 lines in all).
2. Should `status --json` include `done` slices by default (a dashboard wants them; a
   dispatcher filters)? The draft says yes, with every slice listed.
3. Is a `release:` slug that names no file an error (`LINT_RELEASE`) everywhere, or only
   when `docs/releases/` exists? The draft says: always an error once the field is set.

## Deviation log

- 139-03 AC 3: the shared frontmatter reader lowercases values, so `release: Jig-V3` reads
  `jig-v3` and lints clean. Path safety is unaffected; lint and `status --json` agree.
- 139-03 AC 5: tested as "no `LINT_RELEASE` on specs 132-139" (`test_readouts.OwnSpecsLink`).
  Whole-tree `jig lint docs/specs` fails on pre-existing v2 statuses, and spec 139 read
  `IN_PROGRESS` (v2's board rollup) while it was being built. Spec 139 also got
  `release: jig-v3`, beyond the AC's 132-138.
- 139-01: `review` reports any verdict other than `pass` as `"fail"` in JSON (as `jig check`
  treats it); text output keeps the verdict as written.
- Review nits left open: the README-fields test is weak; `release` in JSON is the raw value
  until lint passes (a consumer should not join it into a path unchecked); with no resolvable
  base, `status` falls back to the root commit where `check` says `NO_BASE`; "number order" is
  a string sort (3-digit spec numbers).
