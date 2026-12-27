---
status: done
tests: acceptance/test_161_03.py
---

# 161-03: jig says its version

The version until the first release is `3.0.0-dev`. The [spec](spec.md#the-version-until-there-is-a-release) says why, and why Claude Code's manifest names none.

## Acceptance Criteria

1. `jig --version` prints `jig 3.0.0-dev` on stdout, nothing on stderr, and exits 0, in a project as well as in an empty folder outside a repo.
2. It reads the version from `.plugin/plugin.json` of the plugin that it belongs to, whenever it runs. In a copy of `v3/lean/` alone, where the manifests say `9.8.7-rc.2`, it prints `jig 9.8.7-rc.2`.
3. `.plugin/plugin.json` and `.codex-plugin/plugin.json` name the same version, `3.0.0-dev`. `.claude-plugin/plugin.json` stays without one. (From the first release on, all three
   name that version. The acceptance test allows this too: `3.0.0-dev` has to be there only as long as Claude Code's manifest names none.)
4. The session start says it too, at the end of the line that tells how `jig` is run: `` `jig status` and `jig lint` are run as `python3 "…/bin/jig"`. This is jig-lean 3.0.0-dev. ``
5. If the version can't be read, no other is made up. That is so when `.plugin/plugin.json` is missing, isn't JSON, is no JSON object, has no `version`, or has one that is empty, only spaces, or no text.
   - `jig --version` prints nothing on stdout and one line on stderr that starts with `jig: the version could not be read`, and exits 1.
   - The line of the session start ends in ` The version of jig-lean could not be read.` The rest of the text is there as ever.
   - `jig status` works as ever, and so does `jig lint`, with their exit codes.
6. `jig` without a command stays an error: nothing on stdout, how to use it on stderr, and exit code 2.

New unit tests go in a new file, `v3/tests/test_lean_version.py`. One of them fails when two manifests that name a version differ.

## Notes

- `--version` counts only when it is the one argument. It is answered before the commands are parsed, so `jig --help` doesn't list it.
- The review is left to servo: nobody had reviewed this when the slice was set to `done`.
