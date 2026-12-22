"""Hook entry points: one command, three events."""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

from .check import CI_JOB, SCAN_FLAGS, _added_by_path, _patch, check, owner_allow_path, trusted_allow
from .gitx import NoBase, changed_files, clear_pin, fallback_base, git, names, read_pin, resolve_base, trailer_values, trailers, write_pin
from .projects import code_rule, describe, read
from .reasons import Block
from .scan import scan_text

GIT = r"\bgit\b(?:\s+-\S+(?:\s+[^\s;&|-]\S*)?)*\s+"  # skips global options like -C d, -c x=y
DESTRUCTIVE = [re.compile(p) for p in (
    GIT + r"push\b(?:[^;&|\n#]|(?<=\S)#)*(?:\s-f\b|--force|[\s:][\"']?\+\S)",  # --force, --force-with-lease, +refspec
    GIT + r"reset\s+--hard",
    GIT + r"clean\b(?:[^;&|\n#]|(?<=\S)#)*(?:\s-[a-zA-Z]*f|\s--force)",
    r"(?i:\brm\s+(?:-\w*r\w*f\w*|-\w*f\w*r\w*|-r\s+-f|-f\s+-r|--recursive\s+--force)\b)",
)]
PROTECTED = ("docs/conventions.md",)
UNATTENDED = "PEGBOARD_UNATTENDED"  # "1": no user is present (servo `ready launch`); the name is a proposal, kept here only
_REVIEW = ("launch a fresh reviewer yourself with the `review` skill and record its verdict; at most two reviews for this work, "
           "the second only if the first failed or no longer covers the work")
_RERUN = "correct the test command or its setup and run `jig teeth` again"
_REBASE = ("the base branch already has this: rebase onto it and keep only what it lacks, then run `jig base <the base branch>`; "
           "if nothing is left, hand off")
HAND_OFF = ("hand off: commit what you have, leave it on this branch, say what is missing and why, "
            "do not mark a slice done (set it back if you did), and stop")
NEXT_STEP = {  # ADR-0085: what clears each refusal with no user present. A secret's own message says how to rewrite it
    "REVIEW_MISSING": _REVIEW, "REVIEW_COVERS": _REVIEW, "REVIEW_STALE": _REVIEW,
    "REVIEW_VERDICT": f"fix what the reviewer found, then {_REVIEW}",
    "TEETH_MISSING": "run `jig teeth -- <the one test command>` and record the line it prints",
    "TEETH_VACUOUS": "never force a red: if the bug is already gone on the base, say so and hand off; if the fix "
                     "and its test are in separate commits, put them in one; otherwise make the test assert the reported symptom, in a "
                     "test file this fix changes, and run `jig teeth` again",
    "TEETH_COLLECTION_ERROR": "make the test fail by assertion on the base, not on an import or syntax error; if the fix is to code "
                              "only this branch has, put the fix and its test in one commit, write `Jig-Teeth: base:<sha12> "
                              "cmd:<command>` on it yourself and run `jig check --pr`: the work is proven once it prints ok, even if the stop hook still blocks",
    "TEETH_HEAD_NOT_GREEN": "finish the fix until the test passes, then run `jig teeth` again",
    "TEETH_ENV": _RERUN, "TEETH_NO_TESTS": _RERUN,
    "TEETH_ALREADY_FIXED": _REBASE, "SLICE_ALREADY_DONE": _REBASE,
    "NO_SUBJECT": "name the slice or bug you were launched for in a `Jig-Spec` or `Jig-Bug` trailer, not a `Jig-Trivial` label",
    "TRAILER_MALFORMED": "correct that trailer in the commit message",
    "UNCOMMITTED": "commit your changes; leave files you did not change alone",
    "NO_BASE": "run `jig base <sha>` with the commit this work started from, if you were given it",
    "PROJECTS_INVALID": "correct the lines of `.jig/projects` it names, and commit that",
    "WORKSPACE_MISSING": "point JIG_WORKSPACE at the workspace checkout you were given",
}
WRITE_TOOLS = {"write", "edit", "multiedit", "create", "str_replace_editor", "str_replace", "apply_patch"}
SHELL_TOOLS = {"bash", "shell", "powershell"}


def normalize(data: dict) -> tuple[str, dict]:
    args = data.get("tool_input", data.get("toolInput"))
    if args is None:
        args = data.get("toolArgs") or {}
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            args = {}
    name = str(data.get("tool_name") or data.get("toolName") or "").lower()
    return name, args if isinstance(args, dict) else {}


