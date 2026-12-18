---
status: DRAFT
dependencies: ["150-01"]
---

## Slice 150-02 — The example job fetches PR heads; docs say any squash setting works

**Goal:** the workspace job and the docs match ADR-0084.

**Acceptance Criteria:**

1. `v3/ci/jig-landed.yml` fetches each code repo's PR heads into the clone, blobless
   (`+refs/pull/*/head:refs/pull/*/head`), in the step that holds the token, and the comment
   says why: a squash merge may drop the trailers.
2. `v3/README.md`'s "Cross-repo work" section describes the two landing rules and says jig
   reads trailers only from a branch's commits before merge, so any squash message works.
3. `v3/ci/README.md` item 4 no longer says `jig check` needs the `COMMIT_MESSAGES` squash
   setting (kept as advice for readers of history, or dropped, per the owner's answer).
4. Checked by review for the prose; `v3/tests/test_landed.py`'s CI-example test checks the fetch
   line.
