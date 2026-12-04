---
slice: 125-03 -- case-family-expansion
pass: craft
verdict: pass
reviewer: fresh isolated hosted reviewer (model not stated in the coordinator handoff); applied the selected in-worktree pr-review skill, no config override; source-only (tools view/glob/grep, no shell, no Scout, no git); UNINDEXED; usage null
reviewed_at: 2026-12-04T21:23:10Z
prompt_source: review.py pr-review --richer-skill pr-review docs/specs/125-v3-poc/spec.md 125-03 <42 deliverables> + H04 offline-only scope note (checkpoint 08f2c3f3; prompt file docs/specs/125-v3-poc/reviews/.candidates/slice-03-h04-craft-r3-prompt.md, git-ignored)
substrate: shown
applied_skill: pr-review
shown_candidates: [arch-review:high-confidence, independent-review:high-confidence, pr-review:high-confidence, servo:agent-loop:high-confidence, servo:autonomy-readiness:high-confidence, servo:quality-gate:high-confidence, access:speculative, adr-workflow:speculative, aem-author-load-rca:speculative, agent-development:speculative, analyze:speculative, attack-surface-analysis:speculative, breakdown-diagnosis:speculative, breakdown-to-next-report:speculative, bug-fix:speculative, build-dashboard:speculative, build-mcp-app:speculative, build-mcp-server:speculative, build-mcpb:speculative, capture:speculative, cardputer-buddy:speculative, challenge:speculative, ci-review:speculative, clarify:speculative, claude-automation-recommender:speculative, claude-md-improver:speculative, claude-security:speculative, climb:speculative, cmr:speculative, code-health:speculative, command-development:speculative, configure:speculative, content-fidelity:speculative, contracts:speculative, cowork-plugin-customizer:speculative, create-cowork-plugin:speculative, create-viz:speculative, custom-connector:speculative, customer-inquiry-intake:speculative, cutline:speculative, daily-production-report:speculative, data-consolidate:speculative, data-context-extractor:speculative, data-visualization:speculative, design-eval:speculative, design-space-explore:speculative, eval-authoring:speculative, example-command:speculative, example-skill:speculative, explain:speculative, explore-data:speculative, faq:speculative, frame:speculative, frontend-design:speculative, get-content-scrape:speculative, hackathon:speculative, handoff:speculative, hook-development:speculative, hosted:speculative, inspection-to-capa:speculative, install-cli:speculative, local-dev:speculative, m5-onboard:speculative, math-olympiad:speculative, maturity:speculative, mcp-integration:speculative, memory-sync:speculative, migrate:speculative, migrate-to-copilot:speculative, morning-plant-pulse:speculative, name:speculative, ncr-writeup:speculative, office-hours:speculative, onboarding:speculative, orient:speculative, patterns:speculative, playground:speculative, plugin-settings:speculative, plugin-structure:speculative, project-artifact:speculative, quote-build:speculative, receipts:speculative, reframe:speculative, release-check:speculative, release-slate:speculative, rfq-to-quote:speculative, root-cause-capa:speculative, routines:speculative, run-preflight:speculative, scaffold-init:speculative, scope-audit:speculative, scout:speculative, scout-autotune:speculative, scout-bench-create:speculative, scout-memory-init:speculative, scout-pr-review:speculative, scout-scrum-master:speculative, security-review:speculative, servo:edd-suitability:speculative, servo:execution-planner:speculative, servo:heartbeat:speculative, servo:oracle-hook:speculative, servo:scaffold-init:speculative, servo:spec-oracle:speculative, session-report:speculative, shape-release:speculative, siege:speculative, skill-creator:speculative, skill-development:speculative, slice-land:speculative, solo:speculative, spec-workflow:speculative, sql-queries:speculative, statistical-analysis:speculative, steward:speculative, supplier-escape-to-alternate-source:speculative, supplier-quote-request:speculative, tdd-loop:speculative, test-pr-in-dev:speculative, threat-model:speculative, trade-study-report:speculative, validate-data:speculative, vision-elicitation:speculative, webpage-replica:speculative, write-query:speculative, writing-hookify-rules:speculative]
---

**H04 offline-subset craft pass, first record (December 4, 2026).** Scope: the H04-only offline preparation checkpoint on branch `h04-offline-preparation` at `08f2c3f3` (built on `6afc5766`; the compliance round 2 record `00e24339` and the documentation corrections `08f2c3f3` are inside it). This verdict covers that offline subset only. It is not a verdict on all of 125-03. The whole-slice and live acceptance criteria, H01 and H03 are not claimed. It is not live readiness and not the owner's freeze at (b). No box is ticked and the slice stays IN_PROGRESS.

