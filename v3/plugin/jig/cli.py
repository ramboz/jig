"""jig command line: teeth | check | base | scan | lint | status | tag | where | hook."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from . import hook, projects, spec, status, teeth
from .check import check, lost_tests
from .gitx import NoBase, git, read_pin, resolve_base, write_pin
from .progress import Progress, one_line
from .reasons import GAPS, REASONS, Block
from .scan import scan_text

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
DOC_DIRS = ("docs/specs", "docs/decisions")


def _json(data: dict) -> str:
    """One line that quotes a PR: `##[` would be a GitHub Actions command, also inside a line."""
    return json.dumps(data).replace("##[", "##\\u005b")


def _result(line: str) -> None:
    """A reader that left (`2>&1 | head -1`, unbuffered) misses the line; the exit code still says it."""
    try:
        print(line)
    except BrokenPipeError:
        pass


def _summary(text: str) -> None:
    """Add to the job summary on GitHub Actions. Fixed words only, so a PR's text adds nothing of its own."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        try:
            with open(os.environ.get("GITHUB_STEP_SUMMARY") or os.devnull, "a") as fh:
                fh.write(text)
        except OSError:
            pass


def _warn_ci(gaps: list[Block], refused: bool = False) -> None:
    """On GitHub Actions: the gaps in plain words in the job summary, and one warning. Fixed words only, so a PR's text adds no command."""
    if not gaps or os.environ.get("GITHUB_ACTIONS") != "true":
        return
    words = list(dict.fromkeys(GAPS[g.code] for g in gaps))
    why = "The job fails for another reason: see its log." if refused else "Accepted gaps do not fail this job."
    try:
        print(f"::warning title=jig check::{'. '.join(words)}. {why}", file=sys.stderr)
    except OSError:  # the reader left
        pass
    _summary("### jig: not fully proven\n\n" + "".join(f"- {w}\n" for w in words) + f"\n{why}\n")


