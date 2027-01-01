"""The hook before a shell command. It refuses a commit or a push that would add a secret, and nothing else (ADR-0014). What a secret is, down to `hits`,
is a part of servo's `check/servo_check/leaks.py`. The names and digests stay as they are there: one exception has to hold in both tools."""
from __future__ import annotations

import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

KEY = re.compile(r"-----BEGIN (?:[A-Z0-9]{1,20} ){0,3}PRIVATE KEY(?: BLOCK)?-----")
# What makes that a key, and not code that looks for one: nothing else on its line, or the content. CONTENT is for one whose first line was there before.
FOLLOWS = re.compile(r"(?:\\+[nr]|[^\w\\])*(?:(?=[A-Za-z]{0,63}[0-9+/])[A-Za-z0-9+/=]{16,}|(?:Proc-Type|DEK-Info|Version|Comment):)")
CONTENT = re.compile(r"MII[\w+/]{3}IBA[AD][\w+/]{20}|MHcCAQEE[\w+/]{20}|MIG[HT]AgEA[\w+/]{20}|MC4CAQAwBQ[\w+/]{20}|b3BlbnNzaC1r" "ZXktdjE"
                     r"|MI[\w+/]{6}BgkqhkiG9w0BBQ|MI[\w+/]{5}GCSqGSIb3DQEF")
KEY_LINE = re.compile(r"""['"`]?[A-Za-z0-9+/=]{16,}(?:\\n)?['"`]?[ +,;]*""")
FORMATS = re.compile(  # lengths have an upper end, so that no line can make this slow
    r"(?:gh[opusr]_|github_pat_)\w{30,}|glpat-[\w-]{20,}|xox[a-z]-[\w-]{20,}|xapp-[0-9]-[\w-]{40,}|AIza[\w-]{35}|ya29\.[\w-]{20,}|shpat_[0-9a-fA-F]{32}"
    r"|dop_v1_[0-9a-f]{64}|pypi-[\w-]{50,}|GOCSPX-[\w-]{28}|hooks\.slack\.com/services/T\w+/B\w+/\w{20,}|(?<![A-Za-z])(?:hf_[A-Za-z0-9]{30,}|npm_[A-Za-z0-9]{36}"
    r"|[rs]k_(?:live|test)_[A-Za-z0-9]{20,}|sk-(?:or-v1-)?[0-9a-f]{32,}|sk-(?=[\w-]{0,99}[0-9])(?=[\w-]{0,99}[a-z])(?=[\w-]{0,99}[A-Z])[\w-]{20,}"
    r"|whsec_(?=[\w+/]{0,99}[0-9])[\w+/=]{24,}|SG\.[\w-]{22}\.[\w-]{43}|dckr_pat_[\w-]{27}|hvs\.(?=[\w-]{0,99}[0-9])[\w-]{24,}|lin_api_[A-Za-z0-9]{40}"
    r"|sbp_[0-9a-f]{40}|AGE-SECRET-KEY-1[0-9A-Z]{58})|(?<!\w)SK[0-9a-fA-F]{32}(?!\w)|(?:AKIA|ASIA)[0-9A-Z]{16}")
ASSIGNED = re.compile(r"(?:export\s+)?([\w.-]+)\s*(?:=|:\s)\s*(\S.*)")
SECRET = re.compile(r"secret|token|password|passwd|(?:api|access|private)[_-]?key", re.I)
PREFIXED = re.compile(r"(?:sk[-_]|pk_|rk_|gh[opusr]_|github_pat_|xox[a-z]-|xapp-|glpat-|AIza|ya29\.|eyJ|hf_|shpat_|npm_|dop_v1_)(?=\S*[0-9])[\w-]{16,}(?:\.[\w-]+)*")
MIXED = re.compile(r"(?!0[xX])(?=.*[A-Za-z])(?=.*[0-9])(?:[A-Za-z0-9]{20,}|(?=.*[a-z])(?=.*[A-Z])[A-Za-z0-9+/]{40})")  # 40 with / or +: a secret key of AWS
PART = r"(?:[a-z]*|[A-Z]{1,5}(?=[0-9]))(?:[A-Z]{1,5}[a-z]{2,}|V?[0-9]{1,4}(?![0-9]))*"
NAMES = re.compile(f"{PART}(?:[/+]{PART})*")  # OAuth2TokenProvider, src/auth/v2
PLACEHOLDER = re.compile(r"[<$]|.*>$|[x*]{3,}$|.*(?:example|placeholder|change-?me|your|dummy|replace|todo|fixme|redacted|xxxx|sample|test-|fake)", re.I | re.S)


