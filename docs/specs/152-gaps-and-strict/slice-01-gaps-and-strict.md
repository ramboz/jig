---
status: ready
---

## Slice 152-01 — `jig check` lists every gap; a PR with gaps passes with a warning unless `--strict`

**Goal:** a gap the owner accepted does not turn CI red, a secret or a false claim always does, and whoever asks
the user sees every gap at once.

**Acceptance Criteria:**

1. `jig check --pr` with gaps and nothing refused exits 0. stderr has one `GAP <code>` line per gap. The result
   line says how many gaps there are and never contains `jig check: ok`, which still means proven.
2. `jig check --pr --strict` behaves as `jig check --pr` did: it stops at the first gap or refusal and exits 1.
3. With `PEGBOARD_UNATTENDED=1`, `jig check` is strict without the option.
4. A secret, a test shown not to prove the fix, or a review that did not pass exits 1 without `--strict`, also
   when there are gaps that an earlier version would have stopped at first.
5. `jig check --pr` with no base at all, or only the branch's own pushed copy, exits 1 without `--strict`.
6. `jig check --turn` still exits 1 on any gap, and now names every gap it can find, not only the first.
7. `--json` adds `gaps`, a list of `{"code", "kind", "detail"}`. `ok` still mirrors the exit code. When it is
   false, `code`, `kind` and `detail` are there as before.
8. On GitHub Actions, `--pr` also writes its gaps to the job summary in plain words and shows them as one warning,
   also when something else is refused. Elsewhere it does neither. Text from the PR cannot add a workflow command to
   the output of `jig check` or `jig lint`.
9. The Stop hook's decisions and messages do not change.
10. The CI template, its README, the `adopt` skill and `v3/README.md` say that gaps only warn and how to add
    `--strict`.

**Check:** `python3 -m unittest discover -s v3/tests -q`.
