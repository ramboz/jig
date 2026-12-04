"""Trusted tests for `gate_grade.py`, the evaluator wiring of the H04 offline dry run (H9b).

A fake oracle script covers the counts-only contract and the scrubbed environment. One real test runs the stand-in dry run of an arm
through the real evaluator command and checks that the grade in the capture is counts only. `gate_grade.py` is loaded by path.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys
import unittest
from unittest import mock

import support

import checks
import gate


def load():
    spec = importlib.util.spec_from_file_location("h04_gate_grade", support.H04 / "gate_grade.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


gg = load()

FAKE = '''
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
seen = {k: os.environ.get(k) for k in ("GH_TOKEN", "H04_GATE_PYTHON", "H04_GATE_TEST_CHECKS_OFF")}
seen["argv"] = sys.argv[1:]
open(os.path.join(here, "seen.json"), "w").write(json.dumps(seen))
body = open(os.path.join(here, "answer.txt")).read()
print(body)
sys.exit(int(open(os.path.join(here, "exit.txt")).read()))
'''


def receipt(*, exit=1, failed=(), errors=()):
    return {"schema": gate.SCHEMA, "status": "ok", "exit": exit, "checks": {c: {"label": "PASS", "reason": "r"} for c in checks.CHECK_IDS},
            "failed": list(failed), "errors": list(errors), "refusal": None, "off": [], "calibration": False, "tree_sha256": None,
            "evaluator_sha256": "0" * 64}


class FakeOracleTests(support.TempCase):
    def setUp(self):
        super().setUp()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        (self.bin / "oracle.py").write_text(FAKE)
        self.oracle = [sys.executable, str(self.bin / "oracle.py")]

    def answer(self, body: str, code: int) -> None:
        (self.bin / "answer.txt").write_text(body)
        (self.bin / "exit.txt").write_text(str(code))

    def test_the_grade_is_counts_only(self):
        self.answer(json.dumps(receipt(exit=1, failed=["E3", "E7"], errors=[])), 1)
        got = gg.grade(self.tmp / "cap", oracle=self.oracle)
        self.assertEqual(got, {"status": "graded", "label": gg.LABEL, "exit": 1, "failed_count": 2, "error_count": 0})
        self.assertNotRegex(json.dumps(got), r"\bE[1-8]\b")

    def test_errors_are_counted_and_not_named(self):
        self.answer(json.dumps(receipt(exit=2, errors=["E2"])), 2)
        got = gg.grade(self.tmp / "cap", oracle=self.oracle)
        self.assertEqual((got["exit"], got["failed_count"], got["error_count"]), (2, 0, 1))

    def test_a_passing_capture_reports_zero_failures(self):
        self.answer(json.dumps(receipt(exit=0)), 0)
        got = gg.grade(self.tmp / "cap", oracle=self.oracle)
        self.assertEqual((got["status"], got["exit"], got["failed_count"], got["error_count"]), ("graded", 0, 0, 0))

    def test_output_that_is_not_a_receipt_is_ungraded(self):
        self.answer("not json", 7)
        got = gg.grade(self.tmp / "cap", oracle=self.oracle)
        self.assertEqual((got["status"], got["exit"], got["failed_count"]), ("ungraded", 7, None))
        self.assertNotIn("not json", json.dumps(got))

    def test_a_process_exit_that_differs_from_the_receipt_is_ungraded(self):
        self.answer(json.dumps(receipt(exit=1, failed=["E3"])), 0)
        self.assertEqual(gg.grade(self.tmp / "cap", oracle=self.oracle)["status"], "ungraded")

    def test_a_timeout_is_ungraded_and_never_raises(self):
        (self.bin / "slow.py").write_text("import time\ntime.sleep(30)\n")
        got = gg.grade(self.tmp / "cap", oracle=[sys.executable, str(self.bin / "slow.py")], timeout=1)
        self.assertEqual((got["status"], got["exit"]), ("ungraded", None))

    def test_the_oracle_sees_the_capture_and_a_scrubbed_environment(self):
        self.answer(json.dumps(receipt(exit=0)), 0)
        with mock.patch.dict(os.environ, {"GH_TOKEN": "secret-value", "H04_GATE_PYTHON": "ambient", "H04_GATE_TEST_CHECKS_OFF": "E3"}):
            gg.grade(self.tmp / "cap", oracle=self.oracle)
        seen = json.loads((self.bin / "seen.json").read_text())
        self.assertEqual(seen["argv"], ["--capture", str(self.tmp / "cap")])
        for name in ("GH_TOKEN", "H04_GATE_PYTHON", "H04_GATE_TEST_CHECKS_OFF"):
            self.assertIsNone(seen[name], name)

    def test_the_module_reaches_no_network_credential_or_launch(self):
        text = (support.H04 / "gate_grade.py").read_text()
        for word in ("socket", "urllib", "http.client", "requests", "c3_proxy", "run_trial", "GhAuthToken", "gh auth", "Popen"):
            self.assertNotIn(word, text)


class StandInDryRunTests(support.TempCase):
    """The real evaluator on a real stand-in capture. About a minute."""

    def test_the_dry_run_of_an_arm_grades_with_counts_only(self):
        import h04_seam
        dest = self.tmp / "capture"
        record = h04_seam.capture_dry_run("A", dest, grade=gg.grade)
        want = {"status": "graded", "label": gg.LABEL, "exit": 1, "failed_count": 2, "error_count": 0}
        self.assertEqual(record["grade"], want)
        on_disk = json.loads((dest / "capture.json").read_text())
        self.assertEqual(on_disk["grade"], want)
        self.assertIsNone(re.search(r"\bE[1-8]\b", (dest / "capture.json").read_text()))


if __name__ == "__main__":
    unittest.main()
