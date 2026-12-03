---
slice: 125-02 -- thin-h02-comparison
pass: reconciliation
verdict: needs-changes
reviewer: reviewer (claude-opus-5.5, isolated)
reviewed_at: 2026-12-03T04:30:25Z
prompt_source: review.py reconciliation docs/specs/125-v3-poc/spec.md 125-02 + offline-subset scope note and increment file-list note (round 1)
---

VERDICT: needs-changes

REASONING:
For the offline subset, the deviation log matches the code. I checked the source for these claims and they hold: B_EXPECTED_DIGEST is pinned (c3_driver.py:70), B_APPROVAL_REF is None (:71), the `_common` skip (:171), the claim object with raw_sha256 and completion_claim_source (:325-340), the blocked-record path (:1077-1078), the "neither is set" nit (:969) and the null plugin_snapshot_sha256 (:1064). The stale-comment fixes landed (c3_proxy.py:47-48, README:108), and the freeze in plan.md:573-587 agrees with tasks.md P10. Live ACs 2 and 4, and the live parts of ACs 3 and 5, are correctly marked not-run. No DoD box is ticked, and the slice stays IN_PROGRESS. Three problems block a pass. The slice still has a narrative paragraph that contradicts the landed state. The tasks/board text and the review range are inconsistent. There is no explicit per-file sweep disposition.

SPECIFIC ISSUES:
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:58 — Stale and contradicts reality (High). It says "the slice is READY_FOR_REVIEW … The next status is READY_FOR_IMPLEMENTATION. IN_PROGRESS … waits for 125-01 DONE. Nothing here is built, approved or run." The frontmatter says IN_PROGRESS, B is built and pinned, and 125-01 is DONE. Mark this as historical or update it.
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:228-238 — The first Deviations block still reads as current ("`b_digest_status: unfrozen` is recorded until…", "name form … recorded once the offline probe … ha[s] run") (Medium). The later block resolves these points, but this block does not say it is superseded.
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:248 vs tasks.md:98 — The review range differs (Medium). The deviation log says `8cc52263..9e5a4ea5`. P11 says `8cc52263..654d84e0`, and compliance r2 (reviews/slice-02-compliance.md:13) reviewed `..654d84e0` plus the working tree. Name both ranges: craft and arch at 9e5a4ea5, compliance r2 at 654d84e0 plus the working tree.
- docs/specs/125-v3-poc/tasks.md:123 — The next action still says "Finish P11-P12 offline", but P11 is done (tasks.md:98) (Medium). It should say P12.
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:239 — The line refs are out of date (Medium). The cache chmod is cited "near lines 1093-1094" but is actually at c3_driver.py:1083-1084.
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:251 — "event_type holds the key" is ambiguous (Medium). In the null branch the key is present with value None (c3_driver.py:339). Say that plainly.
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:253 — Deferred nits are not tracked outside the slice prose (Medium). The most important is "Fix the null `plugin_snapshot_sha256` before any live B receipt relies on it". It is not in inbox.md, refinement-todo.md, plan.md or as a tasks.md gate, so the trigger can be missed when O1/O2 is renewed. Add it as an explicit pre-live gate in tasks.md.
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:226-255 — There is no reconciliation sweep with per-file dispositions (Medium). The 12 increment files are covered only implicitly. Drift-prone artifacts get no disposition at all: inbox.md, refinement-todo.md, memory, CHANGELOG, ADR index and the status board (docs/specs/README.md:364 is updated, but the log does not say so). Add a short updated/no-op/deferred list for the increment files and these artifacts. The branch-wide `main...HEAD` list is correctly out of scope here.

RECONCILIATION NOTES:
- Add a note that the B approval gate (B_APPROVAL_REF, separate from the 125-01b reference) and the `--profile-inventory --profile b` blocked-record behaviour go beyond the minimal driver change in §5. Both are logged already. The leanness sweep found no further over-build: the split of B constants between c3_driver.py and c3_profile.py (B_ALLOWED) and the duplicated a_cache default are already logged nits.
- No new TODO or FIXME markers were seen in c3_driver.py. No principle violations were seen: the profile-selection guards in the driver are deterministic.
- Live ACs 2 and 4, and the live parts of ACs 3 and 5, are not run and unverified. They are not passes.
- This review was source-only, without a Scout index (UNINDEXED).
