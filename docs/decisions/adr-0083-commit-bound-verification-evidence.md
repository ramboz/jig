---
status: Proposed
dependencies: [adr-0014]
last_verified: 2026-12-21
frame_review: true
---

# ADR-0083: Verification evidence is bound to a commit, and none is a recorded value

## Status

Proposed (2026-11-21)

## Context

Review verdicts bind to the deliverable bytes on disk when they are recorded, and every slice and bug records how it was verified when it reaches DONE, `none` included.

[R-002](../research/R-002-claude-code-verification-assessment.md) reads the
Claude Code team's verification post against jig. Two of its practices are the
subject here (R-002 items 9 and 11): "A passing review on an out-of-date commit
means nothing.", and "we stamp each commit with how it was verified. The stamp
even includes "none" so we can query for commits that weren't verified." A
commit can carry an explanation of why it wasn't verified instead.

What jig records today (probed 2026-11-21 on `87610a9` plus the reservation
commits of branch `ccr-8cc8a4fd-rgnriz`; line numbers re-checked 2026-12-21 on
`ec61f66`):

1. **The PR body states checks it didn't make.** `render_pr_body`
   (`skills/slice-land/land.py:742`) ends every body with three ticked lines,
   "All ACs pass (full suite green)", "Reviewed by `reviewer` subagent" and
   "Reconciliation review pass" (`land.py:757-760`), whatever the readiness
   checks found. `prepare` runs the tests (`land.py:1036`) but does not pass the
   result to the body (`land.py:1105`), and `execute --mode pr` rebuilds the
   body with no check results at all (`land.py:1594`). A readiness report that
   says `Tests: NOT RUN` (`land.py:574-578`) still yields a body that says
   "full suite green". The slice-land skill calls the lines placeholders
   (`skills/slice-land/SKILL.md:263-267`).
2. **Review records say when, not what.** A verdict file carries `slice`,
   `pass`, `verdict`, `reviewer`, `reviewed_at`, `prompt_source`
   ([ADR-0014](./adr-0014-review-evidence-model.md) §2;
   `skills/_common/review_evidence.py:79`), overwritten per (slice, pass)
   (§4). Nothing names the commit or the bytes the reviewer saw.
   `prompt_source` is free text and abbreviated in practice
   (`docs/specs/122-arch-pass-escalation-and-rounds/reviews/slice-01-compliance.md`:
   `… 122-01 <6 deliverables>`), so the deliverable list can't be recovered
   from it.
3. **Staleness is a named deferral, narrowed once.** `docs/refinement-todo.md`,
   "Decision: Code-staleness hard-gating for review evidence": "It does NOT
   detect *stale-but-passing* evidence — a `pass` artifact whose `reviewed_at`
   predates a later change to the slice's deliverable." Its trigger: "First
   incident where stale-but-passing evidence lets a materially-changed slice
   transition to `REVIEWED`/`DONE` without re-review. Until then, staleness is
   at most a `check-reviews` warning, not a gate." Bug 039 gated the back-edge
   case: a review back-edge stamps `review_reopened_at` and older verdicts stop
   clearing (`review_evidence.py:123`, `:146`; ADR-0014 Amendments
   2026-10-04). The general case, a deliverable changed after a `pass` with no
   back-edge, is still invisible, and the promised warning was never built
   (`skills/independent-review/SKILL.md:444-446`: "deliberately NOT checked").
4. **Bug records carry days, not commits.** `bug.py` stamps
   `red_confirmed_at` / `green_confirmed_at` with a date
   (`skills/bug-fix/bug.py:969`, `:1008`).
5. **One place already binds evidence to code.** Spec 118's worked example
   records `code_revision` (`git rev-parse HEAD`) and a `runtime-sha256:`
   digest over a sorted per-file manifest of the exercised sources, which
   covers uncommitted edits
   (`skills/spec-workflow/worked-example-behavioral-verification.md:45-60`).
   It is an example in prose, not a shared helper.
6. **Bypasses leave only a local trace.** Spec 078 writes `gate_bypassed`
   events to `.claude/skill-usage.jsonl`
   (`skills/_common/gate_telemetry.py:24`), which is gitignored
   (`.gitignore:1`). A slice landed with `JIG_REVIEW_EVIDENCE_GATE=0` leaves
   nothing in the repository's history.
