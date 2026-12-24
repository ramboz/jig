# B-slice-names

**Status:** fixed.
**Confirmed on:** `v3.0.0-beta.15` and `v3.0.0-beta.16`.
**Test:** `v3/tests/test_slice_names.py`.

## The bug

In one of the owner's repos, `jig status` listed a slice with the id `None` (seen on 2026-12-23, checking slice 157-04). jig reads an id
only from a file named `slice-NN-name.md`. For any other name, such as `slice-01b-x.md`, `slice-01.md` or `slice-notes.md`:

- a flip to `done` with no trailer and no review passed `jig check`, with "nothing to check", also in `--pr --strict`;
- `jig lint` said nothing if the spec had one slice with a normal name;
- `jig status` showed `None`.

## The fix

- One lowercase letter after the number is part of the id: `slice-01b-x.md` is `020-01b` (ADR-0089). `jig check`, `lint`, `status`,
  `landed.py` and `cost.py` read it.
- A file meant as a slice whose name gives no id cannot be flipped to `done` (`NO_SUBJECT`), and `jig lint` reports it
  (`LINT_SLICE_NAME`). "Meant as a slice" is an `.md` file directly in a spec's folder whose name starts with the word `slice`, in any letter case; `slices.md` is not.
  Renaming the file, or setting it back to `ready`, clears the refusal; under its new name the flip needs proof.
- A merge commit can flip a slice too, for example when `main` renames a file that the branch had set to `done`. A slice counts as flipped
  by the commit where it is `done` and was not in any parent.
- `jig status` shows that file's name instead of `None`. `--json` still gives `null`.

## What changes for a user

- `jig lint` can fail in a repo where it was clean: rename the file it names. A lettered slice is now linted like any other, so it
  can also be told that its status or its acceptance criteria are wrong.
- A flip of a lettered slice to `done` now needs a trailer and a review.
- In prose, `cost.py` reads only the letters `a` to `f`, so that "100-20s" is no ticket. Tags, trailers and file names take any letter.
- `jig lint` says nothing about such a file that is already `done`. Renaming it would count as a new flip, which needs proof.
