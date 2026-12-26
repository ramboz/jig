---
status: draft
---

## Slice 137-06 — Docs describe v3

**Goal:** once v2 is gone, the live docs say what is true. Lands with slice 05 in one PR.

**Acceptance Criteria:**

1. `README.md`, `CLAUDE.md`, `AGENTS.md`, `CONTRIBUTING.md`, `docs/workflow.md`,
   `docs/architecture.md`, `docs/roadmap.md` and `docs/product-vision.md` describe v3.
   `v3/README.md` is merged into them or updated for the renamed plugin, including what
   the tags up to beta.8 install on Claude Code.
2. `git grep -nE '(workflow|bug|review|adr|land|memory)\.py'` over those files and the
   plugin directory finds nothing. Records stay as history and are not searched: specs,
   ADRs, bug records, research notes, `docs/memory/` and `CHANGELOG.md`.
3. `CLAUDE.md`'s hot cache indexes the terms in the plugin's `index.md`. A v2-only term
   moves to the glossary or is dropped.
4. `docs/conventions.md` describes v3 if the owner approves the change, quoted in the PR.
   Without that approval it stays as it is, and the PR lists what in it is out of date.
5. Each open entry in `docs/refinement-todo.md` and `docs/inbox.md` that names a v2
   helper or v2 skill is closed or re-pointed, citing this spec.

**Check:** `jig lint` and the `git grep` in AC 2.

> Parked on 2026-12-26, was `ready`: the [lean plan](../../lean/plan.md) comes first. Look at it again after step 7.
