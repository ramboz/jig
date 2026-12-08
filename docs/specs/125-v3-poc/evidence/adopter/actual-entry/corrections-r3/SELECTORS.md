# Selectors for correction round 3 (recorded before any command ran)

Written December 7, 2026 (PT) on `adopter-trial-execution`. Base: HEAD `58ce1906f3dad49a08c1c9f9dd610f5c525eac2a`. Fresh craft round 1 returned needs-changes on revision `910fbe74` with one HIGH blocker ([`../reviews/craft-r1.md`](../reviews/craft-r1.md)): the candidate profile resolves the retained, candidate-controlled `node_modules`, so a retained `node_modules -> /` turns the grant into `(allow process-exec* (subpath "/"))`.

## The edge under test

`build_profile` (candidate branch) builds `(allow process-exec* (subpath <realpath of <working copy>/node_modules>))`. `native_checks` copies the retained tree with `symlinks=True` and builds the profile from that copy, so the candidate decides what the realpath is. The fix refuses a dependency root that does not resolve strictly inside the real path of the working copy, before any grant text exists. Every caller goes through `build_profile`: `probe`, `native_checks`, the pre-claim candidate staging and the real run.

## Environment for every selector below

```
V3POC_A_SNAPSHOT=/Users/ramboz/Projects/misc/jig/.worktrees/effective-waddle/experiments/v3-poc/.cache/jig-plugin-d80803ea045b PYTHONPATH=experiments/v3-poc python3 -B -m unittest -v <tests>
```

## New tests (red first, then green)

| Test | Where | Expected before the fix | Expected after |
|---|---|---|---|
| `test_adopter_execution.DependencyRootTests.test_a_dependency_root_that_leaves_the_working_copy_is_refused_before_any_grant_exists` | profile edge | fails: `build_profile` returns a profile with a widened `process-exec*` grant for each escaping link (`/`, a canary directory, `/usr/bin`, `../..`, a chain) | passes: gate `dependency-root`, canary untouched |
| `test_adopter_execution.DependencyRootTests.test_an_ordinary_dependency_root_keeps_its_exact_grant` | regression guard | passes | passes |
| `test_adopter_execution.GateTests.test_a_dependency_root_that_leaves_the_working_copy_is_refused_before_credentials_and_claim` | real admission edge | fails: no refusal, the role is admitted | passes: gate `dependency-root`, no credential lookup, no claim |
| `test_adopter_execution_runs.NativeChecksRunTests.test_a_node_modules_link_out_of_the_retained_tree_is_refused_before_any_check_gains_exec` | actual native-check edge, real npm, `/usr/bin/uname` probe | fails: the check runs and the probe prints `PROBE-EXEC ran:Darwin` | passes: refusal, no npm start, no output file, no scratch directory, retained tree unchanged |
| `test_adopter_execution_runs.NativeChecksRunTests.test_retention_keeps_an_escaping_node_modules_link_and_the_check_then_refuses_it` | the reused c3 retention (`d.retain_artifacts`, `copytree(symlinks=True)`) makes the retained copy from a candidate working copy, then native-checks runs on it | fails: the checks run on the retained copy | passes: the link is still a link after retention, then the refusal; no npm start; canary untouched |
| `test_adopter_execution_runs.NativeChecksRunTests.test_a_clean_retained_tree_cannot_exec_a_system_binary_the_allowlist_omits` | baseline for the probe | passes | passes |
| `test_adopter_execution_runs.NativeChecksRunTests.test_an_ordinary_node_modules_with_a_bin_link_still_runs_under_the_exec_grant` | real npm test with an in-tree `.bin` link | passes | passes |
| `test_adopter_execution_runs.NativeChecksRunTests.test_main_reports_an_escaping_dependency_root_as_json_with_exit_code_2` | command line | fails: exit code 0 | passes: exit code 2, `status` `refused`, `gate` `dependency-root` |

The two regression guards and the baseline are run against the unfixed source first, to show they are not what turns red. The name of the native-check escape test was shortened from `..._is_refused_and_no_check_gains_exec_authority` to `..._is_refused_before_any_check_gains_exec` before any run, so its `def` line fits the repository's 100-column rule.

## Directly affected classes (run after the fix)

```
test_adopter_execution.NativeProfileTests test_adopter_execution.DependencyRootTests test_adopter_execution.GateTests test_adopter_execution.MainGateTests test_adopter_execution.ProbeTests test_adopter_execution.LaunchShapeTests test_adopter_execution.RealAdmissionContainmentTests test_adopter_execution.JudgeQualificationTests test_adopter_execution.PathGuardTests test_adopter_execution_runs.NativeChecksRunTests test_adopter_execution_runs.ContainmentRunTests test_adopter_execution_runs.ClosedRoleTests test_adopter_execution_runs.GitPathCanaryTests test_adopter_execution_runs.JudgeRoleTests test_adopter_execution_runs.PostStopAdmissionTests
```

`MainGateTests`, `JudgeRoleTests` and `PostStopAdmissionTests` were added to the list before this selector ran, because the real run path (`_RoleRun`) also reaches `build_profile`. `PostStopAdmissionTests` only verifies the post-stop gate. Its code is not touched.

A scan of the test files for direct `build_profile(` calls found two more classes that the list missed: `test_adopter_execution.RealInputTests` and `test_adopter_execution.SandboxIdentityTests`. They run as a second selector (log 17), before any result of theirs was seen.

No test is expected to be skipped. A full 262-test rerun is not part of this round unless these results demand it. Current-source coverage runs before S3.

## Lint and format (exact, repository configuration)

```
uvx ruff check --no-cache experiments/v3-poc/adopter_execution.py experiments/v3-poc/test_adopter_execution.py experiments/v3-poc/test_adopter_execution_runs.py
uvx ruff format --check --no-cache experiments/v3-poc/adopter_execution.py experiments/v3-poc/test_adopter_execution.py experiments/v3-poc/test_adopter_execution_runs.py
git diff --check
```

Expected: 0 diagnostics, 3 files already formatted, no whitespace error. No `--ignore`, no `noqa`, no change to `ruff.toml`.

## Rules for this round

A failure is kept as it ran. No repeat run to see whether it passes. The work stops after three consecutive failures of the same issue. The post-stop gate code, retention, `c3_driver.py`, `isolation.py`, the frozen profiles, the target pin, the task and the 125-03 records are not touched.

## Not run

No candidate, judge, `probe-judge` or paid run, no provider call, no credential lookup, no network use by any role. The `native-checks` tests start the pinned npm under the no-network, no-credential profile on tiny fixtures, as before. Hosted preparation and review cost stays `null`.
