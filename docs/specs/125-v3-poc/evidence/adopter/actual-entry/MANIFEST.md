# Adopter actual-entry controls (December 7, 2026)

Offline only. No model call, no credential lookup, no provider request, no candidate run, no judge run, no paid smoke. Every control used a fake credential, an inert local upstream and a generated stand-in CLI. The one real use of the native CLI is a provider-free discovery probe under a deny-default profile (no task, no credential, no network rule). Hosted preparation and review usage is unknown (`null`). It was never measured, so it appears as `null` and never as zero, and no native counter includes it.

The end-to-end comparison is not complete. The real CLI has never run a task under this entry, so the first real launch will be the first time this profile, the proxy and the real CLI meet. Fresh independent review of the entry (S2) has not happened. Nothing here edits a historical 125-03 record, a frozen profile, the target input, `docs/conventions.md` or any H04 material.

## Correction round 1 (December 7, 2026, PT)

Fresh independent compliance round 1 on `571a555` found four blockers ([`reviews/compliance-r1.md`](reviews/compliance-r1.md)). A correction round fixed them test-first and closed four interfaces that this manifest lists as open. The record, the red and green logs, the probes and the real taskless receipts are in [`corrections-r1/README.md`](corrections-r1/README.md). Where this manifest and that README disagree, the README is current. The text below is the original round and stays as written. Bracketed notes mark what the correction changed.

- Final tree: 220 adopter tests OK (119 below), the 42-test selector OK with none skipped, 0 diff lines in the backend files. The module and both test files changed, so the line counts and hashes under "What is here" describe the earlier tree.
- Still true: no candidate or judge has run, the real CLI has never run a task under the entry, nothing made a provider call or looked up a credential, and hosted preparation and review cost is `null`. Fresh compliance round 2, craft review and architecture review have not run.

## Correction round 2 (December 7, 2026, PT)

Fresh independent compliance round 2 on `8afbe400` passed ([`reviews/compliance-r2.md`](reviews/compliance-r2.md)). Before the craft and architecture reviews, the repository lint found 1331 diagnostics in the three entry files. A lint-only round cleared them with `ruff format` and targeted edits, with no behavior change. The record, the raw logs, the probes and the coordinator's two raw logs are in [`corrections-r2/README.md`](corrections-r2/README.md). Where this manifest and that README disagree, the README is current.

- Final tree: lint 0 with the coordinator's exact command, and the combined 262-test selector passed once (380.138 s, none skipped). 0 diff lines in the backend files. The module and both test files changed again, so the line counts and hashes under "What is here" describe an earlier tree. The current ones are in `corrections-r2/README.md`.
- Still true: no candidate or judge has run, the real CLI has never run a task under the entry, nothing made a provider call or looked up a credential, and hosted preparation and review cost is `null`. Fresh craft review and architecture review have not run.

## Correction round 3 (December 7, 2026, PT)

Fresh independent craft round 1 on `910fbe74` returned needs-changes with one HIGH blocker ([`reviews/craft-r1.md`](reviews/craft-r1.md)): the native-check profile resolved the retained, candidate-controlled `node_modules`, so a retained `node_modules -> /` produced `(allow process-exec* (subpath "/"))`. A narrow round fixed it test-first: `build_profile` refuses a dependency root that does not resolve strictly inside the working copy (gate `dependency-root`), before any grant text exists. The record, the selectors, the raw logs and `INDEX.json` are in [`corrections-r3/README.md`](corrections-r3/README.md). Where this manifest and that README disagree, the README is current.

- Final tree: 8 new tests, red on the unfixed source and green on the fix. The 15 directly affected classes (129 tests) and the 3 changed classes on the final tree (40 tests) pass with none skipped. Lint is 0 and 3 files are formatted. 0 diff lines in the backend files. The module and both test files changed again, so the line counts and hashes under "What is here" describe an earlier tree. The current ones are in `corrections-r3/README.md`. The combined selector now counts 270 tests and was not rerun.
- Still true: no candidate or judge has run, the real CLI has never run a task under the entry, nothing made a provider call or looked up a credential, and hosted preparation and review cost is `null`. Fresh craft round 2 and architecture review have not run.

## What is here

