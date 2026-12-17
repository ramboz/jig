---
status: DRAFT
---

# Spec 139: readouts for a dispatcher and a release link (proposed follow-on)

> **Proposed, not committed.** Drafted on a branch off `v3-poc` beside spec 138. It is
> outside the [jig-v3 release plan](../../releases/jig-v3.md) as committed: the plan's
> cutline does not name a dispatcher or a factory, and `v3/plugin` sits at its 2,000-line
> cap (`v3/tests/test_size.py`; the plan's appetite is "about 2K ... hard stop at 3K").
> Building it needs an owner decision on one of: add it to the plan's cutline and raise the
> size guard toward the 3K hard stop, or pay for it with cuts elsewhere in the plugin, or
> keep it out of 3.0. The number is provisional and local.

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

1. Which budget pays for it (see the note at the top)? Rough size: 01 about 20 lines,
   02 about 8, 03 about 8.
2. Should `status --json` include `done` slices by default (a dashboard wants them; a
   dispatcher filters)? The draft says yes, with every slice listed.
3. Is a `release:` slug that names no file an error (`LINT_RELEASE`) everywhere, or only
   when `docs/releases/` exists? The draft says: always an error once the field is set.
