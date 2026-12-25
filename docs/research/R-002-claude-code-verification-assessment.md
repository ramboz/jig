---
status: CONCLUDED
topic: The Claude Code team's verification practices read against jig and servo
created: 2026-11-21
related:
  - docs/decisions/adr-0071-reviewer-recall-eval.md
  - docs/specs/126-reviewer-recall-eval/spec.md
  - docs/bugs/B-check-base-shadowed-by-tag.md
  - docs/bugs/B-check-stale-after-retarget.md
  - docs/refinement-todo.md (a repo-owned `verify` skill)
---

# R-002: The Claude Code team's verification practices, read against jig and servo

> This is an **open investigation**, not a decision and not committed work.
> A decision belongs in an ADR (`docs/decisions/`); committed work belongs in
> a spec (`docs/specs/`). This note holds the question, sources, and
> pros/cons *before* either of those is warranted — see
> [ADR-0054](../decisions/adr-0054-research-notes-artifact-convention.md).
>
> **Re-anchored on v3 (2026-12-25).** Written and promoted on `main` (`00e197e`, PRs #256 and #369). The owner moved
> the work to `v3-poc`: the question and the post's claims below are unchanged, and the rest is re-read against v3.
> What v3 already covers was not ported; see "Not ported to v3".

## Question

The Claude Code team says Claude writes and reviews about 90% of its code, and
that what makes that safe is how agents verify their work. Which of the
practices in "How the Claude Code team thinks about verification" do jig and
its sibling servo already embody, where are the gaps, and which are worth
adopting?

## Sources / findings

**Provenance.** Primary source: "How the Claude Code team thinks about
verification", claude.dev blog
(`claude.dev/blog/how-the-claude-code-team-thinks-about-verification/`,
2026-11-16). Both it and the New Stack coverage
(`thenewstack.io/anthropic-claude-code-verification/`, 2026-11-20) were
egress-blocked from the authoring environment; the owner supplied the full
text of the primary post on 2026-11-21 and this note is written against that
text. The New Stack figures below come from search snippets only and are
marked as second-hand.

### What the post claims, mechanism by mechanism

Short quotes are verbatim from the primary post.

1. **Verification loops are what make delegation scale.** "Verification loops
   are the building block that lets you delegate more work to Claude." A
   separate grader checking work against a rubric "improved task success by up
   to 10 points over a standard prompting loop" on structured file generation.
   Repeated failures should be turned into a hook or a CLAUDE.md rule.
2. **Test-suite failure modes.** "If your tests are flaky you'll train the
   agent to run them again rather than fixing the failing code." Slow tests mean
   fewer runs; heavier tests belong before commit.
3. **Three test types worth investing in.** End-to-end (hard to fool; a feature
   map doubles as the agent's rubric), property tests (round-trip, invariants,
   idempotency, equivalence — edge cases "not created with the same bias as the
   agent that created the original code"), and differential tests (old system
   as the oracle; normalise noise; keep a list of approved differences).
4. **Verification means running the change.** "Running the app end to end
   matters more than tests." Codify how to boot and drive the app in a skill
   named `verify` under `.claude/skills/`, close to the code; "Claude knows to
   use the verify skill before committing changes." Treat it as the smoke-test
   harness and make it fast and reliable.
5. **Failing checks decide what needs a person.** "If a check is still failing
   after three rounds, Claude stops and brings in a human."
6. **Code owners write their own checks**, and "When a check pulls in a
   reviewer, it should say why".
7. **Reliability checks trigger on the diff.** A 39-item checklist, each item
   with "a trigger that can be read from a diff, a check, and the incidents or
   PRs behind it". Claude runs only the matching items, "usually 3 to 10–so
   nobody has to memorize past outages."
8. **One reviewer, multiple rounds.** "Adding a second, more expensive,
   reviewer on top of the primary one is often a worse approach than tuning the
   primary." A per-area `REVIEW.md` tells the reviewer what to watch; each round
   is pointed "at context from earlier rounds and past failures rather than
   re-checking everything from scratch."
9. **Changes can't modify their own checks.** "If a change can modify the check
   that judges it, the check is broken." Code Review reads `REVIEW.md` from the
   base branch, never the PR. Reviews are bound to commits: "A passing review on
   an out-of-date commit means nothing."
10. **Cheap checks first.** Tests, build, and linter run before a PR opens,
    enforceable with a hook that runs tests when Claude finishes.
11. **Verification stamps and a commit gate.** Each commit is stamped with how
    it was verified; "The stamp even includes "none" so we can query for commits
    that weren't verified." A commit gate blocks a commit when the session lacked
    `/code-review` or `/verify`, with **off / observe / enforce** modes. Observe
    logs what would have been blocked so false positives can be reviewed. A
    commit message can carry an explanation instead of verification, and after
    two blocks in a session the next commit is let through so Claude doesn't get
    stuck.
12. **Review the reviewers.** Track reverts, maintainer rejections before merge,
    and a size-matched clean control. Formally: rebuild the repo at review time
    for each past incident or revert, write a one-sentence answer key, and credit
    only findings that describe that bug; use merged, stable changes as an
    over-flagging control; keep the tuning set apart from the fixed test set;
    measure recall separately for raw findings, post-verification, and the final
    review, so you can see a pipeline losing bugs it found. Rank findings by
    importance (Code Review tags Important / Nit / Pre-existing). Tune recall
    until the next gain would be overfitting.
13. **Turn misses into rules.** Mine human review comments and reverts for
    patterns that occur in at least two PRs and are identifiable from a diff;
    three agents try to disprove each candidate and a human approves it in a PR.
    Separately, replay three bug finders against an incident PR: if at least two
    find it, it is detectable; a miss on a small diff becomes a `REVIEW.md` rule.
14. **Flaky tests.** Claude can't skip them, add sleeps, or retry until they
    pass; without a root cause it deletes the test and writes down why.
15. **Prune.** "Test suites, verification steps and .md files only grow if you
    let them, so we tidy them up on a routine."

**Second-hand (New Stack, via search snippets):** merged PRs more than doubled
between June and September and the revert share fell by more than 40%, but
Anthropic did not isolate verification's contribution, and it has not published
false-positive or false-negative rates for its reviewers. Read the post as a
practice report, not as evidence of effect size.

### Where jig stands on v3

Read 2026-12-25 against `v3-poc` at `9fc34ed`.

| Mechanism | jig on `v3-poc` |
|---|---|
| Run the change (4) | No repo-owned way to boot and drive the app. Spec 156 leaves "Running the real app" out (`docs/specs/156-tests-you-can-trust/spec.md:38`); parked as one entry in `docs/refinement-todo.md`. |
| Cheap first (10) | `build` runs the whole suite after each AC (`v3/plugin/skills/build/SKILL.md:27`); spec 158 (draft) asks for one full run before the review (`docs/specs/158-suite-once/slice-01-build-skill.md:12-13`). The reviewer runs the suite too (`v3/plugin/skills/review/SKILL.md:36`). |
| Can't modify own checks (9) | The checker runs from the PR base (`.github/workflows/jig-check.yml:5-7,38-47`, spec 132-04) or from ramboz/jig as an action (`v3/ci/check/action.yml:4-5`, spec 140). The secret allow-list and project list are read at the base (`v3/plugin/index.md:52-53`; `v3/plugin/jig/projects.py:99-108`). Open: a tag can stand in for the base, and a base retarget starts no run (the two `B-` notes). |
| Bound to a commit (9, 11) | `Jig-Review` names the reviewed tree (`review/SKILL.md:56-60`), and any later change but a status makes it stale (`v3/README.md:49-53`). No `none` stamp: a go-ahead with gaps goes in the PR description, and "No trailer or label records it" (`docs/decisions/adr-0085-ask-when-attended-enforce-when-not.md:109`). |
| Off / observe / enforce (11) | One set of findings: ask when a user is present, enforce when none is (`adr-0085…md:88`). CI warns on gaps and refuses them with `--strict` (spec 152; `v3/ci/README.md:33-35`); jig's own CI is strict (`jig-check.yml:67-73`). Unattended, the Stop hook lets a run end after three blocks as a hand-off, never as done (`adr-0085…md:124`; `v3/plugin/jig/hook.py:246`). |
| Diff-triggered checklist (7, 13) | None. `fix` step 3a's bounded sweep fixes the pattern, not only the first hit (`v3/plugin/skills/fix/SKILL.md:50-62`). |
| Three rounds then a human (5) | Spec 159 (draft): after three failed reviews, the owner decides (`docs/specs/159-disputed-blockers/spec.md:28,55`). |
| Review the reviewers (12) | Nothing measures the reviewer prompt; `evals/` scores v2's skill routing (`evals/README.md:1-12`) and goes with v2. → ADR-0071 (Proposed), spec 126 (draft). |
| Property tests (3) | Left to each project by the owner (`docs/specs/156-tests-you-can-trust/spec.md:39`). |

Already aligned: a fresh reviewer who did not build the work (`review/SKILL.md:8-11`) is the post's separate grader. The
flaky-test rule (`build/SKILL.md:36-37`, `fix/SKILL.md:47-48`) is item 14, except that v3 asks the owner rather than
deleting the test. `build` forbids weakening a test (`build/SKILL.md:33-34`), and the reviewer asks what a changed test
no longer checks (`review/SKILL.md:41-43`).

**The post's commit gate** (item 11), which `main`'s note left unowned, is covered on v3 without a new gate. Unattended,
the Stop hook blocks with the next step until `jig check` passes or the run hands off (`adr-0085…md:113-131`), and CI
with `--strict` refuses missing proof (`.github/workflows/jig-check.yml:69-73`). With a user present the agent asks.

**servo's half** is being ported separately onto servo's `v1-poc`. It is not checked from this repo.

**Related in-flight work:** jig PR #230 (R-001, the Cloudflare ADLC read) is still open against `main` (checked
2026-12-25). It overlaps on rule severity and promotion (items 11–13) and on fix-evidence separation (item 9).

