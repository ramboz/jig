---
status: proposed
---

# ADR-0092: The lean plugin has at most 850 lines, all files counted

## Context

[ADR-0090](adr-0090-jig-guides-servo-judges.md) lowered the limit of [ADR-0081](adr-0081-raise-v3-plugin-line-cap-3000.md) from 3,000 lines to 700. No test holds it for `v3/lean/`. Counted as `v3/tests/test_size.py` counts the beta, with
manifests and hooks files, the lean plugin had 751 lines on 2026-12-26. Spec 161 adds about 35. The limit is there to keep jig small enough to read, and it still does that at 850.

## Decision

The lean plugin has at most 850 lines, counted over all its files as `test_size.py` counts them, and a test holds it there from slice 160-04 on. A skill has at most 60, and the four together 200, as before.

## Options rejected

- **Keep 700 and count only code, skills and rules.** That is about 690 today, so the next fix would already need lines joined to fit. hopper went through that twice.
- **No limit.** jig 2 and the beta both grew past what one person could read.

## Replaces

Only the number 700 in ADR-0090. The rest of it stands.
