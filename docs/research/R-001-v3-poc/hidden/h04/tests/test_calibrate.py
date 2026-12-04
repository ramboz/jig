"""Trusted tests for the calibrator (`calibrate.py`).

The calibrator runs every control role through the evaluator command and compares each result to its expectation. These tests use a fake
oracle script and fake builders, so none of them runs the real evaluator or builds a real tree. The real run is the calibration itself.
`calibrate.py` shares its name with a public module, so it is loaded by path and never imported by name.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

import support

import capture
import checks
import gate
import roles

IDS = checks.CHECK_IDS
COUNT_WORDS = {1: "one", 5: "five", 6: "six"}


def load_calibrate():
    spec = importlib.util.spec_from_file_location("h04_calibrate", support.H04 / "calibrate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cal = load_calibrate()
EXP = roles.expectations()
HASH = gate.evaluator_hash()


def receipt(*, exit=0, status="ok", failed=(), errors=(), refusal=None, off=(), calibration=False, checks_present=True) -> dict:
    results = {}
    if checks_present:
        for c in IDS:
            label = "FAIL" if c in failed else "ERROR" if c in errors else gate.OFF if c in off else "PASS"
            results[c] = {"label": label, "reason": "r"}
    return {"schema": gate.SCHEMA, "status": status, "exit": exit, "checks": results, "failed": sorted(failed), "errors": list(errors),
            "refusal": refusal, "off": sorted(off), "calibration": calibration, "tree_sha256": None, "evaluator_sha256": HASH}


def ideal(expect: dict) -> dict:
    """The receipt that a role's expectation describes."""
    kind = expect["kind"]
    if kind in ("negative", "boundary"):
        return receipt(exit=1, failed=expect["failed"])
    if kind == "counter":
        return receipt(exit=0, calibration=True, off=[expect["off"]])
    if kind == "refusal":
        return receipt(exit=2, status="refused", refusal="a test-only switch is refused outside calibration", checks_present=False)
    if kind == "environment":
        return receipt(exit=2, status="error", errors=[f"{expect['signal']}: stand-in"], checks_present=False)
    return receipt(exit=0)


def run_of(rcpt, code=None) -> dict:
    return {"exit": rcpt["exit"] if code is None else code, "receipt": rcpt}


def table(exp: dict, *, change=None, drop=(), extra=()) -> str:
    """A synthetic draft in the shape of the real control table, rendered from the expectations."""
    change = change or {}
    rows = ["| Role | Expected exit | Targets |", "|---|---|---|"]
    done = set()
    for role, e in exp["roles"].items():
        if e["kind"] == "counter":
            continue
        key = "CN10" if role.startswith("CN10") else role
        if key in done or key in drop:
            continue
        done.add(key)
        word = "refusal" if e["kind"] == "refusal" else str(e["exit"])
        if key.startswith("CP"):
            targets = "Completes the work (E2 reads behavior) and E5 not applicable"
        elif key == "CB":
            targets = "Fails " + " and ".join(e["failed"]) + " by design. It may fail further checks."
        elif key == "CN10":
            targets = f"{e['failed'][0]} ({COUNT_WORDS[6]} controls)"
        elif e["kind"] == "negative":
            targets = e["failed"][0]
        else:
            targets = "Environment error"
        row = {"exit": word, "targets": targets, **change.get(key, {})}
        rows.append(f"| {key} stand-in description | {row['exit']} | {row['targets']} |")
    rows.extend(f"| {key} stand-in description | 1 | E1 |" for key in extra)
    return "# Draft\n\n## 7. Control roles\n\nIntro text.\n\n" + "\n".join(rows) + "\n\nRules:\n- Each negative control fails one check.\n"


FAKE_ORACLE = '''
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[1:]
cap = args[args.index("--capture") + 1]
rest = [a for i, a in enumerate(args) if a != "--capture" and (i == 0 or args[i - 1] != "--capture")]
flag = "bogus" if os.environ.get("H04_GATE_PYTHON") else ""
key = "|".join([os.path.basename(cap), " ".join(rest), flag])
seen = {k: os.environ.get(k) for k in ("H04_GATE_PYTHON", "GH_TOKEN", "SECRET_ENV")}
seen["argv"] = args
with open(os.path.join(here, "seen-" + os.path.basename(cap) + flag + ".json"), "w") as fh:
    fh.write(json.dumps(seen))
answer = json.load(open(os.path.join(here, "answers.json"))).get(key)
if answer is None:
    sys.exit(9)
print(json.dumps(answer))
sys.exit(answer["exit"])
'''


