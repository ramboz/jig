---
status: IN_PROGRESS
---

# Spec 152: `jig check` reports gaps, and `--strict` refuses them

## Why

[ADR-0085](../../decisions/adr-0085-ask-when-attended-enforce-when-not.md) gives each finding two responses: ask
when a user is present, enforce when none is. Spec 151 did that for the Stop hook. CI still refuses every gap,
so a PR whose owner chose to skip a review is red, and an agent that has to ask one question about every gap is
told about one gap at a time. This is step 2 of the ADR's order of work. The owner asked for it on 2026-12-19,
together with the small fixes that the reviews of spec 151 and of PR 317 left open.

## What is refused, and what is a gap

Refused with or without `--strict`: a committed secret (`SECRET_COMMITTED`), and a claim shown to be false
(`TEETH_VACUOUS`, `TEETH_ALREADY_FIXED`, `TEETH_HEAD_NOT_GREEN`, `REVIEW_VERDICT`). Every other code is a gap.

One departure from the ADR's table, which lists an unclear base as a gap: when `--pr` finds no base at all, it
still fails. The secret scan needs a base, so a pass would say that nothing was leaked when nothing was looked at.
The same holds when the only branch to compare with is this branch's own pushed copy.

A claim is refused also when another finding about it would be a gap. The check runs the test at up to three places
(the base or the fix's parent, HEAD, the base branch's tip), and one that could not run does not stop the others: a
test that fails with the fix is refused even if it could not run on the base. When the code cannot be imported at
HEAD and the base gave no verdict either, jig cannot tell a broken fix from a missing dependency, so that is a gap.
When the test failed as it should before the fix, the runner works, so HEAD must pass: anything else is refused, also a
timeout, a killed process or a run that matched no tests. jig does not guess why. Such a run is a gap only when there
was no proper result before the fix either.

Leaving a claim out, or writing it so that jig cannot read it, is a gap like any missing proof. A `Jig-Teeth`
line without a `Jig-Bug` in the same commit is one such case: its test is never run. So an author who wants
to avoid a refusal can. That is what "ask, do not enforce" means; `--strict` closes it.

## Slices

| # | Slice |
|---|---|
| 01 | `jig check` lists every gap; a PR with gaps passes with a warning unless `--strict` |
| 02 | Small fixes left by the reviews of spec 151 and PR 317 |
| 03 | The agent asks one thing at a time |

## Limits

- A repo that wants CI to refuse gaps must add `--strict` when it takes this version. hopper does (ADR-0085).
- Nothing makes a person read the warning. The ADR accepts that.
- Slice 137-02 AC 4 expects a missing trailer to fail in CI. With this, that needs `--strict` there or a changed
  criterion: the owner decides when that slice is built.
