"""jig check: refuse code changes that lack execution proof or a valid review."""
from __future__ import annotations

import re
import shlex

from . import teeth
from .gitx import NoBase, changed_files, git, is_code, resolve_base, trailers
from .reasons import Block

REVIEW_RE = re.compile(r"^(\S+) tree:([0-9a-f]{7,64}) (\S+) covers:(\S+)$")
STATUS_LINE = re.compile(r"^status:")


def _without_status(text: str) -> str:
    """Drop `status:` lines from the frontmatter block only."""
    lines = text.split("\n")
    if lines and lines[0] == "---" and "---" in lines[1:]:
        end = lines.index("---", 1)
        lines = [l for i, l in enumerate(lines) if not (0 < i < end and STATUS_LINE.match(l))]
    return "\n".join(lines)


def _only_status_drift(repo: str, a: str, b: str) -> bool:
    """True when trees a and b differ only in `status:` lines of spec markdown."""
    names = git(repo, "diff", "--name-status", a, b)
    if names is None:
        return False
    for row in names.splitlines():
        kind, _, path = row.partition("\t")
        if kind != "M" or not (path.startswith("docs/specs/") and path.endswith(".md")):
            return False
        old, new = git(repo, "show", f"{a}:{path}"), git(repo, "show", f"{b}:{path}")
        if old is None or new is None or _without_status(old) != _without_status(new):
            return False
    return True


def _check_review(repo: str, tr: dict[str, str], bug: str) -> None:
    raw = tr.get("Jig-Review")
    if raw is None:
        raise Block("REVIEW_MISSING", "no Jig-Review trailer")
    m = REVIEW_RE.match(raw.strip())
    if not m:
        raise Block("TRAILER_MALFORMED", f"Jig-Review does not match '<verdict> tree:<sha> <reviewer> covers:<ids>': {raw!r}")
    verdict, tree, _reviewer, covers = m.groups()
    if verdict != "pass":
        raise Block("REVIEW_VERDICT", f"review verdict is {verdict!r}, not 'pass'")
    head_tree = git(repo, "rev-parse", "HEAD^{tree}") or ""
    if not head_tree.startswith(tree) and not _only_status_drift(repo, tree, head_tree):
        raise Block("REVIEW_STALE", f"review covered tree {tree[:12]}, HEAD tree is {head_tree[:12]}")
    if bug not in covers.split(","):
        raise Block("REVIEW_COVERS", f"review covers {covers!r}, not {bug!r}")


def check(repo: str, mode: str = "pr", base_ref: str | None = None) -> None:
    """Raise Block when the work is not proven. mode is 'turn' or 'pr'."""
    try:
        base = resolve_base(repo, base_ref)
    except NoBase as e:
        raise Block("NO_BASE", f"{e}; set JIG_BASE=<sha> or `git config jig.base <sha>`")
    dirty = [p for p in changed_files(repo, "HEAD") if is_code(p)]
    committed = [p for p in (git(repo, "diff", "--name-only", base, "HEAD") or "").splitlines() if is_code(p)]
    if mode == "turn" and dirty:
        raise Block("UNCOMMITTED", f"uncommitted code changes: {', '.join(dirty[:5])}")
    if not committed:
        return
    tr = trailers(repo, base)
    bug = tr.get("Jig-Bug")  # Jig-Spec is recognised only once slice 132-02 lands
    if not bug:
        raise Block("NO_SUBJECT", "code changed without a Jig-Bug trailer")
    raw = tr.get("Jig-Teeth")
    if raw is None:
        raise Block("TEETH_MISSING", "no Jig-Teeth trailer")
    m = re.match(r"base:\S+ cmd:(.+)$", raw)
    try:
        argv = shlex.split(m.group(1)) if m else []
    except ValueError:
        argv = []
    if not argv:
        raise Block("TRAILER_MALFORMED", f"Jig-Teeth does not match 'base:<sha> cmd:<command>': {raw!r}")
    teeth.prove(repo, base, argv)  # trailer base is ignored on purpose
    _check_review(repo, tr, bug)
