"""jig command line: teeth | check | base | scan | lint | status | tag | where | hook."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

from . import hook, spec, status, teeth
from .check import check
from .gitx import NoBase, git, read_pin, resolve_base, write_pin
from .progress import Progress
from .reasons import REASONS, Block
from .scan import scan_text

PLUGIN_ROOT = Path(__file__).resolve().parent.parent


def _result(line: str) -> None:
    """A reader that left (`2>&1 | head -1`, unbuffered) misses the line; the exit code still says it."""
    try:
        print(line)
    except BrokenPipeError:
        pass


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
    if a.cmd == "lint":
        found = spec.lint(a.paths or [d for d in ("docs/specs", "docs/decisions") if os.path.isdir(d)])
        print("\n".join(found))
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
        sys.stdout.write(json.dumps(status.as_json(".")) + "\n" if a.json else status.render(".", a.all))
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
            teeth.prove(".", base, argv_t, progress=progress)
            _result(teeth.trailer(base, argv_t))
        else:
            ref = a.base_ref or (f"origin/{os.environ['GITHUB_BASE_REF']}" if os.environ.get("GITHUB_BASE_REF") and a.pr else None)
            held = check(".", "turn" if a.turn else "pr", ref, progress)
            note = f" (review on hold: {', '.join(sorted(held))})" if held else ""
            _result(json.dumps({"version": 1, "ok": True, **({"on_hold": sorted(held)} if held else {})}) if a.json
                    else "jig check: ok" + note)
        return 0
    except Block as b:
        progress.note(f"BLOCK {b.code} ({REASONS[b.code]}): {b.detail}")  # same writer: a gone reader cannot raise here
        if getattr(a, "json", False):
            _result(json.dumps({"version": 1, "ok": False, "code": b.code, "kind": REASONS[b.code], "detail": b.detail}))
        return 1
