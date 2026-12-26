---
status: done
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

## Notes

- The trial, 2026-12-26, Sonnet 5.6, 3 sessions, $1.24: 3 of 3 plans have a table "where it ends" with 11 to 14 rows, nearly all of them forms that are left out, each with what happens to it and most with an example, such as thousands separators, a trailing minus and a
  running balance. All three cut the European formats into a second slice.
- The sessions ran behind hopper's walls, where a worker can't start another agent. So criterion 2, the fresh agent's question, is in the text and wasn't tried.
- To stay within 200 lines, the text of the skill is shorter than the first draft, which also asked to offer the limits as a decision.
- The request of the trial was a little longer than criterion 4 has it: it also said to log the amounts as expenses, and that nobody is there to answer questions.
- Reviewed by a fresh agent, passed. On its remark, `build` now gives its reviewer the `spec.md` too, where the list stands. servo's reviewer had it already.
