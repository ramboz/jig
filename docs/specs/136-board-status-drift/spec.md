---
status: DONE
release: jig-v3
---

# Spec 136: a regenerated status board is status-only drift

> The number is provisional and local (branch off `v3-poc`). Renumber on landing if `136` is taken.

## Why

`jig check` binds a `Jig-Review` to a tree and allows one kind of change after it: a
frontmatter `status:` line in `docs/specs/*.md`. That is what lets the `done` flip come
after the review.

In this repo the flip has a second half. v2's status board, `docs/specs/README.md`, is
generated from the slice files (`python3 skills/spec-workflow/workflow.py status-board .`),
and CI's `scripts/test_board_integrity.py` fails when it is stale. So the flip also
changes the slice's row on the board, for example `READY` to `**DONE**`, and `jig check`
reports `REVIEW_STALE`. It happened on slice 135-01: the reviewer had to confirm the tree
again after the flip. The v3 release plan (`docs/releases/jig-v3.md`, scope 5) has jig
use v3 for a release cycle, so every slice finished here hits it.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | A board row whose only change is its status cell is status-only drift | `v3/plugin/jig/check.py`, one line each in the `build` and `review` skills |

## Not in scope

- Other generated files, such as the bug board `docs/bugs/README.md`. No v3 step
  regenerates them after a review.
- Checking that a board row's status matches its slice file. CI's
  `scripts/test_board_integrity.py` does that, and `jig check` reads nothing from the board.
- A configurable board path. v3 reads specs only from `docs/specs/`.

## Why this cannot hide a code or AC change

- The rule covers one path, `docs/specs/README.md`. Every other path keeps today's rule:
  code changes and spec edits other than a frontmatter `status:` line make the review stale.
- ACs live in slice files and `spec.md`, never on the board, and those files keep today's
  rule. An AC edited after the review is still stale.
- On the board, the file must keep the same lines in the same order. Each line that
  changed must be a board row (`| [<spec>](<spec>/spec.md) | <slice> | <status> | <notes> |`)
  before and after, with the spec, slice and notes cells unchanged, and its status cell a
  single status word (letters and `_`, optionally in `**`) before and after. No line can
  be added, removed, moved or rewritten, and no other text fits in the status cell.
- What can still change is one status word per row of a generated index that `jig check`
  does not read.

## Assumptions

- v2 renders a slice row as `| [<spec dir>](<spec dir>/spec.md) | <slice label> | <status> | <notes> |`
  with `**DONE**` in bold (`workflow.py render_status_table`), and a status change keeps
  the row in place. A regen that moves, adds or removes a row (a slice entering or leaving
  `DEFERRED`, which has its own table) or adds a claim suffix (`IN_PROGRESS (<branch>)`)
  still makes the review stale. That is the safe failure.
- This exists because jig keeps v2's board while it uses v3. When scope 5 removes v2's
  machinery from the repo, the rule can go with it.
