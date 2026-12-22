---
status: DRAFT
skill: slice-land
use_cases: [UC-6, UC-7]
---

<!-- jig self-defining vocabulary (soft, forward-only): expand each acronym on first use and link the term to docs/memory/glossary.md (or jig's lexicon). See docs/workflow.md "Self-defining vocabulary". -->

# Spec 149: Commit-bound verification evidence

> Implements [ADR-0083](../../decisions/adr-0083-commit-bound-verification-evidence.md) (Proposed). Investigation record: [R-002](../../research/R-002-claude-code-verification-assessment.md). **Status: recorded, not yet built** — the ADR must be Accepted before 149-01 moves past DRAFT.
>
> Reserved on 2026-11-21 via `workflow.py new --no-push` (local provisional; the
> number is not yet on `origin/main`).

## Overview

The Claude Code team's verification post makes two points this spec takes up:
"A passing review on an out-of-date commit means nothing.", and every commit is
stamped with how it was verified, where the stamp "even includes "none" so we
can query for commits that weren't verified."

jig falls short of both in three places (details and citations in ADR-0083's
Context):

1. **The PR body ticks boxes it didn't check.** `land.py` writes "All ACs pass
   (full suite green)", "Reviewed by `reviewer` subagent" and "Reconciliation
   review pass" as `[x]` lines into every PR body
   (`skills/slice-land/land.py:757-760`), even when its own readiness report
   says the tests were `NOT RUN`.
2. **Review records don't say what was reviewed.** A verdict file has
   `reviewed_at` but no commit and no deliverable identity
   (`skills/_common/review_evidence.py:79`), so a `pass` keeps clearing after
   the code it judged has changed. Only the review back-edge case is caught
   (bug 039).
3. **Nothing records whether a slice was verified when it closed.** No
   transition and no `land.py` step writes a stamp; a slice or bug closed
   through a bypassed gate looks like any other in history.

### Decisions (from ADR-0083)

- **D1 — Render, don't assert.** Every Test plan row comes from evidence or
  says `NOT RUN` / `NOT RECORDED`.
- **D2 — Bind reviews to content.** Records carry `reviewed_commit` (where to
  look, while it resolves) and each deliverable's hash with their digest
  (what decides freshness, and which paths changed). The prompt builder saves
  the deliverable list; `record-review` takes the hashes and HEAD when it
  writes the record (ADR-0083 open question 7). Spec 118's worked example is
  the digest shape, with git blob ids as the per-file hashes so working-tree
  and repository reads agree. `fresh` covers the listed paths only; the list
  is typed by hand and can leave out the slice's own files (A11), which the
  prompt builder prints as `not in list:`.
- **D3 — Report staleness; don't gate it here.** Enforcement is spec 125's
  per-gate `off`/`enforce` modes. This spec adds no env var or mode switch. A pass
  that is stale at DONE stamps `review (stale)`; freshness never removes the
  token. Land time (`land.py prepare` and the PR body when slice-land is run,
  else `land.py stamps` after the merge) recomputes: a path changed after
  DONE is covered only by a later DONE record on the branch that lists it
  with its current hash; else, when `main`'s blob for it moved since the
  DONE-time merge-base, it is reported `main changed concurrently`, and
  otherwise `changed after DONE` (ADR-0083 decision 2).
- **D4 — Stamp every slice and bug at DONE, `none` included.**
  `workflow.py transition … DONE` and `bug.py transition … DONE` write an
  in-tree record and stage it. `land.py` writes no stamp and makes no commit:
  it lists the records a branch carries in the PR body, and `land.py stamps`
  queries them read-only. Hand `Verified-by:` lines still stamp a commit
  outside any slice (ADR-0083 option H-7). Beside a slice's stamp,
  `unlisted:` names the paths the branch changed outside the specs tree that
  no bound record lists; it is reported, never gated (ADR-0083 decision 2).

### Relation to deferred work

- `docs/refinement-todo.md`, "Decision: Code-staleness hard-gating for review
  evidence" (trigger: "First incident where stale-but-passing evidence lets a
  materially-changed slice transition to `REVIEWED`/`DONE` without re-review.
  Until then, staleness is at most a `check-reviews` warning, not a gate.").
  149-02 builds that interim warning, which was never built
  (`skills/independent-review/SKILL.md:444-446`), using a content digest rather
  than the git-log/mtime reuse the entry suggests (that machinery is
  day-granular: `skills/spec-workflow/workflow.py:3163-3180`). It does not
  fire or replace the trigger. Hard gating still waits for it, and would go
  through spec 125.
- ADR-0014 Scope names the same deferral. ADR-0014 is extended, not amended.

### Non-goals

- A commit gate (unowned — spec 125 supplies modes only; see R-002 open
  questions), or any other blocking on verification (spec 125).
- The `verify` skill and what earns the `verify` token (spec 128).
- Running tests before review (spec 129).
- Binding bug-record evidence. The bug craft and security passes don't go
  through a `review.py` prompt builder (`skills/bug-fix/SKILL.md:343-358`), so
  only `bug-review` could be bound; a half-bound record would mislead. Bug
  fixes still get a stamp at `bug.py transition … DONE` (149-03; ADR-0083
  open question 3, resolved); their review rows show as unbound.
- Stamp lines written by jig into commit messages or PR bodies, and a landing
  commit (ADR-0083 ruled out H-4 as land.py's mirror, and H-5/H-6).
- CI wiring.

### Related drafts

Spec 125 / ADR-0070 (modes) is where 149-02's report and any "unverified
landing" check would become enforcing. Spec 126 (reviewer recall) can use
`land.py stamps` to see how reverted commits were verified. Spec 127 /
ADR-0072 also adds an optional verdict-record field (`review_rules:`); both
extend ADR-0014 §2 the way `substrate:` did. Spec 128 / ADR-0073 defines what
earns `verify` (ADR-0073 point 5). Spec 129 moves the test run before review; that run is on an
earlier commit than the landing, so 149-01 does not substitute it for its own
run. 149-03 reads 129-01's recorded full run at DONE for the `tests` token
(ADR-0083 open question 6). servo spec 046 binds servo's evaluation evidence the same way. PR #230's
fix-evidence separation (clause 3) keys green evidence to the fix revision,
which is compatible.

## Assumptions

- **A1 — `land.py` already knows the test result; the PR body ignores it
  (grounded).** `check_tests` returns `green`/`red`/`warn`/`could_not_run`/
  `not_run` (`land.py:322-367`); `prepare` computes it (`:1036`) but calls
  `render_pr_body` without it (`:1105`); `execute --mode pr` rebuilds the body
  without checks (`:1594`).
- **A2 — `land.py` creates no commits, and 149 keeps it that way (grounded).**
  Direct mode pushes `<branch>:main` (`:1511`); PR mode pushes and opens the
  PR (`:1601-1607`). 149-03's record is written by the DONE transitions, which
  commit nothing either (`skills/spec-workflow/workflow.py:1936-1938`;
  `skills/bug-fix/bug.py:1042-1043`); it rides in the author's commit.
- **A3 — jig's own `main` is squash-merged with the PR description as the
  message, and no description is `render_pr_body`'s (grounded).** `87610a9` and
  `1ccd3cd`; no merge commits in the fetched history. Branch-commit trailers
  other than `Co-authored-by:` don't survive (PR #230's `05d123f` carries
  `Claude-Session:`, no squash commit does). `git interpret-trailers --parse`
  on the squash shape returns only `Co-authored-by` (git 2.43).
- **A4 — record-review can't recover deliverables from `prompt_source`
  (grounded).** It is free text, abbreviated in practice (`… <6
  deliverables>` in spec 122's records), and `record-review` takes no
  deliverable paths (`skills/independent-review/review.py:2740-2820`). A
  prompt-time sidecar carrying the list is needed; `record-review` hashes the
  listed files when it writes the record (`review.py:2344`). The candidates
  sidecar is the precedent (`skills/_common/candidate_sidecar.py`, consumed
  at `review.py:895`).
- **A5 — anything under `reviews/` named `slice-NN-*.md` is read as a verdict
  (grounded).** `review.py:2379-2383` globs that pattern, so the DONE record
  lives in `verification/`, the per-spec evidence directory spec 118 uses.
- **A6 — other GitHub merge settings (not probed).** Squash with "commit
  messages" or "blank", and rebase merges, were not exercised. The in-tree
  record is what keeps the stamp across them (ADR-0083 Assumptions).
- **A7 — work lands in squash PRs that carry several slices or bugs, each
  already DONE in that commit, not through `land.py execute` (grounded).** Of
  the 51 first-parent commits a shallow clone shows, 26 are squash PRs (9
  close 22 slices, 7 of them more than one; 11 close 13 bugs), 11 are
  release-please commits and 14 are direct commits; none has
  `render_pr_body`'s or `_pr_title`'s shape. Full classification in ADR-0083
  Assumptions. So 149-03 writes the stamp where every slice and bug passes:
  its DONE transition.
- **A8 — `tdd.py run` records nothing; spec 129-01 adds the record (not
  built).** 149-03's `tests` token reads 129-01's `.jig/last-test-run.json`
  through its predicate (129-01 AC1–3). Without it every DONE record says
  `tests: NOT RECORDED`.
- **A9 — deliverables change after a pass in normal work (grounded on
  spec 122).** All three of its slices changed deliverables after a pass
  returned; 122-01 before recording (deviation 2) and again during
  reconciliation, after its records (deviations 3 and 8). So the digest is
  taken at `record-review`, and a pass that is stale at DONE keeps the token
  as `review (stale)`. The rate is a kill criterion in ADR-0083, not probed
  beyond spec 122.
- **A10 — branches change after DONE, and branch SHAs leave `main`
  (grounded).** 7 of the 9 slice PRs have commits after their last DONE
  flip; 2 edit a slice's code (lint fixes), 2 merge `main` (a lower bound:
  a squash brings main's edits in with no branch commit); in spec 116 a
  later slice's own reviewed edit to an earlier slice's file was missing
  from its list (A11). Merged branches are deleted, and the remote keeps only
  `refs/pull/N/head`, which a clone doesn't fetch by default (ADR-0083
  Context). So land time recomputes freshness, records keep a hash per
  deliverable rather than relying on `reviewed_commit` to show what changed,
  and DONE records keep each path's merge-base blob so main's edits aren't
  blamed on the slice.
- **A11 — hand-typed deliverable lists often leave out the slice's own files
  (grounded).** Of 28 compliance records with full-path lists, 10 could be
  matched to their PR's commits before DONE; 5 of those leave out a skill,
  code or test file the slice changed (041-02, 085-01, 116-01, 116-02, 121-02), 3 of them
  one the review records or sweep show was reviewed. 15 of the 28 also leave
  out docs outside the specs tree and 5 leave out `hosts/` copies (ADR-0083
  Assumptions). So `fresh` covers listed paths only, and 149-03 reports the
  rest as `unlisted`.

## Decomposition

SPIDR (Spike / Paths / Interfaces / Data / Rules), three vertical slices in
build order:

- **149-01 (Rules):** the PR body's Test plan renders real evidence. Usable
  alone: the next PR opened with slice-land stops claiming checks it didn't
  make.
- **149-02 (Data):** review records bind to the deliverables they judged, and
  stale ones are reported at the transitions, in `check-reviews` and in
  `land.py prepare`. Comes before the stamp so the
  stamp can mark stale review evidence as `review (stale)`.
- **149-03 (Interfaces):** each slice and bug writes a stamp at DONE, `none`
  included, with the paths no bound record lists; the PR body lists the
  records a branch carries; `land.py stamps` lists unverified commits.

No spike: every surface involved was probed (Assumptions), including how work
reaches `main` (A7). Per-commit trailers, git notes, a land-time record and a
PR-keyed record were weighed and rejected in ADR-0083.

## Slices

- [149-01 — honest-test-plan](slice-01-honest-test-plan.md) — PR body Test plan rows come from the test run, the recorded verdicts, and the scenario outcomes.
- [149-02 — review-freshness](slice-02-review-freshness.md) — verdict records carry the reviewed commit and a deliverable digest; stale evidence is reported, not gated.
- [149-03 — verified-by-stamp](slice-03-verified-by-stamp.md) — a record written at each slice's and bug's DONE, with `none` as a value, listed in the PR body and queried by `land.py stamps`.
