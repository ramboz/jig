---
status: accepted
---

# ADR-0007: How specs, slices and decisions are named, numbered and marked

## Context

People, jig, servo, hopper and gauge all go by these names. They end up in branches and history, so they are hard to change later.

## Decision

1. **Decisions are `docs/decisions/adr-NNNN-name.md`.** The folder's name is plain English, and the file still says what it is when someone links to it elsewhere.
2. **A slice's id is `007-02`,** from `docs/specs/007-name/slice-02-name.md`. One lowercase letter names a part of a split slice: `007-02a`. Each part is a slice with its own status.
   A slice file whose name gives no id is a finding of `jig lint`, unless it is already `done`.
3. **A repo with several projects lists them in `.jig/projects`,** a name and a folder in each line. Its folder holds `specs/` directly. Ids then start with the name: `shop/007-02`. With one project on the list, or
   none, they don't.
4. **The `status:` at the top of the file counts.** One in the text below is only a copy. It is used only if a decision has none at the top.

## Options rejected

- **`docs/adrs/0014-name.md`.** One has to know the term, and the bare number says nothing elsewhere.
- **A new number for a split slice.** The link to the slice it came from is lost. **Any ending, such as `01.1`:** one can't tell where the id ends.
- **Find projects by the shape of their folders.** That also finds test data and copies. **One line of numbers for all projects:** they would no longer be independent.
- **Refuse a file whose text doesn't repeat the status in an exact form.** People write that text as they like.
