---
slice: 125-02 -- thin-h02-comparison
pass: spec-review
verdict: pass
reviewer: isolated Opus 5.5 reviewer subagents (rounds 1-3; round 1 needs-changes, round 2 needs-changes, round 3 pass)
reviewed_at: 2026-12-03T01:5xZ (approximate; exact completion time not captured)
prompt_source: hand-built (review.py has no spec-review pass)
---

Ordinary pre-implementation spec review of the offline B preparation (December 3, 2026). Written after A's outcome was known; nothing in B built or run. `review.py` has no spec-review pass, so the coordinator wrote the prompt by hand; the reviewer saw only the governing artifacts and repository.

## Round 1 verdict, verbatim

VERDICT: needs-changes

**Summary.** The B proposal is mostly clear, buildable and honest. I checked the retained A cache: it has 20 `.github/skills/*/SKILL.md` files, and `.plugin/plugin.json` sets `version` to "2.16.2" and `skills` to ".github/skills". The A-vs-B byte boundary is precise enough to verify. The scope split keeps every safeguard and the provider-approval boundary as they are, and it doesn't claim the paired-run ACs are done. Two gaps would force the implementer to invent behaviour, and both fall inside the offline subset.

## Blocking

1. **slice-02 §5 (contradicts the DoR scope split and plan.md "Differs").** §5 says "No other driver expansion", and its regression list doesn't mention the `4d8c4a55` completion-claim fixes. The scope split and plan.md:561 both put those fixes in scope. Plan.md also says "the nit fixes" without saying which ones. Slice-01:178 lists a separate receipt quirk (the new test file appears under both `added` and `changed`) that it marks "not fixed".
   - **Resolution:** in §5, list the item-10 fixes one by one:
     - pass the claim through `sanitize_text`, and say whether the raw-claim sha256 is also recorded;
     - type-check `success` (bool or null) and keep it when the summary is empty;
     - store `completion_claim_source` once;
     - add `event_type` to the null branch.
   - Add focused tests for:
     - a whitespace-only summary;
     - several `task_complete` events (pin the current "last wins" rule at c3_driver.py:241);
     - non-dict `data`.
   - State whether the added/changed delta quirk is in or out of scope.

2. **slice-02 §4–5: B's enabled set is enforced only before launch, and the in-stream rule is undefined.** The pre-launch inventory is specified ("exactly 6 enabled jig skills and 3 disabled builtins"). But `skill_inventory` and `ProfileWatch` (c3_profile.py:110, 227) only flag an enabled skill that is outside the snapshot. Under B, the 15 disabled skills are inside the snapshot, so if one shows up enabled in the stream, neither check would flag it. "ProfileWatch stays fail-closed" doesn't say whether the watch gets B's allowed set.
   - **Resolution:** require both the inventory check and `ProfileWatch` to take B's allowed set of 6 skills under `--profile b`, and to flag any enabled jig skill outside it. Add the matching test, e.g. "stream shows `analyze` enabled → violation". The default `a` keeps today's rule.

## Non-blocking

3. **§5, missing build inputs.** The slice doesn't say:
   - how the driver finds the A cache (an explicit path argument? it lives in another worktree);
   - where the frozen `start/SKILL.md` lives in the repo;
   - where the expected B digest is pinned (it can only be known after the first build);
   - how the version is changed. Use an exact in-place string replace in `.plugin/plugin.json`, not a JSON rewrite, so no other byte moves.
   - which modes accept `--profile`.

   Name these.

4. **§4 vs the scope split.** The offline check of `copilot skill disable` runs the real CLI with a dead proxy, and the scope split forbids a "network probe". State that this CLI inventory probe is allowed, like the existing offline probe at c3_driver.py:933.

