---
status: DONE
---

## Slice 135-01 — `jig check` and `jig teeth` report each step

**Goal:** someone waiting on `jig check` can see which step is running and how long each
took, so a slow test reads as a slow test and not as a hang.

**Acceptance Criteria:**

1. `jig check --turn` and `jig check --pr` write progress lines to stderr. The first names
   the base it checks against (12-character sha).
2. Each slow step writes its label before it starts and its elapsed time (`12.3s`) when it
   ends, whether it passes or blocks. The slow steps are the secret scan and each run of the
   fix's test: on the base, on HEAD, and with `--pr` on the base branch's tip.
3. A secret-scan result reused from the cache says `cached` instead of a time. A scan
   skipped on the turn path by `JIG_SECRET_SCAN_APPROVED=1` says it was skipped.
4. When nothing changed since the base (no code change and no slice flipped to done), the
   check says so before `ok`.
5. stdout is unchanged: `jig check: ok` on success and nothing on a block. On a block the
   `BLOCK` line is the last line on stderr.
6. `jig teeth` writes the same lines for its two test runs. Its stdout is still only the
   `Jig-Teeth:` line.
7. The Stop hook writes no progress: on stdout only its decision JSON (or nothing), on
   stderr nothing.
8. The Stop hook in `hooks.json` (Claude Code and Codex) has a `statusMessage` naming the
   check.

**Check:** `python3 -m unittest discover -s v3/tests -q`
