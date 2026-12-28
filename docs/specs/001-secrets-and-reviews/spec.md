---
status: ready
---

# 001: No secret leaves, and each change of code is read

## Why

A secret that was pushed has to be revoked, and servo sees it only then. Work that is asked for directly is reviewed by nobody. The owner wants both settled
in a plain jig too, without the noise of the first v3 beta ([0013](../../decisions/adr-0013-a-review-of-every-change-of-code.md),
[0014](../../decisions/adr-0014-jig-stops-a-secret-and-nothing-else.md)).

## Slices

1. [001-01](slice-01-stop-a-secret.md): the agent's commit or push is refused if it holds a secret.
2. [001-02](slice-02-review-direct-work.md): direct work gets a review. It is a draft until the owner accepts 0013.

The slices don't need each other.

## Chosen here

- **Exceptions are read from the project's folder as it is now,** so that a false alarm can be settled at once. servo reads them from main. An agent could
  write one itself: jig is against mistakes, and servo and the owner see the entry in the pull request.
- **Only shell commands of the agent are looked at,** not each edit of a file. That is less noise, and a secret in a file that isn't committed does no harm here.
- **The rules are a part of servo's,** copied word for word into [servo-rules.md](servo-rules.md). servo knows more. A larger scanner, such as gitleaks, can be used beside it and isn't called.

## What doesn't count

| Case | Example | What happens |
|---|---|---|
| A push that the command doesn't show | `make release`, a git alias, a script | not looked at |
| A file that the same command makes | `echo … > a.txt && git add a.txt && git commit` | not seen; the next push of its own is stopped |
| A person's own push, outside the agent | a terminal, an app | not looked at. GitHub and servo do that |
| A repair in the same command | `git restore --staged .env && git commit` | still refused, as the hook runs first. The reason says to repair first and commit in a command of its own |
| Commits that only a tag holds | `git push --tags` | not looked at |
| A secret in a form that isn't listed | a short password, base64, a picture | goes through |
| Files that git doesn't show as text | a zip | go through |
| Shell text that needs a real shell to read | `$(echo git) push`, `eval`, a loop | not looked at |

## Beside this plan

- The names of the checks on GitHub in this repo change with this plan, as they are the owner's files. `servo` and `servo-review` keep theirs: branch rules and hopper look for them.
- When 001-01 is built, `AGENTS.md`, `docs/architecture.md`, the README and `docs/lean/` have to say that jig stops one thing.
- **Not known:** whether Codex runs this hook for its shell commands, and whether Copilot shows the agent a note when the command isn't refused. Both have to be tried before a release says so.
