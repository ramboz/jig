# B-renamed-secret

**Status:** fixed. The owner chose the stricter scan (2026-12-22).
**Confirmed on:** `v3-poc` at 953fa0f.
**Test:** `v3/tests/test_renamed_secret.py`.

## The bug

The secret scan reads the added lines of a patch, and git detects renames by default: a moved file's unchanged lines
are not in the patch. The scan skips `*.example` files, so a real key in one passed `jig check` and the commit hook
once the file was renamed to a scanned name. With `diff.renames=copies` a copy passed too, when its source changed in
the same diff.

## The fix

`--no-renames` in `SCAN_FLAGS` (`check.py`), which the commit hook and `jig check` share: a moved file is read whole
under its new name.

## What it costs

Moving a file that already holds a secret, or a known false positive, now blocks. An owner's approval names a path, so
a moved false positive needs an approval for the new path.

A clean scan result cached before this fix is reused until the base, `HEAD` or the approvals change.