- `experiments/v3-poc/adopter_execution.py` (1960 lines, sha256 `3681bdc292a7be14d958616a1a7ea288f4d784857b9b4876f6b7aaac8d88140b`): the entry. `test_adopter_execution.py` (1337 lines, 71 tests, sha256 `d39ff913...78d2b`) and `test_adopter_execution_runs.py` (715 lines, 48 tests, sha256 `d88ddfa5...0873f`) are its controls. [Correction round 1 changed all three files. The current line counts, test counts and hashes are in `corrections-r1/README.md`.]
- `probe-A.json`, `probe-B.json`: the real provider-free probe per arm, run on the final module. `superseded/` keeps five earlier probe records (reasons below).
- `real-input-actual-profile.json`: the entry's candidate profile run for real on the real common input and both real frozen snapshots.
- `offline-control-receipts/` (45 receipts) with `receipts-index.json` (bytes and sha256 per file), and `offline-control-summary.json` from `summarize_offline_receipts.py` (11 mechanical checks, all pass).
- `logs/` (17 numbered run logs and 21 flake-loop logs) with `logs-index.json`. The `.log` files are tracked with `git add -f` because the operator's global ignore hides them, as in `../launch-repair/`. Nothing in `logs/` failed `git diff --cached --check`, so no archive was needed.
- `cli-help.txt`: `--help` of `prepare`, `probe`, `candidate` and `judge`. [Correction round 1 adds `probe-judge` and `native-checks`.]
- `corrections-r1/`: the correction round. `README.md` (record), `SELECTORS.md`, 31 raw logs (two stored byte for byte in `logs/whitespace-raw-logs.tar` because a line in each ends with a space), 6 real taskless receipts, the feasibility probes and `INDEX.json` (bytes and sha256 of every file).
- `corrections-r2/`: the lint round. `README.md` (record), `SELECTORS.md`, the coordinator's two raw logs, 28 run logs, 5 probes and `INDEX.json` (bytes and sha256 of every file except itself).
- `corrections-r3/`: the dependency-root round. `README.md` (record), `SELECTORS.md`, 23 run logs (two stored byte for byte in `logs/whitespace-raw-logs.tar` because lines in them end with a space) and `INDEX.json` (bytes and sha256 of every file except itself).

## Commands and results (final tree)

| # | Command | When (UTC, 2026-12-07) | Result | Log |
|---|---|---|---|---|
| 1 | `python3 -B -m unittest discover -s experiments/v3-poc -p 'test_adopter_execution*.py'` | 23:00:05 to 23:03:42 | 119 OK in 215.7 s (71 + 48), 0 ResourceWarnings | `logs/15` |
| 2 | `V3POC_A_SNAPSHOT=<effective-waddle .cache/jig-plugin-d80803ea045b> PYTHONPATH=experiments/v3-poc python3 -B -m unittest -v test_adopter_launch test_q5_driver.Launch test_q5_driver.Snapshot test_q5_driver.Identity test_q5_driver.EndpointScope test_q5_driver.Parsing test_q5_driver.Proxy` | 23:03:51 to 23:04:03 | 42 OK, none skipped | `logs/16` |
| 3 | `cd experiments/v3-poc && V3POC_ENTRY_RECEIPTS=<dir> python3 -B -m unittest -v test_adopter_execution.RealInputTests test_adopter_execution_runs` | 23:04:07 to 23:07:38 | 53 OK in 210.3 s (5 real-input + 48 end-to-end), 0 skipped, 46 JSON records saved | `logs/17` |

These three commands ran on the tree before correction round 1. The correction round re-ran commands 1 and 2 on its final tree: 220 OK and 42 OK with none skipped (`corrections-r1/logs/25` and `24`).

Command 3 is a separate run of 53 of command 1's 119 tests with receipt saving turned on. The pre-run record in `tasks.md` said the receipts would come from command 1. They did not, because command 1 runs without the environment variable. The first attempt at command 3 failed on a usage error (`-v` placed before `discover`, exit 2, no test ran, `logs/09`). The corrected attempt is `logs/10` (48 OK) and the final one is `logs/17`.

The 196-test legacy suite has 36 missing-H02-cache errors. It was not run as a gate and is not reported green.

## TDD record

Tests were written before the module existed.

