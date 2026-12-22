---
status: ready
---

## Slice 140-01 — A shared CI action, which `adopt` offers

**Goal:** a repo runs jig's CI check with no copy of the plugin in it, and with the steps kept in
jig's repo.

**Acceptance Criteria:**

1. `v3/ci/check/action.yml` is a composite action that runs `jig lint` and then
   `jig check --pr`, with the plugin found from the action's own path, never from the
   workspace.
2. Input `strict` (default `false`) adds `--strict`. Input `lint` (default `true`) set to
   `false` skips the lint, for a repo whose old specs are not mapped yet. Any other value of
   either fails the job: `strict: yes` does not run without `--strict`.
3. A failing lint or check fails the job. So does an action whose plugin is missing. The action has no
   `continue-on-error`, and the job never passes without having run the check.
4. The first line it logs is the jig version. (GitHub's own log names the commit it fetched.)
5. `v3/ci/jig-check-action.yml` is the workflow a project copies: a job named `jig-check`,
   on `pull_request`, with `contents: read`. It checks out the PR head with full history as
   `jig-check.yml` does, marks where the project installs its test dependencies, and uses the
   action. The ref is the only jig version in it.
6. A comment beside the ref says when to use a full 40-character commit sha: when you do not
   control ramboz/jig, or to hold back a release.
7. A test runs the action's own shell lines on a small repo: a proven fix passes, an unproven one
   fails with `strict`, and a PR whose own copy of jig always says ok still fails.
8. A test fails if the workflow or the action uses `pull_request_target`, if `check` comes before
   `lint`, or if the ref is neither `v3-beta` nor a 40-hex sha.
9. `v3/ci/jig-check.yml` is unchanged, and so is what it does.
10. `adopt` offers both jobs, recommends the action, and says which files each needs; the
    action needs no plugin directory in the repo. It asks whether the owner also controls
    ramboz/jig, and writes a commit sha when they do not.
11. `v3/ci/README.md` states the integrity argument in the spec and what is left open: a PR can edit the
    YAML; whoever can push to `v3-beta` controls the check; and the project's own install step runs
    code from the PR before the action, as it does in today's job.
12. `v3/plugin` stays within its line cap (3,000, ADR-0081).

**After the first beta that holds this:** the owner creates `v3-beta` at its tag right away
(slice 02 AC 1). Until then the workflow that `adopt` writes names a branch that does not exist,
so its job fails.
