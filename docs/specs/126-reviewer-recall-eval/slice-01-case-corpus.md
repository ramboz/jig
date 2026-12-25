---
status: draft
---

## Slice 126-01 — The case corpus, and whether it is worth a harness

**Goal:** one command says whether jig's history holds enough cases to be worth a replay harness, from a checked and
frozen case file.

**Acceptance Criteria:**

1. `v3/tools/reviewer-recall/cases.json` holds a `test_set_version` and three lists: escapes (a defect and the change
   that brought it in), round cases (a finding an earlier review raised) and controls. Each escape and round case has a
   case commit, a base commit, the ids of the slices it covers (none for a bug-fix case), a one-sentence answer key, a
   call (`detectable`, `cross-spec`, `spec-level` or `latent-environment`) with a one-sentence reason, a confidence
   (`high` or `low`) and a split (`tuning` or `test`).
2. `python3 v3/tools/reviewer_recall.py validate` exits 0 on the committed file. It exits 1 and names the case and the
   field for: a missing field; a value outside AC 1's lists; an id that names no bug record, `B-` note, commit or slice
   file; a commit not in history; a base that is not an ancestor of its case commit; an answer key or reason of more
   than one sentence or over 300 characters (300 passes, 301 fails); a round case whose quoted finding is not in its
   source at the named commit; a control that an escape names as its cause; an escape whose case commit already holds
   that bug's own record or note; a `detectable` case whose slices belong to more than one spec; two cases with the
   same item and answer key, or with case commits on one PR head and the same answer key, since one defect named by
   several sources is one case that lists them all.
3. `extract` lists, for each `DONE` v2 bug record, `B-` note and `Jig-Bug` commit, the candidate changes that brought
   the defect in: slice ids, bug ids and short SHAs from its text, then the commits that last touched the lines its fix
   changed. Each comes with a proposed case and base commit. When the candidates are slices of one spec, the proposed
   base is the default-branch commit just before that spec's first slice landed; on a fixture with two slices of one
   spec, it is the parent of the first slice's commit. When they span specs, the line says `spans specs`. The call
   and the confidence stay blank, and no file is written.
4. `extract --rounds` walks `main`, `v3-poc` and the fetched `refs/pull/*/head` for v2 verdict files of a code-review
   pass that hold a non-`pass` verdict in one commit and `pass` in a later one. It proposes the recording commit's
   parent as the case commit, and marks a round `unrecoverable` when that tree does not hold the reviewed code. On a
   fixture with `needs-changes` then `pass` in two commits it lists one round; where the verdict came in the same commit
   as the code, it lists the round as `unrecoverable`. Maintainer rejections, blockers a v3 commit or PR message
   names, and review rounds read from host session logs that replied `fail` or tagged a finding as a blocker in a
   native reviewer's own format are entered by hand, never proposed. A log
   case keeps the reviewed commit, the item and the quoted finding, never a transcript; its case commit is the HEAD
   the review saw, and `validate` fails one whose commit cannot be reached or that has no person's confirmation, since
   it cannot check a quote against git. For a named blocker, the case commit is the parent of its fix commit on
   the PR head ref, the base is the PR base, and `validate` fails a confirmed one that does not name the fix's
   regression test.
5. `extract --controls` proposes one control per confirmed case: a slice that landed at least 90 days before the run,
   that no escape names, and whose changed-line count is within half of the case's either way (for a 100-line case, 50
   and 150 match and 151 does not), or the nearest one. The draw is seeded by the case id, so a rerun proposes the same.
6. The split is `tuning` when `int(sha256(key), 16) % 3 == 0`, else `test`. The key is the bug id, the verdict commit
   plus the pass for a v2 round case, or `pr-<N>` for a maintainer one, a named v3 blocker or a log case (the reviewed
   commit where no PR is known), so one round's findings stay together. `test_set.lock` holds the version and a digest of
   the test entries. `validate` fails with "test set changed without a version bump" when the digest changes and the
   version does not.
7. `extract` ends with `gate: build (high detectable test n=N)` when N is 10 or more, else
   `gate: below (high detectable test n=N < 10)`. Only `high` `detectable` test cases count. The same line gives N per
   source and N with `low` calls included. It exits 0 either way.
8. Nothing calls a model. `v3/tests/test_reviewer_recall.py` covers ACs 2 to 7 on fixture repos, and `v3-tests.yml`
   runs it as it runs the other tests.

**Check:** the tests for ACs 2 to 8. The owner, or someone the owner names, writes or approves every answer key and
call before it joins the test set.
