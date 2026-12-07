---
bug: 046
pass: bug-review
verdict: pass
reviewer: jig:reviewer (fresh, round 3 on the final code)
reviewed_at: 2026-12-07T16:44:18Z
prompt_source: review.py bug-review docs/bugs/046-review-record-leaks-skill-inventory.md <deliverables>
---

VERDICT: pass

REASONING:
The record matches the code. `_substrate_lines`' shown branch writes only the high-confidence `name:tier` entries plus `shown_speculative_count`, and the config branch consumes the sidecar. `substrate_anomaly` uses `rpartition`. The scaffolded `.gitignore` rule and its test are present. Every test named in the record exists and asserts what the record says. The closure entries are honest. Exactly 30 of jig's own records carry `shown_candidates`. One record was spot-checked: about 114 speculative and 7 high-confidence entries. In the regenerated status-board audit, the `servo:*` names match the records' high-confidence lists. The Residual exposure paragraph correctly limits the audit to declined high-confidence names and `applied_skill`. Nothing crosses the fix class.

ROUND HISTORY (fresh reviewer each round):
- Round 1, needs-changes: the config branch did not consume the sidecar; scaffold-init wrote no `.candidates/` ignore rule; tests were missing (exact occurrence count, the no-high-confidence case, config consume); Evidence and closure were inaccurate about the ignore rule and did not account for `run_candidates` under config; the residual (high-confidence names still committed) was unstated; the 096-05 amendment was not flagged; `substrate_anomaly` split `plugin:skill:tier` on the first colon.
- Round 2, pass (doc nits): the record misstated how candidates get a namespaced name; skill-routing-verification said the speculative names "stay in the git-ignored sidecar"; the residual omitted the status-board audit; the record misattributed the reason for jig's own `.gitignore` comment.
- Round 3, pass on the final code: should-fix, carry the flag about jig's own 30 inventory-bearing records into an owner-facing inbox entry; nit, the shown-branch block omitted the optional `rejected_pick:` line.

DISPOSITION (implementer, after round 3):
- Added docs/inbox.md `richer-skill/trim-own-records` (owner decision, with a resolution trigger).
- Added the optional `rejected_pick:` line to the record's shown-branch block.
