"""jig check: refuse code changes that lack execution proof or a valid review."""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import re
import shlex
import subprocess
from pathlib import Path

from . import teeth
from .gitx import NoBase, base_note, base_tip, changed_files, git, is_code, read_pin, resolve_base, trailer_values, trailers
from .progress import QUIET, Progress
from .reasons import Block
from .scan import ALLOW_FILE, parse_allow, scan_hit
from .spec import log_flips, slice_id, status_at

REVIEW_RE = re.compile(r"^(\S+) tree:([0-9a-f]{7,64}) (\S+) covers:(\S+)$")
STATUS_LINE = re.compile(r"^status:")
BOARD = "docs/specs/README.md"  # v2's generated status board; a done flip regenerates it (spec 136)
BOARD_ROW = re.compile(r"^(\| \[[^\]|]+\]\([^)|]+/spec\.md\) \|[^|]*\| )(?:\*\*[A-Za-z_]+\*\*|[A-Za-z_]+)( \|[^|]*\|)$")
SECTION_HEAD_RE = re.compile(r"^#+\s")
REVIEW_GONE = (". The reviewed commit is not on this branch (an amend, rebase or squash after the review drops it, or the id is wrong), so "
               "a fresh clone such as CI cannot see what changed since. If this work is already merged, run `jig base <ref it was merged "
               "into>`. If only a status or docs outside docs/specs changed, and nothing was removed on purpose (such as a secret), put "
               "the commit back, which changes no file: `git merge -s ours --no-edit {}` (`git log -g --format='%h %T'` lists it in the "
               "clone that made it). Otherwise review again")
DEVIATION_HEAD_RE = re.compile(r"^(?:#+\s*deviation(?:\s+log)?\b|\*\*deviation(?:\s+log)?\b)", re.I)


def _without_status(text: str) -> str:
    """Drop `status:` lines from the frontmatter block only."""
    lines = text.split("\n")
    if lines and lines[0] == "---" and "---" in lines[1:]:
        end = lines.index("---", 1)
        lines = [ln for i, ln in enumerate(lines) if not (0 < i < end and STATUS_LINE.match(ln))]
    return "\n".join(lines)


def _board_status_only(old: str, new: str) -> bool:
    """True when only a status word changed inside board rows."""
    a, b = old.split("\n"), new.split("\n")
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        mx, my = BOARD_ROW.match(x), BOARD_ROW.match(y)
        if x != y and not (mx and my and mx.groups() == my.groups()):
            return False
    return True


def _without_deviation(text: str) -> str:
    out: list[str] = []
    in_dev = False
    for line in text.split("\n"):
        if DEVIATION_HEAD_RE.match(line.strip()):
            in_dev = True
            continue
        if in_dev and SECTION_HEAD_RE.match(line):
            in_dev = False
        if not in_dev:
            out.append(line)
    return "\n".join(out)


def _review_ignore_patterns(repo: str) -> tuple[str, ...]:
    cfg = (git(repo, "config", "--get-all", "jig.reviewIgnorePath") or "").splitlines()
    env = [p.strip() for p in (os.environ.get("JIG_REVIEW_IGNORE_PATHS") or "").split(",") if p.strip()]
    return tuple(cfg + env)


def _ignored(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatch(path, pat) for pat in patterns)


def _substantive_spec_doc_change(repo: str, a: str, b: str, path: str) -> bool:
    old, new = git(repo, "show", f"{a}:{path}"), git(repo, "show", f"{b}:{path}")
    if old is None or new is None:
        return True
    ws_old = _without_status(old)
    ws_new = _without_status(new)
    if path == BOARD and _board_status_only(ws_old, ws_new):
        return False
    if ws_old == ws_new:
        return False
    if _without_deviation(ws_old).strip() == _without_deviation(ws_new).strip():
        return False
    return True


def _substantive_path_change(repo: str, a: str, b: str, path: str, patterns: tuple[str, ...]) -> bool:
    if _ignored(path, patterns):
        return False
    if is_code(path):
        return True
    if path.startswith("docs/specs/") and path.endswith(".md"):
        return _substantive_spec_doc_change(repo, a, b, path)
    return False


def _reviewed_commit(repo: str, tree: str, *span: str) -> str | None:
    rows = (r.partition(" ") for r in (git(repo, "log", "--format=%H %T", *span) or "").splitlines())
    return next((sha for sha, _, tr in rows if tr.startswith(tree)), None)


