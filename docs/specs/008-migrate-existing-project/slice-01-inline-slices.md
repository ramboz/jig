---
status: done
---

## Inline slices of spec 008 (v3 index, slice 008-01)

Spec 008: migrate predates slice files (spec 018). Its slices, their statuses and their
acceptance criteria are inline in [spec.md](spec.md), which stays as it is. This
file was added when jig's corpus moved to v3 (slice 137-02) so that `jig lint`
finds a slice file; it adds no work and changes no record. The v2 slice ids below
name sections of `spec.md`, not files. Inline slices that v2 marked
DEFERRED keep their resolution triggers in `spec.md`; `jig status` does not list them.

## Acceptance Criteria

1. Slice 008-01 — migrate-report: v2 status DONE, recorded with its criteria in `spec.md`.
2. Slice 008-02 — rename-decisions: v2 status DONE, recorded with its criteria in `spec.md`.
3. Slice 008-03 — jig-self-migration: v2 status DONE, recorded with its criteria in `spec.md`.
4. Slice 008-04 — slice-to-spec-mapping: v2 status DEFERRED, recorded with its criteria in `spec.md`.
5. Slice 008-05 — scaffold-init --migrate suggestion: v2 status DONE, recorded with its criteria in `spec.md`.
