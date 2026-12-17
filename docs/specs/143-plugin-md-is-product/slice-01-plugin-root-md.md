---
status: DRAFT
---

## Slice 143-01 — `.md` under a plugin root is product

**Goal:** a change to a plugin's skill, agent or command files needs a trailer and a review,
like any other product change.

**Acceptance Criteria:**

1. A folder that holds `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json` or
   `.plugin/plugin.json` at the base or at HEAD is a plugin root (the repo root included).
2. A changed `.md` under a plugin root is code for `jig check` and the Stop hook: alone, it
   blocks `NO_SUBJECT` without a trailer. Examples: `skills/x/SKILL.md`, `agents/r.md`,
   `commands/c.md`, `index.md`.
3. Still docs under a plugin root: `README*`, `CHANGELOG*`, `LICENSE*` at any depth, and
   anything under the root's `docs/`.
4. A PR that deletes the manifest in the same change still has its `.md` edits treated as
   product (roots are read at the base too).
5. In a repo with no plugin manifest, `.md` and `docs/**` are docs, as today.
6. A skill edit after a passing review makes the review stale (`REVIEW_STALE`), as a code
   edit does.
7. `v3/plugin` stays within its line cap (ADR-0077).
