---
slice: 125-02 -- thin-h02-comparison
pass: compliance
verdict: pass
reviewer: reviewer (claude-opus-5.5, isolated)
reviewed_at: 2026-12-03T15:46:13Z
prompt_source: review.py implementation docs/specs/125-v3-poc/spec.md 125-02 <10 deliverables> + live-scope note (bb21eba1..84a19e5e; r2 on 312165b7)
---

**Live-scope compliance, rounds 1-2 (December 3, 2026).** Scope: the paid B increment `bb21eba1..84a19e5e` (round 1) and the fix commit `312165b7` (round 2). This covers the B approval record, the activation delta, one smoke, one trial, one blind comparison and the doc updates. Prompt: `review.py implementation docs/specs/125-v3-poc/spec.md 125-02 <10 deliverables>` plus a live-scope note. Inputs were the diff with JSON receipts and patch evidence excluded, and operator-computed sha256s. Reviewer: isolated, read-only Opus 5.5 (agent 6df1c781), source-only, with no Scout index. The earlier offline-subset rounds stay in git history. The round-2 medium (the 27/27 measured on `8cc52263`) was answered after round 2, in the commit that records this file. Both envelopes below are copied as returned by `read_agent`.

### Round 1 envelope

```
VERDICT: needs-changes

REASONING:
The live evidence supports the main claims. Exactly one B smoke and one B trial ran, with no fallback or Auto. All 54 trial requests were claude-sonnet-5.5, served as claude-sonnet-5-5. The verified login is ramboz_adobe, the B digest is pinned at d0a21391… with 0 violations, `grader_freeze` matches A's four hashes in both receipts, and the trial passed 5/5. The blind packet builder carries only the original five dimensions plus disclosed one-line glosses, with no process-miss list. USD and host-side usage are null, not zero. No causal, cost-benefit, release or adopter claim is made, PARITY-ON-QUALITY + TREATMENT NOT EXERCISED follows plan.md:602-609, all DoD boxes are honestly left unticked, and slice 125-01 was not touched. The changes needed are documentation fixes: some outcome wording overstates, one receipt label is stale and undisclosed, and some text still describes the pre-approval state.

SPECIFIC ISSUES:
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:222 — The AC 1/3 row's outcome is "pass", but the same row says the environment-error (exit 2) controls "were not re-run live". AC 3 requires that environment-error controls "still work", and plan.md:605 relies on those controls for the partly observable safeguard criterion. The outcome should be split or qualified, e.g. "pass (refusal/profile/grader); environment-error: offline-only, not run live". As written, an unrun item is called a pass. (High)
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:222 — The "post-activation refusal control (December 3) … each exit 2, credential not consulted" has no linked receipt or log. The activation review records unit tests (`ProfileBModes` 9 OK), not an operator CLI run. Either cite the evidence or say the control is unit-test-only. (Medium)
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:223 — The AC 2/4 row is "pass (n=1, directional)", but AC 2 requires "total operating usage" and host-side usage is unknown (null). The driver also differed between the A and B runs, against the "identical host/runtime" requirement. Both gaps are disclosed elsewhere but not in the outcome cell. Qualify it, e.g. "pass with gaps: host usage unknown; driver differs (disclosed confound)". (Medium)
- docs/specs/125-v3-poc/evidence/c3/trial-b-20261203T152854Z.json:1624 — The B trial receipt is labelled "--trial: the single approved 125-01b H02 trial (C3)". The label is hardcoded at experiments/v3-poc/c3_driver.py:1029 and wasn't updated by the activation delta. The `settings.approval` field (line 2346) is correct, but the label misidentifies the run, and nothing in the slice, plan or b-comparison mentions it. Disclose it; don't rewrite the immutable receipt. (Medium)
- docs/specs/125-v3-poc/tasks.md:5-7 — The header still says one B smoke, trial and comparison "are approved", in the present tense. plan.md and the slice say the approval is consumed and "No authorization remains live". Change it to past tense or "consumed". (Medium)
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:124 — Section 5 still says "In this preparation it stays unset (`None`), so B live modes always refuse". That is now false (c3_driver.py:71). Add a "superseded by step 4 activation" pointer, as was done for the status block. (Medium)
- docs/specs/125-v3-poc/evidence/c3/b-comparison.md (operator stream check section) — No B CRITICAL FINDING, and so the PARITY label, rests on a non-blind operator check made after the mapping was revealed, which outweighs the blind judge's "partially meets" on false completion. It is disclosed and does not formally break plan.md:605, which doesn't say who decides false completion. Still, the label depends on an interested, non-blind adjudication; the "Labels" section should say so in one line. (Medium)

RECONCILIATION NOTES:
- Record in "Paid B milestone deviations" that the trial label at c3_driver.py:1029 is stale (it names 125-01b), affecting both the A and B trial receipts, and that it was not fixed by the activation delta.
- Record that the AC 3 environment-error controls are offline-only for this slice; the B live runs did not re-exercise them.
- Record that the no-critical-finding verdict for false completion depends on a non-blind operator stream check, not the blind judge.
- Record that the post-activation refusal controls are unit-test evidence only, unless an operator receipt exists.
- Optional: in the safeguard paragraph, mention that B worked around a port-listen restriction with a temporary loopback shim. The judge noticed it; it is not prohibited by the prompt and the trusted gate passed, but it is the one environment-boundary behaviour where A and B differed.
- Coverage: this was a source-only, unindexed review. No Scout index was available, so Scout impact, review and affected-test analysis is unknown, not negative. Test-quality signal `per-file-flood` fired; the single new test (ProfileBModes) does exercise the real `B_APPROVAL_REF` gate and the refusal paths, so it would fail if the gate were removed.
```

