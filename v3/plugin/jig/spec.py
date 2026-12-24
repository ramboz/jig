"""Spec files: frontmatter, slice ids, done-flips, and `jig lint`."""
from __future__ import annotations

import os
import re
from collections.abc import Callable, Iterable
from pathlib import Path

from .gitx import git, names, unquote
from .projects import LIKE_SLICE, SLICE, Projects

SLICE_FILE = re.compile(rf"(?:^|/){SLICE.pattern}$")  # a slice file, anywhere in a path
RENAME = "a slice file whose name gives no id: call it `slice-NN-name.md`, or `slice-NNa-name.md` for a part, in an `NNN-name` folder"
STATUSES = {"draft", "ready", "done"}
NUMBER = re.compile(r"^(?:adr-)?(\d+)-")
NUMBERED = re.compile(r"^\s*\d+[.)]\s+\S", re.M)
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SEG = r"(?=[a-z0-9._-]*[a-z0-9_-])[a-z0-9._-]+"  # not all dots: never `..`
REPO = re.compile(rf"(?:{SEG}/)?{SEG}/{SEG}")  # owner/name or host/owner/name (spec 147)


def frontmatter(text: str) -> dict[str, str] | None:
    """Parse the leading `---` block into key/value pairs; None when absent or unterminated."""
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return None
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            kv = (ln.partition(":") for ln in lines[1:i])
            return {k.strip(): v.strip().lower() for k, _, v in kv if _}
    return None


def repos(fm: dict) -> list[str] | None:
    """The `repos:` entries in file order, or None when the line is absent (the repo that holds the slice)."""
    raw = fm.get("repos")
    inner = (raw[1:-1] if raw[:1] == "[" and raw[-1:] == "]" else raw).strip() if raw is not None else None
    return None if inner is None else [x.strip() for x in inner.split(",")] if inner else []


def status_at(repo: str, ref: str, path: str) -> str | None:
    text = git(repo, "show", f"{ref}:{path}", "--")
    fm = frontmatter(text) if text is not None else None
    return fm.get("status") if fm else None


def log_flips(repo: str, base: str, projects: Projects, shas: dict | None = None, theirs: Iterable[str] = ()) -> dict[str, str]:
    """Slice id -> path for slices a commit of this branch flips to done: no parent had it so, for a merge also by a name of that id it drops. A name with
    no id: path -> path, while done at HEAD. This branch's commits: in base..HEAD, and on its first-parent line or not in `theirs`, the base branch."""
    def done(c: str, *paths: str) -> bool:
        return any(status_at(repo, c, p) == "done" for p in paths)

    def named(c: str, sid: str) -> set[str]:
        return {q for q in names(repo, "ls-tree", "-r", "--full-tree", "--name-only", c) or () if projects.slice_id(q) == sid}
    flips, log = {}, ("log", "-c", "--name-only", "--format=%x00%H %P")  # -c: of a merge, what differs from every parent
    out = [git(repo, *log, *of, "--not", *base.split(), "--") or "" for of in (["HEAD", *(f"^{t}" for t in theirs)], ["--first-parent", "HEAD"])]
    for block in (b for o in out for b in o.split("\x00")[1:]):
        (sha, *parents), quoted = block.partition("\n")[0].split(), block.split("\n")[1:]
        for p in map(unquote, quoted):
            sid = projects.slice_id(p) or projects.no_id(p)
            if sid and done(sha, p) and (sid != p or done("HEAD", p)) and not any(done(c, p, *(named(c, sid) - named(sha, sid) if parents[1:] else ())) for c in parents):
                flips[sid], (shas if shas is not None else {})[sid] = p, sha
    return flips


def landed(repo: str, ref: str, sha: str, is_code: Callable[[str], bool]) -> bool:
    """Each code file commit `sha` touched was, in some commit on `ref` since the fork, in a version this branch had
    from `sha` on: a squash landed it, whatever `ref` did to the file later (spec 144). By blob id, never decoded."""
    try:  # a deletion, the pre-flip version or anything odd is no proof
        code = [p for p in names(repo, "diff", "--name-only", "--no-renames", f"{sha}^", sha) or () if is_code(p)]

        def versions(rng: str) -> set:
            raw = git(repo, "log", "--first-parent", "--no-merges", "--no-abbrev", "--no-renames", "--format=", "--raw", rng, "--", *(":/" + p for p in code)) or ""
            return {(unquote(ln.split("\t", 1)[1]), ln.split()[3]) for ln in raw.splitlines() if "\t" in ln and ln.split()[3].strip("0")}
        both = versions(f"{sha}^..HEAD") & versions(f"{git(repo, 'merge-base', sha, ref)}..{ref}")
        return bool(code) and all(any(q == p and b != git(repo, "rev-parse", f"{sha}^:{p}") for q, b in both) for p in code)
    except Exception:
        return False


