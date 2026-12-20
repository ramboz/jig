---
status: ready
---

## Slice 154-02 — The adoption exemption goes, and two notes from the review of spec 153

**Goal:** the branch that adopts jig follows the same rules as any other.

**Acceptance Criteria:**

1. On the branch that adopts jig, its files need a trailer in `jig check --turn` like any code, and a commit with
   `Jig-Trivial` passes. `jig check` no longer reads the workflow to find the plugin's folder.
2. The `adopt` skill says to commit the adoption with that label. `v3/README.md` agrees, and both still say that
   CI fails on that PR and needs the owner's override.
3. No `GIT_*` variable of the developer reaches the v3 tests: with `GIT_DIR` set, they do not touch the repo it names.
4. A test fails when the `v3-tests` job loses its `pull_request` trigger or one of its two Python versions.
