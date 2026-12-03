---
slice: 125-02 -- thin-h02-comparison
pass: compliance
verdict: pass
reviewer: reviewer (claude-opus-5.5, isolated)
reviewed_at: 2026-12-03T04:25:51Z
prompt_source: review.py implementation docs/specs/125-v3-poc/spec.md 125-02 <10 deliverables> + offline-subset scope note (round 2, final-review rotation; round 1 needs-changes in commit 9e5a4ea5)
---

VERDICT: pass

REASONING:
For the offline subset (diff 8cc52263..654d84e0 plus the round-2 working-tree responses), the code still matches slice §4–§6. `build_profile_b` checks A's digest before and after the build, works in a scratch dir, makes a single exact replace of the plugin.json version string, refuses a `start` collision or a missing allowed skill, and checks the result against the pinned `B_EXPECTED_DIGEST` (c3_driver.py:70). B `--smoke`/`--trial` refuse before any credential lookup because `B_APPROVAL_REF` is None (c3_driver.py:967). All seven round-1 findings are now resolved. Paired ACs 2 and 4, and the live parts of ACs 3 and 5, were not run and are unverified, not passed. The verification table says so honestly (slice:215-216), and no DoD box is ticked.

Round-1 findings, status:
- tasks.md:123 stale READY_FOR_IMPLEMENTATION / "not built" — resolved. The row now says IN_PROGRESS for offline preparation, with B built and pinned, and the C4 paired run unbuilt and not run.
- tasks.md:103 stale status — resolved. It now reads "passed spec review round 3, then entered IN_PROGRESS". The "next READY_FOR_IMPLEMENTATION" in the post-trial history line is an accurate historical record.
- B digest missing from tasks.md — resolved. P10 and the 125-02 board row both carry `d0a21391…`, which matches plan.md:569/583.
- Freeze row marked not-run — resolved. Slice:216 now reads "offline-only", links the plan.md freeze evidence, and keeps "freeze before held-out results" open.
- c3_driver.py:1064 `plugin_snapshot_sha256` is always null — resolved by disclosure (slice:232), with the digest carried in `profile.b_digest`. The code is unchanged, which keeps A's receipts byte-stable.
- c3_driver.py:1093-1094 profile-a chmod of the whole cache root — resolved by disclosure as a residual against §5 (slice:233).
- Missing `start`-collision test — resolved. test_q5_driver.py:2097 patches `A_PROFILE_DIGEST` so the collision is the only possible refusal, then asserts the `profile-b` probe, "`start`" in the detail, and that nothing is left behind. The test would fail if the guard at c3_driver.py:172-173 were deleted, so it is not vacuous.

SPECIFIC ISSUES:
- experiments/v3-poc/c3_driver.py:968-969 — The B refusal message says the run needs "a pinned B digest and a B approval reference (neither is set)". `B_EXPECTED_DIGEST` is now pinned (line 70), so "neither is set" is stale. The refusal itself is still correct. Reword it, for example to "B approval reference not set". (Low, does not block)
- experiments/v3-poc/test_q5_driver.py:2093 — The test name `test_a_missing_or_start_collision_refuses` still mentions a collision, but the test only covers a missing A. The collision case is now covered by the next test. Rename it for accuracy. (Low; the per-file-flood signal fired on this file, and this is the only quality note it raises here)

RECONCILIATION NOTES:
- Record these in the deviation log:
  - The null-branch `completion_claim.event_type` holds the key, not the type of the last `task_complete` event.
  - When a whitespace-only summary falls back to `assistant.message`, the claim mixes two sources: the `success` flag still comes from the last `task_complete`.
  - Preflight and transport probes under `--profile b` do not apply the 15 skill disables (`pin_profile` is applied only in live runs). This matches A's current behavior.
- The asymmetry where `--profile-inventory --profile b` returns a blocked record but profile `a` raises is already listed under "Offline preparation observed". Carry it into the formal deviation log.
- No DoD box can be ticked from this increment:
  - AC 2 and AC 4 are not run.
  - The live parts of AC 3 (isolation and refusal/environment-error controls) are not run.
  - The live part of AC 5 (freezing before held-out results are opened) is not run.
- This review was source-only (UNINDEXED). No Scout or index evidence was used, so impact and affected-test analysis is unknown, not negative. I did not run the tests; the "298 tests OK" and "35 OK" counts come from tasks.md P8 and are not re-verified here.
