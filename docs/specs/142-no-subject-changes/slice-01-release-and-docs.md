---
status: READY
---

## Slice 142-01 — Release-only and docs-only changes need no trailer

**Goal:** a release-please PR, or a docs or ADR change, passes `jig check` with no
`Jig-Spec` or `Jig-Bug` trailer, while any product change still needs one.

**Acceptance Criteria:**

1. A branch whose only changes are top-level `version` lines in `.claude-plugin/plugin.json`
   and `pyproject.toml`, `"<path>": "<version>"` lines in `.github/.release-please-manifest.json`,
   and `CHANGELOG.md` passes `jig check --pr` and `jig check --turn` with no trailer
   (hopper PR #1's shape).
2. The same holds for each known version file alone: `package.json`,
   `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.plugin/plugin.json`,
   `pyproject.toml` (`[project]` or `[tool.poetry]` version), `Cargo.toml` (`[package]` version).
3. Still `NO_SUBJECT`: a version file where any other line changes (a dependency, a name, a
   script), a version file added or deleted, a version line set to something that is not a
   version string, a lockfile, any other path changed alongside an exempt one, and a
   `chore:` commit over product code. Added after review (see the spec's deviation log): a
   binary file, a non-document `CHANGELOG*` (`CHANGELOG.py`, a `CHANGELOG.yml` workflow), a
   `CHANGELOG` submodule, and product code renamed to a changelog.
4. A docs-only change (`docs/**`, `*.md`) and an ADR-only change (`docs/decisions/*.md`)
   pass with no trailer, as today; a test pins it.
5. A slice flipped to `done` still needs its `Jig-Spec` trailer and review; a committed
   secret still blocks.
6. The Stop hook follows the same rule (it calls the same check).
7. `v3/plugin` stays within its line cap (ADR-0077).
