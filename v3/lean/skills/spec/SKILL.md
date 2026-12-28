---
name: spec
description: Plan work before there is code, as small slices with numbered criteria and acceptance tests. Use when asked for a plan, a spec or a design, also for something small, such as "plan a way to …" or "write a spec for …". Use it too for a request with three parts or more that could each be merged alone and are each worth a review of their own, even if they serve one aim. Bugs are such parts too, unless they take a few lines and leave nothing to decide. Not for a smaller request (build it directly) or a smaller bug report (use `fix`), unless a plan is asked for.
---

# Plan work

1. If nobody asked for a plan, first name the parts you found. Read the code and, in full, the decisions it touches. What only the owner can say goes into
   the plan as an open question; for the rest take the simplest reading and list it. On the default branch, or one with code, make a branch `plan/<a few words>`.
2. Write these files, for something small too, where one slice is enough. `NNN` is the next free number. With a `.jig/projects` file, use that project's folder.

   ```
   docs/specs/NNN-name/spec.md            starts with its `status:`, as a slice does; why, what is in, what is not, the slices in order
   docs/specs/NNN-name/slice-01-name.md   one slice
   acceptance/test_NNN_01.py              its acceptance tests, named as the project's test runner expects
   ```

3. Cut it into slices that can each be built, tested and merged alone, and no finer: two or three are better than ten. Each part you counted is one, and so is each separate bug.
   Cut a part further only where **SPIDR** helps: by **path** (the usual way first), **interface** (one command or screen), **data** (one kind) or **rules** (a few simple ones). If
   you can't plan without an answer, a **spike** finds it out now, for `spec.md`. A slice goes from what a user calls to what they get, never one layer. One looks like this:

   ```
   ---
   status: ready
   tests: acceptance/test_004_02.py
   needs: 004-01
   ---

   # 004-02: A discount for large orders

   ## Acceptance Criteria

   1. Orders over 100 EUR get 10% off: 100.00 costs 100.00, and 100.01 costs 90.01.
   ```

   `needs:` is there only if it builds on other slices, one or a list: `[001-01, 001-02]`. The slice of a bug has a title that starts with "Fix": that makes it a bug fix.
4. Each criterion is one behaviour that a test can check. Each limit, range, rounding or format has example inputs with their outputs; a limit has the
   value at it and the next one past it. Include bad and empty input, and what must not change. Leave out how to build it. The builder may have nobody
   to ask and no network, and can't change a file under `owner_files` in `servo.json`. If a slice needs a new package or such a change, put it in this
   plan if each file it changes is in `owner_files` or is docs. If not, say that it needs its own pull request, merged before the slice is built.
   **Say where it ends.** A format, free text or whatever a user types has rare cases without end, and a reviewer fails the slice for each true one that you
   left open. List in `spec.md` what doesn't count, with an example each and what happens to it. If you can't say where it ends, cut the slice smaller.
5. Write the acceptance tests, one file per slice, named in its `tests:`, at least one test per criterion, through what a user calls. The rule never
   to change `acceptance/` has this one exception: a plan. Once merged, they are the owner's. See them fail because the behaviour is missing, not
   because the test is wrong; only one for what must not change passes already. They run for good, so no network and no real clock. If an earlier
   slice's test expects what this plan changes, take that check out and put the new one in this slice's file. If none is left,
   delete the old file and the earlier slice's `tests:` line.
6. Before the owner sees it, have a fresh agent compare the plan and its tests with the decisions, once. Give it the files, not your story. Ask what
   goes against a decision in force, what a decision asks for that is left out, and which likely inputs the plan is silent about. Fix what is right.
7. Run `jig lint` if there is a `jig` command. Commit the plan alone, and don't push unless the person asks.
8. Tell the person the slices, the open questions, what you chose for them, which checks you took out of an earlier slice's file, and: **merging the plan is the approval.**
   Plan and code don't go into the same pull request, so don't start building here. A slice with an open question stays `draft` until it is answered.

## When a decision stands in the way

If the feature can't be had without going against a decision in force, stop. Write the replacement you propose with the `decide` skill, as `status: proposed`, and say so.
Leave the code and the status of existing slices alone; a new slice that depends on it stays `draft`.
