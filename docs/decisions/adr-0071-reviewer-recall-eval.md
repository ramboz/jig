---
status: Accepted
dependencies: [adr-0014, adr-0037, adr-0055]
last_verified: 2026-12-22
frame_review: true
---

# ADR-0071: Reviewer prompts are replayed offline against jig's own past defects

## Status

Accepted (2026-12-22)

## Context

jig's reviewer prompts are edited often and never checked against known
defects. Nothing records which past defects a reviewer prompt catches,
whether a prompt change lost one it used to catch, or how often a pass
raises a blocker on work that was fine.

**What the post says.** The Claude Code team's verification post, read in
[R-002](../research/R-002-claude-code-verification-assessment.md) (item 12),
reviews its reviewers. It tracks reverts, maintainer rejections before
merge, and a size-matched clean control
(`docs/research/R-002-claude-code-verification-assessment.md:98-99`). For
each past incident or revert it rebuilds the repo at review time, writes a
one-sentence answer key, and credits only findings that describe that bug.
It uses merged, stable changes as an over-flagging control and keeps a
tuning set apart from a fixed test set. It measures recall separately for
raw findings, after verification, and in the final review, "so you can see
a pipeline losing bugs it found." It tags findings by importance and tunes
recall until the next gain would be overfitting. Item 8 adds: "Adding a
second, more expensive, reviewer on top of the primary one is often a worse
approach than tuning the primary." Tuning needs something to check a
change against. Item 13 adds a step before a miss is acted on: replay
several bug finders against the incident, and treat it as detectable only
if at least two find it
(`docs/research/R-002-claude-code-verification-assessment.md:110-111`).

