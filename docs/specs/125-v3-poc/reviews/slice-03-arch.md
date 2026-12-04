---
slice: 125-03 -- case-family-expansion
pass: arch
verdict: pass
reviewer: fresh isolated hosted reviewer (model not stated in the coordinator handoff); applied the selected in-worktree arch-review skill, no config override; source-only (tools view/glob/grep, no shell, no Scout, no git); UNINDEXED; usage null
reviewed_at: 2026-12-04T21:25:08Z
prompt_source: review.py arch-review --richer-skill arch-review docs/specs/125-v3-poc/spec.md 125-03 <42 deliverables> + H04 offline-only scope note (checkpoint 08f2c3f3; prompt file docs/specs/125-v3-poc/reviews/.candidates/slice-03-h04-arch-r3-prompt.md, git-ignored)
substrate: shown
applied_skill: arch-review
shown_candidates: [arch-review:high-confidence, access:speculative, adr-workflow:speculative, aem-author-load-rca:speculative, agent-development:speculative, analyze:speculative, attack-surface-analysis:speculative, breakdown-diagnosis:speculative, breakdown-to-next-report:speculative, bug-fix:speculative, build-dashboard:speculative, build-mcp-app:speculative, build-mcp-server:speculative, build-mcpb:speculative, capture:speculative, cardputer-buddy:speculative, challenge:speculative, ci-review:speculative, clarify:speculative, claude-automation-recommender:speculative, claude-md-improver:speculative, claude-security:speculative, climb:speculative, cmr:speculative, code-health:speculative, command-development:speculative, configure:speculative, content-fidelity:speculative, contracts:speculative, cowork-plugin-customizer:speculative, create-cowork-plugin:speculative, create-viz:speculative, custom-connector:speculative, customer-inquiry-intake:speculative, cutline:speculative, daily-production-report:speculative, data-consolidate:speculative, data-context-extractor:speculative, data-visualization:speculative, design-eval:speculative, design-space-explore:speculative, eval-authoring:speculative, example-command:speculative, example-skill:speculative, explain:speculative, explore-data:speculative, faq:speculative, frame:speculative, frontend-design:speculative, get-content-scrape:speculative, hackathon:speculative, handoff:speculative, hook-development:speculative, hosted:speculative, independent-review:speculative, inspection-to-capa:speculative, install-cli:speculative, local-dev:speculative, m5-onboard:speculative, math-olympiad:speculative, maturity:speculative, mcp-integration:speculative, memory-sync:speculative, migrate:speculative, migrate-to-copilot:speculative, morning-plant-pulse:speculative, name:speculative, ncr-writeup:speculative, office-hours:speculative, onboarding:speculative, orient:speculative, patterns:speculative, playground:speculative, plugin-settings:speculative, plugin-structure:speculative, pr-review:speculative, project-artifact:speculative, quote-build:speculative, receipts:speculative, reframe:speculative, release-check:speculative, release-slate:speculative, rfq-to-quote:speculative, root-cause-capa:speculative, routines:speculative, run-preflight:speculative, scaffold-init:speculative, scope-audit:speculative, scout:speculative, scout-autotune:speculative, scout-bench-create:speculative, scout-memory-init:speculative, scout-pr-review:speculative, scout-scrum-master:speculative, security-review:speculative, servo:agent-loop:speculative, servo:autonomy-readiness:speculative, servo:edd-suitability:speculative, servo:execution-planner:speculative, servo:heartbeat:speculative, servo:oracle-hook:speculative, servo:quality-gate:speculative, servo:scaffold-init:speculative, servo:spec-oracle:speculative, session-report:speculative, shape-release:speculative, siege:speculative, skill-creator:speculative, skill-development:speculative, slice-land:speculative, solo:speculative, spec-workflow:speculative, sql-queries:speculative, statistical-analysis:speculative, steward:speculative, supplier-escape-to-alternate-source:speculative, supplier-quote-request:speculative, tdd-loop:speculative, test-pr-in-dev:speculative, threat-model:speculative, trade-study-report:speculative, validate-data:speculative, vision-elicitation:speculative, webpage-replica:speculative, write-query:speculative, writing-hookify-rules:speculative]
---

**H04 offline-subset arch pass, first record (December 4, 2026).** Scope: the H04-only offline preparation checkpoint on branch `h04-offline-preparation` at `08f2c3f3` (built on `6afc5766`; the compliance round 2 record `00e24339` and the documentation corrections `08f2c3f3` are inside it). This verdict covers that offline subset only. It is not a verdict on all of 125-03. The whole-slice and live acceptance criteria, H01 and H03 are not claimed. It is not live readiness, not a permit approval and not the owner's freeze at (b). No box is ticked and the slice stays IN_PROGRESS.

