---
status: done
tests: acceptance/test_001_01.py
---

# 001-01: The agent's commit or push is refused if it holds a secret

It is a hook before each shell command of the agent: `PreToolUse` in `hooks/hooks.json` for Claude Code and Codex, `preToolUse` in `hooks/copilot-hooks.json` for
Copilot. The first two send `{"tool_name": "Bash", "tool_input": {"command": …}, "cwd": …}`. Copilot sends `{"toolName": "bash", "toolArgs": "{\"command\": …}", "cwd": …}`,
where `toolArgs` is JSON in a text or an object.

## Acceptance Criteria

1. **A commit that adds a secret is refused, in the form of the host.** The hook ends with 0 and prints JSON. For Claude Code and Codex it is `hookSpecificOutput` with
   `hookEventName`, `permissionDecision` `deny` and `permissionDecisionReason`. For Copilot, `permissionDecision` and `permissionDecisionReason` stand at the top.
2. **The reason helps, and doesn't repeat the secret.** It starts with `jig secret scan: `, as does the note of criterion 10. It names the file from the project's root, the line and the rule, and gives the line for `.jig/secret-allow`:
   `path | rule | sha256 | why`, for a person to put a reason in place of `why`. It says to repair it first and to commit in a command of its own.
3. **A push is refused if a commit that is on no remote adds a secret,** also when a later commit takes it out, and when it stands in a commit message (its path is
   `commit message`). A push that names branches, as `other` or `other:x`, looks at those only. One that names none looks at the current branch, and one with `--all`
   or `--mirror` at all. With `--delete`, `-d`, `:other`, `--dry-run` or `-n` it is silent.
4. **Only what the commit would hold counts.** Staged: yes. A changed file with `git commit -a`, `-am` or `git commit <file>`: yes, also in a project without a
   commit. A file that `git add` in the same command takes: yes. An untracked `.env`, or a change that isn't staged: no.
5. **Only added lines count.** An old secret in a file that is changed elsewhere doesn't. In a merge, a line is added when no parent has it, so what comes
   from main doesn't count.
6. **These forms are understood:** `git -C <folder> commit`, `cd <folder> && git commit`, a command in a subfolder, `NAME=x git commit`, several commands with `&&`, `||`, `|`, `;`
   or a new line between them, and `2>&1` behind one. Text in quotes and in a here-document is never a command.
7. **It is silent otherwise:** no output and 0, for a clean commit or push, for any other command, and for one that only mentions it, such as `grep "git push" README.md`.
8. **What is a secret stands in [servo-rules.md](servo-rules.md),** a part of servo's own code. The rule's name, the text that the digest is of, and which rule wins when two fit
   are the same as there, or an exception would not hold in both tools. So `API_KEY=ghp_…` is one `secret-named assignment` with the digest of the line, and the same in `.env.example`
   is a `token in a known format` with the digest of the token.
9. **An entry in `.jig/secret-allow` at the project's root lets that secret pass,** in that file only. Without a reason it doesn't count, nor if the line starts with `#`.
10. **If it sees a commit or push and can't look, the command runs,** and the agent reads "not scanned" and why, in `additionalContext`: at the top for Copilot, in `hookSpecificOutput` for the
    others. That is so when git gives an error, when the folder is only known to a shell (`cd "$(…)"`, `git -C "$DIR"`), and when 5 seconds are over. It says so too when its
    input isn't a JSON object. A folder that is in no git project is no error.
11. **Git settings of the user change nothing,** such as `diff.noprefix`, `color.diff` or `diff.external`.
12. **The plugin stays within [0015](../../decisions/adr-0015-the-plugin-has-at-most-1000-lines.md)** and runs on Python 3.9.

## Notes

- It is one file, `v3/lean/hooks/before_shell.py`. With it the plugin has exactly 1,000 lines, so the next change needs lines taken out, or another decision.
- `git add` in the same command is done to a copy of the index in a temporary folder, so git itself says what the commit would hold. The project isn't touched. Only a clean filter of the user's, such as
  Git LFS, runs as it does with a real `git add`.
- What the same command does before a push counts: `git switch f`, `git checkout f`, `git merge f` and `git cherry-pick f` are followed, and `git init` makes a new project in the temporary folder.
- A push of a branch that isn't there yet looks at the current commit: `git switch -c new && git push origin new` makes it from there.
- **A limit that the plan didn't name:** a secret in the message of a commit that the same command pushes isn't seen, as in `git commit -m "…" && git push`. A push in a command of its own sees it.
- When only a shell knows the name of a file or branch, the rest is looked at and the agent reads "not scanned".
- The time limit needs a signal that Windows doesn't have. There, each commit and push would be "not scanned".
- A session in this repo doesn't have the hook yet: `.claude/settings.json` names the hooks one by one, and it is the owner's file.
