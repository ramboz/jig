---
status: ready
---

## Slice 151-01 — With a user present, the Stop hook blocks only on a committed secret

**Goal:** a user can talk, try work out, or leave it unreviewed, and the Stop hook says nothing.

**Acceptance Criteria:**

1. Without `PEGBOARD_UNATTENDED=1`, in a repo that adopted jig, the Stop hook prints nothing for work with no
   trailer, no review, a stale or failed review, no teeth, uncommitted code, or no base to compare with.
2. It runs no test command in that case.
3. A committed secret still blocks every stop, adopted repo or not, and is never released. The message is
   unchanged.
4. With `PEGBOARD_UNATTENDED=1`, the Stop hook decides as before, with one change: the first stop of a session is
   always checked, so unproven work from an earlier session blocks it. After that a turn that changed nothing is
   silent, and a compaction does not start a new session.
5. A quiet stop with a user present does not count as a check: an unattended run in the same worktree, on the same
   work, is still blocked, in a new session or not. One exception, as before: with no base to compare with (work
   committed straight on a default branch that has no remote), a new session sets its base at the current commit.
6. `jig check --turn` and `jig check --pr` give the same results, output and exit codes as before, with or
   without a user.
7. A hook error still lets the agent stop.
