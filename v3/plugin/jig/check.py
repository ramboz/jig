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

from . import gitx, teeth
from .gitx import NoBase, base_note, base_tip, bug_commits, changed_files, git, is_code, names, plugin_roots, read_pin, resolve_base, routine, trailer_values, trailers, unquote
from .hold import REVIEW_RE, Commit, finished, held_ids, own_work, trunk, unheld
from .progress import QUIET, Progress
from .reasons import Block
from .scan import ALLOW_FILE, parse_allow, scan_hit
from .spec import REPO, frontmatter, landed, log_flips, repos, slice_id, status_at

STATUS_LINE = re.compile(r"^status:")
CI_JOB = ".github/workflows/jig-check.yml"
BOARD = "docs/specs/README.md"  # v2's generated status board; a done flip regenerates it (spec 136)
BOARD_ROW = re.compile(r"^(\| \[[^\]|]+\]\([^)|]+/spec\.md\) \|[^|]*\| )(?:\*\*[A-Za-z_]+\*\*|[A-Za-z_]+)( \|[^|]*\|)$")
SCAN_FLAGS = ("-U0", "--no-textconv", "--no-ext-diff", "--text", "--no-color")  # the commit hook and `jig check` read the same diff
SECTION_HEAD_RE = re.compile(r"^#+\s")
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


def _substantive_path_change(repo: str, a: str, b: str, path: str, patterns: tuple[str, ...], roots: frozenset) -> bool:
    if _ignored(path, patterns):
        return False
    if is_code(path, roots):
        return True
    if path.startswith("docs/specs/") and path.endswith(".md"):
        return _substantive_spec_doc_change(repo, a, b, path)
    return False


def _review_commit_for_tree(repo: str, base: str, tree: str) -> str | None:
    out = git(repo, "log", "--first-parent", "--format=%H %T", f"{base}..HEAD") or ""
    for row in out.splitlines():
        sha, _, tr = row.partition(" ")
        if tr.startswith(tree):
            return sha
    return None


def _non_merge_count(repo: str, reviewed_commit: str) -> int:
    raw = git(repo, "rev-list", "--count", "--first-parent", "--no-merges", f"{reviewed_commit}..HEAD")
    return int(raw or "0")


def _review_stale(repo: str, base: str, reviewed_tree: str, roots: frozenset = frozenset()) -> bool:
    head_tree = git(repo, "rev-parse", "HEAD^{tree}") or ""
    if head_tree.startswith(reviewed_tree):
        return False
    patterns = _review_ignore_patterns(repo)
    changed = names(repo, "diff", "--name-only", reviewed_tree, head_tree)
    if changed is None:
        return True
    substantive = [p for p in changed if _substantive_path_change(repo, reviewed_tree, head_tree, p, patterns, roots)]
    if not substantive:
        return False
    code = {p for p in substantive if is_code(p, roots)}
    if not code:
        return True
    reviewed = _review_commit_for_tree(repo, base, reviewed_tree)
    if not reviewed:
        return True
    scope = set(names(repo, "diff", "--name-only", base, reviewed) or ())
    if code & scope:
        return True
    return _non_merge_count(repo, reviewed) > 0


def _held_stale(repo: str, reviewed: str, work: list[Commit], rest: list[Commit], ids: set[str], roots: frozenset) -> bool:
    """`_review_stale` beside work on hold (ADR-0082). Stale when a commit after the review needs one of its own, or when
    anything since changed code the reviewed commits changed, or the file of a slice in `ids`."""
    patterns = _review_ignore_patterns(repo)
    changed = {p for p in names(repo, "diff", "--name-only", "--no-renames", reviewed, "HEAD") or ()
               if _substantive_path_change(repo, reviewed, "HEAD", p, patterns, roots)}
    later = {c.sha for c in work[:[c.sha for c in work].index(reviewed)]}
    ours = {p for c in rest for p in c.paths}
    return bool(changed) and (any(c.sha in later for c in rest) or any(p in ours or slice_id(p) in ids for p in changed))


