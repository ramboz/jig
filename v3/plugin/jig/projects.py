"""The jig projects of a repo (spec 157, ADR-0088): `.jig/projects` names each one and the folder that holds its `specs/`."""
from __future__ import annotations

import os
import posixpath
import re
from collections.abc import Callable
from pathlib import Path

from .gitx import git, is_code, plugin_roots
from .reasons import Block

LIST = ".jig/projects"
NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SLICE = re.compile(r"(\d+)-[^/]+/slice-(\d+[a-z]?)-[^/]*\.md")  # a letter: a slice that was split (ADR-0089)
LIKE_SLICE = re.compile(r"[^/]+/slice(?![a-z])[^/]*\.md", re.I)  # meant as one, whether or not its name gives an id


def under(folder: str, *kinds: str) -> tuple[str, ...]:
    """The project's `specs/`, `decisions/` and so on as path prefixes from the repo's top."""
    return tuple(posixpath.normpath(f"{folder}/{k}") + "/" for k in kinds)


def parse(text: str) -> tuple[dict[str, str], list[str]]:
    """Name -> folder in file order, and what is wrong with each other line."""
    found: dict[str, str] = {}
    bad = []
    for n, line in enumerate(text.split("\n"), 1):
        words = line.split()
        if not words or words[0].startswith("#"):
            continue
        name, folder = words if len(words) == 2 else ("", "")
        docs, path = under(folder, "specs", "decisions"), posixpath.normpath(folder) + "/"
        clash = next((k for k, f in found.items() if posixpath.normpath(folder) == f or path.startswith(under(f, "specs", "decisions"))
                      or f"{f}/".startswith(docs)), None)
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


def read(repo: str, ref: str | None = None) -> tuple[dict[str, str] | None, list[str]]:
    """`parse` of the list at `ref`, or of the file in the checkout; None with no list."""
    try:
        text = git(repo, "show", f"{ref}:{LIST}", "--") if ref else Path(repo, LIST).read_text(errors="replace")
    except OSError:
        text = None
    return (None, []) if text is None else parse(text)


def listed(repo: str, ref: str | None = None) -> dict[str, str] | None:
    found, bad = read(repo, ref)
    if bad:
        raise Block("PROJECTS_INVALID", f"{LIST}: {'; '.join(bad)}")
    return found


def around(found: dict[str, str], here: str) -> str | None:
    """The project whose folder holds `here`, a path from the repo's top: the deepest one. None at the top itself, and outside them all."""
    return max((n for n, f in found.items() if here != "." and f"{here}/".startswith("" if f == "." else f"{f}/")),
               key=lambda n: len(found[n]), default=None)


class Projects:
    """The projects to read, as id prefix -> folder: "" for a repo's only one, else `<name>/`."""

    def __init__(self, now: dict[str, str] | None, *older: dict[str, str] | None):
        """`now` is the list that says how ids look, None for no list. A project only an `older` one has keeps its name as a prefix."""
        self.folders = {"": "docs"} if now is None else {f"{n}/" if len(now) > 1 else "": f for n, f in now.items()}
        for name, folder in ((n, f) for old in older for n, f in ({"docs": "docs"} if old is None else old).items()):
            if folder not in self.folders.values():
                while f"{name}/" in self.folders:  # a project that moved: its two folders do not share ids
                    name += "-old"
                self.folders[f"{name}/"] = folder

    def slice_id(self, path: str) -> str | None:
        """`007-02`, or `<name>/007-02`, when `path` is a slice file of one of the projects."""
        for prefix, folder in self.folders.items():
            specs, = under(folder, "specs")
            m = SLICE.fullmatch(path[len(specs):]) if path.startswith(specs) else None
            if m:
                return f"{prefix}{m.group(1)}-{m.group(2)}"
        return None

    def no_id(self, path: str) -> str | None:
        """`path` itself, when it is meant as a slice file of a project but its name gives no id."""
        return path if not self.slice_id(path) and any(path.startswith(s) and LIKE_SLICE.fullmatch(path[len(s):]) for s in self.specs()) else None

    def specs(self) -> tuple[str, ...]:
        return tuple(under(f, "specs")[0] for f in self.folders.values())


def to_check(repo: str, base: str, tip: str | None) -> Projects:
    """The projects at HEAD, and the ones the base or the base branch's tip has: a branch that drops one, or does not know it yet, hides nothing."""
    return Projects(listed(repo, "HEAD"), *(read(repo, r)[0] for r in (base, tip) if r))


def code_rule(repo: str, base: str, *also: str) -> Callable[[str], bool]:
    """Which paths are code. The `specs/` and `decisions/` of a project the base lists are documents, as `docs/` is; a list only the branch
    has exempts nothing. Plugin roots are read at `also` too: deleting a manifest does not make skills docs."""
    roots = plugin_roots(repo, base, *also)
    docs = tuple(d for f in (read(repo, base)[0] or {}).values() for d in under(f, "specs", "decisions"))
    return lambda p: not p.startswith(docs) and is_code(p, roots)


def missing(folder: str) -> bool:
    """`folder` is no real folder of this checkout by that exact name: git tells `Tracks` from `tracks` and follows no link."""
    at = Path(".")
    for part in Path(folder).parts:
        if part not in os.listdir(at) or (at / part).is_symlink() or not (at / part).is_dir():
            return True
        at /= part
    return False


def in_view(here: str, *kinds: str) -> list[str]:
    """The `specs`, `decisions` and so on to read when jig runs in `here`: of the project around it, else of every listed one."""
    found = read(".")[0]
    only = around(found or {}, here)
    folders = ["docs"] if found is None else [found[only]] if only else found.values()
    return [d.rstrip("/") for f in folders for d in under(f, *kinds)]


def describe(top: str, here: str) -> str:
    """What a session is told about the listed projects; nothing with no list."""
    found, bad = read(top)
    if found is None:
        return ""
    only, first = around(found, here), next(iter(found), "")
    return (f"\n## Projects in this repository\n\n`{LIST}` lists each jig project and the folder that holds its `specs/`, `decisions/` and\n"
            f"`conventions.md`: {', '.join(f'`{n}` in `{f}/`' for n, f in found.items())}. Where jig's rules and skills say `docs/`, use that folder.\n"
            + (f"Slice ids start with the project's name in trailers and in `covers:`, such as `{first}/007-02`.\n" if len(found) > 1 else "")
            + (f"You are in `{only}`.\n" if only else "") + (f"The list has mistakes: {'; '.join(bad)}.\n" if bad else ""))


def lint() -> list[str]:
    """LINT_PROJECTS findings for the list of the current folder's checkout."""
    found, bad = read(".")
    names = [(ln.split() or [""])[0] for ln in Path(LIST).read_text(errors="replace").split("\n")] if found else []
    bad += [f"line {names.index(n) + 1} names a folder that is not here: {f}" for n, f in (found or {}).items() if missing(f)]
    return [f"{LIST}: LINT_PROJECTS: {b}" for b in bad]