5. **§6, `start` text.** It is case-neutral: there is no H02 noun, and the content is generic jig practice. However, "watch it fail", "do not remove or bypass existing checks", "what remains unverified" and "do not claim … beyond the evidence" track four of the six post-A process-miss items.
   - Disclose this overlap in the freeze and in the confounds list as a teaching-to-the-test risk.
   - Or tie each line to existing jig source text.
   - Also, the selection rule cites the jig repo's own CLAUDE.md "Session workflow", which doesn't name `independent-review` directly. Cite docs/workflow.md for that skill.

6. **plan.md, Outcome rules.** "B CRITICAL REGRESSION" when a single trial isn't PASS suggests B caused it, which conflicts with "a difference is reported, not explained".
   - Rename it to "B CRITICAL FINDING", or add "label, not attribution".
   - In slice §2, "jig's visible surface was…" should become "the observable jig surface was…", because hooks' effects are unknown.
   - Everything else in the exposure wording is properly hedged.

7. **plan.md, Freeze sequence step 3.** It lists only craft and arch review. The slice DoD also needs compliance review. Make them match.

8. **Sequencing (status, not a spec defect).** Slice-01 is still `IN_PROGRESS`. Moving this slice to READY_FOR_IMPLEMENTATION is fine, but IN_PROGRESS for the offline subset has to wait until 125-01 is DONE, as the scope split itself requires. After approval, update the slice header ("a spec review is still needed").

## Deviations to log
- A was the installed snapshot `d80803ea`, not source commit `18afc406`. This is already disclosed.
- The driver code differs between the A and B runs; also disclosed.
- If the plugin-skill disable isn't supported, the fallback becomes a new B revision.

All findings are from reading the source directly. No Scout index was used, so Scout-based impact and affected-test analyses are unknown, not negative.

## Round 2 (December 3, 2026), isolated Opus 5.5, hand-built prompt — verdict verbatim

VERDICT: needs-changes

**Reasoning.** Round 1's eight findings are resolved on the current text (details at the end). The offline subset is mostly clear and buildable. A's default behaviour is preserved, B is case-neutral, the teaching-to-the-test overlap is disclosed, and the causal language is hedged: n=1, confounds listed, the TREATMENT NOT EXERCISED label, and "label, not attribution". One new safeguard gap blocks approval: the spec lets `--profile b` reach `--smoke`/`--trial`, and the only gate there is the existing, already-used approval string. A few smaller points would make the implementer invent behaviour.

**Blocking**

1. **slice-02 §5 "Modes" (around lines 116–117): B could reach a live run under the old approval.**
   - The problem: `--profile` is accepted by `--smoke` and `--trial`. The only gate there is `real_run`, which checks `a.i_have_owner_approval != APPROVAL_REF` with `APPROVAL_REF = "tasks.md#o1o2-record-for-125-01b"` (c3_driver.py:64, 863). That approval was used up by the 125-01b trial. So once the code exists, a B trial could launch with the old string and no O1/O2 renewal. The spec says nothing to prevent it. That is a new launch path, not "safeguards unchanged", and it conflicts with the offline-only scope.
   - Resolution: under `--profile b`, `--smoke`/`--trial` must refuse until two things are true. The B digest constant must be pinned, and a separate B approval reference must exist. That reference is set only when O1/O2 are renewed and is not the 125-01b one. Add a regression test: `--trial --profile b --i-have-owner-approval tasks.md#o1o2-record-for-125-01b` refuses, with exit 2, before the credential source is consulted.

**Non-blocking**

2. **slice-02 §5 "B digest" (around line 113): no rule for the period before the digest is pinned.** The spec says the driver refuses a mismatch "once pinned", but not what a B build does before then.
   - Resolution: with no pin, the offline modes build B and record it as `unfrozen`. Smoke and trial refuse (this ties into finding 1).
   - The "B digest mismatch refuses" test should inject the expected digest.

3. **slice-02 §4/§5: the name form for the allowed set is undefined.** The `skill list` and `skills_loaded` rows carry `name` (c3_profile.py:98, 210). The spec admits that bare `analyze` versus `jig:analyze` is unknown.
   - Resolution: say how the allowed set of 6 is matched. Either accept both forms, or match the form the offline probe observes and record it in the freeze. Also state that a *missing* allowed skill fails the "exactly 6" check.

