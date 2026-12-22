"""Git helpers: base resolution and trailer reading."""
from __future__ import annotations

import difflib
import functools
import json
import os
import re
import subprocess
from pathlib import Path

# Whatever the user's config: a name is always ASCII on one line, and these leave no change out of a diff or a log (B-diff-relative-config):
# the whole repo from any subfolder, a moved or modified submodule (its own `ignore` still wins), a merge against each parent, the first commit.
GIT_CMD = ("git", "-c", "core.quotePath=true", "-c", "diff.relative=false", "-c", "diff.ignoreSubmodules=untracked",
           "-c", "log.diffMerges=separate", "-c", "log.showRoot=true")
# B-hook-git-runs-repo-config: a hook runs outside the host's permissions, so jig's git runs no command the repo's own
# config names: no fsmonitor, hook, filter or merge driver (no jig call reaches a diff driver), in the repo or in a
# submodule git recurses into. git-lfs's filters, as `git lfs install` writes them, are kept: without them LFS files
# read as changed. This narrows the hooks' reach; an agent that can write .git/ is still the host's to stop.
NO_REPO_COMMANDS = ("-c", "core.fsmonitor=false", "-c", f"core.hooksPath={os.devnull}")
LFS = {"clean": {"git-lfs clean -- %f"}, "smudge": {"git-lfs smudge -- %f", "git-lfs smudge --skip -- %f"},
       "process": {"git-lfs filter-process", "git-lfs filter-process --skip"}, "required": {"true"}}
DRIVERS = {"filter": tuple(LFS), "merge": ("driver",)}  # .gitattributes picks one; an empty merge driver is a conflict
DRIVER_RE = r"^(filter\..*\.(clean|smudge|process|required)|merge\..*\.driver)$"


def _drivers(cwd: str, seen: set | None = None) -> dict:
    """{(kind, name): {field: value}} from cwd's config and every checked-out submodule's, at any depth and from the
    top, as `git status` reaches them from any subfolder. Reading them runs nothing."""
    def read(*args: str) -> subprocess.CompletedProcess:
        return subprocess.run([*GIT_CMD, *NO_REPO_COMMANDS, "-C", cwd, *args], capture_output=True)
    found: dict = {}
    for entry in filter(None, os.fsdecode(read("config", "-z", "--get-regexp", DRIVER_RE).stdout).split("\0")):
        key, _, value = entry.partition("\n")
        kind, _, rest = key.partition(".")
        name, _, field = rest.rpartition(".")
        found.setdefault((kind, name), {})[field] = value  # the last value wins, as in git
    top = os.fsdecode(read("rev-parse", "--show-toplevel").stdout).strip() or cwd
    seen = seen if seen is not None else set()
    if os.path.realpath(top) in seen:
        return found
    seen.add(os.path.realpath(top))
    for e in os.fsdecode(read("-C", top, "ls-files", "-sz").stdout).split("\0"):
        sub = os.path.join(top, e.partition("\t")[2])
        if e.startswith("160000 ") and os.path.exists(os.path.join(sub, ".git")):
            for k, d in _drivers(sub, seen).items():
                found[k] = d if found.get(k, d) == d else {**d, "": "differs"}  # two repos disagree: not standard
    return found


@functools.lru_cache(maxsize=None)
def _env(cwd: str) -> dict:
    """git's environment in cwd: each driver switched off but a standard git-lfs filter. Environment config, unlike
    `-c`, takes a name that holds `=`, and git passes it on to the submodules it runs."""
    off = [(f"{k}.{n}.{f}", "false" if f == "required" else "") for (k, n), d in _drivers(cwd).items()
           if (k, n) != ("filter", "lfs") or any(v not in LFS.get(f, ()) for f, v in d.items())
           for f in DRIVERS[k]]
    env, i = dict(os.environ), int(os.environ.get("GIT_CONFIG_COUNT") or 0)
    for j, (key, value) in enumerate(off, i):
        env[f"GIT_CONFIG_KEY_{j}"], env[f"GIT_CONFIG_VALUE_{j}"] = key, value
    env["GIT_CONFIG_COUNT"] = str(i + len(off))
    return env


