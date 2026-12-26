---
status: draft
---

## Slice 137-07 — v3 replaces v2 on `main`; 3.0 released

**Goal:** `main` goes from v2 to v3 in one step: the v3-only tree from `v3-poc` (slices 05
and 06) lands on `main`, jig 3.0.0 is tagged from it, installs on all three hosts, and
tells a v2 user what changed and how to upgrade (ADR-0086).

**Acceptance Criteria:**

1. Before the landing, each open PR to `main` that predates this spec (today 99, 230 and
   256) is merged, closed or reworked by the owner, and `main` has no v2 change left to
   carry to `v3-poc`. If `main` has no commit that `v3-poc` lacks, the landing is a
   fast-forward of `main` to `v3-poc`. Otherwise (slice 05 AC 1's last v2 release makes
   this the usual case) the owner first merges `main` into `v3-poc` with a true merge
   commit, pushed by the owner as a recorded exception to its protection, since a squash
   leaves `main` off `v3-poc`'s history and `main`'s commits carry no jig trailers. The
   merge keeps `v3-poc`'s tree: `git diff <v3-poc before the merge> <merge> --stat` shows
   nothing, or only `CHANGELOG.md`. On the merge commit, slice 05 AC 2's removal check,
   `jig lint` and v3's suite pass again. The landing is then a fast-forward, and `v3-poc`
   takes no new commits after it.
2. The owner sets on `main` the settings slice 01 set on `v3-poc` (`jig-check` required,
   code-owner review, up-to-date branches), and `main` is the branch
   new work goes to again. CI's push triggers name `main` again, so v3's suite runs on
   each push to it.
3. The release PR that follows the landing makes v3's plugin manifests say `3.0.0`, set by
   release-please with a `Release-As` footer (spec decision 6), and tag `v3.0.0` points at
   a commit on `main`. Its notes are written for a v2 user, not the raw list of
   `v3-poc`'s commits.
4. The release notes tell a v2 user what was dropped or delegated (ADR-0076 §8), how to
   upgrade a project (`jig upgrade`, slice 08), and how to stay on v2 (its last tag).
5. The owner installs 3.0.0 in a fresh home on Claude Code, Codex and Copilot, with no
   ref and by tag. On each host, a natural-prompt bug fix ends with `jig check --pr` ok.
   The by-tag check on Claude Code runs once `main` has a commit after the tag, so it
   shows the pinned `ref` works: Claude Code records `v3.0.0^{commit}` as `gitCommitSha`
   in `plugins/installed_plugins.json`, not `main`'s tip (the version string cannot
   tell them apart, since `main` stays at `3.0.0` until the next release). A failure is
   fixed in a 3.0.x release (slice 05 AC 5 already ran this check on `v3-poc`).
6. The last v2 release still installs by its tag on all three hosts, as slice 05 AC 1
   pinned it.
7. The release plan's status moves to `shipped`, and each release-check criterion is
   marked met with a pointer to its evidence.
8. A branch `v3` points at `v3.0.0` and is protected as `v3-beta` is (slice 140-02 AC 1). The
   README's install commands and the CI workflow that `adopt` writes name it, and the release
   notes tell a project on `v3-beta` the one edit to make. The README says who or what moves
   `v3` on each later release. (Added on 2026-12-22 with the owner's approval, ADR-0087.)

**Check:** owner check. The slice stays `ready` until ACs 5 and 6 are done; `build` then
marks it done.

> Parked on 2026-12-26, was `ready`: the [lean plan](../../lean/plan.md) comes first. Look at it again after step 7.
