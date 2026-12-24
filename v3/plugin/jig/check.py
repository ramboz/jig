"""jig check: refuse code changes that lack execution proof or a valid review."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
from collections.abc import Callable
from pathlib import Path

from . import gitx, teeth
from .gitx import NoBase, base_note, base_tip, bug_commits, changed_files, git, names, read_pin, resolve_base, routine, trailer_values, trailers, unquote
from .progress import QUIET, Progress
from .projects import Projects, code_rule, listed, to_check
from .reasons import GAPS, Block
from .scan import ALLOW_FILE, parse_allow, scan_hit
from .spec import RENAME, REPO, frontmatter, landed, log_flips, repos, status_at

REVIEW_RE = re.compile(r"^(\S+) tree:([0-9a-f]{7,64}) (\S+) covers:(\S+)$")
STATUS_LINE = re.compile(r"^(status:[ \t]*)[A-Za-z_]+([ \t\r]*)$")
WORD = "\u2026"  # stands for a status word: `ordinary_file` gives one character below 256 per byte, so no file holds it
CI_JOB = ".github/workflows/jig-check.yml"
BOARD_ROW = re.compile(r"^(\| \[[^\]|]+\]\([^)|]+/spec\.md\) \|[^|]*\| )(?:\*\*[A-Za-z_]+\*\*|[A-Za-z_]+)( \|[^|]*\|)$")
SCAN_FLAGS = ("-U0", "--no-textconv", "--no-ext-diff", "--text", "--no-color",  # the commit hook and `jig check` read the same diff
              "--no-renames")  # a moved file is read whole: its old name may be one the scan skips (B-renamed-secret)


def _without_status(text: str) -> str:
    """`text` with the one word of each frontmatter `status:` line swapped for `WORD`."""
    lines = text.split("\n")
    marks = [i for i, ln in enumerate(lines) if ln.strip(" \t\r") == "---"]
    if len(marks) > 1 and marks[0] == 0:
        lines[:marks[1]] = [STATUS_LINE.sub(rf"\1{WORD}\2", ln) for ln in lines[:marks[1]]]
    return "\n".join(lines)


def _without_cells(text: str) -> str:
    """The same for the status word of each board row."""
    return "\n".join(BOARD_ROW.sub(rf"\1{WORD}\2", ln) for ln in text.split("\n"))


def _status_only(repo: str, a: str, b: str, path: str, specs: tuple[str, ...]) -> bool:
    """True when `path` is the same ordinary file in `a` and `b`, byte for byte, but for the word after a spec's `status:` or in
    v2's status board, which a done flip regenerates (spec 136). `specs` are the projects' `specs/` folders."""
    if not (path.startswith(specs) and path.endswith(".md")):
        return False
    old, new = gitx.ordinary_file(repo, a, path), gitx.ordinary_file(repo, b, path)
    if old is None or new is None or old[0] != new[0]:
        return False
    a, b = _without_status(old[1]), _without_status(new[1])
    return a == b or (path in {f"{s}README.md" for s in specs} and _without_cells(a) == _without_cells(b))


def _review_commit_for_tree(repo: str, base: str, tree: str) -> str | None:
    """The newest commit with the reviewed tree, no newer than the one that records the review: a later one may have dropped the base's work."""
    recorded = False
    for row in (git(repo, "log", "--first-parent", "--format=%H %T%x01%B%x00", f"{base}..HEAD", "--") or "").split("\x00"):
        ids, _, msg = row.strip("\n").partition("\x01")
        recorded = recorded or any(ln.startswith("Jig-Review:") for ln in gitx._closing_trailers(msg))
        sha, _, tr = ids.partition(" ")
        if recorded and tr.startswith(tree):
            return sha
    return None


