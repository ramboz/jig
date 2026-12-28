---
status: accepted
---

# ADR-0009: A choice that could be undone unknowingly gets a decision file; an open question gets a research note

## Context

The choices that matter most are often made in passing, and without a file the next agent undoes them. An investigation that isn't a decision yet had no place at all.

## Decision

- **A choice with rejected alternatives that a later agent could undo without knowing gets a decision file,** also when it changes no interface. What is plain from the code or the commit doesn't.
- **An investigation without a decision yet is a note,** `docs/research/R-NNN-name.md`, with a `status:` of open, concluded, parked or abandoned. When it leads to a decision or a spec, that one names the note, and the note says where
  it went. Two notes with the same number are a nuisance, not a fault.

## Options rejected

- **A decision file only when an interface or a boundary changes.** That misses the choices that are undone most easily.
- **Research in a list of ideas or of postponed decisions.** Long notes can't be found there, and a question that is still open looks like a decision.
- **A command, a checked index and fixed states for notes.** That is machinery before anyone has missed it.
