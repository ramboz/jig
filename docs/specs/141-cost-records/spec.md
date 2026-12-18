---
status: DONE
release: jig-v3
---

# Spec 141: `cost.py --records`, one JSON line per priced unit

> **Approved by the owner on 2026-12-17**, relayed by the factory coordination session: gauge
> builds on `v3/tools/cost.py` (fetched at a pinned jig commit) instead of taking it over;
> jig adds a per-record JSON output, and gauge does the joins and the reports. Status stays
> `DRAFT` until done, as for specs 137-139 (v2's board and v3's lint share only `draft` and
> `done`); the slice is approved to build. The number is provisional and local.

## Why

gauge, the owner's spend lens for the factory, needs AI spend as records it can join with
servo's run ledger, hopper's passes and jig's specs. `cost.py` already reads every host's
logs and attributes each priced call, but it only prints grouped tables (or their JSON).
Reimplementing the log readers in gauge would fork them; a record stream lets gauge reuse
them at a pinned commit.

## Scope

| # | Slice | Where |
|---|---|---|
| 01 | `--records`: JSON Lines, one object per priced unit, in gauge's spend-record v1 shape | `v3/tools/cost.py`, `v3/README.md` |

## Not in scope

- Joins with servo, hopper or the spec files (release slug, run id): gauge does them.
- A price table or any unit conversion: amounts stay in each host's unit.
- `v3/plugin`: `tools/` is outside the plugin and its line cap.

## Target shape

gauge's `schemas/spend-record-v1.schema.json` (ramboz/gauge `v1-poc`, f775858). Field names
match it where `cost.py` has the data; the slice's README section lists every difference.

## Deviation log

- `run_id` reads a `jig tag run=<id>` pair when one is in force, else `null`; servo's ledger
  join stays gauge's.
- `amount` is rounded to 10 decimal places (float noise from splitting a session's dollars).
- `--json` and `--records` are mutually exclusive.
- `"?"` (no model recorded) and `"main session"` both become `null`; a Codex thread with no
  role keeps the generic agent `"subagent"`.
- Review nits left open: `test_other_outputs_unchanged` is weak (test_cost.py is the real
  guard); only Claude's cwd and branch capture is asserted; the hand validator skips
  `minLength`, date-time format and `tags` value types (jsonschema covers them where
  installed); the README's differences list does not say `activity_source` never emits
  `run`; Copilot keeps the first cwd and branch after a `session.context_changed`.
- 141-02 (requested by gauge under the owner's 2026-12-17 approval of per-record output,
  relayed by the coordinating session) changes 141-01's stream: not every line is a spend
  record any more. Spend records carry `"kind": "spend"`; a not-yet-priced session gets a
  `"kind": "unpriced"` line with no amount. 141-01 AC 5's "yields no record" now holds for
  spend records only. A consumer that sums `amount` must filter on `kind`.
- 141-02 review nits left open: `at` and `branch` of the unpriced line are not pinned to
  values and "last call" is untested (one-call fixture); `--since` keeping a line is
  untested; README tests read to the end of the file; README wording "one object per priced
  unit" and the `--records` help line predate unpriced lines; only Claude Code sessions can
  be unpriced (Copilot and Codex price per call).
