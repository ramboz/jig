"""jig status: read-only view of specs and slices from files plus trailer evidence."""
from __future__ import annotations

from pathlib import Path

from .check import REVIEW_RE
from .gitx import NoBase, git, resolve_base, trailer_values, trailers
from .hold import waiting
from .spec import frontmatter, repos, slice_id


def _base(repo: str) -> str:
    try:
        return resolve_base(repo)
    except NoBase:
        return git(repo, "rev-list", "--max-parents=0", "HEAD") or "HEAD"


def collect(repo: str) -> list[dict]:
    """Every spec and slice in number order, from files plus trailer evidence: the `--json` shape (README)."""
    specs = sorted(Path(repo, "docs/specs").glob("*/spec.md"))
    if not specs:
        return []
    base = _base(repo)
    claimed = set(trailer_values(repo, base, "Jig-Spec"))
    m = REVIEW_RE.match(trailers(repo, base).get("Jig-Review", "").strip())
    review = (m.group(1), set(m.group(4).split(","))) if m else None
    out = []
    for spec in specs:
        fm = frontmatter(spec.read_text()) or {}
        rows = []
        for f in sorted(spec.parent.glob("slice-*.md")):
            rel = f.relative_to(repo).as_posix()
            sid, sfm = slice_id(rel), frontmatter(f.read_text()) or {}
            rows.append({"id": sid, "path": rel, "status": sfm.get("status", "?"), "repos": repos(sfm),
                         "spec_trailer": sid in claimed, "review": review[0] if review and sid in review[1] else None})
        out.append({"id": spec.parent.name, "path": spec.relative_to(repo).as_posix(), "status": fm.get("status", "?"),
                    "release": fm.get("release") or None, "slices": rows})
    return out


def as_json(repo: str) -> dict:
    """`jig status --json`: a verdict other than `pass` (`fail`, `needs-changes`, `PASS`) reads as "fail", as `jig check` treats it."""
    specs = collect(repo)
    for x in (x for s in specs for x in s["slices"] if x["review"]):
        x["review"] = "pass" if x["review"] == "pass" else "fail"
    return {"version": 1, "specs": specs}


def render(repo: str, show_all: bool = False) -> str:
    """Open slices, closest to done first; with show_all, every spec and slice in number order."""
    specs = collect(repo)
    if not specs:
        return "no specs under docs/specs\n"
    held = waiting(repo, _base(repo))  # text only: the --json shape is unchanged (ADR-0082)
    out, todo, hidden = [], [], 0
    for spec in specs:
        out.append(f"{spec['id']}: {spec['status']}")
        if not spec["slices"] and spec["status"] != "done":
            todo.append((3, len(todo), f"  no slices yet  {spec['status']}  ({spec['id']})"))
        for x in spec["slices"]:
            ev = (["spec-trailer"] if x["spec_trailer"] else []) + ([f"reviewed:{x['review']}"] if x["review"] else [])
            ev += ["on-hold:owner-check"] if x["id"] in held else []
            out.append(f"  {x['id']}  {x['status']:<6} {' '.join(ev)}".rstrip())
            if x["status"] == "done" and not ev:
                hidden += 1
                continue
            rank = 0 if "reviewed:pass" in ev else 1 if ev else 2 if x["status"] == "ready" else 3
            todo.append((rank, len(todo), f"{out[-1]}  ({spec['id']})"))
    if show_all:
        return "\n".join(out) + "\n"
    rows = [row for *_, row in sorted(todo)]
    if hidden:
        rows.append(f"{hidden} done slice{'s' * (hidden != 1)} hidden; jig status --all")
    return "\n".join(rows or ["nothing open"]) + "\n"