def _changed_since_review(repo: str, base: str, tip: str | None, reviewed: str, specs: tuple[str, ...]) -> str | None:
    """What this branch's own commits did since the `reviewed` one that needs a new review: anything but a status change, or a
    merge that git makes the same way with no conflict (spec 154). Code or document does not matter: a merge can turn one into the other."""
    own = gitx.own_commits(repo, reviewed, base, tip)
    if own is None:
        return "git cannot list the commits since the review"
    if git(repo, "rev-list", "--merges", "--count", f"{reviewed}..HEAD", "--") == "0" and \
            git(repo, "rev-parse", f"{reviewed}^{{tree}}") == git(repo, "rev-parse", "HEAD^{tree}"):
        return None  # the reviewed tree again, with no merge since, landed or not: after one, it undoes what the base brought in
    for sha, *parents in own:
        redone = gitx.remerge(repo, *parents) if len(parents) == 2 else (parents[0], []) if len(parents) == 1 else None
        if redone is None:
            return f"git cannot show what commit {sha[:12]} changed"
        before, conflicts = redone
        changed = names(repo, "diff", "--name-only", "--no-renames", "--ignore-submodules=none", before, sha)
        if changed is None:
            return f"git cannot show what commit {sha[:12]} changed"
        if conflicts:
            return f"commit {sha[:12]} merged with a conflict in {conflicts[0] or 'a folder'}"
        if path := next((p for p in changed if not _status_only(repo, before, sha, p, specs)), None):
            return f"commit {sha[:12]} changed {path}"
    return None


def _check_review(repo: str, base: str, tip: str | None, tr: dict[str, str], required: set[str], specs: tuple[str, ...]) -> None:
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
    reviewed = _review_commit_for_tree(repo, base, tree)
    if not reviewed:  # what a fresh clone can check (spec 145)
        raise Block("REVIEW_STALE", f"no commit on this branch has the reviewed tree {tree[:12]}, so no other clone can check the review; "
                    "commit the status flip on top instead of amending the reviewed commit, and record the review on a tree a commit keeps")
    if why := _changed_since_review(repo, base, tip, reviewed, specs):
        raise Block("REVIEW_STALE", f"review covered tree {tree[:12]}, HEAD tree is {head_tree[:12]}: {why}")
    if missing := required - set(covers.split(",")):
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
            path = unquote(line[4:].split("\t")[0]).removeprefix("b/")
        elif line.startswith("@@"):
            header = False
        elif not header and line.startswith("+"):
            out.setdefault(path, []).append(line[1:])
    return {p: "\n".join(v) for p, v in out.items()}


def _patch(repo: str, *args: str) -> str | None:
    """Return a diff as text, or None if git fails; force text mode and decode lossily."""
    r = gitx.run(repo, *args, "--")
    if r.returncode != 0:
        return None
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
        owner = Path(owner_allow_path()).read_text(errors="surrogateescape")
    except OSError:
        owner = ""
    at_base = git(repo, "show", f"{base}:{ALLOW_FILE}", "--") if base and _trunk_base(repo, base, explicit) else None
    return parse_allow(owner) | parse_allow(at_base)


def _committed_secret(repo: str, base: str, allow: frozenset) -> tuple[str, str, str] | None:
    """Return first secret hit in commit history or net diff since base."""
    for patch in (_patch(repo, "log", "-p", "-m", *SCAN_FLAGS, "--format=", f"{base}..HEAD"),
                  _patch(repo, "diff", *SCAN_FLAGS, base, "HEAD")):
        if patch is None:
            raise Block("NO_BASE", f"git cannot show the changes since the base {base[:12]}, so nothing was scanned for secrets")
        for path, text in _added_by_path(patch).items():
            if hit := scan_hit(text, path, allow):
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
        return (row[0], row[1], row[2]) if isinstance(row, list) and len(row) == 3 else None
    with progress.step("secret scan"):
        hit = _committed_secret(repo, base, allow)
    cache[key] = [hit[0], hit[1], hit[2]] if hit else []
    while len(cache) > 64:
        cache.pop(next(iter(cache)))
    _write_cache(path, cache)
    return hit


def _all_mine(repo: str, base: str) -> bool:
    """Every commit since the base is by this git user and on no other branch: there is nobody else's work to leave out."""
    branch, me = git(repo, "branch", "--show-current") or "", git(repo, "config", "user.email")
    rev = ("rev-list", "--count", "HEAD", "--not", base)
    return git(repo, *rev, "--") == git(repo, *rev, "-F", f"--committer=<{me}>", f"--exclude={branch}", "--branches",
                                  f"--exclude=*/{branch}", "--remotes", "--")


def _pin_note(repo: str, secret: bool = False) -> str:
    """Optional note for choosing an earlier base when range may include prior work."""
    pin = read_pin(repo)
    if not os.environ.get("JIG_BASE") and pin and pin[1] != (git(repo, "branch", "--show-current") or ""):
        if secret or _all_mine(repo, resolve_base(repo)):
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