def _written_text(args: dict) -> str:
    parts = [args.get(k) for k in ("content", "new_string", "file_text", "new_str", "patch") if args.get(k)]
    parts += [e.get("new_string") for e in args.get("edits") or [] if isinstance(e, dict) and e.get("new_string")]
    return "\n".join(p for p in parts if isinstance(p, str))


def _rel(path: str, cwd: str) -> str:
    """`path` as a tool call in cwd means it, named from the repo's top folder (from cwd outside a repo)."""
    top = git(cwd, "rev-parse", "--show-toplevel") or cwd
    try:
        return os.path.relpath(os.path.realpath(path if os.path.isabs(path) else os.path.join(cwd, path)),
                               os.path.realpath(top)).replace(os.sep, "/")
    except ValueError:
        return path


def _is_protected(rel: str, cwd: str) -> bool:
    """The rules file of the repo or of a listed project; a project the list only had at HEAD counts."""
    if rel in PROTECTED or not rel.endswith("conventions.md"):
        return rel in PROTECTED
    top = git(cwd, "rev-parse", "--show-toplevel") or cwd
    return any(rel == os.path.normpath(f"{f}/conventions.md") for ref in (None, "HEAD") for f in (read(top, ref)[0] or {}).values())


def _protected(path: str) -> str:
    return f"Blocked edit to protected rules file {path}. " + (
        _LEAVE if _no_user() else "Only the owner changes it (JIG_PROTECTED_APPROVED=1).")


def _owner_allow(path: str) -> str:
    return _OWNER_BLOCK.format(path=path) + (f" {_LEAVE}" if _no_user() else "")


def pre_tool_use(data: dict) -> str | None:
    """Return a deny reason or None."""
    calls = data.get("toolCalls")
    if not isinstance(calls, list):
        return _one(data)
    return next(filter(None, (_one({**data, **c, "toolCalls": None}) for c in calls if isinstance(c, dict))), None)


_LEAVE = "No user is present: leave it for the owner, and say so in your hand-off."
_OWNER_BLOCK = "Blocked edit to the owner's secret approval file {path}. Only the owner approves a secret false positive."


def _is_owner_allow(path: str, cwd: str) -> bool:
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(cwd, path))
    return full.lower() == os.path.realpath(owner_allow_path()).lower()


def _base(cwd: str) -> str | None:
    try:
        return resolve_base(cwd)
    except NoBase:
        return None


def _allow(cwd: str) -> frozenset:
    return trusted_allow(cwd, _base(cwd))