def _review_stale(repo: str, base: str, reviewed_tree: str, head_tree: str) -> bool:
    patterns = _review_ignore_patterns(repo)
    diff_out = git(repo, "diff", "--name-only", reviewed_tree, head_tree)
    if diff_out is None:
        return True
    changed = diff_out.splitlines()
    substantive = [p for p in changed if _substantive_path_change(repo, reviewed_tree, head_tree, p, patterns)]
    if not substantive:
        return False
    code = {p for p in substantive if is_code(p)}
    if not code:
        return True
    reviewed = _reviewed_commit(repo, reviewed_tree, "--first-parent", f"{base}..HEAD")
    if not reviewed:
        return True
    scope = set((git(repo, "diff", "--name-only", base, reviewed) or "").splitlines())
    if code & scope:
        return True
    return bool(git(repo, "rev-list", "-1", "--first-parent", "--no-merges", f"{reviewed}..HEAD"))


def _check_review(repo: str, base: str, tr: dict[str, str], required: set[str]) -> None:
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
    if not head_tree.startswith(tree):
        # This clone still holds a reviewed commit that an amend or rebase dropped from the branch; a fresh one (CI) will not.
        was = _reviewed_commit(repo, tree, "-g", f"refs/heads/{git(repo, 'branch', '--show-current')}")
        dropped = was and not any(_reviewed_commit(repo, tree, span) for span in (f"{base}..HEAD", "HEAD"))  # short one first
        if dropped or _review_stale(repo, base, tree, head_tree):
            gone = dropped or git(repo, "cat-file", "-e", tree) is None
            raise Block("REVIEW_STALE", f"review covered tree {tree[:12]}, HEAD tree is {head_tree[:12]}"
                        + (REVIEW_GONE.format(was or "<reviewed commit>") if gone else ""))
    missing = required - set(covers.split(","))
    if missing:
        need = ", ".join(sorted(required))
        miss = ", ".join(sorted(missing))
        raise Block("REVIEW_COVERS", f"review covers {covers!r}, missing {miss}. Required in this range: {need}")


def _added_by_path(patch: str) -> dict[str, str]:
    """Added lines from a unified diff grouped by path."""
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
    """Return a diff as text; force text mode and decode lossily."""
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True)
    if r.returncode != 0:
        return ""
    return r.stdout.replace(b"\x00", b"").decode("utf-8", "replace")


def owner_allow_path() -> str:
    return os.environ.get("JIG_SECRET_ALLOW_FILE") or os.path.expanduser("~/.jig/secret-allow")


def _cache_path(repo: str) -> Path:
    rel = git(repo, "rev-parse", "--git-path", "jig-secret-scan-cache.json") or ".git/jig-secret-scan-cache.json"
    p = Path(rel)
    return p if p.is_absolute() else Path(repo) / p


def _allow_fingerprint(allow: frozenset) -> str:
    txt = "\n".join(repr(x) for x in sorted(allow, key=repr)).encode()
    return hashlib.sha256(txt).hexdigest()[:16]


def _read_cache(path: Path) -> dict[str, list[str]]:
    try:
        raw = json.loads(path.read_text())
    except Exception:
        return {}
    return raw if isinstance(raw, dict) else {}


def _write_cache(path: Path, cache: dict[str, list[str]]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(cache, separators=(",", ":"), sort_keys=False))
    except OSError:
        pass


def _trunk_base(repo: str, base: str, explicit: bool = False) -> bool:
    """True when the base can be trusted as outside candidate-authored commits."""
    if explicit or os.environ.get("JIG_BASE"):
        return True
    return any(git(repo, "merge-base", "--is-ancestor", base, ref) is not None
               for ref in ("origin/HEAD", "origin/main", "origin/master")
               if git(repo, "rev-parse", "--verify", "-q", ref))


def trusted_allow(repo: str, base: str | None, explicit: bool = False) -> frozenset:
    """Secret approvals from owner file plus base-committed allowlist."""
    try:
        owner = Path(owner_allow_path()).read_text()
    except OSError:
        owner = ""
    at_base = git(repo, "show", f"{base}:{ALLOW_FILE}") if base and _trunk_base(repo, base, explicit) else None
    return parse_allow(owner) | parse_allow(at_base)


def _committed_secret(repo: str, base: str, allow: frozenset) -> tuple[str, str, str] | None:
    """Return first secret hit in commit history or net diff since base."""
    flags = ("-U0", "--no-textconv", "--no-ext-diff", "--text", "--no-color")
    for patch in (_patch(repo, "log", "-p", "-m", *flags, "--format=", f"{base}..HEAD"),
                  _patch(repo, "diff", *flags, base, "HEAD")):
        for path, text in _added_by_path(patch).items():
            hit = scan_hit(text, path, allow)
            if hit:
                return hit[0], path, hit[1]
    return None


