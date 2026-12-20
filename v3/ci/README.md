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
   reports `REVIEW_STALE`. A merge needs a new review only when it has a
   conflict, when you edit something in it, or when it brings in a branch that has not landed.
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
   those too, run `check --pr --strict` in the workflow. Repos whose PRs come from unattended agents should.

Solo setups get no protection for the protected files (`docs/conventions.md`, workflows, `.github/CODEOWNERS`, `v3/plugin/`) without "Include administrators": the owner's login can skip review and the required check.

Branch protection needs a public repo or a paid plan on GitHub.

Cross-repo work (spec 147): a code repo whose slices live in a workspace repo uncomments the
workspace checkout in `jig-check.yml`; the workspace can add `jig-landed.yml`, an example job
that checks the code repos merged before the `done` flip. See "Cross-repo work" in `v3/README.md`.
