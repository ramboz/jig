---
status: accepted
---

# ADR-0016: The plugin is called `jig`, and is followed on a branch of its own

The owner on 2026-12-28: "I don't like that the plugin is named "jig lean". it should just be "jig"". The merge of the plan that brings this file accepts it.

## Context

The betas up to `v3.0.0-beta.17` are a plugin `jig-lean` in a marketplace `jig-lean`, whose file people read from the branch `v3-lean`. Tried with Claude Code 2.1.339:

- With the new name in that same file, a refresh leaves the installed plugin with "failed to load", and `claude plugin update` says "not found".
- Claude Code has a list `renames` for this. With it, the update by command still failed, and the plugin was turned off.
- With a second file at another address, the old plugin goes on working, and changing over worked in any order.

## Decision

1. **The plugin and its marketplace are called `jig`,** on all three hosts, from the first release after beta.17.
2. **People follow it on the new branch `beta`,** which moves only from release to release. This is what [ADR-0010](adr-0010-how-releases-reach-people.md) asks for: a new name starts a new branch to follow, and nobody follows the branch where the work is done.
   The branch `v3-beta` is the one of the older plugin `jig-v3`. It stays at beta.16, as projects may still follow it.
3. **On Claude Code, the old address goes on offering `jig-lean` at `v3.0.0-beta.17`,** for as long as `v3-lean` is there. So nobody's jig stops there. They get nothing new until they change over by hand.
   Codex and Copilot CLI have one file each, at the top of the repo, and there the name changes in place. What that does to an installed jig hasn't been tried. No guide has sent anybody to these two.
4. **jig 2 has the same name, in a marketplace of the same name.** So it can no longer be installed beside this one and turned off for one project, as it could beside `jig-lean`. Whoever wants the new jig removes the old marketplace first, and with it jig 2 from all
   their projects. Tools that look for jig have to look at its version too.

## Options rejected

- **Change the name in the file that people read now.** It stops the plugin of everybody who has it, without a word about what to do.
- **`renames`.** See above. And a jig that changes its name by itself would stop a hopper that doesn't know the new one.
- **Keep `jig-lean` until 3.0.** Then more people have to change over.
- **The plugin `jig` in a marketplace of another name, such as `jig-beta`.** Then jig 2 could stay beside it. But everybody would have to change over again at 3.0, when the marketplace is called `jig`.