def check(repo: str, mode: str = "pr", base_ref: str | None = None, progress: Progress = QUIET, gaps: list | None = None,
          deferred: list | None = None) -> None:
    """Raise Block when the work is not proven. mode is 'turn', 'pr', or 'secrets': only what the Stop hook refuses with a user present.
    With a `gaps` list, what a user may accept is added to it and the check goes on, so a gap never hides a refusal (spec 152).
    With a `deferred` list (the unattended Stop hook), no Jig-Teeth command runs: each bug it would prove is added there,
    and CI's --pr proves it. The command is the commit author's text, and a hook runs outside the host's permissions."""
    def noted(b: Block) -> Block:
        # these two do not depend on what is in the range
        if mode == "pr" or base_ref or b.code in ("NO_BASE", "UNCOMMITTED"):
            return b
        note = _pin_note(repo, b.code == "SECRET_COMMITTED")
        return b if any(note in g.detail for g in gaps or ()) else Block(b.code, b.detail + note)  # said once

    def gap(b: Block) -> None:
        if gaps is None or b.code not in GAPS:
            raise b
        gaps.append(noted(b))
    try:
        _check(repo, mode, base_ref, progress, gap, gaps is not None, deferred)
    except Block as b:
        raise noted(b) from b


def lost_tests(repo: str, base_ref: str | None = None) -> list[str]:
    """The base's test files that this branch deleted, took a line from, or moved to where no test is looked for (spec 156-02)."""
    try:
        start = resolve_base(repo, base_ref)
    except NoBase:
        return []
    for tip in gitx.base_branch(repo, base_tip(repo, base_ref)):  # what a merge of the base branch brought in is not this work's
        fork = git(repo, "merge-base", "HEAD", tip)
        if fork and git(repo, "merge-base", "--is-ancestor", start, fork) is not None:
            start = fork
        elif fork:  # the base is a commit of this branch: compare with git's own merge of the two; before 2.38 with the base
            start = (gitx.remerge(repo, start, fork) or (start,))[0]
    diff = ("diff-tree", "-r", "-M", "--ignore-submodules=none")  # unlike `diff`, it reads few diff.* settings: renameLimit, not relative or renames
    deleted = set(names(repo, *diff, "--name-only", "--diff-filter=D", start, "HEAD") or ())
    found, rows = [], iter(names(repo, *diff, "--numstat", start, "HEAD") or ())
    for row in rows:
        _, gone, path = row.split("\t", 2)
        old, new = (path, path) if path else (next(rows), next(rows))  # a rename: its two paths follow
        if not teeth.TEST_FILE_RE.search(old):
            continue
        if gone == "-":  # binary, no lines to count: compare the content, where None is a file the start does not have
            was = git(repo, "rev-parse", "--verify", "-q", f"{start}:{old}")
            gone = "0" if was in (None, git(repo, "rev-parse", "--verify", "-q", f"HEAD:{new}")) else "all"
        if new in deleted:
            found.append(f"{old} (deleted)")
        elif gone != "0" or not teeth.TEST_FILE_RE.search(new):
            found.append(old if old == new else f"{old} (moved to {new})")
    return found


def _this_repo(repo: str) -> str:
    """This repo as host/owner/name, lowercased: GITHUB_REPOSITORY on GITHUB_SERVER_URL's host, else the origin URL."""
    gh, scheme = os.environ.get("GITHUB_REPOSITORY"), re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)
    url = f"{(os.environ.get('GITHUB_SERVER_URL') or 'https://github.com').rstrip('/')}/{gh}" if gh else git(repo, "remote", "get-url", "origin") or ""
    head, sep, rest = scheme.sub("", url).partition("/")  # user@host:port after a scheme; scp's user@host:owner without
    head = re.sub(r":\d*$" if scheme.match(url) else "$^", "", head.rsplit("@", 1)[-1]).replace(":", "/")
    return (head + sep + rest).rstrip("/").removesuffix(".git").rstrip("/").lower()


def _near(unknown: set, ids) -> str:
    """Where a project's name was left out of an id, or not needed: what to write instead."""
    near = sorted(i for i in ids if i and i.rpartition("/")[2] in {u.rpartition("/")[2] for u in unknown})
    return f"; write {' or '.join(near)}" if near else ""


