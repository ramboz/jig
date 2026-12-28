---
status: accepted
---

# ADR-0005: jig runs on Python 3.9, with the standard library only

## Context

jig is a plugin, not a Python package. It runs on whatever `python3` its user has, and on a Mac without a newer one that is 3.9. It once broke there unnoticed, because
only newer versions were tested.

## Decision

- Everything in the plugin runs on Python 3.9, and tests on GitHub run on it.
- Newer type hints such as `X | None` are fine with `from __future__ import annotations`. Newer functions and syntax, such as `match` or `zip(strict=True)`, are not.
- No packages beside the standard library.

## Options rejected

- **Ask for 3.10 or later.** Everyone on such a Mac would get an error until they install another Python.
- **A package for what 3.9 lacks.** It has to be installed first, and it is one more thing that can be tampered with.

## When to look again

When the Python that comes with macOS is 3.10 or later, and few people still have the old one.
