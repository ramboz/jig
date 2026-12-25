---
status: draft
---

## Slice 126-02 — Replay, judge and audit

**Goal:** one command replays a prompt against each case and prints the stage each case reached; a second measures, once,
how much a re-run alone moves the answer.

**Before any code:** slice 01 reports `gate: build`. Three results are written in this slice first. (1) A probe: the host's
headless mode runs a given prompt in a scratch repo with no user or project config and no network, can run that repo's
suite, runs on a pinned model and reports usage. If it cannot, stop. (2) A pilot: 3 to 5 `high` `detectable` tuning
cases, 3 runs each, by hand. If fewer than 3 are caught at least once, stop and keep the case file as a list. (3) A
spot replay, by hand, on the pilot cases: each case replayed with `review` §2 as it stood before PR #353 added checks 6
and 7 and as it stands after, once headless on the pinned model and once through one native reviewer. If the two
reviewers lose or gain different cases, record that results speak only for the bare reviewer (ADR-0071,
Assumptions), and go on.

**Acceptance Criteria:**

1. For each case, `run` builds a scratch repo of two commits: the base tree on `main`, with `origin/main` at it, and the
   case tree on `HEAD` with a neutral message. The case's own review evidence (v2 verdict files, the deviation logs of
   the slices it covers) is left out, those slices' status is set back to an open one, and host config folders
   (`.claude/`, `.codex/` and the like) are left out of both commits. A test inspects a built repo, one case covering
   two slices of one spec among them.
2. The prompts are read from the eval checkout: the fenced prompt in `review/SKILL.md` §2 for every case, and `fix` step
   5's questions for every bug-fix case, with the base and the files of every slice the case covers (or the bug record
   or note) filled in, as one v3 review of a branch lists all its slices.
3. Each run of a case, prompt and repeat is one headless run in its scratch repo on the model `--model` names, which is
   required. The reviewer may read files, run git and run the case's suite in the sandbox. A suite that cannot start, a
   reply with no `pass` or `fail` line, a timeout or a login failure is `inconclusive`, never a miss. Replies and
   host-reported usage go under `--out DIR` (default: a new temporary folder), never into the repo.
4. A judge with no tools gets the answer key and the reply's findings, not the prompt, the split, the source or the call.
   It returns the findings it credits, each with a verbatim quote; a quote that is not in its finding is dropped and
   counted as a judge error. Controls get no judge: a control is flagged when its reply is `fail` or names a blocker.
5. `audit <run-id>` shows each credit with no cached label and a seeded sample of up to 20 uncredited findings; a person
   answers yes or no to each. Labels are cached by the sha256 of key and finding, and override the judge. A test-set
   result stays `unaudited` until every credit has a label; a sampled miss rate above 0.2 marks it `unverified` (0.2 is
   not, 0.21 is).
6. `run` prints one row per case: id, source, call, confidence and stage. The stages are `found` (a credited finding),
   `blocking` (tagged blocker; for `fix`'s questions, which have no tags, credited under `fail`), `stopped` (blocking,
   and the reply is `fail`), `missed` and `inconclusive`. Then `k/n` per source, per call and for the cases that cover
   more than one slice, `high` `detectable` first, with and without `low` calls, never a percentage; the flagged
   controls; the inconclusive count; and the summed host-reported cost. With `--repeats K`, a case's stage is the
   highest one that more than half its conclusive runs reached, and a case whose runs disagree between caught and
   missed is marked `unstable`.
7. `run --plan` prints the runs and judge calls it would make and calls no model. `run` refuses a plan over `--max-runs`
   (default 100): 100 runs start, 101 do not unless the cap is raised. There is no price table.
8. `noise --model <id>` runs every tuning case and control three times per prompt and writes
   `v3/tools/reviewer-recall/noise.json`: per stage, the cases that reached it in some runs only; the controls that
   flipped; `kill`, true when more than a third of the `high` `detectable` tuning cases caught at least once split at
   `found`, or fewer than three were caught; `repeats`, 1 when nothing split, else 3; and the `high` `detectable` cases
   no run caught. With an injected runner that alternates on one case, that case splits and `repeats` is 3; a constant
   runner gives 1; a runner that never catches lists every case and sets `kill`.
9. No CI step or test calls a model. `v3/tests/test_reviewer_recall.py` covers ACs 1 to 8 with injected reviewer and
   judge runners.

**Check:** the tests for ACs 1 to 9; the probe and the pilot results are in this file before the code.
