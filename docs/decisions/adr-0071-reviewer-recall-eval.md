---
status: Proposed
---

# ADR-0071: jig's reviewer prompts are replayed offline against jig's own past defects

## Status

Proposed (2026-12-25). Re-anchored on v3 from `main`'s ADR-0071 (Accepted 2026-12-22, `00e197e`), with the same
decision rewritten against v3's review. On `main` it passed its fifth frame critique, after four `needs-changes` rounds
(`docs/decisions/reviews/adr-0071-frame-critique.md` at `00e197e`). The owner re-accepts it after a fresh frame critique
of this text. On v3, five frame critiques found needs-changes, each fixed in its own commit on the port branch, and
the sixth passed.

## Context

**What the post says.** The Claude Code team reviews its reviewers ([R-002](../research/R-002-claude-code-verification-assessment.md)
item 12). For each past incident it rebuilds the repo at review time, writes a one-sentence answer key and credits
only findings that describe that bug. Merged, stable changes are the control for over-flagging, and a tuning set is
kept apart from a fixed test set. Item 8 adds that tuning the one reviewer beats stacking a second one. Tuning needs
something to check an edit against.

**What v3 runs.** Half of v3's proof is a review by someone else (`v3/plugin/index.md:3-6`). There are two reviewer
prompts: the `review` skill's §2 prompt (`v3/plugin/skills/review/SKILL.md:26-46`) and the questions in `fix` step 5
(`v3/plugin/skills/fix/SKILL.md:92-99`). The skill prefers a native host reviewer and hands it jig's prompt
(`review/SKILL.md:8-11`; ADR-0076 §8 delegates PR review to native agents). The prompt gives the reviewer the diff
`<base>..HEAD` (`:28`) and asks it to run the suite (`:36`). For a feature, one review covers the whole branch and all
its slices (`:63-64`). The prompt keeps changing: `review/SKILL.md` has 12 commits on `v3-poc`, the latest adding
checks 6 and 7 (PR #353, spec 156), and spec 159 (draft) changes it again. Nobody measured what any of these edits
catch or lose.

**What v3 measures.** Nothing about the reviewer. `evals/` scores v2's skill routing with a lexical scorer and no model
call (`evals/README.md:1-12`), and slice 137-05 removes it (`docs/specs/137-jig-on-v3/slice-05-v2-removed.md:17`). The
137-04 cycle review scores merged work against a rubric, not the prompt against known defects.

**What corpus exists.** `v3-poc` holds 47 numbered v2 bug records (42 `DONE`), nine fixed `B-` notes and 11 commits
with a `Jig-Bug` trailer. On `main`, about fifteen `DONE` records named the change that introduced them, and the
eligible escapes were estimated at 15–25. v3 records only a `pass` (`review/SKILL.md:50-52`), but its squash commits
often name the blockers earlier fresh reviews raised (fb6e1cb, PR #298, names five, fixed in four commits with
regression tests on the PR head), and every round, failed ones included, stays in the hosts' session logs for as long as
each host keeps them: `v3/tools/cost.py` already reads their subagents, gives each the `item=` of the `jig tag` line
run before it (`review/SKILL.md:13`), and names a review by the subagent's type or description (`cost.py:510-514`,
`:683`). So earlier-round catches come from those logs, from named
blockers, from v2-era verdict files in git history and from PR comments. `main`'s probe found six
code-review verdict files that went from `needs-changes` to `pass`, four of them with a recoverable tree and about
nine blocking findings.

**Constraints.** No new hook guard type (ADR-0076 §1, `adr-0076-v3-architecture.md:86-88`). §1 leaves CI as the
boundary, so a CI gate is not ruled out there; this ADR decides against one (Option F). Any reviewer may produce the
`Jig-Review` trailer (§7, `:205-208`), so the eval measures jig's prompt, not a host's; that its results carry over
to a host's reviewer is an assumption. Cost is read from what the host reports, as `v3/tools/cost.py` does (spec
141), never from a price table. Spec 137 keeps new features out of the release cycle
(`docs/specs/137-jig-on-v3/spec.md:79-81`).

## Options considered

### Option A: status quo, judge prompt edits by reading them
Free, and dogfooding still surfaces gross misses as bugs. Rejected: an edit that loses a catch stays invisible until a
bug ships and someone traces it back, and "tune the primary" has nothing to check against.

### Option B: offline, per-case replay against jig's own past defects (chosen)
A case file lists escapes and earlier-round catches, each with an answer key and a person's call on whether a reviewer
could have seen it, plus clean controls and a frozen test set. A dev-time harness replays each prompt against the
tree the defect was in; a blind judge credits matching findings and a person audits the credits. It uses defects jig
really had, tells a prompt author case by case what an edit lost or gained, and adds no gate. It costs model calls
and a person's time per run, and the corpus is small, so it answers per case, not with a rate.

