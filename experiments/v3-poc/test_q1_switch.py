"""Q1 (125-01b): the test-only grader switch is recorded and fenced. Fast: no Chrome (refusals happen before it)."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import grading  # noqa: E402


class SwitchFence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cand = Path(self.tmp.name)
        (self.cand / common.PLUGIN_REL).mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def test_non_calibration_grade_with_gates_off_refuses_with_exit_2(self):
        r = grading.grade(self.cand, test_gates_off=("host-only",))
        self.assertEqual(r["exit"], 2)
        self.assertEqual(r["status"], "refused")
        self.assertIn("outside an explicit calibration invocation", r["detail"])
        self.assertEqual(r["test_only_switches"]["gates_off"], ["host-only"])
        self.assertIs(r["test_only_switches"]["calibration"], False)

    def test_every_other_test_only_switch_also_refuses(self):
        for kw in ({"transform_test": True}, {"canary_broken": True}, {"test_gates_off": ("framing",)}):
            r = grading.grade(self.cand, **kw)
            self.assertEqual((r["exit"], r["status"]), (2, "refused"), kw)

    def test_ambient_env_switch_refuses_a_real_grade(self):
        with mock.patch.dict(os.environ, {"H02_GRADER_TEST_GATES_OFF": "host-only"}):
            r = grading.grade(self.cand)
        self.assertEqual((r["exit"], r["status"]), (2, "refused"))
        self.assertEqual(r["test_only_switches"]["ambient"], ["H02_GRADER_TEST_GATES_OFF"])

    def test_grader_itself_refuses_without_the_calibration_flag(self):
        # defence in depth: even if grading.py were bypassed, the grader process exits 2 and records why
        rep = self.cand / "report.json"
        env = {"PATH": "/usr/bin:/bin", "H02_CANDIDATE_DIR": str(self.cand), "H02_REPORT": str(rep),
               "H02_GRADER_TEST_GATES_OFF": "host-only"}
        r = common.run([common.node_path(), str(common.GRADER_DIR / "h02_grader.mjs")], env=env, timeout=60)
        self.assertEqual(r["exit"], 2, r["stderr"][-300:])
        data = json.loads(rep.read_text())
        self.assertIn("test-only switch set outside an explicit calibration invocation", data["env_error"])
        self.assertEqual(data["test_only_switches"]["gates_off"], ["host-only"])
        self.assertIs(data["test_only_switches"]["calibration"], False)

    def test_grader_with_calibration_flag_does_not_refuse_and_records_it(self):
        # no plugin dir -> still exit 2, but for the candidate reason, not the switch fence, and the switch is recorded
        rep = self.cand / "report.json"
        env = {"PATH": "/usr/bin:/bin", "H02_CANDIDATE_DIR": str(self.cand / "nonexistent"), "H02_REPORT": str(rep),
               "H02_GRADER_TEST_GATES_OFF": "framing", "H02_CALIBRATION": "1"}
        r = common.run([common.node_path(), str(common.GRADER_DIR / "h02_grader.mjs")], env=env, timeout=60)
        self.assertEqual(r["exit"], 2)
        data = json.loads(rep.read_text())
        self.assertIn("candidate plugin directory missing", data["env_error"])
        self.assertEqual(data["test_only_switches"], {"gates_off": ["framing"], "transform": False, "canary_broken": False, "calibration": True})

    def test_calibration_module_and_real_paths_use_the_flag_correctly(self):
        self.assertIn("calibration=True", (HERE / "calibrate.py").read_text())
        for f in ("run_h02_offline.py", "runner.py"):
            self.assertNotIn("calibration=True", (HERE / f).read_text(), f)


if __name__ == "__main__":
    unittest.main()
