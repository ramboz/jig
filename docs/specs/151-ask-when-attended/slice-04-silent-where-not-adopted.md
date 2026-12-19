---
status: ready
---

## Slice 151-04 — A repo that has not adopted jig hears nothing from it

**Goal:** installing the plugin does not put jig's rules, or its question, on a user's other projects.

The owner, 2026-12-19: "this is a jig only hook. if the project doesn't adopt jig, we should not bother the user
with it". Adopted means what the Stop hook already goes by: the `jig-check.yml` workflow, `git config
jig.enforce true`, or work that carries a `Jig-Bug` or `Jig-Spec` trailer.

**Acceptance Criteria:**

1. With a user present, in a repo that has not adopted jig, the session context holds none of jig's rules: no teeth,
   review, trailer or check to do, and no question to ask.
2. It tells the agent not to bring jig up or use its skills, unless the user asks for jig.
3. If the user does ask, it gives the path of the full instructions and the jig command, and names the `adopt` skill.
4. It still says what the hooks refuse: secrets, destructive commands and the owner's rules file.
5. With any one of the three signs of adoption, the session context is the full one.
6. With no user present, the session context is the full one, as before.
7. The base is still pinned at session start, and the hooks' decisions do not change.
