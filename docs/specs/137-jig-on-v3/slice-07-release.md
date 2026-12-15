---
status: DRAFT
---

## Slice 137-07 — 3.0 released

**Goal:** jig 3.0.0 is tagged from `main` right after v2's removal, installs on all three
hosts, and tells a v2 user what changed.

**Acceptance Criteria:**

1. The release PR merges right after the PR that lands slices 05 and 06. v3's plugin
   manifests say `3.0.0`, set by release-please (spec decision 6), and tag `v3.0.0`
   points at a commit on `main`.
2. The release notes tell a v2 user what was dropped or delegated (ADR-0076 §8), how to
   adopt v3 (`adopt`), and how to stay on v2 (its last tag).
3. The owner installs 3.0.0 in a fresh home on Claude Code, Codex and Copilot, with no
   ref and by tag. On each host, a natural-prompt bug fix ends with `jig check --pr` ok.
   The by-tag check on Claude Code runs once `main` has a commit after the tag, so it
   shows the pinned `ref` works: Claude Code records `v3.0.0^{commit}` as `gitCommitSha`
   in `plugins/installed_plugins.json`, not `main`'s tip (the version string cannot
   tell them apart, since `main` stays at `3.0.0` until the next release). A failure is
   fixed in a 3.0.x release (slice 05 AC 5 already ran this check before v2 left
   `main`).
4. The last v2 release still installs by its tag on all three hosts, as slice 05 AC 1
   pinned it.
5. The release plan's status moves to `shipped`, and each release-check criterion is
   marked met with a pointer to its evidence.

**Check:** owner check. The slice stays `ready` until ACs 3 and 4 are done; `build` then
marks it done.
