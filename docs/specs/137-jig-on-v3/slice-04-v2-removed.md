---
status: DRAFT
---

## Slice 137-04 — v2 machinery removed

**Goal:** `main` holds v3 only. v2's skills, hooks, scripts and host packages are gone,
CI runs v3's checks, and jig's own corpus passes v3's lint.

**Acceptance Criteria:**

1. None of v2's plugin files remain at HEAD: `skills/`, `hooks/`, `agents/`, `hosts/`,
   `templates/`, `evals/`, the v2 root manifests (`.claude-plugin/`, `.codex-plugin/`,
   `.github/plugin/`, `.agents/`), the repo's v2 config (`.claude/`, `.jig/`,
   `scaffold.json`), and the `scripts/` and tests that only serve them. Anything kept is
   listed with its reason in the PR.
2. The plugin lives where spec open question 3 decided. It installs from `main` on Claude
   Code, Codex and Copilot, checked live in a throwaway home for each host.
3. CI runs v3's suite and `jig-check`, and no v2 job. CI is green.
4. `jig lint` with no arguments reports nothing on jig's corpus. v2 statuses are mapped
   with `adopt`'s table, and a `DEFERRED` slice keeps its resolution trigger in its body,
   so the deferral is not lost when its status becomes `draft`.
5. v2's status board (`docs/specs/README.md`) is no longer generated or checked, and
   `jig status` lists the specs. Spec 136's board-status rule and its tests are removed.
6. release-please bumps v3's plugin manifests, not v2's.
7. The last v2 release still installs by its tag on Claude Code, Codex and Copilot (owner
   check).
8. The size guard (133-01) still passes.

**Check:** `python3 -m unittest discover -s v3/tests -q` (or the suite's new path) and
`jig lint`.
