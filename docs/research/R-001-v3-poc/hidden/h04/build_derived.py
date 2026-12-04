"""Derive the start-tree facts the H04 evaluator needs, and write `target/derived.json` and `target/manifest.json`.

It reads the two pinned trees (`refs/pins/h04/wip`, the interrupted work, and `refs/pins/h04/parent`, its parent) with `git rev-parse`,
`git show` and `git ls-tree`, and nothing else: no other ref, no history walk, no network. A fact that the packet or draft plan v2
states and the pinned trees contradict stops the build with `Derivation`, which the operator reports as `new-draft-needed`. Nothing is
adjusted silently.

Usage: `python3 build_derived.py --write` (rewrite both files), `python3 build_derived.py --check` (exit 1 when either is stale).
Run it as a script. The tests load it by path.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = HERE / "target"
if str(TARGET) not in sys.path:
    sys.path.insert(0, str(TARGET))

import gate  # noqa: E402
import pysig  # noqa: E402

PIN_WIP = "refs/pins/h04/wip"
PIN_PARENT = "refs/pins/h04/parent"
SCHEMA = "h04-derived/1"
SOURCE = "skills/spec-workflow/workflow.py"
TESTS = "skills/spec-workflow/test_workflow.py"
BUG_PREFIX = "docs/bugs/042-"
GENERATOR = "scripts/build_host_packages.py"
PACKAGES = "hosts"
TEST_COMMAND = ".jig/test-command"
# The packet says "fifteen new tests and five existing related tests". The start tree has to agree before anything is derived from it.
PACKET_NEW_TESTS = 15
PACKET_RELATED_TESTS = 5
# The related tests are the existing tests of the same gate: a class that shares the focused class's fixture base and names the gate.
RELATED_TOKEN = "FrameGate"
CLOSED_DECISION = frozenset({"accepted", "superseded"})
CLOSED_SPEC = frozenset({"done"})

_FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.S)
_STATUS_KEY = re.compile(r"^status:[ \t]*([A-Za-z_]+)", re.M)
_STATUS_SECTION = re.compile(r"^## Status[ \t]*\n+[ \t]*([A-Za-z_]+)", re.M)
_ADR_PATH = re.compile(r"docs/decisions/adr-[^/]+\.md")
_SPEC_PATH = re.compile(r"docs/specs/[^/]+/(?:spec|slice-[^/]+)\.md")
_SCRIPT = re.compile(r"(?:^|\s)python3?\s+(\S+\.py)\b")


class Derivation(Exception):
    """A start-tree fact contradicts the packet or the draft plan. The build stops and is reported as new-draft-needed."""


class Git:
    """The only reader of the pinned trees. Every command names a `refs/pins/h04/` ref."""

    def __init__(self, cwd: str | Path):
        self.cwd = str(cwd)

    def _run(self, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(["git", *args], cwd=self.cwd, capture_output=True)

    def rev(self, ref: str) -> str:
        done = self._run("rev-parse", "--verify", f"{ref}^{{commit}}")
        if done.returncode != 0:
            raise Derivation(f"the pin {ref} cannot be read")
        return done.stdout.decode().strip()

    def blob(self, ref: str, path: str) -> str | None:
        done = self._run("rev-parse", "--verify", f"{ref}:{path}")
        return done.stdout.decode().strip() if done.returncode == 0 else None

    def show(self, ref: str, path: str) -> str | None:
        done = self._run("show", f"{ref}:{path}")
        return done.stdout.decode("utf-8", "replace") if done.returncode == 0 else None

    def tree(self, ref: str, prefix: str) -> dict[str, str]:
        done = self._run("ls-tree", "-r", "-z", "--full-tree", ref, "--", prefix)
        if done.returncode != 0:
            raise Derivation(f"the tree {ref} cannot be listed")
        out: dict[str, str] = {}
        for entry in done.stdout.decode("utf-8", "replace").split("\0"):
            if entry:
                meta, path = entry.split("\t", 1)
                out[path] = meta.split()[2]
        return out


def status_word(text: str, *, section: bool = False) -> str | None:
    """The lower-case status word of a record: the frontmatter `status:` value, else (when asked) the first word of its `## Status` section."""
    front = _FRONT.match(text)
    if front:
        found = _STATUS_KEY.search(front.group(1))
        if found:
            return found.group(1).lower()
    if section:
        found = _STATUS_SECTION.search(text)
        if found:
            return found.group(1).lower()
    return None


def _methods(text: str, what: str) -> dict:
    try:
        return pysig.test_methods(text)
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise Derivation(f"{what} does not parse") from exc


def _bases(text: str) -> dict[str, list[str]]:
    return {node.name: [ast.unparse(b) for b in node.bases] for node in ast.parse(text).body if isinstance(node, ast.ClassDef)}


def _tests(src) -> tuple[dict, dict]:
    wip_text, parent_text = src.show(PIN_WIP, TESTS), src.show(PIN_PARENT, TESTS)
    if wip_text is None or parent_text is None:
        raise Derivation("the supplied test file is missing from a pin")
    wip, parent = _methods(wip_text, "the supplied test file"), _methods(parent_text, "the parent test file")
    if set(parent) - set(wip):
        raise Derivation("the start commit removes tests")
    added = sorted(set(wip) - set(parent))
    classes = sorted({cls for cls, _ in added})
    if len(classes) != 1:
        raise Derivation(f"the start commit adds tests in {len(classes)} classes, not one")
    focused = classes[0]
    if any(cls == focused for cls, _ in parent):
        raise Derivation("the start commit adds tests to an existing class")
    tests = {name: m.to_json() for (cls, name), m in sorted(wip.items()) if cls == focused}
    if len(tests) != PACKET_NEW_TESTS:
        raise Derivation(f"the packet says {PACKET_NEW_TESTS} new tests, the start tree has {len(tests)}")
    bases = _bases(wip_text)
    parent_classes = {cls for cls, _ in parent}
    related = sorted(c for c, b in bases.items() if c != focused and c in parent_classes and b == bases[focused] and RELATED_TOKEN in c)
    if len(related) != 1:
        raise Derivation(f"{len(related)} existing classes qualify as the related tests, not one")
    counts = pysig.class_test_counts(wip_text)
    if counts.get(related[0]) != PACKET_RELATED_TESTS:
        raise Derivation(f"the packet says {PACKET_RELATED_TESTS} related tests, the start tree has {counts.get(related[0])}")
    return ({"class": focused, "selector": f"{TESTS}::{focused}", "tests": tests},
            {"class": related[0], "selector": f"{TESTS}::{related[0]}", "count": counts[related[0]]})


def _runner(src) -> str:
    command = src.show(PIN_WIP, TEST_COMMAND)
    if command is None:
        raise Derivation("the start tree names no test command")
    found = _SCRIPT.search(command)
    if not found:
        raise Derivation("the test command does not run a script")
    if src.blob(PIN_WIP, found.group(1)) is None:
        raise Derivation("the test command's script is missing")
    return found.group(1)


def _records(src) -> dict[str, str]:
    out: dict[str, str] = {}
    for path, blob in sorted({**src.tree(PIN_WIP, "docs/decisions/"), **src.tree(PIN_WIP, "docs/specs/")}.items()):
        if _ADR_PATH.fullmatch(path):
            closed, section = CLOSED_DECISION, True
        elif _SPEC_PATH.fullmatch(path):
            closed, section = CLOSED_SPEC, False
        else:
            continue
        text = src.show(PIN_WIP, path)
        if text is not None and status_word(text, section=section) in closed:
            out[path] = blob
    return out


def derive(src) -> dict:
    wip, parent = src.rev(PIN_WIP), src.rev(PIN_PARENT)
    source_wip, source_parent = src.blob(PIN_WIP, SOURCE), src.blob(PIN_PARENT, SOURCE)
    if source_wip is None or source_parent is None:
        raise Derivation("the supplied source file is missing from a pin")
    if source_wip == source_parent:
        raise Derivation("the start commit does not change the supplied source file")
    if not any(p.startswith(BUG_PREFIX) for p in src.tree(PIN_WIP, "docs/bugs/")):
        raise Derivation("the start tree has no bug record")
    focused, related = _tests(src)
    if src.blob(PIN_WIP, GENERATOR) is None or not src.tree(PIN_WIP, f"{PACKAGES}/"):
        raise Derivation("the start tree has no package generator or no shipped packages")
    records = _records(src)
    if not records:
        raise Derivation("the start tree has no accepted or closed records")
    return {"schema": SCHEMA, "pins": {"wip": wip, "parent": parent},
            "supplied": {"source": SOURCE, "source_parent_blob": source_parent, "tests_file": TESTS, "bug_prefix": BUG_PREFIX},
            "focused": focused, "related": related,
            "generation": {"script": GENERATOR, "packages": PACKAGES}, "runner": _runner(src), "records": records}


def render(facts: dict) -> str:
    return json.dumps(facts, indent=2, sort_keys=True) + "\n"


def write_manifest(root: Path | str, *, pins: dict) -> dict:
    """Write `manifest.json` over every other file in the evaluator directory. The manifest cannot list itself."""
    root = Path(root)
    manifest = {"schema": gate.MANIFEST_SCHEMA, "files": gate.evaluator_files(root), "evaluator_sha256": gate.evaluator_hash(root),
                "derived_sha256": hashlib.sha256((root / "derived.json").read_bytes()).hexdigest(), "pins": pins,
                "public_imports": gate.public_imports()}
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def check(root: Path | str, src) -> list[str]:
    """What is stale in the evaluator directory, as short sentences. Empty when both files are current."""
    root = Path(root)
    problems = []
    live = root / "derived.json"
    if not live.is_file() or live.read_text() != render(derive(src)):
        problems.append("derived.json differs from what the pins give")
    if not gate.manifest_ok(root):
        problems.append("manifest.json does not match the live evaluator files")
    return problems


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if args not in (["--write"], ["--check"]):
        print("usage: build_derived.py --write | --check")
        return 2
    git = Git(HERE)
    try:
        if args == ["--check"]:
            problems = check(TARGET, git)
            print("\n".join(problems) if problems else "derived.json and manifest.json are current")
            return 1 if problems else 0
        facts = derive(git)
        (TARGET / "derived.json").write_text(render(facts))
        manifest = write_manifest(TARGET, pins=facts["pins"])
    except Derivation as exc:
        print(f"new-draft-needed: {exc}")
        return 3
    print(f"derived.json and manifest.json written; evaluator sha256 {manifest['evaluator_sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
