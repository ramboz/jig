---
status: superseded
superseded_by: ADR-0020
---

# ADR-0015: The plugin has at most 1,000 lines, all files counted

## Context

The plugin has 808 lines, and the scan for secrets (ADR-0014) takes about 110. The four skills are at their common limit of 200. The owner, 2026-12-28: "let's do 1k",
and "we can be a bit flexible here if needed" about the skills.

## Decision

The plugin has at most 1,000 lines. Every line of every file in its folder counts, also empty ones, manifests and hooks files. Links and Python's `__pycache__` don't.
A skill has at most 60, and the four together 220.

## Options rejected

- **950 lines.** The scan would fit, but the next fix might not.
- **No limit.** Two earlier versions grew past what one person could read.

## Replaces

ADR-0004, whose 850 lines have no room for the scan.
