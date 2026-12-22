---
status: done
---

## Slice 156-03 — A failing teeth leg shows its output

**Goal:** the agent, or whoever reads the CI log, sees why the test failed without running it again. On the base, that also shows
whether the failure is the reported symptom.

**Acceptance Criteria:**

1. When `jig teeth` or `jig check` reports `TEETH_HEAD_NOT_GREEN`, `TEETH_COLLECTION_ERROR`, `TEETH_NO_TESTS` or `TEETH_ENV`,
   stderr shows the end of the output of each leg that caused it, and names the leg (base, fix parent or HEAD).
   For the last three codes those are the legs with that result: if HEAD fails on an import error too, it is shown beside the base.
2. When `jig teeth` succeeds, stderr shows the end of the base leg's failure, so the red can be compared with the report. stdout
   still holds only the `Jig-Teeth:` line.
3. `jig check` shows no test output for a proof that holds.
4. "The end" is the last 20 lines of each stream that are not blank, each cut at 200 characters: stdout first, then stderr.
   (Changed after the slice was done, with the owner's approval: B-teeth-output-hides-failure.)
5. A leg stopped by the time limit says so and shows what it printed until then. A command that could not start says that, and so does a run that
   printed nothing.
6. Each line is escaped and prefixed as other notes are, so test output cannot start a GitHub Actions command.
7. Reason codes, their messages, `--json` output, the Stop hook's output and exit codes stay the same.
8. Output that is not valid UTF-8 does not break the check.
