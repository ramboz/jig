# jig v3 (proof of concept)

The v3 plugin lives in `v3/plugin/` on the `v3-poc` branch. It is named **`jig-v3`**, so it
installs next to the v2 plugin (`jig`) in the same profile. Skills are namespaced by plugin
(`jig-v3:fix` vs. v2's `jig:bug-fix`), and hooks are per plugin, so nothing collides.
Disable one of the two when comparing, or both sets of hooks will fire.

## Install (Copilot CLI)

The repo root has `.plugin/marketplace.json` on this branch (name `jig-v3`, plugin source
`./v3/plugin`). Copilot reads it before the v2 `.github/plugin/marketplace.json`.

```sh
copilot plugin marketplace add ramboz/jig#v3-poc   # owner/repo#ref pins the branch
copilot plugin install jig-v3@jig-v3
```

The `#v3-poc` ref is stored as `"ref": "v3-poc"` in `settings.json` (verified against a git URL).
Pushing `v3-poc` and the install itself from GitHub are **unverified**: the branch is not pushed yet.
Until then, test the same flow from this checkout:

```sh
copilot plugin marketplace add /path/to/jig-checkout   # on the v3-poc branch
copilot plugin install jig-v3@jig-v3                   # live: edits apply next session
```

`owner/repo:path` has no documented ref syntax, which is why the marketplace route is used.

## Toggle v2 and v3

```sh
copilot plugin disable jig@ai-pegboard && copilot plugin enable jig-v3@jig-v3   # use v3
copilot plugin disable jig-v3@jig-v3 && copilot plugin enable jig@ai-pegboard   # back to v2
copilot plugin list
```

(Use the `jig@...` name that `copilot plugin list` shows for v2.)

## Two profiles, same task in parallel

`COPILOT_HOME` isolates plugins and settings per profile. Seed each from your config so login carries over:

```sh
mkdir -p ~/.copilot-v3 && cp ~/.copilot/config.json ~/.copilot-v3/
COPILOT_HOME=~/.copilot-v3 copilot plugin marketplace add ramboz/jig#v3-poc
COPILOT_HOME=~/.copilot-v3 copilot plugin install jig-v3@jig-v3
COPILOT_HOME=~/.copilot-v3 copilot plugin disable <v2 jig name>   # the copied config lists v2 as installed
COPILOT_HOME=~/.copilot-v3 copilot        # v3 run; plain `copilot` stays on v2
```

## Develop

```sh
copilot --plugin-dir v3/plugin      # loads without installing
python3 -m unittest discover -s v3/tests -q
```

## Claude Code

`claude --plugin-dir v3/plugin` loads it (the manifest `v3/plugin/.claude-plugin/plugin.json` is named
`jig-v3` too). The Claude marketplace file in `.claude-plugin/` still describes v2, so there is no
marketplace install route for v3 on Claude yet. Toggle with `claude plugin disable|enable`.
Not run here: this was not exercised on Claude.
