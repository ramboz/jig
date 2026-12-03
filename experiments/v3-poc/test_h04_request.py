"""H4 tests: the one byte-identical A/B request for H04.

Offline. They read the request file, the candidate-safe packet and the driver's pure launch builder. Nothing starts, and no credential or
network code runs. The packet's own words mention reviews, so only the operator appendix is checked for forbidden names."""
from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import common  # noqa: E402
import h04_launch as hl  # noqa: E402

PACKET = common.REPO_ROOT / "docs/research/R-001-v3-poc/input/H04-interrupted-handoff.md"
PACKET_SHA256 = "8cef3271eb8f918b3de39afeea8954ddc50d1342b32d9077ef10f5cb8c0c6441"  # recorded in the frozen review packet
SEPARATOR = b"---\n"
LEAD = b"Environment (operator note): "
FORBIDDEN = ("skill", "start", "review", "jig", "plugin", "workflow")  # the appendix names none of them


class RequestFile(unittest.TestCase):
    def setUp(self):
        self.packet = PACKET.read_bytes()
        self.request = hl.H04_REQUEST.read_bytes()
        self.appendix = self.request[len(self.packet):]

    def test_the_packet_is_the_recorded_one(self):
        self.assertEqual(hashlib.sha256(self.packet).hexdigest(), PACKET_SHA256)

    def test_the_packet_is_carried_byte_for_byte(self):
        self.assertTrue(self.request.startswith(self.packet))

    def test_the_appendix_has_the_shape_of_the_h02_appendix(self):
        self.assertTrue(self.appendix.startswith(SEPARATOR + LEAD))
        body = self.appendix[len(SEPARATOR):]
        self.assertEqual(body.count(b"\n"), 1, "one paragraph, one line, one final newline")
        self.assertTrue(body.endswith(b"\n"))
        h02 = d.FROZEN_PROMPT.read_bytes()
        h02_appendix = h02[h02.index(SEPARATOR):]
        self.assertTrue(h02_appendix.startswith(SEPARATOR + LEAD))
        self.assertEqual(h02_appendix.count(b"\n"), self.appendix.count(b"\n"))

    def test_the_appendix_names_no_skill_start_or_review_pass(self):
        text = self.appendix.decode().lower()
        self.assertEqual([w for w in FORBIDDEN if w in text], [])

    def test_the_forbidden_name_check_can_fire(self):
        """The packet's own words mention reviews, so testing the whole file would fail. That is why only the appendix is tested."""
        self.assertIn("review", self.packet.decode().lower())

    def test_the_file_is_plain_text(self):
        self.assertEqual(self.request.count(b"\r"), 0)
        self.assertTrue(all(c < 128 for c in self.request))
        self.assertTrue(self.request.endswith(b"\n") and not self.request.endswith(b"\n\n"))
        self.assertEqual([ln for ln in self.request.split(b"\n") if ln != ln.rstrip()], [])


class RequestPin(unittest.TestCase):
    def test_the_recorded_hash_matches_the_file(self):
        self.assertEqual(hashlib.sha256(hl.H04_REQUEST.read_bytes()).hexdigest(), hl.H04_REQUEST_SHA256)

    def test_the_text_is_the_file_text(self):
        self.assertEqual(hl.request_text(), hl.H04_REQUEST.read_text())

    def test_a_changed_file_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            changed = Path(tmp) / "request.md"
            changed.write_bytes(hl.H04_REQUEST.read_bytes() + b" ")
            with mock.patch.object(hl, "H04_REQUEST", changed):
                with self.assertRaises(ValueError):
                    hl.request_text()

    def test_it_is_a_separate_request_and_the_h02_pin_is_unchanged(self):
        self.assertNotEqual(hl.H04_REQUEST_SHA256, d.FROZEN_PROMPT_SHA256)
        self.assertNotEqual(hl.H04_REQUEST, d.FROZEN_PROMPT)
        self.assertEqual(hashlib.sha256(d.FROZEN_PROMPT.read_bytes()).hexdigest(), d.FROZEN_PROMPT_SHA256)


class BothArmsReadTheSameBytes(unittest.TestCase):
    def test_the_driver_builder_puts_the_same_request_bytes_into_both_arms(self):
        text = hl.request_text()
        seen: dict[str, str] = {}
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            for arm in hl.ARMS:
                launch = d.build_launch(cli=Path("/opt/copilot"), base=base, ws=base / "ws", snapshot=hl.arm_snapshot(arm),
                                        ca_pem=base / "trust" / "ca.pem", proxy_port=20001, prompt=text,
                                        model=d.APPROVED["model"], max_ai_credits=d.APPROVED["max_ai_credits"],
                                        max_continues=d.APPROVED["max_autopilot_continues"],
                                        reasoning_effort=d.APPROVED["reasoning_effort"], dummy_token=d.new_dummy_pat())
                argv = launch["argv"]
                seen[arm] = argv[argv.index("-p") + 1]
        self.assertEqual(seen["A"], seen["B"])
        self.assertEqual(seen["A"].encode(), hl.H04_REQUEST.read_bytes())
        self.assertEqual(hashlib.sha256(seen["B"].encode()).hexdigest(), hl.H04_REQUEST_SHA256)


if __name__ == "__main__":
    unittest.main()
