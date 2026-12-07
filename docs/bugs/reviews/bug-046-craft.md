---
bug: 046
pass: craft
verdict: pass
reviewer: jig:reviewer applying the user's pr-review skill (fresh, round 3 on the final code)
reviewed_at: 2026-12-07T16:44:18Z
prompt_source: pr-review skill craft pass
---

VERDICT: pass

REASONING:
Craft pass for the shared fix of bugs 045 and 046. Each round's reviewer applied the user's own `pr-review` skill (user scope, not jig's baseline), read-only and unattended. Round 3 ran on the final code. It found no blockers and no should-fix items. Every round-3 change matches the code and has a test that fails on the previous behaviour: clause-scoped whole-clause cues, negated headers of either cue kind voiding their bullets, the explicit use-verb list, a line after a `…:` header joining it, `|` blocks keeping blank lines (whose only consumer is `enumerate_candidates`), and the `design documentation` trigger. The two `--non-interactive` branches that are not refused are covered. The help text, SKILL.md, docs/skill-routing-verification.md and the inbox entry state the "no sidecar and no config" condition the code checks. The generated hosts/ copies carry the new code. The reviewer was read-only: the implementer ran the suite.

ROUND HISTORY (fresh reviewer each round):
- Round 1, pass (nits): numbered bullets never matched; whole-sentence negation dropped contrastive triggers, and the cue list missed `never` and curly apostrophes; the sentence split broke on `e.g.` and hard wraps; the suffix rule lost "design document(s)" and "review changesets"; headline-only marker scoping loosened the old calibration; a rejected pick was recorded as applied; `_unapplied_pick_reason` duplicated the validator; the `--non-interactive` wording overpromised; test gaps (occurrence count, two warning reasons, CI-path stderr, /etc/codex/skills counts); `substrate_anomaly` split `plugin:skill:tier` on the first colon; scaffolded projects lacked a `.candidates/` ignore rule.
- Round 2, pass (nits): a whole-clause-cue header did not negate its bullets; blank lines were dropped from `|` blocks and the `:` rule let un-bulleted items escape a negated header; `\w*` after use verbs matched "user"/"coverage"/"runtime"; bug 046 tests still asserted exact lists while /etc/codex/skills could add entries; two `--non-interactive` branches were untested; SKILL.md left out "and no config".
- Round 3, pass on the final code (nits): bug 045 Fix item 3 still described the round-2 segmentation; the /etc/codex/skills skip covered every CLI test, not just the count-dependent ones; the header join voids a second "Fire on:" header on the next line (a tiering-only trade to record).

DISPOSITION (implementer, after round 3):
- Fix item 3 rewritten to match `_segments` / `_affirmative_segments`.
- The skip moved to `_require_no_codex_admin`, called only by the count- and list-dependent tests; an unreadable directory counts as present.
- The header-join case added to bug 045's Known limits, with the other residual tiering cases (each example checked against `_classify_for_category`).
