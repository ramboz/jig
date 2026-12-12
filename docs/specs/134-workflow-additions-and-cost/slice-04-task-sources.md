---
status: DONE
---

## Slice 134-04 — Task from tags and host records before guessing

**Goal:** spend can be sorted into kinds of work (research, architecture, implement,
review, …) exactly where something names the work, in jig sessions and in others, and the
report says how much of it was named and how much guessed.

**Acceptance Criteria:**

1. `<jig> tag key=value …` prints its pairs and exits 0 without changing anything. It
   refuses, with exit code 2, a pair whose key is not lowercase or whose value is empty or
   holds shell punctuation.
2. The report reads a tag from any shell command the host logged in which `jig tag` starts
   a command: at the start, after `;`, `&&`, `|` or a newline, behind `:` or `python3`, with
   or without a path. Words in quotes or in a here-document are not a tag.
3. A tag labels the call that ran it and the later calls of the same agent, until the
   owner's next request (main session) or the end of the agent (subagent). `task=` sets the
   task, `item=` the ticket, and any other key is a dimension: `--by tag.<key>`.
4. A subagent keeps the tags in force where it was started, except `task`.
5. Each call's task comes from the first of: its tag; the subagent's type; the skill loaded
   earlier in the same request; a guess (slice 134-03). The report prints the spend resting
   on each source, and ticket evidence `tag` ranks first.
6. Agent types, skill names and subagent descriptions map to `review`, `debug`,
   `research`, `architecture`, `spec`, `implement`, `ship`, `docs` or `coordinate`. A name
   with no kind in it (`general-purpose`) falls through to the next source.
7. The `spec`, `build`, `fix`, `review` and `decide` skills run the tag for their work.
   `index.md` says how long a tag lasts and to run it again after the owner replies.
8. Tags live only in the host's session log: not in a worktree, a branch or a jig file, so
   deleting a worktree loses none.

**Check:** `python3 -m unittest discover -s v3/tests -q`, and a tag run in a real session
read back from that host's log.
