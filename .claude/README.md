# `.claude/`: jig's own sessions run the in-repo v3 plugin

Since slice 137-03 a session in this repo runs v3's hooks and skills from `v3/plugin/`, and
nothing of v2's: v2 (`skills/`, `hooks/`, `agents/`) is the product this repo ships until 3.0,
not its process. Everything here is committed, so it also works in cloud sessions, where no
plugin is installed.

| Path | Role |
|---|---|
| `settings.json` | Registers v3's three hooks (`v3/plugin/hooks/hooks.json`) against `${CLAUDE_PROJECT_DIR}/v3/plugin/bin/jig`, and turns off the installed `jig` and `jig-v3` plugins for this project. |
| `skills/<name>` | Symlink to `../../v3/plugin/skills/<name>`, one per v3 skill. |

`bin/jig` finds its plugin directory from its own path, so the hooks need no
`CLAUDE_PLUGIN_ROOT`. The session-start hook loads `v3/plugin/index.md` with the exact
`jig` command path.

**Why the installed plugins are off here.** An installed plugin is a snapshot of the code
this repo edits, and Claude Code does not dedupe hooks across sources: with `jig-v3`
installed and this adapter, every hook would run twice. A developer who wants an installed
plugin on in this repo can turn it back on in `.claude/settings.local.json` (gitignored),
which takes precedence over this file.
