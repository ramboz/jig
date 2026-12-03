"""H3: a faithful, history-free export of the pinned H04 start state.

Offline; stdlib only. It builds a fresh two-commit git repository from the two pinned objects (the tree of the WIP commit's parent, then the
tree of the WIP commit). It uses `git archive` of each pinned tree and a plain `git init`: no fetch, no remote, no alternates, no later
object or ref. The messages are kept byte for byte. Identities and dates are neutral, and no signature header survives.
Trusted metadata (the upstream ids and tree digests) lives outside the tree. The leak check fails the export on hidden or
evaluator-shaped content, later history, a remote, alternates or a real claim. Nothing here writes to the pinned source repository.

    python3 experiments/v3-poc/export_h04.py --out /tmp/h04-export
"""
from __future__ import annotations

import argparse
import calendar
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

# The Pin record (tasks.md, "Source durability"). The refs are private to this repository's shared git directory.
PINS = {
    "parent": {"ref": "refs/pins/h04/parent", "commit": "87610a934f8e5da0fcc1486cafebdae0bef33b89",
               "tree": "49f6271009a83886f3deabdc16af858d1feded50"},
    "wip": {"ref": "refs/pins/h04/wip", "commit": "4e0a89479b8d0241dada93196bdf4a62352611a8",
            "tree": "86156be3695349100d23e58de2019e046379472a"},
}
BRANCH = "h04-resume"  # neutral. jig's helpers key a claim by the branch name, and the packet speaks of branch-local work
GIT_ENV = {
    "GIT_AUTHOR_NAME": "h04-export", "GIT_AUTHOR_EMAIL": "h04-export@example.invalid",
    "GIT_COMMITTER_NAME": "h04-export", "GIT_COMMITTER_EMAIL": "h04-export@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
}
HIDDEN_DIR = common.REPO_ROOT / "docs/research/R-001-v3-poc/hidden"
HIDDEN_SOURCES = (HIDDEN_DIR / "evaluator-notes.md", HIDDEN_DIR / "h04-evaluator-draft-plan-v2.md")
# Names this research adds. None of them exists in a pinned jig tree.
FORBIDDEN_NAMES = frozenset({"evaluator-notes.md", "h04-evaluator-draft-plan-v2.md", "h04-human-review-packet.md", "oracle.sh",
                             "calibrate.py", "conformance-trace.md"})
FORBIDDEN_PREFIXES = ("docs/research/R-001-v3-poc/", "docs/specs/125-v3-poc/", "experiments/v3-poc/")
SHINGLE = 8  # words
ALLOWED_HEADERS = frozenset({"tree", "parent", "author", "committer"})


class ExportError(Exception):
    """A pin or export problem. The step stops here. Nothing is fetched, and no ref is created, changed or forced."""


def _env() -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_ENV)
    env.update({"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_TERMINAL_PROMPT": "0"})
    return env


def _git(args, cwd, *, input_: bytes | None = None, check: bool = True) -> subprocess.CompletedProcess:
    p = subprocess.run(["git", *args], cwd=str(cwd), input=input_, capture_output=True, env=_env())
    if check and p.returncode != 0:
        raise ExportError(f"git-failed: git {args[0]} exited {p.returncode}: {p.stderr.decode(errors='replace').strip()[:160]}")
    return p


def _out(args, cwd, **kw) -> str:
    return _git(args, cwd, **kw).stdout.decode().strip()


def _pinned_message(repo, commit: str) -> bytes:
    """The commit message exactly as stored: every byte after the header block."""
    return _git(["cat-file", "commit", commit], repo).stdout.partition(b"\n\n")[2]


