---
slice: 133-08 — Duplicate-number check
pass: reconciliation
verdict: pass
reviewer: reviewer/claude-opus-5.5
reviewed_at: 2026-12-10T01:52:01Z
prompt_source: review.py reconciliation docs/specs/133-v3-build-out/spec.md 08
---

VERDICT: pass

REASONING:
I checked the deviation log against the code and found it accurate. `dup_numbers` in `v3/plugin/jig/spec.py:60-67` checks only the direct children of each root, groups entries by `(is_dir, int)`, needs a `-` after the number (`NUMBER` at `spec.py:11`, so `adr-0007.md` is skipped) and uses the renamed `early` list (`spec.py:74-85`). The default roots are in `cli.py:41`. Every evidence test named in the log exists in `v3/tests/test_feature.py`, including the header test at line 335, which was moved into the template tests as the log says. The header item (4) is in `v3/ci/jig-check.yml:12-13`, the matching README change is in `v3/ci/README.md:11-13`, and the regenerated board row is at `docs/specs/README.md:378`. I found no over-building and no new TODO/FIXME comments.

SPECIFIC ISSUES:
- slice-08-duplicate-number-lint.md:35 — "Reconciliation review passed" was ticked before this review ran. It is correct now, but the box should be ticked only after the review. (Medium)
- slice-08-duplicate-number-lint.md:42 — I could not check the AC 6 line count (+16/-4, net +12) because this review is read-only and I could not run `git diff`. The code looks consistent with about 12 lines, but the 12-line limit is met exactly, with no margin. (Medium)

RECONCILIATION NOTES:
- One side effect is not logged. Running `jig lint` with no paths now also searches `docs/decisions` for files named `spec.md` or `slice-*.md` (`spec.py:80-82`), not only for duplicate numbers. It does nothing today because no such files exist, but it is a wider scope and worth one line under deviation 1.
- The Files-changed list covers the whole branch (`main...HEAD`). The sweep's catch-all last row explains that, and this slice's own changes are each accounted for. No omissions.
- Principles check: the check is deterministic, makes no network calls and adds no imports, so it is consistent with the design principles.
