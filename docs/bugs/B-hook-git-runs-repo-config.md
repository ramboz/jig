# B-hook-git-runs-repo-config

**Status:** recorded, not fixed. The owner asked for it to be filed (2026-12-21) and has not chosen a fix: the
decision needs more context (below).
**Severity:** depends on the host's grant. High where an agent can write `.git/config` without a permission prompt
(an unattended worker whose grant does not cover `.git/`); low otherwise.
**Found while recording:** B-unattended-stop-runs-trailer-command (same escape class, different path).
**Confirmed on:** `v3-poc` at 538a5ac (3.0.0-beta.14).
**Repro test:** `v3/tests/test_git_config_trust.py` (`python3 -m unittest test_git_config_trust`, run from
`v3/tests`). Both cases are strict `expectedFailure`s: a fix makes them pass, and unittest then fails the run until
the decorators are removed. That removal, with the fix, is the fix's teeth. The fix should use
`Jig-Bug: B-hook-git-runs-repo-config`.

## The bug

jig's hooks run `git` in the agent's repo (`gitx.git`, `GIT_CMD`, and raw `subprocess.run(["git", ...])` calls in
`gitx.py` and `check.py`). git runs commands named in the repo's own config. With `core.fsmonitor` set to a command
in `.git/config`, the Stop hook ran it, **attended and unattended**: the attended hook still runs the secret scan
and the work fingerprint (`hook._work`), which call `git status`/`git diff`.

Hooks run outside the host's tool permissions, so an agent that can write `.git/config` but is denied, say,
`git push` gets that command run anyway. Writing `.git/config` needs either `git config` (a shell command the host
can deny) or a file edit to `.git/` (a write the host may or may not cover).

## Why this needs more context before a fix

- **Which config is reachable.** `core.fsmonitor` is confirmed. Other repo-config commands git may run from jig's
  calls, not yet checked: `post-checkout` hooks (`.git/hooks` or `core.hooksPath`) on `git worktree add` in
  `teeth.leg_at_base`; `diff.<driver>.textconv` and `filter.<driver>.*` when `.gitattributes` names a driver the
  config defines; `core.pager`/`pager.*` (jig captures output, so likely not); `core.sshCommand` (jig does not
  fetch). A fix should be a list checked against these, not one flag.
- **Who it threatens.** A cloned or pulled repo cannot ship `.git/config`, so a collaborator cannot plant it; CI
  checks out PR code into a fresh `.git`. The exposure is an agent on this machine writing its own `.git/`. That is
  partly the host's job (servo can deny writes to `.git/`), which is why the owner has not decided.
- **What a fix may break.** Some users rely on `core.fsmonitor` for speed in large repos, and on a configured
  `core.hooksPath` for their own hooks; jig's git calls would then be slower, or skip their hooks.

## Fix options (none chosen)

1. **jig's git ignores the repo's command config:** add `-c core.fsmonitor=false -c core.hooksPath=/dev/null`
   (and whatever the list above confirms) to `GIT_CMD`, and route the raw `subprocess.run(["git", ...])` calls
   through it. About 5 lines; the plugin has room under `test_size.py`'s 3,000. Covers attended and unattended.
   Cost: the hooks and teeth worktrees lose the user's fsmonitor and hooks.
2. **Only when unattended:** the same flags, only under the unattended signal. Narrower, but the signal is read in
   `hook.py` only (`test_the_name_lives_in_one_constant`), so it would be passed in, as the teeth fix does.
3. **Leave it to the host:** document that the unattended grant must deny writes to `.git/` (servo's half). No
   jig change.

If the owner wants one: option 1, since the attended hook is exposed too and the flags cost little; with option 3
documented for servo either way.
