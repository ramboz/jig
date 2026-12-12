# jig v3 (beta)

> **Beta (`3.0.0-beta.6`).** Expect rough edges; report them.
>
> The Stop hook enforces only in jig-adopted repos (`.github/workflows/jig-check.yml`, `git config jig.enforce true`, or work that already carries a `Jig-Bug`/`Jig-Spec` trailer). Elsewhere only a committed secret blocks.

The v3 plugin lives in `v3/plugin/` on the `v3-poc` branch. It is named **`jig-v3`**, so it
installs next to the v2 plugin (`jig`) in the same profile. Skills are namespaced by plugin
(`jig-v3:fix` vs. v2's `jig:bug-fix`), and hooks are per plugin, so nothing collides.
Disable one of the two when comparing, or both sets of hooks will fire.

## Known Copilot CLI quirk

In non-interactive runs (`copilot -p ...`), calls to the plugin's `jig` CLI by its absolute
installed path (for example `jig teeth`) are denied by Copilot's permission layer unless you
allow the plugin directory: add `--add-dir <installed plugin dir>`. Interactive sessions just
ask for permission. (In the sandbox comparison S1 run, adding `--add-dir` removed the denials.)

## Install from a GitHub tag (all hosts)

Each host now has a v3 marketplace pointer at the repo root, so a pinned tag install works
without cloning. Example tag: `v3.0.0-beta.6`.

### Copilot CLI

```sh
copilot plugin marketplace add ramboz/jig#v3.0.0-beta.6
copilot plugin install jig-v3@jig-v3
```

### Claude Code

```text
/plugin marketplace add ramboz/jig#v3.0.0-beta.6
/plugin install jig-v3@jig-v3
```

### Codex

```sh
codex plugin marketplace add ramboz/jig#v3.0.0-beta.6
codex plugin add jig-v3@jig-v3
```

After install, run `jig where` once to print the exact command path jig expects.

## Toggle v2 and v3

```sh
copilot plugin disable <v2 jig name> && copilot plugin enable jig-v3@jig-v3   # use v3
copilot plugin disable jig-v3@jig-v3 && copilot plugin enable <v2 jig name>   # back to v2
copilot plugin list
```

(`<v2 jig name>` is the `jig@...` entry that `copilot plugin list` shows, e.g. `jig@ai-pegboard`.)

## Two profiles, same task in parallel

`COPILOT_HOME` isolates plugins and settings per profile. Seed each from your config so login carries over:

```sh
mkdir -p ~/.copilot-v3 && cp ~/.copilot/config.json ~/.copilot-v3/
COPILOT_HOME=~/.copilot-v3 copilot plugin marketplace add ramboz/jig#v3.0.0-beta.6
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
`jig-v3` too). This local path mode remains useful for rapid edits, but tagged marketplace
installs now work too (see "Install from a GitHub tag").
