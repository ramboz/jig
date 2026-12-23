---
status: draft
release: jig-v3
---

# Spec 159: a wrong blocker has a way out

## Why

`review` step 3 says: for any blocker, fix it, commit and get a fresh review; never argue it away. `fix` step 5 says the same.
That rule stops a builder from talking its way past a review, and it should stay. But it has no answer for a blocker that
is wrong, and no limit on rounds. The builder can only change correct code to satisfy it, or go round again with a
new reviewer who may raise something else.

Anthropic's guide for [Opus 5.6](https://claude.dev/blog/getting-the-most-out-of-opus-5-6/) (read 2026-12-23) reports that the
model may stop when another agent objects, even when the objection is invalid. Its remedy is a line telling the agent to
think for itself. Its [prompting page](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-6)
says that a longer prompt with the same aim made the model follow some other instructions less often.
jig depends on its instructions being followed, so this spec does not use either text. It gives the disagreement a procedure instead.

Read on `v3-poc` at 19ae5b8. How often a blocker is wrong has not been counted.

## The rule

1. A blocker comes with evidence.
2. The builder checks the evidence. If it holds, the builder fixes the work. That is the normal case.
3. If the builder can show that it does not hold, a second fresh reviewer decides. **The builder never does.**
4. If that does not settle it, or after three failed reviews, the owner decides.

## Slices

| # | Slice | Depends on |
|---|---|---|
| 01 | [A blocker comes with evidence](slice-01-evidence.md) | — |
| 02 | [A disputed blocker goes to a second reviewer, then the owner](slice-02-dispute.md) | 01 |

## Not in scope

- Any change to `jig check`, the hooks or the `Jig-Review` trailer. Without a `pass` from a reviewer there is still no trailer,
  and CI with `--strict` still refuses the work.
- Letting the builder overrule or downgrade a finding.
- A vote among several reviewers. It multiplies the cost of every review for a case that should be rare.

## Limits

- **The plugin is at 2,992 of its 3,000 lines** (`v3/tests/test_size.py`). Both slices have to reword or shorten what is there.
  If that costs a rule that matters, stop and ask the owner about the limit.
- These are instructions. An agent can ignore them; the commit message and the owner are the check.
- A host's own review agent may answer in its own format, with less evidence than asked for.

## Decisions

The owner answered on 2026-12-23:

1. **Three failed reviews is the limit.** It matches the three blocks after which jig's Stop hook lets go.
2. **Built after `v3.0.0-rc.1`**, as spec 158 is. The spec stays `draft` until then.
