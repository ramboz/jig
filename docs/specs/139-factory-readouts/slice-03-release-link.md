---
status: DRAFT
---

## Slice 139-03 — A spec's `release:` link resolves

**Goal:** a spec can name the release plan it belongs to, and `jig lint` catches a link that
points nowhere.

**Acceptance Criteria:**

1. A spec's frontmatter may carry `release: <slug>`. It is optional; a spec without it lints
   as today.
2. `jig lint` reports `LINT_RELEASE` for a `spec.md` whose `release:` slug has no file
   `docs/releases/<slug>.md` in the same repository (the root that holds `docs/specs/`).
3. A slug is lowercase letters, digits and `-`; anything else (a path, `..`, an empty
   value) is `LINT_RELEASE`.
4. `release:` on a slice file is ignored (the spec carries it).
5. Specs 132-138 get `release: jig-v3`, and `jig lint docs/specs` passes.
