---
adr: 0071
pass: frame-critique
verdict: pass
reviewer: reviewer
reviewed_at: 2026-12-22T19:23:20Z
prompt_source: review.py frame-critique docs/decisions/adr-0071-reviewer-recall-eval.md (round 5; earlier rounds 1-4 needs-changes)
---

Round 5 frame-critique: pass. Riskiest assumption (a `high` `detectable` call is a case today's prompts catch stably enough to diff) is named, measured by 126-02 AC10 before 126-03, and bounded by the "Noise swamps signal" kill criterion; the owner accepted 126-01's count as the build condition. Applied before Accepted: the "Too few cases" kill criterion now says the gate counts calls, not catches, and 126-02's DoR adds a 3–5 case hand-replay pilot (stop below 3 caught); new unverified assumption "Old controls are clean" (rubric drift, replay artifact, latent defect), read per case only. Earlier rounds: r1–r4 needs-changes (purpose recast to case-by-case regression replay; earlier review rounds as a second source; noise run; `detectable` judged on the replay's own inputs; `.claude/` stripped).
