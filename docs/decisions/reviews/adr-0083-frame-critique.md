---
adr: 0083
pass: frame-critique
verdict: pass
reviewer: reviewer
reviewed_at: 2026-12-22T20:38:41Z
prompt_source: review.py frame-critique docs/decisions/adr-0083-commit-bound-verification-evidence.md (round 5; earlier rounds 1-4 needs-changes)
---

Round 5 frame-critique: pass. Core frame holds: a record written at the DONE transition (H-7), bound by a content digest taken at record-review (I-4), report-only; DONE is the one place every slice and bug passes (every probed slice and bug went DONE inside its PR commit). Applied before Accepted: (1) squash merges can bring main's concurrent edits into the landed tree, so the DONE record keeps each reviewed path's blob at merge-base(origin/main, HEAD) and `stamps` reports `main changed concurrently: <path>` instead of blaming the slice (a probe of 37 PR merges found no such case in jig's history; fix applied anyway); (2) per-file hashes are git blob ids from `git hash-object` so eol/clean filters don't read as changes; (3) the prompt builder prints `not in list:` for branch-changed paths missing from the deliverable list, the remedy tried first for under-listing. ADR-0070 references updated to its per-gate off/enforce modes (owner dropped observe 2026-12-22). Earlier rounds: r1-r4 needs-changes (digest at record-review; land-time freshness; deliverables map; `unlisted`; land claims narrowed to `land.py stamps`).
