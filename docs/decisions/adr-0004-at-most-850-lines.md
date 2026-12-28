---
status: superseded
superseded_by: ADR-0015
---

# ADR-0004: The plugin has at most 850 lines, all files counted

## Context

A limit keeps jig small enough to read. An earlier one of 700 lines was already passed by 51 when the plugin's manifests and hooks files were counted too.

## Decision

The plugin has at most 850 lines. Every line of every file in its folder counts, also empty ones, manifests and hooks files. Links and Python's `__pycache__` don't.
A skill has at most 60, and the four together 200.

## Options rejected

- **Keep 700 and count only code, skills and rules.** The next fix would already need lines joined to fit. hopper went through that twice.
- **No limit.** Two earlier versions grew past what one person could read.
