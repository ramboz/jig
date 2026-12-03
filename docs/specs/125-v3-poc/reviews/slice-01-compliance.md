---
slice: 125-01 -- trusted-h02-replay
pass: compliance
verdict: pass
reviewer: claude-opus-5.5 (independent read-only subagent, post-trial rounds 1-3; earlier rounds preserved below)
reviewed_at: 2026-12-03T00:59:46Z
prompt_source: coordinator focused compliance prompts (review.py implementation rules paraphrased, not verbatim) + 125-01b post-trial scope note, fefa8a35..be1d19a2
---

Post-trial rounds (December 3, 2026), after the single real C3 trial (valid, deterministic grade PASS 5/5). Each was run by an independent read-only Opus reviewer, using coordinator focused prompts. **Disclosure:** the standard `review.py implementation` text was not included verbatim. The prompts carried its no-prior-context, read-only and verdict-format rules, plus a 125-01b scope note.
- **Round 1, `fefa8a35` + `4d8c4a55`: needs-changes, documentation only.** AC1–AC3 met; AC4 met apart from the disclosed gaps. Findings, all fixed in `34f36978`:
  - stale "No trial has run" wording;
  - stale Q5 row;
  - wrong wording on why the normalized `ai_credits`/`premium_requests` are null (the normalizer doesn't map `totalNanoAiu`/`totalPremiumRequestCost`);
  - AC5 commands were only in the README;
  - plan.md "C3–C6 unbuilt";
  - the README didn't describe `completion_claim_source`.
- **Round 2, `34f36978`: needs-changes.** The round-1 items were verified fixed. One blocker: the tasks.md 125-01b Ordered-work row still said "Blocked … No trial". Nits: stale C3 status line, stale allowlist line, stale README endpoint lines, the slice Invocation pointer, and the smoke-finding driver SHA. All were fixed in `be1d19a2`.
- **Round 3, `be1d19a2`: pass.** All six round-2 findings were verified fixed, with no new contradiction against item 11, the slice header/verification table or the receipts. AC status unchanged: AC1–AC5 have evidence, and the gaps are disclosed (empty receipt `completion_claim`, fixed offline in `4d8c4a55`; `ws/repro.mjs` not retained; null normalized credits and per-agent usage; hash checkable only against the uncommitted `.cache` stream). The slice is not DONE because the DoR boxes are unchecked. Its nits were fixed in `76e7bf3e`: the 125-01b row's check and next-action columns, a superseded note on slice item 5, the transport-finding allowlist note, and the plan.md overview line.

Earlier partial-125-01b round (before the trial), kept as written:

Round 3, delta only: commit 1642e296. Partial 125-01b; C3 and Q8 have not run. Round 2 (full increment, `986b3db1`) passed; see git history for its body.

VERDICT: pass. The `LOGIN_RE.fullmatch` check runs before preflight, `GhAuthToken` and any upstream call, and refuses with exit 2 without echoing the login or a token. The guard-removed variant makes the test fail, so the test isn't vacuous. The grader-exit and "approved model not among requests" tests would also fail without their logic, and the docs match the code. Offline: Modes + ModelPolicyTests + Proxy, 32 tests OK.

Nit: the tests always pass the joined form `--expected-login=X`.
Out of scope: the coordinator's uncommitted doc edits, which reconciliation covers.
