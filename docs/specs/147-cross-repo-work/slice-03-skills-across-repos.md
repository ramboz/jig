---
status: draft
dependencies: ["147-02"]
---

## Slice 147-03 — Skills: one review across repos; bugs in the workspace

**Goal:** an agent working a slice with `repos:` gets one review over all its repos and
records it where each repo's check can read it.

**Acceptance Criteria:**

1. The `review` skill says: for a slice with `repos:`, give one fresh reviewer the diff of
   every target repo (and the workspace's), and record its verdict in each repo as that repo's
   own `Jig-Review`, naming that repo's tree, with the same reviewer and `covers:`.
2. The `build` skill says: commit the code in each target repo with `Jig-Spec: <id>`, set
   `JIG_WORKSPACE` there, merge the code repos first and the workspace flip last; in the
   workspace, the flip commit's `Jig-Review` names the flip commit's own tree (amend only the
   message).
3. The `fix` skill says: the bug note lives in the workspace; `Jig-Bug`, `Jig-Teeth` and
   `Jig-Review` go on the fix commit in the code repo; a bug whose only test needs two repos is
   proven in the consumer repo with the provider pinned, or escalated to the owner.
4. Checked by review (the release plan refuses tests that pin SKILL.md wording). Each skill
   stays within the 150-line skill cap, and `v3/tests/test_size.py` stays green.
