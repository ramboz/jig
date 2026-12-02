---
slice: 125-01 -- trusted-h02-replay
pass: arch
verdict: pass
reviewer: claude-opus-5.5 (independent read-only subagent, round 7)
reviewed_at: 2026-12-02T21:09:11Z
prompt_source: review.py arch-review docs/specs/125-v3-poc/spec.md 125-01 ... --richer-skill arch-review + pre-dispatch focus (diff bd329b67..508602fd)
substrate: non-interactive
---

VERDICT: pass

REASONING:
Round 7. All four focus checks hold at HEAD 508602fd. (a) Under `--trial`, the 400 threshold only sets a flag: `over` is false when `hard_cap` is None, so request 401+ is still forwarded. It sets `ceiling_exceeded` and adds an informational intervention. Nothing is refused, killed or re-graded (c3_proxy.py:452-459; c3_driver.py:58, 588-591, 804-805). (b) The `--smoke` hard cap of 5 still refuses the request and SIGKILLs the process group through `on_violation` (c3_proxy.py:460-469; c3_driver.py:488-496). A run it ends gets `truncated_by`, `run_validity: "truncated: operator smoke cap"` and a `[TRUNCATED…] (not a clean success)` label (c3_driver.py:585-587, 613, 811-812). (c) `forwarded_model_requests` is always counted; refused over-cap attempts go into a separate `model_request_attempts` count (c3_proxy.py:454-456, 522). (d) The README (Round 6, option B) and the receipt's `provenance` field both say the trial change came from the coordinating agent removing an unapproved limit, not from a new human approval. The rest of the boundary is unchanged from round 6, which it passed. The real credential stays in proxy memory, and the candidate only ever sees dummy PAT and session tokens. Egress is CONNECT-only on port 443 to allowlisted hosts, with the upstream pinned to the CONNECT host. Every model POST goes through the auto/outside-set refusal. The CA key is outside every profile grant. Grading runs only after the process group is gone. The `env -i` / temp COPILOT_HOME / plugin-dir-only snapshot / `--disable-builtin-mcps` isolation is unchanged.

Findings carried from round 6:
- ceiling-unapproved-trial-limit: resolved by option B (flag-only for trial).
- ceiling-run-unmarked: resolved.
- forwarded-count-unmetered-when-uncapped: resolved.
- setsid-survivor-residual, per-chunk-scrub, smoke-single-attempt, dual-profile-builders and worker-drop-one-unautomated: still open as non-blocking nits.

round: 7 · open: setsid-survivor-residual (c3_driver.py), per-chunk-scrub (c3_proxy.py), smoke-single-attempt (c3_driver.py), dual-profile-builders (seatbelt.py, lib/cdp.mjs), worker-drop-one-unautomated (isolation_minimality.py), stale-blocked-by (slice-01-trusted-h02-replay.md), unconditional-provenance (c3_driver.py), dead-ceiling-constant (c3_driver.py) · searched: diff bd329b67..508602fd, c3_proxy.py:405-530, c3_driver.py:476-613, 795-815, test_q5_driver.py:960-1052, evidence/c3 diffs, tasks.md, reviews/slice-01-arch.md

SPECIFIC ISSUES:
- [nit][spec] docs/specs/125-v3-poc/slice-01-trusted-h02-replay.md:8,13 (stale-blocked-by): `blocked_by` and the **Blocked:** line still say the slice is waiting for the owner to decide the round-6 escalation. It was settled as option B. Update both lines, and add a one-line note under the tasks.md O1/O2 record (around :132-189) that the trial threshold is flag-only, with the same provenance wording. Without that, the slice reads as blocked and the trial's owner record doesn't mention the flag-only threshold.
- [nit][impl] experiments/v3-poc/c3_driver.py:507-508 (unconditional-provenance): the "trial flag-only: set by the coordinating agent…" provenance string is written into every receipt, including smoke and dry-run, where `kind` is the hard cap or "none" (see dry-run.json). Write it only when `flag_over` is set.
- [nit][impl] experiments/v3-poc/c3_driver.py:59 (dead-ceiling-constant): `MODEL_REQUEST_CEILING` no longer has any caller in the code. It is a second copy of the numbers that can drift from `MODEL_REQUEST_LIMITS`, so remove it.
- [nit][impl] experiments/v3-poc/c3_driver.py:314-327 (setsid-survivor-residual): carried. Disclosed, and fails safe.
- [nit][impl] experiments/v3-poc/c3_proxy.py:495-505 (per-chunk-scrub): carried and disclosed. Response headers are also not scrubbed, but no known path echoes a token in a header.
- [nit][spec] experiments/v3-poc/c3_driver.py:~795 (smoke-single-attempt): carried. The owner record allows one smoke, so a second smoke needs a person to decide.
- [nit][impl] seatbelt.py / lib/cdp.mjs (dual-profile-builders), isolation_minimality.py (worker-drop-one-unautomated): carried.
- [strength][impl] experiments/v3-poc/c3_proxy.py:452-469: a separate attempts counter and forwarded counter under one lock. The hard cap and the flag are independent settings, so the trial path cannot end a run, and the smoke cap refuses the request before any call goes upstream.
- [strength][impl] experiments/v3-poc/c3_driver.py:585-591, 610-613, 811-812: the run states are kept apart. "Invalid" (model identity), "truncated" (smoke cap) and "flagged" (informational) are separate markers, and the invalid label now matches on the `invalid` prefix, so a truncated run is never mislabelled. Tests cover both outcomes: a trial over the threshold is neither invalid nor truncated (test_q5_driver.py:1045-1052), and a smoke that hits the cap is killed and labelled truncated (:997-1037).

RECONCILIATION NOTES:
Resolved this round: ceiling-unapproved-trial-limit (option B, settled by the coordinating agent as restoring the owner's existing O1/O2 policy, not a new approval; the README and receipt say so), ceiling-run-unmarked, and forwarded-count-unmetered-when-uncapped. New nits for the deviation log: stale-blocked-by (update the slice frontmatter and tasks.md before dispatching the smoke), unconditional-provenance and dead-ceiling-constant. Carried and disclosed: setsid-survivor-residual, per-chunk-scrub, smoke-single-attempt, dual-profile-builders and worker-drop-one-unautomated. Proportionate, disclosed POC limits: deprecated sandbox-exec, the soft 1500-credit cap (the trial request count is now observed but not capped), the candidate-writable usage.json and the SecurityServer mach permit. I don't see an architecture reason to hold back the 30-credit `--smoke` followed by the single `--trial`.
