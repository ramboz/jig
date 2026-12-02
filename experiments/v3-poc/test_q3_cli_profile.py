"""Q3: deny-default CLI preflight profile; every permit proven needed by drop-one; a missing permit => blocked
naming the failing probe. No model call (no credential; stub 403 proxy only)."""
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import preflight  # noqa: E402

CLI = common.copilot_cli_path()


class CliProfileText(unittest.TestCase):
    def test_deny_default_no_allow_default_no_keychain(self):
        p = preflight.cli_profile(Path("/tmp/x/copilot"), Path("/tmp/w"), 18899)
        self.assertIn("(deny default)", p)
        self.assertNotIn("(allow default)", p)
        self.assertNotIn("SecurityServer", p)
        self.assertNotIn("Keychains", p)
        self.assertNotIn(str(Path.home()) + '"', p)

    def test_drop_removes_exactly_one_permit(self):
        full = preflight.cli_profile(Path("/tmp/x/copilot"), Path("/tmp/w"), 18899)
        for k in preflight.CLI_PERMITS:
            self.assertEqual(full.count("(allow"), preflight.cli_profile(Path("/tmp/x/copilot"), Path("/tmp/w"), 18899, drop=k).count("(allow") + 1, k)


@unittest.skipUnless(CLI and Path(CLI).exists() and Path("/usr/bin/sandbox-exec").exists(), "CLI/sandbox-exec missing")
class DropOne(unittest.TestCase):
    def test_every_permit_is_needed(self):
        cli = Path(CLI).resolve()
        for k in preflight.CLI_PERMITS:
            with self.subTest(dropped=k):
                work = Path(tempfile.mkdtemp(prefix="v3p-q3t-", dir="/tmp")).resolve()
                try:
                    res = preflight.run_cli_probes(cli, work, common.CLI_PROXY_PORT, drop=k)
                finally:
                    shutil.rmtree(work, ignore_errors=True)
                self.assertIsNotNone(res["failed"], f"dropping {k} did not break any probe -> permit unproven")

    def test_full_profile_passes_all_three_probes(self):
        cli = Path(CLI).resolve()
        work = Path(tempfile.mkdtemp(prefix="v3p-q3t-", dir="/tmp")).resolve()
        try:
            res = preflight.run_cli_probes(cli, work, common.CLI_PROXY_PORT)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        self.assertIsNone(res["failed"], res)
        self.assertEqual(set(res["probes"]), {"--version", "--help", "no-credential-start"})
        self.assertEqual(res["connect_targets"], ["api.github.com:443"])

    def test_missing_permit_is_blocked_naming_the_probe(self):
        real = preflight.cli_profile

        def dropped(cli_real, work, port, drop=None):
            return real(cli_real, work, port, drop="exec-cli")

        with mock.patch.object(preflight, "cli_profile", dropped):
            ver, _ = preflight.cli_probes(skip_network=True)
        self.assertEqual(ver["status"], "blocked")
        self.assertIn("probe --version", ver["detail"])


if __name__ == "__main__":
    unittest.main()