def _review_parts(raw: str) -> tuple[str, ...]:
    m = REVIEW_RE.match(raw.strip())
    if not m:
        raise Block("TRAILER_MALFORMED", f"Jig-Review does not match '<verdict> tree:<sha> <reviewer> covers:<ids>': {raw!r}")
    return m.groups()


def _check_review(repo: str, base: str, tr: dict[str, str], required: set[str], roots: frozenset = frozenset(),
                  waits: set[str] = frozenset(), work: list[Commit] = (), unnamed: bool = False) -> None:
    """Raise Block unless a passing review covers `work`, less what is on hold (`waits`)."""
    rest = unheld(work, waits, unnamed)
    if waits:
        required = (required & set().union(*(c.due for c in work))) - waits
    raw = tr.get("Jig-Review")
    if waits and not rest and not required:
        if raw is not None:
            _review_parts(raw)
        return
    if raw is None:
        what = ", ".join(sorted(required)) or (f"commit {rest[0].sha[:12]}" if rest else "")
        raise Block("REVIEW_MISSING", f"this change{f' ({what})' if what else ''} has not been reviewed yet (no Jig-Review trailer)")
    verdict, tree, _reviewer, covers = _review_parts(raw)
    if verdict != "pass":
        raise Block("REVIEW_VERDICT", f"review verdict is {verdict!r}, not 'pass'")
    head_tree = git(repo, "rev-parse", "HEAD^{tree}") or ""
    reviewed = _review_commit_for_tree(repo, base, tree)
    if not head_tree.startswith(tree) and not reviewed:  # what a fresh clone can check (spec 145)
        raise Block("REVIEW_STALE", f"no commit on this branch has the reviewed tree {tree[:12]}, so no other clone can check the review; "
                    "commit the status flip on top instead of amending the reviewed commit, and record the review on a tree a commit keeps")
    if _held_stale(repo, reviewed, work, rest, set(covers.split(",")) - waits, roots) if waits and reviewed else _review_stale(repo, base, tree, roots):
        raise Block("REVIEW_STALE", f"review covered tree {tree[:12]}, HEAD tree is {head_tree[:12]}")
    missing = required - set(covers.split(","))
    if missing:
        need = ", ".join(sorted(required))
        miss = ", ".join(sorted(missing))
        raise Block("REVIEW_COVERS", f"review covers {covers!r}, missing {miss}. Required in this range: {need}")


def _check_turn_review(repo: str, base: str, tr: dict[str, str], required: set[str], roots: frozenset,
                       work: list[Commit], refs: list[str]) -> set[str]:
    """`_check_review`, with the owner's hold (ADR-0082): the ids on hold, less slices marked `done`, need no review yet.
    Returns those. A block names a way to wait for the owner only when a dry run of it passes."""
    named = set().union(*(c.ids for c in work))
    held, done = held_ids(repo, base) & named, finished(repo, refs, named)
    try:
        _check_review(repo, base, tr, required, roots, held - done, work)
        return held - done
    except Block as b:
        both = ", ".join(sorted(held & done))
        keep = "name its slice in its commit (`Jig-Spec`)" if any(re.fullmatch(r"\d+-\d+", i) for i in held - done) else "amend it into the fix's commit"
        ways = ((held - done, True, f"To keep a tweak on hold, {keep}"),
                (named - done, False,
                 "If the owner wants to try it first, add `Jig-Hold: owner-check` in an empty commit on top"),
                (held if both else set(), False, f"A hold does not cover a slice marked done: set {both} back to `ready` until the review passes"))
        for waits, unnamed, way in ways if b.code in ("REVIEW_MISSING", "REVIEW_STALE") else ():
            try:
                _check_review(repo, base, tr, required, roots, waits, work, unnamed)
            except Block:
                continue
            raise Block(b.code, f"{b.detail}. {way}") from b
        raise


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


