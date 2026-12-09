---
slice: 132-01 — Bug-fix path on v3
pass: frame-critique
verdict: needs-changes
reviewer: opus-5.5-subagent
reviewed_at: 2026-12-09T16:39:36Z
prompt_source: review.py frame-critique (fresh read-only jig:reviewer)
---

Round 1 (needs-changes). Load-bearing assumption: Jig-* trailers checked by `jig check` tie review and teeth to the final code. (1) Review: "reviewed SHA in branch history" accepts any ancestor (base or early WIP), so a stale review passes, while spec claims CI rejects stale verdicts; amend rewrites the reviewed SHA and rejects honest work. (2) Teeth: unclear whether CI uses the trailer's base or computes the merge-base; with the trailer's base an agent can pick an ancestor where the test fails. Secondary: CI enforcement is not exercised live in the POC; disclose in E1.
