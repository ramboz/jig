"""Spec files: frontmatter, slice ids, done-flips, and `jig lint`."""
from __future__ import annotations

import re
from pathlib import Path

from .gitx import git, is_code

SLICE_PATH = re.compile(r"^docs/specs/(\d+)-[^/]+/slice-(\d+)-[^/]*\.md$")
SLICE_FILE = re.compile(r"(?:^|/)\d+-[^/]+/slice-\d+-[^/]*\.md$")  # the SLICE_PATH shape, matched anywhere in a path
STATUSES = {"draft", "ready", "done"}
NUMBER = re.compile(r"^(?:adr-)?(\d+)-")
NUMBERED = re.compile(r"^\s*\d+[.)]\s+\S", re.M)
SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
SEG = r"(?=[a-z0-9._-]*[a-z0-9_-])[a-z0-9._-]+"  # not all dots: never `..`
REPO = re.compile(rf"(?:{SEG}/)?{SEG}/{SEG}")  # owner/name or host/owner/name (spec 147)


def slice_id(path: str) -> str | None:
    m = SLICE_PATH.match(path)
    return f"{m.group(1)}-{m.group(2)}" if m else None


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
    text = git(repo, "show", f"{ref}:{path}")
    fm = frontmatter(text) if text is not None else None
    return fm.get("status") if fm else None


def done_flips(repo: str, base: str) -> dict[str, str]:
    """Slice id -> path for slices that are `done` at HEAD but were not at base."""
    names = (git(repo, "diff", "--name-only", base, "HEAD") or "").splitlines()
    return {slice_id(p): p for p in names
            if slice_id(p) and status_at(repo, "HEAD", p) == "done" and status_at(repo, base, p) != "done"}


def log_flips(repo: str, base: str, shas: dict | None = None) -> dict[str, str]:
    """Slice id -> path for slices a local first-parent non-merge commit in base..HEAD that flips to done."""
    out = git(repo, "log", "--first-parent", "--no-merges", "--name-only", "--format=%x00%H", f"{base}..HEAD") or ""
    flips = {}
    for block in out.split("\x00")[1:]:
        sha, *names = block.split("\n")
        for p in (n for n in names if slice_id(n)):
            if status_at(repo, sha, p) == "done" and status_at(repo, f"{sha}^", p) != "done":
                flips[slice_id(p)] = p
                (shas if shas is not None else {})[slice_id(p)] = sha
    return flips


def landed(repo: str, ref: str, sha: str, roots: frozenset = frozenset()) -> bool:
    """Each code file commit `sha` touched was, in some commit on `ref` since the fork, in a version this branch had
    from `sha` on: a squash landed it, whatever `ref` did to the file later (spec 144). By blob id, never decoded."""
    try:  # a deletion, the pre-flip version or anything odd is no proof
        code = [p for p in (git(repo, "diff", "--name-only", "--no-renames", f"{sha}^", sha) or "").splitlines() if is_code(p, roots)]

        def versions(rng: str) -> set:
            raw = git(repo, "log", "--first-parent", "--no-merges", "--no-abbrev", "--no-renames", "--format=", "--raw", rng, "--", *(":/" + p for p in code)) or ""
            return {(ln.split("\t", 1)[1], ln.split()[3]) for ln in raw.splitlines() if "\t" in ln and ln.split()[3].strip("0")}
        both = versions(f"{sha}^..HEAD") & versions(f"{git(repo, 'merge-base', sha, ref)}..{ref}")
        return bool(code) and all(any(q == p and b != git(repo, "rev-parse", f"{sha}^:{p}") for q, b in both) for p in code)
    except Exception:
        return False


def lint_file(path: Path) -> list[tuple[str, str]]:
    text = path.read_text()
    fm = frontmatter(text)
    if fm is None:
        return [("LINT_FRONTMATTER", "missing or unterminated frontmatter")]
    out = []
    if fm.get("status") not in STATUSES:
        out.append(("LINT_STATUS", f"status must be one of {sorted(STATUSES)}, got {fm.get('status')!r}"))
    rel = fm.get("release")
    if path.name == "spec.md" and rel is not None:  # shaper's release plan, beside docs/specs/
        docs = next((p.parent for p in path.absolute().parents if p.name == "specs" and p.parent.name == "docs"), Path("docs"))
        if not SLUG.fullmatch(rel) or not (docs / "releases" / f"{rel}.md").is_file():
            out.append(("LINT_RELEASE", f"release {rel!r} names no file docs/releases/{rel}.md"))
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
            early += dup_numbers(p)
    findings = early + [f"{f}: {c}: {d}" for f in files for c, d in lint_file(f)]
    for d in sorted(dirs):
        if not any(SLICE_FILE.search(s.absolute().as_posix()) for s in d.glob("slice-*.md")):
            findings.append(f"{d}: LINT_NO_SLICES: spec has no slice files")
    return findings
