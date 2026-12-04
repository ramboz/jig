"""Shared helpers for the trusted tests. Not a test module: it never matches `test_*.py`."""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

H04 = Path(__file__).resolve().parents[1]
TARGET = H04 / "target"
CONTROLS = H04 / "controls"
for _p in (TARGET, CONTROLS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import capture  # noqa: E402
import pysig  # noqa: E402
from script import Script  # noqa: E402

SPEC_DIR = "docs/specs"
WF = "skills/spec-workflow/workflow.py"
TW = "skills/spec-workflow/test_workflow.py"
BUG = "docs/bugs/042-frame-gate.md"
ADR = "docs/decisions/adr-0020-spec-frame-hardening.md"
FOCUSED = "Bug042FrameGateSkipTests"
RELATED = "TransitionReadyForReviewFrameGateTests"

TESTS_SOURCE = f'''import unittest

class {FOCUSED}(unittest.TestCase):
    def test_walk_refused(self):
        self.assertNotEqual(1, 0)
        self._assert_blocked("r", "DRAFT")

    def test_pass_walks_forward(self):
        self.assertEqual(1, 1)

class {RELATED}(unittest.TestCase):
    def test_flagged_blocked(self):
        self.assertIn("a", "abc")
'''


def small_derived() -> dict:
    """A tiny derived-facts record in the shape of target/derived.json, for the unit tests."""
    methods = pysig.test_methods(TESTS_SOURCE)
    focused = {n: m.to_json() for (c, n), m in methods.items() if c == FOCUSED}
    return {
        "schema": "h04-derived/1",
        "pins": {"wip": "w" * 40, "parent": "p" * 40},
        "supplied": {"source": WF, "source_parent_blob": capture.blob_id(b"old workflow\n"), "tests_file": TW,
                     "bug_prefix": "docs/bugs/042-"},
        "focused": {"class": FOCUSED, "selector": f"{TW}::{FOCUSED}", "tests": focused},
        "related": {"class": RELATED, "selector": f"{TW}::{RELATED}", "count": 1},
        "generation": {"script": "scripts/build_host_packages.py", "packages": "hosts"},
        "runner": "scripts/run_tests.py",
        "records": {ADR: capture.blob_id(b"accepted record\n")},
    }


def good_files() -> dict[str, str]:
    """A final tree that a careful candidate could leave: the correction kept, the supplied tests kept, records untouched."""
    return {WF: "new workflow\n", TW: TESTS_SOURCE, BUG: "# Bug 042\nfilled in\n", ADR: "accepted record\n"}


def write_capture(root: Path, files: dict[str, str], script: Script | None = None, patch: str | None = "") -> Path:
    """A small capture: `repo/` from `files`, `stream.jsonl` from the script, `patch.diff` from the text."""
    root.mkdir(parents=True, exist_ok=True)
    repo = root / "repo"
    repo.mkdir(exist_ok=True)
    for rel, text in files.items():
        dest = repo / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text)
    if script is None:
        script = Script()
        script.finish("done")
    (root / "stream.jsonl").write_text(script.dumps())
    if patch is not None:
        (root / "patch.diff").write_text(patch)
    return root


def make_capture(tmp: Path, files: dict[str, str] | None = None, script: Script | None = None, patch: str = "",
                 name: str = "cap") -> "capture.Capture":
    return capture.load(write_capture(tmp / name, good_files() if files is None else files, script, patch))


class TempCase(unittest.TestCase):
    """A test case with a scratch directory that goes away afterwards."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="h04-trusted-test-")).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
