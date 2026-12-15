"""Git helpers: base resolution and trailer reading."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path


class NoBase(Exception):
    pass


def git(cwd: str, *args: str) -> str | None:
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True)
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def _pin_file(cwd: str) -> Path | None:
    """The pin lives in this worktree's own git directory, so another worktree's session cannot move it."""
    gd = git(cwd, "rev-parse", "--absolute-git-dir")
    return Path(gd) / "jig-base" if gd else None


def read_pin(cwd: str) -> tuple[str, str] | None:
    """The pinned base and the branch it was pinned on ("" for a detached HEAD), or None."""
    f = _pin_file(cwd)
    try:
        sha, _, branch = f.read_text().partition("\n") if f else ("", "", "")
    except OSError:
        return None
    return (sha.strip(), branch.strip()) if sha.strip() else None


def write_pin(cwd: str, sha: str, branch: str) -> bool:
    f = _pin_file(cwd)
    if not f:
        return False
    try:
        f.write_text(f"{sha}\n{branch}\n")
    except OSError:
        return False
    return True


def clear_pin(cwd: str) -> None:
    f = _pin_file(cwd)
    if f:
        f.unlink(missing_ok=True)


def resolve_base(cwd: str, base_ref: str | None = None) -> str:
    """Return the commit the work started from, or raise NoBase.

    Order: explicit ref (CI PR base), JIG_BASE, this worktree's pin (`jig base`), merge-base
    with upstream / default branch. A candidate that is the current branch itself
    is skipped, otherwise a direct commit on main would be compared to itself.
    """
    head = git(cwd, "rev-parse", "HEAD")
    if not head:
        raise NoBase("not a git checkout with commits")
    for ref in (base_ref, os.environ.get("JIG_BASE"), (read_pin(cwd) or ("",))[0]):
        if ref:
            sha = git(cwd, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}")
            if not sha:
                raise NoBase(f"base {ref!r} does not resolve to a commit")
            return git(cwd, "merge-base", sha, head) or sha
    branch = git(cwd, "symbolic-ref", "--short", "-q", "HEAD") or ""
    default = (git(cwd, "symbolic-ref", "--short", "-q", "refs/remotes/origin/HEAD") or "")
    for cand in (git(cwd, "rev-parse", "--abbrev-ref", "@{upstream}"), default,
                 "origin/main", "origin/master", "main", "master"):
        if not cand or cand == branch:
            continue
        mb = git(cwd, "merge-base", cand, head)
        if mb:
            return mb
    raise NoBase("no upstream or default branch to compare against")


def base_tip(cwd: str, base_ref: str | None) -> str | None:
    """Tip commit of the PR base ref, or None. Separate from resolve_base, which gives the merge-base."""
    return git(cwd, "rev-parse", "--verify", "-q", f"{base_ref}^{{commit}}") if base_ref else None


def _closing_trailers(msg: str) -> list[str]:
    """The trailer lines that close a commit message: the run of last paragraphs made only of
    `Key: value` lines, which may be split by blank lines. Prose stops the run, so a `Jig-*:`
    line quoted in the body is not a trailer. The subject paragraph never is. As in git, an
    indented line continues the one above, and `cherry-pick -x`'s note may sit in the block."""
    block: list[str] = []
    for para in reversed(re.split(r"\n\s*\n", msg.strip())[1:]):
        lines = re.sub(r"\n[ \t]+", " ", para).splitlines()
        if not all(re.match(r"[A-Za-z0-9][A-Za-z0-9-]*:|\(cherry picked from commit ", ln) for ln in lines):
            break
        block = lines + block
    return block


def _jig_lines(cwd: str, base: str) -> list[tuple[str, str]]:
    """All `Jig-*:` trailer lines over base..HEAD, newest commit first.

    We parse full commit bodies (`%B`) instead of `%(trailers:only)` so valid
    Jig trailer lines are still seen when users separate them with blank lines
    while editing commit messages.
    """
    out = git(cwd, "log", "--format=%B%x00", f"{base}..HEAD") or ""
    rows: list[tuple[str, str]] = []
    for msg in out.split("\x00"):
        for line in _closing_trailers(msg):
            m = re.match(r"^(Jig-[A-Za-z]+):\s*(.*)$", line.rstrip())
            if m:
                rows.append((m.group(1), m.group(2).strip()))
    return rows


def trailers(cwd: str, base: str) -> dict[str, str]:
    """Newest value of each trailer key over base..HEAD."""
    found: dict[str, str] = {}
    for k, v in _jig_lines(cwd, base):
        if k not in found:
            found[k] = v
    return found


def changed_files(cwd: str, base: str) -> list[str]:
    names = (git(cwd, "diff", "--name-only", base) or "").splitlines()
    names += (git(cwd, "ls-files", "-o", "--exclude-standard") or "").splitlines()
    return list(dict.fromkeys(names))


def is_code(path: str) -> bool:
    return not path.endswith(".md") and not path.startswith("docs/") and path != ".jig/secret-allow"


def trailer_values(cwd: str, base: str, key: str) -> list[str]:
    """Every value of one trailer key over base..HEAD, newest first, comma-split."""
    vals: list[str] = []
    for k, v in _jig_lines(cwd, base):
        if k == key:
            vals += [x.strip() for x in v.split(",") if x.strip()]
    return vals