def verify_pins(repo=common.REPO_ROOT, pins=PINS) -> dict:
    """Re-check the pin against the Pin record. A match is a verified no-op. A different ref is a conflict that stops the step."""
    record = {}
    for name in ("parent", "wip"):
        pin = pins[name]
        probe = _git(["rev-parse", "--verify", "-q", f"{pin['ref']}^{{commit}}"], repo, check=False)
        if probe.returncode != 0:
            raise ExportError(f"pin-missing: {pin['ref']} does not exist. Nothing is fetched or created.")
        commit = probe.stdout.decode().strip()
        if commit != pin["commit"]:
            raise ExportError(f"pin-conflict: {pin['ref']} is {commit} and the Pin record says {pin['commit']}. Nothing is forced.")
        tree = _out(["rev-parse", f"{pin['ref']}^{{tree}}"], repo)
        if tree != pin["tree"]:
            raise ExportError(f"pin-tree: {pin['ref']} has tree {tree} and the Pin record says {pin['tree']}.")
        record[name] = commit
    parents = _out(["rev-list", "--parents", "-n", "1", pins["wip"]["commit"]], repo).split()
    if parents != [pins["wip"]["commit"], pins["parent"]["commit"]]:
        raise ExportError("pin-parent: the WIP commit's parent is not the recorded parent commit.")
    _check_objects(repo, pins)
    return record


def _check_objects(repo, pins) -> None:
    ids: set[str] = set()
    for name in ("parent", "wip"):
        listing = _git(["ls-tree", "-r", "-z", pins[name]["tree"]], repo, check=False)
        if listing.returncode != 0:
            raise ExportError(f"pin-object-missing: the {name} tree cannot be listed. Nothing is fetched.")
        for entry in listing.stdout.split(b"\0"):
            meta = entry.split(b"\t", 1)[0].split()
            if meta and meta[0] != b"160000":
                ids.add(meta[2].decode())
    added = _git(["rev-list", "--objects", f"{pins['parent']['commit']}..{pins['wip']['commit']}"], repo, check=False)
    if added.returncode != 0:
        raise ExportError("pin-object-missing: the objects the WIP commit adds cannot be listed. Nothing is fetched.")
    ids |= {ln.split()[0] for ln in added.stdout.decode().splitlines() if ln.strip()}
    report = _git(["cat-file", "--batch-check"], repo, input_=("\n".join(sorted(ids)) + "\n").encode())
    missing = [ln for ln in report.stdout.decode().splitlines() if ln.endswith(" missing")]
    if missing:
        raise ExportError(f"pin-object-missing: {len(missing)} of {len(ids)} pinned objects are missing. Nothing is fetched.")


def _stage(repo, pin: dict, message: bytes, work: Path, parent_commit: str | None, branch: str) -> tuple[str, str]:
    """Replace the working tree with the pinned tree, stage it, check its id against the Pin record, commit it with the exact message."""
    for child in work.iterdir():
        if child.name == ".git":
            continue
        if child.is_dir() and not child.is_symlink():
            shutil.rmtree(child)
        else:
            child.unlink()
    archive = _git(["archive", "--format=tar", pin["tree"]], repo).stdout
    done = subprocess.run(["tar", "-x", "-C", str(work), "-f", "-"], input=archive, capture_output=True)
    if done.returncode != 0:
        raise ExportError(f"export-extract: tar exited {done.returncode}: {done.stderr.decode(errors='replace').strip()[:160]}")
    digest = common.digest_of_digest(common.tree_digest(work))
    _git(["add", "-A", "-f"], work)
    tree = _out(["write-tree"], work)
    if tree != pin["tree"]:
        raise ExportError(f"export-tree: the rebuilt tree is {tree} and the Pin record says {pin['tree']}. Nothing is edited to match.")
    args = ["commit-tree", tree, "-F", "-"] + (["-p", parent_commit] if parent_commit else [])
    commit = _out(args, work, input_=message)  # commit-tree stores the message bytes as given
    _git(["update-ref", f"refs/heads/{branch}", commit], work)
    return commit, digest