def _workspace_ids(repo: str, unknown: set, mode: str, progress: Progress) -> set:
    """`unknown` when no workspace is set, else the empty set: each id names a workspace slice for this repo (spec 147)."""
    ws = os.environ.get("JIG_WORKSPACE") or git(repo, "config", "jig.workspace")
    if not ws:
        return unknown
    ws = os.path.realpath(os.path.join(git(repo, "rev-parse", "--show-toplevel") or repo, os.path.expanduser(ws)))
    top = git(ws, "rev-parse", "--show-toplevel") if os.path.isdir(ws) else None  # a plain folder would find the repo around it
    ref = next((r for r in ("origin/HEAD", "HEAD") if git(ws, "rev-parse", "--verify", "-q", f"{r}^{{commit}}")), None) \
        if top and os.path.realpath(top) == ws else None  # git data only: rev-parse, ls-tree, cat-file run nothing
    if not ref and mode == "pr":
        raise Block("WORKSPACE_MISSING", f"the workspace {ws} (JIG_WORKSPACE or git config jig.workspace) is not a git checkout")
    if not ref:
        progress.note(f"workspace {ws} is not a git checkout; Jig-Spec {', '.join(sorted(unknown))} accepted here unchecked")
        return set()
    try:
        projects = Projects(listed(ws, ref))
    except Block as b:
        raise Block(b.code, f"in the workspace {ws}, {b.detail}") from b
    paths = {projects.slice_id(p): p for p in names(ws, "ls-tree", "-r", "--full-tree", "--name-only", ref, *projects.specs()) or ()}
    this = _this_repo(repo)
    for sid in sorted(unknown & paths.keys()):
        rs = repos(frontmatter(git(ws, "cat-file", "blob", f"{ref}:{paths[sid]}") or "") or {}) or []
        if not any(REPO.fullmatch(r) and f"/{this}".endswith(f"/{r}") for r in rs):
            raise Block("NO_SUBJECT", f"workspace slice {sid} names repos {', '.join(rs) or 'none: it is for the workspace only'}, "
                        f"not this repo ({this or 'unknown: no GITHUB_REPOSITORY and no origin remote'})")
    if unknown - paths.keys():
        raise Block("NO_SUBJECT", f"Jig-Spec names no slice file at HEAD or at the workspace's {ref}: {', '.join(sorted(unknown - paths.keys()))}"
                    f"{_near(unknown - paths.keys(), paths)}. "
                    f"A slice not yet on the workspace's default branch is not found: merge it there, then fetch the workspace ({ws})")
    return set()


def _new_code_parent(repo: str, base: str, fix: str, is_code: Callable[[str], bool]) -> str | None:
    """Spec 146-01: the fix's parent, when it changes only tests and code the base lacks, so its bug cannot be red there.
    Computed from history, never from the trailer; the PR cannot change the PR base."""
    parent = git(repo, "rev-parse", "--verify", "-q", f"{fix}^1")
    if not parent or parent == base:
        return None
    fixed = names(repo, "diff", "--name-only", "--no-renames", parent, fix)  # -z: a quoted name reads as absent
    fixed = [p for p in fixed if not teeth.TEST_FILE_RE.search(p)] if fixed is not None else []
    copied = set(teeth._overlay(repo, parent))
    # The legs differ only by parent..worktree (untracked too) minus the copies: none of it may be code the base
    # has, or placing the trailer would choose the base (a later commit could fix, or restore, old code).
    later = [p for p in changed_files(repo, parent) or () if is_code(p) and p not in copied]
    if not fixed or any(git(repo, "rev-parse", "--verify", "-q", f"{base}:{p}") for p in fixed + later):  # sees gitlinks
        return None
    return parent


def _routine_repeat(repo: str, bugs: list, i: int, is_code: Callable[[str], bool]) -> bool:
    """A Jig-Bug commit with no teeth that repeats ids an older commit with teeth carries, and changes no code but
    routine bumps (a release or review commit, as this repo's c71ea36): no proof of its own. Stretches stay per commit."""
    sha, ids, _ = bugs[i]
    if not any(set(ids) <= set(o[1]) and o[2] for o in bugs[i + 1:]):
        return False
    paths = names(repo, "diff", "--name-only", "--no-renames", f"{sha}^1", sha)
    return paths is not None and all(not is_code(p) or routine(repo, f"{sha}^1", p, sha) for p in paths)


