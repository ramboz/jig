"""Hook entry points: one command, three events."""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

from .check import _added_by_path, check, owner_allow_path, trusted_allow
from .gitx import NoBase, clear_pin, fallback_base, git, read_pin, resolve_base, trailer_values, trailers, write_pin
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
LEAVE = ("no user is present, so do not launch a new review; if you cannot fix it without one, "
         "commit what you have, leave it on this branch for review, and stop")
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
    try:
        return os.path.relpath(os.path.realpath(path if os.path.isabs(path) else os.path.join(cwd, path)),
                               os.path.realpath(cwd)).replace(os.sep, "/")
    except ValueError:
        return path


def pre_tool_use(data: dict) -> str | None:
    """Return a deny reason or None."""
    calls = data.get("toolCalls")
    if isinstance(calls, list):
        for c in calls:
            if isinstance(c, dict):
                reason = _one({**data, **c, "toolCalls": None})
                if reason:
                    return reason
        return None
    return _one(data)


_OWNER_BLOCK = "Blocked edit to the owner's secret approval file {path}. Only the owner approves a secret false positive."


def _is_owner_allow(path: str, cwd: str) -> bool:
    full = os.path.realpath(path if os.path.isabs(path) else os.path.join(cwd, path))
    return full.lower() == os.path.realpath(owner_allow_path()).lower()


def _allow(cwd: str) -> frozenset:
    try:
        base = resolve_base(cwd)
    except NoBase:
        base = None
    return trusted_allow(cwd, base)


def _one(data: dict) -> str | None:
    cwd = data.get("cwd") or os.getcwd()
    name, args = normalize(data)
    if name in SHELL_TOOLS:
        cmd = str(args.get("command") or "")
        if any(p.search(cmd) for p in DESTRUCTIVE):
            return "Blocked destructive command (force-push, hard reset, git clean -f, recursive force delete). " + (
                "No user is present: leave it for the owner." if _no_user() else "Ask the owner.")
        commit = _commit_segment(cmd)
        if commit is not None and os.environ.get("JIG_SECRET_SCAN_APPROVED") != "1":
            files = _added_by_path(git(cwd, "diff", "--no-color", *_scan_scope(cmd, commit), "-U0") or "")
            if _stages(cmd):
                for f in (git(cwd, "ls-files", "-o", "--exclude-standard") or "").splitlines():
                    try:
                        files[f] = "\n".join(filter(None, [files.get(f), Path(cwd, f).read_bytes()[:200_000].replace(b"\x00", b"").decode("utf-8", "replace")]))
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
                return _OWNER_BLOCK.format(path=path)
            if _rel(path.strip(), cwd) in PROTECTED and os.environ.get("JIG_PROTECTED_APPROVED") != "1":
                return f"Blocked edit to protected rules file {path}. Only the owner changes it (JIG_PROTECTED_APPROVED=1)."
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
        if path and _rel(path, cwd) in PROTECTED and os.environ.get("JIG_PROTECTED_APPROVED") != "1":
            return f"Blocked edit to protected rules file {path}. Only the owner changes it (JIG_PROTECTED_APPROVED=1)."
        if path and _is_owner_allow(path, cwd):
            return _OWNER_BLOCK.format(path=path)
        rule = scan_text(_written_text(args), _rel(path, cwd) if path else "", _allow(cwd))
        if rule and os.environ.get("JIG_SECRET_SCAN_APPROVED") != "1":
            return f"Blocked write to {path or 'file'}: contains a secret ({rule}). Use an env var or a *.example file."
    return None


def _no_user() -> bool: return os.environ.get(UNATTENDED) == "1"  # read per call: the hook is one process per event


def _stages(cmd: str) -> bool:
    return bool(re.search(r"\bgit\s+add\b", cmd))


COMMIT_RE = re.compile(GIT + r"commit\b([^;&|]*)")
VALUE_OPTS = {"-m", "-F", "-C", "-c", "-t", "--message", "--file", "--author", "--date", "--template", "--cleanup"}


def _commit_segment(cmd: str) -> str | None:
    m = COMMIT_RE.search(cmd)
    return m.group(1) if m else None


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


def _scan_scope(cmd: str, commit: str) -> list[str]:
    return ["HEAD"] if re.search(r"\bgit\s+add\b", cmd) or _pathspec_or_all(commit) else ["--cached"]


