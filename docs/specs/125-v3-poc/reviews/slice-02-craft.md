---
slice: 125-02 -- thin-h02-comparison
pass: craft
verdict: pass
reviewer: reviewer (claude-opus-5.5, isolated)
reviewed_at: 2026-12-03T15:46:14Z
prompt_source: review.py pr-review --richer-skill none --non-interactive docs/specs/125-v3-poc/spec.md 125-02 <10 deliverables> + live-scope note (bb21eba1..84a19e5e; r2 on 312165b7)
substrate: non-interactive
---

**Live-scope craft, rounds 1-2 (December 3, 2026).** Scope: the paid B increment `bb21eba1..84a19e5e` (round 1) and the fix commit `312165b7` (round 2). Prompt: `review.py pr-review --richer-skill none --non-interactive docs/specs/125-v3-poc/spec.md 125-02 <10 deliverables>` plus a live-scope note. Inputs were the diff with JSON receipts and patch evidence excluded, and operator-computed sha256s. Reviewer: isolated, read-only Opus 5.5 (agent 07b5c430), source-only, with no Scout index. The earlier offline-subset rounds stay in git history. The round-2 nit ("below" → "above" in tasks.md) was answered after round 2, in the commit that records this file. Both envelopes below are copied as returned by `read_agent`.

### Round 1 envelope

```
VERDICT: needs-changes

REASONING:
The driver change is small and correct. The new test can fail: if `B_APPROVAL_REF` went back to `None`, its pass path would return 2 instead of 3. Numbers I cross-checked in b-comparison.md and tasks.md match the receipts:
- B: 54 requests, `totalNanoAiu` 104425360000 (104.42536 credits), 329.1 s, gate exit 0, composite 1.0 with 5/5 checks, 4,367,764 / 33,971 / 4,256,171 / 111,481 tokens, 9,884 reasoning, approval ref `tasks.md#b-approval-record-for-125-02`.
- A: 38 requests, 78.19083 credits, 217.7 s.

However, the doc updates left the main status table in tasks.md saying the opposite of what happened, so tasks.md is internally inconsistent.

SPECIFIC ISSUES:
- [blocker][impl] docs/specs/125-v3-poc/tasks.md:160 — The 125-02 row in the "Ordered work" table still says "IN_PROGRESS for offline preparation only… The C4 paired run is unbuilt and not run; AC 2 and AC 4 are not run… Next: the owner's O1/O2 decision for B; nothing is granted". That contradicts L4–L7 in the same file, the slice status block and plan.md. The table says it should be updated "at each checkpoint", and this checkpoint was skipped.
- [nit][impl] docs/specs/125-v3-poc/tasks.md:5-7 — The header says one B smoke, trial and blind comparison "are approved", in the present tense. All three have run and the approval is used up. It should say they were approved and consumed, and that no further live run is authorized, matching plan.md and the slice.
- [nit][spec] docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:124 — The design text still says `B_APPROVAL_REF` "stays unset (`None`), so B live modes always refuse". It is now set. Either mark this as the preparation-time state or point to the activation record. Line 274 has the same text, but it sits inside a dated history block, so it is acceptable there.
- [nit][impl] experiments/v3-poc/c3_driver.py:1029 — The receipt label is fixed to "--trial: the single approved 125-01b H02 trial (C3)" even for profile b. As a result, trial-b-20261203T152854Z.json labels the B trial as 125-01b's trial. `settings.approval` is correct, but the label misattributes the run. Log it with the deferred nits; it doesn't need fixing now.
- [nit][impl] docs/specs/125-v3-poc/evidence/c3/b-exposure-count.py:1-15 — The script is dense one-liner code with:
  - no docstring or usage line;
  - no input path written down;
  - no expected-output hashes, so b-comparison's A 64 / B 86 counts can't be checked against a committed expected result;
  - `start_invoked` only checks `skill` tool arguments. Other routes are covered only by the literal scan.
  - `v[:80]` assumes `prompt` is a string.
