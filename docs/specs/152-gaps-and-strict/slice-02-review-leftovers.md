---
status: ready
---

## Slice 152-02 — Small fixes left by the reviews of spec 151 and PR 317

**Goal:** what jig says about itself is true in every repo, and two untested sentences are tested.

**Acceptance Criteria:**

1. The Stop hook's status message does not claim to check proof or rerun a test, since with a user present it
   does neither, and it shows in repos that have not adopted jig.
2. `v3/README.md` says that trailers count as adoption only until the work lands, so the workflow or
   `jig.enforce` is what lasts; that a new session on a default branch with no remote does not see a secret
   committed before it; and that a single-branch clone can read as not adopted.
3. A test fails if the unattended session context stops telling the agent to launch its own review, and a test
   fails if the short note for repos without jig drops any destructive command it names.
4. This repo's `jig-check.yml` has no comment about lint ordering or a first adoption that does not apply to it.
5. Slice 137-02's note says that the v3 tests still do not run in CI, and the `adopt` skill says what to do when
   the old specs cannot be mapped yet.