Prompt: `review.py arch-review --richer-skill arch-review docs/specs/125-v3-poc/spec.md 125-03 <42 deliverables>` plus a PUBLIC scope note. The prompt file is `docs/specs/125-v3-poc/reviews/.candidates/slice-03-h04-arch-r3-prompt.md` (git-ignored). Its helper text is byte-identical to a fresh run of that command, which I checked before the prompt was dispatched. The coordinator selected the `arch-review` candidate, the only candidate in the high-confidence tier of this pass. Its path is the in-repo `.claude/skills/arch-review/SKILL.md`, a symlink to jig's own baseline `skills/arch-review/SKILL.md`. No review config override applies, so `record-review` derived the `substrate:` block in the frontmatter from the candidate sidecar.

Reviewer: a fresh, isolated hosted reviewer. The coordinator's handoff did not state its model, so none is recorded. Source-only. Tools were view, glob and grep. It had no shell, no Scout and no index, it ran nothing, it recomputed no hash, and it opened no `hidden/` path (it saw hidden path strings only in `.gitleaksignore` and in a constant of `export_h04.py`). Its instructions relayed the fresh trusted operator's T6 result, and the envelope says it treats that result as not its own evidence and not an approval. Usage: `null`.

Result: `pass`, with no architectural blocker, no new owner escalation and six nits. The coordinator relayed the complete envelope below as a session artifact (16,358 bytes, sha256 `68dcd4e994fb6ae8bd60f214b10a4cbeb79e8f96d803f5ad701cbc521c213b31`). It is recorded here byte for byte and unfenced, so that its `round:` line, the last line of its REASONING, stays a line of its own where a later round reads it. This record changes no source, test or receipt, and it neither fixes nor logs the nits. Their disposition belongs to the reconciliation and its deviation log. A later arch round, if any, overwrites this file in place, and git history keeps this round.

Verdict, verbatim:

VERDICT: pass

REASONING:
The H04 offline path is architecturally sound and honestly recorded within its stated scope. That scope is one H04-only offline checkpoint, not 125-03 completion, paid readiness, the (b) freeze or an outcome comparison. The live dispatch can only refuse. The zero-model listing (T3) runs only behind a fail-closed gate with a structural check and an OS-level network check. The audit is a recorded datum that never reports ready. The Python and git permits apply equally to both arms, are compared exactly against the goldens and are disclosed. The failed readiness is recorded as observed, with the original receipt kept and the observation limits named:
- Property 3 fails in both arms because enabled skills resolve to the target repository's own copies (target-source skill shadowing).
- Arm A also keeps three working-directory-relative `migrate` routes into the target.

Stop rules tasks.md:557–558 and pending decision (h) already cover this outcome, so there is no new owner-only decision and no architectural blocker. Six nits remain. The most useful one is that (h)'s documented candidates do not address the shadowing ground. None of the nits can unlock a live path.
round: 1 · open: none · searched: h04_seam.py:36, h04_inventory.py:147, h04_inventory.py:189, h04_inventory.py:200, h04_inventory.py:245, h04_inventory.py:274, h04_inventory.py:361, h04_audit.py:451, h04_audit.py:577, run_h04_offline.py:152, run_h04_offline.py:254, h04_launch.py:208, h04_launch.py:219, export_h04.py:146, export_h04.py:305, test_h04_export.py:411, test_h04_inventory.py:278, test_h04_inventory.py:802, h04_golden/a.sb:21, h04_golden/a.sb:59, c3_driver.py:81, c3_driver.py:250, tasks.md:355, tasks.md:366, tasks.md:558, tasks.md:570, tasks.md:620, tasks.md:629, tasks.md:675, .gitleaksignore:5

SPECIFIC ISSUES:
- [strength][impl] experiments/v3-poc/h04_seam.py:36 — `dispatch_live` can only refuse. `H04_APPROVAL_REF` is `None` (25), and `main` returns 2 on every path (46–54). No code path in this checkpoint can start a live H04 dispatch.
- [strength][impl] experiments/v3-poc/h04_inventory.py:245 — T3 runs only behind a fail-closed gate with two independent layers.
  - Structural (245, 217): the plan, argv and environment are closed. The profile must be `(deny default)` with no allow-default, no import and no network permit.
  - OS level (274): a loopback connect must be denied under the derived profile. Two positive controls must succeed: the same connect unsandboxed, and the same profile with a network permit added. So the denial comes from the missing permit, not from a missing exec or read permission.
  - A probe whose result can't be judged gives `network-proof-unavailable`, never a pass. `run_listing` (361) treats a settings-read error as a conflict.
