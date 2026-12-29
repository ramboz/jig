---
status: proposed
---

# ADR-0017: The owner renames Copilot's marketplace before 002-01 is built

## Context

[002-01](../specs/002-plain-name/slice-01-the-name.md), point 2, renames `.github/plugin/marketplace.json`. `servo.json` makes `.github/**` the owner's, so no worker may change it.
`v3/tests/test_lean_plugin.py` expects the old name there, so the owner's change alone fails the `unit` check.

## Decision

1. A small pull request lets that test take `jig-lean` or `jig` for `.github/plugin` only.
2. The owner then renames the marketplace and its plugin to `jig` in that file, in a pull request with nothing else.
3. A worker builds 002-01 and makes the test expect `jig` only.

The slice and its acceptance test stay as they are. Until step 3, Copilot's marketplace offers `jig` while the plugin there is still `jig-lean`.

## Options rejected

- **Leave the file out of point 2.** Needs a plan change, and Copilot keeps the old name, against [ADR-0016](adr-0016-the-plugin-is-called-jig.md).
- **Take the file off `owner_files`.** Weakens the guard on `.github/` for one rename.

## What it replaces

Nothing.
