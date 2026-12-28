"""The `jig` command: status, lint and --version."""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import files
from .lint import NO_TESTS, lint
from .version import version


def enter_root(*kinds: str) -> str:
    """Move to the nearest folder, up to the repo's top, that holds one of `docs/<kind>`; to the top when none does or the repo lists its
    projects. Outside a repo it stays. Returns the folder it was run in, named from the new one."""
    here = Path.cwd()
    top = files.repo_top(here) or here
    up = [] if (top / files.LIST).exists() else [p for p in (here, *here.parents) if p == top or top in p.parents]
    os.chdir(next((p for p in up if any((p / "docs" / k).is_dir() for k in kinds)), top))
    return os.path.relpath(here, Path.cwd())


def collect(here: str) -> list[dict]:
    """Every spec and slice in view, in number order: the shape of `--json`, version 1."""
    found, bad = files.read_list(Path("."))
    if bad:
        raise ValueError(f"{files.LIST}: {'; '.join(bad)}")
    out = []
    for project in files.in_view(found, here):
        specs = Path(project.folder, "specs")
        slices = files.slice_files(specs)
        for spec in sorted(specs.glob("*/spec.md")):
            fm, rows = files.split(files.read(spec))[0] or {}, []
            for f in (f for f in slices if f.parent == spec.parent):
                sfm = files.split(files.read(f))[0] or {}
                rows.append({"id": files.slice_id(project, f), "path": f.as_posix(), "status": sfm.get("status", "?"),
                             "repos": files.listing(sfm.get("repos")), "tests": files.listing(sfm.get("tests")) or [],
                             "spec_trailer": False, "review": None})  # version 1 has them; there are no trailers any more (ADR-0001)
            out.append({"project": project.name, "id": project.prefix + spec.parent.name, "path": spec.as_posix(),
                        "status": fm.get("status", "?"), "release": fm.get("release") or None, "slices": rows})
    return out


def render(specs: list[dict], show_all: bool) -> str:
    """Open slices, ready ones first; with show_all, every spec and slice in number order."""
    if not specs:
        return "no specs found"
    unknown = files.unknown_statuses([(x["id"] or Path(x["path"]).name, x["status"]) for spec in specs for x in spec["slices"]])
    every, todo, hidden = [], [], 0
    for spec in specs:
        every.append(f"{spec['id']}: {spec['status']}")
        if not spec["slices"] and spec["status"] != "done":
            todo.append((2, f"  no slices yet  {spec['status']}  ({spec['id']})"))
        for x in spec["slices"]:
            every.append(f"  {x['id'] or Path(x['path']).name}  {x['status']}")
            if x["status"] == "done":
                hidden += 1
            else:
                todo.append((x["status"] != "ready", f"{every[-1]}  ({spec['id']})"))
    if show_all:
        return "\n".join(every + unknown)
    rows = [row for _, row in sorted(todo, key=lambda t: t[0])]
    if hidden:
        rows.append(f"{hidden} done slice{'s' * (hidden != 1)} hidden; jig status --all")
    return "\n".join((rows or ["nothing open"]) + unknown)


def main(argv: list[str]) -> int:
    if argv == ["--version"]:
        found = version()
        print(f"jig {found}" if found else "jig: the version could not be read from .plugin/plugin.json", file=sys.stdout if found else sys.stderr)
        return 0 if found else 1
    p = argparse.ArgumentParser(prog="jig")
    sub = p.add_subparsers(dest="cmd", required=True)
    st = sub.add_parser("status", help="list the specs and slices")
    st.add_argument("--all", action="store_true", help="the done ones too")
    st.add_argument("--json", action="store_true")
    sub.add_parser("lint", help="check the spec, slice and decision files").add_argument("paths", nargs="*")
    a = p.parse_args(argv)
    if a.cmd == "status":
        try:
            specs = collect(enter_root("specs"))
        except ValueError as e:
            print(f"jig status: {e}", file=sys.stderr)
            return 1
        print(json.dumps({"version": 1, "specs": specs}) if a.json else render(specs, a.all))
        return 0
    if a.paths:  # named from the current folder
        found = lint(a.paths)
    else:
        here = enter_root("specs", "decisions")
        view = files.in_view(files.read_list(Path("."))[0], here)
        found = [f"{files.LIST}: LINT_PROJECTS: {b}" for b in files.list_problems(Path("."))] + lint(
            [d for v in view for k in ("specs", "decisions") if os.path.isdir(d := os.path.normpath(f"{v.folder}/{k}"))])
    for line in found:  # it may quote a pull request: a line break or `##[` in it could start a GitHub Actions command
        print(line.replace("\r", "\\r").replace("\n", "\\n").replace("##[", "## ["))
    return 1 if any(not line.endswith(NO_TESTS) for line in found) else 0
