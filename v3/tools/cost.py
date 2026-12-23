#!/usr/bin/env python3
"""Where the AI spend went: by project, task, ticket and agent, in each host's own unit.

Reads the logs each host keeps of its own sessions, and makes no network call. It writes nothing,
unless `--cache DIR` is given: then it writes only inside DIR, keeping each log's parsed result
so that a later run reads only the logs that changed (`Cache`; v3/README.md says when). Not part
of the plugin.

    Copilot CLI   credits, priced on every call         $COPILOT_HOME, else ~/.copilot
    Claude Code   dollars, totalled per session, model  $CLAUDE_CONFIG_DIR, else ~/.claude
    Codex         tokens: it records no price           $CODEX_HOME, else ~/.codex

    python3 v3/tools/cost.py                      per host: four tables and the evidence
    python3 v3/tools/cost.py --by project,task    nested
    python3 v3/tools/cost.py --host claude --by task,agent --since 2026-12-01
    python3 v3/tools/cost.py --records --cache ~/.cache/cost   same output, faster the second time

Task and ticket come from the strongest source at hand: a `jig tag task=… item=…` command
the agent ran (the host keeps it in the session log), then what the host recorded (the
subagent's type, the skill loaded in the same request), then a guess from the tools used
(`acts`, `settle_tasks`, `resolve`). The report says how much spend rests on each source;
v3/README.md has the measured accuracy.
"""

from __future__ import annotations

import argparse
import codecs
import functools
import hashlib
import json
import locale
import os
import re
import sys
import tempfile
import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

DIMS = ("project", "task", "ticket", "spec", "agent", "skill", "model", "session", "month")
HOSTS = {
    "copilot": ("Copilot CLI", "credits"),
    "claude": ("Claude Code", "USD"),
    "codex": ("Codex", "tokens"),
}
SHOWN = {"credits": "{:,.1f}", "USD": "${:,.2f}", "tokens": "{:,.0f}"}
NOT_ITEMISED = "(not itemised)"
NONE = "(none)"

TRACKER = re.compile(r"(?<![\w-])([A-Z]{2,10}-\d{2,6})(?![\w-])")
NOT_TRACKERS = {
    "AC",
    "ADR",
    "AES",
    "CVE",
    "CWE",
    "ES",
    "EST",
    "GPT",
    "HTTP",
    "ISO",
    "MCP",
    "MD",
    "PEP",
    "RFC",
    "SHA",
    "TLS",
    "UC",
    "UTC",
    "UTF",
    "WCAG",
}
SLICE = re.compile(r"(?<![\w.-])(?<!ine )(?<!ines )((?:[a-z0-9-]+/)?\d{3}-\d{2}[a-f]?)(?![\w-])")  # in prose no later letter: 100-20s
ITEM = re.compile(r"(?:([a-z0-9-]+)/)?(\d{3})(-\d{2}[a-z]?)?")  # a spec or slice, with its jig project when the repo lists several
PULL = re.compile(r"[\w-]\.[\w.-]+/[\w.-]+/[\w.-]+/pull/(\d+)")
ITEM_PATH = re.compile(r"(?<![\w.-])specs/(\d{3})-[^/\s\"\\]+/slice-(\d{2}(?:[a-z](?=-))?)|docs/bugs/(\d{3})-")
FOLDER = re.compile(r"[^\s\"'\\`=:,;(){}<>|&]*$")  # the path that ends where a match starts
ESCAPE = re.compile(r"\\[nrt\"]")  # tool arguments are JSON text: `\n` right before a path is no part of it
RECENT = 30  # file touches that say what a call was working on
COMMIT = re.compile(r"\bgit(?: -[cC] \S+)* commit\b")
TRAILER = re.compile(r"Jig-(?:Bug|Spec): *([\w./-]+(?: *, *[\w./-]+)*)")
# `jig tag k=v …` where a command starts; words in quotes or in a here-document do not count.
QUOTED = re.compile(r"\"(?:[^\"\\]|\\.)*\"|'[^']*'")
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1[^\n]*\n.*?^[ \t]*\2[ \t]*$", re.S | re.M)
TAG = re.compile(
    r"(?:^|[;&|\n])[ \t]*(?::[ \t]+|python3?[ \t]+)?(?:[\w.~${}/-]*/)?jig[ \t]+tag"
    r"((?:[ \t]+[a-z][a-z0-9_-]*=[^\s;&|'\"`()<>$*\\]+)+)"  # what `jig tag` accepts
)

COORDINATE = {
    "task",
    "create_session",
    "send_session_message",
    "relay_session_input",
    "get_session",
    "get_sessions_status",
    "list_sessions_and_chats",
    "archive_session",
    "read_agent",
    "write_agent",
    "get_session_automation",
}
EDITS = {"edit", "create", "apply_patch"}
TOOLS = {  # other hosts' tool names, in Copilot's terms
    "Bash": "bash",
    "exec_command": "bash",
    "shell": "bash",
    "local_shell": "bash",
    "Edit": "edit",
    "MultiEdit": "edit",
    "NotebookEdit": "edit",
    "Write": "create",
    "Agent": "task",
    "Task": "task",
    "SendMessage": "task",
    "spawn_agent": "task",
    "send_input": "task",
}
PATCHED = re.compile(r"\*\*\* (?:Add|Update|Delete) File: (\S+)")
# Notes and receipts, not the product.
SCRATCH = re.compile(
    r"^(?:/private)?/(?:tmp|var/folders)/|/\.copilot/|/\.claude/scratch-workspaces/"
    r"|/Documents/Codex/\d{4}-\d\d-\d\d/"  # Codex app chats, named after the request
)
CODE = re.compile(
    r"\.(?:py|[cm]?[jt]sx?|java|kt|go|rs|rb|sh|bash|css|scss|less|html?|sql|ya?ml|toml|xml|gradle|tf)$"
)
PROSE = re.compile(r"\.(?:md|mdx|rst|adoc|txt)$")
ARCH_DOC = re.compile(r"/decisions/|/adr-|architecture|/design/", re.I)
SPEC_DOC = re.compile(r"/specs?/|/bugs/|/slice-|spec\.md$")
SHELL_PATH = re.compile(r"[\w./~@-]+\.\w{1,6}\b")
SHELL_WRITE = re.compile(
    r"\bsed -i|write_text\(|writeFile|open\([^)]*[\"'][wa]b?[\"']|\bcat\s*>|\btee\s"
)
SHELL_SHIP = re.compile(
    r"\bgit(?: -[cC] \S+)* (?:commit|push|merge|rebase|cherry-pick)\b"
    r"|\bgh pr (?:create|merge|edit|comment|ready)\b|\bgh run\b"
)
SHELL_TEST = re.compile(
    r"pytest|unittest|run_tests|\b(?:npm|yarn|pnpm) (?:run )?test|vitest|jest|\bruff\b|eslint"
    r"|\btsc\b|\bmvn\b|gradle|playwright|\b(?:go|cargo) test|\bjig[\"']? (?:check|teeth)"
)
REVIEW_ASK = re.compile(
    r"\b(?:pr|arch|code|security|independent)-review\b|\bre-?review\b"
    r"|^\W*(?:[\w-]+ ){0,5}review\b(?! (?:comment|feedback|finding|fix))",
    re.I,
)
CHILD_REPORT = re.compile(r"^\W*Session \"[^\"]+\" (?:finished|needs|is|has|reported)")
# What a name says about the work: agent types, skill names, subagent descriptions.
CATEGORIES = (  # first match wins
    (
        "review",
        r"review|critic|judge|skeptic|rubber|verif|fresh|complian|craft|reconcil|audit|confirm"
        r"|quality|health|security|guardian",
    ),
    ("debug", r"debug|\bbugs?\b|diagnos|troubleshoot|\brca\b|oncall|\bfix"),
    (
        "research",
        r"explor|research|investigat|scout|search|locate|\bfind|analy[sz]|orient|explain|fetch|guide",
    ),
    ("architecture", r"architect|\bplan|design|\badr\b|reframe|decide|decision"),
    ("spec", r"\bspec|clarif|vision|elicit|shape|contract|\bdraft"),
    ("implement", r"implement|build|runner|\btdd\b|\bcode\b|author|finish|correct|rewrite|apply"),
    ("ship", r"\bland|\bship|release|deploy|merge|slate"),
    ("docs", r"\bdocs?\b|document|readme|memory"),
    ("coordinate", r"orchestrat|coordinat|dispatch|scrum"),
)
# When one call did several things, the first of these names it.
ACTS = ("review", "coordinate", "implement", "architecture", "spec", "docs", "ship")


