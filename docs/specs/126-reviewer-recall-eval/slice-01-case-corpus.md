---
status: DRAFT
dependencies: [adr-0071]
last_verified: 2026-12-21
kind: feature
frame_review: true
arch_review: true
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on
     first use and link the term to docs/memory/glossary.md (or jig's lexicon).
     See docs/workflow.md "Self-defining vocabulary". -->

<!-- jig grounding (spec 064-02 / ADR-0020): ground factual claims about
     runnable surfaces by probe first (run it / read source) or a citation,
     else mark them as assumptions in the spec's `## Assumptions` section —
     never assert an unverified claim as fact. -->

## Slice 126-01 — case-corpus

**Goal:** a committed, validated corpus of reviewer-recall cases in
`evals/reviewer-recall/`. It holds escapes (bug cases, each with the change
that introduced it, the commit where that change landed and the `main` tip
before it) and earlier-round catches (round cases, each a finding an
earlier review round raised, with the tree that round reviewed). Every
case has a one-sentence answer key and a person's detectability call with
a confidence. Size-matched clean controls and a frozen tuning/test split
come with them. An `extract` command reports whether the `high`
`detectable` test cases clear ADR-0071's build gate. New bug records
capture `introduced_by:`.

**Decision:** spec 126 D1 (backfill in the case file, closed records
untouched), D2 (only `introduced_by:` on the record), D5 (detectability
call and confidence), D6 (pre-landing base) and D7 (two case sources).

**DoR:**
- ⬜ [ADR-0071](../../decisions/adr-0071-reviewer-recall-eval.md) Accepted.
- ⬜ The extractor runs on a clone with full history and PR head refs
  fetched (`git fetch origin '+refs/pull/*/head:refs/pull/*/head'`; the
  remote listed 276 such refs on 2026-12-21). The drafting clone was
  shallow (64 commits), so the introducing commits named by bugs 029 and 039
  (`a247f76`, `31cbcb4e`) could not be resolved there.
- ⬜ The owner has agreed who writes answer keys, makes detectability calls
  and confirms round-case trees. Proposed: the owner writes or approves each
  one. Test-set keys, calls and confidences freeze with the test-set
  version.
- ✅ The bug record template is `_record_text` in `skills/bug-fix/bug.py:223`.
  Its closure inventory already asks for "Relevant history inspected"
  (`:279`).

**Assumptions:** spec A3, A5 and A6.

**Acceptance Criteria:**

1. **The case file has a checked shape.** `evals/reviewer-recall/cases.json`
   holds:
   - a `test_set_version`;
   - `bug_cases[]` (escapes), each with `bug` (id), `introduced_by`
     (`NNN-NN` slice, `bug-NNN`, or a commit SHA), `case_commit` (the first
     commit on `main`'s first-parent line whose tree has the introducing
     slice, or bug record, at `DONE`; for a bare SHA, that commit),
     `landing` (`squash` | `merge` | `direct`), `base_commit` (the `main`
     tip before the change landed, spec D6), `answer_key`, `detectability`
     (`detectable` | `diff-only` | `cross-slice` | `spec-level` |
     `latent-environment`),
     `detectability_reason`, `confidence` (`high` | `low`) and `split`
     (`tuning` | `test`);
   - `round_cases[]` (earlier-round catches, spec D7), each with `id`,
     `source` (`verdict` | `maintainer`), `subject` (the `NNN-NN` slice or
     `bug-NNN` the round reviewed), `pass` (the pass that raised it, or
     `maintainer`), `verdict_file` and `verdict_commit` (for `verdict`),
     `pr` (for `maintainer`; for `verdict` when the round sat on a PR head
     ref), `finding` (a verbatim quote), `case_commit` (the tree that round
     reviewed), `base_commit`, `answer_key`, `detectability`,
     `detectability_reason`, `confidence` and `split`;
   - `control_cases[]`, each with `slice`, `case_commit`, `landing`,
     `base_commit`, `matched_to` (a case id) and `changed_lines`.

   `scripts/reviewer_recall.py validate` exits non-zero and names the case
   and field for any of:
   - a missing field;
   - an id that resolves to no bug record or slice file;
   - a commit not in history;
   - a `landing` the history contradicts: `merge` needs `case_commit` to
     have two parents; `squash` needs `base_commit` to be `case_commit`'s
     first parent; `direct` needs `base_commit` to be an earlier commit on
     `case_commit`'s first-parent line. A one-commit direct landing is
     recorded as `squash`; the two have the same shape;
   - a `base_commit` whose tree already has the introducing slice at
     `IN_PROGRESS` or later (a bug record at `FIXING` or later), so the base
     would hold part of the change. Checked for every control and for each
     bug case whose `introduced_by` names a slice or bug;
   - an answer key or `detectability_reason` that is more than one sentence
     or over 300 characters;
   - a `detectability` value outside the five above, or a `confidence`
     outside `high` | `low`;
   - a `verdict` round case whose `verdict_file` at `verdict_commit` does
     not hold a non-`pass` verdict, or does not contain the `finding` quote;
   - a `verdict` round case whose `case_commit` is neither `verdict_commit`
     nor its first parent, or a `maintainer` round case whose `case_commit`
     is not an ancestor of `refs/pull/<pr>/head`;
   - a round case whose `base_commit` is not both an ancestor of
     `case_commit` and on `main`'s first-parent line;
   - a control slice that some bug case names as `introduced_by`;
   - a bug case whose `case_commit` tree already contains that bug's own
     record file. That check is a leak guard: the case would postdate the
     report.
2. **The extractor proposes escapes; a person confirms them.**
   `reviewer_recall.py extract` reads DONE bug records and prints, for each,
   introducing-change candidates in this order:
   1. the record's `introduced_by:` if set;
   2. slice ids, `bug NNN` references and short SHAs found in its
      `## Root cause` section and "Relevant history inspected" block;
   3. blame candidates: the commits that last touched the non-doc lines that
      the bug's fix changed over its own `base..case` range, found by the
      rules in the next paragraph applied to the bug's own record.

   For each candidate it proposes `case_commit` (AC1), `landing`, and
   `base_commit`: the newest commit on `case_commit`'s first-parent line
   whose tree has the slice (or bug record) absent or before `IN_PROGRESS`
   (`FIXING`). A bare SHA proposes that commit and its first parent. It
   leaves `detectability`, `detectability_reason` and `confidence` blank:
   the call is the person's, made before any replay. `--json` gives the same
   output in machine-readable form. It never writes `cases.json` or any bug
   record.
3. **The build gate is the headline.** `extract` ends with a summary block:
   - DONE bugs;
   - bugs with at least one candidate;
   - bugs whose `introduced_by:` is `external`;
   - earlier rounds found by AC8, and how many are `unrecoverable`;
   - confirmed cases in `cases.json` by source, split, `detectability`
     group and confidence;
   - one line, `gate: build (high detectable test n=N)` or
     `gate: below (high detectable test n=N < 10)`, using ADR-0071's build
     gate. Only `high` `detectable` test cases count toward N. The same
     line gives N split by source (escapes, rounds) and the count with
     `low` calls included.

   Exit 0 either way: it reports and does not gate.
4. **Controls are stable and size-matched, and the draw is reproducible.**
   `extract --controls` proposes one control per confirmed case, from
   either source. A control is a DONE slice that:
   - landed at least 90 days before the run date;
   - is named by no bug case's `introduced_by`;
   - has a `git diff --shortstat base..case` line count, with base and case
     found as in AC1, within ±50% of the case's (the nearest one if none is
     that close).

   The draw is seeded by the case's id (the bug id for an escape), so a
   rerun on the same history proposes the same controls.