## Options / pros & cons

- **Adopt as structure, not as a copy.** Most of the post is already v3's rules (above). The gaps left are a reviewer
  nobody measures, two CI defects, and no repo-owned way to run the app. Preferred.
- **Add a second reviewer.** Rejected by the post's own finding (item 8); spec 159 also rules out a vote among
  reviewers (`159 spec.md:42`). Measure the one prompt first (ADR-0071).
- **Make everything refuse at once.** Rejected: ADR-0085 asks when a user is present, and a repo opts into refusal with
  `--strict`.
- **Differential tests.** No migration consumer; noted, not promoted.

## Open questions

- One `verify` skill across hosts, or one per host? It waits on the refinement entry's trigger.
- `main`'s other questions are settled on v3: the eval's cost falls on whoever edits a prompt (ADR-0071 rule 8), and
  the job runs the checker from the base without `pull_request_target` (`jig-check.yml:14-16`).

## Conclusion

Promoted to, on `v3-poc`:

- [ADR-0071](../decisions/adr-0071-reviewer-recall-eval.md) (Proposed) / [spec 126](../specs/126-reviewer-recall-eval/spec.md)
  (draft, built after `v3.0.0-rc.1`): jig's two reviewer prompts replayed against jig's own past defects.
- [B-check-base-shadowed-by-tag](../bugs/B-check-base-shadowed-by-tag.md) and
  [B-check-stale-after-retarget](../bugs/B-check-stale-after-retarget.md): two defects in v3's own `jig-check`, found
  by `main`'s ADR-0082 reviews. Each needs a `fix` PR.
