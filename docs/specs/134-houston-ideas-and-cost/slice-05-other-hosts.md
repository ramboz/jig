---
status: DONE
---

## Slice 134-05 — Claude Code and Codex, in their own units

**Goal:** the cost report covers every host jig runs on, each in the unit it records.

**Acceptance Criteria:**

1. It reads Claude Code transcripts (`projects/*/*.jsonl` and their `subagents/` under
   `$CLAUDE_CONFIG_DIR`, default `~/.claude`) and Codex threads (`sessions/**` and
   `archived_sessions/` under `$CODEX_HOME`, default `~/.codex`).
2. Each host is reported apart in its own unit: Copilot credits, Claude Code dollars, Codex
   tokens. Units are never added together. `--host` picks one; `--json` lists one section
   per host.
3. Claude Code: a session's dollar total per model (its last `cost-state`) is split over
   that model's calls by their tokens, at per-kind prices (input, output, cache read, cache
   write, web search) fitted to Claude Code's own cost records; no price table of our own.
   What the host counted beyond the calls in the transcript is `(not itemised)`, so the
   total matches the host's.
4. One Claude Code process keeps one running total across the sessions it runs in turn.
   Each session is charged only what it added to the one before it, in the order of that
   total, whatever the files' dates or `--since`. Runs that only share a start time keep
   their own totals.
5. A session with no recorded cost (still running, or an older version) is left out, and
   the report says how many there were in the period.
6. A Claude Code message copied into a second transcript counts once.
7. Codex: each token count is one call, counted once; commands inside its scripts are read
   like shell commands. A subagent thread's role is its agent; it keeps its parent's tags
   but `task` (its parent's own and those the parent kept) and the request the parent was
   on. A forked thread is read by its own header, not the copy of its parent's, and the copy
   of its parent's history that older versions open it with is not counted again; a forked
   conversation is a child of the thread it was forked from. A thread Codex starts on its
   own (`guardian`) is a subagent, not the main session, and its prompts are not requests.
8. Requests, skills and subagents are read as for Copilot: the host's notes (task
   notifications, peer messages, its own nudges, compaction summaries, interruption
   markers) are not requests, and the owner's words after a host reminder are; a Codex
   request is the owner's `UserMessage` item; a
   slash command that loads a skill, or the Skill tool, loads a skill, and a built-in one
   (`/model`) does not; a subagent's type comes from its metadata, and its work belongs to
   the request in force where it was started.
9. Project is the repository the host recorded (Copilot, Codex), else `owner/name` from
   the git config of the repository a worktree was made from; else the folder name.
   Scratch folders and Codex app chats, named after the request, are `(no repository)`.

**Check:** `python3 -m unittest discover -s v3/tests -q`, the Claude Code total compared
with the sum of each process's own running totals, and the fitted prices compared with
Claude Code's recorded totals.
