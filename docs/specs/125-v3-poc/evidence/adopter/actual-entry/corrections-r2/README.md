# Correction round 2: lint (adopter actual entry)

Written December 7, 2026 (PT) on `adopter-trial-execution`. Base: HEAD `8afbe400e3c2f8fd642e9ab1287897ca16c03a2d`. Fresh compliance round 2 passed on that revision ([`../reviews/compliance-r2.md`](../reviews/compliance-r2.md)) and the coordinator's own 262-test run passed in 379.910 s. Before the craft and architecture reviews, the repository lint found 1331 diagnostics in the three entry files. This directory has the fix and its evidence. `../MANIFEST.md`, the S1 execution record and `../corrections-r1/` keep the earlier history and get short pointers only.

Nothing here made a provider call, looked up a credential, started a candidate or judge task, ran `native-checks` or `probe-judge`, or opened a network connection from a role. The tests use fake credentials and inert callbacks, as before. My tooling downloaded ruff 0.15.16 from the public registry once (log `18`). Hosted preparation and review cost is `null` (never measured). The end-to-end comparison is not complete. S3 has not started. The craft and architecture reviews have not run and no review box is ticked.

## Result

- Lint: 1331 diagnostics before, 0 after, with the coordinator's exact command (log `10`). `ruff format --check` is clean (`09`). The CI-pinned ruff 0.15.16 passes too (`18`). No `--ignore`, no new `noqa`, no `ruff.toml` change.
- Tests: the combined selector (262 tests) passes in 380.138 s with none skipped (`17`). It ran once, on the final source files. I made no second run.
- Behavior: the entry's logic is unchanged. Against `8afbe400` the entry module parses to the same tree except for two strings that hold generated programs, and the programs inside them are identical (`12`, `15`). Its comment words are identical too. The test files differ only in the items listed below: four lambdas became nested functions, one helper binds its loop variables as defaults, an unused counter and an ambiguous name got new names, and eight test names got shorter. One comment was added (B023) and four `noqa: E731` markers were removed.
- Commits: `599b166f459a055923fd4146be9e9aff30e029ba` (formatter only) and `9a647481bde878de7dada7a3f917b199128f54da` (manual fixes), then the commit that adds this directory, then `compliance-r2.md` unmodified in its own commit.

## Counts

