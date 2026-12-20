---
status: ready
---

## Slice 137-01 — v3 on `main` beside v2

**Goal:** `main` carries v3 as well as v2, `v3-poc` retires, and nothing changes for
someone who installs or updates v2.

Today `v3-poc` serves the v3 beta from all three root marketplaces and has v2's install
tests expecting it (commit ca3feeab). From beta.9 on, the betas install from their tags
on all three hosts (`ramboz/jig#v3.0.0-beta.9`): each tag's Claude Code entry pins its
own tag as `ref` (spec decision 6). The tags up to beta.8 install from their tags only
on Copilot and Codex. Their Claude Code entry has no `ref`, so Claude Code fetches the
plugin from the default branch: today that fails, and after this slice it gets
`main`'s `v3/plugin`, not the tag's. A tag cut from `main` after this slice must
not serve v3 under v2's name, though, because no-ref v2 installs read the same files.

> **Landing branch built (2026-12-20); the push is the owner's.** The root marketplaces are v2's
> again (`jig`, packages under `hosts/`), and each lists one `jig-v3` entry for `v3/plugin`; the
> Claude Code entry keeps its tag `ref`. The root `.plugin/marketplace.json` that `v3-poc` added is
> gone: Copilot reads it before `.github/plugin/`, so it hid v2's. v2's install tests expect v2
> again. release-please counts only commits after `d26fd28e` (the `v3-poc` tip this branch started
> from) and skips commits that change only `v3/`; the version stays the manifest's 2.18.1, since
> release-please only takes a tag whose version matches it. v3's tests also run on pushes to `main`.
>
> Live checks (AC 3, AC 4), each in a throwaway home with `marketplace add ramboz/jig#claude/137-01`
> (the tree `main` gets): Claude Code, Codex and Copilot each install `jig@jig` 2.18.1 and
> `jig-v3@jig` 3.0.0-beta.13 side by side, and each toggles one off and on. Claude Code recorded
> `2178b1e6` (`v3.0.0-beta.13^{commit}`) as `gitCommitSha` for `jig-v3@jig`, not the branch tip.
>
> **The owner's steps.** Merge this slice's PR into `v3-poc` as a squash with a `chore` title, so
> its one commit sits right after `d26fd28e` and no v2 release lists it (if `v3-poc` gets another
> commit first, `last-release-sha` must move to it). Then fast-forward `main` to `v3-poc`
> (`git push origin origin/v3-poc:main`) and commit nothing more to `v3-poc`. The squash body must carry no
> line starting `feat:`, `fix:` or `BREAKING CHANGE`, which release-please would read as entries. AC 5 is shown on
> release-please's first release PR after that: no dry run could run here (it needs a GitHub
> token this session cannot hand it). The slice stays `ready` until the push and AC 5.

### Deviation log

- The Codex and Copilot root marketplaces also list `jig-v3`, not only Claude Code's: without it,
  v3 could not install on them from `main` or from a later tag cut from it (AC 4).
- Install from `main` is `jig-v3@jig` (marketplace `jig`); the beta tags keep their `jig-v3`
  marketplace. `v3/README.md` gives both.
- `exclude-paths` skips a commit only when every file it changes is under `v3/`. A v3 `feat` or
  `fix` that also changes `docs/` (a slice flip, say) is listed in v2's next release notes and
  bumps v2. AC 5 is met as written; during the cycle, title such commits `docs` or `chore`, or
  correct the release PR with `BEGIN_COMMIT_OVERRIDE`.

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
   in a throwaway home, installs v2 under the name `jig`. The root Claude Code
   marketplace keeps exactly one `jig-v3` entry beside it: AC 4 installs from it and
   `v3/tests/test_release.py` reads it. Checked from the landing branch before the push.
4. v3 installs on Claude Code, Codex and Copilot, beside v2, with the commands
   `v3/README.md` gives, from `main` or from a tag cut from `main`. Once `main` has a
   commit after the tag, a Claude Code install by a tag from beta.9 on records
   `<tag>^{commit}` as `gitCommitSha` in `plugins/installed_plugins.json`, not `main`'s
   tip. The two plugins toggle as in
   slice 132-08. Checked in a throwaway home for each host. `v3/README.md` says what the
   tags up to beta.8 install on Claude Code once `main` has `v3/`.
5. Every v2 release made while this spec runs takes its version from the last v2 tag,
   not from a `v3.*` tag. It lists no commit from before the landing, and no `feat` or
   `fix` that changes only `v3/`; docs commits about v3 may appear. Shown on
   release-please's first release PR after the landing, or by a dry run against `main`.
6. CI runs v3's suite on every PR to `main`, beside v2's checks, on each Python version
   in CI's matrix. Both pass on `main`. The suite includes `v3/tests/test_release.py`,
   so a v3 version bump that does not move the Claude Code entry's `ref` fails CI. The
   test checks the `ref` against the tree's version, not against a tag, so the rule
   that a tag is cut only on the commit whose manifests name its version (spec decision
   6) is followed by hand.
7. No spec or ADR number is used twice on `main` after the landing.

**Check:** `python3 -m unittest discover -s v3/tests -q` and v2's CI checks
(`scripts/run_tests.py`, `scripts/spec_lint.py --all`, `scripts/validate_manifests.py`,
`scripts/build_host_packages.py --check`, `uvx ruff check .`).
