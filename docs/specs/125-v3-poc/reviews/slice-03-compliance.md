---
slice: 125-03 -- case-family-expansion
pass: compliance
verdict: pass
reviewer: fresh isolated hosted reviewer, Opus 5.5 as reported by the coordinator; source-only (tools view/glob/grep, no shell, no Scout); usage null
reviewed_at: 2026-12-04T20:05:26Z
prompt_source: review.py implementation docs/specs/125-v3-poc/spec.md 125-03 <43 deliverables> + H04 offline-only scope note, round 2 (checkpoint 794afba8; prompt file docs/specs/125-v3-poc/reviews/.candidates/slice-03-h04-compliance-r2-prompt.md, git-ignored)
---

**H04 offline-subset compliance, round 2 (December 4, 2026).** Scope: the H04-only offline preparation checkpoint on branch `h04-offline-preparation` at `794afba8` (built on `6afc5766`; the trusted H12b round 2 pass and the public closeout are inside it). This verdict covers that offline subset only. It is not a verdict on all of 125-03. The whole-slice and live acceptance criteria, H01 and H03 are not claimed. It is not live readiness and not the owner's freeze at (b). No box is ticked and the slice stays IN_PROGRESS.

Prompt: `review.py implementation docs/specs/125-v3-poc/spec.md 125-03 <43 deliverables>` plus a round-2 scope note. The prompt file is `docs/specs/125-v3-poc/reviews/.candidates/slice-03-h04-compliance-r2-prompt.md` (git-ignored). Its helper text is byte-identical to a fresh run of that command, which I checked before the prompt was dispatched. Round 1 (`needs-changes`, recorded in `3ee26f2e`) is the last deliverable in that prompt, and git history keeps it.

Reviewer: a fresh, isolated hosted reviewer, Opus 5.5 as the coordinator reported it (I did not verify the model id). Source-only. Tools were view, glob and grep. It had no shell, no Scout and no index, it ran nothing, and it opened no `hidden/` path. Usage: `null`.

Result: `pass`, with six LOW findings and no BLOCKING or MEDIUM issue. The coordinator relayed the complete envelope below as a session artifact (11,328 bytes, sha256 `0ed21c176751cf284bd5a2ff6bd52a25a0fd8eaff8f6a68524bb74769dbc6b01`). It is recorded here byte for byte, inside the fence. The six LOW findings are handled in tasks.md ("Deviations and limits") by a documentation-only commit after this one, which does not alter this envelope. The next compliance round overwrites this file in place, and git history keeps this round.

### Round 2 envelope