- [nit][impl] docs/specs/125-v3-poc/evidence/c3/b-comparison.md:40-41 — The stream locations start with worktree names (`studious-dollop/…`, `silver-barnacle/…`) rather than paths relative to the repo. Only the sha256s make them reproducible elsewhere.
- [nit][impl] docs/specs/125-v3-poc/evidence/c3/b-blind-packet-build.py:14-21 — It reads files in text mode with the locale's default encoding, and text mode would also rewrite CRLF line endings. The final `EXPECTED` sha256 check catches any drift, so this is safe, but an explicit `encoding="utf-8", newline=""` would make it portable. Also, only the A claim and the prompt have intermediate hash asserts; the patches and README rely on the final digest.
- [nit][impl] docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:226-232 — The Observed rows now say "pass", but every DoD box is still unticked. This is presumably waiting for L8; it should be resolved in reconciliation.
- [strength][impl] experiments/v3-poc/test_q5_driver.py:2195-2208 — The new test checks the real reference passes the gate (exit 3 at a mocked blocked preflight) and that A's ref, 125-01b's ref, an empty ref and a missing ref each exit 2 before the credential source is built. The updated older test patches `B_APPROVAL_REF=None` explicitly, so it keeps testing the digest-only case.
- [strength][impl] experiments/v3-poc/c3_driver.py:968-969 — The refusal text now names the exact required reference and drops the stale "neither is set".
- [strength][impl] docs/specs/125-v3-poc/evidence/c3/b-comparison.md:105-125 — The non-blind operator check is clearly labeled as non-blind. The judge's verbatim "partially meets" is kept and not overruled, and "TREATMENT NOT EXERCISED" is reported separately from the quality label, so the result isn't overclaimed.
- [strength][impl] docs/specs/125-v3-poc/tasks.md:133 — The X/Y mapping was committed to by hash before B ran, which makes the blind assignment checkable.

RECONCILIATION NOTES:
- Fix the stale 125-02 row in the tasks.md "Ordered work" table (the blocker) and the present-tense header in tasks.md during L8.
- Add the profile-b receipt label at c3_driver.py:1029 to the list of deferred nits. It means the committed B receipt carries a 125-01b label.
- b-exposure-count.py has no usage line and no committed expected output. The stream paths in b-comparison.md depend on the worktree. The packet builder relies on the default encoding (the final hash check guards it).
- Slice line 124 still describes `B_APPROVAL_REF` as unset.
- Deviation already logged honestly: the packet is committed as a builder rather than a file, and the coordinator wrote the one-line rubric explanations.
- Review was source-only (UNINDEXED); no Scout impact or affected-test analysis was available, so those are unknown. I didn't re-run the tests or the builder or exposure scripts, and couldn't read the gitignored streams.
```

### Round 2 envelope

```
VERDICT: pass

REASONING:
Commit 312165b7 resolves the round-1 blocker. The 125-02 row in the tasks.md status table now matches L4–L7, the slice and plan.md, and the tasks.md header now says the approval was used once and is consumed. The other changes are accurate: the superseded pointer on slice line 124, the disclosed receipt label, the exposure-script docstring and the stream-path note. The new "pass with gaps" outcome in the slice and the "What the label rests on" bullet in b-comparison.md also make the no-critical-finding conclusion clearer, because they say it rests on the operator's non-blind check. The fix introduced only one new problem, a wording error.

SPECIFIC ISSUES:
- [nit][impl] docs/specs/125-v3-poc/tasks.md:162 — The rewritten 125-02 row says "(L1-L8 below)", but the L1–L8 table, under "Paid B execution milestone", comes before the "Ordered work" table. It should say "above".
- [nit][impl] experiments/v3-poc/c3_driver.py:1029 — This is still open from round 1: the trial label is hardcoded to 125-01b. It is now disclosed in both b-comparison.md and the slice deviations, and deferred; that is acceptable.
- [nit][impl] docs/specs/125-v3-poc/evidence/c3/b-blind-packet-build.py:14-21 — Still open from round 1: files are read with the default encoding. Leaving it is acceptable because the final `EXPECTED` sha256 check catches any drift.
- [nit][impl] docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:228-233 — The DoD boxes are still unticked while the Observed rows say "pass". This is left for L8 and should be resolved in reconciliation.
- [strength][impl] docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:222-223 — The outcome cells now name their gaps: environment-error controls are offline only, host usage is unknown, the driver changed between runs, and the critical-finding call rests on a non-blind check. The CLI refusal checks the operator ran are honestly marked as having no kept receipt.
- [strength][impl] docs/specs/125-v3-poc/slice-02-thin-h02-comparison.md:248 — The port-shim workaround is newly disclosed as the one place where A and B behaved differently at the environment boundary.

RECONCILIATION NOTES:
- Change "below" to "above" in the 125-02 row of the tasks.md status table (line 162).
- Deferred and disclosed: the 125-01b label on the B trial receipt (`c3_driver.py:1029`), and the packet builder's default-encoding reads, which the final hash check guards.
- Tick the DoD boxes, or state why they stay open, in L8.
- I did not re-run the exposure script myself. The A 64 / B 86 counts and the matching stream hashes come from the operator's report, because the streams are gitignored.
- Review was source-only (UNINDEXED); Scout impact and affected-test analyses are unknown.
```