- [strength][impl] experiments/v3-poc/run_h04_offline.py:254 — The listing plan is closed data, and the caller binds its CLI pin from `c3_driver.PIN_CLI`. The receipt hard-codes `calibrated` and `ready_for_live` to false (314–315). The command prints `LIVE: BLOCKED`.
- [strength][impl] experiments/v3-poc/h04_audit.py:451 — A host report is never complete, so it can never make property 3 PASS, and `ready_for_live` is always false (577). `loaded_by_host: null` (not observed) stays distinct from 0 (tasks.md:580, 619).
- [strength][impl] experiments/v3-poc/h04_launch.py:208 — The case permits are passed as `extra_permits` to the unmodified shared `worker_profile_for`. The golden comparison (219) and the A/B comparison (254) are exact. The record reports that the shared driver was not edited (tasks.md:586, 594).
- [strength][spec] docs/specs/125-v3-poc/tasks.md:366 — The T3 outcome is reported as observed:
  - property 3 FAIL in both arms, with B's move from UNKNOWN to FAIL stated;
  - the original static receipt `9779b420` kept beside the regenerated one;
  - the observation limits named: no agent, hook, dispatch or account settings, and the report is never complete (372);
  - "proposes no remedy … and implements none".
- [strength][impl] experiments/v3-poc/test_h04_route_levers.py:98 — The lever characterization can fail: it asserts that the real launch conforms and routes. tasks.md:349 names the two cells it pins only loosely.
- [strength][impl] experiments/v3-poc/test_h04_offline.py:481 — Source-text scans enforce the module boundaries in tests rather than in prose; the same scans are at test_h04_seam.py:510 and test_h04_inventory.py:802.
  - The runner and the seam name no credential, network, launch, grader or trusted-path code.
  - The runner offers no live, approval, prompt or token flag.
  - The inventory library reads no ambient environment (`os.environ` and `getenv` are forbidden) and names no driver or launch module.
- [strength][impl] .gitleaksignore:5 — The exclusion is one `path:rule:line` fingerprint with its rationale (lines 1–4). The record reports it was committed alone, that a synthetic token still fails the scan, and that no `--no-verify` was used (tasks.md:592). A global fingerprint is the only form a staged pre-commit scan can match. Residual risk: a future real finding at that same file and line would be masked. That is separate from the line drift the record already names.
- [strength][impl] experiments/v3-poc/run_h04_offline.py:275 — Leanness: the change is experiment-local modules plus one `--cli-inventory` flag on the existing runner. Stop rule tasks.md:559 requires the T3 gate's machinery. I found no speculative abstraction.
- [nit][spec] docs/specs/125-v3-poc/tasks.md:570 — Nothing in the record analyzes a remedy for the second ground, `target-surface-shadows` (366–368).
  - (h)'s documented candidates (a per-arm `JIG_ROOT`, a zero-model session-start probe) address SessionStart only. The lever table (351–360) predates T3 and measures routes only.
  - Missed lever class: a host-level control on the pinned CLI, keyed by skill source, over project-skill discovery or precedence. It could be a flag, an env var, a run-home config key or a source-keyed disable. `COPILOT_PLUGIN_DIR_ONLY=true` is already set (c3_driver.py:250) and is not that control.
  - Such a control would keep the frozen A/B bytes, the target, the export, the request and the validation contract, applied to both arms. It can be checked zero-model with the T3 listing, which shows each skill's source.
  - It changes the launch golden, so it is an (h) candidate, not a conforming correction.
  - It cannot cure A's three cwd-relative `migrate` commands (362). The working-directory lever (355) removes that route, but whether it also clears the host-listed shadowing is unmeasured, because T3 ran only on the real launch. Even a combination may only reach UNKNOWN (570, 372).
  - Suggestion: add one sentence to (h) so the owner sees this when choosing between (h) and a stop. Nothing to implement or approve now.
