---
status: Proposed
dependencies: [adr-0014, adr-0037, adr-0055]
last_verified: 2026-12-21
frame_review: true
---

# ADR-0071: Reviewers are measured offline against jig's own bug history

## Status

Proposed (2026-11-21)

## Context

jig's reviewer prompts are edited often and never measured. Nothing records
whether a prompt change made the reviewer catch more real defects, fewer, or
the same number, or how often a pass raises a blocker on work that was fine.

**What the post says.** The Claude Code team's verification post, read in
[R-002](../research/R-002-claude-code-verification-assessment.md) (item 12),
reviews its reviewers. For each past incident or revert it rebuilds the repo
at review time, writes a one-sentence answer key, and credits only findings
that describe that bug. It uses merged, stable changes as an over-flagging
control and keeps a tuning set apart from a fixed test set. It measures recall
separately for raw findings, after verification, and in the final review, "so
you can see a pipeline losing bugs it found." It tags findings by importance
and tunes recall until the next gain would be overfitting. Item 8 adds:
"Adding a second, more expensive, reviewer on top of the primary one is often
a worse approach than tuning the primary." Tuning needs a measurement.
Item 13 adds a step before a miss is acted on: replay several bug finders
against the incident, and treat it as detectable only if at least two find
it (`docs/research/R-002-claude-code-verification-assessment.md:110-111`).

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
fifteen name that change in prose, for example bug 036 → `dc8d453`
(spec 113), bug 039 → `31cbcb4e`, bug 040 → spec 080-02, bug 042 →
slice 064-03 (`bcc4cc2b`), and bug 010 → bug 003's fix. Most of these sit
in the "Relevant history inspected" block that spec 091's closure inventory
added (`skills/bug-fix/bug.py:279`, ADR-0037). Naming the change does not
make the defect visible in it. Bug 014's cause is a scope its spec chose on
purpose, bug 018's is a later slice widening another slice's contract, and
bug 040's is a per-checkout assumption that held until hosts made a
worktree per session (`docs/bugs/` records 014:150-159, 018:82-89,
040:101-105). The repo also holds 612 recorded verdict files under
`docs/specs/*/reviews/`. They cannot stand in for a
measurement. Each is overwritten in place per round
([ADR-0014](./adr-0014-review-evidence-model.md) §4). Of the 30 that record
`applied_skill:`, only 7 used jig's baseline prompt (`none`). So they
describe past pipelines, not the prompts jig ships now.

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
- **Cons:** A prompt change that loses recall is invisible until a bug ships
  and someone traces it back. Whether a pass is worth its cost is a matter of
  opinion. "Tune the primary" has nothing to tune against.

### Option B: Offline replay against jig's own bug history (recommended)
Build a case corpus from DONE bugs whose defect was introduced by an
identifiable slice or bug fix, each with a one-sentence answer key and a
person's call on whether a reviewer could have seen the defect, plus a
size-matched control set of clean merged slices, split once into a tuning
set and a fixed test set. A dev-time harness replays each code-reviewing
pass's *current* baseline prompt against the repo as it stood when the
defect landed. A separate judge holding the answer key credits matching
findings, and a person audits every credit. The report gives per-pass,
per-stage recall for each detectability group and a flag rate on controls.
- **Pros:** Measures jig's real misses, not imagined ones. Shows from data
  how many escaped defects each pass would catch, and at what cost and flag
  rate. Re-scoring is per pass, so the cost of a run scales with what
  changed. It reuses the review envelope jig already parses and the
  `claude -p` precedent, and adds no gate or pass.
- **Cons:** The corpus is small, so results come with wide intervals (see
  Kill criteria). Building cases means backfilling which change introduced
  each defect, plus answer keys and detectability calls. Every run spends
  model calls and needs a person to audit credits. The corpus holds only
  escapes, so it cannot see what a pass catches before merge (see
  Consequences). Landed trees carry review-round fixes, so "review time" can
  only be approximated (see Assumptions).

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
  bug 039's missing back-edge. Good scores on mutants would not show recall
  on those. Many such defects do not show in one change either, which is
  why Option B asks a person whether each case is detectable (rule 1).

