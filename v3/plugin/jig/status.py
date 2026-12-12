"""jig status: read-only view of specs and slices from files plus trailer evidence."""
from __future__ import annotations

from pathlib import Path

from .check import REVIEW_RE
from .gitx import NoBase, git, resolve_base, trailer_values, trailers
from .spec import frontmatter, slice_id


def render(repo: str, show_all: bool = False) -> str:
    """Open slices, closest to done first; with show_all, every spec and slice in number order."""
    specs = sorted(Path(repo, "docs/specs").glob("*/spec.md"))
    if not specs:
        return "no specs under docs/specs\n"
    try:
        base = resolve_base(repo)
    except NoBase:
        base = git(repo, "rev-list", "--max-parents=0", "HEAD") or "HEAD"
    claimed = set(trailer_values(repo, base, "Jig-Spec"))
    m = REVIEW_RE.match(trailers(repo, base).get("Jig-Review", "").strip())
    review = (m.group(1), set(m.group(4).split(","))) if m else None
    out, todo, hidden = [], [], 0
    for spec in specs:
        state = (frontmatter(spec.read_text()) or {}).get("status", "?")
        out.append(f"{spec.parent.name}: {state}")
        slices = sorted(spec.parent.glob("slice-*.md"))
        if not slices and state != "done":
            todo.append((3, len(todo), f"  no slices yet  {state}  ({spec.parent.name})"))
        for f in slices:
            sid = slice_id(str(f.relative_to(repo)))
            st = (frontmatter(f.read_text()) or {}).get("status", "?")
            ev = (["spec-trailer"] if sid in claimed else []) + \
                 ([f"reviewed:{review[0]}"] if review and sid in review[1] else [])
            out.append(f"  {sid}  {st:<6} {' '.join(ev)}".rstrip())
            if st == "done" and not ev:
                hidden += 1
                continue
            rank = 0 if "reviewed:pass" in ev else 1 if ev else 2 if st == "ready" else 3
            todo.append((rank, len(todo), f"{out[-1]}  ({spec.parent.name})"))
    if show_all:
        return "\n".join(out) + "\n"
    rows = [row for *_, row in sorted(todo)]
    if hidden:
        rows.append(f"{hidden} done slice{'s' * (hidden != 1)} hidden; jig status --all")
    return "\n".join(rows or ["nothing open"]) + "\n"
