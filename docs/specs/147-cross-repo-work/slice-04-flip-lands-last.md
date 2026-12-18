---
status: draft
dependencies: ["147-01"]
---

## Slice 147-04 — The workspace flip lands last

**Goal:** a workspace PR cannot flip a cross-repo slice to `done` before its code is merged in
every repo it names, and hopper can ask the same question before opening that PR.

**Acceptance Criteria:**

1. `v3/tools/landed.py --base <ref> --clones <dir>` runs in a workspace checkout. For each
   slice that is `done` at HEAD and not at `<ref>`, and has `repos:`, it checks every entry
   other than the workspace itself.
2. An entry is landed when `<dir>/<owner>/<name>` is a git checkout whose default branch
   (`origin/HEAD`, else `HEAD`) has a commit whose closing trailers name the slice in
   `Jig-Spec`. The tool reads local clones only and never fetches.
3. Exit 0 and one `landed` line per slice when all are landed; exit 1 with one line per
   missing repo (`147-02: owner/name has no commit naming it`) otherwise; exit 2 when a clone is
   missing.
4. `v3/ci/` gains a commented example workspace job: clone the repos `jig status --json` lists
   for the flipped slices with a read-only token, then run the tool. Whether to make it a
   required check is the owner's call; the example does not say it is.
5. The tool is outside `v3/plugin` (not counted by ADR-0078's cap), has tests in `v3/tests/`,
   and reuses no plugin code it would have to vendor.
