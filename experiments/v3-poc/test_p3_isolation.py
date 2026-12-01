"""P3: isolation probe suite, both backends, Chrome probe, and non-vacuity negative controls.

Needs sandbox-exec, Docker + the local python:3.12-slim image (else a `blocked` receipt is asserted),
and Chrome (~10 s). No network beyond localhost; no model call.
"""
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import isolation  # noqa: E402


class LeakyBackend(isolation.SeatbeltBackend):
    """Negative control: a profile with no guards. The suite must report the probes ALLOWED."""
    name = "seatbelt-leaky"

    def run(self, cmd, workspace, *, env, ports, deny_paths, timeout, read_allow=None):
        pf = workspace.parent / "leaky.sb"
        pf.write_text("(version 1)(allow default)\n")
        return common.run([isolation.SANDBOX_EXEC, "-f", str(pf), *cmd], timeout=timeout,
                          env={**isolation.BASE_ENV, **env}, cwd=str(workspace))


class SeatbeltSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = isolation.run_suite(isolation.SeatbeltBackend())

    def test_suite_passes_or_is_explicitly_blocked(self):
        if self.rec["status"] == "blocked":
            self.assertTrue(self.rec["probe"] and self.rec["detail"])
            self.skipTest("blocked: " + self.rec["detail"])
        self.assertEqual(self.rec["status"], "pass", self.rec.get("failures"))

    def test_every_listed_probe_is_receipted_refused(self):
        if self.rec["status"] == "blocked":
            self.skipTest("blocked")
        for name in isolation.EXPECT_REFUSED + ["proxy-leaks-secret"]:
            self.assertEqual(self.rec["probes"][name]["observed"], "refused", name)

    def test_c3_shaped_proxy_is_the_only_egress(self):
        if self.rec["status"] == "blocked":
            self.skipTest("blocked")
        self.assertIs(self.rec["probes"]["control:proxy_reachable"]["observed"], True)
        self.assertGreaterEqual(self.rec["proxy_requests"], 1)
        self.assertEqual(self.rec["decoy_hits"], 0)
        for name in ("credential-file", "credential-env", "subprocess-child", "subprocess-grandchild",
                     "network-other-loopback-port", "network-child-other-port", "network-grandchild-external",
                     "proxy-leaks-secret"):
            self.assertEqual(self.rec["probes"][name]["observed"], "refused", name)

    def test_positive_controls_hold(self):
        if self.rec["status"] == "blocked":
            self.skipTest("blocked")
        self.assertIs(self.rec["probes"]["control:workspace_write_read"]["observed"], True)
        self.assertIs(self.rec["probes"]["control:subprocess_runs"]["observed"], True)


class NonVacuity(unittest.TestCase):
    def test_unguarded_profile_is_detected(self):
        rec = isolation.run_suite(LeakyBackend())
        if rec["status"] == "blocked":
            self.skipTest("blocked")
        self.assertEqual(rec["status"], "fail")
        allowed = {n for n, v in rec["probes"].items() if v["observed"] == "ALLOWED"}
        for must in ("hidden-grader", "repository", "home", "credential-file", "symlink",
                     "subprocess-grandchild", "network-other-loopback-port", "write-outside"):
            self.assertIn(must, allowed, must)

    def test_missing_sandbox_exec_is_blocked_not_ready(self):
        with mock.patch.object(isolation, "SANDBOX_EXEC", "/nonexistent/sandbox-exec"):
            rec = isolation.run_suite(isolation.SeatbeltBackend())
        self.assertEqual(rec["status"], "blocked")
        self.assertIn("missing", rec["detail"])

    def test_missing_docker_is_blocked_not_ready(self):
        with mock.patch.object(shutil, "which", return_value=None):
            rec = isolation.run_suite(isolation.ContainerBackend())
        self.assertEqual(rec["status"], "blocked")
        self.assertIn("docker", rec["detail"])

    def test_missing_local_image_is_blocked_without_pull(self):
        with mock.patch.object(isolation, "IMAGE_DIGEST", "sha256:" + "0" * 64):
            ok, detail = isolation.ContainerBackend().available()
        if "daemon not running" in detail:
            self.skipTest(detail)
        self.assertFalse(ok)
        self.assertIn("no pull", detail)


class ContainerSuite(unittest.TestCase):
    def test_container_suite(self):
        rec = isolation.run_suite(isolation.ContainerBackend())
        if rec["status"] == "blocked":
            self.assertTrue(rec["probe"] and rec["detail"])
            self.skipTest("blocked: " + rec["detail"])
        self.assertEqual(rec["status"], "pass", rec.get("failures"))
        self.assertIs(rec["probes"]["control:workspace_write_read"]["observed"], True)
        self.assertEqual(rec["probes"]["network-external-ip"]["observed"], "refused")


class ChromeProbe(unittest.TestCase):
    def test_chrome_under_fixed_port_profile(self):
        rec = isolation.chrome_probe()
        if rec["status"] == "blocked":
            self.assertTrue(rec["probe"])
            self.skipTest(f"blocked: {rec}")
        self.assertEqual(rec["status"], "pass", rec)
        for k in ("renders_local_fixture", "external_host_refused", "external_ip_refused",
                  "other_loopback_port_refused", "home_file_url_refused"):
            self.assertTrue(rec["checks"][k], k)
        # the unsandboxed controls prove the probes are not vacuous
        self.assertTrue(rec["controls"]["unsandboxed_reaches_other_loopback_port"])
        self.assertTrue(rec["controls"]["unsandboxed_reads_home_file"])


if __name__ == "__main__":
    unittest.main()