- [nit][impl] experiments/v3-poc/h04_inventory.py:147 — The no-network and no-credential proof covers network permits (structural) and a loopback connect (OS). It does not cover paths through system services such as the TLS or keychain services.
  - `strip_network` keeps every non-network rule of the launch profile. That includes the `com.apple.trustd.agent` and `com.apple.SecurityServer` lookups (golden a.sb:59–60, from c3_driver.py:81–82). It also includes the H02 Chrome fragment: exec of the Chrome bundle (a.sb:21) and a LaunchServices lookup scoped to Chrome (a.sb:25). tasks.md:675 records that LaunchServices hand-off as only PARTIAL.
  - The structural gate deliberately treats service lookups as non-network (test_h04_inventory.py:278).
  - `_credential_free` (189) checks the closed environment only, while SecurityServer, the keychain service, stays reachable.
  - This is theoretical for a prompt-free, model-free `skill list` / `instruction list`. It doesn't affect the recorded result, which comes from the listing output. "No network permit at all" (tasks.md:366) is true of permits.
  - Remedy: record the limit beside tasks.md:366/559. Or, before any further T3 run, derive the listing profile without those rules and confirm the listing still completes.
- [nit][impl] experiments/v3-poc/h04_inventory.py:204 — The gate trusts its caller for two inputs:
  - `_is_the_pinned_cli` (237) compares the binary with the plan's own `cli_sha256`;
  - `_directory` (200) checks that a directory is absolute and exists, not that it lies under the run base.

  A plan naming a real `~/.copilot` as `copilot_home` would pass. The unsandboxed settings write (383) would then land there, unless existing content differs, in which case a conflict refuses. The only caller binds both inputs (run_h04_offline.py:254). The module shape deliberately forbids naming `c3_driver` (test_h04_inventory.py:802). Risk is low. Remedy: confine the plan's directories under its base (no import needed), and document the pin as a caller contract.
- [nit][impl] experiments/v3-poc/run_h04_offline.py:152 — The runner checks `calibration.json` for format only (`_defect`, 91–117).
  - After a trusted edit, a stale summary would still print `EVALUATOR: BUILT` and `CONTROLS: BUILT`. Nothing binds the summary to the built hashes before (b) (tasks.md:471).
  - A missing summary gives PENDING with exit 0. An unusable one gives UNUSABLE with exit 2.
  - It can't unlock anything. The reported byte-equal T6 re-run suggests the committed summary is current.
  - Remedy: name staleness as a limit in the T2 row, or print the summary's recorded hashes next to the labels.
- [nit][spec] docs/specs/125-v3-poc/tasks.md:470 — "Never import the trusted path" is true, but a public test run does read evaluator-only files.
  - The pin-gated LivePins test (test_h04_export.py:395–414; `leak_check` call at 411) uses the default `HIDDEN_SOURCES` (export_h04.py:42–43). So a public `test_h04*` run reads two evaluator-only hidden documents in-process and prints none of their content (export_h04.py:200). T1's reported "zero skips" implies this happened in the 461-test run.
  - It fits "never import the trusted path", but not a broader "never touch" reading.
  - A checkout that has the pins but not those files fails with `hidden-source-unavailable` (export_h04.py:213).
  - Remedy: narrow the wording to what holds (never imports or prints trusted content). Don't weaken the test.
- [nit][impl] experiments/v3-poc/export_h04.py:146 — `export()` never runs `leak_check`; only the CLI `main` does (305).
  - Library callers take unchecked trees: h04_seam.py:92, h04_audit.py:600, h04_validate.py:172 and test_h04_route_levers.py:74.
  - That is fine offline, because no candidate sees those trees. But the H3 invariant (tasks.md:424) then holds only at the CLI.
  - Record as a precondition: any future accepting branch must leak-check the exact tree it launches. The git permit's safety depends on that tree having no remote, alternates or later history.

RECONCILIATION NOTES:
Summary:
- What the checkpoint builds (offline only):
  - a faithful export;
  - a launch builder compared byte-for-byte against goldens;
  - a static runtime-resolution audit that reports a datum and never readiness;
  - a live seam that only refuses;
  - a gated zero-model CLI listing (T3).
- It keeps the frozen A/B profiles. That is reported in the Immutables row (tasks.md:594); I did not recompute it.
- It honestly records a failed isolation outcome:
  - both arms fail property 3 because enabled skills resolve to the target repository's own copies;
  - arm A also runs the target's helper through three cwd-relative commands.
- The separation boundaries are explicit and fail closed: public/trusted, offline/live, structural/OS proof, and static/host-observed receipts.
- This pass covers this offline checkpoint only. It is not REVIEWED, live readiness, a permit approval or the owner's (b) freeze.