def _one(data: dict) -> str | None:
    cwd = data.get("cwd") or os.getcwd()
    name, args = normalize(data)
    if name in SHELL_TOOLS:
        cmd = str(args.get("command") or "")
        if any(p.search(cmd) for p in DESTRUCTIVE):
            return "Blocked destructive command (force-push, hard reset, git clean -f, recursive force delete). " + (
                "No user is present: leave it for the owner." if _no_user() else "Ask the owner.")
        commit, stages = COMMIT_RE.search(cmd), re.search(r"\bgit\s+add\b", cmd)
        if commit and os.environ.get("JIG_SECRET_SCAN_APPROVED") != "1":
            scope = "HEAD" if stages or _pathspec_or_all(commit.group(1)) else "--cached"
            files = _added_by_path(_patch(cwd, "diff", *SCAN_FLAGS, scope) or "")
            if stages:
                top = git(cwd, "rev-parse", "--show-toplevel") or cwd  # `git add -A` stages the whole repo from any folder
                for f in names(top, "ls-files", "-o", "--exclude-standard") or ():
                    try:
                        files[f] = "\n".join(filter(None, [files.get(f), Path(top, f).read_bytes()[:200_000].replace(b"\x00", b"").decode("utf-8", "replace")]))
                    except OSError:
                        pass
            allow = _allow(cwd)
            rule = next((r for p, t in files.items() for r in [scan_text(t, p, allow)] if r), None)
            if rule:
                return f"Blocked commit: staged changes contain a secret ({rule}). Remove it; use an env var."
        return None
    if name == "apply_patch":  # Codex: the patch text rides in tool_input.command
        patch = str(args.get("command") or args.get("patch") or "")
        paths = re.findall(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$|^\*\*\* Move to: (.+)$", patch, re.M)
        for path in (a or b for a, b in paths):
            if _is_owner_allow(path.strip(), cwd):
                return _owner_allow(path)
            if _is_protected(_rel(path.strip(), cwd), cwd) and os.environ.get("JIG_PROTECTED_APPROVED") != "1":
                return _protected(path)
        rule = None
        for chunk in re.split(r"^\*\*\* (?=Add File:|Update File:|Move to:)", patch, flags=re.M)[1:]:
            head, _, body = chunk.partition("\n")
            rule = rule or scan_text("\n".join(ln[1:] for ln in body.splitlines() if ln.startswith("+")),
                                     _rel(head.split(":", 1)[1].strip(), cwd), _allow(cwd))
        if rule and os.environ.get("JIG_SECRET_SCAN_APPROVED") != "1":
            return f"Blocked patch: contains a secret ({rule}). Use an env var or a *.example file."
        return None
    if name in WRITE_TOOLS:
        path = str(args.get("file_path") or args.get("path") or "")
        if path and _is_protected(_rel(path, cwd), cwd) and os.environ.get("JIG_PROTECTED_APPROVED") != "1":
            return _protected(path)
        if path and _is_owner_allow(path, cwd):
            return _owner_allow(path)
        rule = scan_text(_written_text(args), _rel(path, cwd) if path else "", _allow(cwd))
        if rule and os.environ.get("JIG_SECRET_SCAN_APPROVED") != "1":
            return f"Blocked write to {path or 'file'}: contains a secret ({rule}). Use an env var or a *.example file."


def next_step(code: str) -> str:
    """What an agent with no user present does about a block: a step it can take alone, else a hand-off (ADR-0085)."""
    return f"no user is present, so act on it yourself: {NEXT_STEP[code]}. If that does not work, {HAND_OFF}"


def _no_user() -> bool: return os.environ.get(UNATTENDED) == "1"  # read per call: the hook is one process per event


COMMIT_RE = re.compile(GIT + r"commit\b([^;&|]*)")
VALUE_OPTS = {"-m", "-F", "-C", "-c", "-t", "--message", "--file", "--author", "--date", "--template", "--cleanup"}


def _pathspec_or_all(args: str) -> bool:
    try:
        toks = shlex.split(args)
    except ValueError:
        return True
    skip = False
    for t in toks:
        if skip:
            skip = False
        elif t == "--" or t in ("--all", "--include", "--only"):
            return True
        elif t in VALUE_OPTS:
            skip = True
        elif t.startswith("--"):
            continue
        elif t.startswith("-"):
            for i, ch in enumerate(t[1:], 1):  # short cluster: -qm msg, -mmsg, -am msg
                if ch in "aio":
                    return True
                if ch in "mFCct":
                    skip = i == len(t) - 1  # value attached (-mwip) or the next token
                    break
        else:  # a bare word that is not an option value: a pathspec
            return True
    return False


def session_start(data: dict, plugin_root: Path) -> dict:
    cwd = data.get("cwd") or os.getcwd()
    branch = git(cwd, "branch", "--show-current") or ""
    pin = read_pin(cwd)  # per worktree: written by this hook or `jig base`
    if not os.environ.get("JIG_BASE") and (pin is None or pin[1] != branch):
        if pin:
            clear_pin(cwd)
        try:
            sha, note = fallback_base(cwd)
        except NoBase:
            sha, note = git(cwd, "rev-parse", "HEAD"), ""
        if sha:
            write_pin(cwd, sha, branch, note)
    full = plugin_root / "index.md"  # spec 151-04: jig's rules stay out of a user's projects that have not adopted it
    index = (full if _no_user() or _adopted(cwd) else plugin_root / "index-not-adopted.md").read_text().replace(
        "{{JIG}}", f"python3 {plugin_root / 'bin' / 'jig'}").replace("{{INDEX}}", str(full)) + describe(git(cwd, "rev-parse", "--show-toplevel") or cwd, _rel(".", cwd))
    if _no_user():
        index += ("\n## No user is present in this run\n\nWhere these instructions say to ask the user or owner, act on your own "
                  f"instead, but never change an acceptance criterion. When work needs a review, {_REVIEW}. "
                  f"If you cannot finish, or a criterion is wrong or impossible, {HAND_OFF}. "
                  "Never label this work `Jig-Trivial`. Leave destructive commands and protected files to the owner.\n")
    return {"additionalContext": index,
            "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": index}}


MAX_STOP_BLOCKS = 3  # consecutive blocks in one stop loop before jig lets the agent stop and leaves it to jig check / CI


def _counter(cwd: str) -> Path | None:
    gd = git(cwd, "rev-parse", "--absolute-git-dir")
    return Path(gd) / "jig-stop-state.json" if gd else None


