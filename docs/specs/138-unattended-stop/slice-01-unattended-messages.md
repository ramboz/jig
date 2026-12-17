---
status: DRAFT
---

## Slice 138-01 — In an unattended run, no Stop hook message asks for the user

**Goal:** an agent that hopper launched, with no one watching, is never told by a jig hook to
ask the user. It is told to leave its work on the branch for review and stop.

**Acceptance Criteria:**

1. The variable's name, `PEGBOARD_UNATTENDED`, appears once in `v3/plugin` as a constant;
   every unattended check reads that constant.
2. With `PEGBOARD_UNATTENDED=1`, no message the Stop hook emits (the first block, the
   repeat-block `systemMessage`, the release after 3 blocks, a committed secret) contains
   "ask the user" or "ask the owner" in any case.
3. With `PEGBOARD_UNATTENDED=1`, the first block and the repeat-block message say not to
   launch a new review, to commit what is there, leave it on this branch for review, and stop.
4. With `PEGBOARD_UNATTENDED=1`, the pre-tool-use deny for a destructive command does not
   tell the agent to ask the owner; it says to leave it for the owner.
5. Unset, empty, `0` or any value other than `1`: every message is unchanged, word for word.
6. The decisions do not change in either mode: the same events block, release or pass, a
   committed secret is never released, and a hook error still lets the agent stop.
7. `v3/plugin` stays within its 2,000-line cap (`v3/tests/test_size.py`).

**Check:** `python3 -m unittest discover -s v3/tests -q`
