---
status: DONE
kind: spike
dependencies: [132-05]
last_verified:
claimed_by:
---

## Slice 132-08 — Installable v3 plugin beside v2

**Goal:** The owner can install the `v3-poc` branch as a plugin and toggle or parallel-run it
against v2.

**Acceptance Criteria:**

1. v3 has a distinct plugin name so both install in one profile.
2. The install route for a non-default branch and subdirectory is chosen and documented.
3. Local install and toggle are verified in a throwaway `COPILOT_HOME`; the primer output is verified by a direct hook run (Copilot-delivered primer: see deviation).
4. `v3/README.md` has install, toggle, two-profile, dev and Claude notes.

**Decisions:**

- Plugin name `jig-v3` in both manifests. Skill names (`build fix review spec`) are
  namespaced by plugin; hooks are per plugin; `<jig>` is resolved from the hook's own file
  location, so the rename does not affect it.
- Route: `owner/repo:path` documents no ref. A marketplace does: `marketplace add owner/repo#ref`
  (docs: "owner/repo#ref"; probe: stored as `ref`). The marketplace manifest is a new root
  `.plugin/marketplace.json` (checked before `.github/plugin/`), so the v2 manifests are untouched.
  Owner command once pushed: `copilot plugin marketplace add ramboz/jig#v3-poc` then
  `copilot plugin install jig-v3@jig-v3`. The remote step is **unverified** (branch not pushed).

**Evidence (throwaway `COPILOT_HOME`, Copilot CLI 1.0.125):**

- `marketplace add <checkout>` → `Marketplace "jig-v3" added`; `install jig-v3@jig-v3` →
  `installed successfully. Installed 4 skills`; list shows `jig-v3@jig-v3 (v3.0.0-poc) (enabled)`.
- `marketplace add https://github.com/ramboz/jig.git#v3-poc` → settings.json `"ref": "v3-poc"`;
  `install jig@jig` (v2 from the old remote tip, 20 skills; shows `ref` is stored and honored, not that the v3 marketplace resolves remotely) coexisted; `disable`/`enable` toggled each, list reflected it.
- `jig hook session-start` run directly prints the primer with `<jig>` resolved to the plugin's `bin/jig`.
- **Not verified:** a live model session (`copilot -p`, with and without `--plugin-dir`) fails
  with "Access denied by policy settings" in this environment for every model tried, so skill
  loading in a live session and the Copilot-delivered primer were not observed.
- Deviation: AC3 live-session delivery and remote install are unverified (policy denial; `origin/v3-poc` is the archived old tip until force-pushed).
- The real `~/.copilot` and `~/.claude` were not changed.
