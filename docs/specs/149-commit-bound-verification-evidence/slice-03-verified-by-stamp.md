---
status: DRAFT
dependencies: [adr-0083, 149-01, 149-02]
last_verified: 2026-12-21
kind: feature
arch_review: true
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on
     first use and link the term to docs/memory/glossary.md (or jig's lexicon).
     See docs/workflow.md "Self-defining vocabulary". -->

<!-- jig grounding (spec 064-02 / ADR-0020): ground factual claims about
     runnable surfaces by probe first (run it / read source) or a citation,
     else mark them as assumptions in the spec's `## Assumptions` section —
     never assert an unverified claim as fact. -->

## Slice 149-03 — verified-by-stamp

**Goal:** every slice and bug that reaches DONE leaves a record in the
repository saying how it was verified, with `none` as a value and an optional
reason, whatever PR carries it. `land.py stamps --unverified` then lists the
commits on a branch that closed something unverified, closed it without a
record, or carry no stamp at all.

**Decision:** spec 149 D4 / ADR-0083 decisions 2 and 4–6 (option H-7: an
in-tree record written at the DONE transition; `land.py` reads it and writes
nothing).

**DoR:**
- ✅ 149-01's Test plan rows and 149-02's freshness check are the evidence the
  stamp is derived from.
- ✅ Both DONE transitions already write the slice or bug file and make no
  commit (`skills/spec-workflow/workflow.py:1919`, `:1936-1938`;
  `skills/bug-fix/bug.py:1042-1043`), and both know when they honour
  `JIG_REVIEW_EVIDENCE_GATE=0` (`workflow.py:1168-1177`;
  `skills/_common/review_evidence.py:1011-1012`, in `validate_bug_evidence`).
- ✅ How work reaches `main` was probed (spec A7): squash PRs that carry
  several slices or bugs, each DONE in that commit.
- ✅ The squash shape a hand stamp must survive was probed (spec A3): stamp
  lines in the body sit above GitHub's `Co-authored-by:` paragraph, so they
  are not git trailers.
- ⬜ 129-01's run record and predicate (129-01 AC1–3). Without them every
  record says `tests: NOT RECORDED` (ADR-0083 open question 6).
- ⬜ ADR-0083 Accepted.

**Acceptance Criteria:**

1. **One renderer, closed vocabulary.** A `_common` module derives the tokens
   (rules below) and renders `Verified-by: <tokens>`, comma-separated (order:
   `tests`, `review` or `review (stale)`, `scenario`, then a reserved `verify`
   slot — `verify` is added by 128-03; `none` alone), `Verified-at: <full
   sha>`, and, when given, `Verification-note: <one line>`. It also parses
   them back, from a record's frontmatter or from message lines. An unknown
   token, a qualifier on any token but `review` or any qualifier but
   `(stale)`, or `none` combined with another token, is a parse error that
   names the token.
2. **The slice's DONE transition writes the record.** After
   `workflow.py transition <spec> <slice> DONE` writes the status, it writes
   `<spec_dir>/verification/slice-NN-done.md` and runs
   `git add -- <record>`; it makes no commit. The frontmatter holds `slice`,
   `verified_by`, `verified_at` (HEAD at the transition), `verification_note`,
   `review_freshness` (each required pass → `fresh`, `stale` or `unbound`, from
   149-02's function), `tests` (129-01's result word, or `not-recorded`),
   `gate_bypassed` (the env vars this transition honoured; empty when none)
   and `done_at`. The body is the evidence rows, rendered as 149-01's Test plan
   renders them, with the tests row taken from 129-01's result. Tokens are
   computed before the status write. A refused transition writes nothing. A
   failed record write or `git add` prints one warning; the transition's
   result and exit code are unchanged. Re-entering DONE overwrites the record.
   Unrelated staged changes stay staged.
3. **The bug's DONE transition writes one too.** `bug.py transition <id> DONE`
   does the same with `<docs>/bugs/verification/bug-NNN-done.md`, `bug` in
   place of `slice`. Its required passes are the ones
   `validate_bug_evidence(path, "REVIEWED")` checks, read as they would be
   with the gate on. Bug review records are unbound (spec Non-goals), so
   `review_freshness` lists them as `unbound`. A bug record has no scenario
   table, so `scenario` is never earned.
4. **A reason can be given.** Both transitions accept
   `--verification-note TEXT`; a value containing a newline exits 2 before
   anything is written. When the stamp is `none` and no note was given, the
   transition prints
   `stamp: none, no note — add verification_note: to <record path>`. Its exit
   code is unchanged.
5. **land.py renders, never writes.** `land.py prepare` and `execute` write no
   record, no stamp line and no commit. In PR mode the Test plan (149-01) gains
   a `Verification records` list: one row per DONE record added in
   `origin/main...HEAD` (local `main` when `origin/main` is unavailable, as
   `_check_ff_viable` does,
   `skills/slice-land/land.py:1223`):
   `- <slice or bug>: <tokens | none: <note>> at <short sha>`, with
   `(stale at DONE: <passes>)` or `(tests: <result>)` when the record says so.
   `prepare` shows the same list in its readiness report. For a target slice
   that has a DONE record, the review-freshness row (149-02 AC5) reads the
   record (`as recorded at DONE, <short sha>`) instead of recomputing; a DONE
   slice without a record keeps 149-02's live check.
6. **`land.py stamps` lists stamps, read-only.**
   `land.py stamps [--since REF] [--limit N] [--unverified]` walks first-parent
   commits from HEAD (back to `REF`, or the last `N`, default 50), compares
   each with its first parent, and resolves, in this order:
   1. each DONE record added or modified → `<id>: <tokens>`, or
      `<id>: none: <note>`;
   2. each slice file or bug record whose frontmatter `status:` becomes `DONE`
      with no record added → `<id>: DONE, no record`;
   3. with no entry from 1–2, `Verified-by:` lines anywhere in the message
      (the last block wins) → the hand stamp;
   4. otherwise `unstamped`.

   It prints one line per commit:
   `<short sha> <subject> | <entries joined by "; ">`. `--unverified` keeps
   commits with a `none` entry, a `DONE, no record` entry, or `unstamped`. A
   malformed record or stamp prints `malformed <record path | stamp>
   (<reason>)`. Exit 0 on any readable history. It never writes.
7. **Hand stamps count.** A commit made by hand with `Verified-by: none` and a
   `Verification-note:` in its message shows as `none: <note>`, so a commit
   outside any slice can say why it wasn't verified.
8. **The stamp never gates.** No exit code of `workflow.py transition`,
   `bug.py transition`, `prepare` or `execute` depends on the stamp's value or
   on whether the record was written. A `none` slice proceeds exactly as
   today. Blocking is spec 125's question.
9. **Docs.** spec-workflow SKILL.md and bug-fix SKILL.md say DONE writes and
   stages the record and that it belongs in the commit with the status
   change; slice-land SKILL.md describes the PR-body record list and the
   query. `docs/workflow.md` and its scaffold template mention
   `land.py stamps --unverified` beside landing. Host packages are
   regenerated.

### Behavioral rules

| Rule | Operation/control | Actor | State/precondition | Outcome | Rationale | AC |
|------|-------------------|-------|--------------------|---------|-----------|----|
| BR-1 | `tests` token | DONE transition | 129-01's predicate returns `green` for the current code identity | present | A full run saw this code | AC1, AC2 |
| BR-2 | `tests` token | DONE transition | `red`, `stale`, `missing`, `no-runner` or `unknown`, or 129-01 not built | absent; the record names the result (`not-recorded` without 129-01) | Not evidence for this code | AC1, AC2 |
| BR-3 | `review` token | DONE transition | every pass in `required_passes("REVIEWED", flags)` plus `reconciliation` (a bug's required passes, for a bug) clears | `review` when none is `stale` (149-02); `review (stale)` when any is, and `review_freshness` names it | The review happened and passed; `(stale)` says the code moved after it (ADR-0083 open question 7) | AC1, AC2, AC3 |
| BR-4 | `review` token | DONE transition | a required pass is missing or not `pass` | absent | A skipped or failed review shows in history; staleness alone never withholds the token | AC1, AC2 |
| BR-5 | `review` token | DONE transition | required records clear but are unbound (recorded before 149-02, or a bug's) | present; the record marks them unbound | Same as today's gate (ADR-0083 open question 5) | AC1, AC3 |
| BR-6 | `scenario` token | slice DONE transition | at least one parsed step and every step `pass` (149-01 AC4) | present | Runtime evidence was recorded | AC1 |
| BR-7 | `verify` token | — | any | not emitted by this slice; accepted by the parser | ADR-0073 point 5 defines what earns it (a scenario `Produced via:` the verify skill, every step `pass`, revision equal to `Verified-at`); 128-03 adds the rule to this renderer | AC1 |
| BR-8 | `none` | DONE transition | no token earned | `Verified-by: none`, alone | Absence is recorded, not implied | AC1 |
| BR-9 | gate bypass | DONE transition | the transition honours `JIG_REVIEW_EVIDENCE_GATE=0` | `gate_bypassed` names it; tokens follow BR-1–8 | A bypass leaves a trace in history, not only in a local log | AC2, AC3 |
| BR-10 | DONE transition | `workflow.py` / `bug.py` | stamp is `none`, or the record write fails | same refusals, result and exit code as today | The stamp is a record, not a gate | AC8 |
| BR-11 | freshness at land time | `land.py` | the target slice has a DONE record | reads the record's `review_freshness`; does not recompute | A later sibling slice's edit doesn't make this slice stale | AC5 |

**Edge cases to cover explicitly:**
- A squash commit that carries three slices' records shows three entries (the
  #252 shape), and the PR body lists three records.
- Slice 01 reaches DONE fresh; slice 02 on the same branch then edits a file
  in slice 01's deliverables and reaches DONE fresh. `land.py prepare` for
  either slice reports both fresh, as recorded; `check-reviews` for slice 01
  reports it stale.
- A commit that moves two slices to DONE but adds one record shows one entry
  and one `DONE, no record`.
- A squash-shaped message with hand stamp lines (PR body with stamp lines,
  then `---------`, then a `Co-authored-by:` paragraph) and no record resolves
  to the hand stamp (rule 3).
- A merge commit shows the records its merged branch added.
- A fast-forward landing of three commits, the last adding the record: the
  last is stamped, the two before it `unstamped`.
- A release-bot commit with no stamp shows `unstamped`.
- `JIG_REVIEW_EVIDENCE_GATE=0` with no review records: `Verified-by: none`,
  and `gate_bypassed` names the variable.
- Compliance and craft records fresh, arch record stale at DONE:
  `Verified-by: review (stale)`, `review_freshness` names `arch`, and
  `land.py stamps --unverified` does not list the commit.
- `Verified-by: tests (stale)` and `Verified-by: review (old)` are parse
  errors that name the token.
- A record write that fails (read-only directory) warns; the slice is still
  DONE, and the query later shows `DONE, no record`.
- Staged, unrelated changes are still staged after the transition, and
  nothing is committed.
- A commit that only edits an existing record is read by rule 1. The test
  pins this so a change to the rule is deliberate.

**Out of scope:** editing an already-open PR's description (ADR-0083 open
question 4, superseded); amending the tip (open question 2, moot: no landing
commit); binding bug review records (spec Non-goals); DONE flips inside a
legacy single-file `spec.md` (rule 2 reads slice files and bug records only).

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
- [ ] Primer hygiene per spec 025-01 rule: if this slice closes the spec,
      compress the Active-specs entry; otherwise leave it.

**Anti-horizontal-phasing check:** after this slice, `land.py stamps
--unverified` lists every commit on `main` that closed a slice or bug with
`none` or without a record, and every commit outside any slice with no stamp,
with the reason when one was given.

### Deviation log (after reconciliation)

The original slice is preserved above. Implementation notes:

_TBD — not yet implemented (recorded, not built)._

### Reconciliation sweep

Record the drift-prone surfaces checked during reconciliation. The transition
gate only requires this subsection to exist; the reconciliation reviewer judges
whether coverage and rationales are honest.

| Artifact | Disposition | Rationale |
|----------|-------------|-----------|
| `skills/spec-workflow/SKILL.md` | `updated` | _TBD — DONE writes and stages the record (AC9)._ |
| `skills/bug-fix/SKILL.md` | `updated` | _TBD — bug DONE writes and stages the record (AC9)._ |
| `skills/slice-land/SKILL.md` | `updated` | _TBD — PR-body record list and the query (AC9)._ |
| `docs/workflow.md` + `templates/docs/workflow.md.template` | `updated` | _TBD — `land.py stamps --unverified` beside landing._ |
| `docs/architecture.md` | `updated` | _TBD — the stamp module, the DONE records, and land.py as reader only._ |
| `docs/memory/glossary.md` | `updated` | _TBD — candidate term "Verification stamp"._ |
| Host packages (`build_host_packages.py`) | `updated` | _TBD — regenerate._ |
| `docs/specs/README.md` | `updated` | _TBD — regenerate by `workflow.py status-board` at close._ |
| Primer surfaces: `CLAUDE.md` / `AGENTS.md` / scaffold templates | `no-op` | _TBD — compress the entry if this slice closes the spec._ |
