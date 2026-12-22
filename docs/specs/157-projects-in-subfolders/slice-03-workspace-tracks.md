---
status: draft
---

# Slice 157-03: a code repo finds a slice in a workspace's track

**Goal:** spec 147's cross-repo work holds when the workspace has tracks.

## Acceptance Criteria

1. In a code repo with `JIG_WORKSPACE` set, `Jig-Spec: one/001-01` is found in the workspace's project `one`, by the list on the
   workspace's default branch, and its `repos:` must name this repo.
2. With several projects in the workspace, a bare `001-01` is refused, and the message names the projects that have one.
3. `v3/tools/landed.py` checks a flip in a track against `one/001-01` trailers in the code repos.
4. `v3/tools/cost.py` puts spend on `one/001-01` and `two/001-01` apart.
5. A workspace with no list works as before.
