#!/usr/bin/env python3
"""Has every repo a cross-repo slice names merged its code? (spec 147-04, ADR-0080; spec 150, ADR-0084)

Run in a workspace checkout before the PR that flips slices to `done` merges:

    python3 v3/tools/landed.py --base origin/main --clones ../clones

For each slice, in the root's `docs/specs/` or in a project `.jig/projects` lists (spec 157), that is `done` at HEAD and not at --base, and has a `repos:` line, every entry
other than the workspace itself must be a git checkout at <clones>/<owner>/<name> that landed it
(spec 150, ADR-0084): its default branch (`origin/HEAD`, else `HEAD`) has a commit whose closing
trailers name the slice in `Jig-Spec`, or another ref in the clone (`refs/remotes/*`,
`refs/pull/*`, `refs/merge-requests/*`) names it on its first-parent line since its fork and the
default branch has every file that ref added or changed, by blob id, since the fork, and lacks
every file it deleted at the tip. So a squash merge with any message
lands, once the caller has fetched the PR heads. Reads local clones only and never fetches. Not
part of the plugin: it shares no code with it, so it can be copied alone.

Exit 0: all landed. 1: a repo has not landed a slice. 2: a clone is missing, an entry or the
base is bad.
"""

from __future__ import annotations

import argparse
import os
import posixpath
import re
import subprocess
import sys

SLICE = re.compile(r"specs/(\d+)-[^/]+/slice-(\d+[a-z]?)-[^/]*\.md")
SEG = r"(?=[a-z0-9._-]*[a-z0-9_-])[a-z0-9._-]+"  # not all dots: never `..`
REPO = re.compile(rf"(?:{SEG}/)?{SEG}/{SEG}")


def git(cwd: str, *args: str) -> str | None:
    r = subprocess.run(["git", "-C", cwd, *args], capture_output=True, text=True, errors="replace")
    return r.stdout if r.returncode == 0 else None


def frontmatter(text: str | None) -> dict[str, str]:
    lines = (text or "").split("\n")
    if lines[0].strip() != "---":
        return {}
    for i, line in enumerate(lines[1:], 1):
        if line.strip() == "---":
            kv = (ln.partition(":") for ln in lines[1:i])
            return {k.strip(): v.strip().lower() for k, sep, v in kv if sep}
    return {}


def repos(fm: dict[str, str]) -> list[str]:
    raw = fm.get("repos", "")
    inner = raw[1:-1] if raw[:1] == "[" and raw[-1:] == "]" else raw
    return [x.strip() for x in inner.split(",") if x.strip()]


def projects(ref: str) -> dict[str, str]:
    """Folder -> id prefix of each jig project at `ref` (spec 157): `.jig/projects`, else the root's docs/ with bare ids."""
    text = git(".", "show", f"{ref}:.jig/projects")
    if text is None:
        return {"docs/": ""}
    rows = [ln.split() for ln in text.split("\n") if ln.strip() and not ln.strip().startswith("#")]
    good = [(r[0], posixpath.normpath(r[1])) for r in rows if len(r) == 2 and r[1][0] != "/" and ".." not in r[1].split("/")]
    if ref == "HEAD" and (not rows or len(good) < len(rows) or any(posixpath.basename(f) == "specs" or git(
            ".", "rev-parse", "--verify", "-q", "HEAD:" + ("" if f == "." else f)) is None for _, f in good)):
        # never read a list that finds no slices as "nothing flipped"; one at the base may be what this branch repairs
        raise ValueError("cannot read .jig/projects at HEAD, or it names a folder that is not there: run `jig lint`")
    if len(good) < len(rows):
        n = len(rows) - len(good)
        print(f"cannot read {n} line{'s' * (n > 1)} of .jig/projects at {ref}: flips in a project only named there are not seen", file=sys.stderr)
    return {"" if f == "." else f"{f}/": f"{n}/" if len(rows) > 1 else "" for n, f in good}


def slice_id(path: str, folders: dict[str, str]) -> str | None:
    for folder, prefix in folders.items():
        m = SLICE.fullmatch(path[len(folder):]) if path.startswith(folder) else None
        if m:
            return f"{prefix}{m.group(1)}-{m.group(2)}"
    return None


