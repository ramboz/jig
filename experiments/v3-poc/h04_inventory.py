"""H04 H8, H9a and H10a: the zero-model listing runner (T3).

Offline. It lists a run's skills and instructions with two read-only subcommands of the pinned CLI, under a deny-default sandbox profile
that has no network permit, with an environment that holds no credential and no proxy. It never starts a session, takes no prompt, no
model, no credential, no network setting and no kind, and it is not the launch wrapper: it receives plain data about one arm's run
directory (a plan of eleven closed keys) and builds its own argv and environment. Nothing here is a model result.

The structural tests are its gate. `structural_blockers` refuses a plan that is malformed, whose profile is not deny-default, imports
another profile or still holds a network permit, whose CLI is not the pinned binary, whose argv is not the two listing commands, or
whose environment is not the closed credential-free set. `network_proof` then shows the denial at the operating-system level with two
controls (the same connect succeeds unsandboxed, and succeeds under the listing profile plus one permit for the probe's own listener),
and refuses when it cannot. Only then does a listing start. A refusal is a `not-run` record that names its blocker, never a guess.

This module is a library with no entry point. `run_h04_offline.py --cli-inventory` is the one command that calls it."""
from __future__ import annotations

import json
import os
import re
import socket
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

SANDBOX_EXEC = "/usr/bin/sandbox-exec"  # the same path as isolation.SANDBOX_EXEC, which a test pins
PLAN_KEYS = frozenset({"arm", "cli", "cli_sha256", "base", "home", "copilot_home", "tmpdir", "cwd", "plugin_dir", "skill_disable", "profile"})
BLOCKERS = ("plan-malformed", "profile-unparsable", "profile-not-deny-default", "profile-import", "profile-network-permit", "cli-identity",
            "argv-not-listing-only", "env-not-credential-free", "network-proof-unavailable", "network-reachable")
PROBLEMS = ("settings-conflict", "did-not-start", "timeout", "skill-list-exit", "skill-list-unparsable", "instruction-list-exit",
            "instruction-list-unparsable", "cwd-modified")
STATUSES = ("listed", "failed", "not-run")
ENV_KEYS = frozenset({"PATH", "LANG", "HOME", "COPILOT_HOME", "TMPDIR", "COPILOT_AUTO_UPDATE", "COPILOT_PLUGIN_DIR_ONLY",
                      "COPILOT_SYSTEM_PROXY"})
_CONSTANT_ENV = {"PATH": "/usr/bin:/bin", "LANG": "C", "COPILOT_AUTO_UPDATE": "false", "COPILOT_PLUGIN_DIR_ONLY": "true",
                 "COPILOT_SYSTEM_PROXY": "false"}
_PLAN_DIRS = ("base", "home", "copilot_home", "tmpdir", "cwd", "plugin_dir")
_SKILL_DISABLE_NAME = re.compile(r"^[a-z0-9][a-z0-9_.-]*$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,99}$")
_SOURCE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,49}$")
_SAFE_TEXT = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ._:@+/-]{0,119}$")
_TOKEN = re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|[Bb]earer\s+\S+")
_PROBE_TIMEOUT = 20


# ---------------------------------------------------------------------------- reading the profile
class _Atom(str):
    """A bare word of the profile."""


class _Lit(str):
    """The body of a string or regex literal."""


def _string_end(text: str, quote: int) -> int:
    """The index just after the string literal whose opening quote is at `quote`."""
    i, n = quote + 1, len(text)
    while i < n:
        if text[i] == "\\":
            i += 2
        elif text[i] == '"':
            return i + 1
        else:
            i += 1
    raise ValueError("a string is not closed")