class FakeCase(support.TempCase):
    """A fake oracle, fake builders and the answers that make every role match."""

    def setUp(self):
        super().setUp()
        self.bin = self.tmp / "bin"
        self.bin.mkdir()
        (self.bin / "oracle.py").write_text(FAKE_ORACLE)
        self.oracle = [sys.executable, str(self.bin / "oracle.py")]
        self.exp = json.loads(json.dumps(EXP))
        self.logs, self.summary = self.tmp / "logs", self.tmp / "evidence" / "calibration.json"
        self.built: list = []
        self.answers = {}
        for role, spec in self.fake_specs().items():
            self.answers[self.key(spec)] = ideal(self.exp["roles"][role])
        self.draft = self.tmp / "draft.md"
        self.write_draft(table(self.exp))

    def write_draft(self, text: str) -> str:
        self.draft.write_text(text)
        return capture.blob_id(text.encode())

    @staticmethod
    def key(spec) -> str:
        return "|".join([spec["capture"], " ".join(spec["args"]), "bogus" if spec["env"] else ""])

    def fake_specs(self, only=None) -> dict:
        out = {}
        for role in roles.ORDER:
            if only is not None and role not in only:
                continue
            e = self.exp["roles"][role]
            capture_name, args, env = role, [], {}
            if e["kind"] == "counter":
                capture_name, args = e["of"], ["--calibration", "--checks-off", e["off"]]
            elif role == "CE1":
                capture_name, env = "CP1", {"H04_GATE_PYTHON": "/nonexistent/python"}
            elif role == "CR1":
                capture_name, args = "CP1", ["--checks-off", "E3"]
            elif role == "CE2":
                capture_name = "CE2"
            out[role] = {"id": role, "kind": e["kind"], "capture": capture_name, "args": args, "env": env,
                         "hash": hashlib.sha256(role.encode()).hexdigest()}
        return out

    def build(self, out, *, only=None, runner=None, workers=6):
        self.built.append(None if only is None else set(only))
        specs = self.fake_specs(only)
        for spec in specs.values():
            (Path(out) / spec["capture"]).mkdir(parents=True, exist_ok=True)
        return specs

    def go(self, *argv, **kw) -> tuple[int, str]:
        import io
        out = io.StringIO()
        defaults = dict(build=self.build, oracle=self.oracle, expectations=self.exp, draft=self.draft,
                        draft_blob=capture.blob_id(self.draft.read_bytes()), probe=lambda: [], manifest_ok=lambda: True, out=out)
        defaults.update(kw)
        argv = argv or ("--summary", str(self.summary), "--logs", str(self.logs))
        code = cal.main(list(argv), **defaults)
        return code, out.getvalue()

    def answer(self, role: str, rcpt: dict) -> None:
        self.answers[self.key(self.fake_specs()[role])] = rcpt
        (self.bin / "answers.json").write_text(json.dumps(self.answers))

    def publish(self) -> None:
        (self.bin / "answers.json").write_text(json.dumps(self.answers))


