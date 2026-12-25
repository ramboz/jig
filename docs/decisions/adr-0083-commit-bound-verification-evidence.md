---
status: Accepted
dependencies: [adr-0014]
last_verified: 2026-12-22
frame_review: true
---

# ADR-0083: Verification evidence is bound to a commit, and none is a recorded value

## Status

Accepted (2026-12-22)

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
   `… 122-01 <6 deliverables>`), so the deliverable list usually can't be
   recovered from it.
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
- **Nor do branch SHAs.** Merged branches are deleted (5 of 5 checked), and
  a clone of `main` can't resolve #252's `cc3c70a`, which `main` doesn't
  reach. The remote keeps each PR's last head at `refs/pull/N/head`
  (`git ls-remote` serves #220, #241, #252), which the default refspec
  doesn't fetch; a commit a force-push dropped isn't reachable from it.
- **A stamp in the description is not a git trailer after the squash.**
  `git interpret-trailers --parse` on that message shape returns only
  `Co-authored-by` (git 2.43), because GitHub's paragraph is the last one. A
  query has to read message lines, not `%(trailers)`.
- **No landing visibly came through `land.py execute`, and most PRs carry
  several slices.** None of the 51 first-parent commits visible here has
  `render_pr_body`'s layout or `_pr_title`'s title, and 7 of the 9 PRs that
  close spec slices carry two to six of them. Full classification under
  Assumptions.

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
- **Pros:** One field; `git diff <sha>` shows what changed since, while the
  commit is in the clone.
- **Cons:** Rebase, amend and squash change SHAs without changing content, so a
  SHA comparison calls fresh evidence stale; the squash takes the SHA off
  `main` (Context). Reviewers usually review an uncommitted tree mid-slice,
  which a SHA doesn't cover.

#### Option I-3: Last-change date (the reuse the refinement entry suggests)
- **Pros:** Existing code (`workflow.py stale`).
- **Cons:** `_file_modified_iso` returns a day (`git log -1 --format=%cs`,
  `skills/spec-workflow/workflow.py:3163-3180`); reviews and fixes happen the
  same day. Blind to uncommitted edits.

#### Option I-4: Content digest of the deliverables, commit as provenance
Spec 118's shape: a `sha256:` over a sorted manifest of per-file hashes of the
working-tree bytes, plus the HEAD commit.
- **Pros:** Content-exact; unaffected by rebase, squash or amend; covers
  uncommitted edits. Per-file hashes name the changed paths without the
  commit; the commit tells a person where to look while it resolves.
- **Cons:** The record must list its deliverables, each with its hash. Files
  the lifecycle edits (the slice file, the review records) must be left out or
  every record looks stale. When the digest is taken decides what it covers:
  jig addresses findings, then records (`skills/spec-workflow/SKILL.md:719-727`),
  so a prompt-time digest calls nearly every addressed finding stale, and a
  record-time one includes those fixes, which no reviewer read.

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

**Ruling.** H-7. H-2 and H-3 don't survive the squash; H-5, H-6 and H-8 lack
a writer jig's landings run. H-4 is out as land.py's mirror (a second copy
land.py rarely writes and the author can drop; the PR body gets readable rows
instead, decision 3) and stays by hand: `Verified-by:` lines typed into a
commit message still stamp a commit outside any slice.

## Recommended Decision

**I-4 for identity, H-7 for home.**

1. **Review records bind to content, taken when the verdict is recorded.**
   `record-review` takes no deliverable paths (its arguments,
   `skills/independent-review/review.py:2740-2820`), so the prompt builders
   that take them save the deliverable list in a sidecar when the prompt is
   built. When `record-review` writes the record (`review.py:2344`), it reads
   that list, hashes those files as they are on disk then, reads HEAD, and
   writes `reviewed_commit`, `deliverable_digest` and `deliverables`, a map
   from each path to its hash (the digest's manifest). It already consumes
   the candidates sidecar at the same point (`review.py:895`). The digest is
   spec 118's shape with each file's git blob id (`git hash-object -- <path>`)
   in place of its SHA-256: that applies the repository's eol and filter
   rules (LFS, clean filters), so it equals the id `git add` stores and land
   time reads back with `git rev-parse <sha>:<path>` (probed, git 2.43).
   The per-file hashes go in from the start: a record without them can't
   say later which paths changed, or whether another slice's review covered
   them (decision 2). Recording time is the owner's
   choice (Open question 7): fixes made after the reviewer answers and
   before the record (jig's documented order) stay fresh. The slice's own
   `spec.md` and slice file and anything under `reviews/` are excluded,
   because the lifecycle edits them. ADR-0014's required fields and §3 gate
   rule are unchanged; a record without the new fields is **unbound**.
2. **Freshness is reported, not gated.** Each bound record is `fresh` or
   `stale`; a stale one names the paths whose hash changed, and adds
   `git diff <reviewed_commit> -- <paths>` only when that commit resolves in
   the clone (after a squash it is only under `refs/pull/N/head`, Context).
   `check-reviews`, `workflow.py transition`, `land.py prepare`, the PR body
   and `land.py stamps` show it; no exit code changes, and freshness never
   removes a stamp token: a pass that is stale at DONE stamps
   `review (stale)` (decision 4). This ADR adds no env var or mode switch;
   blocking is [ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md)'s
   mode question, once the refinement entry's trigger fires.
   **Judged at DONE, and again at land time.** The DONE record keeps each
   pass's result, which is the stamp's token, and, for every reviewed path
   still fresh at DONE, its hash and its blob at `merge-base(origin/main,
   HEAD)`. Land time recomputes: `land.py prepare` and the PR body when
   slice-land is run, which no jig landing visibly was (Context), else
   `land.py stamps` after the merge. A path changed since DONE counts as
   covered only when a later DONE record on the same branch lists it with a
   hash equal to its current one: a later slice's review saw those bytes.
   Else, when main's blob for it (`origin/main` at `prepare`, the landed
   commit's first parent in `stamps`) differs from the recorded merge-base
   blob, the slice keeps its token and shows `main changed concurrently:
   <path>`: the squash itself brings main's edits in with no branch commit,
   and so does a merge or rebase onto `main`. Any other such path shows the
   slice as `review (stale)`, `changed after DONE: <path>`. That is what no
   later slice covers: CI and PR-review fixes, the last slice's edits, and a
   later slice's own work on a path its list left out, which reads as the
   earlier slice's change (116-02, Assumptions). `check-reviews` stays the
   live view, without the coverage rule.
   **`fresh` covers the listed paths only.** The orchestrator types the
   list, and 5 of the 10 lists probed against their PRs leave out a file the
   slice changed (Assumptions). So a slice's DONE record also keeps
   `unlisted`: the paths outside the specs tree that `git diff --name-only
   origin/main...HEAD` or the untracked, non-ignored files show and no bound
   record on the branch lists. It is printed beside the stamp as
   `unlisted: <paths>` and recomputed at land time; it never gates or
   removes a token. Taking the whole diff as the list instead would hand
   each pass on a multi-slice branch every slice's files. The prompt
   builders print the same gap for the list they are given, as `not in
   list: <paths>`, so it can be fixed before the verdict (149-02).
   **What `fresh` and `stale` say.** Within the list, `fresh` means no byte
   changed after the verdict was recorded, not that a reviewer read every
   byte: a fix made between the reviewer's answer and the record is inside
   the digest, and only the deviation log says so (spec 122-01 deviation 2,
   `docs/specs/122-arch-pass-escalation-and-rounds/slice-01-escalate-stops-the-slice.md:124-125`).
   `stale` means a listed path changed after the record, typically a
   reconciliation fix (122-01 deviations 3 and 8, `:134-139`, `:178-180`).
   It does not say whether the change matters, or whether a later pass read
   it (122-01's reconciliation reviewer did,
   `docs/specs/122-arch-pass-escalation-and-rounds/reviews/slice-01-reconciliation.md:17`).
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
   the digests and the test run's identity cover. After a squash that SHA,
   like `reviewed_commit`, is only under `refs/pull/N/head`, so later checks
   compare per-file hashes. `Verification-note: <one line>` is the optional
   explanation.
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
     freshness never does. The record keeps what DONE saw; land time reports
     later changes beside it (decision 2) and never rewrites it. `scenario`
     when the slice's verification scenario passes (149-01's rule; bug
     records have none). A gate bypass the transition honoured is named in
     the record.
   - **land.py writes no stamp and makes no commit.** It renders the records.
     On a squash, which is every jig PR probed, the PR's commit carries every
     record it adds.
   - **Hand stamps.** `Verified-by:` lines in a commit message stamp a commit
     outside any slice.
5. **One read-only query.** `land.py stamps` lists first-parent commits with,
   for each, the DONE records it adds (one entry per slice or bug, with
   freshness and the commit's `unlisted` paths recomputed against its tree by
   decision 2's rules, the records the commit adds standing in for the branch),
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
  spec 125)** owns per-gate modes. Freshness, and any "unverified landing"
  check, are candidates for a gate it could ship `off` and try at
  `enforce`.
- **[ADR-0073](./adr-0073-repo-verify-skill-contract.md) (Proposed, spec 128)**
  defines what earns the `verify` token.
- **Spec 129-01** (green tests before review, DRAFT) adds the recorded full
  test run the `tests` token reads (Open question 6).
- **[ADR-0011](./adr-0011-spec-gate-model.md)**: consistent. Both mechanisms
  are deliberateness signals; neither claims to be a control.
- **PR #230's fix-evidence separation** (clause 3, "green is new evidence on
  the fix revision"): compatible; both key evidence to a revision.
- **servo spec 046** (commit-bound evaluation evidence) is the same idea for
  servo's run state; the digest shape is offered, not imposed.

## Consequences

**Becomes easier:**
- A PR body or DONE record can be read at face value: a tick means a recorded
  check over the paths its records list, and `unlisted:` names the rest.
- "Which commits on `main` weren't verified, and why" is one command.
- A slice or bug closed through a bypassed gate shows the bypass, and the
  evidence it lacked, in history, not only in a local log, whatever PR
  carried it.
- Review evidence that predates a later edit shows up at the transitions up
  to DONE, and again at land time (decision 2).

**Becomes harder:**
- Every DONE adds one small file, staged for the commit that carries the
  status change. Left out of that commit, the query shows `DONE, no record`.
- A deliverable edited after its verdict is recorded, usually a
  reconciliation fix, makes that slice's stamp `review (stale)`; one edited
  after DONE, such as a lint fix CI asks for, shows `changed after DONE` at
  land time. Re-recording the pass clears it; after DONE, only with a DONE
  re-entry or a later slice that lists the path (Open questions 1, 7, 9).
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
  - **None has land.py's shape.** No body has `render_pr_body`'s lines
    (`land.py:742-762`) and no title is `_pr_title`'s for a slice it closes
    (`land.py:721-723`; #246 is one word off). Titles and bodies can be
    edited after `gh pr create`, so that doesn't prove `execute` never ran;
    it bounds what `execute` could have recorded to one slice of a
    multi-slice PR, and no bug or direct commit.
  - **Every slice and bug those PRs close is DONE in the PR's own commit**, and
    no direct commit moves one to DONE. 21 of the 22 slices carry a
    reconciliation verdict record (the 22nd, 113-01, is a spike). That fits
    every slice passing `workflow.py transition … DONE`; it does not prove it.

  The kill criteria "Nothing writes stamps" and "Work lands before it is
  DONE" test this.
- **Branches change a slice's files after its DONE, often with no later
  slice to cover it (probed 2026-12-22 with `gh api
  repos/ramboz/jig/pulls/<n>/commits` and `commits/<sha>` on the 9 slice
  PRs).** A slice's files here are those its PR changed before its DONE flip,
  outside its spec directory (most of these lists are abbreviated). 7 of the
  9 PRs have commits after their last DONE flip: 2 edit a slice's code, both
  import-sort lint fixes (#220 `5da698a`, #241 `5e9747a`); 2 merge `main` and
  change docs a slice changed (#257 `81a89cb`, #258 `bbcf705`); the rest
  touch none. That reads branch commits only, so it is a lower bound: a
  squash brings main's edits in with none. On jig it brought none: `main`
  was ahead of the PR head at merge for 1 of the 37 PR commits (#260, on no
  path the PR changed). In 5 of the 7 multi-slice PRs a later slice edits
  an earlier one's files. In spec 116 (the one such PR whose slices both
  have full lists), 116-02's own reviewed work on
  `skills/_common/use_cases.py`, a path in 116-01's list, is missing from
  116-02's list (next assumption), so the coverage rule reads it as
  116-01's `changed after DONE`. 4 of the 11 bug PRs do the same, but bug
  review records are unbound. Rebase conflict resolution can't be seen (a
  force-push replaces the commits). The coverage rule assumes a later
  record listing a path with its current hash means a reviewer saw those
  bytes. The merge-base rule assumes the branch didn't also change, after
  DONE, a path whose blob moved on `main`; when both did, the report names
  only `main` (kill criterion "`main changed concurrently` hides branch
  edits").
- **Deliverable lists often leave out the slice's own files (probed
  2026-12-22).** The orchestrator types the list. 28 compliance records
  give full paths; of the 10 that could be matched to their PR's commits
  before DONE, 5 leave out a skill, code or test file the slice changed:
  041-02 and
  085-01 (`skills/spec-workflow/SKILL.md`), 116-01
  (`skills/_common/test_use_cases.py`, flagged by its reviewer,
  `docs/specs/116-use-case-progress-report/reviews/slice-01-compliance.md:7`,
  `:12`), 116-02 (`skills/_common/use_cases.py`, whose
  `use_cases_unelicited`, `:131`, its reviewer judged,
  `reviews/slice-02-compliance.md:7`, `:12`) and 121-02
  (`skills/scaffold-init/scaffold.py` and a test its sweep calls reviewed,
  `docs/specs/121-genesis-spec-zero/slice-02-retire-genesis.md:209`).
  The other 18, read only from the commit that added the record (a lower
  bound), leave out none. 15 of the 28 also leave out docs outside the
  specs tree and 5 leave out `hosts/` copies, so `unlisted` assumes a reader
  finds the code among them (Open question 10; kill criterion "Lists leave
  out the slice's code").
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
  spec 122).** All three of its slices changed deliverables after a pass
  returned (122-01 deviation 2; 122-02 and 122-03 deviation 4). 122-01 and
  122-02 log theirs as made before the record
  (`slice-01-escalate-stops-the-slice.md:124-125`,
  `slice-02-arch-round-carry-over.md:130-131`), which the record-time digest
  keeps fresh; 122-03 doesn't say. Only 122-01 logs code changed after its
  records, in reconciliation (`reviews/slice-01-reconciliation.md:13`), so
  one of three would read `review (stale)`. Kill criterion 1 measures the
  rate. Bug review records stay unbound (spec 149 Non-goals), so freshness
  never touches a bug's `review` token.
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
  as stale. Then the qualifier tells a reader nothing. Have reconciliation
  fixes re-run the pass they touch before anything enforces freshness.
  Narrow a list only by paths no reviewer read: a dropped path stops showing
  as stale and moves to `unlisted:`, the gap the next criterion measures.
- **Lists leave out the slice's code.** Over the first release after 149-03
  lands, more than one in five DONE records name under `unlisted:` a skill,
  code or test file (not docs or `hosts/`) their own slice's commits changed
  (read off `refs/pull/N/head`); the probe found 5 in 10. The prompt
  builders' `not in list:` notice (decision 2) is the remedy tried first.
  If the rate stays above that, showing the gap doesn't close it: have the
  prompt builders default the list to the branch diff less the paths
  earlier slices' records list, before anything reads `fresh` as coverage.
- **Nothing writes stamps.** Over the first release after 149-03 lands, more
  than one in ten first-parent commits that move a slice or bug to DONE show
  `DONE, no record` in `land.py stamps` (statuses edited by hand, a record
  left out of the commit, a failed write). Then DONE is not the chokepoint the
  probe suggests. Find where those slices reached DONE before anything reads
  the stamp.
- **`main changed concurrently` hides branch edits.** Over the first release
  after 149-03 lands, more than one in five `main changed concurrently`
  paths in `land.py stamps` were also changed by the branch's own commits
  after DONE (checked by hand against `refs/pull/N/head`, which a clone
  fetches only on request). Then the label clears unreviewed code: show
  such paths as `changed after DONE` too, since the bytes can't say which.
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
9. A fix after the last DONE (a lint fix CI asks for) reads
   `changed after DONE` until its pass is re-recorded and the slice re-enters
   DONE. Should re-recording the pass be enough, with land time reading the
   slice's current review records instead of the DONE record's hashes?
10. Should `unlisted` leave out paths a project marks as bookkeeping or
    generated (jig's `docs/memory/`, `hosts/`)? Otherwise it will rarely be
    empty (Assumptions).