def session_start(data: dict, plugin_root: Path) -> dict:
    cwd = data.get("cwd") or os.getcwd()
    branch = git(cwd, "branch", "--show-current") or ""
    pin = read_pin(cwd)  # per worktree: written by this hook or `jig base`
    stale = pin is not None and pin[1] != branch
    if not os.environ.get("JIG_BASE") and (stale or pin is None):
        if stale:
            clear_pin(cwd)
        try:
            sha, note = fallback_base(cwd)
        except NoBase:
            sha, note = git(cwd, "rev-parse", "HEAD"), ""
        if sha:
            write_pin(cwd, sha, branch, note)
    index = (plugin_root / "index.md").read_text().replace(
        "{{JIG}}", f"python3 {plugin_root / 'bin' / 'jig'}")
    return {"additionalContext": index,
            "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": index}}


MAX_STOP_BLOCKS = 3  # consecutive blocks in one stop loop before jig lets the agent stop and leaves it to jig check / CI


def _counter(cwd: str) -> Path | None:
    gd = git(cwd, "rev-parse", "--absolute-git-dir")
    return Path(gd) / "jig-stop-state.json" if gd else None


def _state(f: Path | None, active: bool) -> tuple[int, str]:
    try:  # a state file that is not a JSON object reads as no state
        raw = json.loads(f.read_text()) if active and f else {}
        return int(raw.get("count") or 0), str(raw.get("reason") or "")
    except (OSError, ValueError, TypeError, AttributeError):
        return 0, ""


def _record_state(f: Path | None, count: int | None, reason: str = "") -> None:
    try:
        if f and count is not None:
            f.write_text(json.dumps({"count": int(count), "reason": reason}))
        elif f:
            f.unlink(missing_ok=True)
    except OSError:
        pass


def _adopted(cwd: str) -> bool:
    top = git(cwd, "rev-parse", "--show-toplevel")
    if top and (Path(top) / ".github" / "workflows" / "jig-check.yml").is_file():
        return True
    if (git(cwd, "config", "--bool", "jig.enforce") or "") == "true":
        return True
    try:
        base = resolve_base(cwd)
    except NoBase:
        return False
    return bool(trailers(cwd, base, first_parent=True).get("Jig-Bug")
                or trailer_values(cwd, base, "Jig-Spec", first_parent=True))


def stop(data: dict) -> dict | None:
    if data.get("agentId") or data.get("parentAgentId"):
        return None
    cwd = data.get("cwd") or os.getcwd()
    f = _counter(cwd)
    try:
        check(cwd, "turn")
    except Block as b:
        if b.code != "SECRET_COMMITTED" and not _adopted(cwd):
            return None
        n, last = _state(f, bool(data.get("stop_hook_active")))
        if b.code == "SECRET_COMMITTED":
            _record_state(f, n + 1, b.code)
            return {"decision": "block", "reason": f"jig: not done. {b}. Fix this, then finish (see the fix, build and review skills)."}
        if b.code == last and n >= 1:
            _record_state(f, n + 1, b.code)
            return {"systemMessage": f"jig: check still failing ({b.code}). This is a gate, not a request to act now. " + (
                f"Note: {LEAVE}." if _no_user() else "Ask the user before spending a fresh-context review.")}
        if n >= MAX_STOP_BLOCKS and b.code != "SECRET_COMMITTED":  # a leaked secret is never released
            _record_state(f, None)
            return {"systemMessage": f"jig: still not done after {MAX_STOP_BLOCKS} attempts, so jig is letting this stop. {b}. jig check and CI will fail until it is fixed."}
        _record_state(f, n + 1, b.code)
        return {"decision": "block", "reason": f"jig: not done. {b}. Fix this, then finish (this is a check gate, "
                f"not permission to spend a new review; {LEAVE if _no_user() else 'ask the user before launching one'})."}
    except Exception:
        return None
    _record_state(f, None)
    return None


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
            print(json.dumps(session_start(data, plugin_root)))
        elif event == "stop":
            out = stop(data)
            if out:
                print(json.dumps(out))
    except Exception as exc:  # a broken hook must never wedge the agent
        sys.stderr.write(f"jig hook error: {exc}\n")
    return 0
