---
status: ready
dependencies: ["147-01"]
---

## Slice 147-02 — A code repo resolves `Jig-Spec` through its workspace

**Goal:** `jig check` in a code repo accepts a `Jig-Spec` that names a workspace slice
targeting this repo, and refuses one that does not, without jig fetching anything.

**Acceptance Criteria:**

1. The workspace is `JIG_WORKSPACE` if set, else `git config jig.workspace`: a path to a local
   checkout. It is read at `origin/HEAD` if that ref exists there, else at `HEAD`, as git data
   only. Nothing in it is executed, and it is read before any `Jig-Teeth` command runs.
2. With no workspace set, `jig check` behaves exactly as today.
3. A `Jig-Spec` id that is a slice file at HEAD passes the subject check as today, whether or
   not a workspace is set.
4. An id that is not a slice file at HEAD but is one in the workspace passes the subject check
   only if that slice's `repos:` names this repo. Otherwise `NO_SUBJECT`, naming the slice's
   repos and this repo.
5. This repo is `GITHUB_REPOSITORY` (host from `GITHUB_SERVER_URL`) when set, else the
   `origin` remote URL, normalized to `host/owner/name` and lowercased. A `repos:` entry names
   it when the normalized form ends with `/<entry>`.
6. An id in neither place: `NO_SUBJECT`, and with a workspace set the message says the slice is
   not on the workspace's default branch and to fetch the workspace.
7. A workspace that is set but is not a git checkout: in `--pr`, block `WORKSPACE_MISSING`
   (a new `overhead` reason code); in `--turn`, a progress note, and the ids are accepted.
8. `v3/ci/jig-check.yml` gains a commented, optional step that checks out the workspace
   (`repository:`, `path: .jig-workspace`, `persist-credentials: false`, a read-only token
   secret) before `jig check`, adds `.jig-workspace` to `.git/info/exclude`, and sets
   `JIG_WORKSPACE`. The comment says the token must only read the workspace.
9. `v3/README.md` documents the workspace setting, the fail-closed and fail-open rules, and the
   `WORKSPACE_MISSING` code.
10. Tests cover AC 2-7 with a workspace repo and a code repo built in a temp dir.
11. `v3/tests/test_size.py` stays green.