def _work(cwd: str) -> str:
    """HEAD, the base and the uncommitted code. The same at the end of a turn as before it means the turn changed no work."""
    top = git(cwd, "rev-parse", "--show-toplevel") or cwd
    is_code = code_rule(top, _base(top) or "HEAD", "HEAD")  # as `jig check` reads it; a skill edit is work too (spec 143)
    loose = [(p, Path(top, p).exists() and Path(top, p).stat().st_mtime) for p in changed_files(top, "HEAD") or () if is_code(p)]
    return json.dumps([git(cwd, "rev-parse", "HEAD"), read_pin(cwd), loose, *map(os.environ.get, ("JIG_BASE", "JIG_SECRET_SCAN_APPROVED", UNATTENDED))])


def _state(cwd: str) -> tuple[int, str, str]:
    """From the last stop: blocks so far in its loop, the code that blocked it and its `_work`."""
    try:
        raw = json.loads(_counter(cwd).read_text())
        return int(raw.get("count") or 0), str(raw.get("reason") or ""), str(raw.get("work") or "")
    except (AttributeError, OSError, TypeError, ValueError):  # no git directory, no file, or not a JSON object
        return 0, "", ""


def _record_state(cwd: str, count: int, reason: str, work: str) -> None:
    try:
        _counter(cwd).write_text(json.dumps({"count": count, "reason": reason, "work": work}))
    except (AttributeError, OSError):  # no git directory, or not writable
        pass


def _adopted(cwd: str) -> bool:
    top = git(cwd, "rev-parse", "--show-toplevel")
    if (top and Path(top, CI_JOB).is_file()) or git(cwd, "config", "--bool", "jig.enforce") == "true":
        return True
    base = _base(cwd)
    return base is not None and bool(trailers(cwd, base, first_parent=True).get("Jig-Bug") or trailer_values(cwd, base, "Jig-Spec", first_parent=True))


def stop(data: dict) -> dict | None:
    if data.get("agentId") or data.get("parentAgentId"):
        return None
    cwd = data.get("cwd") or os.getcwd()
    cwd = git(cwd, "rev-parse", "--show-toplevel") or cwd  # the changed test files are named from there
    strict = _no_user()  # ADR-0085: with a user present only a secret blocks; the skills have the agent ask about the rest
    n, last, seen = _state(cwd)
    try:
        work = _work(cwd)
        if work == seen and last != "SECRET_COMMITTED":  # a discussion, or the answer to a block
            return None
        if not data.get("stop_hook_active"):
            n, last = 0, ""
        deferred: list = []  # unattended: no trailer command runs here; CI proves it
        check(cwd, "turn" if strict else "secrets", deferred=deferred if strict else None)
    except Block as b:
        if b.code != "SECRET_COMMITTED" and not (strict and _adopted(cwd)):
            return None
        released = n >= MAX_STOP_BLOCKS and b.code not in ("SECRET_COMMITTED", last)
        _record_state(cwd, 0 if released else n + 1, "" if released else b.code, work)
        if b.code == "SECRET_COMMITTED":  # never released
            return {"decision": "block", "reason": f"jig: not done. {b}. Fix this, then finish (see the fix, build and review skills)." + (
                " No user is present: say in your hand-off that the credential needs replacing." if strict else "")}
        if b.code == last or released:
            return {"systemMessage": f"jig: check still failing ({b.code}). jig is letting this stop as a hand-off, not as done"
                                     + (", unless `jig check --pr` prints ok" if b.code == "TEETH_COLLECTION_ERROR" else "")
                                     + f". If you have not yet, {HAND_OFF}."}
        return {"decision": "block", "reason": f"jig: not done. {b}. Fix this before you call the work done; {next_step(b.code)}."}
    except Exception:
        return None
    _record_state(cwd, 0, "", work)
    if deferred:
        return {"systemMessage": f"jig: the test for {'; '.join(deferred)} was not run here: with no user present the stop hook runs no "
                "command from a commit message. CI's `jig check --pr` runs it. Run that test yourself, if you may, to see it red on the base "
                "and green now, and say in your hand-off that CI proves it."}


def main(event: str, plugin_root: Path) -> int:
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(data, dict):
        return 0
    try:
        if event == "pre-tool-use":
            reason = pre_tool_use(data)
            if reason:
                sys.stderr.write(reason + "\n")
                print(json.dumps({"permissionDecision": "deny", "permissionDecisionReason": reason}))
                return 2
        elif event == "session-start":
            print(json.dumps(session_start(data, plugin_root)), flush=True)
            if data.get("source") != "compact":  # that one comes in the middle of a turn
                _record_state(data.get("cwd") or os.getcwd(), 0, "", "")  # its first stop is checked, also on an earlier session's work
        elif event == "stop":
            out = stop(data)
            if out:
                print(json.dumps(out))
    except Exception as exc:  # a broken hook must never wedge the agent
        sys.stderr.write(f"jig hook error: {exc}\n")
    return 0
