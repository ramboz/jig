---
status: DRAFT
skill: independent-review
use_cases: [UC-7, UC-8]
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on first use and link the term to docs/memory/glossary.md (or jig's lexicon). See docs/workflow.md "Self-defining vocabulary". -->

# Spec 126: Reviewer-recall eval

> Reserved on 2026-11-21 via `workflow.py new --no-push` (local provisional —
> the number is not yet on `origin/main`).

## Overview

> Implements [ADR-0071](../../decisions/adr-0071-reviewer-recall-eval.md)
> (Proposed). Investigation record: [R-002](../../research/R-002-claude-code-verification-assessment.md).
> **Status: recorded, not yet built** — the ADR must be Accepted before 126-01
> moves past DRAFT.

jig edits its reviewer prompts often (`skills/independent-review/review.py`)
and has never checked what those edits do to the defects reviewers catch.
This spec builds a **case-by-case regression replay**: replay each of
jig's code-reviewing passes, under its current prompt, against the tree a
known defect was in, and record whether it caught that defect and how far
it got. Comparing two results of a pass lists the cases a prompt change
lost or gained, once 126-02 has measured how much a re-run alone moves
them (A7). Cases come from two sources (ADR-0071 rule 1): defects that
escaped review (DONE bugs), and findings a pass or a maintainer caught at
an earlier review round. At the size this corpus reaches, the answers are
per case. Counts print as `k/n` and are not a rate, and the eval does not
claim to tell whether a change catches more or fewer defects overall
(ADR-0071, Kill criteria). A control set of clean merged slices shows
over-flagging, i.e. whether a pass raises a blocker on work that was fine.

The design follows the Claude Code team's "review the reviewers" practice
(R-002 item 12): reverts and maintainer rejections before merge as
sources, one-sentence answer keys, only findings that describe the bug get
credit, merged and stable changes as an over-flagging control, a tuning
set kept apart from a fixed test set, and results per stage so a pipeline
that loses bugs it found shows up.

It is **dev-time tooling for the jig repo**, not a lifecycle feature. The live
run calls a model under the developer's own auth and never runs in CI. It adds
no review pass and no gate (ADR-0055). It is not a servo↔jig boundary
(ADR-0022 stays PARKED). Its per-case results inform reviewer-prompt
changes; they do not cut or add passes ("measure, don't cut", ADR-0071
rule 7).

## Decisions

- **D1 — Backfill lives in the case file, not in closed bug records.** The
  DONE bug records (42 on 2026-12-21) are closed. Editing them needs owner
  approval (spec 102 / ADR-0010), so the facts each case needs (introducing
  change or earlier round, landing mode, base and case commits, answer key,
  detectability call and confidence, split) go in
  `evals/reviewer-recall/cases.json`. No verdict file is edited either.
- **D2 — One forward-capture field on bug records: `introduced_by:`.** It is
  optional, blank by default and never gated. It records what the closure
  inventory's history search (`bug.py:279`, ADR-0037) already looks for. The
  answer key and the detectability call are eval data with no use in an
  adopter's bug lifecycle, so they stay in the case file. *This deviates from the suggested shape (both
  fields on the record) on leanness grounds.*
- **D3 — Replayed passes: compliance, craft, arch, code-health, bug-review.**
  These are the builders that review a code deliverable (the
  "CODE-review builders" comment, `review.py:226`). Each replay uses jig's
  baseline prompt. Configured or richer user skills are excluded, because
  jig can tune only what it ships. Frame-critique and design-review are out
  of scope, and owner-review has no prompt (ADR-0071 rule 3).
- **D4 — Three stages.** The post's raw / post-verification / final stages
  map to jig's envelope as follows:
  - **found:** a credited `SPECIFIC ISSUES` entry;
  - **blocking:** the credited entry is tagged `[blocker]`. Compliance and
    bug-review use the untagged `_OUTPUT_FORMAT` (`review.py:733`, `:1119`),
    so for them, a credited entry under a non-`pass` verdict counts;
  - **stopped:** blocking, and the verdict withholds `pass`.

  A drop from found to blocking means the reviewer saw the bug and called
  it a nit. With repeats, a case's stage is the highest one that more than
  half its conclusive runs reached. The `lost`/`gained` diff (126-03 AC2)
  reads only caught (`found` or later) against `missed`: each stage above
  `found` adds a reviewer decision that can flip on a re-run (the
  `[blocker]` tag, or the verdict for untagged passes). 126-02 AC10
  records how often each stage flips.
