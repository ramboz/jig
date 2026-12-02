---
slice: 125-01 -- trusted-h02-replay
pass: reconciliation
verdict: needs-changes
reviewer: claude-opus-5.5 (independent read-only subagent)
reviewed_at: 2026-12-02T22:15:54Z
prompt_source: review.py reconciliation (+ partial 125-01b scope)
---

Reconciliation round 1. Partial 125-01b; C3 has not run.

VERDICT: needs-changes, on doc accuracy only.
- Deviation item 6 mislabelled the arch round 8 open list and overclaimed that everything was disclosed in the README and tasks.md STILL OPEN; candidate-writable usage counters are disclosed only in code comments and receipts.
- `LOGIN_RE` (`1642e296`) post-dated the round-2 verdicts and was unreviewed.
- "No receipt is written" applies only to identity blocks; a preflight block still writes `<kind>-blocked-<utc>.json`.
- Item 4 and the smoke-finding caveat implied `approved_model_not_among_requests` was new. It already existed; the actual change is that zero requests no longer set `fallback_or_auto_observed`, and `run_validity` gets a distinct reason.
- smoke-finding.md attributed the TLS retries to the stream; they are in the proxy log.
- The sweep omitted the status board, the smoke-finding caveat, the regenerated evidence JSON, the review records, and the primer/refinement-todo/ADR index/memory no-ops.
- tasks.md said "90 OK"; it is now 93.
