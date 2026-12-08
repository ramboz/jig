# Selectors for correction round 2 (recorded before any command ran)

Written December 7, 2026 (PT) on `adopter-trial-execution`. Base: HEAD `8afbe400e3c2f8fd642e9ab1287897ca16c03a2d`. Fresh compliance round 2 passed on that revision ([`../reviews/compliance-r2.md`](../reviews/compliance-r2.md)). The coordinator's repository lint then found 1331 diagnostics in the three new files. Its two raw logs are copied byte for byte into `coordinator/`.

## Lint (exact, from the coordinator)

```
uvx ruff check --no-cache experiments/v3-poc/adopter_execution.py experiments/v3-poc/test_adopter_execution.py experiments/v3-poc/test_adopter_execution_runs.py
```

Before: 1331 diagnostics (E501 1319, B023 6, E741 5, B007 1). Target after: 0. No `--ignore`, no `noqa`, no change to `ruff.toml`.

## Formatter

```
uvx ruff format --no-cache experiments/v3-poc/adopter_execution.py experiments/v3-poc/test_adopter_execution.py experiments/v3-poc/test_adopter_execution_runs.py
```

It uses the repository's `ruff.toml` (line length 100, no `[format]` section). No `--fix` and no `--unsafe-fixes`. What the formatter leaves over (comments, docstrings, long strings) and the B023, E741 and B007 cases are fixed by hand with the edit tool.

## Behavior-preservation control

```
python3 -B docs/specs/125-v3-poc/evidence/adopter/actual-entry/corrections-r2/probes/ast_compare.py
```

It compares each of the three files with its `HEAD` version through `ast.dump`, with docstring whitespace collapsed. After the formatter step it must report identical trees. After the manual step it lists every function whose tree differs. Expected: the B023 test, the E741 tests and the B007 test, and nothing else.

## Combined selector (exact, from the coordinator)

```
V3POC_A_SNAPSHOT=/Users/ramboz/Projects/misc/jig/.worktrees/effective-waddle/experiments/v3-poc/.cache/jig-plugin-d80803ea045b PYTHONPATH=experiments/v3-poc python3 -B -m unittest -v test_adopter_execution test_adopter_execution_runs test_adopter_launch test_q5_driver.Launch test_q5_driver.Snapshot test_q5_driver.Identity test_q5_driver.EndpointScope test_q5_driver.Parsing test_q5_driver.Proxy
```

Expected: 262 tests (220 adopter tests plus the 42-test launch selector), none skipped. It runs once on the final tree. A failure is kept as it ran. No repeat run to see whether it passes. The work stops after three consecutive failures of the same issue.

## Not run

No candidate, judge, `native-checks` or `probe-judge` run, no provider call, no credential lookup, no network use by any role. Hosted preparation and review cost stays `null`.