- **D5 — A person makes a detectability call, with a confidence, on every
  case.** At confirmation, before any replay, the person marks the case
  `detectable` or names the class that puts it out of reach: `diff-only`,
  `cross-slice`, `spec-level` or `latent-environment`. `detectable` is
  judged on the replay's inputs, which are the live reviewer's (126-02
  AC3): Read/Glob/Grep on the case tree, the slice's spec (for a bug fix,
  its bug record), and a prompt naming the changed files. There is no base
  tree and no diff, so a defect that shows only to a reader who knows which
  lines changed is `diff-only`. The call carries a one-sentence reason and a
  confidence, `high` or `low`. An earlier-round catch's call rests on a
  past find by a reviewer who had no answer key, so it is as blind as a
  call can be. An escape's call cannot be blind: the caller must know the
  defect, so they mark `low` when it looks visible only once named. Only
  `high` `detectable` test cases count toward ADR-0071's build gate and the
  headline. Every count is printed with and without `low` calls and per
  source, and every group is reported on its own line (ADR-0071 rule 1).
  Replays catch a wrong call in one direction only, so a `high`
  `detectable` case no pass catches in any run is listed as a re-call
  candidate (126-02 AC10, 126-03 AC3). Naming the introducing change does
  not make a defect visible in it: bug 014's scope was chosen by its spec,
  bug 018's contract was widened by a later slice, bug 040 rested on one
  checkout per repo (`docs/bugs/` records 014:150-159, 018:82-89,
  040:101-105).
- **D6 — The base is the pre-landing `main` tip, found per landing mode.**
  A squash or merge landing's base is the case commit's first parent. A
  direct landing fast-forwards `main` onto the branch's own commits
  (`skills/slice-land/land.py:40-46`, `:1510-1512`), so its first parent is
  the branch's previous commit; the base is the `main` tip the branch
  started from, proposed by the extractor (126-01 AC2) and confirmed by a
  person.
- **D7 — Two case sources; the second counts only once confirmed.**
  *Escapes* are DONE bugs with an identifiable introducing change (D1, D6).
  *Earlier-round catches* are findings in a code-review verdict file
  (compliance, craft, arch, code-health, bug-review) that once held a
  non-`pass` verdict and later `pass`, read from `main` history or PR head
  refs (`refs/pull/*/head`; ADR-0014 §4 keeps prior verdicts in git
  history), plus maintainer rejections before merge, entered by hand with
  the PR and the commit they reviewed. An earlier-round case's
  `case_commit` is the tree that round reviewed: the extractor proposes the
  recording commit's first parent (126-01 AC8), and a person confirms the
  finding's defect is visible there before the case counts toward the
  gate. Only findings that name a defect join. The split is keyed by round,
  so findings from one round stay together.

## Assumptions

<!-- Spec 064-02 / ADR-0020 — grounding-by-probe (risk-gated). -->

- **A1 — prompts are importable builders (grounded).** Every replayed pass
  has a builder function in `review.py` (:660, :960, :1065, :1126, :1259).
  Passing `richer_skill=None` with `non_interactive=True` gives jig's
  baseline buckets unless a project config names a skill, and config wins
  (`_resolve_richer_for_pass`, `review.py:815-834`). The harness therefore
  strips `review.*_skill` config from the scratch tree.
- **A2 — two builders read git against a branch named `main` (grounded).**
  The test-quality snapshot and touched-files blocks run
  `git merge-base main HEAD` (`_TEST_QUALITY_BASE_BRANCH`, `review.py:449`,
  `:514`, `:588`). The scratch repo therefore puts the base tree on `main`
  and the case tree on `HEAD`, and the builders need no change.
