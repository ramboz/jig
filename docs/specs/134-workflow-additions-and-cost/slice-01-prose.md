---
status: DONE
---

## Slice 134-01 — Ticket keys, owner decisions, after-deploy slices

**Goal:** Three habits added to existing v3 prose, with no kernel change.

**Acceptance Criteria:**

1. `fix`: when the report has a tracker key (for example `SITES-1234`), that key is the bug
   id used in the trailers; otherwise a short slug, as today.
2. `index.md`: a question to the owner states the decision, two or three options and a
   recommendation, and can be answered in one line.
3. `spec`: behaviour that can only be seen after a deploy goes in its own last slice,
   which names who checks what and where, and stays `ready` until that check is done.
4. `jig check` accepts a tracker key as the bug id, and accepts an after-deploy slice
   flipped to `done` in a commit with no code change when it has its `Jig-Spec` and
   `Jig-Review` trailers. It still blocks that flip without them.
5. Each touched `SKILL.md` stays within 150 lines. No test pins the new wording.

**Check:** `python3 -m unittest discover -s v3/tests -q`
