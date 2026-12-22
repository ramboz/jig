# B-subfolder-untracked

**Status:** fixed.
**Confirmed on:** `v3-poc` at 9aabcb0.
**Test:** `v3/tests/test_subfolder.py`.

## The bug

`git ls-files -o` lists only the current folder down; `--full-name` only changes how names are printed. From a
subfolder, an untracked file elsewhere in the repo was therefore missed by:

- `gitx.changed_files`: `jig check --turn` and the unattended Stop hook passed instead of `UNCOMMITTED`;
- the commit hook (`hook._one`): `git add -A && git commit` passed with an untracked secret outside the subfolder,
  although `git add -A` stages the whole repo from any folder.

## The fix

Both list from the repo's top folder, and the hook reads each file from there. The hook now also names an untracked
file from the repo root, as it does a tracked one, so an owner's approval for a path matches from a subfolder too.

From a subfolder, `git add . && git commit` is now also refused for an untracked secret outside that folder, which it
would not stage. From the root the hook already did this: it reads every untracked file, whatever `git add` names.

## Found with it

A renamed `*.example` file passed the secret scan: see [B-renamed-secret](B-renamed-secret.md).