1. Red, 20:47:41Z (`logs/01`): 109 tests found, 109 failed with "adopter_execution is not importable yet". This red shows discovery is not empty and nothing passes without the module. It does not show that each assertion can fail.
2. First greens: file 1 alone ran 64 tests with 3 errors (`logs/02`, a watch created too late in the module, fixed). File 2 alone ran 46 tests with 1 failure (`logs/03`): `OperatorInterruptTests.test_sigterm_stops_the_run_and_cleans_up`, "pid 48934 survived the run".
3. The survivor, observed once. Two things were wrong. The interrupt tests fired a fixed 2.5 s timer that raced a 2 to 4 s pre-claim staging window (a test bug, `flake-loops/d2.log`), so they now signal after the stand-in CLI writes a ready file. The survivor itself has a hypothesis, not a proof: the cleanup loop accepted a single quiet pass while a detached child was between fork and exec. The module now needs two consecutive quiet passes, and an unreadable `ps` is never quiet. After that, repeated loops of the interrupt, wall-clock and cleanup tests (`flake-loops/` d1, e1 to e8, f1 to f5 and g1 to g6, with 2, 3 and 10 tests each) passed with no survivor, and so did three full runs (`logs/04`, `logs/05`, `logs/15`). That is an observed absence. The root cause is unproven.
4. Behavioural red witnesses on late hardening, by temporarily reverting the module and restoring it byte-for-byte (checked with `cmp` against a saved copy): 7 tests ran and 3 failed (`logs/06`: unreadable `ps`, settle loop, claim without receipt as unknown spend), then 1 of 1 failed for the blind-cleanup run (`logs/07`).
5. A real gap found by reading the probe against the real help, then fixed test-first. The probe matched flags by substring, so `--mode` matched `--model`, and the `-p` and `-C` options the launch uses were never checked. A rejected option would burn the single-use claim. Red `logs/11` (4 tests: 2 failures, 2 errors), green `logs/12` (24 OK). A second red and green added the description lines under each found flag: `logs/13` (1 error), `logs/14` (15 OK).
6. Final runs on the tree whose hashes are above. Both test files and the module were hashed before the runs and again after, and did not change.

Test counts moved from 109 (first red) to 110 (the two first-green runs, 64 + 46), 114, 116 and 119 as tests were added. Early logs `logs/02`, `logs/03` and `logs/04` show ResourceWarnings from before the output-pipe reader was fixed. The final logs show none.

## Real provider-free observations

Under a deny-default profile with no task, no credential and no network rule (`probe-A.json`, `probe-B.json`, 22:59:15Z to 22:59:39Z, `processes_left_by_probe` 0, stderr empty):

- The CLI is `GitHub Copilot CLI 1.0.115-7.` and its sha256 matches the pin `ca37905c...a340c5`. The help is 15998 bytes (sha256 `179cb05f...ccbbfb1e`) in both arms.
- All 20 option tokens the entry launches with appear as option lines in the real help: 18 long flags, `-p` (`-p, --prompt <text>`) and `-C` (`-C <directory>`). None is missing.
- `--max-ai-credits <credits>`: "Set max AI credits for this session". Its exact semantics are unobserved.
- `--usage-output-file <file>`: writes final usage JSON "when the session ends", also for `-p`. Usage from that file is final only. Live credit exposure has to come from stdout, the log directory or session state. Whether the CLI writes it there is UNKNOWN until a real run.
- `--model`: "use 'auto' to let Copilot pick automatically". The entry's proxy gate refuses `auto`.
- Skill inventory verified in both arms, 0 violations. Arm A made 9 wrapper invocations and arm B 24, all accepted. Three built-in skills (`customize-cloud-agent`, `github-pr-media`, `pr-stack`) are disabled in both arms. Arm A keeps its 20 jig skills. Arm B disables 15 more jig skills and keeps 6 (`bug-fix`, `independent-review`, `memory-sync`, `spec-workflow`, `start`, `tdd-loop`).
- Both arms list `CLAUDE.md` as the repository instruction file.

`real-input-actual-profile.json` runs the entry's candidate profile for real on the real common input and each real frozen snapshot, with no model call. Per arm: `workflow.py --help` exit 0, the `jig_root.py` locator exit 0, `git rev-parse HEAD` is `d2fc4b74adc7807ec2b49128fd010dabd63a2649`, `git status --porcelain` is `?? skills` (the launch overlay link) with a non-fatal stderr warning (`unable to access '/Library/Developer/CommandLineTools/usr/share/git-core/gitattributes': Operation not permitted`), `mkfifo` exit 0, `curl` denied (exit 71, `execvp() ... Operation not permitted`), the only network rule is `localhost:54321` (the placeholder proxy port used for this control), and the snapshot digest is equal before and after (A `d80803ea...`, B `d0a21391...`).

