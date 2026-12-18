---
status: IN_PROGRESS
release: jig-v3
---

# Spec 146: proving a fix to code the branch itself introduced

> Reported by the gauge session (ramboz/gauge, branch `v1-poc`) on 2026-12-18. **The owner chose
> option A for problem 1 on 2026-12-18 ("Build option A"); slice 146-01 builds it.** The owner
> asked for 146-03 to be built, and accepted its review-only binding of a proof to its bug.
> The owner asked for 146-02 (option T1 for problem 2) to be built. The spec's status rolls up from
> its slices. The number is provisional and local.

## Why

`jig check --pr` cannot pass for a branch that adds a package and fixes a bug in that package
before its first merge.

gauge's `v1-poc` adds a new `gauge/` Python package on top of a `main` that has none. Bugs 002
(c6fb3da, `B-done-at-timestamp-format`) and 003 (7f4f22b, `B-idle-release-history`) were fixed
there with the `fix` skill and proven with `jig check --turn` against a branch-local base. In
`--pr` mode, `check.py` reads only the command from `Jig-Teeth` ("trailer base is ignored on
purpose") and runs `teeth.prove` against the PR base, f6f649f. The package does not exist there,
so the test fails to import, and the check blocks with `TEETH_COLLECTION_ERROR`. This happens
before `_check_review`, so no review can unblock it. The `adopt` skill already admits the same
dead end for first adoption PRs ("the first adoption PR needs an owner override").

**What the ignored trailer base protects.** If CI took the base from the trailer, the author
could name any commit where the test happens to fail by assertion: an unrelated broken commit, a
half-written feature, or a commit from another branch. The PR base is the one base the author
cannot pick. Any fix must keep that property, or say exactly what replaces it.

## Problem 1: the code under test does not exist on the PR base

### Options

| | Option | What replaces "the author cannot pick the base" | Cost |
|---|---|---|---|
| **A** | **When the fix only touches code the branch added, prove against the parent of the commit that carries `Jig-Bug`** | The fallback base is derived from the history and is not read from the trailer. The fallback fires only on a condition the PR cannot fake (below). | small: `check.py` + `teeth.py`, tests |
| B | Same condition, but prove against the trailer's `base:`, and require that commit to be in `PR base..fix^` | The author picks, but only among the branch's own commits before the fix, all visible in the PR | small, but brings back an author choice |
| C | Same condition, skip teeth for that bug; `Jig-Review` alone gates it | Nothing: a reviewer reads the test, no red is witnessed in CI | smallest; weaker |
| D | An owner opt-out read from the base branch (as the secret allow file is) | The owner, out of band | new owner file and docs |
| E | Docs only: such a PR merges with the owner's override, as `adopt` says | The owner, case by case | none in code; every new-package PR needs an admin merge |

**The "new code" condition (A, B, C).** In `--pr` mode only, the PR-base leg returns
`collection-error`, **and** every non-test path changed by the commit that carries the `Jig-Bug`
trailer (diff against its first parent) is absent from the PR base tree. The PR cannot change
the PR base. A fix to code that exists on `main` therefore never qualifies, even when its test
also imports a new helper: that fix keeps today's proof, including the `TEETH_ALREADY_FIXED` tip
leg. A fix that touches a branch-new file *and* a file `main` already has does not qualify, so it
fails closed, as it does today.

### Recommendation: A

- **It keeps the protection.** The trailer base stays ignored, and the base is computed, as the
  PR base is. The proof says: "this test is red by assertion on the commit just before the fix,
  and green on HEAD". That is exactly the claim the `fix` skill makes ("Commit the fix and the
  test in one commit").
- **It only applies where the PR base proves nothing.** A bug that never existed on `main`
  cannot be red there. Without the fallback, the only choices are no proof (C) or a human
  override (D, E).
- **Residual risk:** a fix split over several commits, with the trailer on the last one, may
  already be partly green at `fix^`. That gives `TEETH_VACUOUS`, so it fails closed, and the
  message should say to squash the fix and its test into the commit that carries the trailer.
- **What it does not do:** the tip leg (`TEETH_ALREADY_FIXED`) is skipped in the fallback,
  because the code is not on the tip either.

Slice 146-01 drafts A. If the owner picks B, C or D instead, the slice changes, and the
acceptance criteria keep the same shape.

## Problem 2: a fix to test infrastructure (conftest, fixtures)

gauge bug 004 (594cbf7): tests were not isolated from the network and from real host logs. The
fix is an autouse fixture in `test/conftest.py`. `teeth` copies every changed test file
(`TEST_FILE_RE`), the fixed conftest included, onto the base. So the new test passes there and
the result is `TEETH_VACUOUS`. The honest red is "new test, old conftest": at 411effc, with the
proxy pointed at a closed port, all four tests in `test/test_isolation.py` fail by assertion.
gauge recorded the fix under `Jig-Spec: 018-01,018-06`; the reasoning is in its
`docs/bugs/004-tests-reach-real-logs.md`.

### Options

| | Option | Risk |
|---|---|---|
| **T1** | **Docs: a defect in the test harness is restored under the slice whose tests it fixes (`Jig-Spec`), with a bug note that says why. The `fix` skill names this case under `TEETH_VACUOUS`** | none in code; no witnessed red |
| T2 | `teeth`: on `TEETH_VACUOUS`, run the base leg again with only the test files the command *names* copied in; accept red by assertion there | a "fix" made only in test helpers can mask a product bug instead of fixing it; review is the only guard |
| T3 | A `Jig-Teeth` field that lists files not to copy in | author-chosen overlay; weakest |

### Recommendation: T1 now, T2 parked

T1 matches what gauge already did, and it costs one paragraph. T2 is sound for real harness bugs,
but it weakens what a green `teeth` means for product bugs. Park it until a second project hits
the case (trigger: a second report). Slice 146-02 drafts T1.

## Found along the way: only the newest `Jig-Bug` is proven

`check.py` reads `trailers(...)`, which keeps the **newest** value of each key over the range,
so `--pr` proves one bug per PR. On gauge's `v1-poc`, bug 003 is the one checked, and bug 002's
`Jig-Teeth` is never run in CI. That is a gap independent of problem 1 (any PR with two fixes
has it), and option A makes it worse to leave: each bug has its own fix commit and its own
parent. Slice 146-03 drafts "prove every `Jig-Bug` commit in the range, each with its own
`Jig-Teeth`".

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | A fix to branch-new code is proven against its fix commit's parent (option A) | `v3/plugin/jig/check.py`, `v3/plugin/jig/teeth.py`, `v3/plugin/skills/fix/SKILL.md` |
| 02 | The `fix` skill routes a test-harness defect to the slice it restores (T1) | `v3/plugin/skills/fix/SKILL.md` |
| 03 | `--pr` proves every `Jig-Bug` commit in the range, not only the newest | `v3/plugin/jig/check.py` |

## What gauge's v1 PR should do now

Merge with the owner's override, as the coordinator recommends. Even with 146-01 built, the PR
would need jig at a version that has it, and bug 002 is only proven once 146-03 is built too.
Both bugs passed `teeth` against a branch-local base and passed fresh review, and that evidence
is in the trailers. Later gauge PRs fix code that exists on `main`, so they are unaffected.

## Deviation log

- **146-01, the "new code" condition is stricter than AC 1 first said (the owner approved the new
  AC 1 wording on 2026-12-18).** The first review failed the slice: AC 1's condition looks only at the diff of the
  commit carrying `Jig-Bug`, so the author picks the fallback base by choosing which commit
  carries the trailer. Two ways the review showed:
  - Break existing code in one commit, put the trailer on a commit that touches only a new
    helper, then restore the code. The check passed a PR that fixes nothing.
  - Put the real fix to existing code in a commit after the trailer commit (AC 3's own case).

  The built condition adds: no code path the PR base has may change between the fix commit's
  parent and HEAD. Test files that are copied onto the parent, and docs, are not counted. With
  that, the red/green flip can only come from code the branch added. Regression tests:
  `test_trailer_on_a_new_file_commit_cannot_pick_the_base` and
  `test_existing_code_fixed_after_the_trailer_commit_gets_no_fallback`. AC 1 now states the
  condition in full.
- A fix commit that changes only test files gets no fallback (fail closed). AC 1 now requires
  at least one non-test path.
- Review nits left open: `Jig-Teeth` is read as the newest value in the range while the
  fallback base comes from the newest `Jig-Bug` commit, so a later `Jig-Teeth` on another commit
  pairs with that base (that belongs with 146-03). A merge commit that carries `Jig-Bug` falls
  back to its first parent; this is consistent with AC 1 but not tested. A merge of the base
  branch after the fix commit changes code the base has, so it gets no fallback (fails closed).
- Second review (fail), fixed: `git diff --name-only` quotes non-ASCII names, so a base file such
  as `módulo.py` read as absent and the fallback fired for a fix to it. The paths are now read
  with `-z` (`test_non_ascii_name_on_the_base_is_seen`). The "no base code changes" diff now runs
  from the parent to the working tree, where the HEAD leg runs, not to HEAD, so an uncommitted
  change to base code in a local `--pr` run blocks too
  (`test_uncommitted_change_to_base_code_gets_no_fallback`). The `fix` skill now names AC 1's
  third condition.
- Known limit, within AC 1's "code path": docs, non-plugin `.md` files and `.jig/secret-allow`
  that the base has may change after the fix commit's parent. A test that reads such a file (a table in `docs/`) could still be
  steered that way. Counting them would cost the fallback for any branch that edits its README
  later, as gauge's does.
- Third review (fail), fixed: `changed_files` (in `gitx.py`) also read quoted names, so a
  test-classified file with a non-ASCII name was neither copied onto the parent nor counted. That
  file could be base code (`spec/régle.py`). `changed_files` now reads `-z` and lists a rename as
  both paths. This also fixes the ordinary overlay and the Stop hook's list of loose files for such
  names. The fallback counts every changed or untracked code path except the exact list copied
  onto the parent. New tests: `test_non_ascii_test_file_on_the_base_is_copied_or_counted`,
  `test_non_ascii_product_code_under_a_test_like_path_cannot_flip`,
  `test_untracked_file_shadowing_base_code_gets_no_fallback` and
  `test_fix_to_base_code_reverted_later_gets_no_fallback`, the last for AC 1 bullet 2 on its own.
  Ignored files (`.gitignore`) are not counted.
- Fourth review (fail), fixed:
  - In the fallback, the worktree is the author's own commit, so a symlink there (`spec -> .`)
    could redirect a copied test file onto base code. Every copy onto a base worktree now refuses
    a path that goes through a symlink there (`TEETH_ENV`;
    `test_symlink_on_the_parent_cannot_redirect_a_copied_test_file`).
  - Reading paths with `-z` crashed on a name that is not UTF-8. Git used to quote such names, so
    `jig check --turn` crashed, and the Stop hook swallowed the error and went silent. Paths are now
    decoded with `surrogateescape` (`NonUtf8Names`). Untracked files are listed from the repo root
    (`--full-name`), as the diff is.
  - The `fix` skill says the fix commit must change code.
- Known limit, consistent with AC 1's "code path": the condition is by path. A fix to code `main`
  has can still take the fallback after the branch renames that file (`git mv`) or shadows it with
  a new path, such as a `mod/` package that hides `mod.py`. It then skips the PR-base proof and the
  tip leg, but the red/green proof on the fix parent is still genuine.
- **146-03, AC 5 (left open for the owner): decided by the builder, confirmed by the owner on
  2026-12-18.** `--turn`
  still proves only the newest `Jig-Bug`. Each proof costs two test runs, and the Stop hook's
  timeout covers one proof (`LEG_TIMEOUT`). `--pr` proves every bug, and in both modes the review
  must cover every bug id in the range (AC 3).
- 146-03, pairing: a bug's `Jig-Teeth` is the one on its own commit, or on a newer commit before
  the next `Jig-Bug`. A range with one bug and its `Jig-Teeth` on a later commit passes as before
  (AC 4). A `Jig-Teeth` only on an *older* commit than its bug is no longer used
  (`TEETH_MISSING`). Before, the newest `Jig-Teeth` anywhere in the range was used. With several
  bugs, a block names the bug. The 146-01 fallback now uses each bug commit's own parent.
- 146-03, size: the plugin went over ADR-0078's 2200-line limit. Comments and docstrings added in
  this spec were trimmed, and the limit is unchanged. After the first-review fixes below, the
  plugin is at exactly 2200. The 146-01
  base check now uses `rev-parse --verify base:<path>`, which also sees a submodule on the base
  (a nit from the fifth 146-01 review).
- 146-03 first review (fail), fixed:
  - A bug could borrow another bug's real `Jig-Teeth`, so a commit that fixes nothing read as
    proven. With several bugs, each bug now has a stretch of commits: from the next older
    `Jig-Bug` commit (or the base) to just before the next newer one (or HEAD). Its command must
    name a test file changed in that stretch, so committing a red test before the fix still works.
    Tests: `test_older_bug_cannot_borrow_a_newer_bugs_test`,
    `test_newer_bug_cannot_borrow_an_older_bugs_test`,
    `test_a_bugs_test_may_come_in_an_earlier_commit_of_its_own_stretch`.
    **This stops only the plain borrow; the second review showed it is not a binding.** Two ways
    still pass a `Jig-Bug` commit that fixes nothing:
    - touch the other bug's test file in this bug's stretch;
    - add an always-passing test of its own and run it beside the other bug's test.

    The proof still runs from the PR base to HEAD, so nothing ties a red/green flip to the bug's
    own commits. What `--pr` proves per bug is: its own command goes red by assertion to green
    across the PR, and names a test changed in its stretch. Whether that test is about *this* bug
    is left to the review, which must cover every id, as it is for a single bug today. **The
    owner accepted this review-only binding on 2026-12-18 ("Accept review binding").** A real
    binding (red at the stretch start, green at its end) would be a new spec, with an ADR to
    raise the size limit.
  - A commit with two `Jig-Bug` lines kept only the last one, so the review no longer had to cover
    the others. Every id on the commit now counts (`test_every_bug_line_on_a_commit_counts`). An
    empty `Jig-Bug:` is not a subject (`NO_SUBJECT`, as before). The first `Jig-Teeth` on a commit
    wins, as before.
  - A submodule on the base now has a test (`test_submodule_on_the_base_is_seen`).
- Known limit, 146-03 with 146-01: a PR with an older bug in branch-new code and a newer bug in
  code `main` has now blocks the older one (`TEETH_COLLECTION_ERROR`). The newer fix changes base
  code after the older fix's parent, so the fallback is refused. It fails closed. Before, only the
  newest bug was proven and the PR passed. The reverse order passes.
- Second 146-03 review, nits left open: a stray `Jig-Teeth` on a newer commit with no `Jig-Bug`
  is ignored when each bug has its own (it used to block when vacuous). With several bugs, a
  `TRAILER_MALFORMED` block does not name the bug. A red test committed before an older bug's
  commit falls in that older bug's stretch, so the newer bug blocks `TEETH_VACUOUS` (fails
  closed).
- 146-02: the plugin is at ADR-0078's 2200-line limit, and the `fix` skill counts toward it. To fit
  the new `TEETH_VACUOUS` guidance (4 lines), the skill's wording was tightened without changing
  its meaning in three places: the 146-01 `TEETH_COLLECTION_ERROR` entry was rewrapped, step 3a's
  closing sentence was folded into its last bullet, and the `TEETH_ALREADY_FIXED` entry went onto
  one line. Option T2 is in `docs/refinement-todo.md` with its trigger.
- 146-02 review (fail), fixed: the harness route applies only when the fix changes nothing but
  test files and the defect is in them, and the reviewer gets a red *by assertion*. Without the
  first condition, an agent could relabel a product fix as a harness fix and skip teeth. The
  rewrapped 146-01 entry's "keep fix and test in it" was ambiguous and now says "in the fix
  commit". The refinement entry's trigger now matches AC 3.
