---
status: draft
---

# 001-02: Direct work gets a review

The owner accepted [0013](../../decisions/adr-0013-a-review-of-every-change-of-code.md) on 2026-12-28. This stays a draft for two reasons:

- Whether agents keep to it has to be tried in real sessions, with and without a richer review skill, on each host. That costs money, and the owner starts it.
- servo takes a slice as done only with acceptance tests, and no test here pins the words of the rules or a skill. What stands in for them is settled since 2026-12-29: the trial does. A session
  builds the slice with the owner's word, and the owner merges it although servo refuses the claim.

## Acceptance Criteria

1. The text that a session starts with says that each change of code is reviewed before it is handed over, and one of documents only is not. With a `servo.json` this
   holds too for work that is no slice and no fix.
2. It names the order: an installed skill, the host's own review, a fresh agent.
3. It asks for a security review of changes to logins, rights, secrets or input from outside.
4. It says that the agent names who reviewed, or that nobody did. It calls the two "code review" and "security review".
5. Without a `servo.json`, `build` and `fix` find the reviewer in the same order. With one, they leave the review to servo as before.