@dataclass
class Span:
    """The stretch of a session between two requests that name a ticket."""

    asked: str | None = None
    pull: str | None = None
    files: list[tuple[int, str, int]] = field(default_factory=list)  # (call number, ticket, weight)
    commits: list[tuple[int, str]] = field(default_factory=list)  # (call number, ticket)


@dataclass
class Call:
    cost: float
    when: str
    agent: str
    kind: str | None  # the task its agent's type names
    hint: str | None  # the task its agent's description suggests
    named: str | None  # the ticket its agent's description names
    skill: str
    model: str
    lane: tuple  # (agent id, request number): tags, skills and reading calls stay in their lane
    span: Span
    n: int
    tags: dict
    task: str | None = None
    source: str = ""
    tokens: tuple = ()  # Claude Code: counts per kind (KINDS), to split the session's cost
    did: set = field(default_factory=set)  # what its tools amount to


def args_text(args) -> str:
    if isinstance(args, dict) and isinstance(args.get("command"), str):
        return args["command"]  # as typed: JSON would turn its newlines into "\\n"
    return args if isinstance(args, str) else json.dumps(args or {}, ensure_ascii=False)


def tickets(text: str) -> list[str]:
    """Slice ids and tracker keys in the order they appear. A `?` marks an id with a word before it that may be no jig project."""
    found = [(m.start(), "?" * ("/" in m.group(1)) + m.group(1)) for m in SLICE.finditer(text)]
    found += [
        (m.start(), m.group(1))
        for m in TRACKER.finditer(text)
        if m.group(1).split("-")[0] not in NOT_TRACKERS
    ]
    return [t for _, t in sorted(found)]


def first_ticket(text: str) -> str | None:
    return next(iter(tickets(text)), None)


def blanked(text: str) -> str:
    """`text` with here-documents and quoted words turned to spaces, so offsets still match: what the shell runs."""
    for pattern in (HEREDOC, QUOTED):
        text = pattern.sub(lambda m: " " * len(m.group()), text)
    return text


SEPARATOR = re.compile(r"&&|\|\||[;|&\n]")
JIG_VAR = re.compile(r"(?:^|[\s;&|])(\w+)=([\"']?)((?:python3?[ \t]+)?(?:[\w.~${}/-]*/)?jig)\2(?=[\s;&|]|$)")


def via_vars(text: str) -> str:
    """`J=/p/jig; $J tag …` with each use of a variable set to a jig command written as `jig`."""
    shell = blanked(text)
    for name in {m.group(1) for m in JIG_VAR.finditer(text) if shell.startswith(m.group(1), m.start(1))}:  # not quoted
        text = re.sub(rf'"\${{?{name}}}?"|\${{{name}}}|\${name}\b(?=[ \t]+tag\b)', "jig", text)
    return text


def committed(command: str) -> str | None:
    """The ticket a `git commit` command names, if it names exactly one; trailers come first. Only a commit the
    shell runs counts, and only its own words: not one quoted in a test or a here-document, nor a later command."""
    shell = blanked(command).replace("\\\n", "  ")  # a line continued with `\` is one command
    m = next((m for m in COMMIT.finditer(command) if shell.startswith("git", m.start())), None)  # `-C "/p"` is quoted
    if not m:
        return None
    end = SEPARATOR.search(shell, m.end())
    message = command[m.end() : end.start() if end else len(command)]
    ids = {t.strip() for found in TRAILER.findall(message) for t in found.split(",")}
    ids = ids or set(tickets(ITEM_PATH.sub("", message)))
    ids = {i for i in ids if not any(j.endswith(f"/{i}") for j in ids)}  # one/007-02 and 007-02 are one ticket
    return ids.pop() if len(ids) == 1 else None


def category(name: str) -> str | None:
    text = name.lower()
    return next((task for task, pattern in CATEGORIES if re.search(pattern, text)), None)


def written(paths: list[str]) -> str | None:
    """What writing these files amounts to; None for scratch files and data."""
    real = [p for p in paths if not SCRATCH.search(p)]
    prose = [p for p in real if PROSE.search(p)]
    if any(map(CODE.search, real)):
        return "implement"
    if any(map(ARCH_DOC.search, prose)):
        return "architecture"
    return ("spec" if any(map(SPEC_DOC.search, prose)) else "docs") if prose else None


def acts(name: str, args) -> set:
    """What one tool call amounts to; empty when it only read."""
    text = args_text(args)
    if name in EDITS:
        path = (
            str(args.get("path") or args.get("file_path") or "") if isinstance(args, dict) else ""
        )
        return {written(PATCHED.findall(text) or [path])} - {None}
    if name in COORDINATE:
        return {"coordinate"}
    if name != "bash":
        return set()
    return {
        "review" if "gh pr review" in text else None,
        written(SHELL_PATH.findall(text)) if SHELL_WRITE.search(text) else None,
        "ship" if SHELL_SHIP.search(text) else "implement" if SHELL_TEST.search(text) else None,
    } - {None}


def price(usage: dict) -> float:
    return ((usage.get("copilotUsage") or {}).get("totalNanoAiu") or 0) / 1e9


REPOS: dict = {}
LISTS: dict = {}


def id_prefixes(folder: str) -> tuple[str, dict]:
    """(repo's top, {project folder: id prefix}) by the nearest `.jig/projects` at or above `folder` (jig spec 157)."""
    if folder not in LISTS:
        LISTS[folder] = "", {}
        for top in (Path(folder), *Path(folder).parents):
            try:
                rows = [ln.split() for ln in (top / ".jig" / "projects").read_text(errors="replace").split("\n")]
            except OSError:
                continue
            rows = [r for r in rows if len(r) == 2 and not r[0].startswith("#")]
            LISTS[folder] = str(top), {os.path.normpath(f): f"{n}/" if len(rows) > 1 else "" for n, f in rows}
            break
    return LISTS[folder]


@functools.lru_cache(maxsize=None)  # asked for every file of a span, again for each of its calls
def item_of(raw: str | None, cwd: str) -> str | None:
    """The ticket a file or some prose names, by the projects the repo lists now; None for a slice file of no project."""
    folder, bar, item = (raw or "").rpartition("|")
    at = os.path.normpath(os.path.join(cwd or "/", folder))
    places = dict.fromkeys((at, re.sub(r"/\.(?:claude/)?worktrees/[^/]+", "", at)))  # a worktree's folder is often gone
    if bar:
        found = (names.get(os.path.relpath(p, top)) for p in places for top, names in [id_prefixes(p)] if top)
        prefix = next((x for x in found if x is not None), "" if folder.endswith("docs/") else None)
        return None if prefix is None else prefix + item
    if raw and raw.startswith("?"):
        prefix, _, item = raw[1:].partition("/")
        return raw[1:] if any(f"{prefix}/" in id_prefixes(p)[1].values() for p in places) else item
    return raw


def project_of(folder: str) -> str:
    """owner/name from the repository's git config, else its folder name; scratch is no project.

    A worktree's folder is often gone by report time, so read the repository it came from."""
    if not folder or SCRATCH.search(folder.rstrip("/") + "/"):
        return ""
    root = re.split(r"/\.(?:claude/)?worktrees/", folder)[0]
    codex = re.search(r"/\.codex/worktrees/[^/]+/[^/]+", folder)
    root = folder[: codex.end()] if codex else root
    if root not in REPOS:
        REPOS[root] = repo_name(Path(root))
    return REPOS[root]


def owner_name(url: str) -> str:
    """owner/name from a git remote URL."""
    m = re.search(r"([\w.-]+/[\w.-]+?)(?:\.git)?/?$", url.replace(":", "/")) if url else None
    return m.group(1) if m else ""


def repo_name(start: Path) -> str:
    try:
        for p in (start, *start.parents):
            if p in (Path.home(), p.parent):
                break
            git = p / ".git"
            if git.is_file():
                m = re.match(r"gitdir: *(.+)", git.read_text(errors="replace"))
                git = Path(m.group(1).strip().split("/worktrees/")[0]) if m else git
            if git.is_dir():
                text = (git / "config").read_text(errors="replace")
                url = re.search(r'\[remote "origin"\][^\[]*?url *= *(\S+)', text)
                return owner_name(url.group(1) if url else "") or p.name
    except OSError:
        pass
    return start.name


