---
status: ready
---

# Spec 157: jig projects that live in a subfolder

> **Approved to build by the owner (2026-12-22): "Approve and build 157".** The owner asked that all of jig v3 work from
> subfolders, for the two repos below. The hard-to-reverse part is
> [ADR-0087](../../decisions/adr-0087-projects-list-and-prefixed-slice-ids.md). Running jig *from* a subfolder of an ordinary
> repo was a bug, fixed apart from this spec ([B-run-from-subfolder](../../bugs/B-run-from-subfolder.md)).

## Why

`jig check` reads specs in one place, `docs/specs/` at the repo root. Two of the owner's repos keep them elsewhere, in v2's layout with
`docs_root: "."` ([ADR-0033](../../decisions/adr-0033-configurable-docs-root.md)):

| Repo | Shape | Example path |
|---|---|---|
| mystique | a big repo where jig covers one part, the CWV opportunity | `docs/opportunities/cwv/specs/007-x/slice-01-y.md` |
| personalization-workspace | a workspace repo with several isolated tracks; the code is in other repos (spec 147) | `tracks/<track>/specs/007-x/slice-01-y.md` |

The owner listed both repos' files on 2026-12-22: mystique has the one project, no numbered specs in the root's `docs/specs`, and
an unrelated `docs/superpowers/specs/`. personalization-workspace has the tracks `offer-management`, `rtb` and
`contextual-experimentation` (no specs yet), and a `scaffold.json` at its root with no specs. Neither repo was read otherwise.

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

A name is lowercase letters, digits and single `-`. Blank lines and lines that start with `#` are skipped. With no such file, nothing
changes: the one project is the root's `docs/`. With one, only the listed projects count; a repo that also uses the root's
`docs/` lists it (`main docs`). The check reads the list at the base and at HEAD together, and with `--pr` and a base
ref at that branch's tip too, so a branch cannot drop a project, or miss one listed since, to hide its flips. A list that is empty or has a bad line is refused.

**The ids.** With one project, ids stay `007-02`. With more, they are `<name>/007-02` in every trailer, in `covers:` and in
`jig status`; a bare id is refused, and the message gives the full ones. A project the branch drops keeps its name as a prefix.

**What is code.** A project's `specs/` and `decisions/` are documents, as the root's `docs/` is, once the list at the base names the
project: a branch cannot exempt its own code by listing a folder. Everything else keeps today's rule. The list itself is code.

## Slices

| # | Slice |
|---|---|
| 01 | The check sees listed projects: flips, trailers and reviews |
| 02 | Day-to-day work in a project: `status`, `lint`, the hooks and the skills |
| 03 | A code repo finds a slice in a workspace's track |
| 04 | Owner check on mystique and personalization-workspace |

01 comes first because it closes the silent pass.