Prompt: `review.py pr-review --richer-skill pr-review docs/specs/125-v3-poc/spec.md 125-03 <42 deliverables>` plus a PUBLIC scope note. The prompt file is `docs/specs/125-v3-poc/reviews/.candidates/slice-03-h04-craft-r3-prompt.md` (git-ignored). Its helper text is byte-identical to a fresh run of that command, which I checked before the prompt was dispatched. The coordinator selected the `pr-review` candidate, a high-confidence candidate that the helper listed. Its path is the in-repo `.claude/skills/pr-review/SKILL.md`, a symlink to jig's own baseline `skills/pr-review/SKILL.md`. No review config override applies, so `record-review` derived the `substrate:` block in the frontmatter from the candidate sidecar.

Reviewer: a fresh, isolated hosted reviewer. The coordinator's handoff did not state its model, so none is recorded. Source-only. Tools were view, glob and grep. It had no shell, no Scout and no index, it ran no git command and no other command, it recomputed no hash, and it opened no `hidden/` path. Usage: `null`.

Result: `pass`, with no blocker and seven nits. The coordinator relayed the complete envelope below as a session artifact (12,456 bytes, sha256 `5ca4b5d56788973b0184ac2ef18c4a4514788cbe2f1fe3f1b977191d997df9bd`). It is recorded here byte for byte, inside the fence. This record changes no source, test or receipt, and it neither fixes nor logs the nits; their disposition belongs to the reconciliation and its deviation log. A later craft round, if any, overwrites this file in place, and git history keeps this round.

### Craft envelope

