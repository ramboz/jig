"""jig check: refuse code changes that lack execution proof or a valid review."""
from __future__ import annotations

import os
import re
import shlex
import subprocess

from . import teeth
from .gitx import NoBase, base_tip, changed_files, git, is_code, resolve_base, trailer_values, trailers
from .spec import done_flips, log_flips, slice_id, status_at
from .reasons import Block
from .scan import scan_text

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


def _check_review(repo: str, tr: dict[str, str], required: set[str]) -> None:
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
    missing = required - set(covers.split(","))
    if missing:
        raise Block("REVIEW_COVERS", f"review covers {covers!r}, missing {', '.join(sorted(missing))}")


def _added_by_path(patch: str) -> dict[str, str]:
    """Added lines of a unified diff, grouped by new path.

    `+++ ` is a file header only between `diff --git` and that file's first `@@`;
    anywhere else it is just an added line that starts with `++ `.
    """
    out: dict[str, list[str]] = {}
    path, header = "", False
    for line in patch.split("\n"):  # git ends lines at \n only; splitlines() also splits on \r, \x1c and more
        if line.startswith("diff --git "):
            header = True
        elif header and line.startswith("+++ "):
            path = line[4:].split("\t")[0].removeprefix("b/")
        elif line.startswith("@@"):
            header = False
        elif not header and line.startswith("+"):
            out.setdefault(path, []).append(line[1:])
    return {p: "\n".join(v) for p, v in out.items()}


def _patch(repo: str, *args: str) -> str:
    """A diff as text with every file treated as text. A file git calls binary (a
    `-diff` attribute, a NUL byte) must not hide what was committed. NULs are dropped
    so UTF-16 content scans as the ASCII it spells; other bytes decode lossily."""
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if r.returncode != 0:
        return ""
    return r.stdout.replace(b"\x00", b"").decode("utf-8", "replace")


def _committed_secret(repo: str, base: str) -> str | None:
    """First secret in what was actually committed over base..HEAD, or None.

    Deterministic backstop for the pre-execution commit scan, which cannot see a
    file the same command creates, `git -C`, pathspec forms or anything else a
    shell command can do before it commits. Scans every commit's added lines (so a
    secret removed in a later commit is still caught: it stays in history, and merge
    commits are diffed against each parent) and the net diff (so merge results are
    covered). Content is scanned as text even if git would call it binary; a binary
    blob with no readable secret pattern passes, since there is nothing to match.
    """
    flags = ("-U0", "--no-textconv", "--no-ext-diff", "--text", "--no-color")
    for patch in (_patch(repo, "log", "-p", "-m", *flags, "--format=", f"{base}..HEAD"),
                  _patch(repo, "diff", *flags, base, "HEAD")):
        for path, text in _added_by_path(patch).items():
            rule = scan_text(text, path)
            if rule:
                return f"{rule} in {path}"
    return None


def check(repo: str, mode: str = "pr", base_ref: str | None = None) -> None:
    """Raise Block when the work is not proven. mode is 'turn' or 'pr'."""
    try:
        base = resolve_base(repo, base_ref)
    except NoBase as e:
        raise Block("NO_BASE", f"{e}; set JIG_BASE=<sha> or `git config jig.base <sha>`")
    if mode == "pr" or os.environ.get("JIG_SECRET_SCAN_APPROVED") != "1":
        leaked = _committed_secret(repo, base)
        if leaked:
            raise Block("SECRET_COMMITTED", f"a commit since the base contains a secret ({leaked}); rewrite it "
                        "(`git reset --soft <base>`, remove the secret, recommit) and rotate the credential")
    dirty = [p for p in changed_files(repo, "HEAD") if is_code(p)]
    committed = [p for p in (git(repo, "diff", "--name-only", base, "HEAD") or "").splitlines() if is_code(p)]
    if mode == "turn" and dirty:
        raise Block("UNCOMMITTED", f"uncommitted code changes: {', '.join(dirty[:5])}")
    flipped = done_flips(repo, base)
    tip = base_tip(repo, base_ref) if mode == "pr" else None
    for sid, path in ({**flipped, **log_flips(repo, base)} if tip else {}).items():
        if status_at(repo, tip, path) == "done":
            raise Block("SLICE_ALREADY_DONE", f"slice {sid} is already done on {base_ref}; rebase onto {base_ref} "
                        "or start a fresh branch, and drop the commit that flips it")
    if not committed and not flipped:
        return
    tr = trailers(repo, base)
    bug = tr.get("Jig-Bug")
    specs = set(trailer_values(repo, base, "Jig-Spec"))
    if not bug and not specs:
        raise Block("NO_SUBJECT", "work changed without a Jig-Bug or Jig-Spec trailer")
    unnamed = set(flipped) - specs
    if unnamed:
        raise Block("NO_SUBJECT", f"slice(s) flipped to done without a Jig-Spec trailer: {', '.join(sorted(unnamed))}")
    ids = {slice_id(p) for p in (git(repo, "ls-tree", "-r", "--name-only", "HEAD") or "").splitlines()}
    unknown = specs - ids
    if unknown:
        raise Block("NO_SUBJECT", f"Jig-Spec names no slice file at HEAD: {', '.join(sorted(unknown))}")
    if bug:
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
        teeth.prove(repo, base, argv, tip)  # trailer base is ignored on purpose
    _check_review(repo, tr, specs | set(flipped) | ({bug} if bug else set()))
