---
status: ready
---

# Slice 157-02: day-to-day work in a project

**Goal:** in a project's folder, jig shows and asks for that project's files only.

## Acceptance Criteria

1. From a listed project's folder or below, `jig status` and `jig lint` read that project only. From anywhere else in the repo
   they read every listed project.
2. With two projects or more, `jig status` prints ids as `one/001-01`, and `jig status --json` gives each spec a `project` field.
   With none listed, both outputs are the same as before, but for `"project": null`.
3. The same spec or ADR number in two projects is not a duplicate. Twice in one project is.
4. The hook that protects `docs/conventions.md` also protects `conventions.md` in each listed project's folder, from any folder.
5. The session-start text names the listed projects and their folders, and, in a project's folder, which one this is. With none listed
   it is the same as before.
6. The `spec`, `build`, `decide`, `fix` and `adopt` skills say where a listed project's files go, and `adopt` writes the list,
   proposing it from v2 `scaffold.json` files where there are any.
7. A spec's `release:` names a plan in its project's own `releases/` when that folder exists, else in `docs/releases/`.