def run(cwd: str, *args: str, **kw) -> subprocess.CompletedProcess:
    """jig's git in cwd: runs no command the repo's config names (above)."""
    return subprocess.run([*GIT_CMD, *NO_REPO_COMMANDS, "-C", cwd, *args], env=_env(cwd), capture_output=True, **kw)


class NoBase(Exception):
    pass


def git(cwd: str, *args: str) -> str | None:
    # it may print file content in any encoding: an error here opens a gate, and "replace" would make two contents equal
    r = run(cwd, *args, text=True, errors="surrogateescape")
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def unquote(name: str) -> str:
    """The real path where `names` cannot list it (a log, a patch header): git quotes `notes/é.md` as `"notes/\\303\\251.md"`."""
    return os.fsdecode(name[1:-1].encode().decode("unicode_escape").encode("latin-1")) if name.startswith('"') else name


def _pin_file(cwd: str) -> Path | None:
    """The pin lives in this worktree's own git directory, so another worktree's session cannot move it."""
    gd = git(cwd, "rev-parse", "--absolute-git-dir")
    return Path(gd) / "jig-base" if gd else None


def read_pin(cwd: str) -> tuple[str, str, str] | None:
    """The pinned base, the branch it was pinned on ("" for a detached HEAD) and `fallback_base`'s note, or None."""
    f = _pin_file(cwd)
    try:
        sha, branch, note = ((f.read_text() if f else "") + "\n\n\n").split("\n")[:3]
    except OSError:
        return None
    return (sha.strip(), branch.strip(), note.strip()) if sha.strip() else None


def write_pin(cwd: str, sha: str, branch: str, note: str = "") -> bool:
    f = _pin_file(cwd)
    if not f:
        return False
    try:
        f.write_text(f"{sha}\n{branch}\n" + (f"{note}\n" if note else ""))
    except OSError:
        return False
    return True


def clear_pin(cwd: str) -> None:
    f = _pin_file(cwd)
    if f:
        f.unlink(missing_ok=True)


def fallback_base(cwd: str) -> tuple[str, str]:
    """The merge-base with the upstream or the default branch, and a note on it; or raise NoBase.

    An upstream of the same name, as `git push -u` sets it, is this branch's own copy, with the work still to
    prove, so it comes last. The note is "default" when the copy was passed over for the default branch, and
    "own-copy" when there was nothing else: that base covers at most what is not pushed yet. Otherwise it is "".
    A candidate that is the current branch itself is skipped, for the same reason. The default branch's
    upstream is no such copy: a direct commit on main is compared to origin/main.
    """
    branch = git(cwd, "branch", "--show-current") or ""
    upstream = git(cwd, "rev-parse", "--abbrev-ref", "@{upstream}")
    default = git(cwd, "rev-parse", "--abbrev-ref", "origin/HEAD") or ""  # "" too when the branch it names is gone
    own = (bool(branch) and f"origin/{branch}" not in ((default,) if default else ("origin/main", "origin/master"))
           and git(cwd, "config", f"branch.{branch}.merge") == f"refs/heads/{branch}")
    for cand in (None if own else upstream, default, "origin/main", "origin/master", "main", "master", upstream):
        if not cand or cand == branch:
            continue
        mb = git(cwd, "merge-base", cand, "HEAD")
        if mb:
            return mb, "" if not own else "own-copy" if cand == upstream else "default"
    head = git(cwd, "rev-parse", "HEAD")
    if own and head:  # pushed, but this clone does not fetch the copy (`git clone --single-branch`)
        return head, "own-copy"
    raise NoBase("no upstream or default branch to compare against")


