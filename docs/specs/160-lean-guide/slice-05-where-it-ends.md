---
status: ready
---

# 160-05: A plan says where a slice ends

In the demo, two of six slices got stuck: they read Markdown, and the plan never said how much of Markdown counts. Each review found another rare case that was true. What got them through was a decision that leaves
three rare forms out, and a stronger model.

## Acceptance Criteria

1. The skill `spec` asks for what doesn't count, each with an example and what happens to it, whenever a slice handles input without a clear end, and has a slice cut if nobody can say where it ends.
2. The fresh agent that compares the plan with the decisions also names inputs that can happen and that the plan is silent about.
3. The limits on length of [160-02](slice-02-skills.md) still hold.
4. Tried in Claude Code, three times: "plan a way to read the amounts from a pasted bank statement", on hopper's `tally` test project. In at least 2 of 3, the plan names forms that it leaves out, with an example and what happens to them. The results
   are in the notes. Expected cost: about $1.
