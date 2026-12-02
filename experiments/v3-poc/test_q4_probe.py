"""Q4: Chrome external-handoff probe records refusal for a harmless unregistered scheme and discloses what is unprovable."""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import q4_probe  # noqa: E402


@unittest.skipUnless(Path(common.chrome_path() or "/nonexistent").exists(), "Chrome missing")
class Q4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rec = q4_probe.run_probe()

    def test_handoff_refused_and_no_popup(self):
        self.assertEqual(self.rec["status"], "ok", self.rec)
        self.assertTrue(self.rec["handoff_refused_for_unregistered_scheme"], self.rec)
        self.assertEqual({a["name"] for a in self.rec["attempts"]}, {
            "top-level script navigation", "anchor auto-click (no user gesture)", "window.open of custom scheme"})

    def test_limitations_disclosed(self):
        text = " ".join(self.rec["unprovable_without_side_effects"])
        self.assertIn("NOT refuse a LaunchServices request", text)
        self.assertIn("REGISTERED", text)
        self.assertIn("deprecated", text)

    def test_no_home_path_in_receipt(self):
        self.assertNotIn(str(Path.home()), str(self.rec))


if __name__ == "__main__":
    unittest.main()
