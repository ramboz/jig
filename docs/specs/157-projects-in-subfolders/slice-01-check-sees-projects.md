---
status: draft
---

# Slice 157-01: the check sees listed projects

**Goal:** a slice in a listed project is held to the same proof as one in the root's `docs/specs`.

## Acceptance Criteria

1. With `cwv docs/opportunities/cwv` in `.jig/projects`, a commit that flips
   `docs/opportunities/cwv/specs/001-a/slice-01-x.md` to `done` with no trailers is refused, as it is in `docs/specs`; with
   `Jig-Spec: 001-01` and a passing `Jig-Review` that covers it, it passes.
2. With two projects `one` and `two` that both have a slice 001-01: `Jig-Spec: one/001-01` with `covers:one/001-01` proves a flip in `one`
   and not one in `two`. `Jig-Spec: 001-01` is refused, and the message names `one/001-01` and `two/001-01`.
3. A status-only change to a listed project's slice does not make its review stale. Any other change to it does.
4. A branch that removes a project from the list, or deletes the file, and flips a slice there to `done` with no trailers is refused.
5. A branch that adds the list has the projects it adds checked in that same branch.
6. A file in a listed project's `specs/` or `decisions/` is not code, whatever its type. `tracks/one/tool.py` is code.
7. A line that is not `<name> <folder>`, a name used twice, a name that is not lowercase letters, digits and `-`, one project
   inside another's `specs/` or `decisions/`, and a folder that is absolute, has a `..` part or does not exist are each refused by `jig lint`, with
   the line. `jig check` refuses a list it cannot read instead of ignoring it.
8. With no `.jig/projects`, every existing test passes unchanged.
