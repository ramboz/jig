---
status: DRAFT
---

## Slice 137-06 — 3.0 released

**Goal:** jig 3.0.0 is tagged from `main`, installs on all three hosts, and tells a v2
user what changed.

**Acceptance Criteria:**

1. v3's plugin manifests say `3.0.0`, set by the release flow spec open question 4
   chose, and tag `v3.0.0` points at a commit on `main`.
2. The release notes tell a v2 user what was dropped or delegated (ADR-0076 §8), how to
   adopt v3 (`adopt`), and how to stay on v2 (its last tag).
3. The owner installs 3.0.0 from the tag in a fresh home on Claude Code, Codex and
   Copilot. On each host, a natural-prompt bug fix ends with `jig check --pr` ok.
   Codex's named gaps (slice 132-05) may show; any other failure stops the release.
4. The release plan's status moves to `shipped`, and each release-check criterion is
   marked met with a pointer to its evidence.
5. A follow-up to point the ai-pegboard hub catalog at 3.0 is recorded in that repo.

**Check:** owner check. The slice stays `ready` until ACs 3 and 5 are done; `build` then
marks it done.
