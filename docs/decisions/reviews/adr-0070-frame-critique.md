---
adr: 0070
pass: frame-critique
verdict: pass
reviewer: reviewer
reviewed_at: 2026-12-22T22:26:55Z
prompt_source: review.py frame-critique docs/decisions/adr-0070-gate-modes-off-observe-enforce.md (round 8; pre-accept fixes applied after the pass)
---

Round 8 frame-critique passed. ADR-0070 decides per-gate `off | enforce` for jig's CLI gates, resolved env var > `scaffold.json` `gates.<name>.mode` > default; existing gates keep today's defaults, new gates ship `off` and jig tries them at `enforce` in its own config. `observe` was considered and deferred by the owner (2026-12-22; refinement-todo). jig's trial evidence decides jig's config; moving a shipped default needs a transfer argument against the named jig biases and stays the owner's call. Pre-accept fixes from the passing verdict: spec 118's host-caused red run added to §5's bias list (a window heavy with `open` lines may describe the host); the two hook gates (spec-gate, secret-scan) stay env-var-only and read no config, so ADR-0011 and ADR-0013 stand and "Amends no ADR" holds; the Context drift claim corrected against the code; dependencies gain adr-0013. Residual, accepted: the ADR builds no adopter-evidence channel, so a new gate may stay `off` for adopters indefinitely.