def _patch(repo: str, *args: str) -> str:
    """Return a diff as text; force text mode and decode lossily."""
    r = subprocess.run([*gitx.GIT_CMD, "-C", repo, *args], capture_output=True)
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
        owner = Path(owner_allow_path()).read_text(errors="surrogateescape")
    except OSError:
        owner = ""
    at_base = git(repo, "show", f"{base}:{ALLOW_FILE}") if base and _trunk_base(repo, base, explicit) else None
    return parse_allow(owner) | parse_allow(at_base)


def _committed_secret(repo: str, base: str, allow: frozenset) -> tuple[str, str, str] | None:
    """Return first secret hit in commit history or net diff since base."""
    for patch in (_patch(repo, "log", "-p", "-m", *SCAN_FLAGS, "--format=", f"{base}..HEAD"),
                  _patch(repo, "diff", *SCAN_FLAGS, base, "HEAD")):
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
    return git(repo, *rev) == git(repo, *rev, "-F", f"--committer=<{me}>", f"--exclude={branch}", "--branches",
                                  f"--exclude=*/{branch}", "--remotes")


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


def check(repo: str, mode: str = "pr", base_ref: str | None = None, progress: Progress = QUIET) -> set[str]:
    """Raise Block when the work is not proven. mode is 'turn' or 'pr'. Returns the ids whose review is on hold."""
    try:
        return _check(repo, mode, base_ref, progress)
    except Block as b:
        # these two do not depend on what is in the range
        if mode != "turn" or base_ref or b.code in ("NO_BASE", "UNCOMMITTED"):
            raise
        raise Block(b.code, b.detail + _pin_note(repo, b.code == "SECRET_COMMITTED")) from b


def _adoption(repo: str, base: str) -> tuple[str, ...]:
    """What the `adopt` skill installs, while neither it nor a checker is at the base: no trailer fits that commit."""
    m = re.search(r"^\s*JIG_PLUGIN:\s*[\"']?([^\s\"'#]+)", git(repo, "show", f"HEAD:{CI_JOB}") or "", re.M)
    plugin = os.path.normpath(m.group(1)) if m else ""
    here, before, job = (git(repo, "cat-file", "-e", f) is not None
                         for f in (f"HEAD:{plugin}/bin/jig", f"{base}:{plugin}/bin/jig", f"{base}:{CI_JOB}"))
    return (CI_JOB, ".github/CODEOWNERS", f"{plugin}/") if here and not before and not job else ()


def _this_repo(repo: str) -> str:
    """This repo as host/owner/name, lowercased: GITHUB_REPOSITORY on GITHUB_SERVER_URL's host, else the origin URL."""
    gh, scheme = os.environ.get("GITHUB_REPOSITORY"), re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)
    url = f"{(os.environ.get('GITHUB_SERVER_URL') or 'https://github.com').rstrip('/')}/{gh}" if gh else git(repo, "remote", "get-url", "origin") or ""
    head, sep, rest = scheme.sub("", url).partition("/")  # user@host:port after a scheme; scp's user@host:owner without
    head = re.sub(r":\d*$" if scheme.match(url) else "$^", "", head.rsplit("@", 1)[-1]).replace(":", "/")
    return (head + sep + rest).rstrip("/").removesuffix(".git").rstrip("/").lower()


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
        progress.note(f"workspace {ws} is not a git checkout; Jig-Spec {', '.join(sorted(unknown))} accepted here, CI decides")
        return set()
    paths = {slice_id(p): p for p in names(ws, "ls-tree", "-r", "--full-tree", "--name-only", ref, "docs/specs") or ()}
    this = _this_repo(repo)
    for sid in sorted(unknown & paths.keys()):
        rs = repos(frontmatter(git(ws, "cat-file", "blob", f"{ref}:{paths[sid]}") or "") or {}) or []
        if not any(REPO.fullmatch(r) and f"/{this}".endswith(f"/{r}") for r in rs):
            raise Block("NO_SUBJECT", f"workspace slice {sid} names repos {', '.join(rs) or 'none: it is for the workspace only'}, "
                        f"not this repo ({this or 'unknown: no GITHUB_REPOSITORY and no origin remote'})")
    if unknown - paths.keys():
        raise Block("NO_SUBJECT", f"Jig-Spec names no slice file at HEAD or at the workspace's {ref}: {', '.join(sorted(unknown - paths.keys()))}. "
                    f"A slice not yet on the workspace's default branch is not found: merge it there, then fetch the workspace ({ws})")
    return set()