4. **slice-02 §5: where the B snapshot goes is unstated.** `snapshot_plugin` writes `jig-plugin-<tree12>` into `common.CACHE` and deletes (rmtree) a same-named directory whose digest doesn't match (c3_driver.py:116–119). `profile_inventory` also makes the whole cache writable afterwards (c3_driver.py:959).
   - Resolution: name B's output path, for example `.cache/jig-plugin-<b12>`, plus its receipt `source` string.
   - Require that the A cache is never written: re-check its digest after the build, and edit `plugin.json` only on the copy.

5. **slice-02 §1 (around line 59): the cache location is stated wrongly.** It says the A cache "lives outside this worktree, in the `studious-dollop` worktree". But `experiments/v3-poc/.cache/jig-plugin-d80803ea045b` exists in this worktree, and §5 makes it the default `--profile-a-cache`.
   - Resolution: reconcile the two. Say which copy is authoritative, or note that both are checked against the `d80803ea…` digest.

6. **tasks.md:117: stale status.** The status row still says "DRAFT"; the slice is READY_FOR_REVIEW. Regenerate it at the transition.

7. **Sequencing (status only, not a defect).** The slice can move to READY_FOR_IMPLEMENTATION once finding 1 is fixed. IN_PROGRESS still waits for 125-01 to be DONE, as the DoR scope split says.

**Round-1 findings, each resolved**
- **#1 (completion-claim fixes):** the four `4d8c4a55` fixes are listed one by one, the raw-summary sha256 is recorded, the three tests are added, the added/changed delta quirk is explicitly out of scope, and plan.md "Differs" matches §5.
- **#2 (in-stream rule):** under `--profile b`, both the inventory check and `ProfileWatch` take the allowed set of 6, and the `analyze`-under-b and under-a tests are specified.
- **#3 (build inputs):** the A cache argument, the start-text path, the digest pin, the exact single-occurrence byte replace and the mode list are all named. Finding 4 above notes the one remaining gap.
- **#4 (offline probe):** the offline CLI probe is explicitly allowed (§4).
- **#5 (`start` text):** the overlap is disclosed in plan.md "Differs" and the confounds list, a source basis is given, the unsupported completion-report wording is flagged, and docs/workflow.md is cited for `independent-review`. I checked tdd-loop/SKILL.md:49–52 and :73 and CLAUDE.md:56–61.
- **#6 (outcome rules):** the label is now "B CRITICAL FINDING (label, not attribution)", and §2 says "observable jig surface".
- **#7 (freeze sequence):** step 3 now includes compliance review.
- **#8 (header):** the slice header says round 2 is pending.

**Reconciliation notes / deviations to log**
- B's `--smoke`/`--trial` approval gating (finding 1) has to be added. Today's code would let the 125-01b approval string through.
- Record the name form the CLI actually uses (`analyze` vs `jig:analyze`) and where B's snapshot was written in the freeze.
- The existing deviations are disclosed: A was the installed snapshot `d80803ea`, not source commit `18afc406`; the driver code differs between the A and B runs; and the unsupported-disable fallback becomes a new B revision.

This review is source-only. No Scout index was used, so Scout impact and affected-test analyses are unknown, not negative.

## Round 3 (December 3, 2026), isolated Opus 5.5, hand-built prompt — verdict verbatim

VERDICT: pass

REASONING:
All seven round-2 findings are resolved in the current text. The resolutions do not introduce any contradiction that would force the implementer to invent behaviour, weaken a safeguard or misstate the evidence. The offline scope is clear, and B cannot reach a live run in this preparation because the separate B approval reference stays `None`. The paired-run ACs are correctly left unfulfilled. I checked the code claims against the source: the approval check at `c3_driver.py:863`, the rmtree at `:116-119`, the "last summary wins" rule at `:241-245`, the offline probe at `:932-959`, `common.sanitize_text`, and the skill checks at `c3_profile.py:110/227`. They all match what the slice says.

