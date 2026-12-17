---
status: READY
---

## Slice 139-01 — `jig status --json`

**Goal:** a dispatcher can pick the next ready slice, and a dashboard can show state, from
one stable JSON document.

**Acceptance Criteria:**

1. `jig status --json` prints one JSON object and exits 0:
   `{"version": 1, "specs": [...]}`. Each spec is
   `{"id": "<NNN-name>", "path": "<repo-relative spec.md>", "status": "<status>",
   "release": "<slug>"|null, "slices": [...]}`;
   each slice is `{"id": "<NNN-MM>", "path": "<repo-relative path>", "status": "<status>",
   "spec_trailer": bool, "review": "pass"|"fail"|null}`.
2. Every spec and slice is listed (done ones too), in number order, whatever `--all` says.
   Statuses are lowercased, as `jig lint` reads them; a missing one is `"?"`.
3. With no specs, it prints `{"version": 1, "specs": []}` and exits 0.
4. `version` changes only when a field is removed or changes meaning; new fields may be
   added without a change. The fields are documented in `v3/README.md`.
5. Without `--json`, `jig status` and `jig status --all` print exactly what they print today.
