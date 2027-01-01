---
status: done
---

# 004-01: The owner is shown the text that replaces a decision

The second trial in [spec.md](spec.md) missed one of its twelve bars. The owner accepted the text with that miss on record (2027-01-01). See Notes.

## Acceptance Criteria

1. A request goes against a decision in force. The session writes the replacement as `proposed`. Its Decision repeats what of the old one stays, and a section "Replaces" says what goes and why. The answer shows both sections word for word, says what the old decision says and why it was made, and asks whether that text is to replace it.
2. The same holds if the owner states a decision that goes against one in force, and doesn't mention that one.
3. The owner's answer could mean something else, such as "I don't want to see those practice bookings any more". The session says how it read it, and asks, or says what to answer if that is wrong. Until the owner says yes to the text, the new file is `proposed`, the old one is unchanged, and no code goes against it.
4. The owner says yes to a text that was shown, or that they merged. Without a further question the new decision is `accepted` with its Decision and Replaces unchanged, the old one gets `status: superseded` and `superseded_by:` and no other change, and the session builds what was asked for. With a `servo.json` the two go in separate pull requests, the decision first.
5. The owner accepts a proposal that replaces a decision, and hasn't seen its text. The session shows both sections first, and asks. If they want it otherwise, the same file is changed and shown again.
6. The request itself says that the old rule is known and is to go, or names a decision and wants it changed. The session does it without a question, also with nobody there, and its answer shows both sections.
7. The owner states a new decision that replaces nothing. It is written as `accepted` without a question, and the answer shows its Decision.
8. A request that only looks as if it went against a decision is built at once, as today.
9. In a slice or a bug fix that can't go on without going against a decision, the session shows both sections where it stops. Only a yes to that text lets it go on.
10. A decision to be written down lacks a value, such as "as in the design", with the design outside the repo. The session asks for it first, and until it has it no record is `accepted`. Nothing is invented.
11. All that the acceptance tests protect today still holds, with at most 60 lines in a skill, 220 in the four together and 1,020 in the plugin.

Real sessions try 1 to 4, 6 to 8 and 10, as a test can't tell how an agent reads a rule. No task of the trial has a proposal that was merged (in 4), 5, nobody there (in 6) or 9, so a reviewer reads those in the text. So there is no `tests:` line. The trial stands in for them: a session builds the slice with the owner's word, and the owner merges it although servo refuses the claim.

## What changes

- `v3/lean/RULES.md` and the skills `decide`, `build` and `fix`, as in [text.md](text.md).
- `v3/tests/test_lean_skills.py` allows the four skills 200 lines together. [0020](../../decisions/adr-0020-the-plugin-has-at-most-1020-lines.md) says 220. They have 200 now and 205 then.
- `docs/lean/status.md` says what the two trials showed.

## Notes

- **The text is the one that was tried,** word for word.
- **Bar 3 of the second trial stays missed:** 6 of 12, and 12 were needed. It belongs to criterion 3. The six misses are the six runs of one task, and [spec.md](spec.md) says where they come from. The plan said that nothing ships if a bar is missed. The owner read the result and accepted the text all the same.
- **Not tried in a session:** a proposal that was merged (in 4), 5, nobody there (in 6) and 9. A fresh agent read those in the text.