def base_note(cwd: str) -> str:
    """`fallback_base`'s note on the base in force; "" when the base was named by `jig base` or JIG_BASE."""
    if os.environ.get("JIG_BASE"):
        return ""
    pin = read_pin(cwd)
    return pin[2] if pin else fallback_base(cwd)[1]


def resolve_base(cwd: str, base_ref: str | None = None) -> str:
    """Return the commit the work started from, or raise NoBase.

    Order: explicit ref (CI PR base), JIG_BASE, this worktree's pin (`jig base`), `fallback_base`.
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
    return fallback_base(cwd)[0]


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


def _jig_lines(cwd: str, base: str, *, first_parent: bool = False) -> list[tuple[str, str]]:
    """All `Jig-*:` lines over base..HEAD, newest commit first.

    We parse full commit bodies (`%B`) instead of `%(trailers:only)` so valid
    Jig trailer lines are still seen when users separate them with blank lines
    while editing commit messages.
    """
    args = ["log", "--format=%B%x00", "HEAD", "--not", *base.split(), "--"]
    if first_parent:
        args.insert(1, "--first-parent")
    out = git(cwd, *args) or ""
    rows: list[tuple[str, str]] = []
    for msg in out.split("\x00"):
        for line in _closing_trailers(msg):
            m = re.match(r"^(Jig-[A-Za-z]+):\s*(.*)$", line.rstrip())
            if m:
                rows.append((m.group(1), m.group(2).strip()))
    return rows


def bug_commits(cwd: str, base: str) -> list[tuple[str, list[str], str | None]]:
    """(sha, Jig-Bug ids (comma-split), Jig-Teeth) per first-parent Jig-Bug commit, newest first; its (first) Jig-Teeth may sit
    on a newer commit before the next Jig-Bug (spec 146-03)."""
    out: list[tuple[str, list[str], str | None]] = []
    teeth = None
    for row in (git(cwd, "log", "--first-parent", "--format=%H%x01%B%x00", f"{base}..HEAD", "--") or "").split("\x00"):
        sha, _, msg = row.strip("\n").partition("\x01")
        tr = [m.groups() for m in (re.match(r"^(Jig-[A-Za-z]+):\s*(.*?)\s*$", ln) for ln in _closing_trailers(msg)) if m]
        teeth, ids = next((v for k, v in tr if k == "Jig-Teeth"), teeth), [x.strip() for k, v in tr if k == "Jig-Bug" for x in v.split(",") if x.strip()]
        if ids:
            out.append((sha, ids, teeth))
            teeth = None
    return out


def trailers(cwd: str, base: str, *, first_parent: bool = False) -> dict[str, str]:
    """Newest value of each trailer key over base..HEAD."""
    found: dict[str, str] = {}
    for k, v in _jig_lines(cwd, base, first_parent=first_parent):
        if k not in found:
            found[k] = v
    return found


def names(cwd: str, *args: str) -> list[str] | None:
    """Paths git lists NUL-separated (-z): unquoted, so a non-ASCII name is the real path. None if git fails.
    The closing `--` says every argument is a revision (or for ls-tree a path): a file named `HEAD` made a diff fail."""
    r = run(cwd, args[0], "-z", *args[1:], "--")  # bytes: text mode turns a \r in a name into \n
    return [p for p in os.fsdecode(r.stdout).split("\0") if p] if r.returncode == 0 else None


def _changes(cwd: str, rev: str, leave_out: str) -> list[tuple[str, str, str, list[str]]]:
    """(id, parents, message, changed paths) of each commit in `rev` but not in `leave_out`, space-separated. A merge changes what it leaves
    unlike git's own merge of its parents; where git cannot redo one (before 2.35, or three parents or more) it changes all that differs from any parent."""
    args = ("--name-only", "--no-renames", "--ignore-submodules=none", "--format=%x00%h%x00%p%x00%B%x00", rev, "--not", *leave_out.split(), "--")
    f = (git(cwd, "log", "--remerge-diff", *args) or git(cwd, "log", "-m", *args) or "").split("\x00")[1:]
    f[3::4] = [(git(cwd, "show", "-m", "--name-only", "--no-renames", "--format=", sha, "--") or "") if len(p.split()) > 2 else names
               for sha, p, names in zip(f[::4], f[1::4], f[3::4])]
    return [(sha, parents, msg, [unquote(n) for n in names.split("\n") if n]) for sha, parents, msg, names in zip(f[::4], f[1::4], f[2::4], f[3::4])]


