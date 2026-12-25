# B-check-base-shadowed-by-tag

**Status:** open, not fixed. Carried over from v2 bug 052 (on `main`, `00e197e`), where the `jig-governance` job made the
same short-name lookup.
**Severity:** high in CI if GitHub's checkout fetches the tag, which is unverified: a PR with unproven code passes
`jig check --pr --strict`.
**Confirmed on:** `v3-poc` at `9fc34ed`, in a local scratch repo (git 2.43.0). Not run on GitHub.
**Test:** none yet.

## The bug

In a pull request, `jig check --pr` names the base `origin/<GITHUB_BASE_REF>` (`v3/plugin/jig/cli.py:171`) and looks it up
with `git rev-parse --verify <ref>^{commit}` (`v3/plugin/jig/gitx.py:162,171`). git looks a short name up as a tag before a
remote-tracking branch (gitrevisions(7)). So a tag named `origin/main` that points at the PR head becomes the base, the
range from the base to HEAD is empty, and the check finds nothing to prove.

Reproduced on 2026-12-25. A bare local `origin` holds `main`; branch `feat` adds one code commit with no trailer:

| Run | Output | Exit |
|---|---|---|
| `GITHUB_BASE_REF=main jig check --pr --strict` | `BLOCK NO_SUBJECT` | 1 |
| the same, after `git tag origin/main HEAD` | `base f42435a64fa4` (the PR head), then "nothing to check: no code change and no slice flipped to done since the base", `jig check: ok` | 0 |
| the same tag, with `--base-ref refs/remotes/origin/main` | `BLOCK NO_SUBJECT` | 1 |
| `jig check --turn`, with the tag | `jig check: ok` | 0 |

`--turn` passes because the session fallback tries `origin/main` by its short name too (`gitx.py:133`). A committed
secret would pass the same way, since the scan reads the same empty range (inferred, not run).

The sweep found the same short names, by grep, at `gitx.py:130` (`origin/HEAD`), `gitx.py:251` and `gitx.py:262`,
and `v3/plugin/jig/check.py:174`, `:321` and `:413`. Only `cli.py:171` and `gitx.py:133` were run with the tag.

## Why it matters

ADR-0076 accepted the agent-writable local base pin because "CI passes the PR base itself"
(`docs/decisions/adr-0076-v3-architecture.md:111`). A tag with the base's name takes that ground away.

## Unverified

- Whether `actions/checkout@v4` with `fetch-depth: 0` (`.github/workflows/jig-check.yml:33-37`) fetches such a tag into
  the PR's job. v2 bug 052 assumed it does; neither record ran it.
- Who can push a tag to ramboz/jig, and whether its rulesets cover tags.

## The fix (not made)

Name the base in full, `refs/remotes/origin/<base>`, at `cli.py:171` and in the session fallbacks, with a test that plants
the tag. The fix is code, so it goes through the `fix` skill in its own PR, with `Jig-Bug`, `Jig-Teeth` and `Jig-Review`.
