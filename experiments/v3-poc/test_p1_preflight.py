"""P1: preflight receipt (probe-only; no model call)."""
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import preflight  # noqa: E402


class PreflightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = preflight.run_preflight()

    def test_receipt_shape_and_label(self):
        r = self.rec
        self.assertIn(r["status"], ("ready", "blocked"))
        self.assertIn("offline", r["label"])
        for name in ("os", "seatbelt", "docker", "node", "python", "chrome", "copilot_cli_version",
                     "copilot_cli_no_credential_probe", "servo_gate", "jig_build"):
            self.assertIn(name, r["probes"], name)
            self.assertIn(r["probes"][name]["status"], ("ok", "blocked"))

    def test_ready_only_if_every_probe_ok(self):
        r = self.rec
        bad = [k for k, v in r["probes"].items() if v["status"] != "ok"]
        self.assertEqual(r["status"] == "ready", not bad)
        if bad:
            self.assertEqual(sorted(r["blocked_probes"]), sorted(bad))

    def test_no_credential_probe_is_fail_closed_with_recorded_egress(self):
        p = self.rec["probes"]["copilot_cli_no_credential_probe"]
        if p["status"] == "blocked":
            self.skipTest(p["detail"])
        self.assertIn("version", p)
        self.assertIsNotNone(p["exit"])
        self.assertNotEqual(p["exit"], 0)  # fail closed: no credential, stub 403 proxy
        self.assertIsInstance(p["connect_targets"], list)
        self.assertFalse(p["model_call_made"])

    def test_cli_probe_timeout_is_blocked_not_ok(self):
        real = common.run

        def fake(cmd, **kw):
            if "-p" in cmd and "offline preflight connectivity probe" in cmd:
                return {"exit": None, "timed_out": True, "stdout": "", "stderr": "", "missing": False}
            return real(cmd, **kw)

        with mock.patch.object(common, "run", fake):
            _, probe = preflight.cli_probes()
        if probe["status"] == "blocked" and "missing" in probe.get("detail", ""):
            self.skipTest(probe["detail"])
        self.assertEqual(probe["status"], "blocked")
        self.assertIn("inconclusive", probe["detail"])

    def test_docker_records_local_image_digest(self):
        d = self.rec["probes"]["docker"]
        if d["status"] == "ok":
            self.assertIn("191083cdf6c7", d["detail"])

    def test_executable_identities_hashed_and_home_sanitised(self):
        text = json.dumps(self.rec)
        self.assertNotIn(str(Path.home()), text)
        self.assertEqual(len(self.rec["probes"]["node"]["sha256"]), 64)

    def test_missing_executables_block_naming_the_probe(self):
        cases = {"V3POC_CHROME": "chrome", "V3POC_NODE": "node", "V3POC_COPILOT_CLI": "copilot_cli_version",
                 "V3POC_SERVO_GATE": "servo_gate"}
        for env, probe in cases.items():
            with self.subTest(missing=env), mock.patch.dict(os.environ, {env: "/nonexistent/exe"}):
                r = preflight.run_preflight(skip_cli_network_probe=True)
                self.assertEqual(r["status"], "blocked")
                self.assertIn(probe, r["blocked_probes"])
                self.assertEqual(r["probes"][probe]["status"], "blocked")


if __name__ == "__main__":
    unittest.main()
