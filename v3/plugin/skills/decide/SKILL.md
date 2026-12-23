---
name: decide
description: Record a decision as a plain file so a future agent does not undo it. Use when the owner settles a design choice, says "write an ADR", "record this decision", "remember why we chose this", or changes their mind about an earlier decision ("supersede ADR-0012"). Writes a full ADR when there were real rejected alternatives, a one-line entry when there were none.
---

# Record a decision

Decisions live in `docs/decisions/`. Nothing here is generated or gated: you write
plain markdown. `<jig>` is the jig command from the session context.
First run `<jig> tag task=architecture` (see "Tagging work" in the context).
In a repo with a `.jig/projects` file, read `docs/` below as the folder of the project the decision is about; each project
numbers its own ADRs.

## Pick the right home

1. **Full ADR** when the choice has real rejected alternatives that a future agent
   would need to know about to avoid undoing it. This holds even if no module or public
   contract changes.
2. **Light entry** in `docs/decisions/lightweight-decisions.md` when the choice is
   settled, local (one screen, string, asset, setting) and had no real alternatives, but
   a future agent could still undo it by accident.
3. **Nothing** when the code or a commit message already says it.
4. **Not a decision yet:** if it is still open, say so. If the repo has
   `docs/refinement-todo.md`, note it there; do not write it as a decision.

Only record what the owner settled. Never turn your own suggestion into a decision.

## Write a full ADR

File: `docs/decisions/adr-NNNN-<slug>.md`. `NNNN` is the next free four-digit number
(look at the existing files). `<slug>` is a few lowercase words. Use this shape:

```
---
status: Proposed
---

# ADR-NNNN: <the choice, in one line>

## Status

Proposed (<date>).

## Context

The problem and the constraints, in plain words. What forces the decision.

## Options considered

### Option A: <name> (chosen)
What it is, and why it won.

### Option B: <name>
What it is, and why it was rejected.

## Decision

What we will do, in one short paragraph. Start with "We will".

## Consequences

What gets easier, what gets harder, what we give up.

## Assumptions

Facts the decision rests on. If one stops being true, revisit the ADR.
```

Rules:

- At least two options, and each says why it was rejected or chosen. A single-option
  "ADR" is a light entry.
- Keep `status:` in the frontmatter and the `## Status` section in agreement. Values:
  `Proposed`, `Accepted`, `Superseded`.
- Keep it to a page or two. Link the specs or code it governs.

## Frame critique before accepting

Before an ADR is `Accepted`, ask a fresh reviewer subagent (not you) whether the
problem is framed right: is this the real problem, are the options a fair set, is a
cheaper option missing? Give it the ADR and the owner's request, nothing else. This is
a courtesy to the owner, with no gate: nothing blocks the accept. Write the reviewer,
the date and its verdict (and what you changed because of it) in the `## Status`
section in the same edit that sets `Accepted`, for example: `Accepted (2026-01-05). Frame critique by a fresh Opus reviewer:
framing sound; added Option C.` If you skipped it, say that instead.

Set `Accepted` only when the owner agrees; until then it stays `Proposed`.

## Write a light entry

Append a hand-written entry under `## Entries` in
`docs/decisions/lightweight-decisions.md`, in the file's existing format:

```
### 2026-01-15 — Short title

**Decision:** what was decided

**Context:** why — constraint, user feedback, design call

**Scope:** which screen, component, string or asset (not product-wide)

**Commit:** optional SHA or PR
```

If the file does not exist, create it with a `# Lightweight Decisions` heading and
an empty `## Entries` section (no routing rules or template). Read the existing entries first and match them.

## Change of mind: supersede

ADRs are not edited after acceptance, except to mark them superseded. To change a
decision:

1. Write a new ADR (same steps as above). Its Context says what changed, and its
   `## Status` section says `Supersedes [ADR-OLD](adr-OLD-slug.md)`. It sets both
   `status:` and `## Status` itself.
2. In the old ADR, change **both** the frontmatter `status:` to `Superseded` and the
   `## Status` section to `Superseded by [ADR-NEW](adr-NEW-slug.md) (<date>)`. Change
   nothing else in it.

A light entry that is overturned: add a new entry that says so, and leave the old one.
A light entry that has grown real alternatives deserves a full ADR; write one and link it.

## Index and checks

- Do not build an index. If `docs/decisions/README.md` exists, add one line for the new
  ADR by hand, in the format of its neighbours. If it does not exist, do not create it.
- Run `<jig> lint`. It catches duplicate ADR numbers, for instance when two branches
  each took the next number. Renumber yours and fix the links if it fires.