def lint_file(path: Path) -> list[tuple[str, str]]:
    text = path.read_text()
    if (fm := frontmatter(text)) is None:
        return [("LINT_FRONTMATTER", "missing or unterminated frontmatter")]
    out = []
    if fm.get("status") not in STATUSES:
        out.append(("LINT_STATUS", f"status must be one of {sorted(STATUSES)}, got {fm.get('status')!r}"))
    rel = fm.get("release")
    if path.name == "spec.md" and rel is not None:  # shaper's release plan, beside the project's specs/, else in the repo's docs/
        up = path.absolute().parents
        plans = next((p.parent / "releases" for p in up if p.name == "specs" and (p.parent / "releases").is_dir()), next(
                     (p / "docs/releases" for p in up if (p / "docs/releases").is_dir()), Path("docs/releases")))
        if not SLUG.fullmatch(rel) or not (plans / f"{rel}.md").is_file():
            out.append(("LINT_RELEASE", f"release {rel!r} names no file {os.path.relpath(plans)}/{rel}.md"))
    if path.name.startswith("slice-"):
        rs = repos(fm)
        if rs is not None and (not rs or len(set(rs)) < len(rs) or not all(REPO.fullmatch(r) for r in rs)):
            out.append(("LINT_REPOS", f"repos must be distinct owner/name or host/owner/name entries, got {fm['repos']!r}"))
        m = re.search(r"^(?:#+|\*\*)[^\n]*acceptance criteria[^\n]*\n(.*?)(?=^#|\Z)", text, re.I | re.S | re.M)
        if not m or not NUMBERED.search(m.group(1)):
            out.append(("LINT_NO_ACS", "no numbered Acceptance Criteria"))
    return out


def dup_numbers(root: Path) -> list[str]:
    """LINT_DUP_NUMBER findings for spec dirs (NNN-*) and top-level ADR files (adr-NNNN-*.md) under root."""
    seen: dict[tuple[bool, int], list[str]] = {}
    for c in sorted(root.iterdir()):
        m = NUMBER.match(c.name)
        if m and ((c.is_dir() and c.name[0].isdigit()) or (c.is_file() and c.name.startswith("adr-") and c.suffix == ".md")):
            seen.setdefault((c.is_dir(), int(m.group(1))), []).append(str(c))
    return [f"{v[0]}: LINT_DUP_NUMBER: number used twice: {', '.join(v)}" for v in seen.values() if len(v) > 1]


def lint(paths: list[str]) -> list[str]:
    """Return 'path: CODE: detail' findings for spec files under paths."""
    files: list[Path] = []
    dirs: set[Path] = set()
    early: list[str] = []
    for p in map(Path, paths):
        if p.is_file():
            files.append(p)
        elif not p.exists():
            early.append(f"{p}: LINT_MISSING: path does not exist")
        elif p.is_dir():
            found = sorted(p.rglob("*.md"))
            files += [f for f in found if f.name == "spec.md" or SLICE_FILE.search(f.absolute().as_posix())]
            dirs |= {f.parent for f in found if f.name == "spec.md"}
            odd = [f for f in found if LIKE_SLICE.fullmatch((x := f.absolute().as_posix()).rpartition("/specs/")[2]) and not SLICE_FILE.search(x)]
            early += [f"{f}: LINT_SLICE_NAME: {RENAME}" for f in odd if f.is_file() and (f.parent in dirs or NUMBER.match(f.absolute().parent.name))
                      and (frontmatter(f.read_text(errors="replace")) or {}).get("status") != "done"] + dup_numbers(p)
    findings = early + [f"{f}: {c}: {d}" for f in files for c, d in lint_file(f)]
    for d in sorted(dirs):
        if not any(SLICE_FILE.search(s.absolute().as_posix()) for s in d.glob("slice-*.md")):
            findings.append(f"{d}: LINT_NO_SLICES: spec has no slice files")
    return findings
