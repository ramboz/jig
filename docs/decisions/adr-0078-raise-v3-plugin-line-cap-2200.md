---
status: Accepted
dependencies: [ADR-0077]
last_verified: 2026-12-18
---

# ADR-0078: raise the v3 plugin's line cap from 2,100 to 2,200

## Status

Accepted (2026-12-18) by the owner's decision, "Raise cap to 2,200 (Recommended)", relayed from
the factory coordination session. Not frame-critiqued: the owner chose between options already
laid out to them, and ADR-0077's critique covered the same question (raise, trim, or measure
differently) a day earlier.

## Context

[ADR-0077](adr-0077-raise-v3-plugin-line-cap.md) set `TOTAL_LIMIT` in `v3/tests/test_size.py`
to 2,100 for spec 139. Specs 142-01 (release-only changes) and 144 (work that landed through a
squash) then took `v3/plugin` to exactly 2,100, with code compacted to fit. Spec 143 (a plugin's
`.md` files are product), approved the same day, needs room to land.

## Options considered

### Option A: raise the cap to 2,200 (chosen)

The next round hundred. The release plan's appetite ("about 2K") and its 3K hard stop do not
change; 2,200 stays far under the stop. The owner chose it.

### Option B: keep 2,100 and trim to make room for spec 143

Rejected: specs 138, 142 and 144 already compacted code to fit, and further cuts would land in
security-relevant parsing or in skill prose agents follow.

### Option C: defer spec 143

Rejected: it closes a review gap (skill and agent edits pass with no trailer or review), and
the owner approved it.

## Decision

We will set `TOTAL_LIMIT` in `v3/tests/test_size.py` to 2,200. The measure (every regular file
under `v3/plugin`, `__pycache__` excluded), the 150-line per-skill cap, the release plan's
appetite and its 3K hard stop do not change. This ADR stands alone: ADR-0076, ADR-0077 and the
closed slices and specs that name earlier figures are not edited.

## Consequences

- Spec 143 can land. The headroom after it is small on purpose; a later raise needs its own
  decision.
- Each raise is a recorded decision, so the plugin's growth stays visible against the appetite.

## Assumptions

- The release plan's appetite is still "about 2K", with 3K as the hard stop.
