# B-unattended-stop-runs-trailer-command

**Status:** fixed. The owner approved recording it (2026-12-21), then chose the fix: "nudge for proof, and have CI
enforce it" (option 1 below).
**Severity:** high for unattended runs (a permission bypass); none found for attended Stop hooks.
**Reported by:** servo's bug 016 work (documented limit 1), confirmed in jig.
**Confirmed on:** `v3-poc` at 538a5ac (3.0.0-beta.14). First read at 2178b1e (beta.13); the code has not changed.
**Test:** `v3/tests/test_teeth_trust.py` (`python3 -m unittest test_teeth_trust`, run from `v3/tests`); the fix's teeth.

v3 has no numbered bug files: a fix is recorded by its `Jig-Bug` trailer. This note sits under `docs/bugs/` with a
`B-` slug, the fix skill's name form, to keep the analysis and the options that were not taken.

## The bug

`check.py` (`_check`, the `todo` loop, about lines 398–418) takes the `cmd:` part of a `Jig-Bug` commit's
`Jig-Teeth: base:<sha> cmd:<command>` trailer, `shlex.split`s it and passes it to `teeth.prove`, which runs it in a
base worktree and then in the repo. `--turn` runs the newest Jig-Bug's command; `--pr` runs every one.

Under `PEGBOARD_UNATTENDED=1`, `hook.stop` runs `check(cwd, "turn")` at every stop that changed work. An unattended
worker writes its own commit messages, so it can write `Jig-Teeth: base:x cmd:<any command>` on a `Jig-Bug`
commit, and the hook runs it. The only condition is that the command names a changed test file's stem
(`TEETH_VACUOUS` otherwise), which an extra argument satisfies:
`cmd:sh -c 'git push origin HEAD:main' test_mod`.

Hooks run outside the host's tool permissions. A worker that servo grants only exact commands, with `git push` and
edits to its oracle and `.servo/` denied, can push, rewrite the oracle or send data out through the hook. This does
not need servo to grant `jig check` to the worker: the Stop hook alone is enough.

## What was checked

| Case | Runs the trailer's command? | Evidence |
|---|---|---|
| Stop hook, `PEGBOARD_UNATTENDED=1` | **yes** | `test_unattended_stop_hook_does_not_run_a_trailer_command` (expected failure) |
| Stop hook, attended (no signal) | no: `hook.stop` runs `check(cwd, "secrets")`, which returns after the secret scan | `test_attended_stop_hook_does_not_run_a_trailer_command` (passes, a guard) |
| `jig check --turn` run by an attended agent | yes, but as the agent's own tool call, under the host's permissions. The prompt shows `jig check --turn`, not the trailer's command, so approving it approves whatever the branch's trailers say | read of `check.py` |
| `jig check --pr` in CI | yes, every Jig-Bug's command | read of `check.py`; see below |

**CI (`--pr`).** CI runs the PR's code anyway (its tests, its build), so a trailer command adds no reach that the PR's
test files do not already have, as long as the jig-check job holds no secrets and no write token beyond what a PR
job is given. That is acceptable only while it stays true; a jig-check job given a deploy key or a
`contents: write` token would make it an escape for whoever can push a PR branch. jig's own `jig-check.yml` already
holds to this: it runs on `pull_request` (not `pull_request_target`) with `contents: read`, and its header says the
job executes PR code through the Jig-Teeth command.

## Why "approved commands only" does not close it

The teeth command runs the test files the commit changed: `teeth.prove` copies them into the base worktree and runs
the command against them. A worker that writes `test_mod.py` with `os.system("git push ...")` in it gets the same
escape through an approved `python3 -m unittest test_mod`. Matching the command against an allowlist stops free text
in the trailer but not worker-written code in the test. The hook would still run worker-authored code outside the
worker's grant. So the boundary is "the unattended hook runs no code from the branch", not "the hook runs only approved
command shapes".

## Related finding (separate bug, not in this record's test)

