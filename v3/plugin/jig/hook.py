"""Hook entry points: one command, three events. Pure stdlib; payload-shape tolerant.

Copilot sends snake_case for PascalCase event names (tool_name/tool_input) and
camelCase (toolName/toolArgs, an object or a JSON string) for camelCase names; both are read.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

from .check import _added_by_path, check, owner_allow_path, trusted_allow
from .gitx import NoBase, git, resolve_base, trailer_values, trailers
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
    """Return a deny reason, or None to allow. Batched payloads are checked call by call."""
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
    # case-insensitive: macOS/Windows filesystems alias re-cased paths; over-blocking a variant elsewhere is harmless
    return full.lower() == os.path.realpath(owner_allow_path()).lower()


def _allow(cwd: str) -> frozenset:
    """Owner approvals plus the base-committed list; nothing the candidate work wrote counts."""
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
            return "Blocked destructive command (force-push, hard reset, git clean -f, recursive force delete). Ask the owner."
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


def _stages(cmd: str) -> bool:
    return bool(re.search(r"\bgit\s+add\b", cmd))


COMMIT_RE = re.compile(GIT + r"commit\b([^;&|]*)")
VALUE_OPTS = {"-m", "-F", "-C", "-c", "-t", "--message", "--file", "--author", "--date", "--template", "--cleanup"}


def _commit_segment(cmd: str) -> str | None:
    """Arguments of the first `git [opts] commit`, or None. Catches `git -C dir commit` too."""
    m = COMMIT_RE.search(cmd)
    return m.group(1) if m else None


def _pathspec_or_all(args: str) -> bool:
    """True when the commit takes the working tree, not just the index: -a/-i/-o or a pathspec."""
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
    """What a commit will contain: the index, or the working tree when it stages as it commits."""
    return ["HEAD"] if re.search(r"\bgit\s+add\b", cmd) or _pathspec_or_all(commit) else ["--cached"]


def session_start(data: dict, plugin_root: Path) -> dict:
    cwd = data.get("cwd") or os.getcwd()
    branch = git(cwd, "branch", "--show-current") or ""
    owned = git(cwd, "config", "jig.base-branch")  # written with the pin, by this hook or the fix skill
    stale = owned is not None and owned != branch
    if not os.environ.get("JIG_BASE") and (stale or not git(cwd, "config", "jig.base")):
        if stale:
            git(cwd, "config", "--unset", "jig.base")
        try:
            sha = resolve_base(cwd)
        except NoBase:
            sha = git(cwd, "rev-parse", "HEAD")
        if sha:
            git(cwd, "config", "jig.base", sha)
            git(cwd, "config", "jig.base-branch", branch)
    index = (plugin_root / "index.md").read_text().replace(
        "{{JIG}}", f"python3 {plugin_root / 'bin' / 'jig'}")
    return {"additionalContext": index,
            "hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": index}}


MAX_STOP_BLOCKS = 3  # consecutive blocks in one stop loop before jig lets the agent stop and leaves it to jig check / CI


def _counter(cwd: str) -> Path | None:
    gd = git(cwd, "rev-parse", "--absolute-git-dir")
    return Path(gd) / "jig-stop-blocks" if gd else None


def _blocks_so_far(f: Path | None, active: bool) -> int:
    """Consecutive blocks in this stop loop; a fresh turn (stop_hook_active false) starts over."""
    try:
        return int(f.read_text()) if f and active else 0
    except (OSError, ValueError):
        return 0


def _record_blocks(f: Path | None, n: int | None) -> None:
    try:
        if f and n is not None:
            f.write_text(str(n))
        elif f and f.exists():
            f.unlink()
    except OSError:
        pass


def _adopted(cwd: str) -> bool:
    """The Stop hook enforces only where the repo opted into jig v3: the CI workflow `adopt` installs,
    `git config jig.enforce true`, or work since base that already carries a Jig-Bug/Jig-Spec trailer.
    Elsewhere (a global plugin in someone else's repo) only a committed secret blocks."""
    top = git(cwd, "rev-parse", "--show-toplevel")
    if top and (Path(top) / ".github" / "workflows" / "jig-check.yml").is_file():
        return True
    if (git(cwd, "config", "--bool", "jig.enforce") or "") == "true":
        return True
    try:
        base = resolve_base(cwd)
    except NoBase:
        return False
    return bool(trailers(cwd, base).get("Jig-Bug") or trailer_values(cwd, base, "Jig-Spec"))


def stop(data: dict) -> dict | None:
    # A Copilot subagent's agentStop carries agentId/parentAgentId; the main agent's carries neither (spec 133-02 probe).
    # Claude Code subagents fire SubagentStop, not this hook, so snake_case agent_id is deliberately not matched.
    if data.get("agentId") or data.get("parentAgentId"):
        return None
    cwd = data.get("cwd") or os.getcwd()
    f = _counter(cwd)
    try:
        check(cwd, "turn")
    except Block as b:
        if b.code != "SECRET_COMMITTED" and not _adopted(cwd):
            return None
        n = _blocks_so_far(f, bool(data.get("stop_hook_active")))
        if n >= MAX_STOP_BLOCKS and b.code != "SECRET_COMMITTED":  # a leaked secret is never released
            _record_blocks(f, None)
            return {"systemMessage": f"jig: still not done after {MAX_STOP_BLOCKS} attempts, so jig is letting this stop. {b}. jig check and CI will fail until it is fixed."}
        _record_blocks(f, n + 1)
        return {"decision": "block", "reason": f"jig: not done. {b}. Fix this, then finish (see the fix, build and review skills)."}
    except Exception:
        return None
    _record_blocks(f, None)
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
                # Copilot may not surface stderr on exit 2; the JSON gives the agent the reason (probe: spec 133-02).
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
