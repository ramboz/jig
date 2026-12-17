---
status: DRAFT
---

## Slice 139-02 — `jig check --json`

**Goal:** a dispatcher or dashboard reads a check's outcome without parsing stderr.

**Acceptance Criteria:**

1. `jig check --turn --json` and `jig check --pr --json` print one JSON object on stdout:
   `{"version": 1, "ok": true}` or `{"version": 1, "ok": false, "code": "<REASON>",
   "kind": "substantive"|"overhead", "detail": "<text>"}`. Exit codes are unchanged (0 or 1).
2. Progress lines still go to stderr; the `BLOCK` line is still written.
3. Without `--json`, stdout and stderr are unchanged.