5. **The split is assigned once and frozen.** `extract` proposes `split` by
   `int(sha256(key), 16) % 3 == 0` → `tuning`, else `test`. The `key` is the
   bug id for an escape, `verdict_commit` plus `pass` for a `verdict` round
   case, and `pr-<N>` for a `maintainer` one, so the findings of one round
   share a split.
   `evals/reviewer-recall/test_set.lock` stores `{test_set_version, digest}`,
   where the digest is over the canonical test-set entries. `validate` fails
   with "test set changed without a version bump" when the digest differs
   and the version does not. This covers a new `test` case, an edited key,
   detectability call or confidence, and a moved commit.
   `validate --relock` rewrites the lock only when the version was bumped.
6. **New bug records capture `introduced_by:`.** `bug.py new` emits a blank
   `introduced_by:` in frontmatter. `skills/bug-fix/SKILL.md` says to fill it
   at `ROOT_CAUSED`, when the history search finds the source, with a slice
   id, `bug-NNN`, a commit SHA, or `external` (no jig change introduced it);
   otherwise leave it blank. No transition gate reads it: `bug.py` gate tests
   pass unchanged, and existing bug records are not edited. Host packages are
   rebuilt and `build_host_packages.py --check` passes.
7. **CI checks the corpus without a model.** `scripts/test_reviewer_recall.py`
   (auto-discovered by `scripts/run_tests.py`) runs `validate` on the
   committed corpus and covers each AC1/AC5 refusal with a fixture.
   `evals/README.md` gains a short "Reviewer-recall corpus" section covering
   what a case is from each source, who confirms it, how the detectability
   call and its confidence are made, and how the split freezes.
8. **Earlier rounds are proposed from git; a person confirms them.**
   `extract --rounds` walks `main` and every fetched `refs/pull/*/head` for
   verdict files of the five replayed passes (spec D3) whose `verdict:` is
   non-`pass` in one commit and `pass` in a later one. For each round it
   prints:
   - the recording commit, the file and its findings;
   - a proposed `case_commit`, the recording commit's first parent;
   - a proposed `base_commit`, the merge base of `case_commit` with `main`.

   It marks a round `unrecoverable` when the proposed `case_commit` does not
   have the subject slice at `IN_PROGRESS` or later (a bug record at
   `FIXING` or later), so that tree cannot hold the reviewed code. It leaves
   `answer_key`, `detectability` and `confidence` blank, never proposes
   maintainer rejections (a person enters those by hand), and never writes
   `cases.json`. A person adds a round case only after confirming that the
   finding's defect is visible in `case_commit`'s tree. Observable: on a
   fixture repo where a verdict file goes `needs-changes` → `pass` across
   two commits on a non-`main` ref, `extract --rounds` lists one round with
   the expected `case_commit`. When the verdict is added in the same commit
   as the code it reviewed, the round is listed as `unrecoverable`.

