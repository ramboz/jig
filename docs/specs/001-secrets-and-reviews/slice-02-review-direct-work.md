---
status: draft
---

# 001-02: Direct work gets a review

Waits for the owner's word on [0013](../../decisions/adr-0013-a-review-of-every-change-of-code.md). Whether agents keep to it has to be tried in real sessions, with and
without a richer review skill, on each host. That costs money, and the owner starts it. No test pins the words of the rules or a skill, so this slice gets its
evidence from those sessions and a reviewer. How it is then claimed is settled when 0013 is accepted.

## Acceptance Criteria

1. The text that a session starts with says that each change of code is reviewed before it is handed over, and one of documents only is not. With a `servo.json` this
   holds too for work that is no slice and no fix.
2. It names the order: an installed skill, the host's own review, a fresh agent.
3. It asks for a security review of changes to logins, rights, secrets or input from outside.
4. It says that the agent names who reviewed, or that nobody did.
5. Without a `servo.json`, `build` and `fix` find the reviewer in the same order. With one, they leave the review to servo as before.
