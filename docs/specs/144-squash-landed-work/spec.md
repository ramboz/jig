---
status: IN_PROGRESS
release: jig-v3
---

# Spec 144: work that already landed does not block a branch that keeps going

> **Decided by the owner on 2026-12-18**, in this session: "we need to fix this in jig itself.
> we cannot be opinionated about how devs use git and block/enforce specific branch patterns".
> This reverses part of closed slice 133-06 AC 5, which blocks "a branch continued after its
> own squash-merge" and an "Update branch" merge of the base; 133-06's text is not edited.
> Status stays `DRAFT` until done, as for specs 137-143. The number is provisional and local.

## Why

PR #289 (`claude/v3-factory-gaps` → `v3-poc`) was squash-merged while the branch kept going
(spec 142-01 and its fixes). Continuing on the same branch, with or without merging `v3-poc`
back in, `jig check --pr` blocks with `SLICE_ALREADY_DONE` for 141-02, a slice this branch
built and that landed through the squash. The only ways out are a fresh branch or a
force-push: jig dictating the developer's git workflow.

`SLICE_ALREADY_DONE` (133-06) exists to stop a branch from re-doing a slice someone else
finished. That must hold. What changes is how jig tells "someone else finished it" from "my
own work already landed".

## Rule

A slice the branch flips to `done` has **landed** when the base (the tip in `--pr`, else the
merge-base) has it `done` and every line the flip commit adds to a code file is already in the
base's copy of that file. A squash or cherry-pick of the branch lands its code; someone else's
flip of the same slice does not carry this branch's lines. A flip commit that changes no code
file never counts as landed (nothing to tell the two apart).

A landed slice:
- does not block as `SLICE_ALREADY_DONE`;
- does not need to be covered by the newest `Jig-Review` (it was reviewed when it landed);
- still counts as a subject for the range (its `Jig-Spec` names a real slice).

Everything else is unchanged: a flip of a slice done on the base without this branch's code
still blocks, any new code still needs a subject and a fresh review of HEAD's tree.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | Landed flips neither block nor need re-review | `v3/plugin/jig/check.py`, `spec.py` |

## Not in scope

- A bypass for deliberately redoing a slice (133-06 limit 4 stands).
- Detecting landed work whose code the base later changed again (then it blocks as before:
  the safe direction).
