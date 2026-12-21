---
status: draft
---

# Spec 155: tests you can trust

## Why

jig's proof rests on tests: `jig teeth` runs one, and the reviewer reads the rest. Five things can make that proof
weaker than it looks. They came out of reading v3 (3.0.0-beta.14, 538a5ac) against Addy Osmani's
[Testing for coding agents](https://addyo.substack.com/p/testing-for-coding-agents) (2026-12-20). The article is
practical advice, not measured evidence; each gap below was checked in v3's own files.

| # | Gap | In v3 today |
|---|---|---|
| 1 | An agent misreads a criterion, then writes code and a test that agree with each other. "Over $100" becomes "$100 or more" and the test confirms it. The reviewer works from the same words | `spec` asks for one observable behaviour per criterion, not for example values at a limit |
| 2 | An existing test is weakened, deleted or skipped so that the work passes | Only `fix` says not to, and only about its own test. The reviewer prompt looks for tests that check nothing, not for tests that check less than before. `jig check` says nothing |
| 3 | Whoever may edit the acceptance or end-to-end tests may redefine "it works" | `CODEOWNERS.example` covers the files of the gate, not the tests that act as the contract |
| 4 | A flaky test is run again until it passes | No skill forbids it. Teeth runs each leg once, so one lucky run counts |
| 5 | A test fails under teeth and nobody sees why | `teeth.run_leg` reads the output, sorts it into a word such as `assertion`, and drops it |

## Scope

- Wording in the `spec`, `build`, `fix`, `review` and `adopt` skills, and one example line in the CI template (gaps 1 to 4).
- `jig check` names the existing test files that lost lines (gap 2). It is a note, never a refusal.
- `jig teeth` and `jig check` show the end of a failing test's output (gap 5).

## Not in scope

- **A hook that guards test files.** `build` and `fix` edit tests all the time, a shell command gets around it, and
  [ADR-0076](../../decisions/adr-0076-v3-architecture.md) §1 adds no new guard types to the hooks.
- **Refusing work that changes a test.** A changed behaviour needs a changed test, and only a reader can tell the two apart.
- **Spotting skip markers or removed assertions by framework.** That needs a parser for each runner, which
  [ADR-0068](../../decisions/adr-0068-no-per-framework-runner-adapters.md) rules out. The reviewer looks for them.
- **Running each teeth leg several times.** It multiplies the time of the slowest step. Trigger to revisit: a flaky test
  that got through as proof.
- **Running the real app.** ADR-0073 (Proposed, on `main` only) covers a repo's own `verify` skill.
- **Property-based tests and TLA+.** A project's own choice.

## Slices

| # | Slice | Gaps | Depends on |
|---|---|---|---|
| 01 | [The skills ask for tests that hold](slice-01-skills.md) | 1, 2, 3, 4 | — |
| 02 | [`jig check` names existing tests that lost lines](slice-02-changed-tests-note.md) | 2 | — |
| 03 | [A failing teeth leg shows its output](slice-03-teeth-output.md) | 5 | — |

## Limits

- Slice 01 is instructions. An agent can ignore them; the reviewer and the owner are the check.
- The note in slice 02 misses a test weakened only by added lines, such as a skip marker or an early return. It also names
  harmless edits, such as a reworded assertion or a changed fixture.
- A solo owner cannot approve their own PR and merges with an admin override, so the CODEOWNERS line is a reminder there, not a lock.
- Slice 03 puts test output in the CI log, as any CI job that runs tests does. A test that prints a secret leaks it there.

## Open questions

To settle before this spec is `ready`:

1. **Build it before 3.0, or after?** Spec 137 leaves new v3 features out, except gaps its cycle finds, and this came from an
   article. Recommendation: before 3.0, as work in the cycle. The slices are small, they do not touch the frozen rubric, and
   the rubric has no line for a weakened test, so the cycle review would not catch one.
2. **Is a note enough for gap 2?** Recommendation: yes. Making it a gap that `--strict` refuses would stop every unattended run
   that has a good reason to change a test.