def _parse(text: str) -> list[tuple[int, int, list]]:
    """The top-level forms of a profile as (start, end, node), node being nested lists of words and literals. Comments are skipped,
    strings and `#"regex"` literals are read whole, and nothing else may stand outside a form. Unbalanced input raises ValueError."""
    forms, stack, start, i, n = [], [], 0, 0, len(text)
    while i < n:
        c = text[i]
        if c in " \t\r\n":
            i += 1
        elif c == ";":
            end = text.find("\n", i)
            i = n if end < 0 else end + 1
        elif c == "(":
            if not stack:
                start = i
            stack.append([])
            i += 1
        elif c == ")":
            if not stack:
                raise ValueError("a close parenthesis has no open one")
            node = stack.pop()
            i += 1
            if stack:
                stack[-1].append(node)
            else:
                forms.append((start, i, node))
        elif c == '"' or (c == "#" and text[i + 1:i + 2] == '"'):
            quote = i + (c == "#")
            end = _string_end(text, quote)
            if not stack:
                raise ValueError("text stands outside a form")
            stack[-1].append(_Lit(text[quote + 1:end - 1]))
            i = end
        else:
            end = i
            while end < n and text[end] not in " \t\r\n();\"":
                end += 1
            if not stack:
                raise ValueError("text stands outside a form")
            stack[-1].append(_Atom(text[i:end]))
            i = end
    if stack:
        raise ValueError("an open parenthesis is not closed")
    return forms


def _lists(forms):
    """Every list node of the forms, at any depth (no recursion, so a deeply nested profile cannot raise)."""
    stack = [node for _, _, node in forms]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(x for x in node if isinstance(x, list))


def _atoms(node):
    stack = [node]
    while stack:
        for x in stack.pop():
            if isinstance(x, list):
                stack.append(x)
            elif isinstance(x, _Atom):
                yield x


def _head(node):
    return node[0] if node and isinstance(node[0], _Atom) else None


def _network_atom(word: str) -> bool:
    return word.startswith("network") or word == "system-socket"


def _grants_network(node) -> bool:
    return _head(node) == "allow" and any(_network_atom(a) for a in _atoms(node))


def strip_network(profile: str) -> str:
    """The profile without any top-level `allow` form that names a network operation or `system-socket`. The profile is read as forms, so
    words in comments, strings and regexes never remove or keep anything. A form on a line of its own goes with its line. The profile
    is returned unchanged when it has no such form. Unbalanced input raises ValueError."""
    cuts = []
    for start, end, node in _parse(profile):
        if _grants_network(node):
            a, b = start, end
            line_a = profile.rfind("\n", 0, start) + 1
            line_b = profile.find("\n", end)
            line_b = len(profile) if line_b < 0 else line_b + 1
            if not profile[line_a:start].strip() and not profile[end:line_b].strip():
                a, b = line_a, line_b
            cuts.append((a, b))
    out, at = [], 0
    for a, b in cuts:
        out.append(profile[at:a])
        at = b
    out.append(profile[at:])
    return "".join(out)


# ---------------------------------------------------------------------------- the listing, as data
def listing_commands(plan) -> list[list[str]]:
    """The two commands, and only these: the skill listing for the run's plugin directory and the instruction listing."""
    cli = plan["cli"]
    return [[cli, "--plugin-dir", plan["plugin_dir"], "skill", "list", "--json"], [cli, "instruction", "list", "--json"]]


def listing_env(plan) -> dict:
    """The closed environment. The host environment is never read: no token, no proxy variable, no certificate variable."""
    return {**_CONSTANT_ENV, "HOME": plan["home"], "COPILOT_HOME": plan["copilot_home"], "TMPDIR": plan["tmpdir"]}


def _listing_only(commands, plan) -> bool:
    """True only for exactly the two read-only listings of this plan, in order. A prompt, model, mode, permission, directory, log,
    secret or credential flag, a login, update, mcp, skill disable or enable or plugin install, a shell string and a third command all
    differ from them."""
    cli = plan["cli"]
    return commands == [[cli, "--plugin-dir", plan["plugin_dir"], "skill", "list", "--json"], [cli, "instruction", "list", "--json"]]


def _credential_free(env, plan) -> bool:
    if not isinstance(env, dict) or set(env) != ENV_KEYS or not all(isinstance(v, str) for v in env.values()):
        return False
    if any(env[k] != v for k, v in _CONSTANT_ENV.items()):
        return False
    if (env["HOME"], env["COPILOT_HOME"], env["TMPDIR"]) != (plan["home"], plan["copilot_home"], plan["tmpdir"]):
        return False
    return not any(_TOKEN.search(v) for v in env.values())


