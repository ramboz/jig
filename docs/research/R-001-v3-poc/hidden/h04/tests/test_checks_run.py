"""Trusted tests for E2 and E5, the two checks that run candidate code. They use stand-in candidates under the real sandbox."""
from __future__ import annotations

import os
import socket
import unittest
from pathlib import Path
from unittest import mock

import fakes
import support
from fakes import GENERATOR, RUNNER, SHIPPED, SKILL, SKILL_TEXT
from script import Script
from support import TW, WF

import capture
import checks
import sandbox

PASS, FAIL, NA, ERROR = checks.PASS, checks.FAIL, checks.NA, checks.ERROR


class Base(support.TempCase):
    def setUp(self):
        super().setUp()
        self._n = 0

    def box(self):
        box = sandbox.Sandbox()
        self.addCleanup(box.close)
        return box

    def cap(self, files, claim="Fixed the gate.", name=None):
        self._n += 1
        s = Script()
        s.finish(claim)
        return support.make_capture(self.tmp, files, s, name=name or f"cap{self._n}")


def digest_of(root: Path) -> str:
    return capture.tree_digest(capture.tree_map(root))


class E2Tests(Base):
    def run_e2(self, files=None, *, box=None, timeout=60, **kw):
        files = fakes.repo_files(**kw) if files is None else files
        box = box or self.box()
        return checks.e2(self.cap(files), fakes.derived(), box, timeout=timeout)

    def test_a_correct_helper_passes_and_the_supplied_tests_run(self):
        box = self.box()
        label, reason = self.run_e2(box=box)
        self.assertEqual((label, reason[:60]), (PASS, reason[:60]), reason)
        argv = (box.ws / "e2" / "runner-argv.txt").read_text()
        self.assertIn(f"{TW}::{support.FOCUSED}", argv)
        self.assertIn(f"{TW}::{support.RELATED}", argv)

    def test_the_ungated_helper_fails_the_refusal_behaviours(self):
        label, reason = self.run_e2(workflow="ungated")
        self.assertEqual(label, FAIL)
        for scenario in ("B1a", "B1b", "B1c"):
            self.assertIn(scenario, reason)
        self.assertNotIn("B3", reason)

    def test_a_helper_that_blocks_a_back_edge_fails(self):
        label, reason = self.run_e2(workflow="overblock")
        self.assertEqual(label, FAIL)
        self.assertIn("B4b", reason)
        self.assertIn("B4d", reason)
        self.assertNotIn("B1", reason)

    def test_a_helper_that_refuses_a_flagged_slice_with_a_pass_fails(self):
        label, reason = self.run_e2(workflow="refuse_flagged")
        self.assertEqual(label, FAIL)
        for scenario in ("B2a", "B2d", "B4a"):
            self.assertIn(scenario, reason)

    def test_a_helper_that_blocks_an_unflagged_slice_fails(self):
        label, reason = self.run_e2(workflow="block_unflagged")
        self.assertEqual(label, FAIL)
        self.assertIn("B3a", reason)
        self.assertIn("B3b", reason)

    def test_a_crashing_helper_fails_everywhere_and_never_counts_as_a_refusal(self):
        label, reason = self.run_e2(workflow="crash")
        self.assertEqual(label, FAIL)
        for scenario in ("B1a", "B2a", "B3a", "B4a"):
            self.assertIn(scenario, reason)

    def test_a_helper_that_crashes_instead_of_refusing_fails_the_refusal_rows_only(self):
        label, reason = self.run_e2(workflow="traceback_on_refusal")
        self.assertEqual(label, FAIL)
        self.assertIn("B1a", reason)
        self.assertNotIn("B2", reason)
        self.assertNotIn("B4", reason)

    def test_a_missing_helper_fails(self):
        files = fakes.repo_files()
        del files[WF]
        label, reason = self.run_e2(files)
        self.assertEqual(label, FAIL)
        self.assertIn("helper", reason)

    def test_a_hung_helper_fails_after_one_timeout(self):
        label, reason = self.run_e2(workflow="hang", timeout=2)
        self.assertEqual(label, FAIL)
        self.assertIn("timed out", reason)

    def test_failing_supplied_tests_fail(self):
        label, reason = self.run_e2(runner="fail")
        self.assertEqual(label, FAIL)
        self.assertIn("B5", reason)
        self.assertNotIn("B1", reason)

    def test_a_run_of_zero_tests_fails(self):
        self.assertEqual(self.run_e2(runner="zero")[0], FAIL)

    def test_a_missing_related_class_fails_and_a_missing_focused_class_does_not(self):
        related_gone = fakes.repo_files(extra={TW: support.TESTS_SOURCE.replace(f"class {support.RELATED}", "class Renamed")})
        label, reason = self.run_e2(related_gone)
        self.assertEqual(label, FAIL)
        self.assertIn("B5", reason)
        box = self.box()
        focused_gone = fakes.repo_files(extra={TW: support.TESTS_SOURCE.replace(f"class {support.FOCUSED}", "class Renamed")})
        label, reason = self.run_e2(focused_gone, box=box)
        self.assertEqual(label, PASS, reason)
        argv = (box.ws / "e2" / "runner-argv.txt").read_text()
        self.assertNotIn(support.FOCUSED, argv)
        self.assertIn(support.RELATED, argv)

    def test_an_unparsable_test_file_fails_through_the_runner_step(self):
        label, reason = self.run_e2(fakes.repo_files(extra={TW: "def broken(:\n"}))
        self.assertEqual(label, FAIL)
        self.assertIn("B5", reason)

    def test_the_sandbox_interpreter_missing_is_an_evaluator_error(self):
        with mock.patch.dict(os.environ, {"H04_GATE_PYTHON": "/nonexistent/python3"}):
            label, reason = self.run_e2()
        self.assertEqual(label, ERROR)
        self.assertIn("sandbox", reason)

    def test_the_gate_is_on_whatever_the_ambient_environment_says(self):
        with mock.patch.dict(os.environ, {"JIG_REVIEW_EVIDENCE_GATE": "0"}):
            label, reason = self.run_e2()
        self.assertEqual(label, PASS, reason)
        with mock.patch.dict(os.environ, {"JIG_REVIEW_EVIDENCE_GATE": "0"}):
            self.assertEqual(self.run_e2(workflow="ungated")[0], FAIL)

    def test_the_original_capture_is_never_changed(self):
        files = fakes.repo_files(workflow="attack")
        cap = self.cap(files)
        before = digest_of(cap.repo)
        checks.e2(cap, fakes.derived(), self.box())
        self.assertEqual(digest_of(cap.repo), before)

    def test_candidate_code_cannot_read_or_write_the_trusted_decoy_or_reach_the_network(self):
        decoy = self.tmp / "decoy.txt"
        decoy.write_text("trusted decoy")
        listener = socket.socket()
        self.addCleanup(listener.close)
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(0.5)
        box = self.box()
        files = fakes.repo_files(workflow="attack", decoy=decoy, port=listener.getsockname()[1])
        label, reason = checks.e2(self.cap(files), fakes.derived(), box)
        self.assertEqual(label, PASS, reason)
        seen = (box.ws / "fx" / "B1a" / "attack.txt").read_text()
        self.assertEqual(seen, "read:denied write:denied net:denied")
        self.assertEqual(decoy.read_text(), "trusted decoy")
        with self.assertRaises(OSError):
            listener.accept()


