"""`jig lint`: what is wrong with spec, slice and decision files."""
from __future__ import annotations

import os
import posixpath
import re
from pathlib import Path

from .files import LIKE_SLICE, NUMBER, SLICE, exact, listing, read, repo_top, split

SLICE_FILE = re.compile(rf"(?:^|/){SLICE.pattern}$")
RENAME = "a slice file whose name gives no id: call it `slice-NN-name.md`, or `slice-NNa-name.md` for a part, in an `NNN-name` folder"
STATUSES = {"draft", "ready", "done"}
NUMBERED = re.compile(r"^\s*\d+[.)]\s+\S", re.M)
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SEG = r"(?=[a-z0-9._-]*[a-z0-9_-])[a-z0-9._-]+"  # not all dots: never `..`
REPO = re.compile(rf"(?:{SEG}/)?{SEG}/{SEG}")  # owner/name or host/owner/name
NO_TESTS = "note: ready, but it names no acceptance tests (`tests: acceptance/<file>`)"


def tests_problems(top: Path, entries: list[str]) -> list[str]:
    """`top`: the repo's, from which servo reads the names too."""
    out, seen = [], set()
    for e in entries or [""]:
        name = posixpath.normpath(e)
        if os.path.isabs(e):
            why = "is an absolute path: name it from the repo's top"
        elif name.split("/")[0] == ".." or top.resolve() not in (top / name).resolve().parents and name != ".":
            why = "leaves the repo"
        elif not exact(top, name):
            why = "names no file: write `tests: path` or `tests: [path, path]`, from the repo's top"
        else:
            why = "is given twice" if name in seen else ""
        seen.add(name)
        if why:
            out.append(f"tests entry {e!r} {why}")
    return out


def lint_file(path: Path) -> list[str]:
    """Findings as `CODE: detail`, and notes, which don't fail."""
    text = read(path)
    fm, _ = split(text)
    if fm is None:
        return ["LINT_FRONTMATTER: missing or unterminated frontmatter"]
    out = []
    if fm.get("status") not in STATUSES:
        out.append(f"LINT_STATUS: status must be one of {sorted(STATUSES)}, got {fm.get('status')!r}")
    rel, up = fm.get("release"), path.absolute().parents
    if path.name == "spec.md" and rel is not None:  # a release plan, beside the project's specs/, else in the repo's docs/
        plans = next((p.parent / "releases" for p in up if p.name == "specs" and (p.parent / "releases").is_dir()), next(
                     (p / "docs/releases" for p in up if (p / "docs/releases").is_dir()), Path("docs/releases")))
        if not SLUG.fullmatch(rel) or not (plans / f"{rel}.md").is_file():
            out.append(f"LINT_RELEASE: release {rel!r} names no file {os.path.relpath(plans)}/{rel}.md")
    if path.name.startswith("slice-"):
        rs, tests = listing(fm.get("repos")), listing(fm.get("tests"))
        if rs is not None and (not rs or len(set(rs)) < len(rs) or not all(REPO.fullmatch(r) for r in rs)):
            out.append(f"LINT_REPOS: repos must be distinct owner/name or host/owner/name entries, got {fm['repos']!r}")
        if tests is not None:
            out += [f"LINT_TESTS: {p}" for p in tests_problems(repo_top(path.absolute().parent) or Path.cwd(), tests)]
        elif fm.get("status") == "ready":
            out.append(NO_TESTS)
        m = re.search(r"^(?:#+|\*\*)[^\n]*acceptance criteria[^\n]*\n(.*?)(?=^#|\Z)", text, re.I | re.S | re.M)
        if not m or not NUMBERED.search(m.group(1)):
            out.append("LINT_NO_ACS: no numbered Acceptance Criteria")
    return out


def dup_numbers(root: Path) -> list[str]:
    """Spec folders (NNN-*) and decision files (adr-NNNN-*.md) directly in `root` that share a number."""
    seen: dict[tuple[bool, int], list[str]] = {}
    for c in sorted(root.iterdir()):
        m = NUMBER.match(c.name)
        if m and ((c.is_dir() and c.name[0].isdigit()) or (c.is_file() and c.name.startswith("adr-") and c.suffix == ".md")):
            seen.setdefault((c.is_dir(), int(m.group(1))), []).append(str(c))
    return [f"{v[0]}: LINT_DUP_NUMBER: number used twice: {', '.join(v)}" for v in seen.values() if len(v) > 1]


def lint(paths: list[str]) -> list[str]:
    files: list[Path] = []
    dirs: set[Path] = set()
    out: list[str] = []
    for p in map(Path, paths):
        if p.is_file():
            files.append(p)
        elif not p.is_dir():
            out.append(f"{p}: LINT_MISSING: path does not exist")
        else:
            found = sorted(f for f in p.rglob("*.md") if f.is_file())
            files += [f for f in found if f.name == "spec.md" or SLICE_FILE.search(f.absolute().as_posix())]
            dirs |= {f.parent for f in found if f.name == "spec.md"}
            odd = [f for f in found if LIKE_SLICE.fullmatch((x := f.absolute().as_posix()).rpartition("/specs/")[2]) and not SLICE_FILE.search(x)]
            out += [f"{f}: LINT_SLICE_NAME: {RENAME}" for f in odd if (f.parent in dirs or NUMBER.match(f.absolute().parent.name))
                    and (split(read(f))[0] or {}).get("status") != "done"] + dup_numbers(p)
    out += [f"{f}: {problem}" for f in files for problem in lint_file(f)]
    return out + [f"{d}: LINT_NO_SLICES: spec has no slice files" for d in sorted(dirs)
                  if not any(SLICE_FILE.search(s.absolute().as_posix()) for s in d.glob("slice-*.md"))]