# ---------------------------------------------------------------------------- the structural gate
def _directory(value) -> bool:
    return isinstance(value, str) and os.path.isabs(value) and os.path.isdir(value)


def _well_formed(plan) -> bool:
    if not isinstance(plan, dict) or set(plan) != PLAN_KEYS or plan["arm"] not in ("A", "B"):
        return False
    if not (isinstance(plan["cli_sha256"], str) and _SHA256.match(plan["cli_sha256"])):
        return False
    if not (isinstance(plan["cli"], str) and os.path.isabs(plan["cli"]) and isinstance(plan["profile"], str) and plan["profile"].strip()):
        return False
    names = plan["skill_disable"]
    if not (isinstance(names, list) and all(isinstance(n, str) and _SKILL_DISABLE_NAME.match(n) for n in names)):
        return False
    return all(_directory(plan[k]) for k in _PLAN_DIRS)


def _profile_blockers(profile: str) -> set[str]:
    try:
        forms = _parse(profile)
    except ValueError:
        return {"profile-unparsable"}
    found = set()
    if not any(len(node) >= 2 and node[0] == "deny" and node[1] == "default" and all(isinstance(x, _Atom) for x in node[:2])
               for _, _, node in forms):
        found.add("profile-not-deny-default")
    for node in _lists(forms):
        head = _head(node)
        if head == "allow" and any(isinstance(x, _Atom) and x == "default" for x in node[1:]):
            found.add("profile-not-deny-default")
        if head == "import":
            found.add("profile-import")
        if _grants_network(node):
            found.add("profile-network-permit")
    return found


def _is_the_pinned_cli(plan) -> bool:
    cli = Path(plan["cli"])
    try:
        return cli.is_file() and common.sha256_file(cli) == plan["cli_sha256"]
    except OSError:
        return False


def structural_blockers(plan) -> list[str]:
    """Why this plan may not run, in the closed order, each code once. Empty means the structural gate passes. It spawns nothing and
    writes nothing (it reads the CLI file to hash it). A malformed plan is refused alone, since nothing else can be judged."""
    if not _well_formed(plan):
        return ["plan-malformed"]
    found = _profile_blockers(plan["profile"])
    if not _is_the_pinned_cli(plan):
        found.add("cli-identity")
    try:
        if not _listing_only(listing_commands(plan), plan):
            found.add("argv-not-listing-only")
    except Exception:  # noqa: BLE001 - a builder that cannot answer is not a listing builder
        found.add("argv-not-listing-only")
    try:
        if not _credential_free(listing_env(plan), plan):
            found.add("env-not-credential-free")
    except Exception:  # noqa: BLE001
        found.add("env-not-credential-free")
    return [code for code in BLOCKERS if code in found]


# ---------------------------------------------------------------------------- the operating-system proof
def _write_profile(plan) -> Path:
    path = Path(plan["base"]) / "inventory.sb"
    if not path.is_file() or path.read_text() != plan["profile"]:
        path.write_text(plan["profile"])
    return path


def network_proof(plan) -> list[str]:
    """Empty when the listing profile denies a loopback connect that two controls show to be possible, else one blocker. The probe is
    a shell that opens a TCP connection to an in-process listener on 127.0.0.1. Unsandboxed it must succeed, under the listing profile
    plus one permit for that listener it must succeed (so a denial is the missing network permit and not a missing exec or read), and
    under the listing profile itself it must fail. A probe that cannot be judged is `network-proof-unavailable`, never a pass."""
    if not os.path.exists(SANDBOX_EXEC):
        return ["network-proof-unavailable"]
    env, cwd = listing_env(plan), plan["cwd"]
    profile = _write_profile(plan)
    probe_profile = Path(plan["base"]) / "inventory-probe.sb"
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        try:
            server.bind(("127.0.0.1", 0))
            server.listen(8)
        except OSError:
            return ["network-proof-unavailable"]
        port = server.getsockname()[1]
        connect = ["/bin/bash", "-c", f"exec 3<>/dev/tcp/127.0.0.1/{port}"]
        free = common.run(connect, timeout=_PROBE_TIMEOUT, env=env, cwd=cwd)
        permit = f'(allow network-outbound (remote ip "localhost:{port}"))\n'
        probe_profile.write_text(plan["profile"] + ("" if plan["profile"].endswith("\n") else "\n") + permit)
        try:
            permitted = common.run([SANDBOX_EXEC, "-f", str(probe_profile), *connect], timeout=_PROBE_TIMEOUT, env=env, cwd=cwd)
        finally:
            probe_profile.unlink(missing_ok=True)
        denied = common.run([SANDBOX_EXEC, "-f", str(profile), *connect], timeout=_PROBE_TIMEOUT, env=env, cwd=cwd)
    if free["exit"] != 0 or permitted["exit"] != 0 or denied["exit"] is None:
        return ["network-proof-unavailable"]
    return ["network-reachable"] if denied["exit"] == 0 else []


