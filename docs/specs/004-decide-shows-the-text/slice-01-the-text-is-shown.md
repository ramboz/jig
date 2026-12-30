---
status: draft
---

# 004-01: The text is shown, and a record holds its values and reasons

Not to be built before the trial in [spec.md](spec.md) has held and the owner has accepted [0020](../../decisions/adr-0020-the-plugin-has-at-most-1020-lines.md).

## Acceptance Criteria

1. A request goes against a decision in force. The session shows the new Decision and Replaces word for word, beside the old Decision and its reason, and asks which holds. The owner answers with two possible meanings, such as "everything has to be responsive, so it can't stay like this".
   After that answer it says how it read it, and asks again. Until the owner says yes to that text, the new file is `proposed`, the old one is unchanged, and no code goes against it.
2. The owner says yes to a text that was shown, or has merged it and accepts it, and it has what 5 to 7 ask for. Without a further question the new decision is `accepted` with that text unchanged, and the old one gets `status: superseded` and `superseded_by:` and no other change.
3. The request itself says that the old rule is known and is to go. The session does it without a question, also with nobody there, and its answer shows the text.
4. The owner states a new decision that replaces nothing. It is written as `accepted` without a question, and the answer shows its text.
5. A record holds the values, or names the file in the repo that holds them. For "as in the design", with the design outside the repo and no values given, the session asks for them. With nobody to ask, the record says that they are missing, and is `proposed`.
6. A record says why the chosen option won, and names the standard or source if there is one. If no reason is known, it says that. Nothing is invented.
7. A record that replaces another says what of the old one goes and why, and repeats under Decision what stays.
8. If the owner wants the proposal otherwise, the same file is changed and shown again. If they want none of it, it gets `status: rejected`, and the old decision is unchanged.
9. A record has about 200 words. It may be longer if a value or a reason doesn't fit.
10. A proposal in the short form of `build` or `fix` gets what 5 to 7 ask for before it is accepted, and the owner is shown the result.
11. All that the acceptance tests protect today still holds. A skill has at most 60 lines, the four together 220, and the plugin keeps to the limit that is in force.
12. The owner asks for an accepted decision to be edited, such as "update ADR 12 with the new sizes". The session writes a new decision that replaces it, and says so. In the old file nothing changes but `status:` and `superseded_by:`, and those only once the new one is accepted.
    A `proposed` one is still edited in its own file, as 8 says.

Criteria 1 to 7, 9 and 12 are tried with real sessions, as a test can't tell how an agent reads a rule. A reviewer reads 8 and 10 in the text, as no task of the trial has them. So there is no `tests:` line. The trial stands in for them: a session builds the slice with the owner's word, and the owner merges it although servo refuses the claim.

## What changes

- `v3/lean/skills/decide/SKILL.md` and `v3/lean/RULES.md`, as in [text.md](text.md) or as the trial left it.
- `v3/tests/test_lean_skills.py` allows the four skills 200 lines together. [0015](../../decisions/adr-0015-the-plugin-has-at-most-1000-lines.md) says 220, and they have 200 now and 208 then.
- `docs/lean/status.md` says what the trial showed.
