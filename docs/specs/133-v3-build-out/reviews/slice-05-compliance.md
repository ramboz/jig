---
slice: 133-05 — Destructive patterns and CODEOWNERS
pass: compliance
verdict: pass
reviewer: general-purpose (claude-opus-5.5)
reviewed_at: 2026-12-10T01:37:18Z
prompt_source: review.py implementation docs/specs/133-v3-build-out/spec.md 133-05 <deliverables>
---

VERDICT: pass

REASONING:
A shared `GIT` option-skipping prefix (lifted verbatim from the old COMMIT_RE) now fronts the push, reset and new clean patterns. COMMIT_RE reuses it, so behaviour there is unchanged. `test_hooks.py` runs 30 tests, all OK. Regex probes confirm every listed deny and allow case. Deleting the new patterns would make the new subtests return 0 instead of 2, so they are not vacuous. Kernel growth is +5/-3 (net +2) in hook.py, within the <=10 budget (AC6). The CODEOWNERS line, README line, and residuals in the slice and ADR-0076 §2 row match AC4 and AC5.

AC1-AC6: met (hook.py:20-24, test_hooks.py, CODEOWNERS.example:7, README.md:19, slice residuals paragraph, ADR row).

SPECIFIC ISSUES:
- hook.py:20 — GIT prefix can't skip a quoted option value with spaces (`git -C "a b" push --force` still allowed). Not a regression; COMMIT_RE has the same limit. Low severity.
- hook.py:24 — `git clean -nf` is denied (harmless over-block).
- hook.py:22 — `[\s:]\+\S` also matches `src:+dst` (git rejects anyway). Harmless.

RECONCILIATION NOTES:
- Record the quoted-option-value limit as a known residual shared with COMMIT_RE.
- Note `git clean -nf` over-block as a deliberate conservative choice.
- DoD unticked and status IN_PROGRESS; tick after the review is recorded and a green full-suite run (reviewer did not confirm the full suite).