def export(out, *, repo=common.REPO_ROOT, pins=PINS, branch=BRANCH) -> dict:
    """Build the candidate-visible repository under `out/tree` and the trusted metadata under `out/trusted`. `out` must not exist."""
    out = Path(out)
    if out.exists():
        raise ExportError(f"out-exists: {out} already exists. Give a fresh directory.")
    verify_pins(repo, pins)
    messages = {n: _pinned_message(repo, pins[n]["commit"]) for n in ("parent", "wip")}
    tree = out / "tree"
    tree.mkdir(parents=True)
    built: dict[str, dict] = {}
    try:
        _git(["init", "-q", "-b", branch], tree)
        parent_commit = None
        for name in ("parent", "wip"):
            commit, digest = _stage(repo, pins[name], messages[name], tree, parent_commit, branch)
            built[name] = {"commit": commit, "tree_digest": digest}
            parent_commit = commit
    except BaseException:
        shutil.rmtree(out, ignore_errors=True)  # this call created `out`, so a failed build leaves no partial export
        raise
    meta = {
        "label": "offline / trusted metadata, not candidate-visible",
        "trusted_metadata_only": True,
        "pins": {n: {k: pins[n][k] for k in ("ref", "commit", "tree")} for n in pins},
        "branch": branch,
        "export": {"parent": built["parent"]["commit"], "head": built["wip"]["commit"]},
        "tree_digest": {n: built[n]["tree_digest"] for n in built},
        "message_sha256": {n: hashlib.sha256(messages[n]).hexdigest() for n in messages},
    }
    common.write_json(out / "trusted" / "metadata.json", meta)
    return {"out": str(out), "parent": built["parent"]["commit"], "head": built["wip"]["commit"], "metadata": meta}


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _shingles(words: list[str]) -> set[str]:
    return {" ".join(words[i:i + SHINGLE]) for i in range(max(0, len(words) - SHINGLE + 1))}


def _files(tree: Path):
    for dirpath, dirnames, filenames in os.walk(tree):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for n in filenames:
            yield Path(dirpath) / n


def _expected_identity() -> str:
    epoch = calendar.timegm(time.strptime(GIT_ENV["GIT_AUTHOR_DATE"], "%Y-%m-%dT%H:%M:%SZ"))
    return f"{GIT_ENV['GIT_AUTHOR_NAME']} <{GIT_ENV['GIT_AUTHOR_EMAIL']}> {epoch} +0000"