def is_assigned(line: str) -> bool:
    found = ASSIGNED.fullmatch(line) if len(line) < 2000 else None
    value = re.sub(r"""^(['"])(.*)\1$""", r"\2", re.split(r"\s#", found[2], maxsplit=1)[0].strip()).strip() if found else ""
    return bool(found and SECRET.search(found[1]) and not PLACEHOLDER.match(value)) and bool(PREFIXED.fullmatch(value) or MIXED.fullmatch(value) and not NAMES.fullmatch(value))


def hits(path: str, lines: dict[int, str]):
    """(line number, rule, the text that an exception has the digest of) for the added lines of a file, by number."""
    end, texts = -1, [text.strip() for text in lines.values()]
    for i, (number, text) in enumerate(zip(lines, texts)):
        if i <= end:
            continue
        heads, below = [m.end() for m in KEY.finditer(text)], "\n".join(texts[i:i + 6])
        if CONTENT.search(text) or any(at == len(text) or FOLLOWS.match(below, at) for at in heads):
            end = next((j for j in range(i, min(i + 200, len(texts))) if "-----END " in texts[j]), i)
            while "-----END " not in texts[end] and end + 1 < len(texts) and KEY_LINE.fullmatch(texts[end + 1]):
                end += 1
            yield number, "PEM private key block", "\n".join(texts[i:end + 1])
        elif not path.lower().endswith((".example", ".sample", ".template", ".dist")) and is_assigned(text):
            yield number, "secret-named assignment", text
        else:
            yield from ((number, "AWS access key id" if x[0][:4] in ("AKIA", "ASIA") else "token in a known format", x[0])
                        for x in FORMATS.finditer(text) if not PLACEHOLDER.match(x[0]))

HEREDOC = re.compile(r"(?<!<)<<-?[ \t]*(['\"\\]?)(\w+)['\"]?([^\n]*)\n(?:.*?\n)??[ \t]*\2(?=[ \t]*(?:\n|\Z|\)))", re.S)
SHELL = r"\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`"  # what only a shell can fill in
WORD = rf"""(?:\$'(?:[^'\\]|\\.)*'|'[^']*'|"(?:[^"\\$`]|\\.|{SHELL}|\$(?!\())*"|{SHELL}|\\.|\$|[^\s'"\\$`<>|&;()])+"""
TOKEN = re.compile(rf"[ \t]+|(?<![^\s;&|()])#[^\n]*|(?:\d+|&)?(?:>[>|&]?|<{{1,3}}&?)[ \t]*(?:{WORD})?|(?P<word>{WORD})|(?P<end>&&|\|[|&]?|;+|&|[\n()])", re.S)
BEFORE = re.compile(r"\w+=|(?:[{!]|-.*|[\d.]+[smhd]?|then|do|else|if|while|time|command|env|sudo|timeout|nohup|exec|nice)\Z")  # what can stand before a command
VALUE = re.compile(r"-[^mFCct\W]*[mFCct]|--(?:namespace|message|file|author|date|template|trailer|fixup|squash|cleanup|re(?:use|edit)-message"
                   r"|push-option|repo|receive-pack|exec)")  # options that have a word of their own as value
SEEN = ("init", "switch", "checkout", "merge", "cherry-pick", "add", "commit", "push")
LAST = ["rev-list", "-1", "--ignore-missing"]
DIFF = ["-p", "-U0", "--text", "--no-renames", "--no-color", "--no-ext-diff", "--no-textconv", "--src-prefix=", "--dst-prefix="]


def git_commands(text: str, here: str):
    """(folder, words after `git`) for each. A NUL stands for what only a shell can fill in."""
    while text != (text := HEREDOC.sub(r"\3", text)):
        pass
    words, outside = [], []
    for m in TOKEN.finditer(text.replace("\\\n", "") + "\n"):
        if m["word"]:
            word = re.sub(rf"\$?'((?<=\$')(?:[^'\\]|\\.)*|[^']*)'|({SHELL}|\$\w*)|\\(.)|\"", lambda x: "\0" if x[2] else x[1] or x[3] or "", m["word"], flags=re.S)
            words += [] if not words and BEFORE.match(word) else [os.path.expanduser(word)]
        elif m["end"]:
            if words[:1] == ["cd"]:
                here = os.path.join(here, next((x for x in words[1:] if x[:1] != "-"), "\0"))
            elif words and os.path.basename(words[0]) == "git":
                folder, words = here, words[1:]
                while words and words[0][:1] == "-":
                    folder = os.path.join(folder, "\0" if words[0].startswith(("--git-dir", "--work-tree")) else "".join(words[1:2]) if words[0] == "-C" else "")
                    words = words[2 if VALUE.fullmatch(words[0]) else 1:]
                yield from [(folder, words)] if words and words[0] in SEEN else []
            outside += [here] * (m["end"] == "(")
            here, words = outside.pop() if m["end"] == ")" and outside else here, []


