#!/usr/bin/env python3
"""Has every repo a cross-repo slice names merged its code? (spec 147-04, ADR-0080)

Run in a workspace checkout before the PR that flips slices to `done` merges:

    python3 v3/tools/landed.py --base origin/main --clones ../clones

For each slice that is `done` at HEAD and not at --base, and has a `repos:` line, every entry
other than the workspace itself must be a git checkout at <clones>/<owner>/<name> whose default
branch (`origin/HEAD`, else `HEAD`) has a commit whose closing trailers name the slice in
`Jig-Spec`. Reads local clones only and never fetches. Not part of the plugin: it shares no code
with it, so it can be copied alone.

Exit 0: all landed. 1: a repo has no commit naming a slice. 2: a clone is missing, an entry or
the base is bad.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

SLICE = re.compile(r"^docs/specs/(\d+)-[^/]+/slice-(\d+)-[^/]*\.md$")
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


def named(clone: str) -> set[str] | None:
    """Slice ids that commits on the clone's default branch name in `Jig-Spec`; None when it is no git checkout."""
    top = git(clone, "rev-parse", "--show-toplevel") if os.path.isdir(clone) else None
    if not top or os.path.realpath(top.strip()) != os.path.realpath(clone):
        return None
    ref = next((r for r in ("origin/HEAD", "HEAD") if git(clone, "rev-parse", "--verify", "-q", f"{r}^{{commit}}")), None)
    out = git(clone, "log", "--format=%B%x00", "--grep=Jig-Spec", ref) if ref else None
    ids: set[str] = set()
    for msg in (out or "").split("\x00"):
        for line in closing_trailers(msg):
            k, _, v = line.partition(":")
            if k.strip() == "Jig-Spec":
                ids |= {x.strip() for x in v.split(",") if x.strip()}
    return ids if ref else None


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
    listed = subprocess.run(["git", "-C", ".", "ls-tree", "-r", "-z", "--full-tree", "--name-only", "HEAD", "docs/specs"], capture_output=True)
    if listed.returncode:  # never read a failed listing as "nothing flipped"
        print(f"cannot list the slices at HEAD: {os.fsdecode(listed.stderr).strip()}")
        return 2
    for path in sorted(p for p in os.fsdecode(listed.stdout).split("\0") if p):  # -z: a non-ASCII name unquoted, never missed
        m = SLICE.match(path)
        fm = frontmatter(git(".", "cat-file", "blob", f"HEAD:{path}")) if m else {}
        if not m or fm.get("status") != "done" or frontmatter(git(".", "cat-file", "blob", f"{a.base}:{path}")).get("status") == "done":
            continue
        sid, targets = f"{m.group(1)}-{m.group(2)}", [r for r in repos(fm) if not (REPO.fullmatch(r) and f"/{me}".endswith(f"/{r}"))]
        for r in targets:
            if not REPO.fullmatch(r):
                absent.append(f"{sid}: bad repos entry {r!r}")
                continue
            clone = os.path.join(a.clones, *r.split("/")[-2:])
            if clone not in cache:
                cache[clone] = named(clone)
            ids = cache[clone]
            if ids is None:
                absent.append(f"{sid}: {r}: no git checkout at {clone}")
            elif sid not in ids:
                missing.append(f"{sid}: {r} has no commit naming it")
        if not targets and repos(fm):
            landed.append(f"{sid}: names only the workspace, nothing to check")
        elif targets and not any(x.startswith(f"{sid}:") for x in absent + missing):
            landed.append(f"{sid}: landed in {', '.join(targets)}")
    lines = absent + missing if absent or missing else landed or [f"no slice with repos: flipped to done since {a.base}"]
    print("\n".join(lines))
    return 2 if absent else 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
