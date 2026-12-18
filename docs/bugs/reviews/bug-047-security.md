---
bug: 047
pass: security
verdict: pass
reviewer: reviewer subagent
reviewed_at: 2026-12-09T00:55:58Z
prompt_source: security pass
---

verdict: pass

Initial security pass failed on: empty/non-dict/malformed toolCalls fail-open, one bad entry cancelling the batch, and benign content shadowing file_text. All fixed: unusable toolCalls deny (exit 2) when enforcing, per-entry failure denies, Copilot arg name takes precedence; tests added (109 pass). Residual: batched shape is owner-observed only.
