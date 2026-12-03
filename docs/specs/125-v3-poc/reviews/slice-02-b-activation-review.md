# 125-02 B activation delta review (L3)

- Reviewed commit: `c64b70b5` (driver sha256 `56258935a0b4751b60e7bf284c9519c8fedf1a905f5f44555a980a317ba79fa7`)
- Reviewer: isolated Opus 5.5 code-review subagent, read-only, no implementation conversation; ran `ProfileBModes` (9 OK)
- Host-side reviewer usage: unknown (null)

## Verdict: PASS

Blocking findings: none.

Non-blocking notes (envelope, verbatim substance):
1. Gate (`c3_driver.py:966`): profile b passes only when `B_EXPECTED_DIGEST` is set and `--i-have-owner-approval` exactly equals `"tasks.md#b-approval-record-for-125-02"`; A's ref (`tasks.md#o1o2-record-for-125-01b`, also 125-01b's), empty, or missing still refuse with exit 2 before `preflight_only` and before `GhAuthToken`. A's `APPROVAL_REF`, `APPROVED`/`SMOKE`, `B_EXPECTED_DIGEST` (`d0a21391…`) and the profile-A path are unchanged.
2. Anchor resolves: `tasks.md:115` `### B approval record for 125-02`; the L2-row driver sha256 matches the committed file.
3. Settings match: smoke = `SMOKE` over `APPROVED` (30 credits, 1 continue, 300 s, claude-sonnet-5.5, high); trial = `APPROVED` (1500 credits, 3600 s, 10 continues); 400-request trial threshold is flag-only (`MODEL_REQUEST_LIMITS["trial"]`, line 59). Profile b uses the same cfg path; only `rec["settings"]["approval"]` differs.
4. Smoke 5-request cap is enforced: `MODEL_REQUEST_LIMITS["smoke"]["hard_cap"]=5` → `max_model_requests` (line 1020) → `c3_proxy.py:624-638` returns 403 for request 6+ without forwarding. 30 credits is a soft CLI limit, as documented.
5. The pass-path test uses a fake digest (`"1"*64`) and stops at a mocked blocked preflight (exit 3); it proves the gate admits the real B ref but does not exercise the real digest.
