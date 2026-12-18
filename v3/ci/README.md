# jig v3 CI setup

Copy `jig-check.yml` to `.github/workflows/jig-check.yml` and `CODEOWNERS.example` to
`.github/CODEOWNERS` (replace `@OWNER`). Then set these on the protected branch. They were
probed on a real repo in spec 132-07.

1. **Required status check** named `jig-check`.
2. **Require review from Code Owners**, so a PR cannot weaken its own gate. A solo owner cannot
   approve their own PR, so this blocks their merge: merge with an admin override
   (`gh pr merge --squash --admin`, admins not enforced) or add a second code owner.
3. **Require branches to be up to date before merging** (ADR-0076 section 6). A squash of a
   PR that is behind main can change the tree the review is bound to, and the duplicate-number
   lint sees both numbers only if the PR head contains the base. After the review, update the
   branch with a merge, not a rebase: a rebase drops the reviewed commit, so the check always
   reports `REVIEW_STALE`. A merge that brings in code can still need a new review.
4. **Squash merge: keep "Default commit message" = `COMMIT_MESSAGES`.** The `PR_TITLE` title
   variant is fine. Then the `Jig-*` trailers stay the last paragraph of the squashed commit
   and `jig check` still validates it. `PR_BODY` and `BLANK` drop the commit message, so the
   trailers are lost. If an org forces one of those, put the trailers (`Jig-Bug`/`Jig-Spec`/`Jig-Trivial`,
   `Jig-Teeth`, `Jig-Review`) as the last paragraph of the PR description.

5. **Install your test dependencies before `jig check` runs.** The teeth legs execute the
   `Jig-Teeth` command recorded in the PR, so the runner (pytest, jest, ...) and the project's
   dependencies must be installed in the CI job. If they are missing, `jig check` blocks with
   `TEETH_ENV` (the test command could not run) instead of proving anything.

Solo setups get no protection for the protected files (`docs/conventions.md`, workflows, `.github/CODEOWNERS`, `v3/plugin/`) without "Include administrators": the owner's login can skip review and the required check.

Branch protection needs a public repo or a paid plan on GitHub.

Cross-repo work (spec 147): a code repo whose slices live in a workspace repo uncomments the
workspace checkout in `jig-check.yml`; the workspace can add `jig-landed.yml`, an example job
that checks the code repos merged before the `done` flip. See "Cross-repo work" in `v3/README.md`.
