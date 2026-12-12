---
status: DONE
---

## Slice 134-03 — Cost report from the host's own prices

**Goal:** `python3 v3/tools/cost.py` shows where Copilot credits went, by project, task
and ticket, across all recorded sessions.

**Acceptance Criteria:**

1. It reads `session-state/*/events.jsonl` under `$COPILOT_HOME` (default `~/.copilot`) and
   prints credits by project, by task, by ticket and by agent, with the total, the number
   of sessions and the period.
2. Every priced call counts once, including context-compaction calls, and a call copied
   into a second session is not counted twice. When the host's own session total is higher
   than its itemised calls, the difference is shown as `(not itemised)`, so the total
   matches the host. It is dated by the host checkpoint where it first shows.
3. Project is the repository the session ran in, else its folder name. Copilot's own chat
   folders are `(no repository)`. Slice, bug and PR numbers repeat between projects, so
   they are shown with their project.
4. Where nothing names the task (slice 134-04), it is guessed: from a subagent's
   description; in a request worded as a review, everything but a code change is review;
   else from the tools the call used (code and tests are `implement`, decision records and
   architecture docs `architecture`, spec and bug files `spec`, other prose `docs`, plus
   `ship` and `coordinate`), and a call that only reads takes the task of the next call
   that acts, within the same request; else `research`. Scratch files do not count as work.
   The host prices `compaction` apart. The output says the guess is rough wherever it
   shows tasks.
5. Ticket is a tracker key, a slice id, a bug id or a pull request. Strongest evidence
   first: a `git commit` that names one item, in a trailer or its message (it covers the
   work that led up to it); the slice or bug file in hand; the ids in the latest request;
   a pull-request link. Work with none of these is `(none)`. A subagent whose description names a ticket is charged to it first.
6. The report prints the share of spend resting on each kind of evidence.
7. `--by` takes one or more of `project`, `task`, `ticket`, `spec`, `agent`, `skill`,
   `model`, `session`, `month`, and nests them (`--by project,task`). `--project`, `--ticket`,
   `--since YYYY-MM-DD`, `--top N` and `--json` narrow or reshape the output.
8. A broken line is skipped. A missing folder, or logs with no prices, gives a plain
   message and exit code 1, never a zero total.
9. It writes nothing, makes no network call, and prints no request text. Sessions show a
   name only when the owner or another session gave it one, never Copilot's automatic one.
10. It is not part of the plugin: `v3/plugin` does not grow.
11. `v3/README.md` gives the measured accuracy of ticket and task, and how it was measured.

**Check:** `python3 -m unittest discover -s v3/tests -q`, and a run on the owner's real
logs whose total matches the host's session totals.
