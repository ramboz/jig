"""The hook at the start: what every session starts with. The rules, the slice of the branch, the decisions in force and the slices ready to build."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

PLUGIN = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PLUGIN))
from jig import files  # noqa: E402
from jig.version import version  # noqa: E402

LIMIT = 9000  # characters. Claude Code shows only the first 2,000 of a text over 10,000
FEW = 10
NUMBERED = re.compile(r"(?:adr[-_ ]?)?(\d+)(?=[-_ .])", re.I)  # wider than lint's: other projects write ADR-0001 or 0001_
STATUS = re.compile(r"(?:accepted|proposed|superseded|rejected|deprecated|withdrawn|draft)\b")


def title(path: Path, body: str, number: str) -> str:
    """The first `# ` heading, or a smaller one that starts with the id, without that id; else the words of the file's name."""
    own_id = re.compile(rf"(?:adr|slice)?[\s-]*0*{re.escape(number.lstrip('0'))}\s*(?:[:.—–]|-\s)\s*" if number else r"(?!)", re.I)
    for line in body.split("\n"):
        head = line.lstrip("#").strip()
        if line.startswith("# ") or (line.startswith("##") and own_id.match(head)):
            return own_id.sub("", head, count=1) if own_id.match(head) else head
    return re.sub(r"^(?:adr|slice)?[-_ ]?\d+[a-z]?[-_ ]", "", path.stem, flags=re.I).replace("-", " ").replace("_", " ")


def decision_status(fm: dict | None, body: str) -> str:
    """From the frontmatter; older files have it only in the text. "" when it can't be read."""
    word = (fm or {}).get("status")
    if word is None and not body.startswith("---"):
        m = re.search(r"^#+ *Status *\n(.*?)(?=^#|\Z)|^[ >*-]*Status\**:([^\n]*)", body, re.I | re.M | re.S)
        word = (m.group(1) or m.group(2) or "").lower() if m else ""
        if re.search(r"^[ >*_-]*superseded by", word, re.M):  # a line of its own, not a remark on one rule
            return "superseded"
    m = STATUS.match((word or "").strip("\"'*_ \n"))
    return m.group() if m else ""


