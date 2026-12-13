---
status: DRAFT
---

## Slice 137-01 — v3 on `main` beside v2

**Goal:** `main` carries v3 as well as v2, `v3-poc` retires, and nothing changes for
someone who installs or updates v2.

Three things react to v3's files once they are on `main`, so the landing needs more than
the fast-forward:

- release-please runs on every push to `main`. It would propose a v2 release (2.19.0)
  whose notes list v3's 19 `feat` commits.
- Copilot reads the root `.plugin/marketplace.json` (v3's, added in slice 132-08) before
  `.github/plugin/marketplace.json` (v2's). With both on `main`,
  `copilot plugin marketplace add ramboz/jig` would offer `jig-v3` to v2 users.
- v3's install route is `marketplace add ramboz/jig#v3-poc`, which stops updating once
  `v3-poc` retires.

**Acceptance Criteria:**

1. `main` contains every commit on `v3-poc` at landing time, with the `v3/` tree. After
   the landing, `v3-poc` gets no new commits. The branch routing in `CLAUDE.md` and
   `docs/roadmap.md` names `main` as the only active line and `v3-poc` as retired.
2. No v2 release lists v3 work: release-please's next release PR on `main` lists no v3
   `feat` or `fix` commit. A v2 `fix:` commit made after the landing still produces a
   normal 2.18.x release PR (checked on the release PR itself, or by a dry run of
   release-please against `main`).
3. v2 installs from `main` as before on Claude Code, Codex and Copilot. v2's install
   checks pass (`scripts/verify_install.py`, `scripts/claude_install_smoke.py`,
   `scripts/build_host_packages.py --check`). A live
   `copilot plugin marketplace add ramboz/jig` with no ref, in a throwaway
   `COPILOT_HOME`, offers v2's `jig` plugin and not `jig-v3`.
4. v3 installs from `main` on Copilot and Claude Code with the command `v3/README.md`
   gives, beside v2, and the two toggle as in slice 132-08 (checked in a throwaway home
   for each host). No install command in `v3/README.md` names `v3-poc`.
5. No spec or ADR number is used twice on `main` after the landing.
6. CI runs v3's suite on every PR to `main`, beside v2's checks, on each Python version
   in CI's matrix (today v3's tests run only by hand). Both pass on `main`.

**Check:** `python3 -m unittest discover -s v3/tests -q`, plus v2's CI checks
(`scripts/spec_lint.py --all`, `scripts/validate_manifests.py`,
`scripts/build_host_packages.py --check`, `uvx ruff check .`).