The five files in `superseded/` were replaced for these reasons: `probe-A.1-help-cut-at-6000` read only 6000 bytes of help (6 flags seen). `probe-A.2` and `probe-B.2` matched by substring. `probe-A.3` and `probe-B.3` matched exactly but kept no description lines.

## What the offline receipts show

45 receipts, 44 started (the 45th injects a `RuntimeError` after the claim: it started nothing and still wrote a receipt). Stop reasons: natural_exit 26, soft_target 6, wall_clock 6, request_cap 2, model_violation 2, operator_interrupt 2, none 1. All receipts name the module sha256 above. The 11 checks in `offline-control-summary.json` pass: no fake credential in any receipt, no result or grade key, hosted cost `null` everywhere, never more than 100 forwarded requests, every started role cleaned up and verified (except the control that makes `ps` unreadable on purpose, which reports itself unverified), and target config unchanged (except the control that edits it on purpose).

- Request cap. 100 requests end naturally. A 101st model request and a 101st non-model request are each refused locally, never sent, and stop the role (`RequestCapTests`, three receipts: forwarded 100, refused 1).
- Wall clock. The stop covers the process, a same-group descendant, a double-forked descendant and a `setsid` descendant that holds the output pipe. A process that ignores SIGTERM is killed after the grace. The model gate closes at the stop. [Correction round 1: the test behind that sentence passed with the gate disabled. A real post-stop admission control now backs it.] These controls use shortened clocks (3, 4, 60 and 120 s). The real 1800 s is pinned in real mode by constants and by two tests (`test_main_reaches_the_supervised_run_with_the_owner_limits`, and the receipt `ReceiptTests.test_the_owner_numbers_flow_into_the_actual_run_by_default`, which shows 1800).
- Soft target. The target is observed on stdout, in the usage file, in a CLI log directory and in a session event log (155 and 161 credits against 150, judge 21 against 20). In the combined control an earlier spend of 200 plus the 20-credit judge reserve leaves an effective target of 100, the control reads 105, and the receipt keeps overrun 5. New work stops and the final usage and the overrun are kept. A run with no live exposure says so (`live_credit_observations` 0). Missing usage with no observation leaves the final credits `null` (unknown).
- Models. A request for the wrong model is refused and kills the run. A served alias is accepted. A served mismatch is flagged invalid without a kill. [Superseded by correction round 1: a served mismatch now closes the gate and stops the run, and the invalid outcome is kept.] Usage models outside the allowed set make the run invalid.
- Closed roles. Environment is the closed set even with ambient credentials. Filesystem boundaries hold. Network is closed except the proxy port. A FIFO or link left by the role cannot hang or leak through the operator's reads. [Correction round 1: this did not hold for a `.git` link or a swapped role root, which the operator's retention followed. Fixed and shown with an external canary, see finding 1.] Runtime roles run and everything else is denied.
- Discovery and dispatch. Recorded when the stream exposes them. A discovery violation is an observation and never kills the run. No exposure is `unknown`, never zero and never "neither".
- Judge. Read-only over its bundle, 20-credit target, and the target follows the combined remainder.

These receipts show how the entry behaves around a stand-in. They say nothing about what the real CLI writes while it runs.

## The retained 100/101 proxy receipt

`../launch-repair/r3-request-100-101.json` (file sha256 `1cb046569462a8bf4de0f2eaf7f5e095802c09a0a8eba2a581baa108dfd8be46`) shows 99 completed responses before one pending, 100 upstream calls, request 101 refused with 403, and one violation hook call. Its source revision is `c952ba59`. `git diff c952ba5971f169fe22f5e82eb901139b1134013b HEAD` shows 0 changed lines for `c3_proxy.py`, `c3_driver.py`, `adopter_launch.py`, `c3_profile.py`, `isolation.py`, `seatbelt.py`, `common.py`, `test_q5_driver.py` and `test_adopter_launch.py`. So the receipt is still valid as a control of the backend component. It is a component control only. The entry's own request-cap receipts above cover the new wiring.

## Native interface