def git(folder: str | Path, *args: str, given: str = "", **env: str) -> str:
    env = {**os.environ, "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1", **env}
    config = "-c core.quotePath=false -c core.splitIndex=false -c core.hooksPath=/dev/null".split()
    done = subprocess.run(["git", *config, *args], cwd=folder, input=given.encode(), capture_output=True, env=env)
    if done.returncode:
        raise OSError(done.stderr.decode("utf-8", "replace").split("\n")[0] or f"git ended with {done.returncode}")
    return done.stdout.replace(b"\0", b"").decode("utf-8", "replace").rstrip("\n")


def added(diffs: str):
    """(file, its added lines by number) for each commit. It is there once for each parent, and in a merge a line is added when no parent has it."""
    commits, number, path = {}, 0, ""
    for line in diffs.split("\n"):
        if line.startswith("commit "):
            commits.setdefault(line, []).append(now := {})
        elif line.startswith("diff --git "):
            number = 0
        elif line.startswith("@@ "):
            number = int(line.split("+")[1].split()[0].split(",")[0])
        elif line.startswith("+") and number:
            now.setdefault(path, {})[number] = line[1:]
            number += 1
        elif line.startswith("+++ "):
            path = line[4:].rstrip("\t")
    for first, *others in commits.values():
        for path, lines in first.items():
            yield path, {n: text for n, text in lines.items() if all(n in other.get(path, ()) for other in others)}


def secrets(folder: str, name: str, args: list[str], tmp: str, notes: list[str], at: dict) -> list[tuple]:
    """(file, line, rule, digest) for what a commit or a push would add. What `git add` does is done to a copy of the index, in `tmp`."""
    if "\0" in folder:
        raise OSError("only the shell knows in which folder this is")
    if name == "init" and not any((x / ".git").exists() for x in (Path(folder), *Path(folder).parents)):  # a new project is made in `tmp`
        os.environ.update(GIT_DIR=f"{tmp}/new", GIT_WORK_TREE=folder)
        git(folder, "init", "-q")
    said = git(folder, "rev-parse", "--show-toplevel", *"--git-path index --git-path objects --git-path MERGE_HEAD --git-path shallow".split())
    top, index, objects, merge, cut = (Path(folder, x) for x in said.split("\n"))
    flags, names, rest = set(), [], iter(args)
    for x in rest:
        names += [*rest] if x == "--" else [x] if x[:1] != "-" or x == "-" else []
        flags |= {x} if x[:2] == "--" else {*re.split("[mFCct]", x)[0]} if x[:1] == "-" else set()
        if VALUE.fullmatch(x) or x == "-o" and name == "push":
            next(rest, None)
    if "--dry-run" in flags or name == "push" and {"d", "--delete", "n"} & flags:
        return []
    here = at.setdefault(top, [git(top, *LAST, "HEAD", "--") or "HEAD"])  # what it is switched to, and what it merges
    if name not in ("add", "commit", "push"):
        new = [y for x in names if "--" not in args and (y := "\0" if "\0" in x else git(top, *LAST, "@{-1}" if x == "-" else x, "--"))]
        at[top] = here + new if name in ("merge", "cherry-pick") else new[-1:] or here
        return []
    refs = ([x.lstrip("+").split(":")[0] for x in names[1:]] or ["HEAD"] * ("--tags" not in flags)) if name == "push" else []
    tips = ["" if x in ("HEAD", "@") or "\0" in x else git(top, *LAST, x, "--") for x in refs if x]
    heads = [x for tip in tips for x in (here if tip in ("", here[0]) else [tip])]  # "": the same command makes the branch, or only the shell knows it
    notes += ["only the shell knows some of the names in it"] * any("\0" in x for x in names + heads)
    names, heads = ([x for x in some if "\0" not in x] for some in (names, heads))
    own, changed = Path(tmp, hashlib.sha256(str(top).encode()).hexdigest()), []
    env = {"GIT_INDEX_FILE": f"{own}/index", "GIT_OBJECT_DIRECTORY": str(own), "GIT_ALTERNATE_OBJECT_DIRECTORIES": str(objects)}
    if name == "add" or name == "commit" and ({"a", "--all"} & flags or names):
        if not own.exists() and not own.mkdir() and index.exists():
            (own / "index").write_bytes(index.read_bytes())
        git(folder, "add", *([x for x in args if "\0" not in x] if name == "add" else ["-u", "--", *(names or [":/"])]), **env)
    if name == "commit":
        bases = [git(top, *LAST, "HEAD", "--") or git(top, "hash-object", "-t", "tree", "--stdin"), *(merge.read_text().split() if merge.exists() else [])]
        about, only = env if own.exists() else {}, [] if {"i", "--include"} & flags else names
        changed = added("\n".join("commit \n" + git(folder, "diff-index", "--cached", *DIFF, base, "--", *only, **about) for base in bases))
    elif name == "push":
        heads = ["--branches"] if {"--all", "--branches", "--mirror"} & flags or "*" in "".join(refs) else heads
        logged = git(top, "rev-list", "--ignore-missing", "--parents", "--format=%w(0,1,1)%B", *heads, "--not", "--remotes", "--") if heads else ""
        _, *found = re.split(r"^commit (.*)\n", logged, flags=re.M)
        if cut.exists() and {x[:40] for x in found[::2]} & {*cut.read_text().split()}:
            raise OSError("the history here is cut off")
        pairs = "".join(f"{sha} {parent}\n" for sha, *parents in map(str.split, found[::2]) for parent in parents or [""])
        changed = [*added(git(top, "diff-tree", "--stdin", "--always", "--root", *DIFF, "--format=commit %H", given=pairs)),
                   *(("commit message", dict(enumerate(text.split("\n"), 1))) for text in found[1::2])]
    listed = [[x.strip() for x in line.split(" | ", 3)] for f in [top / ".jig/secret-allow"] if f.is_file()
              for line in f.read_text("utf-8-sig", "replace").splitlines()]
    allowed = {tuple(x[:3]) for x in listed if len(x) == 4 and x[3] and x[0][:1] != "#"}
    places = [(path, number, rule, hashlib.sha256(text.encode("utf-8", "replace")).hexdigest())
              for path, lines in changed for number, rule, text in hits(path, lines)]
    return [x for x in places if (x[0], *x[2:]) not in allowed]