- **A3 — the corpus (grounded counts, estimated eligibility).** Escapes: 49
  bug records, 42 DONE, 6 REPORTED, 1 RESOLVED_ON_MAIN
  (`docs/bugs/README.md`, 2026-12-21). All DONE records have a
  multi-paragraph `## Root cause`. None has a one-sentence cause or a
  structured introducing-change field. About fifteen name the change in
  prose, e.g. bug 036 → `dc8d453`, bug 039 → `31cbcb4e`, bug 040 → spec
  080-02, bug 042 → slice 064-03 (`bcc4cc2b`), bug 010 → bug 003's fix. The
  estimated eligible pool is 15–25 before the detectability call (D5).
  Earlier-round catches (probed 2026-12-21 over all 254 merged PRs, ADR-0071
  Context): six code-review verdict files once held `needs-changes` (bugs
  011 and 018, 122-02 arch, 123-01 compliance); four have a recoverable
  tree, holding about nine blocking findings. Maintainer rejections on
  GitHub: one changes-requested review (#90) and unsorted PR comments. How
  many cases are `high` `detectable` is unknown. 126-01 counts them. If the
  count is below ADR-0071's build gate, 126-02 does not start.
- **A4 — host CLI behaviour (unverified, load-bearing).** `claude -p` can
  take a given system prompt, confine a run to Read/Glob/Grep, keep
  user-global config, plugins and hooks out, pin a model, and report usage
  and cost as JSON. The precedent
  `scripts/orchestrator_selection_probe.py:113-119` exercises only
  `--allowedTools`. 126-02's DoR probes the rest. Project config is not
  probed: 126-02 AC1 strips `.claude/`, whose `settings.json` registers
  jig's own hooks (ADR-0071, Assumptions).
- **A5 — scripts are repo-only (grounded).** `scripts/` is not copied into
  host packages (`find hosts -name skill_routing.py` finds nothing), so the
  harness reaches no adopter. The `introduced_by:` template line is the only
  shipped change.
- **A6 — an earlier round's tree can be rebuilt (partly probed).** For four
  of the six rounds found, the recording commit's first parent looks like
  the reviewed tree (122-02's `f2f237e` on `d28bd16`; bug 018's `ed058a9`
  on `f0a5be4`, the commit its record names). Bug 011's verdicts landed
  with the code they reviewed (`72b82f5`), so no tree holds that state.
  126-01 AC8 has a person confirm each proposed tree; unconfirmed rounds
  are not cases.
- **A7 — one prompt's re-runs agree often enough to diff (unverified,
  load-bearing).** A `lost`/`gained` list means something only if a re-run
  under the same prompt and model mostly gives the same answer. 126-02
  AC10 measures this on the tuning set (three runs per case) and sets the
  repeats a re-score needs; 126-03 waits on it (ADR-0071, Noise swamps
  signal). The result is assumed to carry over to test cases and later
  prompts. Results at three repeats re-check it through their `unstable`
  marks; results at one do not.

## Decomposition

SPIDR, mainly along **Data → Interfaces**:

- **126-01 (Data):** the case corpus from both sources, with detectability
  calls and confidences, controls and a frozen split, plus `introduced_by:`
  capture. It answers on its own the first question: are there enough
  cases to be worth building a replay harness? (ADR-0071 build gate.)
- **126-02 (Interfaces):** the dev-time replay harness and judge. One
  command gives, for chosen passes, the stage each case reached, `k/n`
  counts per source and detectability group, and the controls flagged. A
  one-off noise measurement on the tuning set sets the repeats a re-score
  needs.
- **126-03 (Rules):** the persisted per-pass report (per-case catches and
  the cases lost or gained since the previous result, cost and flagged
  controls, as-configured vs all-on, tuning vs test) and the advisory
  re-score nudge when a prompt drifts from its last result.

**Spike axis considered and not split out.** A4 is the main unknown. It
is a probe in 126-02's DoR rather than its own slice, because the probe
is small and 126-01 is useful whatever it finds.

**Out of scope, owned elsewhere.** Turning misses into review rules (R-002
item 13) belongs to spec 127-01 to 127-03, now DEFERRED; ADR-0072 decides
only 127-04's first-fix class search. Escalation retention across arch
rounds belongs to the arch-review redesign's own round-two evals in the
owner's dotfiles (spec 122 A3). This spec replays single rounds, so it does
not fire the refinement-todo trigger "Warn when an escalated arch record is
overwritten". The semantic skill-routing eval (refinement-todo, "Tier-3")
could reuse 126-02's runner but is not built here. servo's judge regression
set is servo spec 048 / ADR-0053.

## Slices

- [126-01 — case-corpus](slice-01-case-corpus.md) — escapes and
  earlier-round catches with detectability calls and confidences +
  size-matched controls + frozen tuning/test split in
  `evals/reviewer-recall/`; `introduced_by:` on new bug records.
- [126-02 — replay-harness](slice-02-replay-harness.md) — dev-time replay of
  each code-reviewing pass at the case commit, judge + human audit, the
  stage each case reached, `k/n` counts by source and detectability group,
  flagged controls, and the run-to-run noise measurement.
- [126-03 — per-pass-report](slice-03-per-pass-report.md) — persisted
  per-pass results with a prompt fingerprint, lost and gained cases between
  results, comparison report, and an advisory re-score nudge.
