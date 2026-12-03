---
slice: 125-02 -- thin-h02-comparison
pass: craft
verdict: pass
reviewer: reviewer (claude-opus-5.5, isolated)
reviewed_at: 2026-12-03T04:28:20Z
prompt_source: review.py pr-review docs/specs/125-v3-poc/spec.md 125-02 <10 deliverables> --richer-skill none + offline-subset scope note (round 1 at 9e5a4ea5; run concurrently with arch)
substrate: non-interactive
---

VERDICT: pass

REASONING:
This review covers only the offline preparation subset (`8cc52263..9e5a4ea5`). Live ACs 2 and 4, and the live parts of ACs 3 and 5, were not run and are unverified, not passed. Within the subset I found no blockers. The B build is fail-closed: it checks the A digest before and after, refuses a `start` collision, requires the version string exactly once, refuses a mismatch with the pinned B digest, and cleans up its scratch directory on every path. The live-mode B gate refuses before any credential or preflight work, and profile A's behaviour is checked by its own call-shape and gating tests. The tests are meaningful: each would fail if the feature it covers were removed. They spy on or forbid `snapshot_plugin`, check A's file modes and digest, and use AssertionError side-effects so a refusal cannot be bypassed silently.

SPECIFIC ISSUES:
- [nit][impl] experiments/v3-poc/c3_driver.py:1064 — `plugin_snapshot_sha256: snap.get("sha256") or snap.get("digest")` is always null because snapshot dicts use the key `tree_digest`. The committed `profile-inventory-b.json:174` therefore records `null` (the bug already existed and shows in `profile-inventory.json:69`). In B the digest survives under `profile.b_digest`, but this top-level field is dead.
- [nit][impl] experiments/v3-poc/c3_driver.py:189-191 — when the B destination already exists, only its content digest is checked, not that it is still read-only. Also, a non-directory at `dest` would raise a raw OSError instead of `DriverRefusal`.
- [nit][impl] experiments/v3-poc/c3_driver.py:543 — the `profile` parameter is later rebound to the sandbox profile text (`use_b` captures it first). A distinct name such as `plugin_profile` would avoid the shadowing hazard the comment has to warn about.
- [nit][impl] experiments/v3-poc/c3_driver.py:974 vs 1106 — `real_run` derives `a_cache` with `getattr(...) and Path(...)` (which can be None, with the default applied later in `_snapshot`), while `main` applies `A_CACHE_DEFAULT` directly. The two paths should share one helper.
- [nit][impl] experiments/v3-poc/test_q5_driver.py:2093 — `test_a_missing_or_start_collision_refuses` only tests the missing-A case; the collision case is in the next test. Rename it.
- [strength][impl] experiments/v3-poc/c3_driver.py:149-209 — the B build works in a scratch directory under `cache_root`, moves the result into place, verifies A before and after, and cleans up in a `finally`. Tests cover the "nothing left behind" guarantee for each refusal path.
- [strength][impl] experiments/v3-poc/c3_driver.py:965-970 — the live B gate needs both a pinned digest and a B-specific approval reference. Tests confirm the A reference does not carry over and that each half alone is refused.
- [strength][impl] experiments/v3-poc/test_q5_driver.py:2213-2237 — the preservation test asserts profile A's exact positional call shape and empty kwargs, so a regression in A would fail loudly.
- [strength][impl] experiments/v3-poc/c3_driver.py:310-340 — the completion-claim fixes keep the `success` flag when the summary is blank and skip trailing empty assistant messages. The text is sanitized and a hash of the raw text is kept, and each edge case has a test.

RECONCILIATION NOTES:
- Not run and unverified in this increment: live ACs 2 and 4, and the live parts of ACs 3 and 5. B live modes stay refused while `B_APPROVAL_REF` is None.
- Already-existing bug carried into the new B receipt: `plugin_snapshot_sha256` is null in both inventory receipts because of the key mismatch with `tree_digest`. Log it as a known gap and fix it before any live B receipt is relied on.
- Polish to log: the `profile` parameter shadowing in `run_trial`, the duplicated `a_cache` default logic, the misnamed test, and the missing read-only check on an existing B destination.
