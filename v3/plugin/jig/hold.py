"""Work the owner tries before its review: the `Jig-Hold: owner-check` trailer (ADR-0082)."""
from __future__ import annotations

from typing import Callable, NamedTuple

from .gitx import REVIEW_RE, git, jig_commits, names, unquote
from .spec import slice_id, status_at

HOLD = ("Jig-Hold", "owner-check")


class Commit(NamedTuple):
    sha: str
    ids: frozenset  # the slices and bugs it names
    paths: frozenset  # the files it changed in a way that needs a review
    due: frozenset  # the ids a review must cover for it: those it names beside such a change, and slices it flips to done


def _ids(rows: list[tuple[str, str]]) -> set[str]:
    specs = {x.strip() for k, v in rows if k == "Jig-Spec" for x in v.split(",")}
    return (specs | {v for k, v in rows if k == "Jig-Bug"}) - {""}


def held_ids(repo: str, base: str) -> set[str]:
    """Slice and bug ids on hold: those this branch's own commits name up to and including the newest one that carries
    the hold, less those a review recorded at or after it covers. Later work on something else is not held, and a hold
    recorded after a review holds that work again. A review jig cannot read ends the hold, so the check names it."""
    newer: set[str] = set()
    held: set[str] | None = None
    for _, rows in jig_commits(repo, base, first_parent=True):  # newest first
        if held is None:
            for value in (v for k, v in rows if k == "Jig-Review"):
                m = REVIEW_RE.match(value.strip())
                if not m:
                    return set()
                newer |= set(m.group(4).split(","))
            if HOLD in rows:
                held = set()
        if held is not None:
            held |= _ids(rows) - newer
    return held or set()


def trunk(repo: str, base: str) -> list[str]:
    """The base and the default branches, as far as they exist; a local one only without a remote one, which may lag it."""
    remote, local = ([r for r in group if git(repo, "rev-parse", "--verify", "-q", r) and git(repo, "merge-base", "--is-ancestor", "HEAD", r) is None]
                     for group in (("origin/HEAD", "origin/main", "origin/master"), ("main", "master")))
    return [base, *(remote or local)]


def finished(repo: str, refs: list[str], ids: set[str]) -> set[str]:
    """The slices among `ids` that are done at HEAD and on none of `refs`: no hold covers them. Rework of one that was
    done there can be held as it is."""
    files = names(repo, "ls-tree", "-r", "--full-tree", "--name-only", "HEAD") or ()
    return {slice_id(p) for p in files if slice_id(p) in ids and status_at(repo, "HEAD", p) == "done"
            and not any(status_at(repo, r, p) == "done" for r in refs)}


def waiting(repo: str, base: str) -> set[str]:
    """The ids whose review waits for the owner, for `jig status`."""
    refs = trunk(repo, base)
    held = held_ids(repo, base) & set().union(*(c.ids for c in own_work(repo, base, refs, {}, set(), lambda *_: False)))
    return held - finished(repo, refs, held)


def own_work(repo: str, base: str, refs: list[str], flips: dict[str, str], landed: set[str],
             needs: Callable[[str, str], bool]) -> list[Commit]:
    """The branch's own (first-parent) commits, newest first; a merge counts as what it changed here. `needs(sha, path)`
    says whether a change needs a review; `flips` is slice id -> the commit that flipped it. What is on a default branch
    (`refs`) was reviewed there and counts as nothing: its commits, a merge of only those, and slices that `landed`."""
    rows = dict(jig_commits(repo, base, first_parent=True))
    log = git(repo, "log", "--first-parent", "-m", "--no-renames", "--name-only", "--format=%x00%H %P", f"{base}..HEAD") or ""
    own = set((git(repo, "rev-list", "HEAD", "--not", *refs) or "").splitlines())
    out, gone = [], set()
    for entry in log.split("\x00")[1:]:
        head, _, files = entry.partition("\n")
        sha, *parents = head.split()
        ids = frozenset(_ids(rows.get(sha, [])))
        flipped = {sid for sid, flip in flips.items() if flip == sha}
        gone |= flipped & landed
        if ids and ids <= gone or sha not in own or len(parents) > 1 and not own & set(parents[1:]):
            out.append(Commit(sha, frozenset(), frozenset(), frozenset()))
            continue
        paths = frozenset(f for f in map(unquote, files.splitlines()) if f and needs(sha, f))
        out.append(Commit(sha, ids, paths, (ids if paths else frozenset()) | flipped))
    return out


def unheld(work: list[Commit], waits: set[str], unnamed: bool = False) -> list[Commit]:
    """The commits that need a review now: they change something that does, and name work that is not on hold, or none
    (`unnamed`: as if those named held work)."""
    return [c for c in work if c.paths and not (c.ids <= waits and (c.ids or unnamed))]
