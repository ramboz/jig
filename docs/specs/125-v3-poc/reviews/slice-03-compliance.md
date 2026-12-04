---
slice: 125-03 -- case-family-expansion
pass: compliance
verdict: needs-changes
reviewer: hosted setup reviewer, isolated context (model id not reported to the coordinator; tools view/glob/grep, no shell, no Scout; usage null)
reviewed_at: 2026-12-04T16:05:36Z
prompt_source: review.py implementation docs/specs/125-v3-poc/spec.md 125-03 <34 deliverables> + H04 offline-only scope note (checkpoint 150f4a6f; prompt file docs/specs/125-v3-poc/reviews/.candidates/slice-03-h04-compliance-prompt.md, git-ignored)
---

**H04 offline-subset compliance, round 1 (December 4, 2026).** Scope: the H04-only offline preparation checkpoint on branch `h04-offline-preparation` at `150f4a6f`, built on `6afc5766`. This verdict covers that offline subset only. It is not a verdict on all of 125-03. The whole-slice and live acceptance criteria, H01 and H03 are not claimed, and no box is ticked. The slice stays IN_PROGRESS.

Prompt: `review.py implementation docs/specs/125-v3-poc/spec.md 125-03 <34 deliverables>` plus a scope note. The prompt file is `docs/specs/125-v3-poc/reviews/.candidates/slice-03-h04-compliance-prompt.md` (git-ignored). Its helper text is byte-identical to a fresh run of that command, which I checked before recording.

Reviewer: a hosted ordinary setup reviewer in an isolated context. Tools were view, glob and grep. It had no shell, no Scout and no index, and it ran nothing. The model id was not reported to the coordinator. Usage: `null`.

Result: `needs-changes`. The coordinator relayed the envelope below unchanged. The next compliance round overwrites this file in place, and git history keeps this round.

### Round 1 envelope