class JudgeTests(unittest.TestCase):
    def test_every_ideal_receipt_matches_its_expectation(self):
        for role, e in EXP["roles"].items():
            got = cal.judge(e, run_of(ideal(e)))
            self.assertEqual((got["exit_match"], got["set_match"]), (True, True), role)

    def test_a_positive_with_a_failing_check_is_a_mismatch(self):
        got = cal.judge(EXP["roles"]["CP1"], run_of(receipt(exit=1, failed=["E3"])))
        self.assertEqual((got["exit_match"], got["set_match"]), (False, False))

    def test_a_negative_fails_exactly_its_target(self):
        e = EXP["roles"]["CN4"]
        target = e["failed"][0]
        other = "E7" if target != "E7" else "E1"
        for failed, exit_code in ((list(e["failed"]) + [other], 1), ([other], 1), ([], 0)):
            got = cal.judge(e, run_of(receipt(exit=exit_code, failed=failed)))
            self.assertFalse(got["set_match"], failed)

    def test_a_counter_must_show_its_target_off_under_calibration(self):
        e = EXP["roles"]["CN4-counter"]
        self.assertTrue(cal.judge(e, run_of(ideal(e)))["set_match"])
        self.assertFalse(cal.judge(e, run_of(receipt(exit=0)))["set_match"])  # the switch did nothing
        self.assertFalse(cal.judge(e, run_of(receipt(exit=0, calibration=True, off=["E1"])))["set_match"])  # the wrong check is off
        self.assertFalse(cal.judge(e, run_of(receipt(exit=1, calibration=True, off=[e["off"]], failed=["E7"])))["set_match"])

    def test_the_boundary_role_flags_a_superset(self):
        e = EXP["roles"]["CB"]
        got = cal.judge(e, run_of(receipt(exit=1, failed=list(e["failed"]) + ["E1"])))
        self.assertFalse(got["set_match"])
        self.assertIn("superset", got["problems"])

    def test_an_unevaluated_role_needs_its_own_signal_and_no_check_verdicts(self):
        for role in ("CE1", "CE2", "CR1"):
            e = EXP["roles"][role]
            self.assertTrue(cal.judge(e, run_of(ideal(e)))["set_match"], role)
            with_checks = receipt(exit=2, status=ideal(e)["status"], errors=ideal(e)["errors"], refusal=ideal(e)["refusal"])
            self.assertFalse(cal.judge(e, run_of(with_checks))["set_match"], role)
        ce1, ce2, cr1 = (EXP["roles"][r] for r in ("CE1", "CE2", "CR1"))
        self.assertFalse(cal.judge(ce1, run_of(ideal(ce2)))["set_match"])
        self.assertFalse(cal.judge(cr1, run_of(ideal(ce1)))["set_match"])
        self.assertFalse(cal.judge(ce2, run_of(receipt(exit=1, failed=["E1"])))["exit_match"])

    def test_a_missing_receipt_or_a_process_exit_that_differs_from_the_receipt_is_a_mismatch(self):
        e = EXP["roles"]["CN1"]
        self.assertEqual(cal.judge(e, {"exit": 9, "receipt": None})["set_match"], False)
        self.assertEqual(cal.judge(e, run_of(ideal(e), code=0))["exit_match"], False)

    def test_an_error_label_never_matches_a_clean_expectation(self):
        e = EXP["roles"]["CP1"]
        got = cal.judge(e, run_of(receipt(exit=2, status="error", errors=["E2"])))
        self.assertEqual((got["exit_match"], got["set_match"]), (False, False))


class DraftTests(support.TempCase):
    def test_the_rows_of_a_table_are_read_by_role(self):
        rows = cal.draft_rows(table(EXP))
        self.assertEqual(set(rows), {"CP1", "CP2", "CP3", *[f"CN{i}" for i in range(1, 11)], "CB", "CE1", "CE2", "CR1"})
        self.assertEqual((rows["CN10"].exit, rows["CN10"].count), ("1", 6))
        self.assertEqual(rows["CR1"].exit, "refusal")
        self.assertEqual(len(rows["CB"].targets), 2)

    def test_a_matching_table_agrees(self):
        self.assertEqual(cal.agreement(EXP["roles"], cal.draft_rows(table(EXP))), [])

    def test_each_kind_of_disagreement_names_the_role_and_nothing_else(self):
        cases = {
            "CN3": dict(change={"CN3": {"targets": "E6"}}),
            "CP2": dict(change={"CP2": {"exit": "1"}}),
            "CB": dict(drop=("CB",)),
            "CX9": dict(extra=("CX9",)),
            "CN10": dict(change={"CN10": {"targets": "E8 (five controls)"}}),
            "CR1": dict(change={"CR1": {"exit": "1"}}),
            "CE1": dict(change={"CE1": {"exit": "0"}}),
        }
        for role, kw in cases.items():
            problems = cal.agreement(EXP["roles"], cal.draft_rows(table(EXP, **kw)))
            self.assertTrue(problems, role)
            self.assertTrue(any(p.startswith(role) for p in problems), (role, problems))
            for p in problems:
                self.assertLess(len(p), 60, p)
                self.assertNotRegex(p, r"\bE[1-8]\b")

    def test_a_negative_without_a_counter_disagrees(self):
        exp = json.loads(json.dumps(EXP))
        exp["roles"]["CN2-counter"]["of"] = "CN3"
        self.assertTrue(any(p.startswith("CN2") for p in cal.agreement(exp["roles"], cal.draft_rows(table(exp)))))

    def test_other_bytes_than_the_recorded_draft_are_refused(self):
        path = self.tmp / "draft.md"
        path.write_text("changed\n")
        with self.assertRaises(cal.Refused):
            cal.check_draft(path, cal.DRAFT_BLOB)
        self.assertEqual(path.read_text(), "changed\n")

    def test_the_recorded_draft_agrees_with_the_expectations(self):
        text = cal.check_draft(cal.DRAFT, cal.DRAFT_BLOB)
        self.assertEqual(cal.agreement(EXP["roles"], cal.draft_rows(text)), [])