def own_base(cwd: str, base: str, tip: str | None) -> str:
    """What to leave out of HEAD to get this branch's own open commits, space-separated: `base` and the default branch (in CI, `tip`, the PR's base)."""
    refs = (git(cwd, "rev-parse", "--verify", "-q", r) for r in ([tip] if tip else ["origin/HEAD", "origin/main", "origin/master"]))
    return " ".join(dict.fromkeys([base, *filter(None, refs)]))


def base_branch(cwd: str, tip: str | None) -> list[str]:
    """The base branch's tip, or nothing: `tip`, the PR's; else origin's default, or the local one unless it is checked out: work on `main` itself."""
    def shas(*refs):
        return filter(None, (git(cwd, "rev-parse", "--verify", "-q", f"{r}^{{commit}}") for r in refs))
    if tip:
        return [*shas(tip)]
    if git(cwd, "remote", "get-url", "origin") is not None:
        return [*shas("origin/HEAD", "origin/main", "origin/master")][:1]  # the first: another branch there has not landed
    return [*shas(*sorted({"main", "master"} - {git(cwd, "branch", "--show-current")}))][:1]


def own_commits(cwd: str, since: str, base: str, tip: str | None) -> list[list[str]] | None:
    """[commit, *parents] of each commit in HEAD but in neither `since` nor the base branch (spec 154), newest first, or None when
    git cannot list them."""
    out = git(cwd, "rev-list", "--topo-order", "--parents", "HEAD", "--not", since, base, *base_branch(cwd, tip), "--")
    return None if out is None else [ln.split() for ln in out.splitlines()]


def remerge(cwd: str, a: str, b: str) -> tuple[str, list[str]] | None:
    """The tree git makes of merging `b` into `a`, and the paths in conflict, with "" for a conflict git names no file for (a folder
    the other side split): an empty list is not a clean merge, git says; None when git cannot redo it (before 2.38)."""
    r = run(cwd, "-c", "merge.directoryRenames=conflict", "merge-tree", "--write-tree", "--name-only", "--no-messages", "-z", a, b)
    tree, *conflicts = os.fsdecode(r.stdout).split("\0")
    if r.returncode not in (0, 1) or not tree:
        return None
    return tree, [p for p in conflicts if p] or ([""] if r.returncode else [])


def ordinary_file(cwd: str, rev: str, path: str) -> tuple[str, str] | None:
    """The mode and the exact bytes, one character each, of a file at `rev`; None for a link, a submodule, a folder or nothing."""
    mode, _, sha = ((git(cwd, "ls-tree", "--full-tree", rev, "--", path) or "").split("\t")[0].split() + ["", "", ""])[:3]
    if mode not in ("100644", "100755"):
        return None
    r = run(cwd, "cat-file", "blob", sha)  # `git show` may run a filter
    return (mode, r.stdout.decode("latin-1")) if r.returncode == 0 else None


def trivial_commits(cwd: str, base: str, counts) -> tuple[list[str], list[str]]:
    """Of the commits in HEAD but not in `base` with a path that `counts`, bar a version bump: the `Jig-Trivial` reasons, and the ids that give none."""
    whys, bare = [], []
    for sha, parents, msg, names in _changes(cwd, "HEAD", base):
        if any(counts(n) and (len(parents.split()) != 1 or not routine(cwd, parents, n, sha)) for n in names):
            why = next((ln[12:].strip() for ln in _closing_trailers(msg) if ln.startswith("Jig-Trivial:")), "")
            (whys if why else bare).append(why or sha)
    return whys, bare


