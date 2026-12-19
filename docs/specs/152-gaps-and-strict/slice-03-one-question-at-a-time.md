---
status: ready
---

## Slice 152-03 — The agent asks one thing at a time

**Goal:** when a turn ends by asking the user something, jig adds nothing to it.

The owner, 2026-12-19: when the session ends on a question, "the user is supposed to make a choice and input the
next step. re-routing to review breaks the thought process and regular flow."

**Acceptance Criteria:**

1. The session context says: if the turn ends on another question or a choice for the user, ask only that, and
   hold missing tests and reviews back until that work is otherwise finished.
2. With a user present, the Stop hook prints nothing on such a turn, with unreviewed work committed.
3. The Stop hook does not read the agent's message to decide. A committed secret still blocks, and an unattended
   run stays strict.
