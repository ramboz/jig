---
bug: 045
pass: bug-review
verdict: pass
reviewer: jig:reviewer (fresh, round 4 on the final code)
reviewed_at: 2026-12-07T16:47:21Z
prompt_source: review.py bug-review docs/bugs/045-craft-pass-drops-richer-skill.md <deliverables>
---

VERDICT: pass

REASONING:
The fix addresses all four root-cause defects: the silent pick drop, declaration beating observation in `substrate:`, naive tiering, and leaked jig copies plus truncation-prone output. It does not just mask the symptom. The regression tests would be red before the fix and green after it. The closure protocol is real: grep terms and `git log -S` are recorded, and every affected site has a disposition. The round-4 reviewer checked six record and test corrections against the code, and each holds. Fix item 3 matches `_segments`, `_affirmative_segments` and `_classify_for_category`. Every Known-limits example was traced through the regexes and gives the stated tier. The closure lists `parse_skill_frontmatter`. The `record-review --non-interactive` help matches `_substrate_lines`. The Codex-admin skip is limited to the count-dependent tests. The renamed test exists and fails without the change. Nothing in the record contradicts the code.

ROUND HISTORY (fresh reviewer each round):
- Round 1, needs-changes:
  - a rejected pick was recorded as applied;
  - the negation filter was too broad;
  - the warning's reason text duplicated the validator's checks;
  - the `--non-interactive` wording overpromised;
  - two warning reasons were untested;
  - the closure did not cross-reference bug 046 or note the ADR-0040 D3 / spec 096 extension;
  - the reuse-decision wording was inaccurate.
- Round 2, pass (nits):
  - "design documentation" recall was lost;
  - the help text and SKILL.md left out "and no config";
  - the hermeticity claim was stronger than the tests;
  - Known limits omitted two likely cases;
  - skill-routing-verification did not mention `jig~`/`.trash` or `rejected_pick`.
- Round 3, needs-changes (record only; code and tests found sound):
  - Fix item 3 had been appended to rather than rewritten, and two of its sentences contradicted the code;
  - Known limits omitted the clause-scoping and header-join trades;
  - one marker example did not show its limit;
  - "a blank line ends a bullet list" overclaimed;
  - `parse_skill_frontmatter` was missing from Affected call sites;
  - nits: the `record-review --non-interactive` help was stale, and the fixture docstring was inaccurate.
- Round 4, pass on the final code (nits): one more header-voiding case to list; "says `shown` regardless" ignored config precedence; the skip wording was looser than the code.

DISPOSITION (implementer, after round 4):
- The header-voiding case was added to Known limits.
- The help now says `shown` applies when a list was shown and no config applies.
- The skip wording now matches the helper: any entry, or an unreadable directory.
