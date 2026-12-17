---
status: DONE
---

## Slice 141-02 — `--records` lists sessions not yet priced

**Goal:** gauge can show a session that has spend but no host total yet as "not yet priced",
never as zero and never summed.

**Acceptance Criteria:**

1. `cost.py --records` also prints one line per session that has model calls but no cost the
   host recorded: `{"v": 1, "kind": "unpriced", "host", "session", "at", "cwd", "branch",
   "project"}`. `at` is the session's last logged call; `cwd`, `branch` and `project` are
   `null` where unknown, and `project` follows the same `owner/name` rule as spend records.
2. An unpriced line has no `amount` and no `unit`.
3. Every spend record carries `"kind": "spend"` and is otherwise unchanged; it still
   validates against spend-record v1.
4. `--host`, `--project` and `--since` select unpriced lines as they select spend records
   (`--since` on `at`). With `--ticket`, no unpriced line is printed: nothing in it names one.
5. On the pegboard fixtures, Claude session `c-live-0003` gives exactly one unpriced line, and
   the spend records still sum to $1.50, 5.0 credits and 9,000 tokens.
6. `v3/README.md` documents the line and the `kind` field.
