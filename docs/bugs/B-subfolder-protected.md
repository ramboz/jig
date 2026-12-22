# B-subfolder-protected

**Status:** fixed.
**Confirmed on:** `v3-poc` at 953fa0f.
**Test:** `v3/tests/test_subfolder_writes.py`.

## The bug

The write hook (`hook._rel`) named a written file relative to the hook's cwd, but the names it is compared with are
from the repo root. With a subfolder as cwd, for `Write`/`Edit` tools and `apply_patch` alike:

- `docs/conventions.md` could be written without `JIG_PROTECTED_APPROVED=1`;
- an owner's secret approval for a path did not match, and one for `docs/f.env` matched `docs/docs/f.env` instead.

## The fix

A relative path is still resolved against cwd; the result is then named from the repo's top folder. Outside a git repo
cwd stands in for it, as before.

`sub/docs/conventions.md` used to be refused when cwd was `sub`. It no longer is, as it never was from the root: only
the repo's own `docs/conventions.md` is protected.

## Not fixed here

The root is that of the repo cwd is in, not the file's: a write into another repo (or from a folder above the repo, or
from a submodule into the repo around it) is still not matched against that repo's protected file.