def _check(repo: str, mode: str, base_ref: str | None, progress: Progress, gap: Callable[[Block], None], soft: bool,
           deferred: list | None = None) -> None:
    try:  # raised, never a gap: without a base nothing was scanned for secrets
        base = resolve_base(repo, base_ref)
    except NoBase as e:
        raise Block("NO_BASE", f"{e}; set JIG_BASE=<sha> or run `jig base <sha>`") from e
    progress.note(f"base {base[:12]}")
    if mode != "pr" and os.environ.get("JIG_SECRET_SCAN_APPROVED") == "1":
        progress.note("secret scan: skipped (JIG_SECRET_SCAN_APPROVED=1)")
    else:
        if leaked := _committed_secret_cached(repo, base, bool(base_ref), progress):
            rule, path, d = leaked
            raise Block("SECRET_COMMITTED", f"a commit since the base contains a secret ({rule} in {path}); rewrite it "
                        "(`git reset --soft <base>`, remove the secret, recommit) and rotate the credential. "
                        f"If the owner has reviewed it as a false positive, the owner adds `{path} | {rule} | {d} | <why>` "
                        f"to {owner_allow_path()} (or to {ALLOW_FILE} on the base branch). Entries added on this branch do not count")
    if mode == "secrets":
        return
    if not base_ref and base_note(repo) == "own-copy":  # the secret scan above still covers what is not pushed
        own_copy = Block("NO_BASE", "the only branch to compare against is this branch's own pushed copy, which holds the work "
                         "to check; run `jig base <sha>` with the commit this work started from")
        if mode == "pr":
            raise own_copy  # what is pushed was not scanned, so a pass would say too much
        return gap(own_copy)
    tip = base_tip(repo, base_ref) if mode == "pr" else None
    projects, is_code = to_check(repo, base, tip), code_rule(repo, base, "HEAD")
    for folder in projects.folders.values():
        if folder not in ("docs", ".") and git(repo, "rev-parse", "--verify", "-q", f"HEAD:{folder}") is None:
            progress.note(f"nothing is at HEAD in {folder}, which .jig/projects lists there or on the base. If it moved, list its new folder")
    loose = changed_files(repo, "HEAD") if mode == "turn" else []
    changed = names(repo, "diff", "--name-only", "--no-renames", "--ignore-submodules=none", base, "HEAD")
    if loose is None or changed is None:  # raised, never a gap: no answer is not "nothing changed"
        raise Block("NO_BASE", f"git cannot list what changed since {base[:12] if changed is None else 'HEAD'}, so nothing was checked")
    dirty = [p for p in loose if is_code(p)]
    committed = [p for p in changed if is_code(p) and not routine(repo, base, p)]  # a rename is its deletion and its addition
    if dirty:
        gap(Block("UNCOMMITTED", f"uncommitted code changes: {', '.join(dirty[:5])}"))
    shas: dict = {}
    theirs = gitx.base_branch(repo, base_tip(repo, base_ref))
    local_flips = log_flips(repo, base, projects, shas, theirs)
    refs = [r for r in ([tip] if tip else [base, "origin/HEAD", "origin/main", "origin/master", "main", "master"]) if git(repo, "merge-base", "--is-ancestor", "HEAD", r) is None]
    done = {s for s, p in local_flips.items() if any(status_at(repo, r, p) == "done" and landed(repo, r, shas[s], is_code) for r in refs)}  # own work a squash landed (144)
    for sid, path in (local_flips if tip else {}).items():
        if sid not in done and status_at(repo, tip, path) == "done":
            gap(Block("SLICE_ALREADY_DONE", f"slice {sid} is already done on {base_ref}; rebase onto {base_ref} "
                      "or start a fresh branch, and drop the commit that flips it"))
    if not committed and not local_flips:
        progress.note("nothing to check: no code change and no slice flipped to done since the base")
        return
    whys = gitx.trivial_commits(repo, base, is_code)[0]
    own = gitx.own_base(repo, base, base_tip(repo, base_ref))
    bare = gitx.trivial_commits(repo, own, is_code)[1]
    if whys and not bare and not {"Jig-Bug", "Jig-Spec"} & set(trailers(repo, own)) and not log_flips(repo, own, projects, None, theirs):
        progress.note(f"labelled trivial, so no teeth or review: {'; '.join(whys)}")
        return
    tr = trailers(repo, base, first_parent=True)
    bugs = bug_commits(repo, base)
    specs = set(trailer_values(repo, base, "Jig-Spec", first_parent=True))
    if not bugs and not specs and not local_flips:
        where = f" ({', '.join(bare[:5])})" if bare else ""
        gap(Block("NO_SUBJECT", f"work changed without a Jig-Bug or Jig-Spec trailer{where}. A trivial change (typo, copy, colour, "
                  "spacing) needs neither: end each such commit's message with `Jig-Trivial: <why>` (squash to relabel an older one)"))
    ids = {projects.slice_id(p) for p in names(repo, "ls-tree", "-r", "--full-tree", "--name-only", "HEAD") or ()} - {None}
    unnamed = {s for s, p in local_flips.items() if s == p or s not in specs}  # a path as id: no trailer can name that file
    if unnamed:
        hint = f". {RENAME}" if unnamed & set(local_flips.values()) else _near(specs - ids, ids)
        merged = sorted(s for s in unnamed if shas[s] not in (git(repo, "rev-list", "--first-parent", "HEAD", "--not", base, "--") or "").split())
        hint += (f". {', '.join(merged)} came in with a merged branch: put the trailer and a review on a commit of this one"
                 + ("; if it was finished on the branch this one started from, run `jig base <that branch>` instead" if mode == "turn" else "")) if merged else ""
        gap(Block("NO_SUBJECT", f"slice(s) flipped to done without a Jig-Spec trailer: {', '.join(sorted(unnamed))}{hint}"))
    try:
        if unknown := (_workspace_ids(repo, specs - ids, mode, progress) if specs - ids else set()):
            raise Block("NO_SUBJECT", f"Jig-Spec names no slice file at HEAD: {', '.join(sorted(unknown))}{_near(unknown, ids)}")
    except Block as b:
        gap(b)
    todo = [i for i, b in enumerate(bugs) if b[2] is not None or not _routine_repeat(repo, bugs, i, is_code)]
    for i in todo if mode == "pr" else todo[:1]:  # --turn: the hook's time covers one proof
        sha, ids, raw = bugs[i]
        bug, lo = ", ".join(ids), bugs[i + 1][0] if i + 1 < len(bugs) else base  # its stretch: lo..hi, its test changes there
        own = (names(repo, "diff", "--name-only", "--no-renames", lo, f"{bugs[i - 1][0]}^1" if i else "HEAD") or []) if len(bugs) > 1 else None
        if raw is None:
            gap(Block("TEETH_MISSING", f"no Jig-Teeth trailer for {bug} ({sha[:12]})"))
            continue
        m = re.match(r"base:\S+ cmd:(.+)$", raw)
        try:
            argv = shlex.split(m.group(1)) if m else []
        except ValueError:
            argv = []
        if not argv:
            gap(Block("TRAILER_MALFORMED", f"Jig-Teeth does not match 'base:<sha> cmd:<command>': {raw!r}"))
            continue
        if deferred is not None and mode != "pr":  # B-unattended-stop-runs-trailer-command: only what runs nothing
            try:
                teeth.names_a_test(repo, base, argv, own)
                deferred.append(bug)
            except Block as b:
                gap(b)
            continue
        new = (lambda s=sha: _new_code_parent(repo, base, s, is_code)) if mode == "pr" else None
        try:
            teeth.prove(repo, base, argv, tip, progress, new, own, soft)  # trailer base is ignored, as in the fallback
        except Block as b:
            gap(Block(b.code, f"{b.detail} ({bug})" if len(bugs) > 1 else b.detail))
    try:
        _check_review(repo, base, base_tip(repo, base_ref), tr, (specs | set(local_flips) | {x for b in bugs for x in b[1]}) - done, projects.specs())
    except Block as b:
        if soft and b.code == "TRAILER_MALFORMED" and re.match(r"\s*fail", tr["Jig-Review"], re.I):
            raise Block("REVIEW_VERDICT", f"the review did not pass: {tr['Jig-Review']!r}") from b
        gap(b)
