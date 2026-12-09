"""jig status: read-only view of specs and slices from files plus trailer evidence."""
from __future__ import annotations

from pathlib import Path

from .check import REVIEW_RE
from .gitx import NoBase, git, resolve_base, trailer_values, trailers
from .spec import frontmatter, slice_id


def render(repo: str) -> str:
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
    out = []
    for spec in specs:
        out.append(f"{spec.parent.name}: {(frontmatter(spec.read_text()) or {}).get('status', '?')}")
        for f in sorted(spec.parent.glob("slice-*.md")):
            sid = slice_id(str(f.relative_to(repo)))
            st = (frontmatter(f.read_text()) or {}).get("status", "?")
            ev = (["spec-trailer"] if sid in claimed else []) + \
                 ([f"reviewed:{review[0]}"] if review and sid in review[1] else [])
            out.append(f"  {sid}  {st:<6} {' '.join(ev)}".rstrip())
    return "\n".join(out) + "\n"