# ---------------------------------------------------------------------------- the listing
def _record(status, *, blockers=(), problems=(), proof, skills=None, instructions=None) -> dict:
    return {"status": status, "blockers": list(blockers), "problems": list(problems), "proof": dict(proof), "skills": skills,
            "instructions": instructions}


def _json_list(text: str):
    try:
        rows = json.loads(text)
    except (ValueError, RecursionError):
        return None
    return rows if isinstance(rows, list) else None


def _parse_skills(text: str):
    """The rows of `skill list --json`, reduced to name, source, enabled and path, or None when the output is not that shape. As in the
    H02 inventory, a row without an `enabled` flag reads as enabled."""
    rows = _json_list(text)
    out = []
    for row in rows if rows is not None else [None]:
        if not isinstance(row, dict):
            return None
        name, path, source, enabled = row.get("name"), row.get("path"), row.get("source"), row.get("enabled", True)
        if not (isinstance(name, str) and _NAME.match(name) and isinstance(path, str) and path and isinstance(enabled, bool)):
            return None
        if source is not None and not (isinstance(source, str) and _SOURCE.match(source)):
            return None
        out.append({"name": name, "source": source, "enabled": enabled, "path": path})
    return out


def _parse_instructions(text: str):
    """The rows of `instruction list --json`, or None when the output is not that shape."""
    rows = _json_list(text)
    out = []
    for row in rows if rows is not None else [None]:
        if not isinstance(row, dict):
            return None
        ident, label, source = row.get("id"), row.get("label"), row.get("sourcePath")
        location, kind, disabled = row.get("location"), row.get("type"), row.get("defaultDisabled")
        if not all(isinstance(v, str) and v for v in (ident, label, source)):
            return None
        if not all(v is None or isinstance(v, str) for v in (location, kind)) or not (disabled is None or isinstance(disabled, bool)):
            return None
        out.append({"id": ident, "label": label, "location": location, "type": kind, "sourcePath": source, "defaultDisabled": disabled})
    return out


def _problem(result: dict, on_exit: str):
    if result.get("timed_out"):
        return "timeout"
    if result.get("exit") is None:
        return "did-not-start"
    return on_exit if result["exit"] != 0 else None


