"""P7: end-to-end offline run test (real Chrome + Seatbelt; ~2 min without calibration)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import run_h02_offline  # noqa: E402


class EndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.ev = Path(cls.tmp.name) / "evidence"
        cls.code = run_h02_offline.main(["--evidence", str(cls.ev), "--skip-calibration", "--skip-container", "--skip-minimality"])
        cls.s = json.loads((cls.ev / "summary.json").read_text())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_all_receipts_present(self):
        for name in ("preflight.json", "export.json", "isolation.json", "worker.json", "worker-modes.json", "grade.json", "summary.json"):
            self.assertTrue((self.ev / name).exists(), name)

    def test_labelled_offline_fake_worker_not_a_model_result(self):
        self.assertIn("offline / fake-worker", self.s["label"])
        self.assertIn("not a model result", self.s["label"])
        self.assertFalse(self.s["model_call_made"])

    def test_fake_worker_graded_by_real_h02_gate_via_servo(self):
        g = json.loads((self.ev / "grade.json").read_text())
        # an inert edit leaves the H02 bug in place: real grader score 1 (below threshold), failing checks 1,3,4
        self.assertEqual(g["gate"]["exit_code"], 1)
        self.assertEqual(g["failing_checks"], ["check1", "check3", "check4"])
        self.assertEqual(g["gate_command"][1].endswith("gate.py"), True)

    def test_graded_tree_is_the_captured_tree(self):
        w = json.loads((self.ev / "worker.json").read_text())
        g = json.loads((self.ev / "grade.json").read_text())
        self.assertEqual(w["capture"]["tree_digest"], g["graded_tree_digest"])
        self.assertTrue(g["candidate_unchanged_by_grader"])
        self.assertEqual(w["score_stub_gate"], 0)  # stub gate (edit present) is distinct from the H02 grade

    def test_leak_check_and_isolation_receipts(self):
        e = json.loads((self.ev / "export.json").read_text())
        self.assertEqual(e["leaks"], [])
        i = json.loads((self.ev / "isolation.json").read_text())
        self.assertEqual(i["suites"][0]["status"], "pass")
        self.assertEqual(i["chrome"]["status"], "pass")

    def test_receipts_have_no_home_or_tmp_paths_or_hidden_note_text(self):
        import export_h02
        for p in self.ev.glob("*.json"):
            text = p.read_text()
            self.assertNotIn(str(Path.home()), text, p.name)
            self.assertNotIn("/private/var/folders", text, p.name)
            self.assertNotIn("/var/folders/", text, p.name)
        self.assertEqual(export_h02.receipt_leaks(self.ev), [])

    def test_every_p4_mode_has_a_durable_receipt_with_a_distinct_status(self):
        m = json.loads((self.ev / "worker-modes.json").read_text())["modes"]
        self.assertEqual({k: v["status"] for k, v in m.items()},
                         {"helper-handshake": "ok", "malformed": "malformed_output", "timeout": "timeout",
                          "missing-runtime": "missing_runtime", "forged-score": "ok"})
        self.assertTrue(m["helper-handshake"]["worker_report"]["step"]["handshake"])
        for k in ("malformed", "timeout", "missing-runtime"):
            self.assertIsNone(m[k]["score_stub_gate"], k)
        self.assertEqual(m["forged-score"]["score_stub_gate"], 1)  # forged artifacts ignored

    def test_isolation_receipt_has_deny_default_exec_variant_and_permissive_control(self):
        i = json.loads((self.ev / "isolation.json").read_text())
        self.assertEqual([x["backend"] for x in i["suites"]][:2], ["seatbelt", "seatbelt-exec-permitted"])
        self.assertTrue(all(x["status"] == "pass" for x in i["suites"][:2]))
        self.assertEqual(i["permissive_control"]["status"], "pass")
        self.assertIn("network-external-ip", i["permissive_control"]["allowed"])
        self.assertIn("network-grandchild-external", i["permissive_control"]["allowed"])

    def test_exit_code_is_pipeline_health_not_the_score(self):
        self.assertEqual(self.code, 0)


if __name__ == "__main__":
    unittest.main()
