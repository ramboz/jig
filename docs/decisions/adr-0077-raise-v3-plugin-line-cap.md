---
status: Accepted
dependencies: [ADR-0076]
last_verified: 2026-12-17
---

# ADR-0077: raise the v3 plugin's line cap from 2,000 to 2,100

## Status

Accepted (2026-12-17) by the owner's decision, "Raise jig line limit", relayed from the
factory coordination session. Frame critique by a fresh reviewer subagent (2026-12-17): revise. It asked for each
slice's line cost (hopper needs only 139-01), a code-only measure as an option, and the size of
the prose trims. Added the costs to Context, Option D, and the trim size to Option C; the scope
stays all of spec 139, as the owner approved.

## Context

[ADR-0076](adr-0076-v3-architecture.md) measures the [release plan](../releases/jig-v3.md)'s
appetite ("about 2K non-test lines ... hard stop at 3K") as every file under `v3/plugin`.
Slice [133-01](../specs/133-v3-build-out/slice-01-size-guard.md) turned that into a test,
`v3/tests/test_size.py`, that fails above 2,000 lines, "stricter than its 3K hard stop on
purpose; raising it needs an ADR-0076 amendment".

After spec 138 the plugin was at 2,000 of 2,000. hopper, the owner's dispatcher, needs a
stable machine-readable view of slice state ([spec 139](../specs/139-factory-readouts/spec.md):
`jig status --json`, plus `jig check --json` and a `release:` link). Built, spec 139 adds 26
lines (2,026 in all): 139-01 `status --json` about 17, which is hopper's need; 139-02
`check --json` about 3; 139-03 the `release:` lint 6, which is not for hopper. 139-01 alone
already exceeds the zero headroom, so any of them needs a raise, and 2,100 is the smallest
round hundred whether or not 139-03 comes along.

## Options considered

### Option A: raise the cap to the smallest round hundred that fits spec 139 (chosen)

2,100, for all of spec 139 (the owner approved it whole). It stays far under the 3K hard stop and keeps the guard tight: the next addition
still has to argue for its lines. The owner chose it.

### Option B: keep 2,000 and have consumers read slice files themselves

hopper would parse `docs/specs/*/slice-*.md` frontmatter and commit trailers on its own.
Rejected: it duplicates jig's reading of state (and of trailer evidence) in each consumer,
and the two drift.

### Option C: keep 2,000 and trim elsewhere in the plugin

Rejected: spec 138 already compacted code to fit. About 26 lines could come out of skill
prose (skills are 62-127 lines), but that prose is what agents follow; cutting it to make
room for a readout is a worse trade than a 100-line raise, and the owner chose the raise.

### Option D: count only code, not skill prose and manifests

Would fit spec 139 under a "2,000" number. Rejected: it changes what ADR-0076 measures,
a larger decision than the one asked, and it would hide the growth of skill prose, which is
the context cost the appetite exists to limit.

## Decision

We will set `TOTAL_LIMIT` in `v3/tests/test_size.py` to 2,100. The measure (every regular
file under `v3/plugin`, `__pycache__` excluded) and the 150-line per-skill cap do not change.
The release plan's appetite and 3K hard stop do not change.

## Consequences

- Spec 139 ships. Its JSON readouts are a contract (`version` field, documented in
  `v3/README.md`).
- The headroom is small on purpose: 66 lines after spec 139 (2,034 lines). A later raise needs its own decision.
- ADR-0076's "2,000" figure, slice 133-01's AC 1 and spec 133's Definition of Done are
  superseded on this one number by this ADR, which stands alone: those records are not
  edited and carry no amendment pointing here (owner's decision, 2026-12-17).

## Assumptions

- The release plan's appetite is still "about 2K", with 3K as the hard stop.
- hopper is a real consumer of `jig status --json` (hopper slice 001-01 depends on it).
