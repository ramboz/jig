---
status: proposed
---

# ADR-0020: The plugin has at most 1,020 lines, all files counted

## Context

The plugin has exactly the 1,000 lines that [0015](adr-0015-the-plugin-has-at-most-1000-lines.md) allows. Plan 004 adds 8 to the skill `decide`, and the draft plan 003 needs a few for `spec` and `build`.
The owner, 2026-12-29: "fine to extend the limit". The number is a proposal.

## Decision

The plugin has at most 1,020 lines. Every line of every file in its folder counts, also empty ones, manifests and hooks files. Links and Python's `__pycache__` don't.
A skill has at most 60, and the four together 220.

This is enough for both plans, with 12 lines for 003, and small enough that the next addition has to be weighed again.

## Options rejected

- **1,008 lines.** Plan 003 would need the next decision at once.
- **Cut 8 lines elsewhere.** Nobody has found 8 that aren't needed. Leaving out the section Consequences saves 3.
- **No limit.** Two earlier versions grew past what one person could read.

## Consequences

`docs/conventions.md` and the owner's test in `acceptance/test_001_01.py` name the new number.

## Replaces

ADR-0015: only its 1,000 lines go, as they have no room for the two plans. How lines are counted and the limits for the skills stay, and are repeated above.
