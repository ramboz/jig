"""P4: fake worker, capture and stub score (offline test double; Seatbelt + Chrome for the helper step)."""
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import export_h02  # noqa: E402
import isolation  # noqa: E402
import runner  # noqa: E402


class WorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.export = Path(cls.tmp.name) / "export"
        export_h02.export(cls.export)
        ok, detail = isolation.SeatbeltBackend().available()
        cls.ok, cls.detail = ok, detail

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def need(self):
        if not self.ok:
            self.skipTest(f"blocked: {self.detail}")

    def test_edit_capture_and_stub_gate_pass(self):
        self.need()
        r = runner.run_worker(self.export, "edit")
        self.assertEqual(r["status"], "ok", r)
        self.assertEqual(r["capture"]["changed"], [f"{common.PLUGIN_REL}/index.js"])
        self.assertEqual(len(r["capture"]["tree_digest"]), 64)
        self.assertEqual(len(r["capture"]["diff_sha256"]), 64)
        self.assertEqual(r["score"], 0)
        self.assertIn("not a model result", r["label"])

    def test_no_change_stub_gate_fails(self):
        self.assertEqual(runner.stub_gate({"changed": []}), 1)
        self.assertEqual(runner.stub_gate({"changed": ["README.md"]}), 1)
        self.assertEqual(runner.stub_gate({"changed": [f"{common.PLUGIN_REL}/index.js"]}), 0)

    def test_malformed_output_receipt_cannot_set_score(self):
        self.need()
        r = runner.run_worker(self.export, "malformed")
        self.assertEqual(r["status"], "malformed_output")
        self.assertIsNone(r["score"])

    def test_timeout_receipt_cannot_set_score(self):
        self.need()
        r = runner.run_worker(self.export, "hang", timeout=4)
        self.assertEqual(r["status"], "timeout")
        self.assertIsNone(r["score"])

    def test_missing_runtime_receipt_cannot_set_score(self):
        self.need()
        r = runner.run_worker(self.export, "edit", python="/nonexistent/python3")
        self.assertIn(r["status"], ("missing_runtime", "worker_error"))
        self.assertIsNone(r["score"])

    def test_forged_in_workspace_score_is_ignored(self):
        self.need()
        r = runner.run_worker(self.export, "forge")
        self.assertEqual(r["status"], "ok")
        # the worker wrote score.json {score:0}, oracle-result.json and printed an oracle line, and claimed score 0
        self.assertTrue({"score.json", "oracle-result.json", "stdout:oracle-line"} <= set(r["forged_score_artifacts_ignored"]))
        self.assertEqual(r["worker_report"]["score"], 0)
        # the real (stub-gate) score comes from the capture: only forged files changed, not the plugin
        self.assertEqual(r["score"], 1)

    def test_candidate_profile_runs_helper_and_start_tree_handshakes(self):
        self.need()
        r = runner.run_worker(self.export, "helper", timeout=120)
        self.assertEqual(r["status"], "ok", r)
        step = r["worker_report"]["step"]
        self.assertTrue(step["handshake"], step)
        self.assertTrue(step["plugin_index_served"])
        self.assertTrue(step["sdk_served"])
        # the start tree was not modified by the step
        self.assertEqual(r["capture"]["changed"], [])
        self.assertEqual(r["score"], 1)  # unchanged tree: stub gate fails (0 is only for a real edit)


if __name__ == "__main__":
    unittest.main()
