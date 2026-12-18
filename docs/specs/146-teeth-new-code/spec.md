---
status: DONE
release: jig-v3
---

# Spec 146: proving a fix to code the branch itself introduced

> Reported by the gauge session (ramboz/gauge, branch `v1-poc`) on 2026-12-18. The number is
> provisional and local, as for specs 137-145. **Owner decision (2026-12-18):** "Raise the cap to
> 3K, then build spec 146 and 147 in parallel local sessions"; built with the recommended options
> (A, T1, and 146-03). Status stays `DRAFT` until done.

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

- 146-01 AC 1 reads "every non-test path changed by the commit". The build counts only non-test
  *code* paths (`is_code`), and needs at least one. A bug note or a board row in the fix commit
  therefore does not cancel the fallback, and a commit that changes only tests gets none (it fails
  closed, as today). This matches the slice's goal ("touches only code that the branch itself
  added").
- 146-03 AC 5 (open question): `--turn` is unchanged, as 146-01 AC 6 and 146-03 AC 4 ask: it
  proves the newest `Jig-Bug` with the range's newest `Jig-Teeth`, and the review must cover that
  id. A test pins it. **Owner decision (2026-12-18): "Keep turn newest only".**
- 146-03 AC 2 vs AC 4 (third review): a later commit that repeats `Jig-Bug` without teeth (this
  repo's c71ea36 does) must keep passing. So `--pr` keys teeth by bug id, not by commit: each id
  uses the newest commit that carries both it and `Jig-Teeth`, and an id with none blocks
  `TEETH_MISSING`, naming it. A range with one id uses the newest `Jig-Teeth` anywhere, as
  before (AC 4), and its fix commit is the newest one carrying the id and that `Jig-Teeth`. Two `Jig-Bug` lines on one commit are now both proven and both reviewed.
- The `fix` skill's `TEETH_VACUOUS` entry also carries 146-01 AC 4's squash advice, since that is
  where an agent reads it.
- Option T2 is in `docs/refinement-todo.md` with its trigger (146-02 AC 3).
- First review (pass) nits fixed: non-ASCII paths are read unquoted, so a fix to an existing
  `café.py` no longer counts as absent from the base and gets no fallback (tested), and
  `TEETH_COLLECTION_ERROR` names the fix commit's parent when that leg fails.
- Left open: the fallback checks absence on the merge-base, not the base branch tip, so if the
  same file has since landed on the tip, that bug loses the `TEETH_ALREADY_FIXED` leg (the spec
  skips the tip leg in the fallback).
- Second review (fail, fixed): with the fallback keyed only on the paths of the commit F that
  carries `Jig-Bug`, F could touch only a new file while a later untrailered commit fixed code on
  the PR base; the proof then passed on F^ → HEAD and skipped the tip leg. The fallback now also
  requires the test to be green on F itself (red on F^, green on F, green on HEAD), which is the
  claim the recommendation makes; 146-01 AC 1 said only "green on HEAD". Not green on F blocks
  `TEETH_HEAD_NOT_GREEN` and names F (tested).
- Third review: an empty `Jig-Bug:` counts as no bug, as before. Paths are read with `-z`. Left
  open: the fallback reads only the fix commit's own paths, so code that was on the PR base
  under another name (an earlier commit renamed it), or a new file an earlier commit seeded with
  the bug, can reach it. The red is then real on the fix commit's parent and the tip leg could not
  import the test anyway, so the proof still holds for what the fix commit changed.
- Fourth review (fail, fixed): a lone id preferred its own commit's `Jig-Teeth` over a later
  corrected one, unlike before; it now uses the range's newest, as AC 4 asks (tested). And a
  bug's earlier commit could fix code on the PR base while the commit with its teeth touched only
  a new file; now no commit carrying that id may touch code the PR base has (146-01 AC 3,
  tested). Also: `--turn` keeps its old `TEETH_MISSING` text, the fix-commit leg reports
  `TEETH_ENV`/`TEETH_NO_TESTS` as the other legs do, and when the newest `Jig-Bug:` is empty but
  an older commit names an id, `--pr` now proves that id where it used to block `NO_SUBJECT`.
- Fifth review (pass), nits left open: an earlier *untrailered* commit can fix code on the PR
  base while the `Jig-Bug` commit touches only new code, so the fallback proves only what that
  commit changed, and the base code's assertions are never seen red (the tip leg could not
  import the test either). When the newest `Jig-Bug:` is empty and an older one names an id,
  `--pr` proves the older id and `--turn` still blocks `NO_SUBJECT`. A commit with two
  `Jig-Teeth` lines gives its ids the first one.
