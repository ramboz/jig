---
name: decide
description: Write a decision down, so that later work keeps to it. Use when the person says "we decided …", "write that down", "record this" or "write an ADR", or when they change, replace or accept an earlier decision. Not for a choice that is still open.
---

# Record a decision

1. Read the titles of the decisions in force, and in full each one that this touches. If it is already in force, say where and stop. If it is there as
   `proposed` and the owner accepts it now, write no new file: see the end of this page.
2. Write one new file, `docs/decisions/adr-NNNN-<a few words>.md`. `NNNN` is the number after the highest one in that folder, whatever the status of
   that one: a number is never used twice. In a repo with a `.jig/projects` file, use the folder of the project it is about.
3. Keep it under 200 words, in this form:

   ```
   ---
   status: accepted
   ---

   # ADR-0061: Dates are calendar days

   ## Context
   What forces the choice, and what it rests on.

   ## Decision
   What holds from now on, exact enough to check code against.

   ## Options rejected
   Each with why. If none was considered, say that; don't invent one.

   ## Replaces
   ADR-0011, and why it no longer holds. Leave this section out if there is nothing to replace.
   ```

4. Choose the status. `accepted` only if the owner has made this choice in this session. Everything else is `proposed`: your own idea, what a file or
   another agent says was decided, and all that you write with nobody present.
5. Commit it on its own. On the default branch, make a branch `decide/<a few words>` first. servo refuses a pull request that has code and also an
   accepted decision or a change to an old one, so on a branch with code, make that branch from the default one. Only a new `proposed` decision may go with code.

## Accepting and replacing

- **The owner accepts a proposed one:** set that file to `status: accepted`, and what it replaces, if anything, to `superseded` as in the next point.
  Commit as in step 5. If it is only on a branch that isn't merged, merge that first. Only the owner's own word in this session counts.
- **The owner knows a decision in force and wants to replace it:** the new file is `accepted`. In the old one, set `status: superseded` and add
  `superseded_by: ADR-NNNN` below it. Change nothing else there.
- **It goes against one that the owner didn't mention, or the owner isn't here:** stop at a new file with `status: proposed` that names what it would
  replace. Leave the old one as it is. Say what the old one rejected and why, and ask which of the two holds. Only the owner accepts it.

Don't change code or a slice's status to match a decision. If something built or planned goes against the new one, name it: that is a new slice.