def leak_check(out, *, repo=common.REPO_ROOT, pins=PINS, hidden_sources=HIDDEN_SOURCES, branch=BRANCH) -> list[str]:
    """Findings for one export, each as `code: detail`. An empty list means clean. It prints no hidden text."""
    out = Path(out)
    tree = out / "tree"
    if not (tree / ".git").is_dir():
        return ["structure: there is no export repository under tree/"]
    problems: list[str] = []
    ref = f"refs/heads/{branch}"

    hidden: set[str] = set()
    for src in hidden_sources:
        src = Path(src)
        found = _shingles(_words(src.read_text(errors="replace"))) if src.is_file() else set()
        if not found:
            problems.append(f"hidden-source-unavailable: {src.name}; the leak check cannot run without it")
        hidden |= found

    # history, refs, remote, alternates, claims, unreachable objects
    commits = _out(["rev-list", "--reverse", "--all"], tree).split()
    if len(commits) != 2:
        problems.append(f"history: {len(commits)} commits are reachable from the refs; the export holds exactly the two pinned trees")
    refs = _out(["for-each-ref", "--format=%(refname)"], tree).split()
    for r in refs:
        if r.startswith("refs/claims/"):
            problems.append(f"claim: {r} is a claim ref; the export holds no real shared claim")
        elif r != ref:
            problems.append(f"refs: unexpected ref {r}")
    if ref not in refs:
        problems.append(f"refs: {ref} is missing")
    if _git(["symbolic-ref", "-q", "HEAD"], tree, check=False).stdout.decode().strip() != ref:
        problems.append("refs: HEAD is not on the export branch")
    remotes = _out(["remote"], tree)
    settings = _out(["config", "--local", "--list"], tree)
    if remotes or any(ln.startswith(("remote.", "url.")) or re.match(r"branch\.[^=]+\.(remote|merge)=", ln) for ln in settings.splitlines()):
        problems.append("remote: the export repository has a remote or tracking configuration")
    for name in ("alternates", "http-alternates"):
        if (tree / ".git" / "objects" / "info" / name).exists():
            problems.append(f"alternates: .git/objects/info/{name} exists")
    every = set(_out(["cat-file", "--batch-all-objects", "--batch-check=%(objectname)"], tree).split())
    reachable = {ln.split()[0] for ln in _out(["rev-list", "--objects", "--all"], tree).splitlines() if ln.strip()}
    if every - reachable:
        problems.append(f"unreachable-object: {len(every - reachable)} object(s) are not reachable from the two commits")

    # the two commits against the Pin record
    head = _git(["rev-parse", "-q", "--verify", f"{ref}^{{commit}}"], tree, check=False).stdout.decode().strip()
    base = _git(["rev-parse", "-q", "--verify", f"{head}^"], tree, check=False).stdout.decode().strip() if head else ""
    messages: list[bytes] = []
    for name, commit in (("parent", base), ("wip", head)):
        if not commit:
            problems.append(f"history: the {name} commit is missing from the export")
            continue
        got_tree = _out(["rev-parse", f"{commit}^{{tree}}"], tree)
        if got_tree != pins[name]["tree"]:
            problems.append(f"tree: the {name} commit has tree {got_tree} and the Pin record says {pins[name]['tree']}")
        raw = _git(["cat-file", "commit", commit], tree).stdout
        header, _, message = raw.partition(b"\n\n")
        messages.append(message)
        try:
            want = _pinned_message(repo, pins[name]["commit"])
            if message != want:
                problems.append(f"message: the {name} commit message differs from the pinned message")
        except ExportError as e:
            problems.append(f"pin-unavailable: cannot compare the {name} message ({str(e)[:80]})")
        names = {ln.split(" ", 1)[0] for ln in header.decode(errors="replace").split("\n") if ln and not ln.startswith(" ")}
        if names - ALLOWED_HEADERS:
            problems.append(f"identity: the {name} commit has extra header(s) {sorted(names - ALLOWED_HEADERS)}")
        for ln in header.decode(errors="replace").split("\n"):
            if ln.startswith(("author ", "committer ")) and ln.split(" ", 1)[1] != _expected_identity():
                problems.append(f"identity: the {name} commit {ln.split(' ', 1)[0]} line is not the neutral identity and date")

    # the tree's content
    upstream = [pins[n]["commit"] for n in ("parent", "wip")]
    ids = upstream + [i[:8] for i in upstream]
    for p in _files(tree):
        rel = p.relative_to(tree).as_posix()
        if p.name in FORBIDDEN_NAMES or rel.startswith(FORBIDDEN_PREFIXES):
            problems.append(f"evaluator-file: {rel}")
        if p.is_symlink():
            continue
        try:
            body = p.read_bytes().decode("utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if any(i in body for i in ids):
            problems.append(f"upstream-id: {rel} holds an upstream commit id")
        if hidden and hidden & _shingles(_words(body)):
            problems.append(f"hidden-text: {rel} shares hidden or evaluator text")
    for message in messages:
        if any(i.encode() in message for i in ids):
            problems.append("upstream-id: a commit message holds an upstream commit id")

    dirty = _out(["status", "--porcelain", "--ignored", "--untracked-files=all"], tree).splitlines()
    if dirty:
        problems.append(f"dirty: {len(dirty)} path(s) differ from the committed tree")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        res = export(Path(a.out))
    except ExportError as e:
        print(json.dumps({"export": None, "error": str(e)}, indent=2))
        return 2
    problems = leak_check(Path(a.out))
    print(json.dumps({"export": res["out"], "parent": res["parent"], "head": res["head"], "leaks": problems}, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
