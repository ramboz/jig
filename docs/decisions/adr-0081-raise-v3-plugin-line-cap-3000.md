---
status: Accepted
dependencies: [ADR-0078]
last_verified: 2026-12-18
---

# ADR-0081: raise the v3 plugin's line cap from 2,200 to 3,000

## Status

Accepted (2026-12-18) by the owner's decision, "raise the cap to 3k", given in the session that
prepared PR 292. Not frame-critiqued: the owner set the figure.

## Context

[ADR-0078](adr-0078-raise-v3-plugin-line-cap-2200.md) set `TOTAL_LIMIT` in
`v3/tests/test_size.py` to 2,200. Spec 146 and the fixes in PRs 299 to 301 then filled it, so the
trivial-change label ([ADR-0079](adr-0079-trivial-changes-carry-a-label.md)) no longer fits.

## Options considered

### Option A: raise the cap to 3,000 (chosen)

Ends the run of small raises. 3,000 is also the hard stop named in ADR-0078, so the test now
guards that stop and no longer warns before it.

### Option B: raise it just enough for this change

Keeps the pressure on size, but the next change would need another decision.

### Option C: trim elsewhere in the plugin

Cuts unrelated code, much of it security-relevant parsing, to make room for this change.

## Decision

We will set `TOTAL_LIMIT` in `v3/tests/test_size.py` to 3,000. The measure, the 150-line
per-skill cap and the 3K hard stop do not change. Earlier ADRs are not edited.

## Consequences

- There is room for the label and for later work without a decision each time.
- Growth between 2,200 and 3,000 lines is no longer flagged by a test. Reviews have to watch it.
- A further raise would move the hard stop itself, which is a bigger decision than this one.

## Assumptions

- 3K is still the release plan's hard stop for the v3 plugin.