def _new_code_parent(repo: str, base: str, fix: str) -> str | None:
    """Spec 146-01: the fix's parent, when it changes only tests and code the base lacks, so its bug cannot be red there.
    Computed from history, never from the trailer; the PR cannot change the PR base."""
    parent = git(repo, "rev-parse", "--verify", "-q", f"{fix}^1")
    if not parent or parent == base:
        return None
    fixed = names(repo, "diff", "--name-only", "--no-renames", parent, fix)  # -z: a quoted name reads as absent
    fixed = [p for p in fixed if not teeth.TEST_FILE_RE.search(p)] if fixed is not None else []
    roots, copied = plugin_roots(repo, base, "HEAD"), set(teeth._overlay(repo, parent))
    # The legs differ only by parent..worktree (untracked too) minus the copies: none of it may be code the base
    # has, or placing the trailer would choose the base (a later commit could fix, or restore, old code).
    later = [p for p in changed_files(repo, parent) if is_code(p, roots) and p not in copied]
    if not fixed or any(git(repo, "rev-parse", "--verify", "-q", f"{base}:{p}") for p in fixed + later):  # sees gitlinks
        return None
    return parent


def _routine_repeat(repo: str, bugs: list, i: int, roots: frozenset) -> bool:
    """A Jig-Bug commit with no teeth that repeats ids an older commit with teeth carries, and changes no code but
    routine bumps (a release or review commit, as this repo's c71ea36): no proof of its own. Stretches stay per commit."""
    sha, ids, _ = bugs[i]
    if not any(set(ids) <= set(o[1]) and o[2] for o in bugs[i + 1:]):
        return False
    paths = names(repo, "diff", "--name-only", "--no-renames", f"{sha}^1", sha)
    return paths is not None and all(not is_code(p, roots) or routine(repo, f"{sha}^1", p, sha) for p in paths)


