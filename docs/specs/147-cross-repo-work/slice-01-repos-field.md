---
status: ready
---

## Slice 147-01 — A slice's `repos:` field

**Goal:** a slice says which repos its code lands in, `jig lint` checks the shape, and a
dispatcher reads it from `jig status --json`.

**Acceptance Criteria:**

1. A slice may carry `repos: [owner/name, host/owner/name]` (one frontmatter line). The
   brackets are optional; entries are comma-separated and trimmed. Each entry is
   `owner/name` or `host/owner/name`, made of lowercase letters, digits, `.`, `_` and `-`.
2. `jig lint` reports `LINT_REPOS` for an entry of any other shape, an empty list, or a
   duplicate entry. A slice without `repos:` lints as today.
3. `jig status --json` adds `"repos": ["owner/name", ...]` to each slice, in file order, or
   `null` when the slice has no `repos:` line. `version` stays `1`; `v3/README.md` documents
   the field and that `null` means the repo that holds the slice.
4. `jig status` text output is unchanged.
5. `v3/tests/test_size.py` stays green.
