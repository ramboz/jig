---
slice: 125-03 -- case-family-expansion
pass: arch
scope: H04-ISOLATION-ATTEMPT
verdict: fail
disposition: WITHDRAW
reviewer: fresh scoped architecture reviewer, relayed by the coordinator; requested model Sol per its envelope; served identity, usage and cost unknown (null); UNINDEXED (no Scout)
reviewed_at: 2026-12-05T01:23:51Z
prompt_source: coordinator-built scoped arch prompt for the H04 launch-isolation attempt; a parent-session artifact that is not committed and that the custody task did not read
---

**H04 launch-isolation attempt, arch pass, first record (December 4, 2026).** Scope: `H04-ISOLATION-ATTEMPT`, the one bounded offline attempt at launch contract `h04-launch/2` (work item H13 in tasks.md). It ran on branch `h04-launch-isolation` from base `586e0584ce1ecd49bcceaf64b256ef2f16966b3b`, and its six code files are archived as a gzip-compressed diff in [`evidence/h04/isolation-v2/attempted-launch.patch.gz`](../evidence/h04/isolation-v2/attempted-launch.patch.gz). This verdict covers that attempt only. The H04 offline-subset pass in [`slice-03-arch.md`](slice-03-arch.md) is a different record and it stays as it was.

Name and round: `slice-03-arch.md` ended at `round: 1`. This is the first arch review of the new increment, so the reviewer carried the count on and its own line reads `round: 2`. The file has its own name so that the milestone pass stays intact. The review-evidence gate reads only the canonical `slice-NN-<pass>.md` names, so this file clears no gate. The board's selection audit reads a `substrate:` field. This record has none, because the custody task does not know which richer-skill candidate the reviewer applied.

Result: `fail`, with disposition `WITHDRAW`. The coordinator relayed the disposition as the approved stop path. It approves no new variant, no freeze at (b), no live or budget step and no cache question. The `fail` is recorded as returned.

Reviewer: a fresh scoped architecture reviewer. Its envelope names Sol as the requested model and says that served identity, usage and cost are unknown. It also says its findings are UNINDEXED, because Scout access was unavailable. The custody task did not see the reviewer's prompt or tools, so this record states nothing beyond the envelope. Usage: `null`. The `reviewed_at` field holds the UTC time at which the custody task saved the envelope, within a minute, since the envelope carries no timestamp. In the session's local time that is 17:23 on December 4, the date that this heading and the other records use.

Paths and line numbers: the envelope's file paths and line numbers are historical attempt-time identifiers. They point at the attempt-time working-tree bytes of the six code files, and the live files, which are back at their `586e0584` bytes, do not match them. Decompressing the archive above with `gzip -dc` and applying the result to the base gives the attempted files, and a parent-session artifact that is not committed holds exact copies of them. Three documents and the manifest were rewritten after this review, so their line numbers no longer match the live text either. Their attempt-time identities are below. The exact attempt-time diff of the three documents against the base is a parent-session artifact (44,154 bytes, sha256 `f8baef355c5dc61decf184b3ffd5bb98bfe397b7a97202bb079c0608df6ea223`) and is not committed.

- `docs/specs/125-v3-poc/tasks.md`: 1,029 lines, sha256 `3d77e95dfdf36faac9e5a38442046dcef56b879fa0db9b505e1d8c2d050c7ebc`.
- `docs/specs/125-v3-poc/plan.md`: 853 lines, sha256 `6aa937a390b6bb0a4bef38530be067c9c0b974f497d621a446eb8df4037db5c2`.
- `docs/specs/125-v3-poc/slice-03-case-family-expansion.md`: 199 lines, sha256 `2866fcfa7ae9972b16107e0797ef6f646c840ce9e8ebb92456f0f5d037249c1e`.
- `docs/specs/125-v3-poc/evidence/h04/isolation-v2/MANIFEST.md`: 72 lines, sha256 `6c9b59cdd47ac37c56051c728759e47bac4de2d798a941d9334921a09256674f`.

Envelope: the text below is the envelope as the coordinator relayed it, from its `VERDICT:` line to its last line (2,981 bytes, sha256 `3b556254d0fc25ad7560cef46caedd5867bae61f9d9751366cddddea3f6fd99b`). The custody task reproduced it from the handoff message, so no earlier byte file exists. It is unfenced, as in `slice-03-arch.md`, so that its `round:` line stays a line of its own.

What follows: the six code files return to their `586e0584` bytes, and the attempt prose in tasks.md, plan.md, the slice-03 log and the manifest is rewritten as attempted and withdrawn (see [`MANIFEST.md`](../evidence/h04/isolation-v2/MANIFEST.md) for the custody record). H04 stops with the failed readiness evidence. Whole 125-03 stays IN_PROGRESS with no box ticked.

Verdict, verbatim:

VERDICT: fail

REASONING:
The equal-for-both delta is minimal, and code/tests explicitly distinguish its new settings from the unchanged H02 goldens. But discovery suppression cannot redirect arm A’s frozen cwd-relative commands, and no actual `/2` listing establishes even the narrower shadowing repair. This rejects retaining this increment as a repair—not the prior offline-subset milestone.
round: 2 · open: isolation-v2-routing, isolation-v2-retention · searched: h04_launch.py:87-95,217-294; h04_inventory.py:212-224,371-427; run_h04_offline.py:247-330; tasks.md:655-711; isolation-v2/MANIFEST.md:3

SPECIFIC ISSUES:
- [blocker][impl] experiments/v3-poc/h04_launch.py:87-95 — **isolation-v2-routing:** the added rule changes discovery only; the launch preserves cwd, permissions and enable lists. tasks.md:665,709 confirms the three enabled A commands would still resolve into editable target source even if the setting works. Clean isolation remains impossible within the authorized immutable boundary; STOP is already approved.
- [blocker][impl] docs/specs/125-v3-poc/tasks.md:711 — **isolation-v2-retention:** retention after items “1 to 4” weakens the fixed five-item requirement at :669,682. Moreover, :686 records no real listing, so the narrower repair’s evidence gate is unmet—not merely awaiting architectural endorsement.
- [nit][impl] experiments/v3-poc/run_h04_offline.py:265-269 — The settings digest represents expected plan content, not observed settings bytes. Plans are collected before listing (:310-314), including failed/not-run arms; describe this as planned configuration identity, not proof of the contract actually used.
- [strength][impl] experiments/v3-poc/test_h04_inventory.py:457-486 — Tests pin the one-key departure from H02 and refusal of old settings. Together with the closed-rule checks, this genuinely exposes golden coverage limitations without changing H02; it does not verify host behavior.

RECONCILIATION NOTES:
Disposition: **WITHDRAW** the active `/2` repair and archive the public attempt evidence. Stop H04; whole 125-03 remains IN_PROGRESS/unticked. No alternative variant, immutable edit, freeze or live/budget escalation follows.

Prior milestone findings: remedy framing, system-service qualification, summary freshness, hidden-read wording and export precondition are resolved through documented limits (tasks.md:600,651); caller trust remains an accepted, still-open limit. Q1 is resolved by STOP; Q2 has documented catalog support but unknown host effect; Q3 remains deferred. Prior strengths/pass do not approve this delta.

Log unchanged-golden/new-settings identity separately from execution evidence. Fingerprints and tool-time hook observations remain unavailable. Findings are **UNINDEXED**: Scout access is unavailable; indexed impact/review/affected-test analyses are unknown. Executions and hashes are documentary evidence only. Requested model: Sol; served identity, usage and cost unknown.
