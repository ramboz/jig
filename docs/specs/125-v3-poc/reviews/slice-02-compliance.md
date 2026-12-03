---
slice: 125-02 -- thin-h02-comparison
pass: compliance
verdict: needs-changes
reviewer: reviewer (claude-opus-5.5, isolated)
reviewed_at: 2026-12-03T04:09:29Z
prompt_source: review.py implementation docs/specs/125-v3-poc/spec.md 125-02 <9 deliverables> + offline-subset scope note (round 1, final-review rotation)
---

VERDICT: needs-changes

REASONING:
The code side of the offline subset matches slice §4–§6. Under `b`, the B build starts from the retained A cache and checks A's digest before and after. It uses an exact single byte replace of the version string and a temp dir that is then moved into place. The B digest is pinned. Allowed-set enforcement covers both `skill_inventory` and `ProfileWatch`, with missing and extra skills flagged in both name forms. B live modes refuse before any credential lookup, B receipt names get a `-b` suffix, and the claim-capture fixes are in. A's default call shapes are unchanged. Tests would fail if any of these features were removed, and the dead-proxy `profile-inventory-b.json` receipt confirms the 6/15 split and the bare-name form.
The blocker is the docs. tasks.md still calls 125-02 READY_FOR_IMPLEMENTATION and "not built". plan.md says the B digest is recorded in tasks.md, but it is not there, and the slice marks the freeze row (AC5) as not-run even though the offline freeze was done. Paired ACs 2 and 4, and the live parts of 3 and 5, were not run and are unverified, not passed.

SPECIFIC ISSUES:
- docs/specs/125-v3-poc/tasks.md:123 — The status-board row still says "READY_FOR_IMPLEMENTATION … not built" and "unbuilt check contract". This contradicts the slice frontmatter (`status: IN_PROGRESS`) and the P8–P10 rows marked "done (offline)". (High)
- docs/specs/125-v3-poc/tasks.md:103 — "125-02 is READY_FOR_IMPLEMENTATION after spec review round 3" is stale in the same way. (Medium)
- docs/specs/125-v3-poc/tasks.md:97 / plan.md:569 — Slice §5 and plan.md:569 say the B digest is "recorded here and in tasks.md", but `d0a21391…` does not appear anywhere in tasks.md. P10 only says it was "recorded in plan.md and the slice". Either add the digest to tasks.md or correct the plan's claim. (High)
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md (Verification scenario, "Hash/freeze the selected proposal" row) — This row says "Not executed / not-run", but plan.md:583-589 and the slice's "Offline preparation observed" section record the freeze as done offline. Mark it as offline-only with the plan.md freeze evidence. Keep it explicitly open for the paired run, since the held-out-results ordering is not tested yet. (Medium)
- experiments/v3-poc/c3_driver.py:1063 — `plugin_snapshot_sha256` reads `snap.get("sha256") or snap.get("digest")`, but snapshots only have `tree_digest`. As a result `profile-inventory-b.json` records `"plugin_snapshot_sha256": null`. The bug predates this change but now also affects the new B receipt. Read `tree_digest` instead, or disclose it. (Medium)
- experiments/v3-poc/c3_driver.py:1093-1094 — Profile-`a` `--profile-inventory` still makes the whole cache root writable, including the retained A snapshot and the pinned B snapshot. Default-`a` behavior is preserved as the spec requires, and B builds re-check digests. But slice §5 says the profile_inventory chmod paths "must not touch A", and the A path does. Disclose this as a residual, or limit the chmod to the A snapshot directory. (Medium)
- experiments/v3-poc/test_q5_driver.py:2093 — `test_a_missing_or_start_collision_refuses` only tests a missing A. The "A already has a `start` skill" refusal (c3_driver.py:172-173) has no test. (Medium)

RECONCILIATION NOTES:
- `completion_claim` null-branch `event_type` is always `None`: it carries the key, not the type of the last `task_complete` event. When a whitespace-only summary falls back to an `assistant.message`, the `success` flag comes from the last `task_complete`, so the claim mixes two sources. Record both as interpretations of the §5 follow-ups.
- `--profile-inventory --profile b` returns a blocked record on `DriverRefusal`, while profile `a` still raises. This asymmetry is new behavior; it is already noted in the slice and should go in the deviation log.
- Preflight and transport probes under `b` do not apply the 15 disables (`pin_profile` is used only in live runs). This is consistent with today's A behavior, but should be disclosed.
- Paired ACs 2 and 4, and the live parts of ACs 3 and 5 (live isolation, refusal and environment-error controls, and freezing before held-out results are opened), are not-run and unverified. No DoD box can be ticked from this increment.
- Review was source-only: no Scout or index evidence was used, so impact and affected-test analysis is unknown, not negative.
