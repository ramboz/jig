---
status: ready
---

# Spec 155: `cost.py --cache DIR`

## Why

`cost.py` reads every session log on each run. On a machine with a year of logs that takes about a minute and a half, and
gauge, which runs it for every report (spec 141), waits that long each time (ramboz/gauge issue 11). Few logs change
between two runs. The owner chose on 2026-12-21 to fix this in jig's `cost.py`, not in gauge: only `cost.py` knows
what a parsed log depends on.

## Slices

| # | Slice |
|---|---|
| 01 | `--cache DIR` keeps each log's parsed result, and a later run reads only the logs that changed |

## Not in scope

- Caching anything that spans sessions: Claude Code's fitted prices, `/clear` totals and Codex threads are worked out
  again on every run.
- A cache by default, or a default folder. Without the option nothing is written.
- gauge's own change: it moves its pin and passes its folder.

## Limits

- The first run after any change to `cost.py` reads every log again.
- A log rewritten with the same size and the same modification time is not seen as changed.
