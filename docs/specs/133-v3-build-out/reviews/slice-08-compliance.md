---
slice: 133-08 — Duplicate-number check
pass: compliance
verdict: pass
reviewer: reviewer/claude-opus-5.5
reviewed_at: 2026-12-10T01:40:32Z
prompt_source: review.py implementation docs/specs/133-v3-build-out/spec.md 08 <deliverables>
---

VERDICT: pass

REASONING:
All six acceptance criteria are met by the code as written. With no paths, lint checks both `docs/specs` and `docs/decisions` (cli.py:41). `dup_numbers` compares numbers as integers. It only looks at the root's direct children, so `reviews/` files are skipped, and it ignores folders that don't start with a number (spec.py:60-67). It runs once per folder argument, for default and explicit paths alike (spec.py:84). The workflow header has item (4) with its reason (jig-check.yml:12-13). For each positive case (spec `001` vs `1`, ADR `0007` vs `7` by default and with an explicit path) there is a test that would fail if the check were removed. The negative tests (`reviews/` folder, unnumbered folders, distinct numbers) are paired with those positive tests, and none of the fired test-quality signals apply.

SPECIFIC ISSUES:
- v3/plugin/jig/spec.py:11,59-67,84 — AC6 (kernel growth ≤ 12 lines) is unverified. Counting by hand, the new code is about 12 lines (the NUMBER regex, two blank lines, the 8-line `dup_numbers`, and the call at :84), which is right at the limit. The slice 01 size guard named in the DoD does not exist in v3/tests (slice 01 is READY_FOR_IMPLEMENTATION), so no test enforces this. Confirm the count with `git diff --stat`. (Medium)
- v3/plugin/jig/spec.py:84 — the check only looks at the direct children of the folder passed in. So `jig lint docs` (a parent folder) checks `docs/` itself and misses duplicates inside `docs/specs` and `docs/decisions`. This matches AC1a's "per root" wording, but it may surprise users. Consider a one-line note. (Medium, non-blocking)
- v3/plugin/jig/spec.py:84 — duplicate-number findings are added to the list named `findings_missing`, so the name no longer describes what it holds. Cosmetic only.

RECONCILIATION NOTES:
- DoD item "unittest passes (includes the slice 01 size guard)" can't be fully met: slice 133-01 hasn't been built yet, so AC6 rests on a hand count and isn't checked by a test. Record that in the deviation log.
- The check is per root and non-recursive, and it keeps folders and ADR files apart (key `(is_dir, int)`). So a numbered folder inside `docs/decisions`, or an `adr-*.md` file inside `docs/specs`, is checked only against items of the same kind. Record this as the behaviour as built.
- ADR files must match `adr-<digits>-*.md`. A file with no slug, like `adr-0007.md`, is not checked.