def main() -> None:
    copilot, found, notes, at = sys.argv[1:] == ["copilot"], [], [], {}  # said by copilot-hooks.json
    try:
        data = json.load(sys.stdin)
        shell = str(data.get("toolName" if copilot else "tool_name")).lower() == "bash"  # Copilot asks about each tool, and a patch is no JSON
        given = (data.get("toolArgs" if copilot else "tool_input") if shell else None) or {}
        command = str((json.loads(given) if isinstance(given, str) else given).get("command"))
        if re.search(r"\b(?:commit|push)\b", command.partition("git")[2]):
            signal.signal(signal.SIGALRM, signal.default_int_handler)
            signal.alarm(5)
            with tempfile.TemporaryDirectory(prefix="jig-") as tmp:
                for folder, (name, *args) in git_commands(command, data.get("cwd") or os.getcwd()):
                    try:
                        found += secrets(folder, name, args, tmp, notes, at)
                    except OSError as e:
                        notes += [str(e)] * ("not a git repository (or any" not in str(e))
    except (Exception, KeyboardInterrupt) as e:  # whatever it is, the command runs and the agent is told
        notes.append("it took more than 5 seconds" if isinstance(e, KeyboardInterrupt) else f"{type(e).__name__}: {e}")
    said = {"additionalContext": f"jig secret scan: not scanned for secrets, or not all of it: {FORMATS.sub('…', '; '.join(dict.fromkeys(notes)))}"} if notes else {}
    if found:
        said = {"permissionDecision": "deny", "permissionDecisionReason": "\n".join([
            f"jig secret scan: this command was not run, as it would commit or push a secret. Places: {len(found)}, here are at most 10.",
            *(f"- {path}:{number}, {rule}" for path, number, rule, _ in found[:10]),
            "Repair it first, and then commit in a command of its own. If a commit has it already, take it out of that one: a later commit isn't enough.",
            "If it is no secret, a person can allow it: this line goes into .jig/secret-allow at the project's root, with a reason in place of `why`.",
            *dict.fromkeys(f"{path} | {rule} | {digest} | why" for path, _, rule, digest in found[:10])])}
    print(json.dumps(said if copilot else {"hookSpecificOutput": {"hookEventName": "PreToolUse", **said}}) if said else "", end="")


main()