**What jig runs today.** A slice can face up to seven review passes:
compliance and craft always at `REVIEWED`, plus arch, code-health,
design-review and owner-review when the slice sets their flags. Frame-critique
runs at `READY_FOR_REVIEW` when flagged (`required_passes`,
`skills/_common/review_evidence.py:265-313`). Bug fixes get a bug-review pass
(`required_bug_passes`, `:327`). Owner-review is a person's answer, not a
prompt (`build_owner_review_ask`,
`skills/independent-review/review.py:2146-2150`). Every other prompt comes
from a builder in `review.py`
(`build_implementation_prompt` :660, `build_pr_review_prompt` :960,
`build_bug_review_prompt` :1065, `build_arch_review_prompt` :1126,
`build_code_health_review_prompt` :1259, `build_frame_critique_prompt`
:1398, `build_design_review_prompt` :1568). These prompts keep changing:
spec 122-02 added arch-round carry-over, and the `[spec]`/`[impl]` finding
tag was added to `_PR_REVIEW_OUTPUT_FORMAT` on 2026-07-04
(`docs/refinement-todo.md`, "Instrument the review→learnings→clarify
loop"). Nobody measured either change against defects.

**What jig measures today.** `evals/` scores skill routing only. The scorer
is a stemmed TF-IDF cosine with no model call (`scripts/skill_routing.py:1-30`),
and it runs as a CI step (`.github/workflows/ci.yml:55-61`). No reviewer eval
exists. A model-backed eval has precedent:
`scripts/orchestrator_selection_probe.py` runs `claude -p` under the
developer's own host auth, outside CI. It reports `INCONCLUSIVE` and never
turns that into `FAIL`, and its result routing is unit-tested with injected
runners (`:36-51`, `:113-119`).

**What corpus exists.** The bug board holds 49 records: 42 `DONE`,
6 `REPORTED`, 1 `RESOLVED_ON_MAIN` (`docs/bugs/README.md`, probed
2026-12-21). Every `DONE` record has a `## Root cause` section, usually
several paragraphs. None states the cause in one sentence, and none has a
structured field naming the change that introduced the defect. About
fifteen name that change in prose (e.g. bug 039 → `31cbcb4e`, bug 010 →
bug 003's fix; spec 126 A3 lists more), mostly in the "Relevant history
inspected" block that spec 091's closure inventory added
(`skills/bug-fix/bug.py:279`, ADR-0037). Naming the change does not make
the defect visible in it. Bug 014's cause is a scope its spec chose on
purpose, bug 018's is a later slice widening another slice's contract, and
bug 040's is a per-checkout assumption that held until hosts made a
worktree per session (`docs/bugs/` records 014:150-159, 018:82-89,
040:101-105). The repo also holds 612 recorded verdict files under
`docs/specs/*/reviews/`. Scored as they stand, they cannot test today's
prompts: of the 30 that record `applied_skill:`, only 7 used jig's baseline
prompt (`none`), so they describe past pipelines. Each is overwritten in
place per round, but prior verdicts live in git history
([ADR-0014](./adr-0014-review-evidence-model.md) §4,
`docs/decisions/adr-0014-review-evidence-model.md:212-214`). So a finding
an earlier round raised can be recovered and replayed as a case.

**Earlier review rounds (probed 2026-12-21).** The probe read the commits
of all 254 merged PRs through GitHub's REST API (`pulls/N/commits`, then
each commit's patch). The remote still serves PR head refs
(`git ls-remote origin 'refs/pull/*/head'` lists 276). 134 of the 254 PRs
have one commit, so any earlier round they had was never committed. In the
other 120, six code-review verdict files once held `needs-changes` and
later `pass`: bug 011's bug-review and craft (#117), bug 018's bug-review
and craft (#150), 122-02's arch (#252) and 123-01's compliance (#258).
Eight frame-critique files and one reconciliation file also once held
`needs-changes`; those passes are out of scope (rule 3). For four of the
six, the recording commit's first parent looks like the tree that round
reviewed: 122-02's `f2f237e` sits on its implementation commit `d28bd16`,
and bug 018's `ed058a9` on `f0a5be4`, the commit its record says it
reviewed. Bug 011's two verdicts landed in one commit with the code they
reviewed and its fixes (`72b82f5`, whose parent holds only the bug
record), so that tree was never committed. The four hold about nine
blocking findings (more with nits), before anyone picks the ones that name
a defect. Maintainer rejections are thinner on GitHub: one
changes-requested review (#90), whose numbered findings were re-checked at
named commits, and 60 PR comments from non-bot accounts on 35 PRs, not yet
sorted. This second source is real but small.

**Constraints.** The eval adds no review pass and no gate
([ADR-0055](./adr-0055-leanness-lens-folds-into-existing-passes.md)). It adds
no subagent shape (product-vision design principle 3). Token cost is priced
from what the host reports, never from a hand-rolled table (spec 056).
DONE bug records are closed records, so editing them needs owner approval
(spec 102 / [ADR-0010](./adr-0010-amendment-scope-records-vs-live-prose.md)).
Any servo↔jig evaluation boundary stays parked
([ADR-0022](./adr-0022-pluggable-oracle-boundary.md)).

## Decision Options Considered

### Option A: Status quo — judge reviewer changes by reading them
- **Pros:** Zero cost; no corpus to maintain; dogfooding still surfaces
  egregious misses as bugs.
- **Cons:** A prompt change that loses a catch is invisible until a bug
  ships and someone traces it back. Whether a pass is worth its cost is a
  matter of opinion. "Tune the primary" has nothing to check a change
  against.

### Option B: Offline case-by-case replay against jig's own past defects (recommended)
Build a case corpus from two sources: DONE bugs whose defect was introduced
by an identifiable slice or bug fix (escapes), and findings that a pass or
a maintainer caught at an earlier review round (earlier-round catches).
Each case has a one-sentence answer key and a person's call, with a
confidence, on whether a reviewer could have seen the defect. Add a
size-matched control set of clean merged slices, and split once into a
tuning set and a fixed test set. A dev-time harness replays each
code-reviewing pass's *current* baseline prompt against the tree the
defect was in. A separate judge holding the answer key credits matching
findings, and a person audits every credit. The report says, per case and
pass, whether the replay caught the defect and how far it got, which cases
a prompt change lost or gained, and which controls it flagged.
- **Pros:** Uses jig's real defects, not imagined ones. Tells a prompt
  author, case by case, which known defects today's prompt catches and
  whether their change lost one it used to catch. Earlier-round catches are
  defects the pipeline did catch, so losing one shows directly. Re-scoring
  is per pass, so the cost of a run scales with what changed. It reuses the
  review envelope jig already parses and the `claude -p` precedent, and
  adds no gate or pass.
- **Cons:** The corpus is small, so the answers are per case. It cannot
  say whether a change catches more or fewer defects overall (see Kill
  criteria). Building cases means backfilling which change introduced each
  escape, finding each earlier round's tree, and writing answer keys and
  detectability calls. Every run spends model calls, more if noise needs
  repeats (rule 6), and needs a person to audit credits. Landed trees
  carry review-round fixes, so an escape's "review time" can only be
  approximated (see Assumptions).

### Option C: Synthetic seeded-defect benchmark
Inject known defects (mutations, removed guards) into clean slices and
measure how many each pass finds.
- **Pros:** Large N on demand; the answer key comes free with each mutation;
  no history archaeology.
- **Cons:** It measures what the author imagines defects look like. The
  routing eval already names this closed loop as its main weakness
  (`evals/README.md`, "Self-authored cases"). Mutants are mostly local and
  syntactic. jig's real defects are mostly contract and omission defects:
  bug 014's claim scope, bug 023's host resolved from the wrong variable,
  bug 039's missing back-edge. Good scores on mutants would not show catches
  on those. Many such defects do not show in one change either, which is
  why Option B asks a person whether each case is detectable (rule 1).

### Option D: Score the historical verdict records instead of replaying
Run the judge over the 612 recorded verdicts, and their earlier rounds in
git history, and ask whether the review at the time mentioned the defect.
- **Pros:** No reviewer model calls; shows directly whether the real pipeline
  lost a bug it saw.
- **Cons:** It cannot evaluate a prompt change, which is the question that
  matters. Most records predate today's prompts or applied a user-installed
  skill.
- **Reconsidered (2026-12-21).** ADR-0014 §4 keeps earlier rounds in git
  history, and the probe in Context found some. D stays rejected as the
  mechanism.
  Its records feed Option B instead: each finding an earlier round caught
  becomes a case (rule 1), replayed under today's prompt at the tree that
  round reviewed.

### Option E: Add a reviewer, or cut passes, on judgment
- **Pros:** Immediate.
- **Cons:** The post's own finding (item 8) and ADR-0055 argue against
  stacking reviewers. Cutting a pass without replay data trades a known cost
  for an unknown loss. Rejected.

### Option F: Option B, but run in CI on every reviewer-prompt change
- **Pros:** No one has to remember to re-score.
- **Cons:** It needs a model credential in CI and spends tokens on every
  push. Model output varies, so a floor on catches would be a flaky gate. It
  becomes a new gate, which ADR-0055 rules out. Kept as an open question once
  noise is measured; not now.

## Recommended Decision

**Option B**, with these rules:

1. **Corpus.** A committed case file under `evals/reviewer-recall/` lists
   cases from two sources, plus control cases.

   **Escapes.** A DONE bug whose defect was introduced by a slice or a bug
   fix that can be identified. Each escape records:
   - **Where the change landed.** The case commit is the first commit on
     `main` whose tree has the introducing slice, or bug record, at `DONE`.
     The base is the `main` tip just before the change landed, found from
     the case's landing mode. A squash or merge landing has the base as the
     case commit's first parent. A direct landing (`land.py execute --mode
     direct`) fast-forwards `main` onto the branch's own commits
     (`skills/slice-land/land.py:40-46`, `:1510-1512`), so the first parent
     is only the branch's previous commit; the base is the `main` tip the
     branch started from. Git does not mark where a branch began, so the
     extractor proposes the last commit before the slice's work started and
     a person confirms it.
   - **A one-sentence answer key and a split.**

   **Earlier-round catches.** A finding a code-review pass raised under a
   non-`pass` verdict, in a verdict file a later round cleared to `pass`,
   read from git history (ADR-0014 §4) on `main` or a PR's head ref. A
   maintainer rejection before merge (R-002 item 12) also counts; a person
   enters it by hand with the PR and the commit it reviewed. The case
   commit is the tree that round reviewed. For a verdict file, the
   extractor proposes the recording commit's first parent, and a person
   confirms the finding's defect is visible in it. When no commit holds
   that tree, as with bug 011's verdicts, the finding is not a case. The
   base is the `main` tip the branch started from (proposed as the merge
   base with `main`). The answer key restates the finding in one
   sentence. Only findings that name a defect join; a wording or style nit
   does not. This source is probed before it is relied on: a case from it
   counts toward the build gate (Kill criteria) only once a person has
   confirmed its tree this way, and 126-01 reports the source on its own
   line.

   **Every case gets a detectability call** at confirmation, before any
   replay. A person marks the case `detectable` when a reader with only the
   replay's inputs could find the defect: Read/Glob/Grep on the case tree,
   the slice's spec (for a bug fix, its bug record), and a prompt naming the
   changed files, with no base tree and no diff (rule 3). Otherwise they
   name the class that puts it out of reach: `diff-only` (it shows only to
   a reader who knows which lines changed), `cross-slice` (it shows only
   against another slice's code or contract that the change does not
   touch), `spec-level` (the spec asked for the behaviour), or
   `latent-environment` (it rests on a condition the case tree does not
   show, such as one checkout per repo in bug 040, or no project scaffolded
   before the feature in bug 012). Each call carries a one-sentence reason
   and a confidence, `high` or `low`.
   - **Blind where it can be.** An earlier-round catch's call rests on a
     past find: a reviewer with no answer key found the defect in that
     tree. That is as blind as the call can be, so the case is
     `detectable` with `high` confidence unless the find leaned on
     something the replay lacks, such as a command the reviewer ran or a
     diff it was shown. An escape's call cannot be blind, because the
     caller must know the defect to judge whether a reader could see it,
     and hindsight pushes toward `detectable`. The caller marks `low` when
     the defect looks visible only once it is named.
   - **Counted both ways.** Every count of the `detectable` group is
     printed with and without `low` calls, and per source. Only `high`
     `detectable` cases count toward the build gate (Kill criteria) and the
     headline, and only they are tuned against. The other groups are still
     replayed and reported on their own lines: their results check the
     calls, in one direction only (Assumptions).

   Controls are DONE slices that have been on `main` long enough to count
   as stable, that no bug names as the source of its defect, and that match
   a case's diff size. Their base follows the same landing rule. The split
   is assigned once by a stated deterministic rule, keyed so that the
   findings of one round land in the same split. The test set is versioned
   and frozen, detectability calls and confidences included. New cases join
   the tuning set until someone deliberately bumps the test-set version.
2. **Where case facts live.** New bug records gain one optional frontmatter
   field, `introduced_by:`, filled at diagnosis when the history search
   finds the change. It is never gated. Legacy DONE records are **not**
   edited. Their backfill lives in the case file, because amending closed
   records needs owner approval (spec 102). Answer keys, detectability
   calls and earlier-round cases live only in the case file; no verdict
   file is edited. They are eval data with no use inside an adopter's bug
   lifecycle.
3. **Replay.** A repo-only dev script replays the current baseline prompt of
   each pass that reviews a code deliverable: compliance, craft, arch,
   code-health, and bug-review for cases whose change is a bug fix. It runs
   against a scratch repo that holds only the case's base and case trees,
   with review artifacts and `.claude/` stripped. The reviewer gets the live
   reviewer's inputs and no more: the eval checkout's `agents/reviewer.md`
   as system prompt and tools (Read/Glob/Grep, `agents/reviewer.md:4-7`),
   the case tree, and the built prompt, which names the changed files but
   shows no diff (`review.py:996`); the base tree serves only the builders'
   `git` calls. The model is pinned and recorded. Frame-critique,
   design-review and owner-review are out of scope for now: frame-critique
   reviews a spec before code exists, design-review attests servo's verdict
   instead of finding defects, and owner-review is a person, not a prompt.
4. **Matching.** A separate, tool-less judge call gets the answer key and the
   findings. It does not know which pass or prompt version produced them. It
   must quote any finding it credits. On the test set a person confirms every
   credit, so no catch rests on the judge alone. A person also labels a
   seeded sample of uncredited findings to estimate how many the judge
   missed. Labels are cached, so a later run reuses them.
5. **Report, per case.** For each case and pass, the report gives the
   stage the replay reached: **found** (any credited finding), **blocking**
   (credited and tagged `[blocker]`, or under a non-`pass` verdict for the
   untagged passes), **stopped** (blocking and the verdict withholds
   `pass`), or `missed` or `inconclusive`. With repeats, a case's stage is
   the highest one most of its runs reached. Comparing two results of a
   pass lists the cases lost and gained between caught (`found` or later)
   and `missed` only: each stage above `found` adds a reviewer decision
   (the `[blocker]` tag or the verdict) that can flip on a re-run.
   Alongside: which controls each pass flagged, cases only that pass
   caught, and host-reported cost. A `high` `detectable` case that no pass
   caught in any run is listed as a re-call candidate (Assumptions).
   Totals are counts (`k/n`) per source and detectability group, `high`
   `detectable` first. They are never printed as percentages or with
   intervals: at the size this corpus reaches they count cases, they do not
   estimate a rate (Kill criteria).
6. **Re-score nudge.** Each result records a fingerprint of the prompt it
   scored. When a pass's current prompt fingerprint differs from its latest
   result, an advisory notice says so. It never blocks. It names the
   repeats a re-score needs, which 126-02's noise measurement sets (Kill
   criteria).
7. **Measure, don't cut.** This ADR adds, removes and gates no review pass
   on the eval's numbers. Changing a pass on the strength of a result is its
   own decision, with its own ADR citing the result.
8. **Boundaries.** The live run is on demand, under the developer's own
   host auth, and never a CI step. CI runs only the deterministic parts:
   case-file validation, harness tests with injected runners, and the
   fingerprint notice. The harness never calls servo and defines no
   servo↔jig contract. Apart from the `introduced_by:` field, nothing ships
   to adopters.

**Why B.** It is the only option that replays the prompts jig ships against
defects jig actually had. At this corpus size that gives answers per case,
not a rate: which known defects a prompt change still catches and which it
lost. That regression check is the first thing "tune the primary" needs.
B does not claim to rank two prompts statistically. The small corpus is
still the real risk. 126-01 counts the cases from both sources before any
harness is built or any model call is made, and the build gate (Kill
criteria) stops the work if there are too few to be worth it.

### Relationship to other decisions

- **Extends [ADR-0014](./adr-0014-review-evidence-model.md)** — reads the
  same `VERDICT / SPECIFIC ISSUES` envelope and the ADR-0014 §3 rule that
  only `pass` clears, and reads §4's git-history trail for earlier-round
  cases. Changes no gate, record shape or stage map.
- **Consistent with [ADR-0055](./adr-0055-leanness-lens-folds-into-existing-passes.md)**
  — no new pass, lens or gate; it replays the existing passes.
- **Complements [ADR-0037](./adr-0037-bug-fix-repository-closure-evidence.md)**
  — `introduced_by:` records the result of the "Relevant history inspected"
  search the closure inventory already asks for. No closure gate changes.
- **Does not touch [ADR-0022](./adr-0022-pluggable-oracle-boundary.md)
  (PARKED)** — this is offline dev tooling, not a servo↔jig lifecycle
  boundary. No exit code is read and no oracle is bound. ADR-0022's revisit
  needs "a real eval case". If a replay ever shows a defect that only an
  executed check, not a reading reviewer, could have caught, that case is
  evidence to bring to that revisit. This ADR only reports it.
- **Unrelated to [ADR-0020](./adr-0020-spec-frame-hardening.md)'s rung-3
  trigger for now** — frame-critique is out of scope (rule 3), so this
  produces none of the frame-critique data that trigger asks for.
- **Siblings (Proposed, same promotion from R-002).**
  [ADR-0072](./adr-0072-diff-triggered-review-rules.md) / spec 127 now
  decides only a first-fix class search (127-04); its review-rules loop
  (127-01 to 127-03) is DEFERRED, and 126-02's rules arm waits on 127-01.
  [ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md) could host the
  re-score nudge as an observe-mode check once built.
  [ADR-0083](./adr-0083-commit-bound-verification-evidence.md) binds evidence
  to commits; results here record the eval checkout's commit for the same
  reason, with no dependency between the two. servo ADR-0053 / spec 048
  applies the same idea, re-scoring on definition change against a frozen
  labelled set, to servo's judges. No code is shared; both borrow the
  human-label audit shape of servo's `judge_audit` (servo spec 008-06).

## Consequences

**Becomes easier:**
- A reviewer-prompt change can be checked case by case on the fixed test
  set: which known defects it still catches and stops, which it lost, and
  which clean controls it now flags. It cannot show that the change catches
  more or fewer defects overall (Kill criteria).
- "Which known defects does the arch pass catch, and at what cost?" gets a
  list of cases and a `k/n` count. So does "would the arch pass have caught
  this if the slice had set the flag?" (126-03's as-configured vs all-on
  view).
- R-002's open cost question gets an answer: the developer who changes a
  prompt re-scores that pass under their own auth. The cost scales with the
  passes the change touched.
- Some deferred triggers can be fired from data. An example is "Promote
  the `security_review: true` … pass" in `docs/refinement-todo.md`, whose
  trigger is a security regression that compliance and craft missed.

**Becomes harder:**
- Each new bug needs an `introduced_by:` at diagnosis and, to join the
  corpus, an answer key and a detectability call with a confidence in the
  case file. An earlier-round catch also needs its reviewed tree confirmed.
  A changed call or confidence on a test case needs a test-set version
  bump, like a changed key.
- Every scored test-set run needs a person to audit the judge's credits.
- Model or judge changes break comparability. A result compares only with
  results from the same model id, judge fingerprint and test-set version,
  and a new model needs a new noise measurement before it is diffed.
- **Known residual: survivorship (narrowed).** Escapes are defects that
  every pass at the time missed. Earlier-round catches add defects a pass
  caught before merge, so the eval can see a prompt change lose a catch
  the pipeline used to make. But only rounds committed on a branch with
  more than one commit survive, and the probe found few (Context). Most
  pre-merge catches stay invisible. "Which passes earn their cost" stays
  partly a judgment, and rule 7 keeps a pass from being cut on these
  counts.

## Assumptions

<!-- Spec 064-02 / ADR-0020 §1–§2 — grounding-by-probe (risk-gated). -->

- **Corpus size (partly probed, load-bearing).** Escapes: of 42 DONE
  bugs, about fifteen name the change that introduced them today. The rest
  need blame-based backfill. Some are drift against external host contracts
  that no review-time diff could show (e.g. bug 035, a Copilot marketplace
  descriptor jig never had). Estimated eligible escapes: 15–25 before the
  detectability call. Earlier-round catches add about nine blocking findings
  from four rounds, one maintainer review and unsorted PR comments
  (Context), so the corpus stays in the tens. How many cases are `high`
  `detectable` is unknown, and the gate counts only those. 126-01 counts
  them before any harness is built.
- **An escape's review time can be approximated (unverified).** PR
  landings in the probed window are squash commits (one parent, titles end
  `(#NNN)`; the clones probed are shallow, so older landings were not
  checked), and rule 1 finds the base per landing mode. The case state is
  the landed tree with that slice's review artifacts removed, so
  review-round fixes stay in it. That is acceptable, because the defect
  survived every round.
- **An earlier round's tree can be rebuilt (partly probed).** Four of the
  six code-review rounds found have a candidate tree; bug 011's, whose
  verdicts landed with the code they reviewed, has none (Context). A person
  confirms that each proposed tree shows the finding's defect before the
  case counts (rule 1). If none can be confirmed, this source adds nothing
  and the gate counts escapes only.
- **A caller notices their own hindsight (unverified).** The `low` mark
  depends on the caller seeing when a defect looks visible only once it is
  named, and hindsight makes that hard. If few escape calls are marked
  `low`, the with-and-without counts will match and say little. So 126-01's
  summary also prints the gate count per source: a gate cleared only by
  escape calls shows as such, and earlier-round catches rest on a past find,
  not on a call.
- **`detectable` matches what the replay sees (choice).** The replay gets
  no diff because the live reviewer gets none, so the call is made on the
  same inputs (rule 1). A large `diff-only` group would argue for giving
  the live reviewer a diff, in its own decision. Replays check calls in one
  direction only: a wrong `detectable` call just reads as a stable miss. So
  a `high` `detectable` case no pass catches in any run is a re-call
  candidate, not prompt weakness (rule 5), and the noise check counts only
  cases caught at least once (Kill criteria).
- **The current builders accept old trees (unverified).** Today's
  `review.py` must build prompts against specs as they stood at the case
  commit, including pre-spec-018 embedded slices, which `_slice_source`
  handles. 126-02 records any case it cannot build as `inconclusive`, never
  as a miss.
- **A headless run can be confined (unverified).** The host CLI can run a
  replay on a given system prompt, limited to Read/Glob/Grep, and keep
  user-global configuration, plugins and hooks out of it. If it cannot, the
  replay is not a faithful reviewer run, and 126-02 stops. Project config
  is stripped instead, which a test of the built repo can check, with no
  host flag. `.claude/` registers jig's own hooks, such as SessionStart and
  UserPromptSubmit injections a reviewer subagent does not get
  (`.claude/settings.json:92`, `:144`), and holds no reviewed code, only
  settings and symlinks (`.claude/README.md:15-19`). CLAUDE.md stays,
  because slices edit it.
- **Measured noise carries over (unverified).** Noise is measured on
  tuning cases under one prompt (Kill criteria) and used for test cases
  under later ones. Results at three repeats re-check it through their
  `unstable` marks; at one repeat nothing does until a new model forces a
  new measurement.
- **Old controls are clean (unverified).** A DONE slice on `main` for 90
  days that no bug names is taken as clean, so flagging it is
  over-flagging. A flag can instead be rubric drift (today's prompts judge
  old trees with checks added since), a replay artifact (AC1 unticks the
  DoD and strips the deviation log), or a latent defect (most DONE bugs
  name no introducing change). The over-flag figure is read only per case
  and never decides a pass (rule 7), so a flagged control is a lead for a
  person to read, not a measured over-flag.
- **Host-reported cost is available (unverified).** `claude -p` JSON output
  carries usage and cost per run, so cost can be summed without a price
  table.
- **Low training contamination (unverified).** jig's bug records and
  verdict files are public. A model that has seen them could "find" a bug
  it remembers. See Kill criteria.

## Kill criteria

- **Too few cases to be worth building.** If fewer than **10 `high`
  `detectable` test-set cases** survive, from both sources together (about
  15 in total at the planned 1:2 tuning:test split), do not build 126-02 or
  126-03. Other groups and `low` calls do not count toward this gate. The
  10 is a judgment of when a replay harness is worth its build and upkeep,
  not the output of a power calculation, and clearing it does not make the
  eval a metric. At n = 10 and half the cases caught, the 95% Wilson
  interval is 0.24–0.76, one case moves the count by 10 points, and a
  paired comparison needs about 6 of 6 discordant cases in one direction
  before a sign test reaches p < 0.05. Above the gate the eval answers
  per case (rule 5). Below it, keep the case file as a list to replay by
  hand, and revisit when the bug board or the earlier-round source grows.
  The gate counts human calls, not catches: whether today's prompts catch
  these cases is first measured by 126-02's noise run. Escapes got past
  prompts close to today's, so a gate cleared on escapes can still end at
  "Noise swamps signal" after 126-02 is built. 126-02's DoR bounds that
  cost with a hand-replay pilot.
- **The judge cannot be trusted.** If, on two consecutive audited runs, the
  sampled miss rate of uncredited findings exceeds 0.2 (servo 008-06's
  provisional pass-miss-rate floor), fall back to full human labelling or
  shelve.
- **Noise swamps signal.** Before 126-03 is built, 126-02 replays each
  tuning case and control at least three times per pass under one prompt
  and model. Of a pass's `high` `detectable` tuning cases caught in at
  least one run, if more than a third split between caught and missed, or
  fewer than three were caught at all, that pass's diff would list mostly
  noise or nothing: it gets no `lost` or `gained` lists, and if it is
  compliance or craft, 126-03 is not built. Re-plan (more repeats, or a
  different matcher). The third is a judgment: at
  about five cases the measurement tells absent, present and dominant
  noise apart, not a rate.
- **Nobody runs it.** If the re-score nudge stays unanswered across three
  consecutive prompt changes to the same pass, the cost is higher than the
  owner will pay. Demote the nudge and record why.
- **Contamination.** If replays credit findings that the replay's inputs
  could not support, the model is likely remembering. Credits on cases
  not marked `detectable` are the first place to look: each is either a
  wrong call (fix the case) or memory. Restrict the test set to defects
  filed after the reviewer model's training cutoff, or shelve. This check
  cannot see the `high` `detectable` group the headline counts: a defect
  remembered there is caught under any prompt, so a regression check
  reads "nothing lost" without warning; only the cutoff restriction would
  guard it.

## Open questions

- **Repeats.** One run per case keeps cost down. Is that enough to tell a
  lost case from noise, or does a regression check need three runs per
  case? Rule 6 now settles it from 126-02's noise measurement.

  **Resolved (owner, 2026-12-21):** decide after 126-02 measures run-to-run
  noise, as drafted.
- **Split rule.** A hash split is unbiased in time. A chronological split
  (test = most recent cases) resists contamination and matches the forward
  question. The draft uses the hash rule; revisit if the contamination kill
  criterion fires.

  **Resolved (owner, 2026-12-21):** hash split, as drafted.
- **Scoring the historical records once (Option D).** A one-off pass over
  the recorded verdicts of the corpus's own cases would show whether the
  real pipeline saw and lost any of them. Is that worth one judge run as a
  baseline?

  **Resolved (owner, 2026-12-21):** reconsider Option D in light of the
  earlier-round source. Its records become cases (rule 1, earlier-round
  catches) instead of a one-off judge run; see Option D, Reconsidered.
- **Frame-critique.** When should cases whose defect sits in a spec or ADR,
  not in code (bug 026's grounding rule scoped in ADR-0020 is one), become
  frame-critique cases? Proposed trigger: 10 such cases. The `spec-level`
  group (rule 1) now gives the count. The earlier-round probe also found
  eight frame-critique files that once held `needs-changes` (Context), a
  second possible source.
- **Overall.** Is the direction accepted, and on what condition?

  **Resolved (owner, 2026-12-21):** accepted on condition that 126-01
  counts the usable (`detectable`) cases before any harness is built; if
  the count misses the floor, the corpus kill criterion applies.
- **Purpose.** Is the eval a recall metric that judges prompt changes
  statistically, or a case-by-case regression replay?

  **Resolved (owner, 2026-12-21):** a case-by-case regression replay: for
  each case, did the reviewer under a given prompt catch it, and did a
  prompt change lose a case it used to catch. Drop the claim that the
  corpus can tell whether a change caught more or fewer overall; the
  n ≥ 10 floor is at most a worth-building gate, stated honestly. Add
  earlier-round catches (needs-changes verdicts in git history, maintainer
  rejections before merge) as a second source, probed before it is relied
  on, and reconsider Option D in that light. Make the detectability call
  blind to the answer key where feasible; otherwise record confidence and
  report counts with and without low-confidence calls. This keeps the
  "Overall" condition: the count it names is now the build gate's count of
  `high` `detectable` cases from both sources (Kill criteria).
- **Replaying the other groups.** Cases not marked `detectable` are
  replayed so their results can check the calls and flag contamination
  (rule 1). They cost model calls but add nothing to the headline. Replay
  them on every run, or only on test-set runs?
- **Rejections given in a session.** Most owner direction reaches jig in a
  session, not in a PR review (Context: one changes-requested review on
  GitHub). Should a rejection that a slice's deviation log records, with
  the commit it applied to, count as a maintainer rejection?
- **Settling `low` calls by replay.** Once 126-02 exists, should a `low`
  escape call be settled by R-002 item 13's test (at least two of three
  finders), and is that worth its model calls?
