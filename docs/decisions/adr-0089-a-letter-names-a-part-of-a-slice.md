---
status: Accepted
---

# ADR-0089: one letter after a slice's number names a part of it; a name that gives no id is refused

## Status

Accepted (2026-12-23) by the owner: "Build letter slices". Not frame-critiqued. Adds to the ids in
[ADR-0088](adr-0088-projects-list-and-prefixed-slice-ids.md).

## Context

jig read a slice's id from a file named `slice-NN-name.md` and skipped every other name. Such a slice could be marked `done` with
no proof, and `jig lint` said nothing if the spec had another slice (B-slice-names). The owner sometimes revises or splits a
slice and names the parts with a letter. Ids end up in commit trailers, so their form is hard to change later.

## Options considered

### Option A: accept one lowercase letter, refuse the rest (chosen)

`slice-01a-name.md` is `020-01a`. It covers the owner's use, sorts after `020-01`, and leaves one way to write each id. A slice file
whose name still gives no id is a `jig lint` finding and cannot become `done`.

### Option B: refuse letters too

One form only, and no change for tools that read ids. Rejected: a split slice would need a new number, which loses the link to the
slice it came from.

### Option C: accept any suffix (`01.1`, `01ab`, `01-rev2`)

Rejected: the end of the id and the start of the name are then hard to tell apart, and one slice could be written in several ways.

## Decision

We will accept one lowercase letter right after the number. Each part is a slice of its own, with its own status, trailer and review;
no part, and not the slice it was split from, proves another. A slice file whose name gives no id cannot be flipped to `done`.

## Consequences

- Slices can be split without renumbering the ones after them.
- gauge's spend record allows only `NNN-MM` in `slice`. `cost.py --records` drops the letter there and keeps it in `ticket`, so
  a total by `slice` adds up the parts.
- hopper was not checked with a lettered id.
- `jig lint` leaves an old file alone that is already `done`: renaming it would count as a new flip, which needs proof.

## Assumptions

- 26 parts are enough for one slice.
