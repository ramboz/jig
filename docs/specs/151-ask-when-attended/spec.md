---
status: IN_PROGRESS
release: jig-v3
---

# Spec 151: with a user present, jig asks once instead of blocking

## Why

[ADR-0085](../../decisions/adr-0085-ask-when-attended-enforce-when-not.md) gives jig two responses to the same
findings: ask when a user is present, enforce when none is. Its first step is in. Until the next ones are, the Stop
hook still refuses a user's own session over a missing review, a stale one or a missing trailer. That is what
issues 288, 295 and 297 report.

The owner approved this on 2026-12-19 ("Start item 1"), ahead of the ADR's own order. That order puts `--strict` first.
The Stop hook does not need it, and it is the part that hurts.

## Scope

| # | Slice |
|---|---|
| 01 | With a user present, the Stop hook blocks only on a committed secret |
| 02 | The session context and the skills tell the agent to check, then ask once |
| 03 | The unattended gaps that the review of ADR-0085's first step left open |
| 04 | A repo that has not adopted jig hears nothing from it |

## Not in scope

- `jig check --strict`, gaps as warnings in CI, and a list of every gap (ADR-0085 step 2). Until then
  `jig check` names the first gap only, and the CI job still fails a PR that has one, whatever the user said.
- Comparing a review on the branch's own files, so merging the base keeps it valid.
- hopper setting the base and running the check after each pass (step 5).
- Removing the adoption exemption and the stale-review exceptions (step 7).

## Changed after the first review

The first review passed and found that criterion 5 of slice 01 was not true for a new session: an older rule let
a session end in silence on unproven work it did not change (GH-287). That rule spared users; with the hook
quiet for them, it only weakened unattended runs. The owner approved removing it on 2026-12-19 ("Fix and review
again"), so criteria 4 and 5 were reworded.

## Limits

- Nothing forces the agent to ask. ADR-0085 accepts that and says when to look again.
- A run with no one watching that does not set `PEGBOARD_UNATTENDED=1` gets the quiet hook.
- Two closed slices describe the old behaviour: 138-01 (AC 3 and 5) and 138-02 (AC 2 and 3, now true only
  unattended). ADR-0085 supersedes the first. Neither record is edited here; that needs the owner's approval.
