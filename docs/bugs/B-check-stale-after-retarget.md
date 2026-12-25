# B-check-stale-after-retarget

**Status:** open, not fixed. Carried over from v2 bug 053 and ADR-0082's finding G9 (both on `main`, `00e197e`), which
found the same gaps in the `jig-governance` job.
**Confirmed on:** `v3-poc` at `9fc34ed`, by reading the workflows and the setup docs. Not run on GitHub.
**Test:** none yet.

## The bug

All three `jig-check` workflows start on a bare `on: pull_request:` (`.github/workflows/jig-check.yml:21-22`,
`v3/ci/jig-check.yml:23-24`, `v3/ci/jig-check-action.yml:9-10`). GitHub documents that a `pull_request` trigger with no
`types:` runs on `opened`, `synchronize` and `reopened` only. Changing a PR's base is `edited`, so no run starts, and
the last result stays on the unchanged head commit.

So a PR opened against another branch, say `stage`, is checked against `stage` and passes. Retargeted to `main`, its
diff now holds `stage`'s commits too, which may lack proof, and the required `jig-check` still reads green.
"Require branches to be up to date before merging" (`v3/ci/README.md:17-22`) does not help when the head already
contains `main` (reasoned, not run).

## Same class: an approval that outlives a push

Code-owner review is jig's control on the files a PR could edit to weaken its own check (`.github/CODEOWNERS:1-8`;
`v3/ci/README.md:14-16`; `v3/plugin/skills/adopt/SKILL.md:51`). Neither `v3/ci/README.md` nor `adopt` §2
(`adopt/SKILL.md:46-56`) asks for "Dismiss stale pull request approvals when new commits are pushed": `grep -i dismiss`
finds nothing in `v3/ci/`, the `adopt` skill or `.github/workflows/`. Without that setting, a code owner's approval of a
`v3/plugin/` edit still counts after a later push to the same PR edits `.github/workflows/jig-check.yml` (GitHub's
documented behaviour; not run here).

## Unverified

- Whether a run on `edited` starts and replaces the old result on a live PR, and whether GitHub then counts the old
  result for the required check.
- Whether jig's own `jig-v3` ruleset on `v3-poc` dismisses stale approvals. Its settings were not read.

## The fix (not made)

- Add `types: [opened, synchronize, reopened, edited]` to the three workflows, so that a base change runs the check again.
  A title or description edit fires `edited` too, so it costs extra runs.
- Add "Dismiss stale pull request approvals when new commits are pushed" to the settings list in `v3/ci/README.md` and
  in `adopt` §2.

Both changes are code (`.github/`, `v3/`), so they go through the `fix` skill in their own PR.
