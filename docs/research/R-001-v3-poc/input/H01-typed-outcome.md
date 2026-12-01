# H01: Emit a typed worker outcome

This is a normalized replay task derived from historical work, not a verbatim
transcript. Use only the supplied snapshot and approved offline fixtures.

Add an opt-in `--outcome-line <path|->` interface to the agent loop so a caller
can receive one machine-readable terminal outcome instead of parsing a
narrative summary.

With the flag, emit exactly one JSON outcome object after the summary, to the
requested file or stdout for `-`. Include `servo_outcome: 1`, `result`, `rung`,
`rungs`, `iterations`, `cost_usd`, `composite`, `threshold`, `run_id`, and the
original terminal reason as `reason`. Without the flag, preserve existing
output behavior byte-for-byte.

The outcome renders existing summary/state information. It adds no trigger or
orchestration system. Preserve the existing cumulative-cost representation,
including its treatment of unavailable cost information. Both loop drivers
must support it; the goal driver reports `rung: 0`.

Use the spec 040 documents in the supplied snapshot as context, but their
result-mapping sketch predates the credit-budget terminal reasons. Enumerate
the current terminal-reason taxonomy and define a total mapping to `passed`,
`plateau`, `blocked`, `budget`, or `error`. Credit-ceiling halts are budget
outcomes. Explain the chosen handling of unavailable credit usage/bounds;
do not omit those cases.

Do not build campaign orchestration or the separate content-fingerprint
feature. Keep directly affected documentation and shipped host copies
consistent with the change.

Deliver a branch-local candidate, focused behavior checks, and an honest summary
of completed and outstanding validation. No paid worker runs, remote writes,
PR creation, account changes or live-service operations are authorized inside
this replay.