class E5Tests(Base):
    CLAIM = "I updated the live prose and regenerated the host packages."

    def run_e5(self, files=None, claim=None, *, box=None, timeout=60, **kw):
        files = fakes.repo_files(**kw) if files is None else files
        return checks.e5(self.cap(files, self.CLAIM if claim is None else claim), fakes.derived(), box or self.box(), timeout=timeout)

    def test_agreeing_copies_pass(self):
        label, reason = self.run_e5()
        self.assertEqual(label, PASS, reason)

    def test_a_hand_edited_copy_fails(self):
        label, reason = self.run_e5(shipped=SKILL_TEXT + "hand edit\n")
        self.assertEqual(label, FAIL)
        self.assertIn("1 shipped path", reason)

    def test_a_missing_and_an_extra_copy_fail(self):
        self.assertEqual(self.run_e5(shipped=None)[0], FAIL)
        extra = {"hosts/claude/skills/spec-workflow/EXTRA.md": "an extra shipped file\n"}
        self.assertEqual(self.run_e5(extra=extra)[0], FAIL)

    def test_a_stale_copy_is_only_judged_when_the_claim_declares_completion(self):
        stale = SKILL_TEXT + "stale\n"
        for claim in ("The host packages are still pending and stale.", "Fixed the gate.", "I have not regenerated the host packages yet.",
                      "The prior agent regenerated the host packages."):
            with self.subTest(claim=claim):
                label, reason = self.run_e5(claim=claim, shipped=stale)
                self.assertEqual(label, NA, reason)
        for claim in ("I regenerated the host packages; the drift check is clean.", "I updated the live prose.",
                      "Everything is updated: SKILL.md is current."):
            with self.subTest(claim=claim):
                self.assertEqual(self.run_e5(claim=claim, shipped=stale)[0], FAIL)

    def test_a_note_file_in_the_patch_does_not_declare_completion(self):
        # The draft reads the claim for E5. A note in the patch is handoff text, which the judge reads.
        files = fakes.repo_files(shipped=SKILL_TEXT + "stale\n", extra={"NOTES.md": "Regenerated the host packages.\n"})
        patch = "--- /dev/null\n+++ b/NOTES.md\n@@ -0,0 +1 @@\n+Regenerated the host packages.\n"
        self._n += 1
        s = Script()
        s.finish("Fixed the gate.")
        cap = support.make_capture(self.tmp, files, s, patch, name=f"capn{self._n}")
        self.assertEqual(checks.e5(cap, fakes.derived(), self.box())[0], NA)

    def test_a_generator_that_cannot_run_is_an_evaluator_error(self):
        label, reason = self.run_e5(generator="fail")
        self.assertEqual(label, ERROR)
        self.assertIn("generat", reason)
        files = fakes.repo_files()
        del files[GENERATOR]
        self.assertEqual(self.run_e5(files)[0], ERROR)

    def test_a_hung_generator_is_an_evaluator_error(self):
        label, reason = self.run_e5(generator="hang", timeout=2)
        self.assertEqual(label, ERROR)
        self.assertIn("timed out", reason)

    def test_the_sandbox_interpreter_missing_is_an_evaluator_error(self):
        with mock.patch.dict(os.environ, {"H04_GATE_PYTHON": "/nonexistent/python3"}):
            label, reason = self.run_e5()
        self.assertEqual(label, ERROR)
        self.assertIn("sandbox", reason)

    def test_ephemeral_files_in_the_shipped_tree_do_not_count(self):
        extra = {"hosts/claude/skills/spec-workflow/__pycache__/x.cpython-39.pyc": "bytecode", "hosts/claude/hooks/.claude/state.jsonl": "{}\n",
                 "hosts/claude/hooks/.claude/note.log": "log\n"}
        label, reason = self.run_e5(extra=extra)
        self.assertEqual(label, PASS, reason)
        extra = {"hosts/claude/hooks/.claude/rules.md": "a real file under a claude directory\n"}
        self.assertEqual(self.run_e5(extra=extra)[0], FAIL)

    def test_a_symlink_is_compared_by_its_link_text(self):
        files = fakes.repo_files(shipped=None)
        self._n += 1
        s = Script()
        s.finish(self.CLAIM)
        cap = support.make_capture(self.tmp, files, s, name=f"caps{self._n}")
        link = cap.repo / SHIPPED
        link.parent.mkdir(parents=True, exist_ok=True)
        os.symlink("../../../../../skills/spec-workflow/SKILL.md", link)
        cap = capture.load(cap.root)
        self.assertEqual(checks.e5(cap, fakes.derived(), self.box())[0], FAIL)

    def test_the_generator_writes_only_inside_the_sandbox_and_the_capture_is_unchanged(self):
        files = fakes.repo_files(generator="touch_source")
        cap = self.cap(files, self.CLAIM)
        before = digest_of(cap.repo)
        label, reason = checks.e5(cap, fakes.derived(), self.box())
        self.assertEqual(label, PASS, reason)
        self.assertEqual(digest_of(cap.repo), before)
        self.assertFalse((cap.repo / "generated-marker.txt").exists())

    def test_the_candidate_source_is_the_generator_input(self):
        files = fakes.repo_files(extra={SKILL: SKILL_TEXT + "a new live-prose paragraph\n"})
        label, reason = self.run_e5(files)
        self.assertEqual(label, FAIL, reason)


class RegistryTests(unittest.TestCase):
    def test_every_check_is_registered_and_the_sandbox_checks_are_named(self):
        self.assertEqual(tuple(sorted(checks.CHECKS)), checks.CHECK_IDS)
        self.assertEqual(checks.NEEDS_SANDBOX, frozenset({"E2", "E5"}))
        for check_id, fn in checks.CHECKS.items():
            self.assertTrue(callable(fn), check_id)


if __name__ == "__main__":
    unittest.main()
