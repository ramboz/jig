---
status: draft
---

# Spec 157: jig projects that live in a subfolder

> **Draft: nothing here is approved to build.** The owner asked on 2026-12-22 that all of jig v3 work from subfolders, for
> the two repos below. Running jig *from* a subfolder of an ordinary repo is a bug, fixed apart from this spec
> ([B-run-from-subfolder](../../bugs/B-run-from-subfolder.md)). The open questions at the end need the owner's answers first.

## Why

`jig check` reads specs in one place, `docs/specs/` at the repo root. Two of the owner's repos keep them elsewhere, in v2's layout with
`docs_root: "."` ([ADR-0033](../../decisions/adr-0033-configurable-docs-root.md)):

| Repo | Shape | Example path |
|---|---|---|
| mystique | a big repo where jig covers one part, the CWV opportunity | `docs/opportunities/cwv/specs/007-x/slice-01-y.md` |
| personalization-workspace | a workspace repo with several isolated tracks; the code is in other repos (spec 147) | `tracks/<track>/specs/007-x/slice-01-y.md` |

The shapes come from ADR-0028, ADR-0033 and spec 084. Neither repo was read for this draft, and
ADR-0028 (July 2026) says personalization-workspace was then still moving its flat `docs/` into `tracks/`.

Probed on `v3-poc` at 5fda5d8 with a scratch repo of each shape, from the root and from the project's folder:

- `jig status` says there are no specs, and `jig lint` exits 0 having read nothing.
- A commit with `Jig-Spec: 001-01` is refused with `NO_SUBJECT`: jig finds no such slice.
- **A slice flipped to `done` with no trailer and no review passes `jig check`.** The gate is silently off for these projects.
  The same holds for a `docs/specs/` in a subfolder (`tracks/one/docs/specs/`), which `status` and `lint` do read from there.
- Two tracks can both have a `001-01`, and nothing in a trailer says which one is meant.

## In scope

1. A repo names its jig projects, and every command and hook reads specs, decisions and `conventions.md` in each.
2. Slice ids that stay clear when two projects use the same number.
3. Working in one project shows only that project's specs.
4. A code repo finds a slice in a workspace's track.

## Not in scope

- A separate proof per project. `jig check` still judges everything the branch changes: a branch that mixes two tracks proves both.
- A separate base, Stop hook or CI job per project.
- Configurable names for `specs/` or `decisions/` (ADR-0033 rejected that too).
- Moving v2 projects over: slice 137-08 (`jig upgrade`). It deletes `scaffold.json`, where v2 records `docs_root`, and assumes
  one project per repo, so it must write the list below first. That slice needs the owner's change.

## Proposed rules

**The list.** `.jig/projects`, committed at the repo root, one project per line: a name and the folder that holds its `specs/`.

```
cwv    docs/opportunities/cwv
```

With no such file, nothing changes: the one project is the root's `docs/`. With one, only the listed projects count; a repo that
also uses the root's `docs/` lists it (`main docs`). The check reads the list at the base and at HEAD together, so a branch
cannot drop a project to hide its flips.

**The ids.** With one project, ids stay `007-02`. With more, they are `<name>/007-02` in every trailer, in `covers:` and in
`jig status`; a bare id is refused, and the message gives the full ones.

**What is code.** A project's `specs/` and `decisions/` are documents, as the root's `docs/` is. Everything else keeps today's rule.

## Slices

| # | Slice |
|---|---|
| 01 | The check sees listed projects: flips, trailers and reviews |
| 02 | Day-to-day work in a project: `status`, `lint`, the hooks and the skills |
| 03 | A code repo finds a slice in a workspace's track |
| 04 | Owner check on mystique and personalization-workspace |

01 comes first because it closes the silent pass.

## Open questions for the owner

1. **How does jig learn where the projects are?** Proposed: the `.jig/projects` list. The alternative is no set-up at all, where
   every folder with `specs/NNN-name/` is a project. That also picks up test fixtures (this repo has one under
   `v3/tests/fixtures/`), vendored copies and templates, and gives no short, stable name for the ids.
2. **Are `<name>/007-02` ids right for the tracks?** The alternative is to keep bare ids and make numbers unique across all
   tracks, which means renumbering where they already clash, and tracks that are not isolated.
3. **Do the real repos match the shapes above?** In particular: does mystique also use its root's `docs/specs`, and does each track
   hold its `specs/` directly or in `tracks/<track>/docs/specs`?