def this_repo(cwd: str) -> str:
    """The workspace as host/owner/name, lowercased: GITHUB_REPOSITORY on GITHUB_SERVER_URL's host, else origin's URL."""
    gh, scheme = os.environ.get("GITHUB_REPOSITORY"), re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)
    url = f"{(os.environ.get('GITHUB_SERVER_URL') or 'https://github.com').rstrip('/')}/{gh}" if gh else (git(cwd, "remote", "get-url", "origin") or "").strip()
    head, sep, rest = scheme.sub("", url).partition("/")  # user@host:port after a scheme; scp's user@host:owner without
    head = re.sub(r":\d*$" if scheme.match(url) else "$^", "", head.rsplit("@", 1)[-1]).replace(":", "/")
    return (head + sep + rest).rstrip("/").removesuffix(".git").rstrip("/").lower()


def closing_trailers(msg: str) -> list[str]:
    """The `Key: value` paragraphs that end a commit message (never the subject); prose stops the run."""
    block: list[str] = []
    for para in reversed(re.split(r"\n\s*\n", msg.strip())[1:]):
        lines = re.sub(r"\n[ \t]+", " ", para).splitlines()
        if not all(re.match(r"[A-Za-z0-9][A-Za-z0-9-]*:|\(cherry picked from commit ", ln) for ln in lines):
            break
        block = lines + block
    return block


def trailer_ids(out: str | None) -> set[str]:
    """Slice ids named in `Jig-Spec` by the closing trailers of NUL-separated commit messages."""
    ids: set[str] = set()
    for msg in (out or "").split("\x00"):
        for line in closing_trailers(msg):
            k, _, v = line.partition(":")
            if k.strip() == "Jig-Spec":
                ids |= {x.strip() for x in v.split(",") if x.strip()}
    return ids


def z(out: str | None) -> list[str]:
    return [x for x in (out or "").split("\0") if x]


def unlanded(clone: str, tip: str, ref: str, fork: str) -> list[str] | None:
    """Files `ref` added, changed or deleted since its fork that the default branch lacks; None when it changes nothing.

    A file is on the default branch when a commit there since the fork gave the path the ref's blob id (a later
    change does not undo it), a deleted file when the tip lacks it. Trees and commits only: never a blob, so a
    blobless clone never fetches. Paths are compared as decoded alike on both sides, never passed back to git."""
    diff = z(git(clone, "diff", "--raw", "-z", "--no-renames", "--no-abbrev", fork, ref))
    if not diff:
        return None
    raw = z(git(clone, "log", "--diff-merges=separate", "--raw", "-z", "--no-renames", "--no-abbrev", "--format=",
                f"{fork}..{tip}"))  # separate: a blob only a merge's result has (a conflict resolution) counts too
    seen = {(path, meta.split()[3]) for meta, path in zip(raw[0::2], raw[1::2])}
    listing = git(clone, "ls-tree", "-r", "-z", "--name-only", tip)
    if listing is None:  # never read a failed listing as "every deleted file is gone"
        return [f"{len(diff) // 2} files: cannot list {tip[:12]}"]
    at_tip = set(z(listing))
    out = []
    for meta, path in zip(diff[0::2], diff[1::2]):
        _, _, _, blob, status = meta.split()
        if status == "D":
            if path in at_tip:
                out.append(f"{path} (deleted)")
        elif (path, blob) not in seen:
            out.append(path)
    return out


