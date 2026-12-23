---
name: spec
description: Turn a feature request into a spec with numbered acceptance criteria and small slices. Use when the user asks for a new feature, capability or behaviour change and no spec exists yet, or says "write a spec", "plan this feature". Not for a trivial tweak (copy, colour, spacing): commit that with `Jig-Trivial: <why>`. Produces docs/specs/NNN-name/ files that `jig lint` accepts.
---

# Write a spec

A spec is a few files in `docs/specs/NNN-name/`. If the owner already gave you spec
text, put it in these files rather than rewriting it, and ask only about real gaps.
`<jig>` is the jig command from the session context.
First run `<jig> tag task=spec item=<NNN>` (see "Tagging work" in the context).

## Layout

```
docs/specs/NNN-name/spec.md          why, scope, non-goals, the list of slices
docs/specs/NNN-name/slice-01-x.md    one slice: what it delivers, its acceptance criteria
docs/specs/NNN-name/slice-02-y.md
```

`NNN` is the next free number under `docs/specs/`. Slice ids are `NNN-MM`
(for example `007-02`); you will name them in commit trailers. To split a slice, add a letter: `slice-02a-x.md` is `007-02a`.
In a repo with a `.jig/projects` file, put the spec in the `specs/` folder of the project it is for, and take the
next number there. When the file lists several projects, ids start with the name: `one/007-02`. Ask if it is not clear which project.

Every file starts with frontmatter and nothing else is required in it:

```
---
status: draft
---
```

`status` is `draft` (being written), `ready` (the owner or you agreed it is buildable)
or `done` (built and reviewed). Only the `build` skill sets `done`.

## Steps

1. Read the request. Look at the code it touches and at existing specs for style.
2. Resolve unknowns by reading code first. Ask the owner one question at a time, only
   for decisions that change what you build (scope, behaviour, compatibility).
3. Write `spec.md`: the problem in plain words, what is in scope, what is explicitly not.
4. Cut the work into slices. Each slice is a thin end-to-end piece that can be built,
   tested and reviewed alone. Prefer two or three slices to ten.
   If something can only be seen after a deploy, make it its own last slice: its criteria
   say who checks what, and where. It needs no code and stays `ready` until the check has
   passed; `build` then records it.
5. In each slice file, write an `## Acceptance Criteria` section with numbered items.
   Each item is one observable behaviour that a test can check ("1. `--limit 0` prints
   nothing and exits 0"). Include the awkward cases: empty input, bad input, existing
   behaviour that must not change.
   An item with a limit, a range, a rounding or a format gives example inputs with their
   outputs; for a limit, the value at it and the next one past it: "Over $100 gets 10% off:
   a $100 order costs $100, a $100.01 order costs $90.01". Without them, an agent can misread
   the words and write a test that agrees with the misreading.
6. In plan mode (Claude, Copilot, Codex), present the spec as the plan and write the files
   only once the owner approves it. Only the owner's own approval counts, not an
   autopilot or coordinator auto-approval.
7. Run `<jig> lint` once the files are written (it cannot run in plan mode). It exits 0
   or names the file and rule that is wrong. Fix and rerun.
8. List any open questions before marking the spec `ready`; resolve or ask about each.
   Then set `status: ready`. If the owner must approve first, ask once and wait.

## Rules

- Acceptance criteria are the contract: the reviewer checks the build against them.
  Do not edit them after review starts without telling the owner.
- Do not write implementation steps into the spec; leave the how to `build`.
- Keep it short. A slice file that needs more than a page should be two slices.

Next: use the `build` skill for each slice, in order.
