---
slice: 133-05 — Destructive patterns and CODEOWNERS
pass: craft
verdict: pass
reviewer: general-purpose (claude-opus-5.5)
reviewed_at: 2026-12-10T01:42:52Z
prompt_source: review.py pr-review docs/specs/133-v3-build-out/spec.md 133-05 <deliverables> --richer-skill pr-review
substrate: shown
applied_skill: pr-review
shown_candidates: [pr-review:high-confidence]
shown_speculative_count: 125
---

VERDICT: pass

REASONING:
One shared global-option prefix (GIT) covers every git pattern in DESTRUCTIVE and COMMIT_RE. Adds +refspec and git clean -f/--force denies; hook.py net +2 lines. Full v3 suite (30 tests in test_hooks) passes. Each new deny/allow case fails if its pattern is removed; the `&& echo +1` case pins the [^;&|] stop. A few fail-closed false positives and minor misses; none a blocker.

SPECIFIC ISSUES:
- [nit][impl] hook.py:22,24 — `[^;&|]*` crosses newlines (old `.*` did not): "git push origin fix\nrm -f x", "git clean -n\nls -f", "git push origin main # +1" false-deny. Fix: `[^;&|\n]*` + one multi-line safe test.
- [nit][impl] hook.py:22 — quoted refspecs get through (`git push origin "+main"`); bundled `-uf` also (pre-existing). Add `["']?` before `\+` or record as residual.
- [nit][impl] hook.py:78 — deny message omits `git clean`.
- [nit][impl] ci/README.md:19 — names `v3/plugin/` and workflows beyond AC5 wording; accurate vs CODEOWNERS.example.
- [strength] shared prefix; table-driven deny/near-miss allow tests; residuals stated identically in ADR and slice.

RECONCILIATION NOTES:
- Log newline false positives or fix with `[^;&|\n]*` + test.
- Add quoted `+refspec` and bundled `-uf` to residuals or close cheaply.
- Update deny-reason string to mention `git clean`.