def _committed_secret_cached(repo: str, base: str, explicit: bool = False,
                             progress: Progress = QUIET) -> tuple[str, str, str] | None:
    allow = trusted_allow(repo, base, explicit)
    head = git(repo, "rev-parse", "HEAD") or ""
    key = f"{base}:{head}:{_allow_fingerprint(allow)}"
    path = _cache_path(repo)
    cache = _read_cache(path)
    if key in cache:
        progress.note("secret scan: cached")
        row = cache[key]
        if isinstance(row, list) and len(row) == 3:
            return row[0], row[1], row[2]
        return None
    with progress.step("secret scan"):
        hit = _committed_secret(repo, base, allow)
    cache[key] = [hit[0], hit[1], hit[2]] if hit else []
    while len(cache) > 64:
        cache.pop(next(iter(cache)))
    _write_cache(path, cache)
    return hit


def _pin_note(repo: str, secret: bool = False) -> str:
    """Optional note for choosing an earlier base when range may include prior work."""
    pin = read_pin(repo)
    if not os.environ.get("JIG_BASE") and pin and pin[1] != (git(repo, "branch", "--show-current") or ""):
        if secret:
            return ""
        why = "the base was set on " + (f"`{pin[1]}`" if pin[1] else "a detached HEAD")
    elif base_note(repo) == "default":
        why = "the upstream is this branch's own pushed copy and jig took the base from the default branch instead"
    else:
        return ""
    if secret:
        return (f". Note: {why}. If the secret is in a commit from before this branch's work, do not rewrite that commit: "
                "run `jig base <ref this work started from>`")
    return (f". Note: {why}, so this check may include commits from before this branch's work. "
            "To leave them out, run `jig base <ref this work started from>`. To take them in, prove and review them with yours")


def check(repo: str, mode: str = "pr", base_ref: str | None = None, progress: Progress = QUIET) -> None:
    """Raise Block when the work is not proven. mode is 'turn' or 'pr'."""
    try:
        _check(repo, mode, base_ref, progress)
    except Block as b:
        # these two do not depend on what is in the range
        if mode != "turn" or base_ref or b.code in ("NO_BASE", "UNCOMMITTED"):
            raise
        raise Block(b.code, b.detail + _pin_note(repo, b.code == "SECRET_COMMITTED")) from b


def _check(repo: str, mode: str, base_ref: str | None, progress: Progress) -> None:
    try:
        base = resolve_base(repo, base_ref)
    except NoBase as e:
        raise Block("NO_BASE", f"{e}; set JIG_BASE=<sha> or run `jig base <sha>`") from e
    progress.note(f"base {base[:12]}")
    if mode == "turn" and os.environ.get("JIG_SECRET_SCAN_APPROVED") == "1":
        progress.note("secret scan: skipped (JIG_SECRET_SCAN_APPROVED=1)")
    else:
        leaked = _committed_secret_cached(repo, base, bool(base_ref), progress)
        if leaked:
            rule, path, d = leaked
            raise Block("SECRET_COMMITTED", f"a commit since the base contains a secret ({rule} in {path}); rewrite it "
                        "(`git reset --soft <base>`, remove the secret, recommit) and rotate the credential. "
                        f"If the owner has reviewed it as a false positive, the owner adds `{path} | {rule} | {d} | <why>` "
                        f"to {owner_allow_path()} (or to {ALLOW_FILE} on the base branch). Entries added on this branch do not count")
    if not base_ref and base_note(repo) == "own-copy":  # the secret scan above still covers what is not pushed
        raise Block("NO_BASE", "the only branch to compare against is this branch's own pushed copy, which holds the work "
                    "to check; run `jig base <sha>` with the commit this work started from")
    dirty = [p for p in changed_files(repo, "HEAD") if is_code(p)]
    committed = [p for p in (git(repo, "diff", "--name-only", base, "HEAD") or "").splitlines() if is_code(p)]
    if mode == "turn" and dirty:
        raise Block("UNCOMMITTED", f"uncommitted code changes: {', '.join(dirty[:5])}")
    local_flips = log_flips(repo, base)
    tip = base_tip(repo, base_ref) if mode == "pr" else None
    for sid, path in (local_flips if tip else {}).items():
        if status_at(repo, tip, path) == "done":
            raise Block("SLICE_ALREADY_DONE", f"slice {sid} is already done on {base_ref}; rebase onto {base_ref} "
                        "or start a fresh branch, and drop the commit that flips it")
    if not committed and not local_flips:
        progress.note("nothing to check: no code change and no slice flipped to done since the base")
        return
    tr = trailers(repo, base, first_parent=True)
    bug = tr.get("Jig-Bug")
    specs = set(trailer_values(repo, base, "Jig-Spec", first_parent=True))
    if not bug and not specs:
        raise Block("NO_SUBJECT", "work changed without a Jig-Bug or Jig-Spec trailer")
    unnamed = set(local_flips) - specs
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
        teeth.prove(repo, base, argv, tip, progress)  # trailer base is ignored on purpose
    required_flips = set(local_flips)
    _check_review(repo, base, tr, specs | required_flips | ({bug} if bug else set()))