def changed_files(cwd: str, base: str) -> list[str] | None:
    """Tracked paths that differ from base in the working tree (a rename is both paths), then untracked ones. None if git fails."""
    top = git(cwd, "rev-parse", "--show-toplevel") or cwd  # ls-files lists only the current folder down
    found = names(cwd, "diff", "--name-only", "--no-renames", base), names(top, "ls-files", "-o", "--exclude-standard")
    return None if None in found else list(dict.fromkeys(found[0] + found[1]))


MANIFESTS = (".claude-plugin/plugin.json", ".codex-plugin/plugin.json", ".plugin/plugin.json")
DOC_NAME = re.compile(r"(?:README|CHANGELOG|LICENSE)\.md")


def plugin_roots(cwd: str, *refs: str) -> frozenset:
    """Folders holding a plugin manifest at any of `refs` ("" is the repo root): their `.md` files are product (spec 143)."""
    found = [p for r in refs for p in names(cwd, "ls-tree", "-r", "--full-tree", "--name-only", r) or ()]  # from the root, wherever we run
    return frozenset(p[: -len(m)].rstrip("/") for p in found for m in MANIFESTS if p == m or p.endswith("/" + m))


def is_code(path: str, roots: frozenset = frozenset()) -> bool:
    root = max((r for r in roots if not r or path.startswith(r + "/")), key=len, default=None)
    if path == ".jig/secret-allow":
        return False
    if root is not None and path.endswith(".md"):  # in a plugin, .md is product but for its docs/ and README, CHANGELOG, LICENSE
        return not (path[len(root):].lstrip("/").startswith("docs/") or DOC_NAME.fullmatch(path.rsplit("/", 1)[-1]))
    return not path.endswith(".md") and not path.startswith("docs/")


VERSION = r"\d+(?:\.\d+)+(?:[-+][0-9A-Za-z.+-]+)?"
JSON_VERSION_FILES = ("package.json", ".release-please-manifest.json", ".claude-plugin/plugin.json",
                      ".codex-plugin/plugin.json", ".plugin/plugin.json")  # a file name, or folder/name
TOML_VERSION = {"pyproject.toml": ("[project]", "[tool.poetry]"), "Cargo.toml": ("[package]",)}


def _toml_bump(old: str, new: str, sections: tuple) -> bool:
    """Every changed line sets `version` to a version string inside one of the named sections."""
    a, b = (t.replace("\r\n", "\n").split("\n") for t in (old, new))  # TOML breaks lines only there

    def ok(lines, i):
        head = next((ln.strip() for ln in reversed(lines[:i]) if ln.strip().startswith("[")), "")
        return head in sections and re.fullmatch(rf'version\s*=\s*"{VERSION}"', lines[i].strip()) is not None
    ops = [o for o in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if o[0] != "equal"]
    return bool(ops) and all(ok(a, i) for _, i1, i2, _, _ in ops for i in range(i1, i2)) \
        and all(ok(b, j) for *_, j1, j2 in ops for j in range(j1, j2))


MARK, START, END = "x-release-please-version", "x-release-please-start-version", "x-release-please-end"


@functools.lru_cache(maxsize=None)
def _marked_paths(cwd: str, base: str, head: str) -> frozenset:
    """Of the paths `head` changes from `base`, the text files there that hold a release-please marker: one `git grep`
    over just those, so the cost follows the change, not the repo."""
    changed = names(cwd, "diff", "--name-only", "--no-renames", base, head) or []  # from the repo root
    if not changed:
        return frozenset()
    spec = [f":(top,literal){p}" for p in changed] if len(changed) <= 500 else [":(top)"]  # a command line has a limit
    r = run(cwd, "grep", "-lzIF", "--full-name", "-e", "x-release-please", head, "--", *spec)  # exit 1: none
    return frozenset(p.split(":", 1)[1] for p in os.fsdecode(r.stdout).split("\0") if p)


