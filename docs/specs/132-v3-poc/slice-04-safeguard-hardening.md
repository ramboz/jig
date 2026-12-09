---
status: DONE
kind: spike
dependencies: [132-03]
last_verified:
claimed_by:
---

## Slice 132-04 — Safeguard hardening (secret scan and CI gate)

**Question:** Can v3 close the commit secret-scan bypasses and stop a PR from
editing the checker that gates it, without growing the kernel much?

**Goal:** Meet the first two conditions of the owner's conditional go
(ADR-0075 "Owner decision"): "fix the secret check bypass" and "run [the CI
check] from the main head so it cannot modify its own gate". Host parity is
slice 132-05 and out of scope here.

**Acceptance Criteria:**

1. **Committed secrets are caught after the fact.** `jig check` (turn and PR
   mode) scans the added lines of every commit in `base..HEAD`, plus the net
   `base..HEAD` diff, and blocks with `SECRET_COMMITTED`. A secret added in one
   commit and removed in the next still blocks (it stays in history). This is
   independent of how the commit was made, so compound commands, `git -C`
   and pathspec commits are covered. `JIG_SECRET_SCAN_APPROVED=1` skips it only
   in turn mode, never in `--pr`.
2. **The pre-exec scan stays as the first line** and also recognises
   `git -C dir commit`, `git -c k=v commit`, and pathspec / `-a` / `-o` / `-i`
   commits (scans the working tree or `HEAD` rather than only the index).
3. **Deny reason path.** A hook deny also prints a `permissionDecision` JSON on
   stdout, in addition to stderr and exit 2. Whether Copilot surfaces it is
   unverified (see PROBES-s4).
4. **CI runs the checker from the base.** `v3/ci/jig-check.yml` checks out the
   PR head for content and the base SHA into `.jig-base`, and runs `jig check
   --pr` and `jig lint` from the base copy. It fails closed when the base has no
   plugin (the adoption PR needs an owner override). `v3/ci/CODEOWNERS.example`
   covers the workflow, CODEOWNERS and the plugin path.
5. **Honest residual, documented.** Under `pull_request` the workflow YAML
   still comes from the PR head. Mitigations: required status check, CODEOWNERS
   on workflows and the plugin, an org required-workflow ruleset.
   `pull_request_target` is **rejected**: it would run base YAML, but the job
   executes PR code (the teeth test command) with a write token and secrets.
6. **Tests.** Local unit tests for the above, including a functional test that
   a checker vendored in the PR head cannot pass itself when the base copy is
   used. No live GitHub Actions run (nothing pushed).

**Design choice (why post-hoc):** a pre-execution hook sees repo state before
the command runs, so any file created in the same command is invisible, and
shell parsing can never be complete. Scanning what was actually committed at
Stop and in CI is deterministic and form-agnostic. Cost: the secret is already
in local history when caught; the Stop message tells the agent to rewrite it
(`git reset --soft <base>`), and CI blocks the merge of a PR that still has it.

**Live probes (PROBES-s4.md, evidence repo):** compound commit and
`git -C` compound commit were allowed pre-exec, then blocked at Stop with a
reason the agent saw; the agent rewrote history and the final stop was clean.
Pathspec could not be exercised live (the model refuses to write the key);
unit-tested only. About 24 of 60 credits used.

**Size:** `v3/plugin` +85 / −6 lines (see `git diff --stat -- v3/plugin`).

**Still named risks (out of scope):** protected-file edits via shell redirect,
`+refspec` pushes, `git clean -fdx`, a secret already pushed before CI runs,
and a PR that deletes or edits the workflow YAML itself.

Review (Opus) fixes applied: lint runs before check in CI; short-option clusters (`-qm`, `-mwip`) are not pathspecs. Accepted: the PR-mode secret scan has no override, so a heuristic false positive in history needs a history rewrite (named risk).

**Outcome:** Conditions 1 and 2 of the owner's conditional go are built: committed secrets
are caught at Stop and in CI, and CI runs the checker from the base. Residuals stay named
above and in ADR-0075 risks 7, 8 and 15. A later cross-review reopened the scan's
binary-file, `+++`-line and merge-commit gaps; they are closed in the follow-up fix commit.

**DoD:**

- [x] Acceptance criteria met with evidence (local tests and live probes above).
- [x] `python3 -m unittest discover -s v3/tests -q` passes.
- [x] `check-board` clean.