By rule (the coordinator's raw log is `coordinator/adopter-r2-ruff.txt`, logs `03`, `07`, `10`):

| Rule | Before (`8afbe400`) | After the formatter (`599b166f`) | After (`9a647481`) |
|---|---|---|---|
| E501 line too long | 1319 | 500 | 0 |
| B023 closure over a loop variable | 6 | 6 | 0 |
| E741 ambiguous name | 5 | 5 | 0 |
| B007 unused loop variable | 1 | 1 | 0 |
| E731 lambda assignment | 0 | 4 | 0 |
| Total | 1331 | 516 | 0 |

By file:

| File | Before | After the formatter | After |
|---|---|---|---|
| `adopter_execution.py` | 659 (all E501) | 317 | 0 |
| `test_adopter_execution.py` | 371 (364 E501, 6 B023, 1 B007) | 114 (106 E501, 6 B023, 1 B007, 1 E731) | 0 |
| `test_adopter_execution_runs.py` | 301 (296 E501, 5 E741) | 85 (77 E501, 5 E741, 3 E731) | 0 |

Size and identity of the three files (the selector ran on the "after" bytes):

| File | Lines before, after | sha256 before | sha256 after |
|---|---|---|---|
| `adopter_execution.py` | 3094, 4754 | `35d8db6ed85727c2dbb57f4a8fafe3b6bda011baf3cd4a7db2e42bfffafb3c06` | `b9ed7f3b6a609903d84588f729cb2bfa7263587f48a93927d9dfa26ced051d15` |
| `test_adopter_execution.py` | 2271, 3543 | `69b0964713bfdbced76b03cd8c88daa42804f5594002847c7935a5a4c5537397` | `7944bcdfe0277599bec9c6753e4b9d322a5f0be08f1b1bdf5083941e32eb27fa` |
| `test_adopter_execution_runs.py` | 1503, 2334 | `31dd0d8edb288d980495251eb9b03c20dd84aefbc32e89c90e61c7b5894af903` | `1ba7d70f5eb9eca7bfc8317de6be57efaa64dcde21c2a6a8467dc6c9d2a65c6e` |

The three files grew by 3763 lines. The formatter step accounts for 3292 of them (4494, 3376 and 2290 lines per file), by wrapping long calls and expressions one argument or operand per line.

## Step 1: the formatter (`599b166f`)

`uvx ruff format --no-cache` on the three files (ruff 0.17.6, the repository `ruff.toml`, line length 100). It left 516 diagnostics. I checked this step on its own before any manual edit. Each file parses to the same tree as at `8afbe400` once docstring whitespace is collapsed, and the comment word sequences are identical (1022, 452 and 428 words, log `06c`).

The probe is `probes/ast_compare.py`. It has nine controls on synthetic sources. A string split by implicit concatenation, a re-wrapped docstring, a re-wrapped comment and a trailing comment moved above its line all count as identical. A changed string value, docstring word or comment word does not, and the whitespace counter sees a re-wrapped docstring and nothing in identical text. Three versions of the probe ran on the formatter output, with 4, 6 and 9 controls (logs `02` and `06`, `06b`, `06c`). All three report identical trees. Only the last compares comments.

One side effect: the formatter split four `lambda` assignments across lines, and that detached their `# noqa: E731` markers. That is where the 4 E731 diagnostics come from.

## Step 2: by hand (`9a647481`)

- **B023** (6 findings, one test). `RealInputTests.test_actual_profile_runs_helper_locator_git_and_mkfifo_on_the_real_inputs` defines `run()` inside a loop over the two arms, and `run()` reads `prof`, `launch`, `lay` and `calls` from that loop. I checked every call. `run()` is only called later in the same iteration, so each call saw the right values and the old code was correct. The risk was latent: a later call from outside its iteration would see the last arm's values. The four names are now keyword-only defaults of `run` (`prof=prof, launch=launch, lay=lay, calls=calls`), with a two-line comment. The binding no longer depends on when `run` is called. No suppression.
- **B007** (1). `for i in range(3)` in `MeteredUpstreamTests.test_forwards_up_to_the_cap_then_refuses_and_signals_once_per_refusal` never used `i`. It is `_i` now.
- **E731** (4). `fs` in `ClosedRoleTests.test_filesystem_boundaries_hold`, `tool` in `DiscoveryDispatchTests.test_dispatch_and_discovery_are_recorded_when_the_stream_exposes_them` and `fs` in `JudgeRoleTests.test_judge_is_read_only_over_the_bundle_with_its_own_soft_target` (all in `test_adopter_execution_runs.py`), and `ev` in `DispatchObserverTests.test_top_level_tools_skills_tasks_and_jig_literals` (`test_adopter_execution.py`) are nested functions now. Their `noqa` markers are gone. A fifth marker in `test_adopter_execution.py` (`norm`, a one-line lambda the formatter left alone) is unchanged.
- **E741** (5). The name `l` held the lint check's record, next to `t` for the test check's. It is `lint` in the five `NativeChecksRunTests` tests that read both records.
- **E501** (500). Comments, docstrings and strings that no formatter wraps. Dividers are shorter (`# ` plus 30 dashes plus a title). Docstring and comment paragraphs are re-flowed with the same words. Long strings are split by implicit concatenation with the same value (the AST shows them identical). A trailing comment that overflowed moved above its statement.

`noqa` markers: 34 at `8afbe400`, 30 now, none added, four `E731` removed (`probes/noqa_count.py`, log `16`). The 30 that remain are `E402` on imports (14), `BLE001` on broad `except` lines (14), `ARG002` (1) and the one `E731` above (1). They predate this round.

## Programs inside strings

Several long lines sat inside strings that hold programs. The AST compare of a file sees such a string as one constant, so a separate probe compares each program with the base (`probes/fixtures_compare.py`, logs `13` to `15`).

| Program | File | What changed | Result |
|---|---|---|---|
| fake CLI, JavaScript (`FAKE_JS`) | `test_adopter_execution.py` | long statements wrapped, braces around single statements, long string literals split into pieces joined with `+`, one `const pu = ..., host = ...;` split into two statements | identical, 2464 tree nodes |
| double-fork script, JavaScript (`DOUBLE_FORK_JS`) | `test_adopter_execution_runs.py` | long lines wrapped | identical, 85 nodes |
| generated probe wrapper (`_WRAPPER`) | `adopter_execution.py` | docstring re-flowed, `FIXED = {...}` one entry per line | identical program (348 dump lines), script bytes differ |
| containment qualification fixture (`_QUALIFY_FIXTURE`) | `adopter_execution.py` | trailing comments moved above their lines | identical (261 lines) |
| `FIXTURE_DOUBLE_FORK`, `FIXTURE_FORK_STORM`, `FIXTURE_STACK_SANDBOX` | `test_adopter_execution.py` | comments moved above statements, long calls split over lines | identical (166, 227 and 112 lines) |

Method. JavaScript is parsed with the acorn that ships inside node 22 (`node --expose-internals`, offline) after three normalizations: adjacent string literals in a `+` chain are joined, a block with one statement stands for that statement, and a declaration with several declarators in a statement list stands for the same declarators one per statement. Comment words are compared too, and `node --check` runs on both versions. Python programs are rendered with fixed placeholder values (`%` fills for the test fixtures, `@@` fills for the entry strings), parsed, stripped of the module docstring and compared through `ast.dump`, with docstring and comment words compared apart.

The fake CLI also ran 18 offline argument lists through the base script and the new script. Seven plain lists (`--version`, `--help`, `skill list` and `instruction list` each with and without `--json`, and an unknown command) ran in two scenarios. Four stateful lists (`--plugin-dir` with `skill list`, `skill disable alpha`, then `skill list` again) ran in the first. Stdout, stderr, the exit code and the settings file matched byte for byte. No credential, no proxy, no network. The comparer has 18 controls (14 for JavaScript, 4 for Python), and all pass (log `14`).

The first comparer run reported a difference. Log `13` is a re-capture made with the comparer as it was before the declarator split. Its header line says it is a re-capture and that the output matched the console run. The base fake CLI declares `pu` and `host` in one `const` statement and the new text declares them in two. That is the same program, because both bindings are `const` in the same block and are evaluated in order. I added the declarator split as the third normalization, with three controls (equal declarators match, a changed declarator or a changed declaration kind does not, a loop header is kept whole), and left the fixture alone.

The tree comparison covers the whole fake CLI program. The 18 runs reach the branches that need no proxy. The branches that talk to the proxy are exercised by the combined selector, which ran on the final text.

The generated probe wrapper is written into a temporary directory at run time, so its script bytes change with this commit. Its program is identical. I found no hash of the wrapper script in code, tests or retained records (a literal `git grep` for `wrapper_sha` finds none), and the entry runs it by path.

## Renamed tests

Eight test names were 92 to 101 characters long. The `def` line up to its opening parenthesis is 9 characters wider than the name, so it could not fit in 100 columns, and no formatter shortens a name. Each was shortened to 84 to 90 characters. `probes/rename_bodies.py` checks every pair: the body (names erased, docstring compared by words) is identical, the old name is gone and the new name did not exist at the base (logs `19`, `19a`).

| Class | Old name | New name |
|---|---|---|
| `JudgeQualificationTests` | `test_a_relative_bundle_path_is_refused_because_the_cli_would_resolve_it_in_its_own_directory` | `test_a_relative_bundle_path_is_refused_because_the_cli_resolves_it_in_its_own_directory` |
| `JudgeQualificationTests` | `test_a_relative_out_directory_is_probed_by_its_real_path_so_a_widened_profile_is_still_refused` | `test_a_relative_out_directory_is_probed_by_its_real_path_so_a_widened_profile_is_refused` |
| `SandboxIdentityTests` | `test_a_markerless_rapid_double_fork_descendant_is_missed_by_the_marker_sweep_and_found_by_the_label` | `test_a_markerless_rapid_double_fork_is_missed_by_the_marker_sweep_and_found_by_the_label` |
| `SandboxIdentityTests` | `test_the_marker_and_ancestry_cleanup_alone_reports_quiet_and_leaves_the_markerless_descendant_running` | `test_marker_and_ancestry_cleanup_alone_reports_quiet_and_leaves_the_markerless_one_running` |
| `SandboxIdentityTests` | `test_qualification_passes_on_this_host_and_fails_closed_when_the_mechanism_is_blind_or_wrong` | `test_qualification_passes_here_and_fails_closed_when_the_mechanism_is_blind_or_wrong` |
| `SweepAndSpendTests` | `test_settle_cleanup_needs_quiet_passes_in_a_row_and_never_counts_an_unreadable_table_as_quiet` | `test_settle_cleanup_needs_quiet_passes_in_a_row_and_an_unreadable_table_is_never_quiet` |
| `GitPathCanaryTests` | `test_a_session_directory_link_is_not_read_while_the_run_is_live_and_the_roots_cannot_be_swapped` | `test_a_session_directory_link_is_not_read_while_live_and_the_roots_cannot_be_swapped` |
| `PostStopAdmissionTests` | `test_model_requests_made_by_a_still_live_process_after_the_stop_are_refused_and_never_forwarded` | `test_model_requests_from_a_still_live_process_after_the_stop_are_refused_not_forwarded` |

The first six are in `test_adopter_execution.py` and the last two in `test_adopter_execution_runs.py`. The old names stay in eight retained round 1 logs, in `../corrections-r1/README.md` (one `SandboxIdentityTests` name, line 51), in `../logs/06-late-hardening-red-7-tests-3-failures.txt` (one `SweepAndSpendTests` name), in the coordinator's two raw logs and in log `12` here. Those are history and are not edited. Use this table to find a renamed test.

## What the AST compare shows after the manual step

`SELECTORS.md` was written before any command and expected the compare to list the B023 test, the E741 tests and the B007 test, and nothing else. The real list is longer (log `12`), and each item is accounted for above:

- `adopter_execution.py`: 2 units, the strings `_QUALIFY_FIXTURE` and `_WRAPPER`. Comment words identical (1022).
- `test_adopter_execution.py`: 19 units. The strings `FAKE_JS`, `FIXTURE_DOUBLE_FORK`, `FIXTURE_FORK_STORM` and `FIXTURE_STACK_SANDBOX`. The `ev` test (E731), the B007 test and the B023 test. Six renamed pairs, listed as 12 added and removed units. Comments differ by my B023 comment (inserted) and one `noqa: E731` (deleted).
- `test_adopter_execution_runs.py`: 13 units. The three E731 tests, six `NativeChecksRunTests` units (the `DOUBLE_FORK_JS` string and the five E741 tests), and two renamed pairs. Comments differ by 3 deleted `noqa: E731` markers.

`SELECTORS.md` is unchanged. It records what I expected before running.

## Verification

| Log | What |
|---|---|
| `01` | tool versions: ruff 0.17.6, uv 0.12.18, Python 3.14.0 |
| `02` | the AST probe, early version (4 controls), tree equal to the base before any edit |
| `03` | lint before, by rule: 1331 |
| `04`, `05` | formatter preview (3 files would be reformatted) and applied |
| `06`, `06b`, `06c` | AST compare after the formatter, three probe versions: identical |
| `07` | lint after the formatter, by rule: 516 |
| `08` | formatter applied again after the manual edits: 2 files reformatted, 1 unchanged |
| `09` | `ruff format --check`: 3 files already formatted |
| `10` | the coordinator's exact lint: All checks passed |
| `11` | lint statistics after: none |
| `12` | AST compare against `8afbe400` after the manual step |
| `13` | fixtures compare, first run (re-captured): `FAKE_JS` differs (the declarator split) |
| `14` | fixtures compare controls: 18 pass |
| `15` | fixtures compare, final: all programs identical, 18 offline runs match |
| `16` | `noqa` counts: 34 at the base, 30 now, none added |
| `17` | the combined selector, raw: Ran 262 tests in 380.138s, OK |
| `18` | ruff 0.15.16 (the version in `.jig/lint-command`) on the three files: All checks passed |
| `19`, `19a` | renamed tests: 8 of 8 bodies match, 3 controls pass |
| `20` | final state (`probes/final_state.py`): commits since the base, 0 diff lines in the backend and frozen files against `8afbe400`, `041d1e44` and `571a555d`, every changed path is a declared one, the three entry files are the bytes the selector ran on, toolchain |
| `21` | `spec_lint.py --strict` on `spec.md`: no AC contradictions in 4 slices |
| `22` | `workflow.py check-board .`: spec board clean |
| `23`, `24`, `25` | `git diff --check` on the modified docs before staging, `git diff --cached --check` on everything staged, and the S5 range check `git diff --check 7cc97e7b... HEAD .` through the compliance commit: all clean |

`coordinator/` has the coordinator's two raw logs, byte for byte. `INDEX.json` has bytes and sha256 for every file here except itself, the two code commits and the hash of each entry file. Log `17` started 2026-12-08T03:45:43Z and ended 03:52:04Z (December 7, 7:45 to 7:52 PM PT). Its 262 result lines are all `ok`, with no skip, failure or error. No raw log here has a line that ends in whitespace, so none needed an archive. A last `git diff --cached --check` ran after `INDEX.json` was staged. It is not a retained file, because a new file would change the index.

## Commands

```
uvx ruff check --no-cache experiments/v3-poc/adopter_execution.py experiments/v3-poc/test_adopter_execution.py experiments/v3-poc/test_adopter_execution_runs.py
uvx ruff format --no-cache --check <the same three files>
python3 -B docs/specs/125-v3-poc/evidence/adopter/actual-entry/corrections-r2/probes/ast_compare.py
python3 -B docs/specs/125-v3-poc/evidence/adopter/actual-entry/corrections-r2/probes/fixtures_compare.py
python3 -B docs/specs/125-v3-poc/evidence/adopter/actual-entry/corrections-r2/probes/rename_bodies.py
python3 -B docs/specs/125-v3-poc/evidence/adopter/actual-entry/corrections-r2/probes/noqa_count.py
python3 -B docs/specs/125-v3-poc/evidence/adopter/actual-entry/corrections-r2/probes/final_state.py
python3 -B scripts/spec_lint.py --strict docs/specs/125-v3-poc/spec.md
python3 -B skills/spec-workflow/workflow.py check-board .
git diff --check
git diff --cached --check
git diff --check 7cc97e7b2487256e305f134ef5b662345ff6cc41 HEAD .
V3POC_A_SNAPSHOT=/Users/ramboz/Projects/misc/jig/.worktrees/effective-waddle/experiments/v3-poc/.cache/jig-plugin-d80803ea045b PYTHONPATH=experiments/v3-poc python3 -B -m unittest -v test_adopter_execution test_adopter_execution_runs test_adopter_launch test_q5_driver.Launch test_q5_driver.Snapshot test_q5_driver.Identity test_q5_driver.EndpointScope test_q5_driver.Parsing test_q5_driver.Proxy
```

The probes compare against the base commit, so they stay valid only while `8afbe400` is in the history. Run them from the repository root. `final_state.py` also expects the three entry files to have the hashes recorded above. No probe reruns the selector.

## Deviations and disclosures

- **Scout was unavailable to me.** I used the disclosed UNINDEXED fallback: ranged views of exact line spans, small read-only Python prints and a few `git grep -F` checks of literal names. No `rg`, `sed`, `awk` or `find`.
- **The write hook warned on every `create` call** ("first 200 bytes do not match"). Each time the byte count matched what I wrote, and the probes and the lint confirm the files.
- **The fixtures comparer changed once.** It reported a difference between one declaration and two (log `13`). That is a difference of form and not of program, so I extended its normalization, added controls and left the fixture alone.
- **Lint versions.** I ran the coordinator's `uvx ruff` (0.17.6) and, as an extra, ruff 0.15.16 from `.jig/lint-command`, which downloaded 9.9 MiB from the public registry through my tooling. I did not run `pipx` itself. `.jig/lint-command` runs `ruff check` only, so the format check (0.17.6) is an extra too.
- **82 diagnostics remain in the round 1 probe scripts** (`../corrections-r1/probes/*.py`: E501 42, E702 11, E401 10, I001 10, F401 7, E741 1, B007 1). They are retained evidence with their bytes pinned in `../corrections-r1/INDEX.json`, so I left them. A fix would rewrite round 1 evidence and re-index it, or need a lint config exclusion, which this task rules out. That is a coordinator decision. The round 2 probes are lint-clean.
- **Repository-wide.** `uvx ruff check .` found 4976 diagnostics before this round and 3645 after (the difference is the 1331 here). None of the 3645 is in the three entry files. The repository-wide lint stays red for older files and for the 82 above.
- **`compliance-r2.md`** is the coordinator's file. I committed it unmodified in its own commit.
- **No source change beyond lint consequences**: 4 lambdas to nested functions, 1 default binding, 1 renamed loop counter, `l` renamed to `lint` in 5 tests, 8 shortened test names and the reflowed programs inside strings, all listed above.

## Known gaps (carried, unchanged by this round)

- The real CLI has never run a task under this entry. Live credits, dispatch and discovery events, the served-model field and `--max-ai-credits` enforcement are UNKNOWN until the first authorized run. Soft credit targets keep an unknown in-flight overshoot and no guaranteed maximum, which the owner accepted.
- S3 prerequisites are open: the preregistration and arm order, a prepared input with `node_modules` (`prepare` has not run), and the prepared native baseline.
- The first real `native-checks` fixture run in round 1 ended `ran-unverified` and stays unexplained (0 of 45 retained re-runs reproduced it).
- The legacy 196-test suite has 36 missing-H02-cache errors and is not reported green.
- Fresh craft and architecture reviews of the corrected entry are still required before S3.
