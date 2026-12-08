# Selectors recorded before execution (correction round 1)

Written before any new test ran, on HEAD `041d1e44982267e285ddbfb1a05e7d00a03c7244`. If a selector changes later, the change is recorded in `README.md` with the reason.

Environment: macOS arm64, Python 3.14.0, Node v22.23.5, npm 10.9.9, Seatbelt through `sandbox-exec`. All commands run from the repository root. No credential, provider or network is used by any of them. Raw logs of every run go to `logs/` in this directory.

## Required selectors

1. Full adopter pattern (119 tests at HEAD, more after this round):
   `python3 -B -m unittest discover -s experiments/v3-poc -p 'test_adopter_execution*.py'`
2. Required 42-test selector, no skipped locator:
   `V3POC_A_SNAPSHOT=/Users/ramboz/Projects/misc/jig/.worktrees/effective-waddle/experiments/v3-poc/.cache/jig-plugin-d80803ea045b PYTHONPATH=experiments/v3-poc python3 -B -m unittest -v test_adopter_launch test_q5_driver.Launch test_q5_driver.Snapshot test_q5_driver.Identity test_q5_driver.EndpointScope test_q5_driver.Parsing test_q5_driver.Proxy`
3. The 196-test legacy suite has 36 missing-H02-cache errors. It is not run as a gate and is never reported green.

## New focused selectors (one group per compliance finding)

All use `PYTHONPATH=experiments/v3-poc python3 -B -m unittest -v <selector>`.

| Finding | Selector |
|---|---|
| 1. Untrusted Git and role-root links | `test_adopter_execution.PathGuardTests test_adopter_execution_runs.GitPathCanaryTests` |
| 2. `/usr/bin/env` and real npm | `test_adopter_execution.NativeProfileTests test_adopter_execution_runs.NativeChecksRunTests` |
| 3. Markerless reparented descendant, hard stop | `test_adopter_execution.SandboxIdentityTests test_adopter_execution.RealAdmissionContainmentTests test_adopter_execution_runs.ContainmentRunTests` |
| 4. Post-stop admission | `test_adopter_execution_runs.PostStopAdmissionTests` |
| Interfaces (only after 3 is resolved) | `test_adopter_execution.JudgeQualificationTests test_adopter_execution.UsageSourceTests test_adopter_execution_runs.ServedMismatchStopTests` |

Red-first rule: each group is written and run against the unchanged module first. Every failing run is kept as it was, then the minimum change is made and the same selector is run again. Three consecutive failures of the same issue stop that issue and the exact evidence is reported.

## Fixture rules for finding 3

The control is a real process under the entry's real Seatbelt profile. It forks, the intermediate exits at once so the grandchild is reparented, the grandchild calls `setsid`, starts with an empty environment, and carries no run marker in argv, environment or working directory. No delay is added to make a sampler miss it and none is removed to make it pass. The pid is reported out of band and checked with `ps`, never by marker.

## Addendum, written after implementation (the table above is left as it was recorded)

- The interface row names `test_adopter_execution.UsageSourceTests`. That class is in `test_adopter_execution_runs`. Selector as run: `test_adopter_execution.JudgeQualificationTests test_adopter_execution_runs.UsageSourceTests test_adopter_execution_runs.ServedMismatchStopTests test_adopter_execution_runs.BeforeModelHookTests`.
- Native checks (interface a) use `test_adopter_execution_runs.NativeChecksRunTests` (21 tests).
- Survivor diagnostics, added after the first real `native-checks` run ended unverified (see `README.md`): `test_adopter_execution_runs.NativeChecksRunTests.test_a_labelled_survivor_found_at_the_final_look_is_named_in_the_record`, `test_adopter_execution_runs.NativeChecksRunTests.test_a_clean_cleanup_names_no_survivor` and `test_adopter_execution_runs.ContainmentRunTests.test_a_labelled_survivor_found_at_the_final_look_is_named_in_the_receipt`.
- Final counts: the full pattern is 220 tests (119 at HEAD), the 42-test selector is unchanged at 42. Logs 24 and 25 hold the final runs.
