---
status: DRAFT
---

## Slice 137-07 — 3.0 released

**Goal:** jig 3.0.0 is tagged from `main` right after v2's removal, installs on all three
hosts, and tells a v2 user what changed.

**Acceptance Criteria:**

1. The release PR merges right after the PR that lands slices 05 and 06. v3's plugin
   manifests say `3.0.0`, set by the flow spec open question 6 chose, and tag `v3.0.0`
   points at a commit on `main`.
2. The release notes tell a v2 user what was dropped or delegated (ADR-0076 §8), how to
   adopt v3 (`adopt`), and how to stay on v2 (its last tag).
3. The owner installs 3.0.0 in a fresh home on Claude Code, Codex and Copilot, with no
   ref and by tag. On each host, a natural-prompt bug fix ends with `jig check --pr` ok.
   Codex's named gaps (slice 132-05) may show; any other failure stops the release.
4. The last v2 release still installs by its tag on all three hosts. If it does not,
   spec open question 7's fallback is applied.
5. The ai-pegboard hub catalog update is ready in that repo when the release PR merges,
   and its link is recorded here.
6. The release plan's status moves to `shipped`, and each release-check criterion is
   marked met with a pointer to its evidence.

**Check:** owner check. The slice stays `ready` until ACs 3 to 5 are done; `build` then
marks it done.
