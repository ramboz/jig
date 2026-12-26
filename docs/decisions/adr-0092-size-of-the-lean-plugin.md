---
status: accepted
---

# ADR-0092: The lean plugin has at most 850 lines, all files counted

## Context

[ADR-0090](adr-0090-jig-guides-servo-judges.md) lowered the limit of [ADR-0081](adr-0081-raise-v3-plugin-line-cap-3000.md) from 3,000 lines to 700. With its manifests and hooks files, the lean plugin had 751
on 2026-12-26. Spec 161 adds at most 90. The limit keeps jig small enough to read, and it still does that at 850.

## Decision

The lean plugin has at most 850 lines. Every line of every file in its folder counts, also empty ones, manifests and hooks files. Links and Python's `__pycache__` don't. A skill has at most 60, and the
four together 200, as before.

## Options rejected

- **Keep 700 and count only code, skills and rules.** That is about 690 today, so the next fix would already need lines joined to fit. hopper went through that twice.
- **No limit.** jig 2 and the beta both grew past what one person could read.

## Replaces

Only the number 700 in ADR-0090. The rest of it stands and stays in force.
