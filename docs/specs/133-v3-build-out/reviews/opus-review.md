# Fresh review — ADR-0076 and spec 133 (round 1)

Reviewer: fresh read-only subagent (rubber-duck, claude-opus-5.5), given only the
campaign goal, ADR-0075, ADR-0076, spec 133 (spec + slices) and slice 132-06.
Reviewed at commit 77c9ef87.

## Verdict (verbatim headline)

VERDICT: pass-with-fixes

## Findings and disposition

| # | Finding (summary) | Disposition |
|---|---|---|
| B1 | The fallback (skip `NO_SUBJECT` in `--turn` mode when no subagent field exists) removes the main-agent catch that kept `/goal` on track (132-06 "Long loops"), still leaves subagent `UNCOMMITTED` blocks, and buys little because the host let subagents finish anyway. Copilot documents a `subagentStop` event with `agent_id`/`agent_type`. | **Fixed.** Fallback is now "accept the noise, change nothing"; `NO_SUBJECT` is never dropped in turn mode. Slice 02 AC 1 checks `subagentStop` first (listed under Assumptions as unverified web docs). Slice 03 AC 2 closes with no code if nothing is found; AC 4 asserts the main agent still blocks on `NO_SUBJECT`. |
| B2 | The duplicate-number lint can't fail the PR that introduces a collision: CI checks out the PR head, not the merge commit (`jig-check.yml:34`). | **Fixed (option b, after round 2).** Round 1 added a `--pr` base-tip rule; round 2 showed it still misses when the base moves after the last run. Replaced with the repo setting "require branches to be up to date before merging" (slice 08 AC 4 documents it in `jig-check.yml`; slice 10 tells the owner). Tree lint only; cap back to 12 lines. ADR §6 row and Consequences updated. |
| S1 | Feature-side already-done check is bypassed once the branch is updated from the base. | **Recorded as a known hole** in ADR-0076 Consequences. Closing it would block legitimate follow-ups; the bug side is covered by `TEETH_VACUOUS`. |
| S2 | Lowering the shared leg timeout also hits `--pr` in CI. | **Fixed.** Leg timeout stays 300 s; the Stop hook timeout rises to 660 s (JSON only). Slice 04 records whether Copilot accepts 660 s. Citation corrected to `teeth.py:68-69`. |
| S3 | The deny-reason probe tests only exit 2, which Copilot documents as ignoring stdout. | **Fixed.** Slice 02 AC 2 also probes a Copilot-only exit-0 deny-JSON variant; slice 03 AC 5 adopts it if it works. |
| S4 | Skill counts disagree (thirteen / ten). | **Fixed.** "Eleven (five delegated, six dropped)" everywhere. |
| S5 | "Showed no measured value" overclaims; the POC never exercised the dropped guards. | **Fixed.** Reworded to "not exercised; dropped on design argument and owner acceptance" in the summary and Assumptions. |
| S6 | The spec-workflow "carry" hides the loss of `DEFERRED`/`IN_PROGRESS` (`spec.py:10`). | **Fixed.** Added to Consequences; `adopt`'s map-by-hand step decides. |
| N1 | Citation drift `spec.py:30-33`, `hook.py:207-224`. | Fixed (`31-34`, `209-224`). |
| N2 | "About 60 kernel lines" vs slice caps. | Fixed: about 70 (caps sum to 68 after round 2). |
| N3 | Option B cites the commit-secret fix, which lives in `check.py`. | Fixed: the ground is now catching the secret before push via the Stop hook. |
| N4 | Slice 02's unit-test check doesn't verify a live spike. | Fixed: the check line says it guards "no code changed"; evidence is `## Findings`. |
| N5 | A zero-kernel local counterpart to the fresh-main recheck exists. | Adopted, corrected in round 2: `--base` resolves to the merge-base (`gitx.py:35`), so the `fix` line is now "`git fetch`, start the fix branch from `origin/<default>`"; `TEETH_VACUOUS` then catches an already-fixed bug. |

Strengths noted: all deferred items covered; the ADR-0075 "fresh-main verdict"
correction; citations mostly accurate; slices small and vertical with caps, size guard,
and 132-07/08 out of scope.

# Round 2 — re-review of changed parts only

Same reviewer setup, given only `git diff 77c9ef87` of ADR-0076 and spec 133 plus this
file.

## Verdict (verbatim headline)

VERDICT: fail

B1 resolved; B2 mostly resolved. Remaining issues and disposition:

| # | Finding (summary) | Disposition |
|---|---|---|
| R1 | Blocking: the N5 fix claimed `jig teeth --base origin/<default>` tests at the default-branch tip; `resolve_base` returns the merge-base (`gitx.py:35`), and running it "before fixing" fails on HEAD anyway. | **Fixed.** `fix` line and ADR Consequences now say: fetch, branch from `origin/<default>`, and `TEETH_VACUOUS` catches it. |
| R2 | The `--pr` base-tip rule still misses when the base moves after B's last CI run (`pull_request` doesn't re-run). | **Fixed** by switching to the "up to date before merging" setting and dropping the `--pr` rule (see B2). |
| R3 | The Copilot reference says the general-purpose agent emits no `subagentStop`, and registering it doesn't stop `agentStop` firing for subagents, so "or event" had no mechanism. | **Fixed.** Slice 02 AC 1 probes the POC's subagent types, general-purpose included; slice 03 AC 1 keys on an `agentStop` payload field, or closes with a version note; ADR Assumption updated. |

No blocker from round 1 remained open; R1 was introduced by a round-1 fix and is now
corrected. No third review round was run (the brief allows re-review of changed parts
only after a blocker fix; R1's fix is a one-line prose correction checked against
`gitx.py:35`).
