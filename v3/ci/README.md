# jig v3 CI setup

Copy one of these to `.github/workflows/jig-check.yml`, under that name:

- **`jig-check-action.yml` (recommended)** uses the shared action in `check/`. The repo holds no
  copy of jig, and by default no version to maintain: it follows the `v3-beta` branch.
- **`jig-check.yml`** runs the plugin directory committed in the repo, from the PR's base.

Copy `CODEOWNERS.example` to `.github/CODEOWNERS` (replace `@OWNER`; with the action, drop the
`/v3/plugin/` line). Then set these on the protected branch. They were probed on a real repo in
spec 132-07, with `jig-check.yml`.

1. **Required status check** named `jig-check`.
2. **Require review from Code Owners**, so a PR cannot weaken its own gate. A solo owner cannot
   approve their own PR, so this blocks their merge: merge with an admin override
   (`gh pr merge --squash --admin`, admins not enforced) or add a second code owner.
3. **Require branches to be up to date before merging** (ADR-0076 section 6). A squash of a
   PR that is behind main can change the tree the review is bound to, and the duplicate-number
   lint sees both numbers only if the PR head contains the base. After the review, update the
   branch with a merge, not a rebase: a rebase drops the reviewed commit, so the check always
   reports `REVIEW_STALE`. A plain merge of the base needs no new review;
   `v3/README.md`, "When a review goes stale", lists when a merge does.
4. **Squash merge: any "Default commit message" works** (ADR-0084). `jig check` reads the
   `Jig-*` trailers from the PR's own commits before it merges, never from the squashed commit,
   and `v3/tools/landed.py` judges a squash-merged slice by content. `COMMIT_MESSAGES` (the
   `PR_TITLE` title variant is fine) is still advice: it keeps the trailers in the default
   branch's history for people reading it. `PR_BODY` and `BLANK` drop them.

5. **Install your test dependencies before `jig check` runs.** The teeth legs execute the
   `Jig-Teeth` command recorded in the PR, so the runner (pytest, jest, ...) and the project's
   dependencies must be installed in the CI job. If they are missing, nothing is
   proven: `jig check` reports `TEETH_ENV`, which fails the job only with `--strict`.
6. **Decide whether gaps fail the job.** A committed secret, a test or review claim shown to be false, and a
   missing base always do. Anything else, such as a missing review, is a warning in the job summary. To refuse
   those too, set `strict: true` on the action, or run `check --pr --strict` in `jig-check.yml`. Repos whose PRs come from unattended agents should.

## What the action protects, and what it leaves open

The checker never comes from the PR: GitHub fetches the action and the plugin beside it from
ramboz/jig, outside the workspace. `jig lint` runs before `jig check --pr`, because `check` runs the
PR's `Jig-Teeth` command, which could rewrite the action's files; nothing of jig runs after it.
The job does not use `pull_request_target`, which could give the PR's code secrets and, by default, a
write token.
The first adoption PR has no base copy to miss, so it needs no owner override for that. Still open:

- **A PR can edit the workflow**, its ref included. Settings 1 and 2 above close that.
- **Whoever can push to `v3-beta` controls the check** in every repo that follows it. If you do not
  control ramboz/jig, use a full commit sha.
- **The project's own install step runs code from the PR** before the action, and could change the
  runner or the action's files. `jig-check.yml` has the same gap.

## Notes

Solo setups get no protection for the protected files (`docs/conventions.md`, workflows, `.github/CODEOWNERS`, `v3/plugin/`) without "Include administrators": the owner's login can skip review and the required check.

Branch protection needs a public repo or a paid plan on GitHub.

Cross-repo work (spec 147): a code repo whose slices live in a workspace repo uncomments the
workspace checkout in `jig-check.yml` (with the action, copy those lines and set `JIG_WORKSPACE` for the job); the workspace can add `jig-landed.yml`, an example job
that checks the code repos merged before the `done` flip. See "Cross-repo work" in `v3/README.md`.