def _check(repo: str, mode: str, base_ref: str | None, progress: Progress) -> set[str]:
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
    roots = plugin_roots(repo, base, "HEAD")  # read at both ends: deleting a manifest does not make skills docs
    dirty = [p for p in changed_files(repo, "HEAD") if is_code(p, roots)]
    committed = [p for p in names(repo, "diff", "--name-only", "--no-renames", base, "HEAD") or ()
                 if is_code(p, roots) and not routine(repo, base, p)]  # a rename is its deletion and its addition
    if mode == "turn" and dirty:
        raise Block("UNCOMMITTED", f"uncommitted code changes: {', '.join(dirty[:5])}")
    adopting = _adoption(repo, base) if mode == "turn" else ()
    if any(p.startswith(adopting) for p in committed):
        progress.note("adoption files need no trailer here; their PR still needs the owner's override")
        committed = [p for p in committed if not p.startswith(adopting)]
    shas: dict = {}
    local_flips = log_flips(repo, base, shas)
    tip = base_tip(repo, base_ref) if mode == "pr" else None
    refs = [r for r in ([tip] if tip else [base, "origin/HEAD", "origin/main", "origin/master", "main", "master"]) if git(repo, "merge-base", "--is-ancestor", "HEAD", r) is None]
    done = {s for s, p in local_flips.items() if any(status_at(repo, r, p) == "done" and landed(repo, r, shas[s], roots) for r in refs)}  # own work a squash landed (144)
    for sid, path in (local_flips if tip else {}).items():
        if sid not in done and status_at(repo, tip, path) == "done":
            raise Block("SLICE_ALREADY_DONE", f"slice {sid} is already done on {base_ref}; rebase onto {base_ref} "
                        "or start a fresh branch, and drop the commit that flips it")
    if not committed and not local_flips:
        progress.note("nothing to check: no code change and no slice flipped to done since the base")
        return set()
    def counts(p: str) -> bool:
        return is_code(p, roots) and not p.startswith(adopting)
    whys = gitx.trivial_commits(repo, base, counts)[0]
    own = gitx.own_base(repo, base, base_tip(repo, base_ref))
    bare = gitx.trivial_commits(repo, own, counts)[1]
    if whys and not bare and not {"Jig-Bug", "Jig-Spec"} & set(trailers(repo, own)) and not log_flips(repo, own):
        progress.note(f"labelled trivial, so no teeth or review: {'; '.join(whys)}")
        return set()
    tr = trailers(repo, base, first_parent=True)
    bugs = bug_commits(repo, base)
    specs = set(trailer_values(repo, base, "Jig-Spec", first_parent=True))
    if not bugs and not specs and not local_flips:
        where = f" ({', '.join(bare[:5])})" if bare else ""
        raise Block("NO_SUBJECT", f"work changed without a Jig-Bug or Jig-Spec trailer{where}. A trivial change (typo, copy, colour, "
                    "spacing) needs neither: end each such commit's message with `Jig-Trivial: <why>` (squash to relabel an older one)")
    unnamed = set(local_flips) - specs
    if unnamed:
        raise Block("NO_SUBJECT", f"slice(s) flipped to done without a Jig-Spec trailer: {', '.join(sorted(unnamed))}")
    ids = {slice_id(p) for p in names(repo, "ls-tree", "-r", "--full-tree", "--name-only", "HEAD") or ()}
    unknown = _workspace_ids(repo, specs - ids, mode, progress) if specs - ids else set()
    if unknown:
        raise Block("NO_SUBJECT", f"Jig-Spec names no slice file at HEAD: {', '.join(sorted(unknown))}")
    todo = [i for i, b in enumerate(bugs) if b[2] is not None or not _routine_repeat(repo, bugs, i, roots)]
    for i in todo if mode == "pr" else todo[:1]:  # --turn: the hook's time covers one proof
        sha, ids, raw = bugs[i]
        bug, lo = ", ".join(ids), bugs[i + 1][0] if i + 1 < len(bugs) else base  # its stretch: lo..hi, its test changes there
        own = (names(repo, "diff", "--name-only", "--no-renames", lo, f"{bugs[i - 1][0]}^1" if i else "HEAD") or []) if len(bugs) > 1 else None
        if raw is None:
            raise Block("TEETH_MISSING", f"no Jig-Teeth trailer for {bug} ({sha[:12]})")
        m = re.match(r"base:\S+ cmd:(.+)$", raw)
        try:
            argv = shlex.split(m.group(1)) if m else []
        except ValueError:
            argv = []
        if not argv:
            raise Block("TRAILER_MALFORMED", f"Jig-Teeth does not match 'base:<sha> cmd:<command>': {raw!r}")
        new = (lambda s=sha: _new_code_parent(repo, base, s)) if mode == "pr" else None
        try:
            teeth.prove(repo, base, argv, tip, progress, new, own)  # trailer base is ignored, as in the fallback
        except Block as b:
            raise Block(b.code, f"{b.detail} ({bug})" if len(bugs) > 1 else b.detail) from b
    required = (specs | set(local_flips) | {x for b in bugs for x in b[1]}) - done
    if mode != "turn":  # CI wants the review before the merge, hold or not
        _check_review(repo, base, tr, required, roots)
        return set()
    ignored = _review_ignore_patterns(repo)
    refs = trunk(repo, base)
    work = own_work(repo, base, refs, shas, done, lambda sha, p: counts(p) and not _ignored(p, ignored) and not routine(repo, f"{sha}^", p, sha))
    waits = _check_turn_review(repo, base, tr, required, roots, work, refs)
    if waits:
        progress.note(f"review on hold while the owner tries {', '.join(sorted(waits))}; jig check --pr still needs it")
    return waits