7. **No jig helper marks a commit.** No trailer, no git note, no git hook
   (jig's hooks are host hooks, `hooks/hooks.json`). `land.py` creates no
   commits: direct mode pushes `<branch>:main` (`land.py:1511`); PR mode pushes
   and runs `gh pr create` (`land.py:1601-1607`). `bug.py` commits only its
   reservation (`bug.py:411`); bug fixes are committed by hand and landed with
   slice-land only "if a formal landing checklist helps"
   (`skills/bug-fix/SKILL.md:375-382`). The DONE transitions commit nothing
   either: they write the slice or bug file and stop
   (`skills/spec-workflow/workflow.py:1919`, `:1936-1938`; `bug.py:1042-1043`).

How commits reach jig's own `main` constrains where a stamp can live
(probed on the fetched history):

- **Squash merges, PR description as the message.** No merge commits in the
  fetched history; each PR is one `(#NNN)` commit whose body is the PR
  description, followed by GitHub's `---------` line and the consolidated
  `Co-authored-by:` paragraph (`87610a9`, `1ccd3cd`).
- **Branch-commit trailers don't survive.** PR #230's branch commits carry
  `Claude-Session:` trailers (`05d123f`); no squash commit on `main` does.
- **A stamp in the description is not a git trailer after the squash.**
  `git interpret-trailers --parse` on that message shape returns only
  `Co-authored-by` (git 2.43), because GitHub's paragraph is the last one. A
  query has to read message lines, not `%(trailers)`.
- **No landing visibly came through `land.py execute`, and most PRs carry
  several slices.** None of the 51 first-parent commits visible here has
  `render_pr_body`'s layout or `_pr_title`'s title, and 7 of the 9 PRs that
  close spec slices carry two to six of them. Full classification under
  Assumptions. The first draft of this ADR read `87610a9`'s body as "rewritten
  by hand" and keyed the stamp to `land.py execute` without testing whether
  `execute` ran at all.

## Decision Options Considered

Two questions: what a review record is bound to (**identity**), and where a
slice's stamp lives (**home**).

### Identity

#### Option I-1: Status quo, `reviewed_at` only
- **Pros:** Nothing to build. Bug 039's back-edge rule already covers the case
  where the lifecycle itself reopens review.
- **Cons:** A `pass` outlives any later edit that takes no back-edge, and the
  record can't say what was reviewed.

#### Option I-2: Commit SHA only
- **Pros:** One field; `git diff <sha>` shows what changed since.
- **Cons:** Rebase, amend and squash change SHAs without changing content, so a
  SHA comparison calls fresh evidence stale. Reviewers usually review an
  uncommitted tree mid-slice, which a SHA doesn't cover.

#### Option I-3: Last-change date (the reuse the refinement entry suggests)
- **Pros:** Existing code (`workflow.py stale`).
- **Cons:** `_file_modified_iso` returns a day (`git log -1 --format=%cs`,
  `skills/spec-workflow/workflow.py:3163-3180`); reviews and fixes happen the
  same day. Blind to uncommitted edits.

#### Option I-4: Content digest of the deliverables, commit as provenance
Spec 118's shape: a `sha256:` over a sorted manifest of per-file hashes of the
working-tree bytes, plus the HEAD commit.
- **Pros:** Content-exact; unaffected by rebase, squash or amend; covers
  uncommitted edits. The commit still tells a person where to look.
- **Cons:** The record must list its deliverables. Files the lifecycle edits
  (the slice file, the review records) must be left out or every record looks
  stale. When the digest is taken decides what it covers. jig's order is
  "address findings, then record" (`skills/spec-workflow/SKILL.md:719-727`),
  so a digest taken when the prompt is built calls nearly every addressed
  finding stale; one taken at `record-review` includes those fixes, which no
  reviewer read.

### Home

#### Option H-1: Status quo, no stamp
- **Pros:** No history change.
- **Cons:** "Which commits weren't verified" has no answer; bypassed landings
  look like any other.

#### Option H-2: A trailer on every commit
- **Pros:** The post's literal shape.
- **Cons:** Dropped by jig's squash merges (probed). jig doesn't create the
  agent's commits and ships no git hooks. Mid-slice commits have no evidence
  to stamp yet.

#### Option H-3: git notes (`refs/notes/…`)
- **Pros:** No change to history; attaches to any commit after the fact.
- **Cons:** Not pushed or fetched by default; GitHub doesn't show them; keyed
  to SHAs, so lost on GitHub's squash and rebase merges.

#### Option H-4: Stamp lines in the landing unit's message only
The PR body for squash merges, a stamp commit at the branch tip otherwise.
- **Pros:** Visible in `git log`. Anyone can write one by hand on any commit.
- **Cons:** None of jig's merged PR bodies is `render_pr_body`'s (probed), so
  lines land.py writes there survive only if the author keeps them;
  squash-message settings vary.

#### Option H-5: An in-tree record written by `land.py execute`
A small file per landed slice, written and committed by `land.py execute`,
e.g. `<docs>/specs/NNN-slug/verification/slice-NN-landing.md`.
- **Pros:** It is content, so it survives every merge strategy and any PR body
  edit. Direct-mode landings, which have no PR body, get a record at all.
- **Cons:** Keyed to a step jig's own landings don't visibly take (probed).
  One `execute` call opens one PR for one slice (`land.py:1564-1607`) and the
  merge happens later in the GitHub UI (`land.py:1660-1664`), so a PR that
  carries three slices gets at most one record. Bugs and direct commits never
  pass through it. Adds a commit per landing. Not visible in `git log`.

#### Option H-6: H-5 as the durable copy, mirrored as message lines by one renderer
- **Pros:** H-5's survival plus H-4's visibility, and hand stamps on commits
  outside any slice still work.
- **Cons:** H-5's key. Two copies, kept equal by rendering both from one
  function; a hand edit can make them differ.

#### Option H-7: An in-tree record written at the DONE transition, read by land.py
`workflow.py transition … DONE` writes
`<docs>/specs/NNN-slug/verification/slice-NN-done.md`; `bug.py transition …
DONE` writes `<docs>/bugs/verification/bug-NNN-done.md`. land.py writes
nothing and renders the records a branch carries.
- **Pros:** Every slice and bug passes its DONE transition, whatever PR
  carries it: all 22 slices and 13 bugs in the probe were DONE in the commit
  that carried their work. Content, so it survives any merge. The transition
  knows whether it is honouring a gate bypass. One copy. No extra commit: the
  record rides in the commit that carries the status change.
- **Cons:** Written before the final commit, so `Verified-at` names the commit
  the work sits on, plus uncommitted changes. A status edited by hand skips
  it. The author must commit the new file (the transition stages it). The
  `tests` token needs a recorded full test run, which only spec 129-01
  provides. On a fast-forward or rebase landing, the branch commits before the
  one that adds the record have no stamp.

#### Option H-8: A record keyed to the PR, the branch or the spec
- **Pros:** Matches the landing unit directly.
- **Cons:** Nothing writes it: a PR record needs a step run at PR time, which
  is what the probe found missing. A PR has no number before it is opened, and
  the branch is gone after the squash. A spec lands across several PRs
  (spec 113 in #219 and #220), and bugs have no spec.

**Ruling.** H-7. H-5 and H-6 are out: keyed to `land.py execute`, which no
probed landing visibly used and which records one slice per PR. H-8 is out for
want of a writer. H-2 and H-3 stay out (squash drops trailers; notes don't
travel). H-4 is out as land.py's mirror: a machine-readable copy in the PR body
would be a second copy that land.py rarely writes and the author can drop; the
PR body gets readable rows instead (decision 3). H-4 by hand stays:
`Verified-by:` lines typed into a commit message still stamp a commit outside
any slice.

## Recommended Decision

**I-4 for identity, H-7 for home.**

1. **Review records bind to content, taken when the verdict is recorded.**
   `record-review` takes no deliverable paths (its arguments,
   `skills/independent-review/review.py:2740-2820`), so the prompt builders
   that take them save the deliverable list in a sidecar when the prompt is
   built. When `record-review` writes the record (`review.py:2344`), it reads
   that list, hashes those files as they are on disk then, reads HEAD, and
   writes `reviewed_commit`, `deliverable_digest` and `deliverables`. It
   already consumes the candidates sidecar at the same point
   (`review.py:895`). The digest is spec 118's shape. Recording time is the
   owner's choice (Open question 7): fixes made after the reviewer answers
   and before the record (jig's documented order) stay fresh. The slice's own
   `spec.md` and slice file and anything under `reviews/` are excluded,
   because the lifecycle edits them. ADR-0014's required fields and §3 gate
   rule are unchanged; a record without the new fields is **unbound**.
2. **Freshness is reported, not gated.** Each bound record is `fresh` or
   `stale`; a stale one names `git diff <reviewed_commit> -- <deliverables>` as
   the way to see what changed. `check-reviews`, `workflow.py transition`,
   `land.py prepare` and the PR body show it; no exit code changes, and
   freshness never removes a stamp token: a pass that is stale at DONE
   stamps `review (stale)` (decision 4). Making freshness block is a mode
   decision for [ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md)
   (observe, then enforce). This ADR adds no env var or mode switch, and the
   refinement entry's trigger still decides whether hard gating is warranted.
   **Each slice is judged at its own DONE.** The DONE transition checks the
   slice's records against their own deliverables and keeps the result in the
   DONE record. Land time reads that result and does not recompute it, so when
   a later slice on the same branch edits a shared file, the earlier slice is
   not reported stale in the PR body or the stamp; the edit is the later
   slice's, and its own record covers it. `check-reviews` stays the live view.
   **What `fresh` and `stale` say.** `fresh` means no deliverable byte changed
   after the verdict was recorded. It does not mean a reviewer read every
   byte: a fix made between the reviewer's answer and the record is inside
   the digest, and only the deviation log says so (spec 122-01 deviation 2:
   "Added after those verdicts and before recording them",
   `docs/specs/122-arch-pass-escalation-and-rounds/slice-01-escalate-stops-the-slice.md:124-125`).
   `stale` means a deliverable changed after the record, typically a fix made
   during reconciliation (122-01 deviations 3 and 8, `:134-139`, `:178-180`).
   It names the pass, and the diff hint shows the change, plus any edit that
   was already uncommitted when the verdict was recorded (`reviewed_commit` is
   HEAD, not the tree). It does not say whether the change matters, or
   whether a later pass read it: 122-01's reconciliation reviewer read those
   changes (`docs/specs/122-arch-pass-escalation-and-rounds/reviews/slice-01-reconciliation.md:17`),
   and its earlier records would still read stale.
3. **Landing evidence is rendered, never asserted.** The PR body's Test plan
   derives each row from evidence: the test run with the commit it ran on, one
   row per required review pass, the verification scenario's outcomes. What
   wasn't checked says `NOT RUN` or `NOT RECORDED`. When the branch carries
   several slices or bugs, the body also lists each one's DONE record.
4. **Every slice and bug carries a stamp from its DONE transition, and `none`
   is a value.** The vocabulary is closed:
   `Verified-by: tests | review | scenario | verify | none`, comma-separated.
   `review` alone takes one qualifier, written `review (stale)`. `none` stands
   alone; `verify` is reserved for the verify skill
   ([ADR-0073](./adr-0073-repo-verify-skill-contract.md)) and not emitted until
   that defines its evidence. `Verified-at: <sha>` names HEAD at the DONE
   transition; the evidence describes that commit plus the uncommitted changes
   the digests and the test run's identity cover. `Verification-note: <one
   line>` is the optional explanation.
   - **Where.** `workflow.py transition … DONE` and `bug.py transition … DONE`
     write the record (option H-7's paths) after the status write succeeds,
     stage it with `git add`, and commit nothing, so it lands in the commit
     that carries the status change. A failed write warns and never fails the
     transition. Re-entering DONE overwrites the record, as ADR-0014 §4 does
     for verdicts.
   - **Tokens.** `tests` when spec 129-01's recorded full run is `green` for
     the current code identity at DONE; until 129-01 is built there is no such
     record and the stamp says `tests: NOT RECORDED`. `review` when every
     required pass clears and none is stale; `review (stale)` when every
     required pass clears and at least one is stale at DONE, so a routine
     post-review fix keeps the evidence and shows that the code moved after
     it. Only a missing or non-`pass` required pass withholds the token;
     freshness never does. `scenario` when the slice's
     verification scenario passes (149-01's rule; bug records have none). A
     gate bypass the transition honoured is named in the record.
   - **land.py writes no stamp and makes no commit.** It renders the records.
     There is no `Verified-commits:` count: when a slice spans several commits
     and a PR carries several slices, no single commit marks a landing. On a
     squash, which is every jig PR probed, the PR's commit carries every record
     it adds.
   - **Hand stamps.** `Verified-by:` lines in a commit message stamp a commit
     outside any slice.
5. **One read-only query.** `land.py stamps` lists first-parent commits with,
   for each, the DONE records it adds (one entry per slice or bug),
   `DONE, no record` for a slice or bug it moves to DONE without one, else a
   hand stamp from its message (matched anywhere in the body, because
   GitHub's squash leaves lines outside git's trailer block), else
   `unstamped`.
6. **The stamp is a record, not a gate.** A `none` slice proceeds exactly as
   today. Blocking commits or landings that lack verification is ADR-0070's
   question.

**Relationship to other decisions.**

- **Extends [ADR-0014](./adr-0014-review-evidence-model.md).** Adds optional
  §2 fields; §3 (only `pass` clears) and §4 (overwrite in place) are
  unchanged. It builds the interim warning ADR-0014's Scope and the refinement
  entry describe ("at most a validator warning"), using a digest instead of
  the git-log/mtime reuse they suggest. ADR-0014's text is not amended here;
  pointing its Scope at this ADR would need owner approval (ADR-0010,
  spec 102). Not a supersession.
- **Bug 039's amendment to ADR-0014 stays as is.** The back-edge rule still
  gates; digest freshness is a separate, report-only check.
- **[ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md) (Proposed,
  spec 125)** owns modes. Freshness, and any "unverified landing" check, are
  candidates for its observe mode.
- **[ADR-0073](./adr-0073-repo-verify-skill-contract.md) (Proposed, spec 128)**
  defines what earns the `verify` token.
- **Spec 129-01** (green tests before review, DRAFT) adds the recorded full
  test run the `tests` token reads (Open question 6).
- **[ADR-0011](./adr-0011-spec-gate-model.md)**: consistent. Both mechanisms
  are deliberateness signals; neither claims to be a control.
- **Spec 078 (gate-bypass telemetry)**: complementary. Telemetry counts
  bypasses locally; the stamp leaves the result in shared history.
- **PR #230's fix-evidence separation** (clause 3, "green is new evidence on
  the fix revision"): compatible; both key evidence to a revision.
- **servo spec 046** (commit-bound evaluation evidence) is the same idea for
  servo's run state; the digest shape is offered, not imposed.

## Consequences

**Becomes easier:**
- A PR body or DONE record can be read at face value: a tick means a recorded
  check.
- "Which commits on `main` weren't verified, and why" is one command.
- A slice or bug closed through a bypassed gate shows the bypass, and the
  evidence it lacked, in history, not only in a local log, whatever PR
  carried it.
- Review evidence that predates a later edit shows up before DONE.

**Becomes harder:**
- Every DONE adds one small file, staged for the commit that carries the
  status change. Left out of that commit, the query shows `DONE, no record`.
- A deliverable edited after its verdict is recorded, usually a
  reconciliation fix, makes that slice's stamp `review (stale)`. The
  qualifier is information; re-running and re-recording the pass clears it
  (Open questions 1 and 7).
- A fix made after the reviewer answers and before the record is covered by
  the digest without being reviewed. Only the deviation log shows it
  (Open question 8).
- Earning `tests` takes a full run after the last edit outside the specs tree,
  so a doc fix made during reconciliation, with no run after it, leaves
  `tests` out.
- Prompt builders write one more transient sidecar per (slice, pass),
  gitignored like `reviews/.candidates/` (`.gitignore:47-51`).
- On a fast-forward or rebase landing, the branch commits before the one that
  adds a record show `unstamped`.

## Assumptions

- **Work lands in squash-merged PRs that carry any number of slices or bugs,
  each already DONE in that commit, and not through `land.py execute`
  (probed 2026-12-21).** The clone is shallow: `git log --first-parent
  origin/main` shows 51 commits, `bde6a0e` (#256, 2026-12-21) back to
  `eebd907` (2026-08-27). Of those:
  - **26 squash-merged PRs.** 9 close spec slices, 22 in all; 7 of the 9 carry
    more than one (#219 six; #220 and #252 three; #234, #247, #257 and #258
    two), and only #241 and #246 carry one. 11 close bugs, 13 in all (#222 and
    #261 carry two each). 6 close neither (#212, #214, #229, #256, #259,
    #260).
  - **11 release-please commits** (`chore(main): release …`, by
    `github-actions[bot]`).
  - **14 direct commits to `main`:** 6 reservations (`946c00e`, `d2d9189`, …)
    and 8 other docs commits.
  - **None has land.py's shape.** No body has `render_pr_body`'s `# Slice` /
    `## Context` / "Generated by jig slice-land" lines (`land.py:742-762`),
    and no title is `_pr_title`'s output for a slice it closes
    (`land.py:721-723`; the closest, #246, is one word off). That can't prove
    `execute` never ran, since a title and body can be edited after
    `gh pr create`. It does bound what `execute` could have recorded: one slice
    of a multi-slice PR, and no bug or direct commit.
  - **Every slice and bug those PRs close is DONE in the PR's own commit**, and
    no direct commit moves one to DONE. 21 of the 22 slices carry a
    reconciliation verdict record (the 22nd, 113-01, is a spike). That fits
    every slice passing `workflow.py transition … DONE`; it does not prove it.

  The kill criteria "Nothing writes stamps" and "Work lands before it is
  DONE" test this.
- **Edits after a slice's DONE belong to a later slice.** Land time reads each
  record's freshness instead of recomputing it, so an edit to a deliverable
  after DONE that no later slice reviews lands with the earlier `fresh`.
  `check-reviews` still shows it. Not probed.
- **A recorded full test run will exist.** `tdd.py run` records nothing today
  (spec 129 A1); `tests` depends on spec 129-01's `.jig/last-test-run.json`
  and its predicate, which are not built.
- **GitHub merge settings beyond jig's own were not probed.** jig squashes
  with the PR description (probed). The "commit messages" and "blank"
  squash settings, and rebase merges, were not exercised. The record is
  content, so it survives them, and the query reads each first-parent commit
  against its first parent, which treats squash, merge and fast-forward
  commits alike.
- **A pass that is stale at DONE is common, but not the rule (sampled on
  spec 122, the case the round-2 frame review cited).** All three of its
  slices changed deliverables after a pass returned (122-01 deviation 2;
  122-02 and 122-03 deviation 4), so a prompt-time digest would have marked
  all three stale and withheld `review` from each. 122-01 and 122-02 log
  theirs as made before the record
  (`slice-01-escalate-stops-the-slice.md:124-125`,
  `slice-02-arch-round-carry-over.md:130-131`), which the record-time digest
  keeps fresh; 122-03 doesn't say. Only 122-01 logs code changed after its
  records, across six reconciliation rounds (`reviewed_at` 2026-11-18T03:37Z
  on its compliance, craft and arch records, 2026-11-19T00:33Z on
  reconciliation; `reviews/slice-01-reconciliation.md:13`), so one of three would
  read `review (stale)`. Three slices is a small sample; kill criterion 1
  measures the rate. The review also cites bug fixes (bugs 004, 014, 017,
  019, 039, 042); bug review records stay unbound (spec 149 Non-goals), so
  freshness never touches a bug's `review` token.
- **Fixes made before the record are the findings being addressed.** The
  digest covers whatever is on disk when the verdict is recorded, so `fresh`
  vouches for those fixes unread. jig's procedure expects them to be the
  findings (`skills/spec-workflow/SKILL.md:719-720`). In spec 122 they are:
  each change 122-02 and 122-03 log after their passes matches a recorded
  finding (`docs/specs/122-arch-pass-escalation-and-rounds/reviews/slice-02-compliance.md:16-19`,
  `reviews/slice-02-craft.md:19-25`, `reviews/slice-03-compliance.md:16-22`,
  `reviews/slice-03-craft.md:19-22`), and 122-01's answers what its
  reviewers noted (`slice-01-escalate-stops-the-slice.md:122-125`). Probed
  on spec 122 only; Open question 8 asks whether the record should show it.
- **ADR-0070 will offer a mode that an existing report-only check can be
  registered under.** ADR-0070 is Proposed and spec 125 is drafted (DRAFT),
  not built.

## Kill criteria

- **`review (stale)` is the norm.** Over the first release after 149-03
  lands, more than half of the DONE records that earn `review` read
  `review (stale)` in `land.py stamps` (deliverable lists too wide, or code
  routinely changed after the records), or more than half leave `tests` out
  as stale. Then the qualifier tells a reader nothing. Narrow the deliverable
  list, or have reconciliation fixes re-run the pass they touch, before
  anything enforces freshness.
- **Nothing writes stamps.** Over the first release after 149-03 lands, more
  than one in ten first-parent commits that move a slice or bug to DONE show
  `DONE, no record` in `land.py stamps` (statuses edited by hand, a record
  left out of the commit, a failed write). Then DONE is not the chokepoint the
  probe suggests. Find where those slices reached DONE before anything reads
  the stamp.
- **Work lands before it is DONE.** If slices start reaching `main` before
  their DONE flip (merged at RECONCILED, flipped in a later commit), the
  record lands apart from the work and the query stamps the wrong commit.
  Then key the query on the slice's commits, not on the commit that adds the
  record.
- Nothing reads the stamps (no person, no spec 126 revert analysis, no
  spec 125 check) within two releases of landing. Then prune it, as R-002
  item 15 says.

## Open questions

1. Should the authoring rule change to "record the verdict as returned; if you
   then change a deliverable, re-run the pass", or is a stale flag on a
   nits-only fix acceptable?
   **Resolved (owner, 2026-12-21):** accept the stale flag; it is information
   only. The authoring rule does not change.
   Question 7 moves the digest to the record, so a nits-only fix made before
   recording no longer raises the flag.
2. Amend an unpushed branch tip instead of adding a landing commit? It
   avoids the extra commit but rewrites history whenever the tip is already
   pushed.
   **Resolved (owner, 2026-12-21):** no, it rewrites pushed history. Moot under
   H-7: there is no landing commit; the record rides in the commit that
   carries the status change.
3. Bug fixes don't go through `land.py`. Should `land.py` take a bug record
   as a target so bug fixes get a stamp? Today they show `unstamped`.
   **Resolved (owner, 2026-12-21):** yes, bug fixes get a stamp. Under H-7 it
   comes from `bug.py transition … DONE`, not from `land.py` taking a bug
   target.
4. A PR that gains commits after `execute --mode pr` carries a stamp for an
   earlier tip (`Verified-at` shows which). Should re-running `execute`
   refresh the record and the body?
   **Resolved (owner, 2026-12-21):** yes. Superseded by H-7: land.py writes no
   stamp, so there is nothing to refresh. Re-running `prepare --mode pr`
   re-renders the body from the current records, and a slice that goes back
   through DONE rewrites its own record. land.py does not edit an already-open
   PR's description.
5. Should `review` require bound records once most records are bound, or keep
   counting unbound (pre-ADR) records as today's gate does?
6. `tests` comes from spec 129-01's run record, and 129-01 waits on ADR-0070
   and spec 125-01. Should 149-03 wait for 129-01, ship first with `tests`
   always `NOT RECORDED`, or should 129-01's record and predicate (its
   AC1–3) become a slice both specs depend on? Separately: 129-01's code
   identity leaves out only the specs tree, so a bug's own edits under
   `<docs>/bugs/` make a green run stale before its DONE. Should it leave
   those out too?
7. Where is the digest taken, and does a pass that is stale at DONE withhold
   the `review` token? With the digest taken at prompt build, every finding
   addressed before the record made it stale, so most reviewed slices would
   have lost `review` and, with `tests` not recorded, been stamped `none`
   (round-2 frame review).
   **Resolved (owner, 2026-12-21):** take the digest when the verdict is
   recorded (`review.py record-review`), not when the prompt is built. At
   DONE, when a deliverable has changed since, keep the token as
   `review (stale)` instead of dropping it, so routine post-review fixes
   don't erase the evidence. This supersedes question 1's answer in part: a
   fix made before the record no longer shows as stale.
8. Should the sidecar also keep a digest taken when the prompt is built, so
   a record can say that deliverables changed between the prompt and the
   record (fixes no reviewer read)? It would be a second digest per record;
   today only the deviation log says so.
