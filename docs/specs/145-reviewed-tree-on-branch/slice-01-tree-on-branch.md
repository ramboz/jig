---
status: READY
---

## Slice 145-01 — A review counts only if its tree is on the branch

**Goal:** `jig check` gives the same answer locally and from a fresh clone, and says what to do
when a review names a tree no commit keeps.

**Acceptance Criteria:**

1. When the `Jig-Review` tree is neither HEAD's tree nor the tree of a first-parent commit in
   base..HEAD, `jig check` blocks `REVIEW_STALE` even if the tree object exists locally, and
   the message says no commit on the branch has that tree and to commit the status flip on top
   instead of amending the reviewed commit.
2. A review followed by a status flip committed on top passes, as today.
3. Amending only the message (the tree is kept) passes, as today.
4. The `build` skill tells the agent to commit the `done` flip on top of the reviewed commit, not
   to amend it (checked by review: the release plan refuses tests that pin SKILL.md wording).
