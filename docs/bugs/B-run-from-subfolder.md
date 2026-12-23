# B-run-from-subfolder

**Status:** fixed.
**Confirmed on:** `v3-poc` at 5fda5d8.
**Test:** `v3/tests/test_run_from_subfolder.py`.

## The bug

Run from a subfolder of a repo whose specs are in the root's `docs/specs`:

| Command | What it did | Now |
|---|---|---|
| `jig status` | "no specs under docs/specs" | lists them, as from the root |
| `jig lint` | printed nothing and exited 0, also on a broken spec | the findings, named from the root |
| `jig teeth`, `jig check` | refused good work with `TEETH_VACUOUS` | same result as from the root |
| the unattended Stop hook | the same wrong refusal | same result as from the root |

jig named files from the repo root, then looked for them in the current folder. The test on HEAD also ran in the
subfolder, while the one on the base, and CI, ran in the root.

## The fix

`check`, `teeth`, `status` and a bare `lint` move to the repo's top folder before they start (`cli._enter_root`), and the
Stop hook checks from there. `status` uses the nearest folder, from the current one up to the top, that holds
`docs/specs`, and `lint` the nearest that holds `docs/specs` or `docs/decisions`, so those
two still read a subfolder's own docs. `lint PATH`, `scan FILE` and a relative `JIG_SECRET_ALLOW_FILE` still name a path from
the current folder.

## What changes for a user

A `jig teeth` command always runs from the repo root, as CI runs it, so its paths are named from there. From a
subfolder jig says so. Before, no such command could pass from a subfolder whose test files are not also there.

## Not covered

This does not make jig work for a project whose specs are in a subfolder; that is
[spec 157](../specs/157-projects-in-subfolders/spec.md). For such a project:

- `docs/opportunities/cwv/specs/` or `tracks/<name>/specs/` is not seen at all, whatever folder jig runs in. If the repo's
  root also has `docs/specs`, `status` and `lint` run in the project's folder now list the root's specs, where they said there were none.
- `<folder>/docs/specs/` is read by `status` and `lint` from there, but `jig check` ignores it: a slice flipped to `done`
  there needs no proof.