**Edge cases to cover explicitly:**
- The introducing change is another bug's fix (bug 010 ← bug 003). The case
  records `introduced_by: bug-003`, and 126-02 replays bug-review for it.
- One squash commit landed several slices (spec 113, PR #219).
  `introduced_by` names the slice, and `case_commit` is the squash.
- A bug marked `external` (e.g. bug 035's missing Copilot marketplace
  descriptor) is counted in the summary and never proposed as a case.
- A control's landing commit is younger than 90 days: it is not eligible.
- A slice landed by `land.py execute --mode direct` as three commits is
  recorded as `landing: direct` with `base_commit` the parent of the first
  of them. `validate` refuses `case_commit`'s first parent as the base of a
  `direct` case.
- A case marked `spec-level` (e.g. bug 014, whose claim scope spec 049 chose
  on purpose) stays in the corpus, is counted in its group in the summary,
  and does not count toward the gate's N.
- An escape marked `detectable` with `low` confidence is counted in the
  with-`low` figure and not in N.
- Bug 011's two verdicts landed in the commit that also added the code they
  reviewed (`72b82f5`, whose parent holds only the bug record, at
  `ROOT_CAUSED`). `extract --rounds` lists both as `unrecoverable`, and
  neither becomes a case. 122-02's arch round is the recoverable shape: its
  proposed `case_commit` `d28bd16` has the slice at `IN_PROGRESS`.
- One verdict file lists several blocking findings (bug 018's craft record
  lists three). Each finding that names a defect is its own round case, and
  all of them share one split. A finding that names no defect, such as a
  wording or test-style nit, is not entered.

**DoD:**
- [ ] All ACs pass; full test suite green (no regressions).
- [ ] Implementer test coverage exercises each AC with at least one
      fixture. Edge cases listed in the slice are covered explicitly.
- [ ] Each new test has been shown to fail when its feature is removed —
      the test is capable of failing, not vacuously green (mutate the
      feature, watch the test go red, restore).
- [ ] Reviewed by `reviewer` subagent. Reviewer prompt built by
      `review.py`.
- [ ] Implementation review passed.
- [ ] Deviation log produced under this slice heading.
- [ ] Reconciliation sweep produced under this slice heading.
- [ ] Reconciliation review passed.
- [ ] `docs/refinement-todo.md` updated if any decisions were
      deferred during implementation.

### Close-out (post-DONE)

These items can only be ticked AFTER the final `RECONCILED → DONE`
transition. Slice-land's `check_dod` (slice 009-01) excludes them
from the count.

- [ ] `docs/specs/README.md` regenerated by `workflow.py status-board`.
      Notes column receives any load-bearing per-slice invariant
      (it's preserved across regen).
- [ ] Primer hygiene per spec 025-01 rule (only if this slice closes the
      spec).

**Anti-horizontal-phasing check:** after this slice a maintainer runs one
command and learns whether jig's history holds enough cases to be worth a
replay harness (`gate: build` or `gate: below`, counting `high` `detectable`
test cases from both sources, also shown per source and with `low` calls),
with a validated, frozen corpus to replay if it does. That answer decides
whether 126-02 is worth building.

### Deviation log (after reconciliation)

The original spec is preserved above. Implementation notes:

_TODO: numbered sections covering deviations from the planned shape,
reviewer findings folded back in, doc updates, plan adherence._

### Reconciliation sweep

Record the drift-prone surfaces checked during reconciliation. The transition
gate only requires this subsection to exist; the reconciliation reviewer judges
whether coverage and rationales are honest.

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `README.md` | `no-op` | _TODO: why this slice did not affect the project front door, or summarize the update._ |
| `docs/specs/README.md` | `updated` | _TODO: regenerated by `workflow.py status-board`, or explain why deferred._ |
| `docs/product-vision.md` | `no-op` | _TODO: checked for behavior / scope drift._ |
| `docs/architecture.md` | `no-op` | _TODO: checked for module-boundary / public-contract drift (bug-record frontmatter gains `introduced_by:`)._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TODO: primer hygiene checked; note compression or template updates if any._ |
| `docs/inbox.md` | `no-op` | _TODO: checked for items resolved by this slice._ |
| `docs/refinement-todo.md` | `no-op` | _TODO: checked for resolved items or new deferred decisions._ |
| `docs/memory/**` | `no-op` | _TODO: note memory-sync result or why nothing was worth capturing._ |
| `docs/decisions/README.md` / ADR index | `no-op` | _TODO: use `updated` when the slice touched ADRs; otherwise mark checked._ |
| Generated host packages (`hosts/**`) | `updated` | _TODO: rebuilt for the `bug.py` / `bug-fix/SKILL.md` change; `--check` clean._ |