- `docs/refinement-todo.md`, "a repo-owned `verify` skill": ADR-0073 and spec 128, parked.

### Not ported to v3

`main`'s text of each of these is in its history at `00e197e` (`git show 00e197e:<path>`).

- **ADR-0070 / spec 125** (gate modes) and its `observe` refinement entry → `docs/decisions/adr-0085-ask-when-attended-enforce-when-not.md`
  and `docs/specs/152-gaps-and-strict/spec.md`: a finding warns by default and a repo opts into refusal with `--strict`.
  Its per-gate config goes against ADR-0076 §7 (`docs/decisions/adr-0076-v3-architecture.md:200`).
- **ADR-0072 / spec 127** (diff-triggered review rules) → `v3/plugin/skills/fix/SKILL.md:50-62`, the bounded class
  sweep. The rest is a label and a gate, and v3 adds no guard types (`adr-0076-v3-architecture.md:86-88`).
- **ADR-0082 / spec 148** (gate definitions from the base) and the ADR-0051 amendment → `.github/workflows/jig-check.yml`
  runs the checker from the PR base (spec 132-04), and `v3/ci/check/action.yml` from ramboz/jig (spec 140). `jig upgrade`
  deletes the job it rebuilt (`docs/specs/137-jig-on-v3/slice-08-upgrade.md:28`). Its findings that still apply are the two `B-` notes.
- **ADR-0083 / spec 149** (commit-bound evidence) → `v3/plugin/skills/review/SKILL.md:56-60` binds the review to the
  tree, and `docs/decisions/adr-0084-landing-judged-by-content.md` reads the trailers before merge. Its `none` stamp
  goes against ADR-0085 (`adr-0085-ask-when-attended-enforce-when-not.md:109`).
- **Spec 129-01** (tests green before review) → `v3/plugin/skills/build/SKILL.md:27` runs the whole suite already;
  `docs/specs/158-suite-once/slice-01-build-skill.md:12-13` asks for one run before the review.
- **Spec 129-02** (three rounds, then a person) → `docs/specs/159-disputed-blockers/spec.md:28,55`; unattended,
  `v3/plugin/jig/hook.py:246`.
- **Spec 129-03** (property-test nudges) → `docs/specs/156-tests-you-can-trust/spec.md:39`, the owner's scope line.
- **The six frame-critique files** → v3 writes a frame critique into the ADR's `## Status`
  (`v3/plugin/skills/decide/SKILL.md:77-87`).
- **Bugs 048, 049, 050, 051 and 054** (v2's `jig-governance` job) → v3 has no such job, and its `jig-check` already
  avoids each: `v3/plugin/jig/gitx.py:242,305,353` (renames), `v3/ci/README.md:33-35` (no protected-path rule),
  `.github/workflows/jig-check.yml:38-47` (checker outside the PR's files), `gitx.py:235` (quoted names) and
  `jig-check.yml:30` (the job is named `jig-check`). They stay on `main` as v2 bug records.
- **The board rows** → v2's boards are frozen (`docs/specs/README.md:1`, `docs/bugs/README.md:1`); `jig status` lists
  specs.
