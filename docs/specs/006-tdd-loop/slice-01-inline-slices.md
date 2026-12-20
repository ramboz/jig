---
status: done
---

## Inline slices of spec 006 (v3 index, slice 006-01)

Spec 006: tdd-loop (Tier 1) predates slice files (spec 018). Its slices, their statuses and their
acceptance criteria are inline in [spec.md](spec.md), which stays as it is. This
file was added when jig's corpus moved to v3 (slice 137-02) so that `jig lint`
finds a slice file; it adds no work and changes no record. The v2 slice ids below
name sections of `spec.md`, not files. Inline slices that v2 marked
DEFERRED keep their resolution triggers in `spec.md`; `jig status` does not list them.

## Acceptance Criteria

1. Slice 006-01 — tdd-helper: v2 status DONE, recorded with its criteria in `spec.md`.
2. Slice 006-02 — ac-coverage: v2 status DEFERRED, recorded with its criteria in `spec.md`.
3. Slice 006-03 — pre-commit-gate: v2 status DEFERRED, recorded with its criteria in `spec.md`.
4. Slice 006-04 — missing-module-exit-code: v2 status DONE, recorded with its criteria in `spec.md`.
5. Slice 006-05 — custom-test-command: v2 status DONE, recorded with its criteria in `spec.md`.