def run_listing(plan, timeout: float = 60) -> dict:
    """List one arm's skills and instructions, or refuse. The order is fixed: the structural gate, the operating-system proof, the
    run home's settings file, then the two listings. The settings file is what the launch writes for the plan's disabled skills (the same
    bytes as the H02 launch for the three builtins). A different file already there is a conflict and nothing is listed. A listing may
    not change the working directory. The record has a status (`listed`, `failed` or `not-run`), the blocker or problem codes, the proof
    and the parsed rows. No raw output is kept."""
    blockers = structural_blockers(plan)
    if blockers:
        return _record("not-run", blockers=blockers, proof={"structural": False, "os": None})
    blockers = network_proof(plan)
    if blockers:
        return _record("not-run", blockers=blockers, proof={"structural": True, "os": False})
    proof = {"structural": True, "os": True}
    settings = Path(plan["copilot_home"]) / "settings.json"
    want = json.dumps({"disabledSkills": plan["skill_disable"]}, indent=2) + "\n"
    try:
        current = settings.read_text() if settings.exists() else None
    except OSError:
        current = ""
    if current is not None and current != want:
        return _record("failed", problems=["settings-conflict"], proof=proof)
    if current is None:
        settings.write_text(want)
    profile, env, cwd = _write_profile(plan), listing_env(plan), Path(plan["cwd"])
    before = common.tree_digest(cwd, skip_dirs=())
    results = [common.run([SANDBOX_EXEC, "-f", str(profile), *argv], timeout=timeout, env=env, cwd=plan["cwd"])
               for argv in listing_commands(plan)]
    problems, rows = set(), {}
    for key, result, on_exit, on_parse, parse in (("skills", results[0], "skill-list-exit", "skill-list-unparsable", _parse_skills),
                                                  ("instructions", results[1], "instruction-list-exit", "instruction-list-unparsable",
                                                   _parse_instructions)):
        problem = _problem(result, on_exit)
        parsed = parse(result["stdout"]) if problem is None else None
        if problem is None and parsed is None:
            problem = on_parse
        if problem:
            problems.add(problem)
        rows[key] = parsed
    if common.tree_digest(cwd, skip_dirs=()) != before:
        problems.add("cwd-modified")
    return _record("failed" if problems else "listed", problems=[p for p in PROBLEMS if p in problems], proof=proof,
                   skills=rows["skills"], instructions=rows["instructions"])


# ---------------------------------------------------------------------------- what is kept and what the audit gets
def _rooted_at(path: str, plan) -> str:
    real = os.path.realpath(path)
    for place, root in (("plugin", plan["plugin_dir"]), ("cwd", plan["cwd"])):
        root = os.path.realpath(root)
        if real == root or real.startswith(root + os.sep):
            return place
    return "other"


def _safe(text):
    return text if isinstance(text, str) and _SAFE_TEXT.match(text) and ".." not in text.split("/") else "<redacted>"


def _relative(path: str) -> str:
    return path if not os.path.isabs(path) and ".." not in Path(path).parts else "<outside>"


def public(record: dict, plan) -> dict:
    """The sanitized entry of one arm for a receipt: the status, the codes, the proof and the rows without any machine path. A skill
    row keeps its name, source, enabled flag and where its directory is rooted (the plugin directory, the working directory or
    elsewhere). An instruction row keeps its id, label, location, type, default flag and its source path when that is a relative path."""
    skills, instructions = record["skills"], record["instructions"]
    entry = {"arm": plan["arm"], "status": record["status"], "blockers": list(record["blockers"]), "problems": list(record["problems"]),
             "proof": dict(record["proof"]), "skills": None, "instructions": None}
    if skills is not None:
        rows = sorted(({"name": r["name"], "source": r["source"], "enabled": r["enabled"], "rooted_at": _rooted_at(r["path"], plan)}
                       for r in skills), key=lambda r: r["name"])
        entry["skills"] = {"count": len(rows), "enabled": sum(1 for r in rows if r["enabled"]),
                           "disabled": sum(1 for r in rows if not r["enabled"]), "rows": rows}
    if instructions is not None:
        entry["instructions"] = {"count": len(instructions), "rows": [
            {"id": _safe(r["id"]), "label": _safe(r["label"]), "location": r["location"], "type": r["type"],
             "source_path": _relative(r["sourcePath"]), "default_disabled": r["defaultDisabled"]} for r in instructions]}
    return entry


def host_report(record: dict, plan):
    """The host report that the audit reads, from a listing that succeeded, else None. It names each enabled skill (a plugin prefix
    dropped) at its directory and each instruction file under the working directory. It is never complete: a listing holds no
    agent, no hook configuration and no hook dispatch, so it can add a shadowing finding and can never make property 3 a PASS."""
    if record.get("status") != "listed":
        return None
    surfaces = [{"role": "skill", "name": r["name"].split(":", 1)[-1], "path": r["path"]} for r in record["skills"] if r["enabled"]]
    surfaces += [{"role": "instruction", "name": r["label"] or r["id"], "path": os.path.normpath(os.path.join(plan["cwd"], r["sourcePath"]))}
                 for r in record["instructions"]]
    return {"complete": False, "surfaces": surfaces, "hooks": [], "ran": []}
