---
status: DRAFT
---

## Slice 146-03 — `--pr` proves every `Jig-Bug` commit in the range

**Goal:** a PR that carries two fixes has both proven, not only the newest.

**Acceptance Criteria (draft):**

1. `jig check --pr` runs `teeth` once for each first-parent commit in the range that carries
   `Jig-Bug`, with that commit's own `Jig-Teeth` command.
2. A `Jig-Bug` commit without its own `Jig-Teeth` blocks `TEETH_MISSING`, and the message names
   the bug id.
3. The review check covers every bug id in the range (today it covers only the newest).
4. A range with one bug behaves as today.
5. Open question for the owner: should `--turn` also prove every bug, or keep only the newest
   (one bug per turn is the common case, and each proof costs two test runs)?