### Option C: a synthetic seeded-defect benchmark
Large and cheap, with free answer keys. Rejected: it measures what the author imagines defects look like. jig's real
ones are mostly contract and omission defects (bug 014's claim scope, bug 023's host read from the wrong variable,
bug 039's missing back-edge), which mutants do not resemble.

### Option D: score the historical verdict files instead of replaying
No reviewer calls. Rejected as the mechanism: it cannot evaluate a prompt edit, and most records predate today's
prompts. Its records feed B instead: a finding an earlier round raised becomes a case.

### Option E: add a reviewer, or drop a check, on judgment
Immediate. Rejected: the post's item 8 argues against stacking reviewers, spec 159 rules out a vote among reviewers
(`docs/specs/159-disputed-blockers/spec.md:42`), and dropping a check without data trades a known cost for an
unknown loss.

### Option F: Option B, run in CI on every prompt edit
Nobody has to remember. Rejected on its own grounds: it puts a model credential in CI, spends tokens on every push,
and sets a floor on catches that a re-run alone can move, so the gate would be flaky.

## Decision

We will replay jig's two reviewer prompts offline, one case at a time, against defects jig really had, under these
rules. Spec [126](../specs/126-reviewer-recall-eval/spec.md) builds it.

1. **Corpus.** One case file. A case is the smallest diff a v3 review would have covered: one fix or one slice, widened
   to a spec's first slice only when the defect lies between slices. *Escapes*: a `DONE` v2 bug record, a `B-` note or a `Jig-Bug` fix whose defect came in with a change someone
   can identify. The case is the tree where that change landed; the base is the default branch just before it. When
   the defect lies between slices of one spec, the base is the default branch just before that spec's first slice,
   and the case is in reach: one v3 review covers all of them. Other work that landed in between stays in that diff.
   *Earlier-round catches*: a finding that a v2 code-review verdict file held under a non-`pass`
   verdict that a later round cleared, read from git history or PR head refs; a blocker that a v3 commit or PR
   message names as raised by an earlier review, whose case tree is the parent of the commit that fixed it on the PR
   head ref, with the PR base as base; a review round that a host session log holds, replying `fail` or tagging a
   finding as a blocker in a native reviewer's own format (`review/SKILL.md:11`), whose case tree is the HEAD that review saw, counted only while that commit can be reached (on the PR head ref, say); or a
   maintainer's rejection before merge. The last three are entered by hand. From a log the case file keeps only the
   commit, the item and the quoted finding, never a transcript, and nothing is copied out of the logs before slice
   126-01 runs (owner, 2026-12-25). One defect is one case: a finding several sources name (a squash message and the
   log of the same round, say) lists them all and counts once.
   The case is the tree that round reviewed, and it counts only once a person has confirmed
   the defect is visible there (for a named v3 blocker, the fix's regression test failing on that tree). Every case has a one-sentence answer key and a person's call, made before any replay:
   `detectable`, or the class that puts it out of reach (`cross-spec`, `spec-level`, `latent-environment`), with a
   reason and a confidence, `high` or `low`. `cross-spec` (a defect between specs) replaces v2's `cross-slice`, and
   `diff-only` is gone: the replay has the diff. Size-matched clean slices are the controls. A hash split, keyed so
   that one round's findings stay together, makes a tuning set and a test set; the test set is versioned and frozen.
2. **Where facts live.** Only in the case file. No bug record, note or verdict file is edited; v2's records are
   history (`docs/specs/137-jig-on-v3/spec.md:84-86`), and v3's notes carry no frontmatter.
3. **Replay.** The `review` §2 prompt runs on every case, and `fix` step 5's questions on every bug-fix case, as the
   eval checkout has them. The reviewer gets what the prompt names: the case's diff, the files of every slice the
   case covers or the bug report, and a checkout of the case tree in which it may run the suite. The run is sandboxed:
   no network, so it cannot look up jig's public bug records, and the case's host config (`.claude/` and the like)
   removed. A case whose suite cannot run there is `inconclusive`, never a miss. The model is pinned and recorded. The
   reviewer is that bare model; a native reviewer's own additions are out of scope, as they cannot be pinned.
4. **Matching.** A tool-less judge gets the answer key and the findings, not the prompt or its version. It quotes any
   finding it credits. On the test set a person confirms every credit and labels a seeded sample of uncredited
   findings; labels are cached.
5. **Report, per case.** The stage each case reached: `found` (a credited finding), `blocking` (tagged blocker; for
   `fix`'s questions, which have no tags, a credited finding under `fail`), `stopped` (blocking, and the reply is
   `fail`), `missed` or `inconclusive`. Comparing two results lists the cases lost and gained between caught and
   missed only. Counts print as `k/n`, `high` `detectable` first, with and without `low` calls; never a percentage.
6. **Re-score nudge.** Each result records a fingerprint of the prompt text it scored. When a prompt's fingerprint
   differs from its latest result, an advisory notice says so, with the repeats the noise measurement set. It never
   blocks.
7. **Measure, don't cut.** No change to a prompt, the review skill or `jig check` follows from a result on its own;
   that is its own decision, citing the result.
8. **Boundaries.** The live run is on demand under the developer's own host login, never in CI. CI runs only the
   deterministic parts: case-file checks, harness tests with injected runners, and the nudge. No result fails
   `jig check` or a CI job: this ADR adds no gate, by its own choice (Option F). The harness lives in `v3/tools/`,
   beside `cost.py` and `landed.py`, outside the plugin and its 3,000-line cap (`v3/tests/test_size.py:8-9`).
   Nothing ships to adopters.
9. **Timing.** Built after `v3.0.0-rc.1`, as specs 158 and 159 are.

**Kept from `main`'s owner answers (2026-12-21):** a case-by-case regression replay, not a recall metric; a hash
split; and slice 126-01 counts the usable cases before any harness is built.

## Consequences

- A prompt edit, such as spec 159's, can be checked case by case on the test set, for jig's prompt on the pinned bare
  model: which known defects it still catches, which it lost, and which clean controls it now flags. It cannot show
  that it catches more overall, nor, by itself, what the native reviewer the skill prefers does with the edit.
- R-002's cost question has an answer: whoever edits a prompt re-scores it under their own login.
- Each new case needs an answer key and a call; a changed call on a test case needs a test-set version bump; every
  scored test run needs a person to audit credits.
- A new model or judge breaks comparability: results compare only with the same model, judge and test-set version.
- Survivorship remains. Escapes got past every round at the time. The repo keeps no failed verdict; the host logs keep
  every round only until each host deletes them, and nothing is copied first (owner, 2026-12-25), so rounds older
  than the logs slice 126-01 finds stay invisible.

## Kill criteria

- **Too few cases.** Fewer than 10 `high` `detectable` test-set cases from both sources: do not build slices 126-02
  and 126-03; keep the case file as a list to replay by hand. 10 is a judgment of when a harness is worth its upkeep.
- **The judge cannot be trusted.** A sampled miss rate above 0.2 on two audited runs in a row: label everything by
  hand, or shelve.
- **Noise swamps signal.** Of a prompt's `high` `detectable` tuning cases caught at least once in three runs, more
  than a third split between caught and missed, or fewer than three were caught: that prompt gets no lost or gained
  lists, and if it is the review prompt, 126-03 is not built.
- **Nobody runs it.** The nudge goes unanswered across three edits of the same prompt: demote it and say why.
- **Contamination.** Credits the replay's inputs cannot support mean the model remembers jig's public records:
  restrict the test set to defects filed after the model's training cutoff, or shelve.

## Assumptions

- **The corpus clears 10 (unknown, load-bearing).** A defect between slices of one spec, which `main` called
  `cross-slice`, is now in reach, so v3's unit can only add `detectable` cases. Slice 126-01 counts before anything
  else is built.
- **v3 rounds give a first read.** Named v3 blockers and rounds read from host logs are branch-sized and on v3 code and
  prompts, and they count toward the 10; reported on their
  own line, they give a cheap first check of the next two assumptions and of "the v3 prompt reads old trees".
- **Slice-sized diffs stand for branch-sized ones (unverified).** v3 reviews a feature's whole branch once
  (`review/SKILL.md:63-64`), so the live reviewer usually sees a larger diff than a case does. The cases an edit loses
  and gains on a case's diff are assumed to be the ones it loses and gains on the branch diff; a larger diff could hide
  a catch that a smaller one shows.
- **Results carry over to the native reviewer (unverified, load-bearing).** The skill prefers a native host reviewer
  handed jig's prompt (`review/SKILL.md:8-11`); the replay scores the prompt on a bare pinned model with host config
  removed. The cases an edit loses and gains on the bare reviewer are assumed to be the ones it loses and gains on the
  native one. Slice 126-02's spot replay tests this before any harness code: if the native reviewer loses or gains
  different cases, results speak only for the bare reviewer.
- **The v3 prompt reads old trees (unverified).** It names only a diff and slice or bug text, so it should apply to
  v2-era cases; a case it cannot fill in is `inconclusive`.
- **A headless run can be sandboxed (unverified).** The host can run a given prompt in a scratch repo with no user or
  project config and no network, run the case's suite, pin a model and report usage. If not, 126-02 stops.
- **Old suites still run (unverified).** A v2-era case runs v2's suite as it stood at that commit, offline and on
  today's Python. A large `inconclusive` share would argue for replaying without the suite, in its own decision.
- **Old controls are clean (unverified).** A flagged control is a lead for a person, not a measured over-flag.