**Round-2 findings, each resolved:**
- **#1 (blocking, live gate):** §5 "Live approval gate" refuses B smoke and trial unless the B digest is pinned and a separate B approval reference matches; that reference stays `None` here. A test for exit 2 before the credential lookup is listed for both `--trial` and `--smoke`. plan.md "Differs" matches.
- **#2 (unpinned digest):** before the digest is pinned, B is recorded as `b_digest_status: unfrozen` and smoke/trial refuse. The mismatch test injects the expected digest.
- **#3 (name form):** both `name` and `jig:name` are accepted, the observed form goes in the freeze, and a missing allowed skill also fails the "exactly 6" check.
- **#4 (output path):** B goes to `.cache/jig-plugin-<b12>` via a temp dir. The `source` string is defined, A's digest is re-checked after the build, and a regression test covers the rmtree/chmod paths.
- **#5 (cache location):** the authoritative copy and the local byte-identical copy are both named, and both were verified against `d80803ea…`.
- **#6 (stale status):** tasks.md:117 now says READY_FOR_REVIEW.
- **#7 (sequencing):** IN_PROGRESS still waits for 125-01 DONE (DoR scope split).

SPECIFIC ISSUES:
None are blocking. Non-blocking:
- **`c3_driver.py:979` vs slice-02 §1 "A's … evidence stay unchanged" (medium).** By default, `--profile-inventory` writes `docs/specs/125-v3-poc/evidence/c3/profile-inventory.json`. A's evidence cites that file (slice-01:162, :227; tasks.md:187). §5 adds `--profile` to this mode but gives B no separate output path, so a B inventory run with the default `--out` would overwrite A's cited evidence.
  - Resolution: in §5, give B its own default receipt name (e.g. `profile-inventory-b.json`, or add the profile id to every default receipt name) and add a regression test.
- **slice-02 header (B proposal section, first paragraph) (low, stale).** It still says "round 2 is pending", but tasks.md:117 says "round 3 pending" and tasks.md:97 says "round 2 pending".
  - Resolution: update both when the round-3 result is recorded or the slice moves to READY_FOR_IMPLEMENTATION.
- **plan.md:575, Freeze sequence step 1 (low).** The step leaves out items the slice says go into the freeze: the list of references to disabled skills (§3), the observed name form and the B snapshot path (§4 and Deviations).
  - Resolution: add these three items to step 1 so the freeze checklist covers everything the slice asks for.
- **slice-02 §5, Modes / Build inputs (low).** The slice implies but does not state that under `b` the driver skips `snapshot_plugin(PLUGIN_SRC, …)` of the installed plugin. If the installed plugin still hashes to `d80803ea`, that call would chmod A's own directory read-only (`c3_driver.py:116-123`).
  - Resolution: state that under `b` the installed plugin is not snapshotted. The listed "B build never writes to the A cache" test should cover this.

RECONCILIATION NOTES:
- Log as deviations from the original proposal:
  - the B approval gate (a separate reference, unset);
  - the `b_digest_status: unfrozen` state;
  - B-aware skill enforcement in both `skill_inventory` and `ProfileWatch`;
  - the `--profile-a-cache` argument.
- The following deviations are already disclosed and correctly carried:
  - A was the installed snapshot `d80803ea`, not `18afc406`;
  - the driver code differs between the A and B runs;
  - the fallback if disabling isn't supported is a new B revision;
  - the B proposal was written after A's outcome was known;
  - the teaching-to-the-test overlap.
- Record in the freeze:
  - the observed skill name form;
  - the B snapshot path;
  - the list of references to the 15 disabled skills;
  - the B inventory receipt path.
- This review is source-only (UNINDEXED). No Scout index was used, so Scout impact and affected-test analyses are unknown, not negative.
