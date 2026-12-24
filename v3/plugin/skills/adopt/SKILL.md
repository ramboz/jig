---
name: adopt
description: Set jig v3 up in a repository. Use when the user says "adopt jig", "set up jig here", "add the jig check to this repo", or has an existing specs folder that `jig lint` rejects. Copies the CI job and CODEOWNERS, lists the repo settings the owner must change, and maps old specs so `jig lint` passes.
---

# Adopt jig in a repo

jig only holds if CI re-checks the work and the owner protects the gate. This skill
sets up both. `<jig>` is the jig command from the session context; `JIG_PLUGIN` is the
repo-relative path of the jig plugin directory (the one holding `bin/jig`).

## 1. Install the CI job and CODEOWNERS

The templates live in jig's source repo under `v3/ci/`, next to the plugin directory
(`<plugin dir>/../ci/`). If the plugin was installed without them, fetch that folder
from jig's repo. Paths below are relative to it.

1. Ask the owner which CI job they want. Either one becomes `.github/workflows/jig-check.yml`:
   - **The shared action** (recommended), `ci/jig-check-action.yml`. It needs that one file, and no
     plugin directory in the repo. Ask whether they also control ramboz/jig. If not, replace
     `v3-beta` with the full 40-character commit sha of the latest v3 release tag (one that has
     `v3/ci/check/`): whoever can push to `v3-beta` controls the check.
   - **A committed plugin**, `ci/jig-check.yml`. It needs that file and the plugin directory
     committed in the repo, because CI runs the checker from the PR base. Set `env.JIG_PLUGIN`
     to the directory's path.
2. Add the install step for the project's test dependencies where the file says so
   (`jig check` runs the test command named in a `Jig-Teeth` trailer).
3. Copy `ci/CODEOWNERS.example` to `.github/CODEOWNERS`. Ask the owner for their
   GitHub handle (or team) and replace every `@OWNER`. Set the plugin path line to
   `JIG_PLUGIN`, or remove it with the action.
4. Ask the owner whether the repo has a folder of acceptance or end-to-end tests. If so,
   add a line for it to `.github/CODEOWNERS` (the template has one commented out), so
   changing what "it works" means needs their review. If not, add nothing. Tell a solo
   owner that their admin merge (section 2) skips that review.

Ask the owner whether CI should refuse gaps, such as a missing review, or only warn about them. It warns
by default; to refuse them, set `strict: true` on the action, or add `--strict` after `check --pr` in the
committed-plugin job. A committed secret, or a test or review claim shown to be false, fails either way.

If the old specs cannot be mapped yet (section 3), set `lint: false` on the action, or leave the
`jig lint` step out of the committed-plugin job. Add a comment saying what it waits for, and open an issue for it.

Do not change the other lines: they protect the files a PR could edit to weaken its
own gate.

## 2. Tell the owner the repo settings (only they can set them)

On the protected branch:

1. **Required status check** named `jig-check`.
2. **Require review from Code Owners.**
3. **Require branches to be up to date before merging.** The duplicate-number lint
   sees both numbers only if the PR head contains the base, and a squash of a stale
   branch can change the reviewed tree.
4. Squash merge: any "Default commit message" works; `jig check` reads the trailers
   before merge. `COMMIT_MESSAGES` keeps them in history (advice, ADR-0084).

With a committed plugin, say plainly: **the first adoption PR needs an owner override.** CI
looks for the checker at the PR base, and the base has none yet, so `jig-check` fails
closed. The action has no such gap. With either, a solo owner cannot approve their own PR; merge with an admin override
(`gh pr merge --squash --admin`). Admins can skip the check and review unless
"Include administrators" is on, and until the settings are on nothing is enforced.
See `ci/README.md` for the details.

## 3. Repo with existing specs: map them by hand

There is no migration tool. Edit the files, then run `<jig> lint` until it is clean. It looks at
`docs/specs/NNN-name/spec.md` and the `slice-NN-*.md` files beside it, not at slice-named files in
subfolders, such as `reviews/slice-01-compliance.md`.

- **Frontmatter.** Every spec and slice file starts with `---`, `status: <value>`, `---`.
  A file with none gets one; set `done` if the old text says it is done, else `draft`.
- **Status.** Only `draft`, `ready` and `done` are accepted (case does not matter, but
  trailing comments do). Map the old lifecycle:

  | v2 status | v3 status |
  |---|---|
  | `DRAFT`, `READY_FOR_REVIEW`, `DEFERRED`, `ABANDONED` | `draft` |
  | `READY_FOR_IMPLEMENTATION`, `IN_PROGRESS`, `REVIEWED`, `RECONCILED` | `ready` |
  | `DONE` | `done` |

  Move a trailing comment such as `IN_PROGRESS  # note` into the body.
- **Numbered ACs.** Each slice needs an `## Acceptance Criteria` (or
  `**Acceptance Criteria:**`) heading followed by `1.`, `2.` items. A deferred stub with
  none gets a single placeholder item ("1. To be written when un-deferred").
- **Single-file specs.** A `spec.md` with no slice file fails `LINT_NO_SLICES`. Add
  `slice-01-<name>.md` with a `status:` and the spec's own numbered ACs copied under
  `## Acceptance Criteria`; leave `spec.md` as it is.
- **Names and numbers.** Two spec folders or ADR files with the same number need one renumbered. `LINT_SLICE_NAME`:
  rename the file to `slice-NN-name.md`, or `slice-NNa-name.md` for a part of a slice.

Do this on a branch and re-run `<jig> lint` after each group of edits. Do
not set a slice to `done` by hand-editing during adoption unless it was already built
and reviewed: a `done` flip in a PR must carry `Jig-Spec` and `Jig-Review` trailers.

## 4. Specs in a subfolder, or several projects

Skip this when the specs are, or will be, in the root's `docs/specs/` only. Otherwise do it before section 3, or jig does
not see them. `.jig/projects` has one line per project, its name and the folder that holds its `specs/`: `cwv docs/opportunities/cwv`.

- Find candidates: `git ls-files | grep -E '(^|/)scaffold\.json$'` (jig v2 leaves one per project), else folders with
  `specs/NNN-name/`. Leave out fixtures, templates, other tools' specs, and a root `scaffold.json` with no specs beside it.
- Show the owner the list before you write it. The names end up in commit trailers, so they should not change later.
- List the root as `main docs` if it holds specs too: with the file, only listed projects count.

## 5. Verify

Run `<jig> lint`; it exits 0 with no findings. Commit the workflow, CODEOWNERS, `.jig/projects` and any plugin directory with
`Jig-Trivial: sets jig up, asked for by the owner` as the last paragraph, and other code apart
from them. Then run `<jig> check --turn`. Open the adoption PR.
With the action, `jig-check` must pass on it. With a committed plugin it fails, for want of a base
copy: ask the owner to merge it with the override. Later PRs use the normal trailers.