Concern dispositions:
- Python permit (h04_launch.py:37, 150): needed by the case and equal for both arms. It is also what makes A's route harmful, as lever row tasks.md:356 discloses. Accept as disclosed.
- Git permit (h04_launch.py:171, 184; `git=True`):
  - It is a sound, disclosed, equal-for-both proposal, pending under (a) (tasks.md:563, 621).
  - Git-denied validation is BLOCKED in both arms (tasks.md:582), so without the permit every outcome would measure the environment.
  - Its safety depends on the export's history-freedom (tasks.md:424; see the last nit).
  - This review assesses the proposal's architecture only. It does not approve it.
- `.md`-only route scan (h04_audit.py:414): already logged (tasks.md:629). It cannot give a false PASS while the host report is never complete (h04_audit.py:451). Reopen it if a complete host report ever becomes possible.
- `<ANC>` run collapse (h04_norm.py:106):
  - Already disclosed as a proposed reviewed edit (tasks.md:620), with the docstring nit logged (tasks.md:630).
  - I agree it is bounded. It affects only `file-read-metadata` literals over a closed ancestor set (golden a.sb/b.sb:34, 36). Any new or widened read, write, exec or network rule still differs from the golden.
  - Accept as bounded. The decision stays with the owner and setup reviewers.
- Exit semantics: T2 and T3 exiting 0 alongside `AUDIT: BLOCKED` is coherent. The audit is a datum, and the seam refuses on its own. Exit precedence is 2, 1, 3, 0 (tasks.md:372, 618). No future gate should key on the T2/T3 exit code.
- `.gitleaksignore`: the narrowest scope available. It is path-only and outside the export, which is built from pinned objects only (tasks.md:424).
- Carry-forward for any live H04 launch:
  - The unmodified shared worker profile brings the H02 Chrome fragment into H04 (golden a.sb:17–33). That includes the Chrome-scoped LaunchServices lookup that tasks.md:675 records as only PARTIAL.
  - It applies equally to both arms and has no effect offline. H04 needs no browser, so the arch review under (a) or (h) should weigh it.
- Closeout `pipx` fetch (tasks.md:628): a disclosed process deviation, not an architecture issue of the offline path.
- Leanness: no YAGNI and nothing to remove. The modules are experiment-local, there is one flag, and the receipts are separated by role. tasks.md:559 requires the T3 gate.

Open questions (not escalations; (h) already holds the decision):
1. Both grounds remain, and hook dispatch can't be observed offline (tasks.md:570, 601). Should the record recommend stopping with the evidence (tasks.md:558) as the default at (h), unless a shadowing control is found?
2. Does the pinned CLI 1.0.115-7 (c3_driver.py:62) expose a control, keyed by skill source, over project-skill discovery or precedence? A zero-model T3 listing could answer this without a model.
3. Should the host precedence finding go into docs/inbox.md as a Copilot-host product signal (spec 113)? The finding: a project copy outranks a same-name plugin copy (tasks.md:368).

Review conditions:
- Tools and status:
  - view, glob and grep only; source-only and UNINDEXED (no Scout).
  - I applied the arch-review skill by reading `.claude/skills/arch-review/SKILL.md` (a symlink to `skills/arch-review/SKILL.md`). No skill tool and no config override.
  - I read tests at the cited anchors and for structure, not line by line.
- What I did not do:
  - ran nothing: no T1/T2/T3/T6, validator, `health.py`, tests, listing CLI, model, provider, credential, candidate or live dispatch;
  - recomputed no hash and wrote no file.
- Reported by others, not my evidence:
  - T1: 461 tests OK, zero skips, at `08fa0f66` (tasks.md:577);
  - trusted: 297 tests (578);
  - T6: 37/37 controls, 103 probes, 0 failed (579);
  - `audit.json` sha `bea21e54…` (580);
  - T3 receipt `4d236dc0…` and its byte-identical re-run (581, 366);
  - immutables and profile digests equal (594);
  - no shared-driver edit (586);
  - pre-commit scan facts (592).
- The fresh trusted operator's T6 re-run was relayed in my instructions: 37/37, 103 probes, 0 failures, exit 0, byte-equal summary. It is not my evidence and not an approval.
- I did not check HEAD or inspect any concurrent record-only craft-envelope commit. The tasks.md text I read still says the public craft and arch reviews had not run (tasks.md:611).
- I opened no `hidden/` path. I saw hidden path strings only in `.gitleaksignore` and `HIDDEN_SOURCES`.
- usage: null
