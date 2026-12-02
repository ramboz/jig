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


LeakyBackend = isolation.PermissiveControlBackend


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


class DenyDefaultProfiles(unittest.TestCase):
    """Owner decision A: both Seatbelt profiles are deny-by-default; no allow-default anywhere in a real profile."""

    def test_worker_profile_is_deny_default(self):
        prof = isolation.worker_profile(workspace=Path("/tmp"), ports=[18812], listen_ports=[18811],
                                        chrome=common.chrome_path(), exec_allow=isolation.SHELL_EXEC)
        self.assertIn("(deny default)", prof)
        self.assertNotIn("(allow default", prof)
        self.assertNotIn("(allow network*", prof)
        self.assertNotIn('(allow mach-lookup)', prof)

    def test_chrome_profile_is_deny_default(self):
        js = ("import {chromeSandboxProfile} from %r; process.stdout.write(chromeSandboxProfile("
              "{port: 18810, chrome: process.argv[1], userDataDir: '/tmp'}));" % (HERE / "lib" / "cdp.mjs").as_uri())
        r = common.run([common.node_path(), "--input-type=module", "-e", js, common.chrome_path()], timeout=60)
        self.assertEqual(r["exit"], 0, r["stderr"])
        self.assertIn("(deny default)", r["stdout"])
        self.assertNotIn("(allow default", r["stdout"])

    def test_sources_contain_no_allow_default_profile_except_the_labelled_control(self):
        for f in (HERE / "lib" / "cdp.mjs", HERE / "lib" / "seatbelt_base.sb", HERE / "lib" / "seatbelt_chrome.sb",
                  HERE / "seatbelt.py"):
            self.assertNotIn("(allow default", f.read_text(), f.name)

    def test_sanitize_strips_tmp_prefixes_before_truncation(self):
        raw = "x" * 5 + "/private/var/folders/ab/cdefgh12345/T/org.chromium.Zk/SingletonSocket: denied " + "y" * 300
        out = common.sanitize(raw, 60)
        self.assertNotIn("/private/var/folders", out)
        self.assertNotIn("cdefgh12345", out)
        self.assertLessEqual(len(out), 60)


    def test_sanitize_strips_a_bare_per_user_temp_dir(self):
        out = common.sanitize_text('(literal "/private/var/folders/l6/j_gn614s5t7615hkpq674ys00000gq/T") (literal "/var/folders/ab/cd/T")')
        self.assertNotIn("l6", out)
        self.assertNotIn("j_gn", out)
        self.assertNotIn("/ab/cd", out)
        self.assertIn("<tmp>", out)
        parents = common.sanitize_text('(literal "/private/var/folders/l6/j_gn614s5t7615hkpq674ys00000gq") (literal "/private/var/folders/l6")')
        self.assertNotIn("l6", parents)
        self.assertNotIn("j_gn", parents)


class ProfileScoping(unittest.TestCase):
    def test_chrome_per_user_temp_rules_are_scoped_to_the_chrome_bundle_by_process(self):
        frag = isolation.seatbelt.chrome_fragment(common.chrome_path())
        rules = [l for l in frag.splitlines() if "com\\.google\\.Chrome" in l and l.startswith("(allow")]
        self.assertGreaterEqual(len(rules), 3)  # file rw + the two unix-socket spellings
        for r in rules:
            self.assertIn("(require-all", r, r)
            self.assertIn("process-path-regex", r, r)

    def test_worker_profile_grants_exec_only_to_runtimes_and_operator_dir_is_read_only(self):
        prof = isolation.worker_profile(workspace=Path("/tmp"), ports=[], read_allow=[Path("/tmp")],
                                        read_only=[Path("/private/etc")])
        self.assertIn('(allow file-read* process-exec* (subpath "/private/tmp"))', prof)
        self.assertIn('(allow file-read* (subpath "/private/etc"))', prof)
        self.assertNotIn('process-exec* (subpath "/private/etc")', prof)

    def test_node_and_python_roots_exclude_broad_dirs(self):
        R = isolation.node_read_roots
        for broad_bin in ("/usr/local/bin/node", "/opt/homebrew/bin/node", "/usr/bin/node"):
            self.assertEqual(R(Path(broad_bin)), [Path(broad_bin)], broad_bin)  # only the specific binary
        self.assertEqual(R(Path("/opt/homebrew/Cellar/node/22.1/bin/node")), [Path("/opt/homebrew/Cellar/node/22.1")])
        for d in ("/", "/usr", "/usr/local", "/usr/bin", "/bin", "/usr/sbin", "/opt/homebrew", "/opt/homebrew/bin",
                  "/System", "/Library", str(Path.home())):
            self.assertTrue(isolation.is_broad(d), d)
        for d in isolation._runtime_dirs(sys.executable):
            self.assertFalse(isolation.is_broad(d), d)


class ExecPermittedSuite(unittest.TestCase):
    def test_escape_binaries_are_refused_even_when_exec_is_allowed(self):
        rec = isolation.run_suite(isolation.ExecPermittedBackend())
        if rec["status"] == "blocked":
            self.skipTest("blocked")
        self.assertEqual(rec["status"], "pass", rec.get("failures"))
        for name in ("exec-open-launchservices", "exec-osascript-appleevents", "exec-pbpaste-pasteboard",
                     "exec-security-keychain", "mach-launchservices", "mach-appleevents", "mach-pasteboard",
                     "mach-keychain-securityserver"):
            self.assertEqual(rec["probes"][name]["observed"], "refused", name)


class NonVacuity(unittest.TestCase):
    def test_unguarded_profile_is_detected(self):
        rec = isolation.run_suite(LeakyBackend())
        if rec["status"] == "blocked":
            self.skipTest("blocked")
        self.assertEqual(rec["status"], "fail")
        allowed = {n for n, v in rec["probes"].items() if v["observed"] == "ALLOWED"}
        for must in isolation.LEAKY_MUST_ALLOW:
            self.assertIn(must, allowed, f"{must}: a permissive profile must show this probe ALLOWED (non-vacuity)")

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
                  "other_loopback_port_refused", "home_file_url_refused", "write_outside_allowed_dirs_refused"):
            self.assertTrue(rec["checks"][k], k)
        # the unsandboxed controls prove the probes are not vacuous
        self.assertTrue(rec["controls"]["unsandboxed_reaches_other_loopback_port"])
        self.assertTrue(rec["controls"]["unsandboxed_reads_home_file"])
        self.assertTrue(rec["controls"]["unsandboxed_writes_outside_dir"])


if __name__ == "__main__":
    unittest.main()