def branch(top: Path) -> str | None:
    """None when git can't tell."""
    try:
        r = subprocess.run(["git", "-C", str(top), "branch", "--show-current"], capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return os.fsdecode(r.stdout).strip() if r.returncode == 0 else None


def read_decisions(top: Path, shown: list[files.Project]) -> tuple[list[str], list[str], list[str], str]:
    """The lines of the accepted ones, oldest first, the numbers of those that are proposed or can't be read, and what the files are called."""
    rows, forms = [], {}
    for p in shown:
        for f in (f for f in (top / p.folder / "decisions").glob("*.md") if f.is_file()):
            fm, body = files.split(files.read(f))
            m = NUMBERED.match(f.name)
            if m or (fm or {}).get("status"):  # not a README or a list
                number = m.group(1) if m else ""
                name = (p.prefix if len(shown) > 1 else "") + (number or f.stem)
                rows.append((not m, int(number or 0), name, decision_status(fm, body), title(f, body, number)))
                if m and rows[-1][3] == "accepted":
                    rest = f.name[m.end():]
                    example = f.name if rest == ".md" else f.name[:m.end() + 1] + "*.md"
                    form = f.name[:m.start(1)], rest[0]
                    forms[form] = max(forms.get(form, (-1, "")), (int(number), example))
    rows.sort()
    *most, last = [f"`{example}`" for _, example in sorted(forms.values())] or [""]
    return ([f"{name} {text}" for *_, name, status, text in rows if status == "accepted"],
            [name for *_, name, status, _ in rows if status == "proposed"],
            [name for *_, name, status, _ in rows if not status],
            f", named like {', '.join(most)}{' and ' if most else ''}{last}" if last else "")


def read_slices(top: Path, project: files.Project) -> list[tuple[str, str, str]]:
    """Id, status and line of each."""
    out = []
    for f in files.slice_files(top / project.folder / "specs"):
        fm, body = files.split(files.read(f))
        sid = files.slice_id(project, f) or f.name
        bare = sid[len(project.prefix):]
        out.append((sid, (fm or {}).get("status", "not readable"), f"{sid} {title(f, body, bare)} ({f.relative_to(top).as_posix()})"))
    return out


def context(cwd: str) -> str:
    here = Path(os.path.realpath(cwd))
    top = files.repo_top(here)
    if top is None:
        return ""
    found, bad = files.read_list(top)
    shown = files.in_view(found, os.path.relpath(here, top))
    if not bad and not any((top / p.folder / k).is_dir() for p in shown for k in ("specs", "decisions")):
        return ""
    slices = {p: read_slices(top, p) for p in files.projects(found)}
    ready = [line for p in shown for _, status, line in slices[p] if status == "ready"]
    unknown = files.unknown_statuses([(sid, status) for p in shown for sid, status, _ in slices[p]])
    accepted, proposed, unreadable, named = read_decisions(top, shown)
    folders = ", ".join(f"`{os.path.normpath(p.folder + '/decisions')}/`" for p in shown)

    found_version = version()
    says = f"This is jig-lean {found_version}." if found_version else "The version of jig-lean could not be read."
    run_as = f"`jig status` and `jig lint` are run as `python3 \"{PLUGIN / 'bin' / 'jig'}\"`. {says}"
    head = [files.read(PLUGIN / "RULES.md").strip(), "", run_as]
    if found is not None:
        head += ["", f"`{files.LIST}` lists the projects of this repo: {', '.join(f'`{n}` in `{f}/`' for n, f in found.items())}.",
                 "Where the rules and skills say `docs/`, use the project's folder."]
        head += [f"The list has mistakes: {'; '.join(bad)}."] if bad else []
    name = branch(top)
    if name is None:
        head += ["", "The branch could not be read, so the current slice is not known."]
    else:
        *_, before, last = ["", *name.split("/")]
        full = f"{before}/{last}" if before in (found or {}) and len(found or {}) > 1 else None
        current = [f"{line}, status: {status}" for p, rows in slices.items() for sid, status, line in rows
                   if (sid == full if full else p in shown and sid == p.prefix + last)]
        head += ["", "## Current slice", "", *current] if current else []

    def text(left_out: int, few: bool) -> str:
        some = ready[:FEW] if few else ready
        return "\n".join([
            *head, "", "## Decisions in force", "", f"The files are in {folders}{named}.",
            *([f"{left_out} older decisions are left out here: read them in {folders}."] if left_out else []),
            *(accepted[left_out:] or ([] if left_out else ["None yet."])),
            *([f"{len(proposed)} proposed, not in force: {', '.join(proposed)}"] if proposed else []),
            *([f"status not readable: {', '.join(unreadable)}"] if unreadable else []),
            "", "## Slices ready to build", "", *(some or ["None."]),
            *([f"{len(ready) - FEW} more are ready: `jig status` lists them."] if len(some) < len(ready) else []), *unknown])

    whole = text(0, False)
    for n in range(len(accepted) + 1):
        if len(whole) <= LIMIT:
            return whole
        whole = text(n, True)
    if len(whole) <= LIMIT:
        return whole
    note = "\n[cut here: too long]"
    return whole[:LIMIT - len(note)] + note


def main() -> None:
    try:
        cwd = json.load(sys.stdin).get("cwd") or os.getcwd()
        if not os.path.isdir(cwd):
            raise ValueError("the session's folder is not there")
        out = context(cwd)
    except Exception as e:  # whatever it is, the session starts and says so
        out = " ".join(f"jig-lean: the decisions could not be loaded: {type(e).__name__}: {e}".split())
    if out:  # each host gets its own form and no more: Codex refuses a key that it doesn't know
        copilot = sys.argv[1:] == ["copilot"]  # said by copilot-hooks.json
        print(json.dumps({"additionalContext": out} if copilot else {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": out}}))


main()
