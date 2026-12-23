---
status: Accepted
---

# ADR-0088: a repo lists its jig projects, and slice ids carry the project's name when there are several

## Status

Accepted (2026-12-22) by the owner: "Approve and build 157". Not frame-critiqued.

## Context

v3 reads specs from the root's `docs/specs/` only. In two of the owner's repos they are elsewhere: mystique has one project, at
`docs/opportunities/cwv/`; personalization-workspace has three isolated tracks, at `tracks/<track>/`. In both, `specs/` sits
directly in the project's folder (the owner listed both repos' files on 2026-12-22). There, a slice flipped to `done` needs no
proof, and two tracks can both have a slice 001-01. Trailer formats end up in history that cannot be rewritten, so the id's
form is hard to change later.

## Options considered

### Option A: a committed list, and ids prefixed when there are several projects (chosen)

`.jig/projects` names each project and its folder. Ids are `rtb/007-02` when the list has more than one project, `007-02` otherwise.
A list says what the owner means, gives each project a short stable name, and shows up in a diff when it changes.

### Option B: find projects by folder shape (`**/specs/NNN-name/`)

No set-up. Rejected: it also finds test fixtures (this repo has one), templates and vendored copies, and mystique has a second,
unrelated `docs/superpowers/specs/` with numbered entries. It gives no name for the ids.

### Option C: v2's `scaffold.json` as the marker

Both repos have one in each project. Rejected: it is v2's file, which `jig upgrade` removes, and the workspace root has one with no
specs. `adopt` reads it to propose the list.

### Option D: bare ids, with numbers unique across all projects

Rejected: tracks would share one number line, so they would not be isolated, and existing clashes would need renumbering.

## Decision

We will use Option A. The rules are in [spec 157](../specs/157-projects-in-subfolders/spec.md).

## Consequences

- A repo with no list behaves as before.
- A project nobody listed is still not checked. `adopt` proposes the list; nothing detects a missing entry.
- Adding a second project changes the first one's ids from `007-02` to `cwv/007-02`: commits already on open branches must
  be reworded. Merged history is not re-read.
- The proof stays per branch: a branch that touches two projects proves both.

## Assumptions

- A project's folder holds `specs/` directly.
- A repo has few enough projects to list by hand.
