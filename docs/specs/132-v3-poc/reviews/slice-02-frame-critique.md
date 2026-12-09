---
slice: 132-02 — Feature path on v3
pass: frame-critique
verdict: needs-changes
reviewer: opus-5.5-subagent
reviewed_at: 2026-12-09T16:39:36Z
prompt_source: review.py frame-critique (fresh read-only jig:reviewer)
---

Round 1 (needs-changes). Load-bearing assumption: bug-path `jig teeth` ("red on base by assertion", import-error red rejected) carries over to feature slices. A new feature's test usually fails on base by ImportError/AttributeError because the code is missing, so honest feature work cannot get a Jig-Teeth trailer; AC4/E1 fail by design and the stop hook pushes toward skipping or faking tests. Secondary: after a squash merge the reviewed SHA is not in main's history, so re-checking earlier `done` slices fails the next PR; AC4 must scope `done` checks.