def _blob(cwd: str, rev: str, path: str) -> str | None:
    """A file's whole text at `rev`, unlike `git()`, which strips the ends."""
    r = run(cwd, "show", f"{rev}:{path}", "--")
    return os.fsdecode(r.stdout) if r.returncode == 0 else None


def _marked_bump(old: str, new: str) -> bool:
    """release-please's generic updater: only versions change, on lines marked in both old and new (bug B-release-please-marker)."""
    a, b = old.split("\n"), new.split("\n")
    if "\0" in old + new or len(a) != len(b):
        return False

    def marked(lines, i):
        block = next((ln for ln in reversed(lines[:i]) if START in ln or END in ln), "")
        return MARK in lines[i] or (block.rfind(START) > block.rfind(END) and START not in lines[i] and END not in lines[i])
    pairs = [(i, x, y) for i, (x, y) in enumerate(zip(a, b)) if x != y]
    split = re.compile(r"(\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?)")  # semver, as release-please writes

    def same(x, y):
        u, v = split.split(x), split.split(y)
        return len(u) == len(v) and u[::2] == v[::2] and not any("release-please" in t for t in u[1::2] + v[1::2])
    return bool(pairs) and all(marked(a, i) and marked(b, i) and same(x, y) for i, x, y in pairs)


def routine(cwd: str, base: str, path: str, head: str = "HEAD") -> bool:
    """A change that needs no Jig-Spec or Jig-Bug (spec 142): a changelog, or a version bump and nothing else."""
    try:
        return _routine(cwd, base, path, head)
    except Exception:  # undecodable, too deep, odd shape: product work, never a crash the Stop hook would swallow
        return False


def _routine(cwd: str, base: str, path: str, head: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    log = re.fullmatch(r"CHANGELOG(?:\.txt|\.rst)?", name) is not None  # a document: no CHANGELOG.yml workflow or .py
    known = name in TOML_VERSION or name in JSON_VERSION_FILES or "/".join(path.split("/")[-2:]) in JSON_VERSION_FILES
    if not log and ("node_modules/" in path or not (known or path in _marked_paths(cwd, base, head))):
        return False  # no git call per file: a big PR's product code is most of what reaches here
    tree = (git(cwd, "ls-tree", "-l", "--full-tree", head, "--", path) or "").split()
    if tree[:1] != ["100644"] and tree[:1] != ["100755"]:  # a regular file: no link, submodule
        return False
    if log:
        return True
    if not known and int(tree[3]) > 1 << 20:  # a big file is no version line
        return False
    old, new = git(cwd, "show", f"{base}:{path}", "--"), git(cwd, "show", f"{head}:{path}", "--")
    if old is None or new is None:  # added
        return False
    if not known or (name in TOML_VERSION and not _toml_bump(old, new, TOML_VERSION[name])):
        old, new = _blob(cwd, base, path), _blob(cwd, head, path)
        return old is not None and new is not None and _marked_bump(old, new)
    if name in TOML_VERSION:
        return True
    a, b = (json.loads(t, object_pairs_hook=list) for t in (old, new))  # pairs keep key order and duplicates
    if [k for k, _ in a] != [k for k, _ in b]:
        return False
    vers = name == ".release-please-manifest.json"
    return all(x == y or ((vers or k == "version") and isinstance(y, str) and re.fullmatch(VERSION, y) is not None)
               for (k, x), (_, y) in zip(a, b))


def trailer_values(cwd: str, base: str, key: str, *, first_parent: bool = False) -> list[str]:
    """Every value of one trailer key over base..HEAD, newest first, comma-split."""
    vals: list[str] = []
    for k, v in _jig_lines(cwd, base, first_parent=first_parent):
        if k == key:
            vals += [x.strip() for x in v.split(",") if x.strip()]
    return vals