def named(clone: str, wanted: set[str]) -> tuple[set[str], dict[str, list[tuple[str, list[str]]]]] | None:
    """For a clone: the slice ids its default branch's commits name in `Jig-Spec` (rule 1), and for each slice
    another ref names on its first-parent line since its fork, that ref and the files of it the default branch
    lacks (rule 2, ADR-0084), for the `wanted` slices only: a ref naming none of them is never diffed. None when
    it is no git checkout."""
    top = git(clone, "rev-parse", "--show-toplevel") if os.path.isdir(clone) else None
    if not top or os.path.realpath(top.strip()) != os.path.realpath(clone):
        return None
    tip = next((r for r in ("origin/HEAD", "HEAD") if git(clone, "rev-parse", "--verify", "-q", f"{r}^{{commit}}")), None)
    if not tip:
        return None
    tip = git(clone, "rev-parse", f"{tip}^{{commit}}").strip()
    ids, refs = trailer_ids(git(clone, "log", "--format=%B%x00", "--grep=Jig-Spec", tip)), {}
    for ref in sorted(set((git(clone, "for-each-ref", "--format=%(refname)", "refs/remotes", "refs/pull",
                               "refs/merge-requests") or "").split())):
        if not git(clone, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"):
            continue
        fork = (git(clone, "merge-base", tip, ref) or "").strip()
        names = trailer_ids(git(clone, "log", "--first-parent", "--format=%B%x00", "--grep=Jig-Spec", f"{fork}..{ref}")) if fork else set()
        names = names & wanted - ids
        lacking = unlanded(clone, tip, ref, fork) if names else None
        for sid in names if lacking is not None else ():
            refs.setdefault(sid, []).append((ref, lacking))
    return ids, refs


def why(r: str, sid: str, ids: set[str], refs: dict[str, list[tuple[str, list[str]]]]) -> str | None:
    """None when `r` landed slice `sid`; else the line that says why not."""
    if sid in ids or any(not lacking for _, lacking in refs.get(sid, [])):
        return None
    if sid not in refs:
        return f"{sid}: {r} has no commit naming it"
    ref, lacking = min(refs[sid], key=lambda x: len(x[1]))
    more = f" and {len(lacking) - 5} more" if len(lacking) > 5 else ""
    return f"{sid}: {r}: {ref} is not on its default branch: {', '.join(lacking[:5])}{more}"


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="landed.py", description=__doc__.split("\n\n")[0])
    p.add_argument("--base", required=True, help="the ref the flip PR merges into, e.g. origin/main")
    p.add_argument("--clones", required=True, help="folder holding <owner>/<name> clones of the code repos")
    a = p.parse_args(argv)
    for ref, what in ((a.base, f"base {a.base!r}"), ("HEAD", "HEAD")):
        if not git(".", "rev-parse", "--verify", "-q", f"{ref}^{{commit}}"):
            print(f"{what} is not a commit here")
            return 2
    me, missing, absent, cache = this_repo("."), [], [], {}
    landed: list[str] = []
    listed = subprocess.run(["git", "-C", ".", "ls-tree", "-r", "-z", "--full-tree", "--name-only", "HEAD"], capture_output=True)
    if listed.returncode:  # never read a failed listing as "nothing flipped"
        print(f"cannot list the slices at HEAD: {os.fsdecode(listed.stderr).strip()}")
        return 2
    try:  # the base's ids first: the code repos' trailers were checked against the workspace's default branch
        now, was = projects("HEAD"), projects(a.base)
    except ValueError as e:
        print(e)
        return 2
    flipped, folders = [], {**now, **was}
    for path in sorted(p for p in os.fsdecode(listed.stdout).split("\0") if p):  # -z: a non-ASCII name unquoted, never missed
        sid = slice_id(path, folders)
        fm = frontmatter(git(".", "cat-file", "blob", f"HEAD:{path}")) if sid else {}
        if sid and fm.get("status") == "done" and frontmatter(git(".", "cat-file", "blob", f"{a.base}:{path}")).get("status") != "done":
            flipped.append((sid, fm))
    wanted = {sid for sid, _ in flipped}
    for sid, fm in flipped:
        targets = [r for r in repos(fm) if not (REPO.fullmatch(r) and f"/{me}".endswith(f"/{r}"))]
        for r in targets:
            if not REPO.fullmatch(r):
                absent.append(f"{sid}: bad repos entry {r!r}")
                continue
            clone = os.path.join(a.clones, *r.split("/")[-2:])
            if clone not in cache:
                cache[clone] = named(clone, wanted)
            if cache[clone] is None:
                absent.append(f"{sid}: {r}: no git checkout at {clone}")
            elif line := why(r, sid, *cache[clone]):
                missing.append(line)
        if not targets and repos(fm):
            landed.append(f"{sid}: names only the workspace, nothing to check")
        elif targets and not any(x.startswith(f"{sid}:") for x in absent + missing):
            landed.append(f"{sid}: landed in {', '.join(targets)}")
    lines = absent + missing if absent or missing else landed or [f"no slice with repos: flipped to done since {a.base}"]
    print("\n".join(lines))
    return 2 if absent else 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
