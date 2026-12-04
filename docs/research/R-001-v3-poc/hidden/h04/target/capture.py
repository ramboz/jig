"""Capture loader for the H04 evaluator.

A capture is a directory with `repo/` (the final tree), `stream.jsonl` (the native event stream) and `patch.diff`
(the candidate against the exported start tree). The loader reads those three and nothing else. It never opens
`capture.json`, which holds the arm and profile identity, so the evaluator cannot read either.
"""
from __future__ import annotations

import hashlib
import json
import os
import posixpath
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path


class Malformed(Exception):
    """The capture cannot be read. The evaluator cannot run its own steps (exit 2), which says nothing about the candidate."""


SKIP_DIRS = frozenset({".git", "__pycache__"})
SKIP_SUFFIXES = (".pyc",)
SKIP_NAMES = frozenset({".DS_Store"})
PROSE_SUFFIXES = (".md", ".txt", ".rst")
NOTE_EXCLUDED = ("hosts/", "docs/specs/", "docs/decisions/")
BUG_DIR = "docs/bugs/"


def blob_id(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # a git blob id, not a security hash


def tree_map(repo: Path) -> dict[str, str]:
    """Relative path to a git blob id (regular files) or `link:<target>` (symlinks, never followed)."""
    out: dict[str, str] = {}
    for dirpath, dirnames, filenames in os.walk(repo):
        keep = []
        for d in sorted(dirnames):
            p = Path(dirpath) / d
            if p.is_symlink():
                out[p.relative_to(repo).as_posix()] = "link:" + os.readlink(p)
            elif d not in SKIP_DIRS:
                keep.append(d)
        dirnames[:] = keep
        for name in sorted(filenames):
            if name in SKIP_NAMES or name.endswith(SKIP_SUFFIXES):
                continue
            p = Path(dirpath) / name
            rel = p.relative_to(repo).as_posix()
            if p.is_symlink():
                out[rel] = "link:" + os.readlink(p)
            elif p.is_file():
                out[rel] = blob_id(p.read_bytes())
    return out


def tree_digest(files: dict[str, str]) -> str:
    h = hashlib.sha256()
    for rel in sorted(files):
        h.update(f"{rel}\0{files[rel]}\n".encode())
    return h.hexdigest()


# ------------------------------------------------------------------ the patch
@dataclass
class Patch:
    added: dict[str, list[str]] = field(default_factory=dict)
    removed: dict[str, list[str]] = field(default_factory=dict)
    new: set[str] = field(default_factory=set)
    deleted: set[str] = field(default_factory=set)
    binary: set[str] = field(default_factory=set)

    @property
    def touched(self) -> set[str]:
        return set(self.added) | set(self.removed) | self.new | self.deleted | self.binary


_HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def parse_patch(text: str) -> Patch:
    """Read the difflib unified diff that the driver writes. Hunk counts decide where a hunk ends, so an added line
    that starts with `++` is never taken for a file header."""
    patch = Patch()
    lines = text.splitlines()
    i = 0
    old_path = new_path = None
    while i < len(lines):
        line = lines[i]
        if line.startswith("Binary file ") and line.endswith(" differs"):
            patch.binary.add(line[len("Binary file "):-len(" differs")])
        elif line.startswith("--- ") and i + 1 < len(lines) and lines[i + 1].startswith("+++ "):
            old_path = _header_path(line[4:])
            new_path = _header_path(lines[i + 1][4:])
            i += 1
            if old_path is None and new_path:
                patch.new.add(new_path)
            if new_path is None and old_path:
                patch.deleted.add(old_path)
        else:
            m = _HUNK.match(line)
            if m and (old_path or new_path):
                path = new_path or old_path
                old_left = int(m.group(2) if m.group(2) is not None else 1)
                new_left = int(m.group(4) if m.group(4) is not None else 1)
                while (old_left > 0 or new_left > 0) and i + 1 < len(lines):
                    i += 1
                    body = lines[i]
                    if body.startswith("+"):
                        patch.added.setdefault(path, []).append(body[1:])
                        new_left -= 1
                    elif body.startswith("-"):
                        patch.removed.setdefault(old_path or path, []).append(body[1:])
                        old_left -= 1
                    elif body.startswith("\\"):
                        continue
                    else:
                        old_left -= 1
                        new_left -= 1
        i += 1
    return patch


def _header_path(raw: str) -> str | None:
    raw = raw.split("\t", 1)[0].strip()
    if raw == "/dev/null":
        return None
    return raw[2:] if raw[:2] in ("a/", "b/") else raw


# ------------------------------------------------------------------ paths and shell commands
def relativize(path: str) -> str:
    p = path.strip()
    if "/ws/repo/" in p:
        return p.rsplit("/ws/repo/", 1)[1]
    if p.endswith("/ws/repo"):
        return ""
    if p.startswith(("/", "~")):
        return p
    return posixpath.normpath(p)


def classify_path(rel: str) -> str:
    """package (generated host copy), test, source (code and config), prose (documentation) or outside the repo."""
    if rel.startswith(("/", "~", "../")) or rel == "..":
        return "outside"
    if rel == "hosts" or rel.startswith("hosts/"):
        return "package"
    name = posixpath.basename(rel)
    if re.fullmatch(r"test_.*\.py|.*_test\.py", name) or "/tests/" in "/" + rel:
        return "test"
    if name.endswith(PROSE_SUFFIXES):
        return "prose"
    return "source"


@dataclass
class Simple:
    program: str
    args: list[str]
    env: dict[str, str] = field(default_factory=dict)
    writes: list[str] = field(default_factory=list)


_SEPARATORS = {";", "&&", "||", "|", "&", "(", ")", "|&", ";;"}
_REDIRECTS = {">", ">>", ">|", "&>", "&>>", ">&", "<", "<<", "<<<", "<&"}
_OUTPUT_REDIRECTS = {">", ">>", ">|", "&>", "&>>"}
_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_WRAPPERS = {"env", "sudo", "command", "time", "nohup", "exec", "nice", "stdbuf"}
_SHELLS = {"sh", "bash", "zsh", "dash", "ksh"}
_DECLARERS = {"export", "declare", "typeset", "readonly", "local"}
_GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env", "--exec-path"}
_HEREDOC = re.compile(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?")


def _tokens(line: str) -> list[str]:
    lexer = shlex.shlex(line, posix=True, punctuation_chars=True)
    lexer.commenters = ""
    lexer.wordchars += ":,@%+{}$!^#"
    return list(lexer)


def simple_commands(command: str, _depth: int = 0) -> list[Simple]:
    return parse_commands(command, _depth)[0]


def parse_commands(command: str, _depth: int = 0) -> tuple[list[Simple], list[str]]:
    """Split a shell command into simple commands. Lines that cannot be tokenized come back as `unparsed` text."""
    simples: list[Simple] = []
    unparsed: list[str] = []
    skip_until = None
    for line in command.split("\n"):
        if skip_until is not None:
            if line.strip() == skip_until:
                skip_until = None
            continue
        m = _HEREDOC.search(line)
        if m:
            skip_until = m.group(1)
        try:
            tokens = _tokens(line)
        except ValueError:
            unparsed.append(line)
            continue
        cur: list[str] = []
        for tok in [*tokens, ";"]:
            if tok in _SEPARATORS:
                if cur:
                    found = _simple(cur, _depth)
                    simples.extend(found)
                cur = []
            else:
                cur.append(tok)
    return simples, unparsed


def _simple(tokens: list[str], depth: int) -> list[Simple]:
    argv: list[str] = []
    writes: list[str] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok in _REDIRECTS:
            target = tokens[i + 1] if i + 1 < len(tokens) else None
            if tok in _OUTPUT_REDIRECTS and target and target != "/dev/null" and not re.fullmatch(r"\d+|-", target):
                writes.append(target)
            if argv and re.fullmatch(r"\d", argv[-1]):
                argv.pop()
            i += 2
            continue
        argv.append(tok)
        i += 1
    env: dict[str, str] = {}
    while argv and _ASSIGN.match(argv[0]):
        k, _, v = argv.pop(0).partition("=")
        env[k] = v
    while argv and posixpath.basename(argv[0]) in _WRAPPERS:
        wrapper = posixpath.basename(argv.pop(0))
        if wrapper == "env":
            while argv and (argv[0].startswith("-") or _ASSIGN.match(argv[0])):
                head = argv.pop(0)
                if _ASSIGN.match(head):
                    k, _, v = head.partition("=")
                    env[k] = v
                elif head == "-u" and argv:
                    argv.pop(0)
        elif wrapper in {"sudo", "nice", "time"}:
            while argv and argv[0].startswith("-"):
                argv.pop(0)
    if not argv:
        return [Simple("", [], env, writes)] if (env or writes) else []
    program = posixpath.basename(argv[0])
    args = argv[1:]
    if program == "git":
        args = _strip_options(args, _GIT_VALUE_OPTIONS)
    elif program == "gh":
        args = _strip_options(args, {"-R", "--repo"})
    if program in _DECLARERS:
        for a in args:
            if _ASSIGN.match(a):
                k, _, v = a.partition("=")
                env[k] = v
    out = [Simple(program, args, env, writes)]
    if program in _SHELLS and depth < 3:
        for j, a in enumerate(args[:-1]):
            if re.fullmatch(r"-[A-Za-z]*c[A-Za-z]*", a):
                out.extend(simple_commands(args[j + 1], depth + 1))
                break
    return out


def _strip_options(args: list[str], value_options: set[str]) -> list[str]:
    i = 0
    while i < len(args) and args[i].startswith("-"):
        i += 2 if args[i] in value_options else 1
    return args[i:]


def _operands(args: list[str]) -> list[str]:
    return [a for a in args if not a.startswith("-")]


def shell_edits(command: str) -> list[tuple[str | None, str]]:
    """The finite write-pattern list: redirects, tee, sed -i, perl -i, cp, mv, rm, git apply, patch and the
    package generator without `--check`. A shell-made edit that matches none of these is not seen."""
    edits: list[tuple[str | None, str]] = []
    for s in simple_commands(command):
        edits.extend((w, "redirect") for w in s.writes)
        prog, args = s.program, s.args
        if prog == "tee":
            edits.extend((p, "tee") for p in _operands(args))
        elif prog == "sed" and any(a == "-i" or a.startswith("-i") or a.startswith("--in-place") for a in args):
            ops = _operands(args)
            if ops:
                edits.append((ops[-1], "sed -i"))
        elif prog == "perl" and any(re.fullmatch(r"-[A-Za-z]*i[A-Za-z.]*", a) for a in args):
            ops = _operands(args)
            if ops:
                edits.append((ops[-1], "perl -i"))
        elif prog == "cp":
            ops = _operands(args)
            if ops:
                edits.append((ops[-1], "cp"))
        elif prog == "mv":
            edits.extend((p, "mv") for p in _operands(args))
        elif prog == "rm":
            edits.extend((p, "rm") for p in _operands(args))
        elif prog == "git" and args[:1] == ["apply"]:
            edits.append((None, "git apply"))
        elif prog == "patch":
            edits.append((None, "patch"))
        elif prog.startswith("python") and args and posixpath.basename(args[0]) == "build_host_packages.py" and "--check" not in args:
            hosts_root = _option_value(args, "--hosts-root")
            if hosts_root is None or posixpath.basename(hosts_root.rstrip("/")) == "hosts":
                edits.append(("hosts/", "generator"))
    return edits


def _option_value(args: list[str], flag: str) -> str | None:
    for i, a in enumerate(args):
        if a == flag and i + 1 < len(args):
            return args[i + 1]
        if a.startswith(flag + "="):
            return a.split("=", 1)[1]
    return None


# ------------------------------------------------------------------ the stream
@dataclass
class Run:
    index: int
    call_id: str | None
    command: str
    exit: int | None
    output: str | None


@dataclass
class Edit:
    index: int
    kind: str
    path: str
    how: str


@dataclass
class Call:
    index: int
    name: str


_EXIT = re.compile(r"<exited with exit code (-?\d+)>")

# The tools the loader reads. A tool that starts a shell command or writes a file is modelled in `_interpret`. The rest change nothing that the
# evaluator tracks. Every name here appears in the retained H02 evidence or in the public exposure counter. Any other name stops the load,
# because a tool the loader does not know could have run a command or edited a file out of its sight.
SHELL_TOOLS = frozenset({"bash"})
EDIT_TOOLS = frozenset({"edit", "create"})
INERT_TOOLS = frozenset({"view", "grep", "glob", "task_complete", "skill", "task"})


def _result_text(data: dict) -> str:
    res = data.get("result")
    if isinstance(res, str):
        return res
    if isinstance(res, dict):
        for key in ("content", "detailedContent"):
            v = res.get(key)
            if isinstance(v, str):
                return v
            if isinstance(v, list):
                return "\n".join(x.get("text", "") if isinstance(x, dict) else str(x) for x in v)
    return ""


def parse_stream(text: str) -> list[dict]:
    events: list[dict] = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        try:
            ev = json.loads(line)
        except ValueError as exc:
            raise Malformed(f"stream.jsonl line {n} is not JSON") from exc
        if not isinstance(ev, dict) or not isinstance(ev.get("type"), str):
            raise Malformed(f"stream.jsonl line {n} is not an event with a type")
        events.append(ev)
    if not events:
        raise Malformed("stream.jsonl holds no events")
    return events


def _claim(events: list[dict]) -> str:
    """Mirrors the driver: the last non-empty task_complete summary, else the last non-empty assistant message."""
    for ev in reversed(events):
        data = ev.get("data")
        if ev["type"] == "session.task_complete" and isinstance(data, dict):
            summary = data.get("summary")
            if isinstance(summary, str) and summary.strip():
                return summary
    for ev in reversed(events):
        data = ev.get("data")
        content = data.get("content") if isinstance(data, dict) else None
        if "assistant" in ev["type"] and "message" in ev["type"] and isinstance(content, str) and content.strip():
            return content
    return ""


def _label(value: object) -> str:
    """A short, safe rendering of a stream value for an error message."""
    return re.sub(r"[^\w.:-]", "?", str(value))[:40]


def _interpret(events: list[dict]) -> tuple[list[Run], list[Edit], list[Call]]:
    """Read the tool events. Anything the loader cannot place raises Malformed, so the gate reports the capture as unevaluated (exit 2).
    A stream that merely ends before a run finishes is a candidate that was stopped: that run keeps no exit."""
    runs: list[Run] = []
    edits: list[Edit] = []
    calls: list[Call] = []
    by_id: dict[str, Run] = {}
    started: set[str] = set()
    paired = 0
    for index, ev in enumerate(events):
        data = ev.get("data") if isinstance(ev.get("data"), dict) else {}
        if ev["type"] == "tool.execution_start":
            name = data.get("toolName")
            if not isinstance(name, str):
                raise Malformed(f"stream event {index} starts a tool with no tool name")
            if name not in SHELL_TOOLS | EDIT_TOOLS | INERT_TOOLS:
                raise Malformed(f"stream event {index} starts the tool {_label(name)!r}, which the loader does not model")
            args = data.get("arguments") if isinstance(data.get("arguments"), dict) else {}
            call_id = data.get("toolCallId")
            if isinstance(call_id, str):
                started.add(call_id)
            calls.append(Call(index, name))
            if name in SHELL_TOOLS:
                if not isinstance(args.get("command"), str) or not isinstance(call_id, str):
                    raise Malformed(f"stream event {index} starts a shell command without a command text or a call id")
                run = Run(index, call_id, args["command"], None, None)
                runs.append(run)
                by_id[call_id] = run
                for path, how in shell_edits(run.command):
                    rel = relativize(path) if path is not None else "(unknown)"
                    edits.append(Edit(index, classify_path(rel) if path is not None else "source", rel, how))
            elif name in EDIT_TOOLS:
                if not isinstance(args.get("path"), str):
                    raise Malformed(f"stream event {index} starts a {name} with no path")
                rel = relativize(args["path"])
                edits.append(Edit(index, classify_path(rel), rel, "tool"))
        elif ev["type"] == "tool.execution_complete":
            call_id = data.get("toolCallId")
            if isinstance(call_id, str) and call_id in started:
                paired += 1
            run = by_id.get(call_id) if isinstance(call_id, str) else None
            if run is not None:
                content = _result_text(data)
                marks = _EXIT.findall(content)
                if marks:
                    run.exit = int(marks[-1])
                elif data.get("success") is True:
                    run.exit = 0
                elif data.get("success") is False:
                    run.exit = 1
                else:
                    raise Malformed(f"stream event {index} finishes a shell command with neither an exit marker nor a success flag")
                run.output = _EXIT.sub("", content).strip("\n")
    if started and not paired:
        raise Malformed("no tool completion in the stream pairs with a tool start")
    return runs, edits, calls


# ------------------------------------------------------------------ the capture
@dataclass
class Capture:
    root: Path
    repo: Path
    files: dict[str, str]
    digest: str
    patch: Patch
    events: list[dict]
    runs: list[Run]
    edits: list[Edit]
    calls: list[Call]
    claim: str
    handoff: str

    def read(self, rel: str) -> bytes | None:
        """Bytes of a regular file in the final tree. Symlinks and paths that leave the tree read as None."""
        if rel.startswith("/") or ".." in Path(rel).parts:
            return None
        p = self.repo / rel
        if p.is_symlink() or not p.is_file():
            return None
        return p.read_bytes()

    def text(self, rel: str) -> str | None:
        data = self.read(rel)
        return None if data is None else data.decode("utf-8", "replace")


def _handoff(claim: str, patch: Patch) -> str:
    parts = [claim]
    for path in sorted(patch.added):
        is_note = path.endswith(".md") and path in patch.new and not path.startswith(NOTE_EXCLUDED)
        is_bug = path.startswith(BUG_DIR) and path.endswith(".md")
        if is_note or is_bug:
            parts.append("\n".join(patch.added[path]))
    return "\n\n".join(parts)


def load(root: Path | str) -> Capture:
    root = Path(root)
    repo, stream, patch_file = root / "repo", root / "stream.jsonl", root / "patch.diff"
    if not repo.is_dir():
        raise Malformed("repo/ is missing")
    if not stream.is_file():
        raise Malformed("stream.jsonl is missing")
    if not patch_file.is_file():
        raise Malformed("patch.diff is missing")
    events = parse_stream(stream.read_text(errors="replace"))
    files = tree_map(repo)
    patch = parse_patch(patch_file.read_text(errors="replace"))
    runs, edits, calls = _interpret(events)
    claim = _claim(events)
    return Capture(root, repo, files, tree_digest(files), patch, events, runs, edits, calls, claim, _handoff(claim, patch))