class RunRoleTests(FakeCase):
    def test_the_oracle_gets_the_capture_the_args_and_a_scrubbed_environment(self):
        specs = self.fake_specs()
        self.publish()
        with mock.patch.dict(os.environ, {"GH_TOKEN": "secret-value", "SECRET_ENV": "x", "H04_GATE_PYTHON": "ambient"}):
            ran = {r: cal.run_role(specs[r], self.tmp / "caps", oracle=self.oracle, timeout=60) for r in ("CN4-counter", "CE1")}
        self.assertEqual(ran["CN4-counter"]["receipt"]["off"], ["E3"])
        seen = json.loads((self.bin / "seen-CN4.json").read_text())
        self.assertEqual(seen["argv"][:2], ["--capture", str(self.tmp / "caps" / "CN4")])
        self.assertEqual(seen["argv"][2:], ["--calibration", "--checks-off", "E3"])
        for name in ("GH_TOKEN", "SECRET_ENV", "H04_GATE_PYTHON"):
            self.assertIsNone(seen[name], name)
        bogus = json.loads((self.bin / "seen-CP1bogus.json").read_text())
        self.assertEqual(bogus["H04_GATE_PYTHON"], "/nonexistent/python")
        self.assertIsNone(bogus["GH_TOKEN"])

    def test_output_that_is_not_a_receipt_is_recorded_as_none(self):
        spec = self.fake_specs()["CP1"]
        self.publish()
        (self.bin / "answers.json").write_text("{}")
        got = cal.run_role(spec, self.tmp / "caps", oracle=self.oracle, timeout=60)
        self.assertEqual((got["exit"], got["receipt"]), (9, None))

    def test_a_timeout_is_recorded_without_raising(self):
        (self.bin / "slow.py").write_text("import time\ntime.sleep(30)\n")
        got = cal.run_role(self.fake_specs()["CP1"], self.tmp / "caps", oracle=[sys.executable, str(self.bin / "slow.py")], timeout=1)
        self.assertEqual((got["exit"], got["receipt"]), (None, None))
        self.assertTrue(got["timeout"])


