---
status: done
---

## Inline slices of spec 003 (v3 index, slice 003-01)

Spec 003: spec-workflow promotion predates slice files (spec 018). Its slices, their statuses and their
acceptance criteria are inline in [spec.md](spec.md), which stays as it is. This
file was added when jig's corpus moved to v3 (slice 137-02) so that `jig lint`
finds a slice file; it adds no work and changes no record. The v2 slice ids below
name sections of `spec.md`, not files. Inline slices that v2 marked
DEFERRED keep their resolution triggers in `spec.md`; `jig status` does not list them.

## Acceptance Criteria

1. Slice 003-01 — lifecycle-helper: v2 status DONE, recorded with its criteria in `spec.md`.
2. Slice 003-02 — anti-horizontal-phasing-check: v2 status DEFERRED, recorded with its criteria in `spec.md`.
3. Slice 003-03 — reserve-spec-on-main: v2 status DONE, recorded with its criteria in `spec.md`.
4. Slice 003-04 — auto-tick-review-passed-on-transition: v2 status DONE, recorded with its criteria in `spec.md`.
