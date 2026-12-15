---
status: DRAFT
---

## Slice 137-01 — v3 on `main` beside v2

**Goal:** `main` carries v3 as well as v2, `v3-poc` retires, and nothing changes for
someone who installs or updates v2.

Today `v3-poc` serves the v3 beta from all three root marketplaces and has v2's install
tests expecting it (commit ca3feeab). The betas install from their tags
(`ramboz/jig#v3.0.0-beta.8`). On Copilot and Codex those tags keep working. On Claude
Code the beta entry has no `ref`, so it fetches `v3/plugin` from the default branch,
which still has it after this slice. A tag cut from `main` after this slice must not
serve v3 under v2's name, though, because no-ref v2 installs read the same files.

**Acceptance Criteria:**

1. `main`'s history contains every `v3-poc` commit as of the landing, so the beta tags
   are reachable from `main`. The repo allows only squash merges, so the landing is a
   fast-forward push, not a PR merge. After it, `v3-poc` gets no new commits, and the
   branch routing in `CLAUDE.md` and `docs/roadmap.md` names `main` as the only active
   line.
2. The root marketplaces serve v2 again on Claude Code, Codex and Copilot (name `jig`,
   paths under `hosts/`), and v2's install tests expect v2 again
   (`scripts/claude_install_smoke.py`, `scripts/test_validate_manifests.py`,
   `scripts/test_verify_install.py`).
3. A live no-ref `marketplace add ramboz/jig` on each of Claude Code, Codex and Copilot,
   in a throwaway home, installs v2 under the name `jig`; a `jig-v3` entry beside it is
   allowed. Checked from the landing branch before the push.
4. v3 installs on Claude Code, Codex and Copilot, beside v2, with the commands
   `v3/README.md` gives, from `main` or from a tag cut from `main`. The two plugins toggle
   as in slice 132-08. Checked in a throwaway home for each host.
5. Every v2 release made while this spec runs takes its version from the last v2 tag,
   not from a `v3.*` tag. It lists no commit from before the landing, and no `feat` or
   `fix` that changes only `v3/`; docs commits about v3 may appear. Shown on
   release-please's first release PR after the landing, or by a dry run against `main`.
6. CI runs v3's suite on every PR to `main`, beside v2's checks, on each Python version
   in CI's matrix. Both pass on `main`.
7. No spec or ADR number is used twice on `main` after the landing.

**Check:** `python3 -m unittest discover -s v3/tests -q` and v2's CI checks
(`scripts/run_tests.py`, `scripts/spec_lint.py --all`, `scripts/validate_manifests.py`,
`scripts/build_host_packages.py --check`, `uvx ruff check .`).