```
VERDICT: pass

REASONING:
This review covers only the H04 offline increment. It is not a review of 125-03 completion, paid readiness, an evaluator freeze or live readiness. Within that scope, the T3 listing fails safe:
- The structural gate refuses before anything starts.
- The OS proof checks that the sandbox blocks a connection to this machine (loopback). It has two controls: one run with no sandbox and one with a single network permit. Any result it cannot judge, including a timeout, becomes `network-proof-unavailable`.
- A refusal is recorded as `not-run` with the blocker named, and the command exits 2.
- `calibrated` and `ready_for_live` are hard-coded false.

The tests use real counter-controls, which run the same setup without the defect. The receipt and the docs state plainly that property 3 fails in both arms and that no paid pair is valid. There is no blocker. The seven nits are:
- two tests that fail instead of skip when sandbox-exec is missing;
- two instruction fields that reach the receipt unchecked;
- a dead fallback;
- network wording broader than the proof;
- three names or sentences that overgeneralize.

SPECIFIC ISSUES:
- [nit][impl] experiments/v3-poc/test_h04_inventory.py:394-397, :698-703 — These two tests need sandbox-exec but lack `@NEEDS_SANDBOX`. Their classes, NotRun (:356) and HostReport (:678), are unguarded. The guard is applied elsewhere at :410, :559 and :778, and at test_h04_cli_inventory.py:470 and :588. Both tests run the real `run_listing` through RunSpy. Without `/usr/bin/sandbox-exec`, `network_proof` returns `network-proof-unavailable` (h04_inventory.py:279-280) and the record is `not-run`. The first test then fails its "listed" assertion. The second gets a TypeError, because `host_report` returns None (:446-447). This is harmless on the pinned macOS host, which reported zero skips. Fix: add the decorator to those two methods.
- [nit][impl] experiments/v3-poc/h04_inventory.py:437 — `public()` copies the instruction `location` and `type` fields into the receipt verbatim. By contrast:
  - `id` and `label` pass through `_safe` (:415-416);
  - `sourcePath` passes through `_relative` (:419-420);
  - `_parse_instructions` checks `location` and `type` only as optional strings (:347).

  The docstring promises rows "without any machine path" (:424). The CLI is pinned by hash and today's instruction rows are clean (cli-inventory.json:9-24, :185-200), so the risk is low. An enum check or `_safe` would make the promise hold by construction.
- [nit][impl] experiments/v3-poc/h04_inventory.py:449 — In `r["label"] or r["id"]`, the `or r["id"]` branch is dead, because `_parse_instructions` already rejects an empty label (:345).
- [nit][spec] docs/specs/125-v3-poc/tasks.md:195; plan.md:736 — "No network path" claims more than the code proves.
  - **What is proven.** The structural gate knows only socket-level forms (`network*` and `system-socket`, h04_inventory.py:139-144 and :217-234). Its own test accepts a `com.apple.networkd` mach-lookup (test_h04_inventory.py:276-279). The OS proof covers TCP egress to loopback only (:274-302).
  - **What remains open.** The listing profile is the launch profile with only the network forms removed (run_h04_offline.py:256). So it keeps routes that go through system services:
    - the `trustd.agent` and `SecurityServer` lookups (h04_golden/a.sb:59-60);
    - read and exec rights on the Chrome bundle (a.sb:20-21);
    - the LaunchServices and windowserver lookups for Chrome processes (a.sb:24-25), which tasks.md:675 itself marks PARTIAL.
  - **Risk.** Negligible: the binary is pinned, the commands are listing-only, there is no credential and sockets are denied. The property-3 FAIL does not depend on this claim.
  - **Fix.** Scope the wording ("no socket-level network permit; TCP egress OS-denied") and name these routes, or tighten the gate.
- [nit][impl] experiments/v3-poc/test_h04_cli_inventory.py:599 — The test name claims the listing "changes no property status". That holds only for the stand-in CLI, whose skills load from the plugin; the test asserts arm B is UNKNOWN (:617). The real T3 run moved arm B to FAIL on `target-surface-shadows` (cli-inventory.json:403-409). The docstring (:590-591) discloses the stand-in, and shadowing is tested elsewhere (test_h04_inventory.py:719-724, test_h04_audit.py:826). Fix: name the stand-in in the test name.
- [nit][spec] docs/specs/125-v3-poc/plan.md:754 — It says the host lists "the enabled skills of both arms" as copies rooted at the working repository. That overgeneralizes arm B: five of its six enabled skills are rooted there, but `start` loads from the plugin (cli-inventory.json:340-343; `loaded_by_host` is 5 at :391). tasks.md:368 states this precisely, and the FAIL is unaffected.
- [nit][impl] experiments/v3-poc/h04_audit.py:551-552 — The comment says `loaded_by_host` counts the surfaces the host loads from the target. The code actually counts every property-3 "surface" finding, which differs in two ways:
  - The target instruction files the host does list (AGENTS.md and CLAUDE.md, tasks.md:369) are excluded unless `outranks_runtime` (:449).
  - Static-discovery findings (:453-456) would be counted if a caller passed both a host report and a discovery model.

  Today the actual path passes no discovery model (`audit_arm` default at :529; :614). So 20 and 5 are correct and match the precise definition in tasks.md:372. Fix: align the comment and field name with that definition, or count only skill findings that come from the host report.
- [strength][impl] experiments/v3-poc/h04_inventory.py:245-263, :367-372 — The gate runs first. It uses closed sets of codes (:29-34) in a fixed order. A malformed plan is refused on its own (:248-249), and an exception while building the plan counts as a blocker, never a pass (:253-262).
- [strength][impl] experiments/v3-poc/h04_inventory.py:274-302 — The OS proof is a controlled experiment. It runs an unsandboxed control (:292), then a control with one network permit, which separates a missing permit from a missing exec or read right (:293-298), then the actual denial (:299). Each of these becomes `network-proof-unavailable`, never a pass (:279-280, :288-289, :300-301):
  - a missing sandbox-exec;
  - a failed bind;
  - a failed control;
  - a timeout or a missing binary (both return exit None, common.py:133 and :138-144).
- [strength][impl] experiments/v3-poc/h04_inventory.py:147-196 — Three checks make "no prompt, no credential" structural rather than a convention:
  - `strip_network` parses profile forms instead of grepping text;
  - listing commands must match exact argv lists;
  - the closed environment never reads the host environment and is checked for credentials.

  The test at test_h04_inventory.py:270-279 confirms five permit spellings are blocked and four non-permits are allowed.
- [strength][impl] experiments/v3-poc/h04_inventory.py:374-402, :451 — An unreadable settings file counts as a conflict, the working directory is hashed before and after the listing, and no raw output is kept. `host_report` always reports `complete: False`, so a listing can add a shadowing finding but can never make property 3 PASS.
- [strength][impl] experiments/v3-poc/run_h04_offline.py:243-256, :275-326 — The plan carries paths and profile text only, never the launch environment or argv values. The output directory is checked before any work (:289-293). On an exception the command records only the error type, exits 2 and writes no receipt (:303-309). The two flags are hard-coded false (:314), and any listing problem gives exit 2 (:326).
- [strength][impl] experiments/v3-poc/test_h04_inventory.py:356-392 — Each blocker is refused on its own, with zero processes started ("not even the probes", :367) and nothing written. Attempts to slip a prompt or a credential in are refused before anything starts (:383-392).
- [strength][impl] experiments/v3-poc/test_h04_cli_inventory.py:378-424, :470-550, :619-621 — Coverage includes:
  - the exit-code matrix;
  - a failure path that records only the error type and writes no receipt;
  - refusal of an outside directory, and an unwritable receipt directory;
  - no machine path in the receipt or the output;
  - the real runner: a closed environment with no token, proxy, prompt or model flag (:499, :515), and refusal before any process starts (:541, :550);
  - both flags false and no `audit.json` written.
- [strength][impl] experiments/v3-poc/test_h04_inventory.py:706-734; test_h04_audit.py:751-754, :826 — The shadowing test has a disabled-skill counter-control (:723). A listing alone leaves property 3 UNKNOWN and the audit BLOCKED. The receipt label follows the input. A listing can add a finding but never a PASS or a ready flag.
- [strength][impl] experiments/v3-poc/h04_audit.py:550-552 — `host_loading` distinguishes unobserved, observed and partial. `loaded_by_host` is null, not 0, when nothing was observed, which backs the honest 0→null change in `audit.json` (tasks.md:580).
- [strength][spec] docs/specs/125-v3-poc/evidence/h04/cli-inventory.json:362-422 — The receipt shows property 3 FAIL in both arms, `AUDIT: BLOCKED`, both flags false, and the label "offline zero-model listing; not a model result".
- [strength][spec] docs/specs/125-v3-poc/tasks.md:366-372, :580-581, :606, :614 — The handoff is honest:
  - the static audit and the host listing stay separate receipts;
  - the arm-B five-of-six detail is precise (:368);
  - the pair stays invalid "on two grounds", and no remedy is implemented;
  - the 0→null change is explained, with the original receipt kept in `9779b420`;
  - reds that were never witnessed are not relabelled;
  - "Not claimed" ticks no box.

  tasks.md:628 and :630 disclose the unauthorized pipx/ruff fetch and the `h04_norm.py` docstring drift. red-green.md:31 attributes the 461-test run to the parent.

RECONCILIATION NOTES:
- **Two logged items: dispositions confirmed, not re-reported.**
  - The `h04_norm.py` docstring drift (tasks.md:630). Deferring a docstring-only edit, so that the executed 461-test run still describes these bytes, is reasonable.
  - The route scan reads `.md` files only (h04_audit.py:410-420, `rglob` at :413; logged at plan.md:752). It cannot create a false PASS: property 3 is FAIL in both arms, and the unobserved codes remain.
- **Deviation-log candidates.** These are nits 1-7 and their suggested fixes.
  - The doc-only fixes (nits 4 and 6) can land now.
  - The source and test fixes (nits 1, 2, 3, 5 and 7) should land with the next executed run, so the recorded 461-test result keeps describing the bytes it ran on.
  - No fix touches the frozen A/B bytes or the historical receipts.
- **Outcome preservation.** The FAIL in both arms, `AUDIT: BLOCKED` and "no valid paid pair" are the honest offline result. Nothing here treats them as a defect or asks for them to change.
- **Reported to me, not witnessed by me.**
  - 461 public tests OK with zero skips at `08fa0f66` (the parent's run; tasks.md:577, red-green.md:31);
  - the trusted suite's 297 OK;
  - T6: 37/37 roles matched and 103 probes (tasks.md:579);
  - the three T3 runs and the byte-identical re-run;
  - every hash;
  - compliance round 2 (tasks.md:238);
  - the lint counts (tasks.md:628);
  - the operator's ongoing T6 witnessing (not my evidence until it is documented).
- **My own static checks, by reading only.**
  - A count of `def test_` functions matches 461. This is a count, not a test run.
  - 37 roles and 103 probes agree across the documents.
  - The skill counts in tasks.md:367-368 and :581 match the receipt.
  - The hash strings are identical across documents. I compared the strings only; I recomputed nothing.
- **Tools and limits.**
  - I used only view, glob and grep, applying the in-worktree `.claude/skills/pr-review/SKILL.md` that the prompt selected, with no config override.
  - The review was source-only and UNINDEXED (no Scout).
  - Not run: any test, CLI, validator, health.py, model, credential, provider or candidate path, and no git command. No hash was recomputed.
  - Not accessed: any `hidden/` path, the main checkout, other worktrees, later history, subagents or the network. No file was written.
  - Not read in full: test_h04_offline.py, test_h04_seam.py (grepped only), h04_audit.py:130-220, export_h04.py, h04_launch.py, h04_seam.py, h04_golden/b.sb and the other evidence JSON files.
- usage: null
```
