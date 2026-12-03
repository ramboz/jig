---
slice: 125-02 -- thin-h02-comparison
pass: craft
verdict: pass
reviewer: reviewer (claude-opus-5.5, isolated)
reviewed_at: 2026-12-03T04:49:06Z
prompt_source: review.py pr-review helper prompt (--richer-skill none) + G-B1 delta scope (git diff 390e74f3 2786125d) (/Users/ramboz/.copilot/session-state/a3c2bc07-fbc7-4594-898f-6bc5b104d762/files/delta-craft-prompt.md)
substrate: non-interactive
---

VERDICT: pass

REASONING:
The delta does what G-B1 asks. In the `profile == "b"` branch of `profile_inventory()`, it sets the top-level `plugin_snapshot_sha256` from `snap["tree_digest"]`, which is the same value recorded as `profile.b_digest`. A's line (`snap.get("sha256") or snap.get("digest")`) is unchanged, so A still gets null. The new test is not vacuous: delete line 1067 and B's value becomes None, so the test fails. Its A assertion uses a snapshot that does carry `tree_digest` and still expects null, which pins A's behaviour in place. The docs (tasks.md row G-B1, slice Deviations, plan.md) describe the fix accurately, say no receipt was regenerated, and replace the earlier claim that G-B1 tracked all the nits with "G-B1 covers only that field; the seven nits stay deferred".

SPECIFIC ISSUES:
- [strength][impl] experiments/v3-poc/c3_driver.py:1067 — The fix is one line that overrides the field inside the existing B-only branch. A's construction at :1064 is untouched, which is the safest way to keep A's path and receipts unchanged.
- [strength][impl] experiments/v3-poc/test_q5_driver.py:2262-2279 — The test can fail. It checks B's value against both the literal digest and `profile.b_digest`, and it gives A a snapshot with a `tree_digest` while still asserting null. That would catch a fix that accidentally applied to both profiles.
- [nit][impl] experiments/v3-poc/c3_driver.py:1063-1067 — For B, the field is first set to the null-producing expression and then overwritten. That is fine for A-preservation, but a short inline comment such as "B: verified tree_digest; A deliberately unchanged (G-B1)" would explain the asymmetry where the code is read.
- [nit][impl] docs/specs/125-v3-poc/tasks.md:100 — The G-B1 evidence column gives only the focused test command, not a result (for example, "1 test OK"). The P8 and P11 rows do record results.
- [nit][spec] docs/specs/125-v3-poc/plan.md:582, slice-02-thin-h02-comparison.md:265 — Both files record the driver sha256 `eee3f084…3000`. I could not check it against the committed `c3_driver.py` because I could not hash files or run git with the tools I had. Treat it as unchecked by this review.

RECONCILIATION NOTES:
- This is a source-only review (UNINDEXED); no Scout evidence was used. I could not run `git diff`, `git show` or sha256 checks, so I read the current files directly instead of the `390e74f3..2786125d` diff. This review did not check that the diff touches nothing else, including that the B digest, the `start` SKILL.md bytes, the plugin bytes and `evidence/c3/*` are unchanged. The recorded driver sha256 is also unchecked.
- Nits to log: B's field is set twice without a comment (c3_driver.py:1063-1067), and the G-B1 row in tasks.md records no test result.
- Strengths to log: the one-line, branch-local fix keeps A unchanged byte for byte, and the A test uses a snapshot that carries a `tree_digest`.
- Not run: paired live ACs 2 and 4, and the live parts of ACs 3 and 5. These are not passes. `B_APPROVAL_REF` was not touched in the reviewed code range.