```
VERDICT: needs-changes

REASONING:
The offline path keeps and discloses arm A's real `routes-to-target` FAIL. Its three findings are pinned to the frozen `migrate` lines (581, 161 and 181), and I grepped the cached A snapshot to confirm each one. The audit reads BLOCKED with `ready_for_live: false`, and the refusal surface turns away every kind with every reference. The route-lever test matches the table and its baseline control means the test can fail, and the "not claimed" statements hold. But a required offline component is missing: the T3 zero-model listing runner and its structural tests (H8, H9a, H10a). No reviewed deviation covers it, and two tests pin its absence. The H5 git choice and the gaps in validation coverage are also not recorded in tasks.md. This is a PUBLIC offline-subset verdict only, not an overall 125-03 pass, and the pair stays invalid for live use.

SPECIFIC ISSUES:
- docs/specs/125-v3-poc/tasks.md:552 — **BLOCKING.** The T3 row reads "Not built. H9a has no listing runner."
  - The spec requires it: tasks.md:401 ("Two mandatory zero-model probes… H8 builds the probe and H10a exposes it"), tasks.md:402 (the T3 runner, its structural tests and a spy on every public `h04_launch` function), tasks.md:195 and plan.md:734 ("both are mandatory").
  - The condition "runs only if its own tests prove" controls whether the probe runs, not whether it is built.
  - The stated reason is an outcome guess, not a real authorization block. A listing could still show a `target-surface-shadows` FAIL that the static probe cannot see, because host loading is unobserved for the target's skill, agent and hook files. So arm B's UNKNOWN for property 3 has not been tested for this FAIL.
  - Fix: build the runner and its tests (it may then honestly not run), or record a reviewed deviation or an owner-accepted descoping.
- experiments/v3-poc/test_h04_offline.py:466 and experiments/v3-poc/test_h04_seam.py:39 — The first test lists `--cli-inventory` among the forbidden flags. The second pins `"t3": set()`. tasks.md:402 says "`run_h04_offline.py --cli-inventory` may call the wrapper", so these tests lock in the gap without a reviewed edit.
- docs/specs/125-v3-poc/tasks.md:562-570 — The "What this checkpoint does not settle" list leaves out the missing T3 runner, while the H8, H9a and H10a rows read as built.
- docs/specs/125-v3-poc/tasks.md:398, :545-559 — **MEDIUM.** H5 requires git to be "decided explicitly".
  - The code turns the git exec permit on in both arms by default (`h04_launch.py:184`, `:195`, `git=True`).
  - The receipts show `validation.json` PASS, while the git-denied run `validation-no-git.json` is BLOCKED (arm A focused tests: 89 failures, 93 errors). Only `red-green.md:11` records this.
  - The checkpoint table has no H5 validation row, and tasks.md:533 mentions the permit only in general terms.
  - The pinned-tree inventory result is not recorded publicly. It exists only as the hard-coded `PLAN` in `h04_validate.py:38-46`, though tasks.md:219 attests that the reads happened.
- experiments/v3-poc/h04_validate.py:36-37 — **MEDIUM.** "The full suite and the pyright gate are not modeled… The case's lint command needs the network too." Neither this scope cut nor the no-network confound appears in tasks.md or in the H11 confounds at plan.md:845.
- docs/specs/125-v3-poc/evidence/h04/calibration.json:83 — **LOW-MEDIUM.** The pending item says the runtime resolution audit "stays unknown". The recorded audit is BLOCKED, with arm A property 3 FAIL, so this public receipt understates the failure.
- experiments/v3-poc/run_h04_offline.py:143-149, :177 — **LOW.** When calibration hits an environment error, or the summary is unusable, the command prints `EVALUATOR: PENDING (not built)` even though the evaluator is built. The failure is not hidden (exit 2, and a problem is listed), but the label is wrong.
- experiments/v3-poc/h04_norm.py:26, :88, :106 — **LOW.** The normalizer adds `<USER_TMP>`, `<USER_TMP_ALIAS>` and `<ANC>`, and `_ANC_RUN` collapses repeated `<ANC>` literals. The contract at tasks.md:410-419 is closed ("widened only by a reviewed edit"). Only `h04_golden/CAPTURE.md` documents the additions, and the collapse could hide a change in ancestor depth.
- docs/specs/125-v3-poc/tasks.md:397 — **LOW.** The row promises "Its sha256 is recorded here when H4 builds it" (plan.md:811 repeats the promise). The request sha `74639b6d…c6c6` appears only in `h04_launch.py:35`, `red-green.md:10` and `capture-schema.json:162`.
- docs/specs/125-v3-poc/plan.md:813 — **LOW.** The paragraph still ends "Nothing in this paragraph is built yet", but the evaluator is built. The "(proposed)" labels at plan.md:811 and :828 are stale too.
- experiments/v3-poc/h04_audit.py:409-412 — **LOW.** The static probe scans only `*.md` files under enabled skills. It cannot produce a false PASS, because with no host observation it always adds the UNKNOWN codes. My grep of the B snapshot found no missed cwd-relative command in a runtime role.
- docs/specs/125-v3-poc/evidence/h04/audit.json:106, :266 — **LOW.** `loaded_by_host: 0` is only a count of surface findings (`h04_audit.py:549`), which is always 0 when the host is not observed. Read next to `host_loading: "unobserved"`, it looks like an observed zero.
- docs/specs/125-v3-poc/evidence/h04/validation.json:80, :167 — Both arms show exactly the same focused-test time (330.9 s), and every other step time matches too. This is plausible for parallel runs but unverified; worth a second look.
- docs/specs/125-v3-poc/evidence/h04/red-green.md:14 — Red runs for H6, H7, H9b and H10a were never witnessed. This is disclosed (tasks.md:567) and nothing is fabricated. Tests-first evidence for these items is a recorded limit, not a pass.

RECONCILIATION NOTES:
- **Deviations to log:**
  - T3 was descoped without a reviewed deviation, and the tests now forbid `--cli-inventory`.
  - H5 settled git as an equal-for-both exec permit, while the git-denied route is BLOCKED. This still needs recording under (a) or (h), with arch review pending.
  - The full suite, pyright and lint are not modeled, because they need the network. This is an undisclosed confound.
  - The normalization contract was widened without the required reviewed edit.
  - The request sha is missing from tasks.md.
  - plan.md has stale text.
  - The pending wording in `calibration.json` understates the failure.
  - Witnessed red runs are missing (acknowledged by the builder).
- **Verified by reading only:**
  - `audit.json` matches the frozen A bytes.
  - BLOCKED is pinned at `test_h04_audit.py:637`, and the three findings at `:679`.
  - The H8 synthetic controls each have a counter-control.
  - The route-lever test matches the table at tasks.md:333-342, and its baseline control means it can fail.
  - `dispatch_live` has no accepting branch. Every kind with every reference is refused, as is an unknown kind, and each H04 entry point exits 2.
  - The T2 output is hard-coded to non-live labels, and it writes only through `check_out`.
  - The driver constants equal the recorded profile digests and prompt sha.
  - `.gitleaksignore` holds one entry, disclosed at tasks.md:557.
  - Status is IN_PROGRESS, with no box ticked.
- **Per-file-flood signal:** it is a branch-wide signal (33 new test files, 60 new code files). For H04, the 9 public test files cover roughly 7 modules plus 2 cross-cutting areas (request, route levers), and assertion-thin is false. The one weak assertion is RealRun's "property 3 is not PASS", and the audit tests cover that gap.
- **My limits:**
  - Tools were view, glob and grep only. I had no shell, no Scout and no index, so findings are UNINDEXED, and the impact and affected-test analyses are unknown, not negative.
  - I ran nothing: T1, T2, T3, T4–T6, D1–D4, D3h, F1(a and b), the trusted tests, calibration, the export and validation. Every execution result above is the builder's claim and is UNKNOWN to me.
  - I computed no hashes, so the goldens, request sha, grader freeze and evaluator and control-set hashes are unverified.
  - I opened no `hidden/` path (I saw only the path string inside `.gitleaksignore`). I read no evaluator, draft, control or solution content, no later history and not the main checkout.
  - I read the frozen `.cache` A and B snapshots by grep only. An early glob wrongly suggested `.cache` was missing, because glob skips dot-directories; view and grep confirmed it exists.
  - usage: null.
- **Scope statement:** this is not an overall 125-03 pass, and it claims no calibration or live readiness. The pair stays invalid for live use: arm A property 3 is FAIL, property 2 is UNKNOWN in both arms, and arm B property 3 is UNKNOWN.
```