```
VERDICT: pass

REASONING:
All BLOCKING and MEDIUM round-1 issues are closed. T3 is built behind a structural gate and an OS-level network-absence proof, and it ran under that gate. Its receipt, the other receipts and the documents agree on the claimed figures (461, 618, 37/103, 23/20 and 24/6), checked as matching strings. The both-arm property 3 FAIL, which leaves no valid paid pair, is reported consistently and hidden nowhere. The remaining items are LOW: one scan-scope limit carried from round 1 and still undisclosed, and five stale or imprecise statements. None of them hides, masks or overstates the BLOCKED/FAIL result, and none can produce a false PASS. This pass is source-only and covers only the H04 offline checkpoint at `794afba8`. It is not a 125-03 pass, not live readiness, not REVIEWED and not the owner's freeze at (b).

SPECIFIC ISSUES:
- experiments/v3-poc/h04_audit.py:414 — [LOW; confidence High] Round-1 #11 is still open and still undisclosed. `commands()` (:411) collects skill commands only from `skill.rglob("*.md")`, so no non-`.md` file under an enabled skill is scanned for `routes-to-target`. tasks.md, plan.md and red-green.md never state this scope; plan.md:760 gives the scope of property 2 only. It cannot produce a false PASS offline, because both arms keep the unobserved codes (cli-inventory.json:382-383, :406-407). The recorded route list may still be incomplete, and the limit is not logged.
- docs/specs/125-v3-poc/plan.md:815 — [LOW; High] Stale. The paragraph ends "a second trusted review round and the owner's freeze at (b) are still pending", but tasks.md:231 and :582 record H12b round 2 as "Pass." (source-only). It understates progress and overstates nothing.
- docs/specs/125-v3-poc/evidence/h04/red-green.md:3 — [LOW; High] The header says "Every run below is offline. No candidate, model, provider, credential or network call ran". The same file at :31 says the closeout `pipx run` "most likely reached the package index", and tasks.md:625 records it too. The deviation is disclosed, but the header still overclaims.
- experiments/v3-poc/h04_norm.py:1-11 — [LOW; High] The module docstring calls itself "the closed list of the tasks.md Normalization contract… Seven classes and nothing else… widened only by a reviewed edit". The module also implements `<USER_TMP>`, `<USER_TMP_ALIAS>`, `<ANC>`, `STABLE_ANCESTORS` and the `<ANC>` run-collapse (:25-35, :88, :106-114). tasks.md:448, :605, :617 and CAPTURE.md:36 call these an unapproved proposal, but the code comment does not say so.
- docs/specs/125-v3-poc/tasks.md:195, :427; docs/specs/125-v3-poc/plan.md:736 — [LOW; High] These say T3 "ran once". tasks.md:221, :614 and red-green.md:25 record three real invocations (one into a temp directory, two into the evidence directory). Each started the pinned CLI for both listings of both arms, and tasks.md:364 says "ran twice into the evidence directory". The pinned-CLI start count is understated here and stated correctly elsewhere.
- docs/specs/125-v3-poc/tasks.md:347 — [LOW; High] "test_h04_route_levers.py pins every row" overstates two rows:
  - Placement row (:352): the test at test_h04_route_levers.py:119 asserts only `assertTrue(places)`, not that the plugin path is what differs.
  - cwd rows (:353): the test at :127 asserts property 3 is not PASS, not the table's "UNKNOWN".
  - The other rows match exactly.

RECONCILIATION NOTES:
Dispositions of the round-1 issues (reviews/slice-03-compliance.md:27-48):
1. tasks.md:552, T3 not built (BLOCKING) — CLOSED.
   - Built: h04_inventory.py, with the gate at :245-260, the OS-level network-absence proof at :274-300 and the listing at :361-395.
   - `run_h04_offline.py --cli-inventory` is at :275-326; at :326, any problem forces exit 2.
   - The audit host-report hook is at h04_audit.py:590-617, with HOST_LABEL at :40.
   - Receipt (cli-inventory.json): both arms `listed`; A has 23 skills, 20 enabled; B has 24, 6 enabled. Property 3 is FAIL in both arms (:379-385, :403-409), the audit reads BLOCKED (:414) and ready_for_live is false (:422).
   - Documented at tasks.md:364-370, :427, :579 and :614.
   - The listing surfaced the shadowing that round 1 said only a listing could show: arm B moved from UNKNOWN to FAIL.
2. test_h04_offline.py:466 / test_h04_seam.py:39 — CLOSED. test_h04_offline.py:499 now allows `--cli-inventory`, and test_h04_seam.py:39 pins `"t3": {"run_h04_offline.cli_inventory"}`.
3. tasks.md:562-570 — CLOSED. The "does not settle" list now names the both-arm property 3 FAIL (tasks.md:598). "Not claimed" is at :611.
4. H5 git (MEDIUM) — CLOSED as a recorded proposal.
   - The H5 row now has the public 7-step pinned-tree inventory and both BLOCKED git-denied receipts (tasks.md:580, :604, :618).
   - The equal-for-both permit is proposed under (a)/(h) with an arch review (plan.md:811), and the confound is listed at plan.md:847.
   - The decision itself is still pending; I am not re-escalating it.
5. h04_validate.py:36-37, scope cut (MEDIUM) — CLOSED as a disclosure: tasks.md:580, :604, :619, and the H11 confounds at plan.md:847.
6. calibration.json:83 (LOW-MEDIUM) — CLOSED. It now reads "BLOCKED… Property 3 fails in both arms". The new sha `2396572a` is disclosed at tasks.md:595 and :621 and at red-green.md:22.
7. PENDING label (LOW) — CLOSED.
   - Code: run_h04_offline.py:53-57, :157, :171, :191.
   - Tests: test_h04_offline.py:135-158 and :305-328; test_h04_cli_inventory.py:284-300.
   - Documented at tasks.md:430.
8. Normalizer additions (LOW) — CHANGED.
   - They are now disclosed as a proposed reviewed edit, not an approved one (tasks.md:448, :605, :617; CAPTURE.md:36).
   - test_h04_norm.py pins them with 21 tests, including 4 mutation witnesses (reported counts).
   - No reviewed edit has widened the contract yet, so the proposal stays open for (h)/H12a. The docstring residual is listed above.
9. Request sha (LOW) — CLOSED. It is at tasks.md:423 (equal to h04_launch.py:35), and also at :591, :622 and plan.md:813.
10. plan.md:813 stale text, and "(proposed)" at :811 and :828 (LOW) — CLOSED for the cited text. Neither "Nothing … is built" nor "(proposed)" remains there. The heading at :687 is a link anchor, and :840 is a real H11 proposal. The new residual at :815 is listed above.
11. h04_audit.py:409-412, `*.md`-only scan (LOW) — STILL OPEN and undisclosed; the scan is now at :414 (listed above). I did not re-check round 1's report that the B snapshot has no missed command.
12. audit.json `loaded_by_host: 0` (LOW) — CLOSED.
    - h04_audit.py:552 now gives null when no host is observed (audit.json:106, :266).
    - The listing-fed receipt shows 20 for A and 5 for B (cli-inventory.json:366, :391), explained at tasks.md:370 as 5 of B's 6 enabled skills.
    - The receipt change is disclosed at tasks.md:578 and :616, and the original stays in `9779b420`.
    - Tests: test_h04_audit.py:643-684 and :804-823; test_h04_cli_inventory.py:349-366.
13. validation.json, identical times — CLOSED as a disclosure. The per-arm receipts from `8f1388ec` show different times (A 358.8 s, B 345.2 s; both tests_run 618). See tasks.md:580, :606, :620 and red-green.md:29.
14. red-green.md:14, unwitnessed reds — STILL OPEN as an honestly disclosed limit (red-green.md:14, :17; tasks.md:603).
    - The second-pass reds are witnessed at red-green.md:21-25, with honest caveats: :24 says the red was re-derived rather than the original witness, and :25 says the test totals were not kept.
    - Check 5: the record is honest. No unrecorded red run is claimed, and the reds never witnessed are named.

To correct or log: the six LOW SPECIFIC ISSUES above.

Disclosed deviations to keep logged:
- The pipx package-index fetch at closeout (tasks.md:625; red-green.md:31).
- Lint ran with findings, none fixed (1271 in the H04 public files, 678 in the trusted tree); pyright did not run.
- The `bc7c1784` commit-message miscount, not amended (tasks.md:624; red-green.md:27).
- The normalizer proposal (tasks.md:617).
- The git-permit proposal (tasks.md:618).
- The public H12a reviews have no pass yet (tasks.md:608).
- The H12b round 2 pass was source-only and is not independent evidence (tasks.md:582).
- Decisions (a), (b), (c), (e) and (h) are pending; I am not re-escalating them.

Figures (check 4) agree as written strings:
- 461 at tasks.md:575 and red-green.md:31.
- 618 at tasks.md:580, red-green.md:11 and :29, and in every validation receipt.
- 37 roles and 103 probes at tasks.md:577 and red-green.md:14, :21-22.
- Listing counts at tasks.md:579, equal to cli-inventory.json.
- Hashes:
  - c3_driver.py:67, :70 equal tasks.md:591 and CAPTURE.md.
  - f1_baseline.json equals plan.md:552.
  - The request sha, calibration `2396572a`, audit `bea21e54` and cli-inventory `4d236dc0` strings agree across files.
- I recomputed no hash.

Check 3:
- Each row marked built has the code, tests and receipts it names.
- Negative controls have counter-controls: test_h04_inventory.py:394, :565, :587, :592, :598. In the route levers, the baseline test (test_h04_route_levers.py:109-114) and the closing test (:165-168) can both fail.
- The "not claimed" statements match what the source shows.
- `.gitleaksignore` names one fingerprint, disclosed at tasks.md:589.
- The frozen-input checks (F1, immutables) are reported only, not re-run by me.
- No evaluator or control detail leaks in the public files I read.

Cross-cutting checks:
- Principles: no violation. The work is experiment code and docs, with no new hook, skill or agent, and no compatibility shim.
- Engineering practices: no new TODO or FIXME in the H04 files; the deviations are logged; isolation-boundary changes are routed to the (a)/(h) arch review.
- Test quality:
  - per-file-flood fired across the whole branch; its largest file, test_q5_driver.py (191 tests), is out of scope.
  - The largest H04 file is test_h04_audit.py, with 96 tests.
  - The H04 tests assert behavior and use counter-controls, spies and mutation witnesses. No H04 test-quality finding.

Behavioral verification:
- Every executed result is reported evidence, not reproduced by me.
- The 461-test run exercised `08fa0f66` (red-green.md:31), not HEAD `794afba8`.
- tasks.md:593 calls HEAD the documentation commit. red-green.md:31 reports that the only later `experiments/` edit was CAPTURE.md, with 46 golden-touching tests re-run. I could not check that diff, because I had no git.

Review limits:
- Tools: view, glob and grep only. The review was source-only and UNINDEXED.
- No shell, no execution, no Scout, no MCP or network, no subagents, and no hash recomputed.
- Not run: T1 (461), T2, T3, T4/T5, T6, the trusted suite, the H5 validation, calibration, F1, D1-D4, D3h, lint and pyright.
- My static count of `def test_` functions (461) confirms the count only, not that the tests pass.
- I opened no `hidden/` path and no main checkout, and inspected no later history or case-fix material.
- usage: null.

Scope:
- This covers the H04 offline checkpoint only. It ticks no DoR, AC or DoD item and is not a calibration or a freeze.
- The both-arm property 3 FAIL (no valid paid pair) is reported consistently at tasks.md:579, :598, :611; plan.md:754, :847; calibration.json:83; and cli-inventory.json:379-422. It does not block this offline checkpoint.
```