def _enter_root(cmd: str) -> str:
    """Move to the folder `cmd` works from, whatever subfolder it is run in: the repo's top, where CI runs too. `status` and `lint`
    read the nearest folder up to there that holds their files, unless the repo lists its projects. Outside a repo it is the current
    folder. Returns the folder it was run in, named from the new one: "." when it did not move."""
    try:
        here = Path.cwd()
    except OSError:  # the current folder is gone, such as a removed worktree
        return "."
    top = Path(git(".", "rev-parse", "--show-toplevel") or here)
    look = {"status": DOC_DIRS[:1], "lint": DOC_DIRS}.get(cmd, ()) if not (top / projects.LIST).exists() else ()
    up = [p for p in (here, *here.parents) if p == top or top in p.parents]
    if os.environ.get("JIG_SECRET_ALLOW_FILE"):  # a relative one is named from here
        os.environ["JIG_SECRET_ALLOW_FILE"] = os.path.abspath(os.environ["JIG_SECRET_ALLOW_FILE"])
    os.chdir(next((p for p in up if any((p / d).is_dir() for d in look)), top))
    return os.path.relpath(here, Path.cwd())


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="jig")
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("teeth")
    t.add_argument("--base")
    t.add_argument("test", nargs=argparse.REMAINDER)
    c = sub.add_parser("check")
    g = c.add_mutually_exclusive_group(required=True)
    g.add_argument("--turn", action="store_true")
    g.add_argument("--pr", action="store_true")
    c.add_argument("--base-ref")
    c.add_argument("--json", action="store_true")
    c.add_argument("--strict", action="store_true", help="refuse gaps too, at the first one")
    sub.add_parser("base").add_argument("ref", nargs="?")
    s = sub.add_parser("scan")
    s.add_argument("path", nargs="?")
    ln = sub.add_parser("lint")
    ln.add_argument("paths", nargs="*")
    st = sub.add_parser("status")
    st.add_argument("--all", action="store_true")
    st.add_argument("--json", action="store_true")
    sub.add_parser("tag").add_argument("pairs", nargs="+", metavar="key=value")
    sub.add_parser("where")
    h = sub.add_parser("hook")
    h.add_argument("event", choices=["session-start", "pre-tool-use", "stop"])
    a = p.parse_args(argv)

    if a.cmd == "hook":
        return hook.main(a.event, PLUGIN_ROOT)
    # `scan FILE` and `lint PATH` name a path from the current folder
    here = _enter_root(a.cmd) if a.cmd in ("check", "teeth", "status") or (a.cmd == "lint" and not a.paths) else "."
    if a.cmd == "lint":
        found = spec.lint(a.paths) if a.paths else projects.lint() + spec.lint(
            [d for d in projects.in_view(here, "specs", "decisions") if os.path.isdir(d)])
        print("\n".join(map(one_line, found)))
        return 1 if found else 0
    if a.cmd == "tag":  # the host logs the command; cost reports read it back
        bad = [x for x in a.pairs if not re.fullmatch(r"[a-z][a-z0-9_-]*=[^\s;&|'\"`()<>$*\\]+", x)]
        if bad:
            print(f"jig tag: expected lowercase key=value: {' '.join(bad)}", file=sys.stderr)
            return 2
        print("jig tag: " + " ".join(a.pairs))
        return 0
    if a.cmd == "base":  # this worktree's pin; JIG_BASE overrides it
        if a.ref:
            sha = git(".", "rev-parse", "--verify", "-q", f"{a.ref}^{{commit}}")
            if not sha or not write_pin(".", sha, git(".", "branch", "--show-current") or ""):
                print(f"jig base: cannot pin {a.ref!r}", file=sys.stderr)
                return 2
        pin = read_pin(".")
        print(f"jig base: {pin[0]} (pinned on {pin[1] or 'a detached HEAD'})" if pin else "jig base: none")
        return 0
    if a.cmd == "status":
        try:
            sys.stdout.write(json.dumps(status.as_json(".", here)) + "\n" if a.json else status.render(".", a.all, here))
        except Block as b:
            print(f"jig status: {b}", file=sys.stderr)
            return 1
        return 0
    if a.cmd == "where":
        print(f"python3 {PLUGIN_ROOT / 'bin' / 'jig'}")
        return 0
    if a.cmd == "scan":
        text = Path(a.path).read_text() if a.path else sys.stdin.read()
        rule = scan_text(text, a.path or "")
        if rule:
            print(f"SECRET: {rule}", file=sys.stderr)
        return 1 if rule else 0
    progress = Progress(sys.stderr, f"jig {a.cmd}: ")  # stdout keeps only the result line
    gaps: list[Block] = []
    lost: list[str] = []

    def name_gaps() -> None:  # --turn still fails on them: its exit code says whether the work is proven
        if lost:  # a note, never a gap: only a reader can tell a changed behaviour from a weakened test
            more = f" and {len(lost) - 10} more" if len(lost) > 10 else ""
            progress.note(f"existing tests that lost lines, for the reviewer to read: {', '.join(lost[:10])}{more}")
            if a.pr:
                _summary(f"### jig: tests to look at\n\n{len(lost)} existing test file{'s' * (len(lost) > 1)} lost lines or "
                         f"went away. The job log names {'the first 10' if len(lost) > 10 else 'them'}.\n\n")
        for g in gaps:
            progress.note(f"{'BLOCK' if a.turn else 'GAP'} {g.code} ({REASONS[g.code]}): {g.detail}")
    try:
        if a.cmd == "teeth":
            argv_t = a.test[1:] if a.test[:1] == ["--"] else a.test
            if not argv_t:
                print("usage: jig teeth [--base REF] -- <test command>", file=sys.stderr)
                return 2
            try:
                base = resolve_base(".", a.base)
            except NoBase as e:
                raise Block("NO_BASE", f"{e}; set JIG_BASE=<sha> or run `jig base <sha>`") from e
            if here != ".":
                progress.note(f"the test command runs from the repo root {Path.cwd()}, as in CI: name its files from there")
            teeth.prove(".", base, argv_t, progress=progress, show_red=True)
            _result(teeth.trailer(base, argv_t))
        else:
            ref = a.base_ref or (f"origin/{os.environ['GITHUB_BASE_REF']}" if os.environ.get("GITHUB_BASE_REF") and a.pr else None)
            strict = a.strict or hook._no_user()
            lost += lost_tests(".", ref)  # before the check runs the PR's test command, which could change what git says
            check(".", "turn" if a.turn else "pr", ref, progress, None if strict else gaps)
            name_gaps()
            if not a.turn:
                _warn_ci(gaps)
            found = [g.as_json() for g in gaps]
            if a.json:
                _result(_json({"version": 1, "ok": False, **found[0], "gaps": found} if a.turn and gaps else {"version": 1, "ok": True, "gaps": found}))
            elif not gaps:
                _result("jig check: ok")
            elif not a.turn:
                _result(f"jig check: {len(gaps)} gap{'s' * (len(gaps) > 1)}, nothing refused (--strict refuses gaps)")
            return 1 if a.turn and gaps else 0
        return 0
    except Block as b:
        name_gaps()
        if getattr(a, "pr", False):
            _warn_ci(gaps, refused=True)
        progress.note(f"BLOCK {b.code} ({REASONS[b.code]}): {b.detail}")  # same writer: a gone reader cannot raise here
        if b.code in hook.NEXT_STEP and hook._no_user():
            progress.note(hook.next_step(b.code))
        if getattr(a, "json", False):
            found = [g.as_json() for g in [*gaps, *[b] * (b.code in GAPS and not (b.code == "NO_BASE" and a.pr))]]
            _result(_json({"version": 1, "ok": False, **b.as_json(), "gaps": found}))
        return 1