One module, `python3 -B experiments/v3-poc/adopter_execution.py <prepare|probe|candidate|judge> ...`. [Correction round 1 adds `probe-judge` and `native-checks`.] Exit 0 ran, exit 2 refused (JSON `{"status":"refused","gate":...}`, nothing created), exit 3 for a role that was not started after the claim or a `prepare` copy that is not usable.

- `prepare --dest <new dir> [--src] [--npm] [--out]`: copies the pinned common input and runs `npm ci` in a closed environment against the public registry. It needs the network and has not been run here.
- `probe --arm A|B --out <record file>`: the provider-free discovery probe above.
- `candidate --arm A|B --prereg <json> --out <dir> --i-have-owner-approval tasks.md#current-work-owner-approved-soft-stop-execution-december-7-2026-1122-pt --expected-login <gh login> [--input <prepared copy>] [--snapshot] [--retain] [--cli] [--spent-so-far N]`
- `judge --bundle <read-only dir> --prompt-file <file> --prereg <json> --out <dir> ...` with the same approval, login, retain, cli and spend options. Candidates and the judge share one `--out`: claims and receipts live there, and the judge gate reads both candidate receipts from it.
- Preregistration JSON: `{"order": ["A","B"] (a permutation), "candidate": {"model", "reasoning_effort", "max_autopilot_continues" (1 to 100)}, "judge": {the same, plus "prompt_sha256"}}`. The command line has no option for a limit, a digest, a model or a mode.
- Gates, in order: approval reference, login, preregistration, arm order (candidate) or both candidate receipts and the judge prompt hash (judge), spend. A claim file is created once per role (`O_EXCL`). Only after that does the factory from `real_credentials` look up the operator's `gh` token, exactly once. `main` hands the factory over uncalled. [Correction round 1 adds two gates before the claim: `containment` (a live qualification of the hard stop) and, for the judge, `judge-qualification`.]
- Request text: plan.md line 45, verbatim, 330 bytes, sha256 `f57230c90289f3173b2a707ebac873e99e32b3d057f55023821f7db601610e11`, identical in both arms.
- `--spent-so-far` states native credits already used when a receipt cannot say. A claim with no receipt counts as unknown spend and demands it. The candidate keeps a 20-credit reserve for the judge.

## Not exercised, and limits

- The real CLI has never run `-p` under this entry, so the credit stop's live source, the native `--max-ai-credits` semantics, the real stream's dispatch and discovery events, and the served-model field are all unobserved. Only offline stand-in streams exercised them.
- `prepare` (public registry, `npm ci`) was not run. Tests use a stub npm. Candidate runs need a prepared input with `node_modules`. A `native-checks` command is not wired. [Correction round 1 wires `native-checks`. `prepare` is still not run.]
- The real credential path (`GhAuthToken`, real upstream, identity check) runs only with patched seams. The judge has no pre-launch pin and no probe, and its tool-deny semantics are unverified. [Correction round 1 adds a judge pre-launch pin and `probe-judge`. The CLI's own tool-deny behavior is still unobserved.]
- A descendant that detaches, is never sampled and never names the run directory can escape the sweep. The two-pass settle loop narrows the window and does not close it. [Superseded by correction round 1: a kernel label now identifies such a descendant. `corrections-r1/README.md` lists what the label still does not cover.]
- If the entry process itself is SIGKILLed, the role loses its bridge and cannot spend more, but its processes keep running and no receipt is written.
- Local termination cannot bound charges already incurred, and requests in flight at a stop add an unknown amount. The owner accepts that. No guaranteed maximum credit cost exists.
- `usage.json` is written by the CLI inside the sandbox and is evidence, not trusted accounting. A served mismatch is flagged, not stopped. `node_modules` is not digested per run. [Correction round 1: a served mismatch now stops the run, and each usage source carries a label that says the role can write it.]
- The module is large (1960 lines plus 2052 lines of tests) and calls two backend underscore helpers (`d._tree_hash`, `d._iso`). Whether it is the smallest workable entry is a review question. [After correction round 1: 3094 lines plus 3774 lines of tests.]

## How this was written

Scout (the indexed interface) was used for source discovery in the opening context. Later contexts used bash `grep`, `sed` and `awk` on saved Scout output and on files this task authored (the module, the tests, `tasks.md`, `plan.md`), and read probe JSON with small Python helpers. One line in the stand-in CLI of the test file was replaced with a script instead of the edit tool. Program-produced logs and receipts were copied into this directory with `cp`.