KINDS = ("input", "output", "cache read", "cache write 5m", "cache write 1h", "web search")
RATIOS = (1.0, 5.0, 0.1, 1.25, 2.0, 0.0)  # only for a model too rarely seen to fit


def kinds(u: dict, camel: bool = False) -> tuple:
    """A Claude usage record as counts per kind (KINDS): transcript or cost-state keys."""
    get = lambda key: float(u.get(key) or 0)  # noqa: E731
    if camel:
        hour = get("cacheCreationEphemeral1hInputTokens")
        write = get("cacheCreationInputTokens")
        names = ("inputTokens", "outputTokens", "cacheReadInputTokens")
        return (*map(get, names), write - hour, hour, get("webSearchRequests"))
    hour = float((u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens") or 0)
    searches = float((u.get("server_tool_use") or {}).get("web_search_requests") or 0)
    names = ("input_tokens", "output_tokens", "cache_read_input_tokens")
    return (*map(get, names), get("cache_creation_input_tokens") - hour, hour, searches)


def one_write_price(prices: tuple, counts: tuple) -> tuple:
    """Prices with both cache writes at the session's own average write price: the transcript
    and the host's totals do not split cache writes by lifetime the same way."""
    writes = counts[3] + counts[4]
    if not writes:
        return prices
    rate = (prices[3] * counts[3] + prices[4] * counts[4]) / writes
    return (*prices[:3], rate, rate, *prices[5:])


def dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def solve(records: list, cols: list) -> list | None:
    """Least squares on the relative error, so each record counts once whatever its size."""
    n = len(cols)
    if not n or len(records) < n + 2:
        return None
    scale = [max(abs(r[1][k]) for r in records) or 1.0 for k in cols]
    a = [[0.0] * (n + 1) for _ in range(n)]  # the normal equations
    for dollars, x in records:
        row = [x[k] / sc / dollars for k, sc in zip(cols, scale)]
        for i in range(n):
            for j in range(n):
                a[i][j] += row[i] * row[j]
            a[i][n] += row[i]
    for col in range(n):  # Gauss-Jordan with partial pivoting
        pivot = max(range(col, n), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            return None
        a[col], a[pivot] = a[pivot], a[col]
        for r in range(n):
            if r != col:
                f = a[r][col] / a[col][col]
                a[r] = [v - f * w for v, w in zip(a[r], a[col])]
    prices = [0.0] * len(KINDS)
    for i, (k, sc) in enumerate(zip(cols, scale)):
        prices[k] = a[i][n] / a[i][i] / sc
    return prices


def fit_prices(records: list[tuple[float, tuple]]) -> tuple | None:
    """Per-kind prices that reproduce a model's (dollars, kinds) records from Claude Code.

    Records the host priced differently (a premium, a discount) are set aside round by
    round, and a kind whose price comes out negative is dropped. None when too few records."""
    keep = [r for r in records if r[0] > 0]
    prices = None
    for _ in range(5):
        cols = [k for k in range(len(KINDS)) if any(r[1][k] for r in keep)]
        prices = solve(keep, cols)
        while prices and any(p < 0 for p in prices):
            cols = [k for k in cols if prices[k] >= 0]
            prices = solve(keep, cols)
        if not prices:
            return None
        errors = [abs(dot(prices, x) - d) / d for d, x in keep]
        cut = max(0.02, sorted(errors)[len(errors) // 2])
        good = [r for r, e in zip(keep, errors) if e <= cut]
        if len(good) == len(keep) or len(good) < len(cols) + 2:
            break
        keep = good
    return tuple(prices) if prices else None


class Session:
    """One session, fed event by event by a host's reader. `seen` holds calls counted elsewhere."""

    host = ""
    WANTED: tuple = ()  # cheap pre-filter: logs run to gigabytes
    KEPT: tuple = ("project", "name", "short", "sid", "cwd", "branch", "extra", "unpriced")  # what `Cache` keeps

    def __init__(self, path: Path, seen: set):
        self.path, self.seen = path, seen
        self.project = self.name = self.short = self.sid = self.cwd = self.branch = ""
        self.calls: list[Call] = []
        self.span, self.request = Span(), 0
        self.agents: dict = {}  # agent id -> (name, kind, hint, ticket)
        self.skills: dict = {}  # lane -> the last skill loaded in it
        self.tags: dict = {}  # lane -> the tags in force in it
        self.defaults: dict = {}  # request -> (task its wording suggests, first call)
        self.extra: list[tuple[str, float]] = []  # (when, cost) the host counted, not itemised
        self.unpriced = False  # the host recorded no cost for this session
        self.folders: dict = {}  # folder -> the project `project_of` gave for it
        self.read()
        self.project = self.project or "(no repository)"
        settle_tasks(self.calls, self.defaults)

    def read(self) -> None:
        raise NotImplementedError

    def lines(self, path: Path, wanted: tuple):
        with path.open(errors="replace") as fh:
            for line in fh:
                if any(w in line for w in wanted):
                    try:
                        yield json.loads(line)
                    except ValueError:
                        continue  # a broken line

    def project_at(self, folder: str) -> str:
        self.folders[folder] = project_of(folder)
        return self.folders[folder]

    def lane(self, who) -> tuple:
        return who, 0 if who else self.request

    def asked(self, text: str) -> None:
        self.request += 1
        if self.name and self.name in text:
            self.name = ""  # never print request text
        text = text[:6000]
        if REVIEW_ASK.search(text[:300]):
            self.defaults[self.request] = ("review", 0)
        elif CHILD_REPORT.search(text):
            self.defaults[self.request] = ("coordinate", 0)
        ticket, pull = first_ticket(text), PULL.search(text)
        if ticket or pull:
            self.span = Span(asked=ticket, pull=f"PR {pull.group(1)}" if pull else None)

    def started(self, who, name: str, desc: str, inherited: dict | None = None) -> None:
        """A subagent; it carries its parent's tags, except the task: its type says that."""
        self.agents[who] = (name, category(name), category(desc), first_ticket(desc))
        parent = self.tags.get(self.lane(None), {}) if inherited is None else inherited
        self.tags[self.lane(who)] = {k: v for k, v in parent.items() if k != "task"}

    def loaded(self, who, skill: str) -> None:
        self.skills[self.lane(who)] = skill

    def priced(self, cost: float, who, when: str, key, model, task=None, tokens=()):
        if (key is not None and key in self.seen) or not (cost or any(tokens)):
            return None
        if key is not None:
            self.seen.add(key)
        unknown = ("subagent" if who else "main session", None, None, None)
        name, kind, hint, named = self.agents.get(who, unknown)
        lane = self.lane(who)
        skill, tags = self.skills.get(lane, NONE), dict(self.tags.get(lane, {}))
        call = Call(
            cost,
            when,
            name,
            kind,
            hint,
            named,
            skill,
            model or "?",
            lane,
            self.span,
            len(self.calls),
            tags,
            task,
        )
        call.tokens = tokens
        self.calls.append(call)
        return call

    def used(self, call: Call, name: str, args) -> None:
        """A tool the call ran."""
        name = TOOLS.get(name, name)
        call.did |= acts(name, args)
        text = args_text(args)
        paths = ESCAPE.sub(" ", text) if "specs/" in text or "docs/bugs/" in text else ""
        for m in ITEM_PATH.finditer(paths):
            spec, part, bug = m.groups()
            folder = FOLDER.search(paths[max(0, m.start() - 400) : m.start()]).group().lstrip("@*#![]")
            item = f"{folder}|{spec}-{part}" if spec else f"bug {bug}"  # `item_of` reads the folder at report time
            call.span.files.append((call.n, item, 3 if name in EDITS else 1))
        if name != "bash":
            return
        ticket = committed(text)
        if ticket:
            call.span.commits.append((call.n, ticket))
        for m in TAG.finditer(QUOTED.sub("", HEREDOC.sub("", via_vars(text)))):
            found = dict(pair.split("=", 1) for pair in m.group(1).split())
            self.tags.setdefault(call.lane, {}).update(found)
            call.tags.update(found)


class Copilot(Session):
    host = "copilot"
    WANTED = (
        "session.start",
        "session.resume",
        "session.context_changed",
        "session.usage_record",
        "session.usage_checkpoint",
        "session.shutdown",
        "session.compaction_complete",
        "user.message",
        "assistant.message",
        "subagent.started",
        "skill.invoked",
    )

    def read(self) -> None:
        self.short, self.name = self.path.parent.name[:8], self.given_name()
        self.sid = self.path.parent.name
        self.by_id: dict[str, Call] = {}
        self.host_total = self.own = 0.0
        self.gaps: list[tuple[str, float]] = []  # (when, host total minus itemised calls so far)
        for r in self.lines(self.path, self.WANTED):
            try:
                self.event(r)
            except (TypeError, KeyError, AttributeError):
                continue  # an unfamiliar line
        self.gaps.append((self.gaps[-1][0] if self.gaps else "", self.host_total - self.own))
        self.extra = self.not_itemised()

    def given_name(self) -> str:
        """A name the owner or another session gave it. Automatic names often quote a request."""
        try:
            text = (self.path.parent / "workspace.yaml").read_text(errors="replace")
        except OSError:
            return ""
        m = re.search(r"^name: *([^|>\s].*)$", text, re.M)
        return m.group(1).strip("\"' ") if m and re.search(r"^user_named: true", text, re.M) else ""

    def event(self, r: dict) -> None:
        kind, d, who, when = r["type"], r["data"], r.get("agentId"), r.get("timestamp") or ""
        if kind in ("session.start", "session.resume", "session.context_changed"):
            self.located(d.get("context") or d)
        elif kind in ("session.shutdown", "session.usage_checkpoint"):
            self.host_total = max(self.host_total, (d.get("totalNanoAiu") or 0) / 1e9)
            self.gaps.append((when, self.host_total - self.own))
        elif kind == "user.message":
            if not who and d.get("source") != "autopilot":
                self.asked(str(d.get("content") or ""))
        elif kind == "subagent.started":
            self.started(who, d.get("agentName") or "subagent", d.get("agentDescription") or "")
        elif kind in ("skill.invoked", "skill.invoked_ref"):
            self.loaded(who, d["name"])
        elif kind == "session.usage_record":
            self.charge(d["usage"], who, when, r.get("id"))
        elif kind == "session.compaction_complete":
            self.charge(d["compactionTokensUsed"], who, when, r.get("id"), "compaction")
        elif kind == "assistant.message":
            call = self.by_id.get(d.get("apiCallId"))
            for t in (d.get("toolRequests") or []) if call else []:
                self.used(call, t.get("name") or "", t.get("arguments"))

    def located(self, ctx: dict) -> None:
        folder = ctx.get("gitRoot") or ctx.get("cwd") or ""
        self.cwd, self.branch = self.cwd or ctx.get("cwd") or "", self.branch or ctx.get("branch") or ""
        copilot_home = self.path.parents[2]  # its chat folders are not projects
        if folder and copilot_home not in (Path(folder), *Path(folder).parents):
            self.project = self.project or self.project_at(folder)
        self.project = ctx.get("repository") or self.project

    def charge(self, usage: dict, who, when: str, event_id, task: str | None = None) -> None:
        """Copilot logs a call's price first, then its messages under the same id."""
        credits = price(usage)
        self.own += credits
        usage_id = (usage.get("accounting") or {}).get("usageId")
        call = self.priced(credits, who, when, usage_id or event_id, usage.get("model"), task)
        if call and usage_id:
            self.by_id[usage_id] = call

    def not_itemised(self) -> list[tuple[str, float]]:
        """Spend the host counted without pricing the calls, dated by the checkpoint it shows at.

        A gap that a later checkpoint closes was only a price not yet logged."""
        out, booked = [], 0.0
        lowest = float("inf")
        floor = []
        for when, gap in reversed(self.gaps):
            lowest = min(lowest, max(0.0, gap))
            floor.append((when, lowest))
        for when, gap in reversed(floor):
            if gap - booked > 0.005:
                out.append((when, gap - booked))
                booked = gap
        return out


class Claude(Session):
    """Claude Code: tokens on every call, dollars only as running session totals per model."""

    host = "claude"
    WANTED = ('"type":"user"', '"type":"assistant"', '"cost-state"')
    KEPT = (*Session.KEPT, "totals", "steps", "process", "final", "ended")

    def read(self) -> None:
        self.short, self.sid = self.path.stem[:8], self.path.stem
        self.by_id: dict[str, Call] = {}
        self.spawned: dict = {}  # Agent tool call id -> (tags, span) where it ran
        self.totals: dict = {}  # model -> (dollars, kinds) at the last cost-state
        self.steps: list = []  # (model, (dollars, kinds)) added between two cost-states
        self.command = ""  # a slash command whose skill may load next
        self.process, self.final, self.last = None, 0.0, ""
        self.read_file(self.path, None)
        self.ended = self.last  # the cost-state is in the main log
        found = []
        for f in (self.path.with_suffix("") / "subagents").glob("agent-*.jsonl"):
            try:
                meta = json.loads(f.with_suffix(".meta.json").read_text())
            except (OSError, ValueError):
                meta = {}
            found.append((meta.get("spawnDepth") or 1, str(f), f, meta))
        for _, _, f, meta in sorted(found, key=lambda x: x[:2]):  # parents first
            who = f.stem[len("agent-") :]
            tags, span = self.spawned.get(meta.get("toolUseId"), ({}, self.span))
            self.span = span  # its work belongs to the request that started it
            self.started(
                who, meta.get("agentType") or "subagent", meta.get("description") or "", tags
            )
            self.read_file(f, who)

    def read_file(self, path: Path, who) -> None:
        for e in self.lines(path, self.WANTED):
            try:
                self.entry(e, who)
            except (TypeError, KeyError, AttributeError):
                continue

    def entry(self, e: dict, who) -> None:
        self.last = e.get("timestamp") or self.last
        if e.get("type") == "cost-state" and who is None:
            self.process, self.final = e.get("startTime"), e.get("totalCostUSD") or 0.0
            for model, u in (e.get("modelUsage") or {}).items():
                now = (u.get("costUSD") or 0.0, kinds(u, camel=True))
                before = self.totals.get(model)
                if before and now[0] > before[0]:
                    step = tuple(a - b for a, b in zip(now[1], before[1]))
                    self.steps.append((model, (now[0] - before[0], step)))
                self.totals[model] = now
            return
        self.project = self.project or self.project_at(e.get("cwd") or "")
        self.cwd, self.branch = self.cwd or e.get("cwd") or "", self.branch or e.get("gitBranch") or ""
        m = e["message"]
        if e.get("type") == "user":
            if who is None:
                self.user(e, m.get("content"))
            return
        if e.get("type") != "assistant":
            return
        if who is None:
            self.command = ""  # a skill loaded after a reply came from the Skill tool
        if m.get("model") == "<synthetic>":
            return
        key, counts = m.get("id") or e.get("requestId"), kinds(m.get("usage") or {})
        call = self.by_id.get(key)
        if call is None:
            call = self.priced(0.0, who, self.last, key, m.get("model"), tokens=counts)
            if call is None:
                return  # first logged in another transcript, or empty
            self.by_id[key] = call
        call.tokens = max(call.tokens, counts, key=sum)  # each content block repeats the usage
        for b in m.get("content") or []:
            if isinstance(b, dict) and b.get("type") == "tool_use":
                name, args = b.get("name") or "", b.get("input") or {}
                self.used(call, name, args)
                if name == "Skill":
                    self.loaded(who, str(args.get("skill") or ""))
                elif name in ("Agent", "Task"):
                    self.spawned[b.get("id")] = (dict(self.tags.get(self.lane(who), {})), self.span)

    def user(self, e: dict, content) -> None:
        if isinstance(content, list):
            if any(isinstance(b, dict) and b.get("type") == "tool_result" for b in content):
                return
            content = "\n".join(b.get("text", "") for b in content if isinstance(b, dict))
        if not isinstance(content, str):
            return
        if content.startswith("Base directory for this skill"):
            if self.command:  # right after a slash command: it was a skill, not a built-in
                self.loaded(None, self.command)
            self.command = ""
            return
        skip = e.get("isMeta") or e.get("isCompactSummary")
        skip = skip or content.startswith("[Request interrupted")
        if skip or e.get("turnOrigin") not in (None, "human", "sdk"):
            return  # summaries, notifications, peers, the host's own nudges
        command = re.search(r"<command-name>/?([^<]+)</command-name>", content)
        if command:
            args = re.search(r"<command-args>(.*?)</command-args>", content, re.S)
            self.asked(args.group(1) if args else "")
            self.command = command.group(1).strip()
        else:  # tags mark text the host added; the owner's words may follow its reminders
            body = REMINDERS.sub("", content).lstrip()
            if body and not body.startswith("<"):
                self.asked(body)

    def share_cost(self, prices: dict) -> None:
        """Split each model's dollar total over its calls, by tokens at that model's prices.

        What the host counted beyond the calls in the transcript (its own side calls) is not
        itemised."""
        if not self.totals:
            self.unpriced = True
            return
        for model, (dollars, counts) in self.totals.items():
            each = one_write_price(prices.get(model, RATIOS), counts)
            total = dot(each, counts)
            here = sum(dot(each, c.tokens) for c in self.calls if c.model == model)
            rate = dollars / max(total, here) if max(total, here) > 0 else 0.0
            for c in self.calls:
                if c.model == model:
                    c.cost = dot(each, c.tokens) * rate
            if dollars - here * rate > 1e-9:
                self.extra.append((self.ended, dollars - here * rate))


REMINDERS = re.compile(r"^(?:\s*<system-reminder>.*?</system-reminder>)+", re.S)

# `cmd: "…"` in a call's JSON arguments, or in the script of a code-mode call (`{cmd:'…'}`)
CODEX_CMD = re.compile(
    r"""["']?\b(?:cmd|command)["']?\s*:\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\]|\\.)*`)"""
)


def unquote(text: str) -> str:
    try:
        return (
            json.loads(text)
            if text[0] == '"'
            else json.loads('"' + text[1:-1].replace('"', '\\"') + '"')
        )
    except ValueError:
        return text[1:-1]


def codex_tools(p: dict) -> list:
    """A Codex tool call as (name, args) in Copilot's terms; scripts can run several commands."""
    name, raw = p.get("name") or "", str(p.get("arguments") or p.get("input") or "")
    if name == "apply_patch" or "*** Begin Patch" in raw:
        return [("apply_patch", raw)]
    found = [unquote(c) for c in CODEX_CMD.findall(raw)]
    return [("bash", {"command": c}) for c in found] or [(TOOLS.get(name, name), raw)]


class Codex(Session):
    """Codex: one file per thread; tokens per call, no price."""

    host = "codex"
    WANTED = (
        '"session_meta"',
        '"turn_context"',
        '"UserMessage"',
        '"function_call"',
        '"custom_tool_call"',
        '"token_count"',
    )

    KEPT = (*Session.KEPT, "thread", "parent", "who", "began", "first_ask")
    forks: dict = {}  # path -> the thread it was forked from; set by load(), parents read first
    history: dict = {}  # thread id -> (token counts, tool call ids), for threads forked later

    def read(self) -> None:
        self.short = self.path.stem[-8:]
        self.who, self.model, self.total = None, "?", None
        self.thread = self.parent = None
        self.began, self.met, self.first_ask = "", False, ""
        self.timeline: list = []  # (when, tags, request span) from then on, for its children
        self.pending: list = []  # tools run since the last token count
        rows = list(self.lines(self.path, self.WANTED))
        counts, calls = {fingerprint(r) for r in rows}, {call_id(r) for r in rows}
        # Older forks open with a copy of the parent's history, token counts and all.
        theirs = self.history.get(self.forks.get(self.path), (set(), set()))
        copies = [
            i
            for i, r in enumerate(rows)
            if {fingerprint(r), call_id(r)} & {*theirs[0], *theirs[1]} - {None}
        ]
        for i, r in enumerate(rows):
            if copies and i <= copies[-1] and r.get("type") not in ("session_meta", "turn_context"):
                continue
            try:
                self.event(r)
            except (TypeError, KeyError, AttributeError):
                continue
        if self.thread in self.forks.values():
            self.history[self.thread] = (counts - {None}, calls - {None})

    def event(self, r: dict) -> None:
        kind, p, when = r.get("type"), r.get("payload") or {}, r.get("timestamp") or ""
        if kind == "session_meta":
            if self.met:
                return  # a forked thread copies its parent's header after its own
            self.met = True
            source = p.get("source") if isinstance(p.get("source"), dict) else {}
            sub = source.get("subagent")
            self.thread, self.began = p.get("id"), when
            if isinstance(sub, dict):  # a spawned thread, or one of Codex's own (`other`)
                spawn = sub.get("thread_spawn") or {}
                role = spawn.get("agent_role") or sub.get("other")
                self.who = self.thread or "subagent"
                self.parent = spawn.get("parent_thread_id") or p.get("parent_thread_id")
                self.started(self.who, role if isinstance(role, str) else "subagent", "")
            self.parent = self.parent or p.get("forked_from_id")  # a forked conversation
            url = (p.get("git") or {}).get("repository_url")
            self.sid, self.cwd = self.thread or self.path.stem, p.get("cwd") or ""
            self.branch = (p.get("git") or {}).get("branch") or ""
            self.project = self.project or owner_name(url or "") or self.project_at(p.get("cwd") or "")
        elif kind == "turn_context":
            self.model = p.get("model") or self.model
            self.project = self.project or self.project_at(p.get("cwd") or "")
        elif p.get("type") == "item_completed":
            item = p.get("item") or {}
            parts = item.get("content") or []
            text = "\n".join(b.get("text") or "" for b in parts if isinstance(b, dict))
            if item.get("type") == "UserMessage" and self.who is None:
                if not text.lstrip().startswith("<"):  # markup is the host's
                    self.asked(text)
                    self.first_ask = self.first_ask or when
                    self.timeline.append((when, {}, self.span))
        elif p.get("type") in ("function_call", "custom_tool_call"):
            self.pending += codex_tools(p)
        elif p.get("type") == "token_count" and p.get("info"):
            total = (p["info"].get("total_token_usage") or {}).get("total_tokens")
            if total == self.total:
                return  # the same count, sent again
            self.total = total
            used = (p["info"].get("last_token_usage") or {}).get("total_tokens") or 0
            call = self.priced(float(used), self.who, when, None, self.model)
            for name, args in self.pending if call else []:
                self.used(call, name, args)
            self.pending = []
            if call:
                tags = dict(self.tags.get(self.lane(self.who), {}))
                self.timeline.append((when, tags, self.span))


def fingerprint(r: dict):
    """A Codex token count, as the same in the thread that made it and in a fork's copy."""
    p = r.get("payload") or {}
    if p.get("type") != "token_count" or not p.get("info"):
        return None
    usage = (p["info"].get("total_token_usage"), p["info"].get("last_token_usage"))
    return json.dumps(usage, sort_keys=True)


def call_id(r: dict):
    p = r.get("payload") or {}
    return p.get("call_id") if p.get("type") in ("function_call", "custom_tool_call") else None


def fixed(c: Call):
    """The task a tag, the agent's type or the skill names, strongest first."""
    if c.tags.get("task"):
        return c.tags["task"].lower(), "tag"
    if c.kind:
        return c.kind, "agent"
    skill = category(c.skill) if c.skill != NONE else None
    return (skill, "skill") if skill else None


def settle_tasks(calls: list[Call], defaults: dict) -> None:
    """Named tasks first; then a guess from what the call did.

    A guessed call that only read takes the task of the next call that acts in its lane,
    else the last. In a request worded as a review, everything but a change to code is part
    of the review."""
    lanes = defaultdict(list)
    for c in calls:
        if c.task == "compaction":
            c.source = "host"
            continue
        named = fixed(c)
        if named:
            c.task, c.source = named
        else:
            c.task, c.source = c.hint or next((t for t in ACTS if t in c.did), None), "guess"
        lanes[c.lane].append(c)
    for (who, request), lane in lanes.items():
        default, start = (None, 0) if who else defaults.get(request, (None, 0))
        if default == "review":
            for c in lane:
                if c.source == "guess" and c.n >= start and c.task != "implement":
                    c.task = "review"
        known = None
        for c in reversed(lane):
            c.task = known = c.task or known
        for c in lane:
            c.task = known = c.task or known or default or "research"


def resolve(c: Call, cwd: str) -> tuple[str, str]:
    """(ticket, evidence) for a call, strongest evidence first."""
    s = c.span
    if c.tags.get("item"):
        return c.tags["item"], "tag"
    if c.named:
        return item_of(c.named, cwd), "subagent description"
    later = next((t for n, t in s.commits if n >= c.n), None)
    if later:
        return item_of(later, cwd), "commit"
    done = s.commits[-1][0] if s.commits else -1
    touched = [(n, item, w) for n, raw, w in s.files if n > done for item in [item_of(raw, cwd)] if item]
    if touched:
        near = [f for f in touched if f[0] <= c.n][-RECENT:] or touched[:1]
        weights = Counter()
        for _, ticket, w in reversed(near):  # latest first, so it wins a tie
            weights[ticket] += w
        return weights.most_common(1)[0][0], "spec or bug file"
    if s.commits:
        return item_of(s.commits[-1][1], cwd), "commit"
    if s.asked:
        return item_of(s.asked, cwd), "request"
    if s.pull:
        return s.pull, "pull request"
    return NONE, "none"


def spec_of(ticket: str) -> str:
    m = ITEM.fullmatch(ticket)
    return f"spec {m.group(1) + '/' if m.group(1) else ''}{m.group(2)}" if m else ticket


def discover(only: str | None, since: str) -> tuple[list, list[str]]:
    """(reader, log) pairs, oldest first, so a copied call counts where it was first logged."""
    env = os.environ.get
    places = {
        "copilot": (
            Copilot,
            env("COPILOT_HOME") or Path.home() / ".copilot",
            ["session-state/*/events.jsonl"],
        ),
        "claude": (
            Claude,
            env("CLAUDE_CONFIG_DIR") or Path.home() / ".claude",
            ["projects/*/*.jsonl"],
        ),
        "codex": (
            Codex,
            env("CODEX_HOME") or Path.home() / ".codex",
            ["sessions/**/rollout-*.jsonl", "archived_sessions/rollout-*.jsonl"],
        ),
    }
    cutoff = time.mktime(time.strptime(since, "%Y-%m-%d")) - 86400 if since else 0
    found, homes = [], []
    for host, (reader, home, patterns) in places.items():
        if only and host != only:
            continue
        homes.append(str(home))
        for pattern in patterns:
            for f in Path(home).glob(pattern):
                try:
                    mtime = f.stat().st_mtime
                except OSError:
                    continue
                # an older log holds nothing after --since; Claude Code's are needed for
                # the running totals a later session starts from (`own_totals`)
                if mtime >= cutoff or reader is Claude:
                    found.append((mtime, str(f), reader, f))
    return [(reader, f) for _, _, reader, f in sorted(found, key=lambda x: x[:2])], homes


class Seen:
    """`seen` as one log uses it: the calls it skipped because another log has them, and those it counted."""

    def __init__(self, seen: set):
        self.seen, self.repeats, self.counted = seen, set(), set()

    def __contains__(self, key) -> bool:
        if key in self.seen and key not in self.counted:
            self.repeats.add(key)
        return key in self.seen

    def add(self, key) -> None:
        self.seen.add(key)
        self.counted.add(key)


def stamp(path: Path) -> list:
    """What tells that a file changed: its size and time, or that it is not there."""
    try:
        st = path.stat()
    except OSError:
        return [str(path), None, None]
    return [str(path), st.st_size, st.st_mtime_ns]


# The fields of a Call that the steps after reading use; `kind`, `hint` and `did` only serve `settle_tasks`.
CALL = ("cost", "when", "agent", "named", "skill", "model", "lane", "n", "tags", "task", "source", "tokens")


class Cache:
    """Each log's parsed result, one file per log, for `--cache`.

    An entry holds what reading that one log gave and everything it depended on. It is used only while all of that
    still holds; otherwise, and whenever the entry cannot be read, the log is read as without a cache. What spans
    sessions (prices, totals, threads) is never kept. The content is plain JSON with a checksum, readable by the user
    only: no request text and no commands, but ids, folders and project names of private sessions."""

    NAME = re.compile(r"[0-9a-f]{64}\.json|[0-9a-f]{64}\.\w+\.tmp")

    def __init__(self, folder: Path):
        self.folder, self.used, self.broken, self.digests = folder, set(), False, {}
        try:
            code = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        except OSError:
            code = None
        encoding = codecs.lookup(locale.getpreferredencoding(False)).name  # "utf-8" and "UTF-8" are one encoding
        self.version = [code, sys.implementation.cache_tag, encoding]

    def session(self, reader, path: Path, seen: set) -> Session:
        """The session in this log, as `reader(path, seen)` gives it."""
        if not self.version[0]:
            return reader(path, seen)
        file = self.folder / (hashlib.sha256(os.fsencode(os.path.abspath(path))).hexdigest() + ".json")
        self.used.add(file.name)
        basis = self.basis(reader, path)  # before the read: a log that grows during it is read again next time
        s = self.kept(file, reader, path, seen, basis)
        if s is None:
            track = Seen(seen)
            s = reader(path, track)
            self.keep(file, s, basis, track)
        return s

    def basis(self, reader, path: Path) -> list:
        """What the parsed result depends on and can be known before the read."""
        files = [path]
        if reader is Copilot:
            files.append(path.parent / "workspace.yaml")
        if reader is Claude:
            files += sorted((path.with_suffix("") / "subagents").glob("agent-*"))
        fork = Codex.forks.get(path) if reader is Codex else None
        return [self.version, reader.host, [stamp(f) for f in files], fork, self.digest(fork)]

    def digest(self, thread) -> str | None:
        """A hash of the history a fork of `thread` skips."""
        history = Codex.history.get(thread)
        if history is None:
            return None
        if self.digests.get(thread, (None,))[0] is not history:  # two files can hold one thread
            told = [sorted(map(repr, part)) for part in history]
            self.digests[thread] = history, hashlib.sha256(repr(told).encode()).hexdigest()
        return self.digests[thread][1]

    def kept(self, file: Path, reader, path: Path, seen: set, basis: list) -> Session | None:
        if basis[2][0][1] is None:
            return None  # the log is gone
        try:
            head, body = file.read_bytes().split(b"\n", 1)
            if json.loads(head)["sum"] != hashlib.sha256(body).hexdigest():
                return None
            e = json.loads(body)
            if not self.holds(e, basis, reader, seen):
                return None
            s = reader.__new__(reader)
            spans = [Span(asked, pull, files, commits) for asked, pull, files, commits in e["spans"]]
            s.__dict__.update(e["fields"], path=path, seen=seen)
            s.calls = [Call(kind=None, hint=None, span=spans[i], **dict(zip(CALL, c))) for i, *c in e["calls"]]
            for c in s.calls:
                c.lane = tuple(c.lane)
            history = None
            if reader is Codex:
                s.timeline = [(when, tags, spans[i]) for when, tags, i in e["timeline"]]
                if e["history"] and s.thread in Codex.forks.values():
                    history = tuple(map(set, e["history"]))
            counted = set(e["counted"])
        except (OSError, ValueError, LookupError, TypeError, AttributeError, RecursionError):
            return None
        seen.update(counted)  # only once nothing can fail: a log read again starts from the same `seen`
        if history is not None:
            Codex.history[s.thread] = history
        return s

    def holds(self, e: dict, basis: list, reader, seen: set) -> bool:
        """Whether all that the entry's result depended on is still so."""
        if e["basis"] != basis or any(project_of(f) != p for f, p in e["folders"].items()):
            return False
        if not all(k in seen for k in e["repeats"]) or any(k in seen for k in e["counted"]):
            return False
        return not (reader is Codex and e["fields"]["thread"] in Codex.forks.values() and not e["history"])

    def keep(self, file: Path, s: Session, basis: list, track: Seen) -> None:
        if self.broken:
            return
        spans: dict = {}  # shared by calls, and changed through any of them later: kept once each

        def at(span: Span) -> int:
            return spans.setdefault(id(span), (len(spans), span))[0]

        history = Codex.history.get(s.thread) if isinstance(s, Codex) else None
        e = {
            "basis": basis,
            "folders": s.folders,
            "repeats": list(track.repeats),
            "counted": list(track.counted),
            "history": history and [list(part) for part in history],
            "fields": {k: getattr(s, k) for k in s.KEPT},
            "calls": [[at(c.span), *(getattr(c, k) for k in CALL)] for c in s.calls],
            "timeline": [[when, tags, at(span)] for when, tags, span in getattr(s, "timeline", ())],
        }
        e["spans"] = [[sp.asked, sp.pull, sp.files, sp.commits] for _, sp in spans.values()]
        temp = None
        try:
            body = json.dumps(e, separators=(",", ":")).encode()
            head = json.dumps({"log": os.path.abspath(s.path), "sum": hashlib.sha256(body).hexdigest()}).encode()
            self.folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            fd, temp = tempfile.mkstemp(prefix=file.stem + ".", suffix=".tmp", dir=self.folder)  # mode 0600
            with os.fdopen(fd, "wb") as fh:
                fh.write(head + b"\n" + body)
            os.replace(temp, file)
            temp = None
        except (OSError, ValueError, TypeError) as err:
            if isinstance(err, OSError):
                self.broken = True
                print(f"cost.py: --cache not written: {err}", file=sys.stderr)
        finally:
            if temp:
                try:
                    os.unlink(temp)
                except OSError:
                    pass

    def prune(self) -> None:
        """Drop the entries of logs that are gone, and the leftovers of a run that was killed."""
        try:
            names = [n for n in os.listdir(self.folder) if self.NAME.fullmatch(n) and n not in self.used]
        except OSError:
            return
        for name in names:
            file = self.folder / name
            try:
                if name.endswith(".tmp"):
                    gone = time.time() - file.stat().st_mtime > 86400
                else:
                    with file.open("rb") as fh:
                        gone = not os.path.exists(json.loads(fh.readline())["log"])
            except OSError:
                continue
            except (ValueError, LookupError, TypeError):
                gone = True
            if gone:
                try:
                    file.unlink()
                except OSError:
                    pass


def load(logs: list, cache: Cache | None = None) -> list[Session]:
    seen: set = set()
    out = []
    metas = codex_threads([p for r, p in logs if r is Codex])
    path_of = {thread: p for p, (thread, _) in metas.items()}

    def depth(path, n: int = 0) -> int:
        parent = path_of.get(metas.get(path, (None, None))[1])
        return depth(parent, n + 1) if parent and n < 8 else n

    Codex.forks, Codex.history = {p: f for p, (_, f) in metas.items() if f}, {}
    for reader, path in sorted(logs, key=lambda log: depth(log[1])):  # parents before forks
        try:
            out.append(cache.session(reader, path, seen) if cache else reader(path, seen))
        except FileNotFoundError:  # deleted while the report runs
            continue
    if cache:
        cache.prune()
    claude = [s for s in out if isinstance(s, Claude)]
    prices = fitted([s for s in claude if s.totals])
    own_totals(claude)
    for s in claude:
        s.share_cost(prices)
    inherit_threads([s for s in out if isinstance(s, Codex)])
    return out


def codex_threads(paths: list) -> dict:
    """Each Codex thread file -> (its thread id, the thread it was forked from)."""
    out = {}
    for path in paths:
        try:
            with path.open(errors="replace") as fh:
                meta = json.loads(fh.readline()).get("payload") or {}
            out[path] = (meta.get("id"), meta.get("forked_from_id"))
        except (OSError, ValueError, AttributeError):
            continue
    return out


def fitted(sessions: list) -> dict:
    """Each model's per-kind prices, fitted to Claude Code's own cost records: each session's
    totals, and what was added between two of them."""
    records = defaultdict(list)
    for s in sessions:
        for model, record in [*s.totals.items(), *s.steps]:
            records[model].append(record)
    return {m: p for m, p in ((m, fit_prices(r)) for m, r in records.items()) if p}


def inherit_threads(sessions: list) -> None:
    """A Codex child thread keeps the tags its parent had in force when it started, but task,
    and belongs to the request the parent was on; through grandparents too."""
    by_thread = {s.thread: s for s in sessions if s.thread}

    def at(s, when: str, depth: int = 0) -> tuple:
        own = next(((t, sp) for w, t, sp in reversed(s.timeline) if w <= when), ({}, None))
        parent = by_thread.get(s.parent)
        if not parent or depth > 8:
            return own
        tags, span = at(parent, s.began, depth + 1)
        if s.who is None and s.first_ask and when >= s.first_ask:
            tags = {}  # a forked conversation: its owner has asked since
        mine = own[1] if own[1] and (own[1].asked or own[1].pull) else span
        return {**kept(tags), **own[0]}, mine

    for s in sessions:
        parent = by_thread.get(s.parent)
        if not parent:
            continue
        tags, span = at(parent, s.began)
        for c in s.calls:
            for k, v in kept(tags).items() if s.who or not c.lane[1] else ():
                c.tags.setdefault(k, v)  # in a forked conversation, until its owner asks
            if span and not (c.span.asked or c.span.pull):
                c.span.asked, c.span.pull = span.asked, span.pull


def kept(tags: dict) -> dict:
    return {k: v for k, v in tags.items() if k != "task"}


def own_totals(sessions: list) -> None:
    """Claude Code keeps one running total per process, and one process can hold several
    sessions in turn (`/clear`): a session's own cost is what it added to the one before.

    A session whose recorded output is all in its own transcript holds no one else's: runs
    that only share a start time (several `claude -p` at once) are not one running total."""
    runs = defaultdict(list)
    for s in sessions:
        if s.totals and s.process is not None:
            runs[s.process].append(s)
    zero = (0.0, (0.0,) * len(KINDS))
    for run in runs.values():
        before: dict = {}
        for s in sorted(run, key=lambda s: s.final):
            recorded = sum(k[1] for _, k in s.totals.values())
            own = sum(c.tokens[1] for c in s.calls if c.tokens)
            now, before = s.totals, before if recorded > own * 1.01 + 1 else {}
            s.totals = {
                m: (
                    d - before.get(m, zero)[0],
                    tuple(a - b for a, b in zip(k, before.get(m, zero)[1])),
                )
                for m, (d, k) in now.items()
            }
            before = now


def rows(sessions: list[Session], since: str) -> list[dict]:
    out = []
    for s in sessions:
        base = {
            "host": s.host,
            "project": s.project,
            "path": s.path,
            "session": f"{s.name[:48]} ({s.short})" if s.name else s.short,
            "sid": s.sid or s.path.stem,
            "cwd": s.cwd,
            "branch": s.branch,
        }
        for c in s.calls:
            if not c.cost:
                continue
            ticket, evidence = resolve(c, s.cwd)
            own = {"task": c.task, "source": c.source, "ticket": ticket, "spec": spec_of(ticket)}
            host = {"agent": c.agent, "skill": c.skill, "model": c.model}
            out.append(
                {
                    **base,
                    **own,
                    **host,
                    "evidence": evidence,
                    "tags": c.tags,
                    "cost": c.cost,
                    "when": c.when,
                }
            )
        blank = dict.fromkeys(
            ("task", "source", "ticket", "spec", "evidence", "agent", "skill", "model"),
            NOT_ITEMISED,
        )
        out += [{**base, **blank, "tags": {}, "cost": v, "when": when, "remainder": True} for when, v in s.extra]
    return [{**r, "month": r["when"][:7]} for r in out if r["when"][:10] >= since]


# spend-record v1 (gauge `schemas/spend-record-v1.schema.json`); v3/README.md lists the differences
UNITS = {"claude": "usd", "copilot": "credits", "codex": "tokens"}
ACTIVITY = {"research": "research", "architecture": "architecture", "decide": "architecture", "spec": "spec",
            "implement": "implement", "build": "implement", "debug": "fix", "fix": "fix", "review": "review",
            "coordinate": "dispatch", "dispatch": "dispatch", "shape": "shape", "evaluate": "evaluate"}
ACTIVITY_SOURCE = {"tag": "tag", "agent": "subagent", "skill": "skill", "guess": "guess"}
ITEM_SOURCE = {"tag": "tag", "commit": "trailer", "spec or bug file": "file", "request": "request",
               "pull request": "request", "subagent description": "request"}
PROJECT = re.compile(r"[^/\s]+/[^/\s]+")


def record(r: dict) -> dict:
    """One report row as a spend record: null, never a placeholder, for what is not known."""
    def known(v):
        return None if v in (None, "", NONE, NOT_ITEMISED, "?", "main session") else v

    ticket, rest = known(r["ticket"]), r.get("remainder")
    m = ITEM.fullmatch(ticket or "")
    jig_project, spec, part = m.groups() if m else (None, None, None)
    slice_ = f"{spec}{part[:3]}" if part else None  # the schema has no letter; `ticket` keeps it
    task = known(r["task"])
    activity = None if rest or not task else ACTIVITY.get(task.lower(), "other")
    return {
        "v": 1, "kind": "spend", "host": r["host"], "session": r["sid"], "at": r["when"], "amount": round(r["cost"], 10),
        "unit": UNITS[r["host"]], "model": known(r["model"]), "agent": known(r["agent"]),
        "skill": known(r["skill"]), "project": r["project"] if PROJECT.fullmatch(r["project"]) else None,
        "activity": activity, "activity_source": ACTIVITY_SOURCE.get(r["source"], "none") if activity else "none",
        "release": None, "spec": spec, "slice": slice_, "jig_project": jig_project,
        "item_source": ITEM_SOURCE.get(r["evidence"], "none") if spec else "none",
        "run_id": known(r["tags"].get("run")), "tags": r["tags"],
        "task": task, "ticket": ticket, "ticket_source": None if rest or not ticket else r["evidence"],
        "cwd": known(r["cwd"]), "branch": known(r["branch"]), "priced": "remainder" if rest else "call",
    }


def unpriced_lines(sessions: list[Session], since: str, project: str | None) -> list[dict]:
    """A session with calls but no cost the host recorded: listed, with no amount to sum by mistake."""
    out = []
    for s in sessions:
        at = max((c.when for c in s.calls), default="")
        if s.unpriced and at and at[:10] >= since and (not project or project.lower() in s.project.lower()):
            out.append({"v": 1, "kind": "unpriced", "host": s.host, "session": s.sid or s.path.stem, "at": at,
                        "cwd": s.cwd or None, "branch": s.branch or None,
                        "project": s.project if PROJECT.fullmatch(s.project) else None})
    return out


def value(r: dict, dim: str) -> str:
    if dim.startswith("tag."):
        return NOT_ITEMISED if r["source"] == NOT_ITEMISED else r["tags"].get(dim[4:], NONE)
    return r[dim]


def label(r: dict, dim: str, dims: list[str]) -> str:
    """Slice, bug and PR numbers repeat across projects, so name the project unless shown."""
    v = value(r, dim)
    local = (
        dim in ("ticket", "spec")
        and "project" not in dims
        and re.search(r"^\d|^(?:spec|bug|PR) ", v)
    )
    return f"{v} @ {r['project']}" if local else v


def group(data: list[dict], dims: list[str], top: int) -> list[dict]:
    cost, calls, sessions = Counter(), Counter(), defaultdict(set)
    for r in data:
        key = tuple(label(r, d, dims) for d in dims)
        cost[key] += r["cost"]
        calls[key] += 1
        sessions[key].add(r["path"])
    ranked = cost.most_common()
    if len(dims) > 1:  # keep children under their parent, biggest parent first
        parent = Counter()
        for k, v in ranked:
            parent[k[0]] += v
        ranked.sort(key=lambda kv: (-parent[kv[0][0]], kv[0][0], -kv[1]))
    out = [
        {"key": list(k), "cost": round(v, 4), "calls": calls[k], "sessions": len(sessions[k])}
        for k, v in ranked
    ]
    if top and len(out) > top:
        rest = [k for k, _ in ranked[top:]]
        out[top:] = [
            {
                "key": [f"({len(rest)} more)"],
                "cost": round(sum(cost[k] for k in rest), 4),
                "calls": sum(calls[k] for k in rest),
                "sessions": len(set().union(*(sessions[k] for k in rest))),
            }
        ]
    return out


def spread(data: list[dict], dim: str) -> dict:
    return {g["key"][0]: g["cost"] for g in group(data, [dim], 0)}


def section(host: str, data: list[dict], dims: list[str], top: int | None, unpriced: int) -> dict:
    total = sum(r["cost"] for r in data)
    days = [r["when"][:10] for r in data]
    out = {
        "host": host,
        "unit": HOSTS[host][1],
        "total": round(total, 4),
        "sessions": len({r["path"] for r in data}),
        "from": min(days),
        "to": max(days),
        "task_source": spread(data, "source"),
        "ticket_evidence": spread(data, "evidence"),
        "unpriced_sessions": unpriced,
    }
    if dims:
        return {**out, "rows": group(data, dims, top or 0)}
    return {
        **out,
        **{d: group(data, [d], top or 15) for d in ("project", "task", "ticket", "agent")},
    }


def table(title: str, data: list[dict], total: float, unit: str) -> str:
    shown = SHOWN[unit]
    lines = [title, f"  {unit:>12}  {'share':>6}  {'calls':>7}  {'sessions':>8}"]
    lines += [
        f"  {shown.format(r['cost']):>12}  {100 * r['cost'] / total:>5.1f}%  {r['calls']:>7,}"
        f"  {r['sessions']:>8,}  {' / '.join(r['key'])}"
        for r in data
    ]
    return "\n".join(lines)


def render(s: dict, dims: list[str]) -> str:
    name, unit = HOSTS[s["host"]]
    n, total = s["sessions"], s["total"] or 1
    out = [
        f"{name}: {SHOWN[unit].format(s['total'])} {unit}, {n:,} session{'s' * (n != 1)},"
        f" {s['from']} to {s['to']}"
    ]
    if s["unpriced_sessions"]:
        out.append(f"({s['unpriced_sessions']} sessions with no recorded cost are left out)")
    out.append("")
    if dims:
        out.append(table("By " + ", ".join(dims), s["rows"], total, unit))
    else:
        out += [
            table(f"By {d}", s[d], total, unit) + "\n"
            for d in ("project", "task", "ticket", "agent")
        ]
    pct = lambda d: ", ".join(f"{k} {100 * v / total:.0f}%" for k, v in d.items())  # noqa: E731
    if not dims or "task" in dims:
        out.append(
            "Task source: "
            + pct(s["task_source"])
            + ". `guess` is a rough guess: read its shares, not single calls."
        )
    if not dims or {"ticket", "spec"} & set(dims):
        out.append("Ticket evidence: " + pct(s["ticket_evidence"]))
    return "\n".join(out)


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="cost.py", description=(__doc__ or "").split("\n")[0])
    p.add_argument("--by", help=f"comma-separated, nested: {', '.join(DIMS)}, or tag.<key>")
    p.add_argument("--host", choices=sorted(HOSTS))
    p.add_argument("--project", help="only projects whose name contains this")
    p.add_argument("--ticket", help="only this ticket, slice (007-01), spec ('spec 007') or bug")
    p.add_argument("--since", default="", help="YYYY-MM-DD")
    p.add_argument("--top", type=int, help="rows per table (default 15, or all with --by)")
    out = p.add_mutually_exclusive_group()
    out.add_argument("--json", action="store_true")
    out.add_argument("--records", action="store_true", help="JSON Lines, one spend record per priced unit")
    p.add_argument("--cache", metavar="DIR", help="keep each log's parsed result in DIR, and read only changed logs again")
    a = p.parse_args(argv)
    dims = [d.strip() for d in a.by.split(",")] if a.by else []
    if any(d not in DIMS and not re.fullmatch(r"tag\.[a-z][\w-]*", d) for d in dims):
        p.error(f"--by takes {', '.join(DIMS)}, or tag.<key>")
    if a.since and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", a.since):
        p.error("--since takes YYYY-MM-DD")

    if a.cache is not None and not a.cache:
        p.error("--cache takes a folder")

    logs, homes = discover(a.host, a.since)
    if not logs:
        print(f"no session logs under {', '.join(homes)}", file=sys.stderr)
        return 1
    sessions = load(logs, Cache(Path(a.cache)) if a.cache else None)
    data = rows(sessions, a.since)
    if a.project:
        data = [r for r in data if a.project.lower() in r["project"].lower()]
    if a.ticket:
        data = [r for r in data if a.ticket.lower() in (r["ticket"].lower(), r["spec"].lower())]
    if a.records:  # nothing selected is an empty stream, not an error
        lines = [record(r) for r in data] + ([] if a.ticket else unpriced_lines(sessions, a.since, a.project))
        try:
            sys.stdout.writelines(json.dumps(x, sort_keys=True) + "\n" for x in lines)
            sys.stdout.flush()
        except BrokenPipeError:  # a reader that left (`| head`) is not an error
            sys.stdout = None
        return 0
    if not data:
        print(f"no costs found in {len(logs)} session logs for that selection", file=sys.stderr)
        return 1
    found = []
    for host in HOSTS:
        part = [r for r in data if r["host"] == host]
        if part:
            unpriced = sum(
                1
                for s in sessions
                if s.host == host and s.unpriced and any(c.when[:10] >= a.since for c in s.calls)
            )
            found.append(section(host, part, dims, a.top, unpriced))
    if a.json:
        print(json.dumps({"hosts": found}, indent=2))
    else:
        print("\n\n".join(render(s, dims) for s in found))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
