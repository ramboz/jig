---
status: draft
---

## Slice 126-03 — A result per prompt, and a re-score nudge

**Goal:** each audited run leaves a result tied to a fingerprint of the prompt it scored, with the cases lost or gained
since the last one; a notice says when a prompt has changed since its last result.

**Before any code:** slice 02 is done, `noise.json` is committed with `kill` false for the review prompt, and each prompt
has one audited test-set run at the repeats `noise.json` sets.

**Acceptance Criteria:**

1. `fingerprint` prints one sha256 per prompt (`review`, `fix`) and one for the judge's prompt, over the text slice 02
   AC 2 reads. Two runs print the same. A one-character edit inside the fenced prompt in `review/SKILL.md` changes only
   the `review` fingerprint; an edit elsewhere in that file changes none.
2. An audited run writes `v3/tools/reviewer-recall/results/<split>/<prompt>.json` and replaces the one there; git keeps
   the history. It holds the prompt and judge fingerprints, the model id, the eval checkout's commit, the test-set
   version, the repeats, each case's stage, the `k/n` counts, the flagged controls, the cost, the audit state, the
   sampled miss rate and the date. A test-set run that is still `unaudited` writes nothing in the repo.
3. When the replaced result has the same model, judge fingerprint and test-set version, and `noise.json` has `kill`
   false for that prompt and model, the new result lists `lost` (caught before, missed now), `gained` (the reverse) and
   the controls newly flagged or cleared. A move among `found`, `blocking` and `stopped` is not listed. A listed case
   whose runs disagreed in either result is marked `unstable`.
4. `report` prints each prompt's `lost` and `gained` first. Then, per prompt, `found`, `blocking` and `stopped` as `k/n`
   on the `high` `detectable` test cases, the same for those that cover more than one slice (the cases v3's one review
   per branch brings in reach), the other call groups on their own lines, the control `k/n`, the mean cost of a run,
   and whether its fingerprint is `current` or `stale`. It lists the bug-fix cases that one prompt caught and the other
   missed, and the `high` `detectable` cases that no run caught, as cases to call again. Where both splits have a
   result under the same fingerprint, tuning and test `stopped` sit side by side, with no verdict on overfitting.
   Results with a different model, judge or test-set version go in separate tables.
5. `fingerprint --check` prints, for each prompt whose fingerprint differs from `results/test/<prompt>.json`:
   `reviewer prompt <name> changed since its last recall result (<date>); re-score: python3 v3/tools/reviewer_recall.py
   run --split test --prompt <name> --repeats <K> --model <id>`, with K and the model from `noise.json`. A changed judge
   prompt gets its own line. It always exits 0; a CI step runs it as a note that never fails the job.
6. The report states numbers only. AC 5's notice is its one advisory line: it never suggests dropping or adding a review
   check or changing `jig check`. A snapshot test of the report on fixture results checks this.
7. No model is called: `v3/tests/test_reviewer_recall.py` covers ACs 1 to 6 from fixture results and prompts.

**Check:** the tests for ACs 1 to 7.
