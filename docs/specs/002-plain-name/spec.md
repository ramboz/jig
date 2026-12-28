---
status: ready
---

# 002: The plugin is called jig

## Why

See [0016](../../decisions/adr-0016-the-plugin-is-called-jig.md).

## Slices

1. [002-01](slice-01-the-name.md): the plugin and its marketplace are called `jig`, and the old address stays as it is.

## Chosen here

- **The new marketplace is the file at the top of the repo,** `.claude-plugin/marketplace.json`. No guide has sent anybody to that one, and it is where Claude Code looks when somebody names only the repo.
- **The folder `v3/lean/` keeps its name.** Nobody types it once jig is installed, and hopper and the guides name it.
- **Older texts keep `jig-lean`** where they tell what was: release notes, results, decisions.

## What doesn't count

| Case | Example | What happens |
|---|---|---|
| Somebody who has jig 2 from the marketplace `jig` | | Claude Code refuses the new marketplace until the old one is removed, which takes jig 2 out of all their projects. The project's own way over from jig 2 is not part of this plan |
| `jig-lean` and `jig` both turned on | somebody skips a step below | Each session gets the rules twice |
| Codex and Copilot CLI | an installed `jig-lean` | Not tried. The name changes there when 002-01 is merged, as their files name no release. No guide has sent anybody there, and there are no steps for them |
| Between the merge and the release | the top marketplace on `v3-lean` | It names `jig` at beta.17, whose plugin is still called `jig-lean`. Nobody is sent there before the release |

## The release

These are the owner's steps. **The order matters:** a hopper that doesn't know the name `jig` says that the plugin isn't installed.

1. hopper's [spec 010](https://github.com/ramboz/hopper/tree/main/docs/specs) is merged and released.
2. servo's [spec 058](https://github.com/ramboz/servo/tree/v1-lean/docs/specs), the plugin `servo`, is merged and released. Its guide for people waits for step 4, so that they change over only once.
3. 002-01 is merged, and jig is released as `v3.0.0-beta.18`. The new branch `beta` starts at that commit and is protected. `v3-beta` is another one and doesn't move.
4. The pages change in one pull request for each repo: the README, [try-it.md](../../lean/try-it.md), [status.md](../../lean/status.md) and `AGENTS.md` here, and the README of hopper. They install `jig` from `beta`, servo as a plugin,
   and the hopper of step 1 or later, as an older one finds neither. try-it.md also uses `servo` in a terminal, where a plugin's command isn't there: `servo review 7` becomes `/servo:review 7` in a session.
5. The release notes and try-it.md have the steps for changing over. In each project that has `jig-lean`:

   ```sh
   claude plugin marketplace add https://raw.githubusercontent.com/ramboz/jig/beta/.claude-plugin/marketplace.json
   claude plugin install jig@jig --scope local
   claude plugin uninstall jig-lean@jig-lean --scope local
   ```

   After the last project: `claude plugin marketplace remove jig-lean`. These steps were tried with a copy of jig on this computer, not yet from GitHub.

   Whoever has servo from a clone takes only the part `$HOME/lean/servo/check:` out of the line for the `PATH`. The rest of that line is for hopper, and has to stay.
