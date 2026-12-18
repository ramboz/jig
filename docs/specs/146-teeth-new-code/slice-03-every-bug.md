---
status: DONE
---

## Slice 146-03 — `--pr` proves every `Jig-Bug` commit in the range

**Goal:** a PR that carries two fixes has both proven, not only the newest.

**Acceptance Criteria:**

1. `jig check --pr` runs `teeth` once for each first-parent commit in the range that carries
   `Jig-Bug`, with that commit's own `Jig-Teeth` command.
2. A `Jig-Bug` commit without its own `Jig-Teeth` blocks `TEETH_MISSING`, and the message names
   the bug id.
3. The review check covers every bug id in the range (today it covers only the newest).
4. A range with one bug behaves as today.
5. `jig check --turn` (and so the Stop hook) proves only the newest `Jig-Bug`: one bug per turn
   is the common case, and each proof costs two test runs. (Was an open question; the owner
   confirmed this on 2026-12-18.)

## Amendments

> Per [ADR-0010](../../decisions/adr-0010-amendment-scope-records-vs-live-prose.md): the original record above is preserved; dated entries below record later corrections.

- 2026-12-18 (owner-approved, PR #303): a `Jig-Bug` commit that carries no `Jig-Teeth` of its
  own, only repeats ids that one older commit in the range carries together with its own
  `Jig-Teeth`, and whose own diff changes no code except routine version bumps or changelogs
  (spec 142), is not proven again (a release or review commit, as
  c71ea36). This narrows AC 1 and AC 2 for such a repeat: it runs no `teeth` and needs no
  `Jig-Teeth`. Every other `Jig-Bug` commit still does. AC 5: when the newest `Jig-Bug` commit is
  such a repeat, `--turn` proves the newest one that is not.