### Option D: Score the historical verdict records instead of replaying
Run the judge over the 612 recorded verdicts and ask whether the review at
the time mentioned the defect.
- **Pros:** No reviewer model calls; shows directly whether the real pipeline
  lost a bug it saw.
- **Cons:** It cannot evaluate a prompt change, which is the question that
  matters. Records are overwritten per round, so earlier rounds are lost.
  Most records predate today's prompts or applied a user-installed skill.
  Noted as a possible one-off sanity check (Open questions), not the
  mechanism.

### Option E: Add a reviewer, or cut passes, on judgment
- **Pros:** Immediate.
- **Cons:** The post's own finding (item 8) and ADR-0055 argue against
  stacking reviewers. Cutting a pass without recall data trades a known cost
  for an unknown loss. Rejected.

### Option F: Option B, but run in CI on every reviewer-prompt change
- **Pros:** No one has to remember to re-score.
- **Cons:** It needs a model credential in CI and spends tokens on every
  push. Model output varies, so a recall floor would be a flaky gate. It
  becomes a new gate, which ADR-0055 rules out. Kept as an open question once
  noise is measured; not now.

## Recommended Decision

**Option B**, with these rules:

1. **Corpus.** A committed case file under `evals/reviewer-recall/` lists
   bug cases and control cases. A bug case is a DONE bug whose defect was
   introduced by a slice or a bug fix that can be identified. Each bug case
   records:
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
   - **A detectability call.** At confirmation, before any replay, a person
     marks the case `detectable` when a reader holding the base and case
     trees plus the slice's spec (for a bug fix, its bug record) could find
     the defect, as most local-code defects are. Otherwise they name the
     class that puts it out of reach: `cross-slice` (it shows only against
     another slice's code or contract that the change does not touch),
     `spec-level` (the spec asked for the behaviour), or
     `latent-environment` (it rests on a condition the trees do not show,
     such as one checkout per repo in bug 040, or no project scaffolded
     before the feature in bug 012). Each call carries a one-sentence
     reason. Only the `detectable` group counts toward the power floor
     (Kill criteria) and the headline recall, and only it is tuned against.
     The other groups are still replayed and reported on their own lines:
     their numbers check the calls. R-002 item 13 decides detectability by
     replay instead; that needs the harness, which is not built until the
     detectable count clears the floor.

   Controls are DONE slices that have been on `main` long enough to count
   as stable, that no bug names as the source of its defect, and that match
   a bug case's diff size. Their base follows the same landing rule. The
   split is assigned once by a stated deterministic rule. The test set is
   versioned and frozen, detectability calls included. New cases join the
   tuning set until someone deliberately bumps the test-set version.
2. **Where case facts live.** New bug records gain one optional frontmatter
   field, `introduced_by:`, filled at diagnosis when the history search
   finds the change. It is never gated. Legacy DONE records are **not**
   edited. Their backfill lives in the case file, because amending closed
   records needs owner approval (spec 102). Answer keys and detectability
   calls live only in the case file. They are eval data with no use inside
   an adopter's bug lifecycle.
3. **Replay.** A repo-only dev script replays the current baseline prompt of
   each pass that reviews a code deliverable: compliance, craft, arch,
   code-health, and bug-review for cases introduced by a bug fix. It runs
   against a scratch repo that holds only the case's base and case trees,
   with review artifacts stripped. The reviewer runs read-only. The model is
   pinned and recorded. Frame-critique, design-review and owner-review are
   out of scope for now: frame-critique reviews a spec before code exists,
   design-review attests servo's verdict instead of finding defects, and
   owner-review is a person, not a prompt.
4. **Matching.** A separate, tool-less judge call gets the answer key and the
   findings. It does not know which pass or prompt version produced them. It
   must quote any finding it credits. On the test set a person confirms every
   credit, so recall is never inflated by the judge. A person also labels a
   seeded sample of uncredited findings to estimate how many the judge
   missed. Labels are cached, so a later run reuses them.
5. **Metrics.** Per pass, recall at three stages: **found** (any credited
   finding), **blocking** (credited and tagged `[blocker]`, or under a
   non-`pass` verdict for the untagged passes), and **stopped** (blocking
   and the verdict withholds `pass`). Alongside: the flag rate on controls,
   cases only that pass caught, and host-reported cost. Recall is given per
   detectability group, `detectable` first. Every figure is printed as
   `k/n`; a percentage appears only when `n ≥ 10`.
6. **Re-score nudge.** Each result records a fingerprint of the prompt it
   scored. When a pass's current prompt fingerprint differs from its latest
   result, an advisory notice says so. It never blocks.
7. **Measure, don't cut.** This ADR adds, removes and gates no review pass
   on the eval's numbers. Changing a pass on the strength of a result is its
   own decision, with its own ADR citing the result.
8. **Boundaries.** The live run is on demand, under the developer's own
   host auth, and never a CI step. CI runs only the deterministic parts:
   case-file validation, harness tests with injected runners, and the
   fingerprint notice. The harness never calls servo and defines no
   servo↔jig contract. Apart from the `introduced_by:` field, nothing ships
   to adopters.

**Why B.** It is the only option that measures the prompts jig ships against
defects jig actually had, which is what "tune the primary" needs. The small
corpus is the real risk. The kill criteria turn that risk into a stop rule,
and 126-01 counts the detectable cases before any harness is built or any
model call is made.

### Relationship to other decisions

- **Extends [ADR-0014](./adr-0014-review-evidence-model.md)** — reads the
  same `VERDICT / SPECIFIC ISSUES` envelope and the ADR-0014 §3 rule that
  only `pass` clears. Changes no gate, record shape or stage map.
- **Consistent with [ADR-0055](./adr-0055-leanness-lens-folds-into-existing-passes.md)**
  — no new pass, lens or gate; it measures the existing passes.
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
  [ADR-0072](./adr-0072-diff-triggered-review-rules.md) / spec 127 owns
  turning misses into rules (post item 13). A miss this eval finds is an
  input to it, and 127's applied-check probe may reuse this harness.
  [ADR-0070](./adr-0070-gate-modes-off-observe-enforce.md) could host the
  re-score nudge as an observe-mode check once built.
  [ADR-0083](./adr-0083-commit-bound-verification-evidence.md) binds evidence
  to commits; results here record the eval checkout's commit for the same
  reason, with no dependency between the two. servo ADR-0053 / spec 048
  applies the same idea, re-scoring on definition change against a frozen
  labelled set, to servo's judges. No code is shared; both borrow the
  human-label audit shape of servo's `judge_audit` (servo spec 008-06).
  Open PR #230 (convention-rule ids) would make per-rule recall possible,
  but this ADR does not depend on it.

## Consequences

**Becomes easier:**
- A reviewer-prompt change can be judged by what it catches and what it
  over-flags on the fixed test set, not by how it reads.
- "How many escaped defects would the arch pass catch, at what cost and
  flag rate?" gets a `k/n` answer. So does "would the arch pass have caught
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
  corpus, an answer key and a detectability call in the case file. A
  changed call on a test case needs a test-set version bump, like a changed
  key.
- Every scored test-set run needs a person to audit the judge's credits.
- Model or judge changes break comparability. A result compares only with
  results from the same model id, judge fingerprint and test-set version.
- Small-N numbers invite over-reading. The report's `k/n` rule and the
  measure-don't-cut rule exist to resist that.
- **Known residual: survivorship.** The corpus holds only defects that
  escaped every pass that ran at the time. A defect a pass caught before
  merge never became a bug record, so the eval cannot see it. What it
  measures is marginal recall on escaped defects: a lower bound on what a
  pass is worth, not its full value. "Which passes earn their cost" stays
  partly a judgment, and rule 7 keeps a pass from being cut on that lower
  bound.

## Assumptions

<!-- Spec 064-02 / ADR-0020 §1–§2 — grounding-by-probe (risk-gated). -->

- **Corpus size (unverified, load-bearing).** Of 42 DONE bugs, about
  fifteen name the change that introduced them today. The rest need
  blame-based backfill. Some are drift against external host contracts that
  no review-time diff could show (e.g. bug 035, a Copilot marketplace
  descriptor jig never had). Estimated eligible pool: 15–25 before the
  detectability call. How many of those are `detectable` is unknown, and
  the floor counts only those. 126-01 counts them before any harness is
  built.
- **Review time can be approximated (unverified).** PR landings in the
  probed window are squash commits (one parent, titles end `(#NNN)`; the
  clones probed are shallow, so older landings were not checked). Direct
  landings keep the branch's commits (rule 1), so the base is found per
  case rather than always taken as the first parent. Either way the case
  state is the landed tree with that slice's review artifacts removed.
  Review-round fixes stay in it. That is acceptable, because the defect
  survived every round.
- **The current builders accept old trees (unverified).** Today's
  `review.py` must build prompts against specs as they stood at the case
  commit, including pre-spec-018 embedded slices, which `_slice_source`
  handles. 126-02 records any case it cannot build as `inconclusive`, never
  as a miss.
- **A headless run can be confined (unverified).** The host CLI can limit a
  replay to Read/Glob/Grep and keep user-global configuration, plugins and
  hooks out of it. If it cannot, the replay is not a faithful reviewer run,
  and 126-02 stops.
- **Host-reported cost is available (unverified).** `claude -p` JSON output
  carries usage and cost per run, so cost can be summed without a price
  table.
- **Low training contamination (unverified).** jig's bug records are public.
  A model that has seen them could "find" a bug it remembers. See Kill
  criteria.

## Kill criteria

- **Corpus too small to measure.** If fewer than **10 `detectable`
  test-set bug cases** survive eligibility (about 15 `detectable` in total
  at the planned 1:2 tuning:test split), shelve the numeric eval. Cases in
  the other groups do not count toward this floor. At n = 10 and 50%
  recall, the 95% Wilson interval is 0.24–0.76, one case moves recall by
  10 points, and a paired comparison needs about 6 of 6 discordant cases in
  one direction before a sign test reaches p < 0.05. That is an anecdote
  set, not a metric. Keep the corpus as a qualitative replay set and
  revisit when the bug board grows. Absolute recall becomes useful (±~20
  points) at about 20 `detectable` test cases.
- **The judge cannot be trusted.** If, on two consecutive audited runs, the
  sampled miss rate of uncredited findings exceeds 0.2 (servo 008-06's
  provisional pass-miss-rate floor), fall back to full human labelling or
  shelve.
- **Noise swamps signal.** If repeated runs of one prompt on one model
  differ, on the `detectable` group, by as much as the prompt changes being
  compared, the eval cannot tell changes apart. Stop and re-plan (repeats,
  or a different matcher).
- **Nobody runs it.** If the re-score nudge stays unanswered across three
  consecutive prompt changes to the same pass, the cost is higher than the
  owner will pay. Demote the nudge and record why.
- **Contamination.** If replays credit findings that the case's diff and
  tree could not support, the model is likely remembering. Credits on cases
  not marked `detectable` are the first place to look: each is either a
  wrong call (fix the case) or memory. Restrict the test set to defects
  filed after the reviewer model's training cutoff, or shelve.

## Open questions

- **Repeats.** One run per case keeps cost down. Is that enough to compare
  two prompts, or does a decision-grade run need three per case? Settle it
  after 126-02 measures run-to-run noise on the tuning set.

  **Resolved (owner, 2026-12-21):** decide after 126-02 measures run-to-run
  noise, as drafted.
- **Split rule.** A hash split is unbiased in time. A chronological split
  (test = most recent bugs) resists contamination and matches the forward
  question. The draft uses the hash rule; revisit if the contamination kill
  criterion fires.

  **Resolved (owner, 2026-12-21):** hash split, as drafted.
- **Scoring the historical records once (Option D).** A one-off pass over
  the recorded verdicts of the corpus's own cases would show whether the
  real pipeline saw and lost any of them. Is that worth one judge run as a
  baseline?
- **Frame-critique.** When should cases whose defect sits in a spec or ADR,
  not in code (bug 026's grounding rule scoped in ADR-0020 is one), become
  frame-critique cases? Proposed trigger: 10 such cases. The `spec-level`
  group (rule 1) now gives the count.
- **Overall.** Is the direction accepted, and on what condition?

  **Resolved (owner, 2026-12-21):** accepted on condition that 126-01
  counts the usable (`detectable`) cases before any harness is built; if
  the count misses the floor, the corpus kill criterion applies.
- **Replaying the other groups.** Cases not marked `detectable` are
  replayed so their numbers can check the calls and flag contamination
  (rule 1). They cost model calls but add nothing to the headline. Replay
  them on every run, or only on test-set runs?