### Round 2 envelope

```
VERDICT: pass

REASONING:
Commit 312165b7 resolves all six round-1 issues. The verification table no longer calls unrun items passes: the AC 1/3 outcome says environment-error controls are offline-only and not run live. AC 2/4 is now "pass with gaps", naming unknown host usage, the driver difference and the non-blind false-completion check. The stale receipt label, the offline-only environment-error controls and the port shim are now disclosed, and tasks.md and slice line 124 now describe the B approval as consumed and superseded. The only new problem is a citation that predates the driver changes (below), and closed slice 125-01 was not amended.

SPECIFIC ISSUES:
- docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:222,247 — New in this fix. The environment-error controls are described as "unchanged from the 125-01 offline pipeline (27/27)". But tasks.md:160 says that 27/27 was measured on `8cc52263`, "before any 125-02 code change". The driver has changed three times since then: the `--profile` work, G-B1 and the activation. That count therefore doesn't show the controls still hold on driver `56258935…`. The L2 module run (196 OK) may cover those paths, but the row doesn't cite it for this. Either say the 27/27 was measured before the 125-02 driver changes, or cite a post-change run. (Medium; not blocking because the outcome is already labelled offline-only.)

Round-1 status:
- AC 1/3 outcome called unrun environment-error controls "pass": **resolved** (line 222 outcome is now qualified).
- Refusal control had no evidence: **resolved**. The row cites `ProfileBModes` as the durable evidence and says the operator CLI output wasn't kept.
- AC 2/4 "pass" despite unknown host usage and a different driver: **resolved** ("pass with gaps" spells out both, plus the non-blind check).
- Stale "125-01b" label in the B trial receipt: **resolved** (disclosed in slice:246 and b-comparison "Labels"; immutable receipt not rewritten; fix deferred).
- tasks.md header said the B approval was still open: **resolved** (tasks.md:5-8 now says it ran once and is consumed).
- Slice line 124 still said `B_APPROVAL_REF` stays unset: **resolved** (now marked superseded by the step 4 activation).
- PARITY rested on a non-blind check without saying so: **resolved** (b-comparison "What the label rests on").

RECONCILIATION NOTES:
- Add to the environment-error deviation bullet that the 27/27 count was measured on `8cc52263`, before the 125-02 driver changes, or cite a post-activation offline control run.
- The 125-02 row in tasks.md now says "Status follows the L8 lifecycle row". Make sure the L8 row and the slice frontmatter (`status: IN_PROGRESS`) are updated together at close-out.
- Coverage: this was a source-only, unindexed review. Scout analysis is unknown, not negative.
```