The Stop hook runs `git` in the worker's repo, attended or not, and git runs repo-local config: a `core.fsmonitor`
command runs on `git status`/`diff`, a `post-checkout` hook on `git worktree add`. Checked by hand: with
`core.fsmonitor` set in `.git/config`, an attended `jig hook stop` ran it. A worker needs to write `.git/config`
(or `.git/hooks/`) for this, which servo's grant may already deny; if not, it is the same escape without any trailer.
A fix would run jig's git with `-c core.fsmonitor=false -c core.hooksPath=/dev/null` (in `gitx.GIT_CMD`, the raw
`subprocess.run(["git", ...])` calls in `gitx.py`, and `teeth.leg_at_base`'s `worktree add`). It is recorded here so
it is not lost; it needs its own `Jig-Bug` and test.

## The fix (option 1)

- `check.check` takes a `deferred` list. With one, `--turn` runs no Jig-Teeth command: it still checks, without
  running anything, that the command names a test file the fix changed (`teeth.names_a_test`, so that
  `TEETH_VACUOUS` still blocks), and adds the bug to the list. `--pr` ignores the list and runs every command.
- `hook.stop` passes the list only when unattended. When the check passes and the list is not empty, the hook does
  not block (the agent cannot clear it there) but says, as a `systemMessage`, that the test was not run, that CI's
  `jig check --pr` runs it, and to run it itself if it may and say in its hand-off that CI proves it.
- `jig check --turn` run by hand is unchanged: it is the agent's own tool call, under the host's permissions.
- Behaviour that changes: the unattended Stop hook no longer blocks on `TEETH_VACUOUS` (when the command names a
  changed test), `TEETH_COLLECTION_ERROR`, `TEETH_HEAD_NOT_GREEN`, `TEETH_ENV`, `TEETH_NO_TESTS` or
  `TEETH_ALREADY_FIXED`; CI's `--pr` finds them. Tests that pinned those hook blocks now run `jig check --turn` or
  `--pr` instead. Specs 138 and 151 are not amended: their criteria on the test run are about the
  attended hook (151-01 AC 2, unchanged) and the advice text (151-03), which `jig check --turn` still prints.

## Fix options (as recorded before the owner chose)

1. **Skip teeth at `--turn` when unattended (recommended).** In `check._check`, when `mode == "turn"` and the
   unattended signal is set, do not call `teeth.prove`; add a gap (for example `TEETH_DEFERRED`, "the proof runs in
   CI, `jig check --pr`") so the hand-off says what is unproven. CI, which runs PR code by design, does the proof.
   About 5 lines in `check.py` plus a reason line in `reasons.py`; the plugin is at 2,580 of 3,000 lines
   (`test_size.py`). Cost: an unattended worker gets no local red/green from the hook; it can still run its test
   under its own grant (servo decides whether to grant it), where the host's permissions apply. The signal would then
   be read in `check.py` as well as `hook.py`; `test_the_name_lives_in_one_constant` wants one constant, so the
   check should take a flag from `hook.stop` (for example `check(cwd, "turn", run_teeth=False)`) rather than read
   the variable itself.
2. **Run only repo-approved commands when unattended.** An allowlist read from the base (like `.jig/secret-allow`:
   branch-added entries do not count). It stops free text in the trailer but, as above, not worker-written test
   code, so it does not close the bypass; it also costs a matcher and a new file format. Not recommended.
3. **Run the hook's teeth in a sandbox** (no network, read-only repo). Would close it and keep local proof, but jig
   has no portable sandbox across Linux, macOS and Windows, and it is far over the line budget. Not recommended for
   3.0; servo could offer a sandboxed runner instead.
4. **Leave jig as is and have servo stop the hook** (unset `PEGBOARD_UNATTENDED` or drop jig's Stop hook for
   workers). Loses the strict unattended stop, which ADR-0085 and spec 138 built on purpose. Not recommended.

Recommendation: option 1, together with the related git-config fix as a second, separate bug.
