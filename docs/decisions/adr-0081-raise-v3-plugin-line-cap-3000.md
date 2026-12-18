---
status: Accepted
dependencies: [ADR-0078]
last_verified: 2026-12-18
---

# ADR-0081: raise the v3 plugin's line cap from 2,200 to 3,000

## Status

Accepted (2026-12-18) by the owner's instruction in the cross-repo design session: "Raise the
cap to 3K, then build spec 146 and 147". Not frame-critiqued: the owner chose the figure
directly. The number is provisional and local (ADR-0079 is used on another branch, ADR-0080 is
spec 147's Proposed design record).

## Context

[ADR-0078](adr-0078-raise-v3-plugin-line-cap-2200.md) set `TOTAL_LIMIT` in
`v3/tests/test_size.py` to 2,200. `v3/plugin` is at 2,135 lines on `v3-poc` (b6c3971). Spec 146
(proving a fix to branch-new code) and spec 147 (cross-repo work, about 35 plugin lines,
[R-003](../research/R-003-cross-repo-proof.md)) are both to be built, in parallel; together
they do not fit in the 65 lines left.

## Options considered

### Option A: raise the cap to 3,000 (chosen)

The owner's figure. It equals the release plan's hard stop ("hard stop at 3K"), so the size
test now guards the hard stop itself rather than a step below it.

### Option B: another round hundred (2,300 or 2,400)

Rejected by the owner's choice; it would likely need a further raise within days, as
ADR-0077 and ADR-0078 did.

### Option C: build one spec at a time, or move spec 147's lookup outside the plugin

Rejected: the owner wants both specs built in parallel, and moving the lookup out (R-003 option
2E) makes code repos vendor `v3/tools` as well as the plugin.

## Decision

We will set `TOTAL_LIMIT` in `v3/tests/test_size.py` to 3,000. The measure (every regular file
under `v3/plugin`, `__pycache__` excluded) and the 150-line per-skill cap do not change.
ADR-0076, ADR-0077, ADR-0078 and closed specs that name earlier figures are not edited.

## Consequences

- Specs 146 and 147 can be built side by side without trimming.
- The cap now sits at the release plan's hard stop. The "about 2K" appetite is no longer
  enforced by a test; it stays a judgement for reviews (the leanness lens, ADR-0055). Going past
  3,000 means changing the release plan, not just this test.

## Assumptions

- The release plan's hard stop stays at 3K.
