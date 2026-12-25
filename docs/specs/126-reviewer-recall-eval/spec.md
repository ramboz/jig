---
status: draft
release: jig-v3
---

# Spec 126: replay jig's reviewer prompts against its own past defects

## Why

Half of v3's proof is a review by someone else (`v3/plugin/index.md:3-6`), and the reviewer prompt keeps changing.
`v3/plugin/skills/review/SKILL.md` has 12 commits on `v3-poc`; the latest added checks 6 and 7 (PR #353, spec 156), and
spec 159 (draft) changes the prompt again. Nothing records which known defects the prompt catches, whether an edit lost
one, or how often it blocks work that was fine. `evals/` scores v2's skill routing only and goes with v2.

This spec builds what [ADR-0071](../../decisions/adr-0071-reviewer-recall-eval.md) (Proposed) decides: a case-by-case
replay of jig's two reviewer prompts against defects jig really had, with one-sentence answer keys, a person's call on
whether each defect was visible, clean controls and a frozen test set. Investigation record:
[R-002](../../research/R-002-claude-code-verification-assessment.md), item 12.

Read on `v3-poc` at `9fc34ed`. Re-anchored from `main`'s spec 126 (`00e197e`), which replayed v2's five review passes.

## Slices

| # | Slice | Depends on |
|---|---|---|
| 01 | [The case corpus, and whether it is worth a harness](slice-01-case-corpus.md) | ADR-0071 accepted |
| 02 | [Replay, judge and audit](slice-02-replay-harness.md) | 01 reports `gate: build` |
| 03 | [A result per prompt, and a re-score nudge](slice-03-per-prompt-report.md) | 02, with its noise measured |

## Not in scope

- What a native host reviewer adds to jig's prompt (`/code-review`, Copilot's `code-review`, `codex review`). It cannot
  be pinned. The eval measures jig's prompt on a bare pinned model; that its lost and gained cases carry over to the
  native reviewer the skill prefers is an unverified ADR-0071 assumption.
- Turning misses into review rules (R-002 item 13). ADR-0072 was not ported to v3.
- The frame critique of ADRs. It reviews text before any code exists.
- Any change to the prompts, the skills or `jig check` because of a result. That is its own decision (ADR-0071 rule 7).
- Editing bug records, `B-` notes or v2 verdict files. Every fact a case needs lives in the case file.

## Limits

- The corpus is small: 42 `DONE` v2 bug records, nine fixed `B-` notes and 11 commits with a `Jig-Bug` trailer, before
  anyone checks which have a cause that can be found. Slice 01 counts before anything else is built.
- A case is the smallest diff a v3 review would have covered: one fix or one slice. One review covers a feature's whole
  branch (`review/SKILL.md:63-64`), so a defect between slices of one spec is in reach, with the base just before that
  spec's first slice; other work that landed in between stays in its diff. Only a defect between specs is out of reach
  (`cross-spec`). Results on these slice-sized diffs are assumed to carry over to v3's larger branch diffs (ADR-0071,
  Assumptions).
- v3 records only passing reviews (`review/SKILL.md:50-52`). Earlier-round catches come from v2-era verdict files in git
  history, from blockers a v3 commit or PR message names (fb6e1cb, PR #298), from review rounds that
  replied `fail` or tagged a blocker and that the hosts' session logs still hold when slice 01 runs (nothing is copied first; owner, 2026-12-25), and from PR
  comments.
- The prompt asks the reviewer to run the suite (`review/SKILL.md:36`). A case whose suite cannot run in the sandbox is
  `inconclusive`.
- jig's bug records are public, so a model may remember one (ADR-0071, kill criteria).
- The harness is `v3/tools/reviewer_recall.py` with its data in `v3/tools/reviewer-recall/`, outside the plugin and its
  3,000-line cap (`v3/tests/test_size.py:8-9`), as `cost.py` and `landed.py` are.

## Decisions

Answered by the owner on `main` (2026-12-21) and kept:

1. A case-by-case regression replay, not a recall metric: counts are `k/n`, never a rate.
2. A hash split (slice 01 AC 6).
3. Slice 01 counts the `high` `detectable` test cases before any harness is built. Below 10, slices 02 and 03 are not
   built.

Re-anchored on 2026-12-25:

4. **Built after `v3.0.0-rc.1`**, as specs 158 and 159 are: spec 137 keeps new v3 features out of the release cycle
   (`docs/specs/137-jig-on-v3/spec.md:79-81`). The spec stays `draft` until then and until ADR-0071 is accepted again.
