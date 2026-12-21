---
status: draft
---

## Slice 155-01 — `cost.py --cache DIR`

**Goal:** a repeat run gives exactly the same answer in a fraction of the time.

**Acceptance Criteria:**

1. Without `--cache`, output is unchanged and nothing is written. With it, `cost.py` writes only inside DIR, which it
   creates when missing. An empty DIR is a usage error.
2. With `--cache`, standard output and the exit code are the same, byte for byte, as without it: for the default report,
   `--by`, `--json` and `--records`, each with and without `--since` and `--host`, on an empty and on a filled cache.
3. On a second run over unchanged logs, no log is parsed again.
4. A log is read again when what its result depended on has changed:
   - `cost.py` itself;
   - the size or modification time of the log, of a Claude Code subagent file or its `.meta.json`, or of Copilot's
     `workspace.yaml`, or one of these files appearing or going; both are taken before the read;
   - a call it skipped as counted in another log is no longer counted there, or a call it counted now is;
   - for a Codex fork, its parent's history; for a Codex parent, a new fork that needs its history;
   - the project name of a folder it asked about.
5. For Claude Code, Codex and Copilot, AC 2 holds after another log that this one depends on is changed, appears or is deleted.
   The tests for this fail with a cache that looks only at each log's own size and modification time.
6. A missing, corrupt, truncated or unwritable cache gives the output of a run without it, and the same exit code. A folder that
   cannot be written gives one line on standard error.
7. An entry is replaced in one step, so two runs at once are safe.
8. The entry of a log that is gone is deleted by the next run with that DIR. A run with `--host` or `--since` leaves the
   entries of the logs it did not read, and no run deletes a file that is not a cache entry.
9. Entries are plain data: loading one runs no code. They are readable by the user only, and hold no request text, no
   command and no subagent description.
10. The docstring and `v3/README.md` describe the option, what it stores and when it reads again.

**Check:** `cd v3/tests && python3 -m unittest -q test_cost_cache test_cost test_cost_records`
