---
status: DRAFT
---

## Slice 140-01 — A pinned-fetch CI template that `adopt` offers beside the committed one

**Goal:** a repo can run jig's CI check with no copy of the plugin in it, without weakening
the gate.

**Acceptance Criteria:**

1. `v3/ci/jig-check-pinned.yml` checks out the PR head as today, then checks out
   `ramboz/jig` at a full 40-character commit sha (the release tag in a comment beside it)
   into its own workspace directory with `persist-credentials: false`, and runs
   `jig lint` and then `jig check --pr` from that directory.
2. A test fails if the template's checker ref is not a 40-hex sha, if
   `persist-credentials: false` is missing from that checkout, if any step runs the checker
   from the PR head checkout, or if `check` runs before `lint`.
3. The template has no "owner override" step and no base-copy existence check.
4. `v3/ci/jig-check.yml` and `adopt`'s committed-plugin steps are unchanged.
5. `adopt` offers both options and says which repo files each one needs; the pinned one
   needs no plugin directory in the repo.
6. `v3/ci/README.md` states the integrity argument in the spec and the residual (a PR can
   edit the YAML and the pin) with what closes it.
7. `v3/plugin` stays within its line cap, whichever cap the owner sets.
