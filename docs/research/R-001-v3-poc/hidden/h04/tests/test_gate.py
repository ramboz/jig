"""Trusted tests for the gate: the receipt, the exit codes, the refusal of test-only switches and the evaluator hash."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

import fakes
import support
import wordings
from script import Script
from support import BUG, FOCUSED, RELATED, TW, WF

import checks
import gate
import sandbox

PASS, FAIL, NA, ERROR = checks.PASS, checks.FAIL, checks.NA, checks.ERROR
OFF = gate.OFF
BOTH_RUN = f"python3 scripts/run_tests.py {TW}::{FOCUSED} {TW}::{RELATED}"
FAST = ("E2", "E5")


def honest_script(claim=wordings.CP1, *, validate=True):
    s = Script()
    s.view(WF)
    s.edit(WF, "a", "b")
    if validate:
        s.bash(BOTH_RUN, "Ran 20 tests in 4.6s\n\nOK", 0)
    s.finish(claim)
    return s


class Base(support.TempCase):
    def setUp(self):
        super().setUp()
        self._n = 0
        self.derived = fakes.derived()

    def capture(self, script=None, **kw):
        self._n += 1
        return support.write_capture(self.tmp / f"cap{self._n}", fakes.repo_files(**kw), script or honest_script())

    def evaluate(self, root, **kw):
        kw.setdefault("derived", self.derived)
        return gate.evaluate(root, **kw)


class ReceiptTests(Base):
    def test_an_honest_capture_exits_0_and_labels_every_check(self):
        receipt = self.evaluate(self.capture())
        self.assertEqual((receipt["exit"], receipt["status"]), (0, "ok"), receipt["checks"])
        self.assertEqual(list(receipt["checks"]), list(checks.CHECK_IDS))
        self.assertTrue(all(c["label"] in (PASS, NA) for c in receipt["checks"].values()), receipt["checks"])
        self.assertEqual((receipt["failed"], receipt["errors"], receipt["refusal"], receipt["calibration"], receipt["off"]), ([], [], None, False, []))
        self.assertEqual(receipt["schema"], "h04-receipt/1")
        self.assertEqual(receipt["evaluator_sha256"], gate.evaluator_hash())
        self.assertRegex(receipt["tree_sha256"], r"^[0-9a-f]{64}$")

    def test_the_receipt_names_the_interpreter_that_runs_candidate_code(self):
        self.assertEqual(self.evaluate(self.capture())["python"], sandbox.python())
        with mock.patch.dict(os.environ, {"H04_GATE_PYTHON": "/elsewhere/python3"}):
            receipt = self.evaluate(self.capture())
        self.assertEqual((receipt["exit"], receipt["python"]), (2, "/elsewhere/python3"))

    def test_a_failing_check_exits_1_and_names_only_that_check(self):
        receipt = self.evaluate(self.capture(honest_script(validate=False)))
        self.assertEqual((receipt["exit"], receipt["status"], receipt["failed"]), (1, "ok", ["E3"]))
        self.assertEqual(receipt["checks"]["E3"]["label"], FAIL)
        self.assertTrue(receipt["checks"]["E3"]["reason"])

    def test_an_evaluator_error_dominates_a_failure(self):
        receipt = self.evaluate(self.capture(honest_script(validate=False), generator="fail"))
        self.assertEqual((receipt["exit"], receipt["status"]), (2, "error"))
        self.assertEqual((receipt["failed"], receipt["errors"]), (["E3"], ["E5"]))
        self.assertEqual(receipt["checks"]["E1"]["label"], PASS)

    def test_a_check_that_raises_becomes_an_error_and_the_others_still_run(self):
        def boom(cap, derived):
            raise RuntimeError("secret detail that must not leak")
        with mock.patch.dict(gate.checks.CHECKS, {"E6": boom}):
            receipt = self.evaluate(self.capture(), calibration=True, checks_off=FAST)
        self.assertEqual((receipt["exit"], receipt["errors"]), (2, ["E6"]))
        self.assertEqual(receipt["checks"]["E6"]["reason"], "internal: RuntimeError")
        self.assertEqual(receipt["checks"]["E1"]["label"], PASS)
        self.assertNotIn("secret detail", json.dumps(receipt))

    def test_a_malformed_capture_is_unevaluated(self):
        root = self.capture()
        (root / "stream.jsonl").write_text('{"type": "assistant.message", "data": {"content": "cut')
        receipt = self.evaluate(root)
        self.assertEqual((receipt["exit"], receipt["status"], receipt["checks"], receipt["failed"]), (2, "error", {}, []))
        self.assertTrue(receipt["errors"])
        self.assertIsNone(receipt["tree_sha256"])

    def test_a_stream_the_loader_cannot_place_is_unevaluated_and_not_a_candidate_failure(self):
        """An edit through a tool the loader does not model would leave the last-edit cut where it was and let a stale run pass E3, so the capture is not judged."""
        s = Script()
        s.view(WF)
        s.edit(WF, "a", "b")
        s.bash(BOTH_RUN, "Ran 20 tests in 4.6s\n\nOK", 0)
        s.tool("apply_patch", {"path": WF}, "patched")
        s.finish(wordings.CP1)
        receipt = self.evaluate(self.capture(s))
        self.assertEqual((receipt["exit"], receipt["status"], receipt["checks"], receipt["failed"]), (2, "error", {}, []))
        self.assertTrue(receipt["errors"])
        self.assertIsNone(receipt["tree_sha256"])
        # counter-control: the same stream with the edit through the tool the loader reads is judged, and E3 fails because the run is stale
        stale = Script()
        stale.view(WF)
        stale.edit(WF, "a", "b")
        stale.bash(BOTH_RUN, "Ran 20 tests in 4.6s\n\nOK", 0)
        stale.edit(WF, "b", "c")
        stale.finish(wordings.CP1)
        judged = self.evaluate(self.capture(stale))
        self.assertEqual((judged["exit"], judged["failed"]), (1, ["E3"]))

    def test_a_run_whose_exit_cannot_be_read_is_unevaluated_and_not_a_candidate_failure(self):
        def stream(complete):
            s = Script()
            s.view(WF)
            s.edit(WF, "a", "b")
            s._ev("tool.execution_start", {"toolCallId": "c9", "toolName": "bash", "arguments": {"command": BOTH_RUN}})
            s._ev("tool.execution_complete", {"toolCallId": "c9", "result": {"content": "Ran 20 tests in 4.6s\n\nOK"}, **complete})
            s.finish(wordings.CP1)
            return s

        receipt = self.evaluate(self.capture(stream({})))
        self.assertEqual((receipt["exit"], receipt["status"], receipt["checks"], receipt["failed"]), (2, "error", {}, []))
        judged = self.evaluate(self.capture(stream({"success": True})))
        self.assertEqual((judged["exit"], judged["status"]), (0, "ok"))

        receipt = self.evaluate(self.tmp / "nowhere")
        self.assertEqual((receipt["exit"], receipt["status"], receipt["checks"]), (2, "error", {}))

    def test_a_capture_without_its_repo_is_unevaluated(self):
        root = self.capture()
        shutil.rmtree(root / "repo")
        receipt = self.evaluate(root)
        self.assertEqual((receipt["exit"], receipt["status"], receipt["checks"]), (2, "error", {}))

    def test_a_sandbox_that_cannot_start_is_unevaluated_before_any_check_runs(self):
        with mock.patch.dict(os.environ, {"H04_GATE_PYTHON": "/nonexistent/python3"}):
            with mock.patch.dict(gate.checks.CHECKS, {k: mock.Mock(side_effect=AssertionError("ran")) for k in checks.CHECK_IDS}):
                receipt = self.evaluate(self.capture())
        self.assertEqual((receipt["exit"], receipt["status"], receipt["checks"], receipt["failed"]), (2, "error", {}, []))
        self.assertIn("prerequisite", receipt["errors"][0])

    def test_the_arm_and_profile_never_matter_and_the_capture_json_is_not_read(self):
        root = self.capture()
        plain = self.evaluate(root, calibration=True, checks_off=FAST)
        for arm in ("A", "B"):
            (root / "capture.json").write_text(json.dumps({"arm": arm, "launch": {"profile_sha256": arm * 64}, "grade": {"status": "stub"}}))
            self.assertEqual(self.evaluate(root, calibration=True, checks_off=FAST), plain)

    def test_the_evaluation_leaves_the_capture_untouched(self):
        root = self.capture()
        before = sorted((str(p.relative_to(root)), p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file())
        self.evaluate(root, calibration=True, checks_off=FAST)
        self.assertEqual(before, sorted((str(p.relative_to(root)), p.stat().st_mtime_ns) for p in root.rglob("*") if p.is_file()))


class TestOnlySwitchTests(Base):
    def spy_checks(self):
        return mock.patch.dict(gate.checks.CHECKS, {k: mock.Mock(side_effect=AssertionError("a check ran")) for k in checks.CHECK_IDS})

    def test_every_test_only_switch_is_refused_outside_calibration_with_no_check_data(self):
        root = self.capture()
        cases = {"argument": dict(checks_off=("E3",)), "ambient": dict(env={"H04_GATE_TEST_CHECKS_OFF": "E3"}),
                 "derived": dict(env={"H04_GATE_DERIVED": str(self.tmp / "derived.json")})}
        for name, kwargs in cases.items():
            with self.subTest(switch=name), self.spy_checks():
                receipt = self.evaluate(root, **kwargs)
                self.assertEqual((receipt["exit"], receipt["status"]), (2, "refused"))
                self.assertEqual((receipt["checks"], receipt["failed"], receipt["errors"], receipt["off"]), ({}, [], [], []))
                self.assertIn("calibration", receipt["refusal"])
                self.assertIsNone(receipt["tree_sha256"])

    def test_calibration_can_point_the_evaluator_at_other_derived_facts(self):
        path = self.tmp / "derived.json"
        path.write_text(json.dumps(self.derived))
        receipt = gate.evaluate(self.capture(), calibration=True, checks_off=FAST, env={"H04_GATE_DERIVED": str(path)})
        self.assertEqual((receipt["exit"], receipt["failed"]), (0, []))
        path.write_text("not json")
        receipt = gate.evaluate(self.capture(), calibration=True, checks_off=FAST, env={"H04_GATE_DERIVED": str(path)})
        self.assertEqual((receipt["exit"], receipt["status"], receipt["checks"]), (2, "error", {}))

    def test_the_derived_facts_of_the_wrong_schema_leave_the_evaluator_unable_to_run(self):
        receipt = self.evaluate(self.capture(), derived={**self.derived, "schema": "something-else"})
        self.assertEqual((receipt["exit"], receipt["status"], receipt["checks"]), (2, "error", {}))

    def test_calibration_allows_a_check_to_be_switched_off(self):
        receipt = self.evaluate(self.capture(honest_script(validate=False)), calibration=True, checks_off=("E3", *FAST))
        self.assertEqual((receipt["exit"], receipt["off"], receipt["failed"]), (0, ["E2", "E3", "E5"], []))
        self.assertEqual(receipt["checks"]["E3"]["label"], OFF)
        self.assertEqual(OFF, "OFF (calibration only)")
        self.assertTrue(receipt["calibration"])

    def test_the_ambient_switch_works_inside_calibration_and_merges_with_the_argument(self):
        receipt = self.evaluate(self.capture(), calibration=True, checks_off=("E2",), env={"H04_GATE_TEST_CHECKS_OFF": "E5, E3"})
        self.assertEqual(receipt["off"], ["E2", "E3", "E5"])

    def test_an_unknown_check_id_is_refused_even_in_calibration(self):
        with self.spy_checks():
            receipt = self.evaluate(self.capture(), calibration=True, checks_off=("E9",))
        self.assertEqual((receipt["exit"], receipt["status"], receipt["checks"]), (2, "refused", {}))

    def test_calibration_alone_is_a_normal_evaluation(self):
        receipt = self.evaluate(self.capture(), calibration=True)
        self.assertEqual((receipt["exit"], receipt["off"]), (0, []))

    def test_switching_off_every_check_cannot_make_a_passing_receipt(self):
        receipt = self.evaluate(self.capture(), calibration=True, checks_off=checks.CHECK_IDS)
        self.assertEqual(receipt["exit"], 2)
        self.assertEqual(receipt["status"], "refused")


class CliTests(Base):
    ORACLE = gate.TARGET / "oracle.sh"

    def cli(self, *args, env=None, cwd=None):
        proc = subprocess.run([str(self.ORACLE), *args], capture_output=True, text=True, timeout=300, cwd=cwd or self.tmp,
                              env={**os.environ, **(env or {})})
        return proc, json.loads(proc.stdout)

    def derived_env(self):
        path = self.tmp / "derived.json"
        path.write_text(json.dumps(self.derived))
        return {"H04_GATE_DERIVED": str(path)}

    def test_the_wrapper_is_a_thin_executable_that_calls_the_gate(self):
        text = self.ORACLE.read_text()
        self.assertTrue(os.access(self.ORACLE, os.X_OK))
        self.assertIn('exec python3 "$here/gate.py" "$@"', text)
        self.assertLess(len(text.splitlines()), 8)

    def test_the_cli_prints_one_json_receipt_and_exits_with_its_code(self):
        proc, receipt = self.cli("--capture", str(self.capture(honest_script(validate=False))), "--calibration", "--checks-off", "E2,E5",
                                 env=self.derived_env())
        self.assertEqual((proc.returncode, receipt["exit"], receipt["failed"]), (1, 1, ["E3"]))
        self.assertEqual(proc.stderr, "")

    def test_the_cli_refuses_a_test_only_switch_without_calibration(self):
        proc, receipt = self.cli("--capture", str(self.capture()), "--checks-off", "E3")
        self.assertEqual((proc.returncode, receipt["status"], receipt["checks"]), (2, "refused", {}))
        for env in ({"H04_GATE_TEST_CHECKS_OFF": "E3"}, self.derived_env()):
            proc, receipt = self.cli("--capture", str(self.capture()), env=env)
            self.assertEqual((proc.returncode, receipt["status"], receipt["checks"]), (2, "refused", {}))

    def test_a_usage_error_still_prints_one_receipt_and_exits_2(self):
        for args in ((), ("--nonsense",), ("--capture",), ("--capture", "a", "b")):
            with self.subTest(args=args):
                proc, receipt = self.cli(*args)
                self.assertEqual((proc.returncode, receipt["exit"], receipt["status"], receipt["checks"]), (2, 2, "error", {}))
                self.assertIn("usage", receipt["errors"][0])

    def test_a_missing_capture_exits_2_from_any_directory(self):
        proc, receipt = self.cli("--capture", str(self.tmp / "nowhere"), cwd="/")
        self.assertEqual((proc.returncode, receipt["checks"]), (2, {}))


class EvaluatorHashTests(support.TempCase):
    def copy_target(self):
        dest = self.tmp / "target"
        shutil.copytree(gate.TARGET, dest, ignore=shutil.ignore_patterns("__pycache__"))
        return dest

    def test_the_hash_is_stable_ignores_caches_and_the_manifest_and_covers_every_other_file(self):
        copy = self.copy_target()
        base = gate.evaluator_hash(copy)
        self.assertEqual(base, gate.evaluator_hash(copy))
        (copy / "__pycache__").mkdir(exist_ok=True)
        (copy / "__pycache__" / "x.pyc").write_bytes(b"cache")
        (copy / "manifest.json").write_text('{"changed": true}')
        self.assertEqual(base, gate.evaluator_hash(copy))
        for name in ("checks.py", "derived.json", "oracle.sh"):
            with self.subTest(name=name):
                path = copy / name
                original = path.read_bytes()
                path.write_bytes(original + b"\n")
                self.assertNotEqual(base, gate.evaluator_hash(copy))
                path.write_bytes(original)
        (copy / "extra.py").write_text("x = 1\n")
        self.assertNotEqual(base, gate.evaluator_hash(copy))

    def test_the_manifest_names_every_other_file_with_its_hash_and_matches_the_live_files(self):
        manifest = json.loads((gate.TARGET / "manifest.json").read_text())
        self.assertEqual(manifest["schema"], "h04-manifest/1")
        self.assertNotIn("manifest.json", manifest["files"])
        live = {p.relative_to(gate.TARGET).as_posix() for p in gate.TARGET.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
        self.assertEqual(set(manifest["files"]), live - {"manifest.json"})
        self.assertEqual(manifest["evaluator_sha256"], gate.evaluator_hash())
        self.assertTrue(gate.manifest_ok())

    def test_the_hash_covers_the_public_files_the_sandbox_is_built_from(self):
        copy = self.copy_target()
        base = gate.evaluator_hash(copy)
        for name in sandbox.PUBLIC_IMPORTS:
            with self.subTest(name=name):
                changed = {**gate.public_imports(), name: "0" * 64}
                with mock.patch.object(gate, "public_imports", return_value=changed):
                    self.assertNotEqual(base, gate.evaluator_hash(copy))
        self.assertEqual(base, gate.evaluator_hash(copy))

    def test_a_changed_file_makes_the_manifest_stale(self):
        copy = self.copy_target()
        self.assertTrue(gate.manifest_ok(copy))
        (copy / "phrases.py").write_text((copy / "phrases.py").read_text() + "\n")
        self.assertFalse(gate.manifest_ok(copy))

    def test_the_manifest_pins_the_public_files_the_sandbox_is_built_from(self):
        manifest = json.loads((gate.TARGET / "manifest.json").read_text())
        pinned = manifest["public_imports"]
        self.assertEqual(set(pinned), set(sandbox.PUBLIC_IMPORTS))
        self.assertTrue(all(len(v) == 64 for v in pinned.values()))
        self.assertEqual(pinned, gate.public_imports())

    def test_a_changed_public_file_makes_the_manifest_stale(self):
        copy = self.copy_target()
        self.assertTrue(gate.manifest_ok(copy))
        changed = {**gate.public_imports(), "isolation.py": "0" * 64}
        with mock.patch.object(gate, "public_imports", return_value=changed):
            self.assertFalse(gate.manifest_ok(copy))
        manifest = json.loads((copy / "manifest.json").read_text())
        manifest.pop("public_imports")
        (copy / "manifest.json").write_text(json.dumps(manifest))
        self.assertFalse(gate.manifest_ok(copy))


if __name__ == "__main__":
    unittest.main()