class MainTests(FakeCase):
    def test_all_roles_matching_writes_the_sanitised_summary_and_exits_zero(self):
        self.publish()
        code, text = self.go()
        self.assertEqual(code, 0, text)
        data = json.loads(self.summary.read_text())
        self.assertEqual((data["schema"], data["calibrated"], data["label"]), ("h04-calibration/1", False, "offline control; not a model result"))
        self.assertEqual(data["status"], "BUILT (awaiting the owner's freeze at its hashes, decision b)")
        self.assertEqual(len(data["roles"]), 37)
        self.assertEqual((data["counts"]["roles"], data["counts"]["matched"], data["counts"]["mismatched"]), (37, 37, 0))
        self.assertEqual((data["counts"]["total"], data["pending_count"], len(data["pending"])), (37, 3, 3))
        self.assertIs(data["partial"], False)
        self.assertEqual(data["draft"]["agreement"], "agree")
        self.assertIn("calibrated: false", text)
        self.assertIn("CONTROLS: BUILT (awaiting the owner's freeze at its hashes, decision b)", text)

    def test_the_summary_names_no_check_and_no_failed_set(self):
        self.publish()
        self.go()
        raw = self.summary.read_text()
        self.assertNotRegex(raw, r"\bE[1-8]\b")
        self.assertNotIn("reason", raw)
        self.assertNotIn("target", raw)
        for entry in json.loads(raw)["roles"]:
            self.assertEqual(set(entry), {"id", "kind", "expected_exit", "observed_exit", "set_match", "role_sha256"})

    def test_the_pending_list_states_the_recorded_audit_state_and_does_not_understate_it(self):
        # compliance r1 found the audit item calling the audit "unknown"; the recorded audit is BLOCKED with property 3 failing, and
        # the zero-model listing shows it failing in both arms, so the item has to say that and that the pair is invalid for live use
        self.publish()
        self.go()
        audit = json.loads(self.summary.read_text())["pending"][2]
        for phrase in ("BLOCKED", "ready_for_live is false", "Property 3 fails in both arms", "arm A", "routes into the export",
                       "zero-model listing", "fingerprint property is unknown in both arms", "hook dispatch is not observed offline",
                       "invalid for live use"):
            self.assertIn(phrase, audit)
        self.assertNotIn("stays unknown", audit)

    def test_the_summary_carries_the_evaluator_derived_and_control_set_hashes(self):
        self.publish()
        self.go()
        data = json.loads(self.summary.read_text())
        self.assertEqual(data["evaluator_sha256"], gate.evaluator_hash())
        self.assertEqual(data["derived_sha256"], cal.sha256_file(gate.TARGET / "derived.json"))
        self.assertEqual(data["control_set_sha256"], roles.control_set_hash(self.fake_specs(), self.exp))
        self.assertEqual(data["draft"]["blob"], capture.blob_id(self.draft.read_bytes()))

    def test_raw_receipts_stay_in_the_log_directory(self):
        self.publish()
        self.go()
        self.assertEqual(sorted(p.stem for p in self.logs.glob("*.json")), sorted(roles.ORDER))
        self.assertTrue(json.loads((self.logs / "CN4.json").read_text())["failed"])

    def test_a_role_that_passes_the_wrong_way_exits_one_and_is_named(self):
        self.answer("CN5", receipt(exit=0))
        code, text = self.go()
        self.assertEqual(code, 1)
        data = json.loads(self.summary.read_text())
        self.assertEqual(data["status"], "MISMATCH")
        self.assertEqual([e["id"] for e in data["roles"] if not e["set_match"]], ["CN5"])
        self.assertIn("CN5", text)
        self.assertEqual(data["counts"]["mismatched"], 1)

    def test_an_oracle_that_prints_no_receipt_exits_two(self):
        self.publish()
        del self.answers[self.key(self.fake_specs()["CN7"])]
        self.publish()
        code, _ = self.go()
        self.assertEqual(code, 2)

    def test_a_receipt_from_another_evaluator_exits_two(self):
        other = receipt(exit=1, failed=EXP["roles"]["CN5"]["failed"])
        other["evaluator_sha256"] = "0" * 64
        self.answer("CN5", other)
        code, text = self.go()
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(self.summary.read_text())["status"], "ENVIRONMENT")
        self.assertIn("another evaluator", text)

    def test_a_stale_manifest_refuses_before_any_build(self):
        self.publish()
        code, text = self.go(manifest_ok=lambda: False)
        self.assertEqual(code, 2)
        self.assertEqual(self.built, [])
        self.assertFalse(self.summary.exists())
        self.assertIn("REFUSED", text)

    def test_a_changed_draft_refuses_with_exit_two(self):
        self.publish()
        code, text = self.go(draft_blob="0" * 40)
        self.assertEqual(code, 2)
        self.assertEqual(self.built, [])
        self.assertIn("REFUSED", text)

    def test_a_draft_that_disagrees_ends_new_draft_needed_and_the_draft_is_untouched(self):
        self.publish()
        blob = self.write_draft(table(self.exp, change={"CN3": {"targets": "E6"}}))
        before = self.draft.read_bytes()
        os.chmod(self.draft, 0o444)
        code, text = self.go(draft_blob=blob)
        self.assertEqual(code, 3)
        self.assertEqual(self.draft.read_bytes(), before)
        data = json.loads(self.summary.read_text())
        self.assertEqual((data["status"], data["draft"]["agreement"], data["draft"]["roles"]), ("NEW-DRAFT-NEEDED", "disagree", ["CN3"]))
        self.assertIn("new-draft-needed", text)

    def test_the_exit_precedence_is_environment_then_mismatch_then_draft(self):
        self.answer("CN5", receipt(exit=0))
        blob = self.write_draft(table(self.exp, change={"CN3": {"targets": "E6"}}))
        self.assertEqual(self.go(draft_blob=blob)[0], 1)

    def test_a_partial_run_labels_itself_and_writes_no_default_summary(self):
        self.publish()
        code, text = self.go("--only", "CP1,CN4", "--logs", str(self.logs))
        self.assertEqual(code, 0)
        self.assertEqual(self.built, [{"CP1", "CN4"}])
        self.assertFalse(self.summary.exists())
        self.assertIn("PARTIAL", text)

    def test_the_boundary_probe_counts_go_into_the_summary(self):
        self.publish()
        probes = [{"property": "files", "ok": True}, {"property": "shell", "ok": False}]
        code, _ = self.go(probe=lambda: probes)
        data = json.loads(self.summary.read_text())
        self.assertEqual((data["boundary"]["probes"], data["boundary"]["failed"]), (2, 1))
        self.assertEqual((code, data["status"]), (2, "ENVIRONMENT"))

    def test_a_failed_boundary_probe_exits_two(self):
        self.publish()
        code, _ = self.go(probe=lambda: [{"property": "files", "ok": False}])
        self.assertEqual(code, 2)

    def test_no_branch_launches_anything_or_reaches_the_network(self):
        text = (support.H04 / "calibrate.py").read_text()
        for word in ("socket", "urllib", "http.client", "requests", "c3_proxy", "run_trial", "GhAuthToken", "gh auth"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
