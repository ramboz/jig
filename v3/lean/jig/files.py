"""What a project's files say: frontmatter, slice ids and the list of projects (ADR-0088)."""
from __future__ import annotations

import os
import posixpath
import re
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

LIST = ".jig/projects"
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SLICE = re.compile(r"(\d+)-[^/]+/slice-(\d+[a-z]?)-[^/]*\.md")  # a letter: a slice that was split (ADR-0089)
LIKE_SLICE = re.compile(r"[^/]+/slice(?![a-z])[^/]*\.md", re.I)  # meant as one, whether or not its name gives an id
NUMBER = re.compile(r"^(?:adr-)?(\d+)-")
STATUSES = {"draft", "ready", "done"}  # of a slice or spec


class Project(NamedTuple):
    name: str | None
    prefix: str  # of its slice ids: "" for a repo's only project
    folder: str  # holds its specs/ and decisions/


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def split(text: str) -> tuple[dict[str, str] | None, str]:
    """The leading `---` block as key/value pairs, and the text after it; None when it is absent or not closed."""
    lines = text.split("\n")
    if lines[0].strip() == "---":
        for i, line in enumerate(lines[1:], 1):
            if line.strip() == "---":
                kv = (ln.partition(":") for ln in lines[1:i])
                # a file's name keeps its letter case; every other value reads the same in any
                return {k.strip(): v.strip() if k.strip() == "tests" else v.strip().lower() for k, sep, v in kv if sep}, "\n".join(lines[i + 1:])
    return None, text


def listing(raw: str | None) -> list[str] | None:
    """`a` or `[a, b]` as a list; None when the line is absent."""
    if raw is None:
        return None
    inner = (raw[1:-1] if raw[:1] == "[" and raw[-1:] == "]" else raw).strip()
    return [x.strip() for x in inner.split(",")] if inner else []


def repo_top(here: Path) -> Path | None:
    return next((p for p in (here, *here.parents) if (p / ".git").exists()), None)


def slice_files(specs: Path) -> list[Path]:
    """The files meant as slices in a `specs/` folder, in number order."""
    return [f for f in sorted(specs.glob("*/*.md")) if f.is_file() and LIKE_SLICE.fullmatch(f"{f.parent.name}/{f.name}")]


def slice_id(project: Project, path: Path) -> str | None:
    m = SLICE.fullmatch(f"{path.parent.name}/{path.name}")
    return f"{project.prefix}{m.group(1)}-{m.group(2)}" if m else None


def unknown_statuses(slices: list[tuple[str, str]]) -> list[str]:
    """The line on the statuses jig doesn't know, from each slice's id and status; no line when it knows them all."""
    named = [f"{sid} {'(none)' if status in ('', '?', 'not readable') else status[:40] + '…' * (len(status) > 40)}"
             for sid, status in slices if status not in STATUSES]
    if not named:
        return []
    what = "1 slice has" if len(named) == 1 else f"{len(named)} slices have"
    more = f", and {len(named) - 10} more" if len(named) > 10 else ""
    return [f"{what} a status that jig doesn't know: {', '.join(named[:10])}{more}. `jig lint` says more."]


def _docs(folder: str) -> tuple[str, ...]:
    return tuple(posixpath.normpath(f"{folder}/{k}") + "/" for k in ("specs", "decisions"))


def _entries(text: str) -> Iterator[tuple[int, list[str]]]:
    for n, line in enumerate(text.split("\n"), 1):
        words = line.split()
        if words and not words[0].startswith("#"):
            yield n, words


def read_list(top: Path) -> tuple[dict[str, str] | None, list[str]]:
    """Name -> folder in file order, and what is wrong with each other line; None with no list."""
    try:
        text = read(top / LIST)
    except (FileNotFoundError, NotADirectoryError):
        return None, []
    found: dict[str, str] = {}
    bad = []
    for n, words in _entries(text):
        name, folder = words if len(words) == 2 else ("", "")
        docs, path = _docs(folder), posixpath.normpath(folder) + "/"
        clash = next((k for k, f in found.items() if posixpath.normpath(folder) == f or path.startswith(_docs(f)) or f"{f}/".startswith(docs)), None)
        why = ("is not `<name> <folder>`" if not name else
               f"has the name {name!r}: use lowercase letters, digits and single `-`" if not NAME.fullmatch(name) else
               f"uses the name {name!r} again" if name in found else
               f"has the folder {folder!r}: name the one that holds specs/, from the repo's top, with no `..`"
               if folder[0] == "/" or ".." in folder.split("/") or posixpath.basename(path[:-1]) in ("specs", "decisions") else
               f"has the folder of project {clash!r}, or one inside the other's specs/ or decisions/" if clash else "")
        if why:
            bad.append(f"line {n} {why}")
        else:
            found[name] = posixpath.normpath(folder)
    return found, bad or ([] if found else ["it names no project"])


def projects(found: dict[str, str] | None) -> list[Project]:
    if found is None:
        return [Project(None, "", "docs")]
    return [Project(n, f"{n}/" if len(found) > 1 else "", f) for n, f in found.items()]


def in_view(found: dict[str, str] | None, here: str) -> list[Project]:
    """The project whose folder holds `here`, a path from the repo's top: the deepest one. At the top itself, and outside them all, every one."""
    every = projects(found)
    around = [p for p in every if p.name and here != "." and f"{here}/".startswith("" if p.folder == "." else f"{p.folder}/")]
    return [max(around, key=lambda p: len(p.folder))] if around else every


def list_problems(top: Path) -> list[str]:
    """What `jig lint` says of the list: its bad lines, and folders that are not there."""
    found, bad = read_list(top)
    lines = {words[0]: n for n, words in reversed(list(_entries(read(top / LIST))))} if found else {}
    return bad + [f"line {lines[n]} names a folder that is not here: {f}" for n, f in (found or {}).items() if not exact(top, f, folder=True)]


def exact(top: Path, path: str, folder: bool = False) -> bool:
    """`path` is there by that exact name: a Mac also finds `Tracks` as `tracks`, git and CI do not. A folder on the list may be no link."""
    at = top
    for part in Path(path).parts:
        if not at.is_dir() or part not in os.listdir(at) or (folder and (at / part).is_symlink()):
            return False
        at /= part
    return at.is_dir() if folder else at.is_file()
