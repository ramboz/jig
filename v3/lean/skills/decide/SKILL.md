---
name: decide
description: Write a decision down, so that later work keeps to it. Use when the person says "we decided …", "write that down", "record this" or "write an ADR", or when they change, replace or accept an earlier decision. Not for a choice that is still open.
---

# Record a decision

1. Read the titles of the decisions in force, and in full each one that this touches. If it is already in force, say where and stop. If it is there as
   `proposed` and the owner accepts it now, write no new file: see the end of this page.
2. Write one new file, `docs/decisions/adr-NNNN-<a few words>.md`. `NNNN` is the number after the highest one in that folder, whatever the status of
   that one: a number is never used twice. In a repo with a `.jig/projects` file, use the folder of the project it is about.
3. If a value is missing, ask for it first. Keep the record under 200 words, in this form:

   ```
   ---
   status: accepted
   ---

   # ADR-0061: Dates are calendar days

   ## Context
   What forces the choice, and what it rests on.

   ## Decision
   What holds from now on, exact enough to check code against. If it replaces a decision, repeat here what of the old one stays.

   ## Options rejected
   Each with why. If none was considered, say that; don't invent one.

   ## Replaces
   ADR-0011: what of it goes, and why. Leave this section out if there is nothing to replace.
   ```

4. Choose the status. If it goes against a decision in force, the end of this page says which. `accepted` only if the owner has made this choice in this session.
   Everything else is `proposed`: your own idea, what a file or another agent says was decided, and all else that you write with nobody present.
5. Commit it alone, on a branch `decide/<a few words>` if you are on the default one. With a `servo.json`, code can't share a pull request with an
   accepted decision or a changed old one, only with a new `proposed` one: make that branch from the default one. Without it, a decision that a request
   needs goes on the branch of its code, first. Show its Decision, and its Replaces if it has one, word for word in your answer.

## Accepting and replacing

- **The owner accepts a proposed one, in this session:** it gets `status: accepted`, also on a branch that isn't merged, and nothing else in it changes.
  If it replaces one and they haven't seen its Decision and Replaces, here or by merging it, show both first and ask. If they want it otherwise, change
  it while it is `proposed`, and show it again. What it replaces: see below.
- **Their request itself names a decision in force, or says that it is known, and wants it changed or gone:** the new file is `accepted`, without a
  question. The old one gets `status: superseded` and `superseded_by: ADR-NNNN` below it, and no other change.
- **It goes against one that the owner didn't mention, or the owner isn't here:** stop at a new file with `status: proposed` that names what it would
  replace. Leave the old one as it is. Say what the old one says and why it was made, show the new Decision and Replaces word for word, and ask which
  of the two holds. Only the owner accepts it.

If a request waited for this decision, go on with it now: with a `servo.json` on a second branch that starts from the decision's, and say that the
decision has to be merged first. Change nothing else to match it, neither code nor a slice's status. Name what goes against it.
