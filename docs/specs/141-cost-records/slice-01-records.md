---
status: DONE
---

## Slice 141-01 — `cost.py --records`

**Goal:** gauge reads `cost.py`'s attributed spend as one JSON object per priced unit, with
the same totals the report prints.

**Acceptance Criteria:**

1. `cost.py --records` prints JSON Lines on stdout: one object per priced model call where
   the host itemises it, and one per session remainder the host counted but did not itemise.
   `--host`, `--project`, `--ticket` and `--since` select records as they select report rows.
2. Every record carries the spend-record v1 required fields: `v` (1), `host`, `session` (the
   host's full session or thread id), `at`, `amount`, `unit` (`usd`, `credits`, `tokens`),
   `model`, `agent`, `skill`, `project`, `activity`, `activity_source`, `release`, `spec`,
   `slice`, `item_source`, `run_id`, plus `tags` (the `jig tag` pairs in force).
3. Values follow the schema: enums, the `owner/name` project pattern (`null` when the host
   gave no such name), `NNN` spec and `NNN-MM` slice patterns, `null` for an unattributed
   dimension (never a placeholder like `(none)`), `activity_source` `none` when `activity`
   is null and `item_source` `none` when spec and slice are null. A test validates every
   record against the schema's rules.
4. Records also carry `cwd` and `branch` where the host's log has them, the raw `ticket`
   and its evidence, and cost.py's own `task` word, so nothing the report knows is lost.
5. On gauge's synthetic pegboard fixtures (vendored under `v3/tests/fixtures/pegboard/`),
   records sum per host to the report's totals: $1.50, 5.0 credits, 9,000 tokens; a session
   with no recorded cost yields no record.
6. With no matching records it prints nothing and exits 0; with no logs it exits 1 as today.
   Without `--records`, every existing output is unchanged.
7. `v3/README.md` documents the fields and each difference from spend-record v1.

**Check:** `python3 -m unittest discover -s v3/tests -q`
