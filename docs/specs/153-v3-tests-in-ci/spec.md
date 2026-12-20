---
status: IN_PROGRESS
---

# Spec 153: the v3 tests run in CI

## Why

The v3 tests ran only on one developer's machine, where three of them always failed, so each run had to be
read by hand and a PR could merge with a broken test. This finishes step 6 of
[ADR-0085](../../decisions/adr-0085-ask-when-attended-enforce-when-not.md)'s order of work (`jig check --pr` already
runs), and comes before step 7, which deletes code that only these tests cover. The owner asked for it on 2026-12-19.

## Slices

| # | Slice |
|---|---|
| 01 | Every v3 test runs on each PR, and gives the same result on any machine |

## Limits

- CI runs Linux only. The hosts' own installs are still tried by hand for each beta.
- On Python 3.9, a test file that holds no test passes. On 3.12 it fails.
- The job can fail a PR only when the owner makes it a required check.
