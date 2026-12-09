---
slice: 132-02 — Feature path on v3
pass: frame-critique
verdict: needs-changes
reviewer: opus-5.5-subagent
reviewed_at: 2026-12-09T16:41:33Z
prompt_source: review.py frame-critique (fresh read-only jig:reviewer), round 2
---

Round 2 (needs-changes). Feature teeth and done-scope fixes accepted. New issue from tree binding: in a multi-slice PR, slice 1's review goes stale when slice 2 changes code, and no rule ties a review to slices; also excluding all of docs/specs/** lets ACs change after review. Fixes applied: one checked review per PR bound to HEAD with a covers: list; only status: lines excluded; seeded two-slice test.
