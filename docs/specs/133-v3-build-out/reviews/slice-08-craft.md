---
slice: 133-08 — Duplicate-number check
pass: craft
verdict: pass
reviewer: reviewer/claude-opus-5.5
reviewed_at: 2026-12-10T01:40:33Z
prompt_source: review.py pr-review --richer-skill pr-review docs/specs/133-v3-build-out/spec.md 08 <deliverables>
substrate: shown
applied_skill: pr-review
shown_candidates: [pr-review:high-confidence]
shown_speculative_count: 125
---

VERDICT: pass

REASONING:
I reviewed the diff and found no blockers. `dup_numbers` adds a small check to `jig lint` that runs once per root and compares numbers as integers, keeping spec directories and ADR files in separate buckets. The `cli.py` change is a one-liner that only adds each default root if it exists. The tests cover a duplicate spec, a duplicate ADR (with and without an explicit path), a padded number matching an unpadded one, the `reviews/` subdirectory, unnumbered directories and distinct ADR numbers. Deleting the rule would make the positive tests fail. The negative tests would still pass without the rule, but each one is paired with a positive test, so none of them is vacuous. The remaining items are polish. This is a source-only review (UNINDEXED), so Scout impact and affected-test analyses are unknown, not negative.

SPECIFIC ISSUES:
- [nit][impl] v3/plugin/jig/spec.py:73,84 — `findings_missing` now also holds the `LINT_DUP_NUMBER` findings, so the name no longer matches what it contains. Rename it to something like `findings` or `root_findings`.
- [nit][impl] v3/plugin/jig/spec.py:64 — `c.is_dir() and c.name[0].isdigit() or c.is_file() and ...` relies on `and` binding tighter than `or`. It is correct, but parentheses or two named booleans (`is_spec_dir`, `is_adr`) would make the intent clear at a glance.
- [nit][impl] v3/plugin/jig/spec.py:84 — the duplicate check only looks at the immediate children of each path. An explicit path one level higher, such as `jig lint docs`, runs the file lints recursively but skips the duplicate check without saying so. CI calls `lint` with no arguments, so CI is not affected.
- [nit][impl] v3/tests/test_ci.py:53-55 — `test_header_lists_up_to_date_branches_as_item_4` is a static read of the YAML header. It sits inside `BaseCheckerJudgesTamperedHead(Repo)`, so it pays for a git-repo fixture it never uses and lives in an unrelated class. It belongs in a plain `TestCase` or next to the other header and workflow tests.
- [strength][impl] v3/plugin/jig/spec.py:62 — keying on `(is_dir, int(number))` handles the integer comparison (`064` equals `64`) and keeps spec directories and ADR files separate in one dict, with no extra branching.
- [strength][impl] v3/plugin/jig/spec.py:67 — each finding lists every colliding path, not just the first pair, so a three-way collision is reported in full in one line.
- [strength][impl] v3/tests/test_feature.py:244-262 — the ADR tests use real cases: `adr-0007` against `adr-7`, the `reviews/` critique file, and both the default and explicit-path calls in one loop.
- [strength][impl] v3/ci/jig-check.yml:12-13 — the new item (4) adds the reason in one line and fits the existing numbered list.

RECONCILIATION NOTES:
- Nit: rename `findings_missing` in `spec.lint`, since it now holds duplicate-number findings too.
- Nit: add parentheses or named booleans to the directory/ADR condition in `dup_numbers`.
- Nit: the duplicate check covers only direct children of each lint path; `jig lint docs` gets no duplicate check. The default and CI calls are covered.
- Nit: move the YAML-header test out of the git-fixture class `BaseCheckerJudgesTamperedHead`.
- Strength: the `(kind, int)` key, the findings that name every colliding path, and the realistic padded-number and `reviews/` test fixtures are worth repeating.
- Behaviour note, not a deviation: if neither `docs/specs` nor `docs/decisions` exists, bare `jig lint` passes. This matches the existing `test_no_specs_folder_by_default_passes`.
