"""H04 H10a: the one offline command, its labels, its exit codes and its sanitized receipts.

Offline. The command reads one sanitized summary file, runs the runtime and target audit on the frozen bytes, runs one stand-in dry run and
writes two receipts. No pinned CLI starts, no credential is read, no network connection opens, no model request is made and no grader runs.
Nothing here is a model result. These tests never import the trusted path. The offline entry point is also run under the credential,
network, launch and grader spies by `test_h04_seam.py`."""
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import export_h04  # noqa: E402
import h04_launch as hl  # noqa: E402
import h04_validate as hv  # noqa: E402
import run_h04_offline as ro  # noqa: E402

BUILT = "BUILT (awaiting the owner's freeze at its hashes, decision b)"
BUILT_ERROR = "BUILT (the calibration hit an environment error, so no freeze is possible yet)"
CONTROLS_ERROR = "ERROR (calibration environment error)"
UNUSABLE = "UNKNOWN (calibration summary is unusable)"
PENDING = "PENDING (not built)"
H64, H40 = "a" * 64, "b" * 40
LABELS = ("LIVE: BLOCKED (no H04 approval)", "calibrated: false", "ready_for_live: false")


def role(ident, kind="positive", expected=0, observed=None, match=True):
    return {"id": ident, "kind": kind, "expected_exit": expected, "observed_exit": expected if observed is None else observed,
            "set_match": match, "role_sha256": H64}


def roles_ok():
    return [role("CP1"), role("CN4", "negative", 1), role("CN4-counter", "counter", 0), role("CB", "boundary", 1),
            role("CE1", "environment", 2), role("CR1", "refusal", 2)]


def summary(roles=None, **over):
    roles = roles_ok() if roles is None else roles
    kinds = {}
    for r in roles:
        bucket = kinds.setdefault(r["kind"], {"roles": 0, "matched": 0})
        bucket["roles"] += 1
        bucket["matched"] += 1 if r["expected_exit"] == r["observed_exit"] and r["set_match"] else 0
    matched = sum(b["matched"] for b in kinds.values())
    out = {"schema": "h04-calibration/1", "label": "offline control; not a model result", "calibrated": False, "status": BUILT, "partial": False,
           "evaluator_sha256": H64, "derived_sha256": H64, "control_set_sha256": H64,
           "draft": {"blob": H40, "sha256": H64, "agreement": "agree", "roles": []},
           "counts": {"roles": len(roles), "total": len(roles), "matched": matched, "mismatched": len(roles) - matched, "by_kind": kinds},
           "boundary": {"probes": 3, "failed": 0, "by_property": {"files": {"probes": 3, "failed": 0}}},
           "roles": roles, "pending_count": 3, "pending": ["one.", "two.", "three."]}
    out.update(over)
    return out


def fake_audit():
    prop = {"1": {"status": "PASS", "codes": []}, "2": {"status": "UNKNOWN", "codes": ["fingerprints-unavailable"]},
            "3": {"status": "UNKNOWN", "codes": ["hook-dispatch-unobserved", "host-surface-unlisted"]}}
    return {"outcome": "AUDIT: BLOCKED", "ready_for_live": False, "problems": [], "label": "offline static probe; not a model result",
            "arms": {"A": {"properties": prop}, "B": {"properties": prop}}}


def fake_dry_run(arm, dest, *, grade=None):
    return {"schema": "h04-capture/1", "label": "offline dry run; stub grade; not a model result", "arm": arm, "grade": {"status": "stub"},
            "candidate": {"final_tree": {"digest_incl_git": "x", "files": 3}}, "artifacts": {"repo_tree_digest_incl_git": "y", "patch": {}},
            "launch": {}}


class TempCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="h04-offline-test-")
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name).resolve()
        self.ev = self.tmp / "evidence"
        self.ev.mkdir()

    def put(self, data, name="calibration.json"):
        (self.ev / name).write_text(data if isinstance(data, str) else json.dumps(data))


class Assess(unittest.TestCase):
    """The labels, the problems and the exit code, from a sanitized summary or from none."""

    def test_no_summary_prints_pending_and_exits_zero(self):
        got = ro.assess(None)
        self.assertEqual((got["evaluator"], got["controls"], got["problems"], got["exit"]), (PENDING, PENDING, [], 0))

    def test_a_built_set_with_every_role_matched_is_built_and_exits_zero(self):
        got = ro.assess(summary())
        self.assertEqual((got["evaluator"], got["controls"], got["problems"], got["exit"]), (BUILT, BUILT, [], 0))

    def test_a_control_whose_expected_exit_is_two_and_that_exited_two_is_a_successful_observation(self):
        got = ro.assess(summary([role("CE1", "environment", 2), role("CR1", "refusal", 2)]))
        self.assertEqual((got["exit"], got["problems"]), (0, []))

    def test_a_partial_build_says_how_many_roles_are_built_and_still_exits_zero(self):
        s = summary(roles_ok()[:3], partial=True, status="PARTIAL (not every role was built)")
        s["counts"]["total"] = 37
        got = ro.assess(s)
        self.assertEqual(got["controls"], "PARTIAL (3 of 37 roles built; the rest pending)")
        self.assertEqual((got["evaluator"], got["exit"], got["problems"]), (BUILT, 0, []))

    def test_a_role_whose_set_did_not_match_exits_one_and_is_named(self):
        got = ro.assess(summary([role("CP1"), role("CN5", "negative", 1, match=False)], status="MISMATCH"))
        self.assertEqual((got["exit"], got["problems"]), (1, ["mismatch: CN5"]))
        self.assertEqual((got["evaluator"], got["controls"]), (BUILT, BUILT))

    def test_a_role_whose_exit_differs_is_a_mismatch_even_when_its_set_matched(self):
        got = ro.assess(summary([role("CN5", "negative", 1, observed=0)], status="MISMATCH"))
        self.assertEqual((got["exit"], got["problems"]), (1, ["mismatch: CN5"]))

    def test_a_draft_disagreement_prints_new_draft_needed_for_the_roles_and_exits_three(self):
        s = summary(status="NEW-DRAFT-NEEDED")
        s["draft"].update(agreement="disagree", roles=["CN3", "CP2"])
        got = ro.assess(s)
        self.assertEqual((got["evaluator"], got["controls"]), (BUILT, "NEW-DRAFT-NEEDED (CN3, CP2)"))
        self.assertEqual((got["exit"], got["problems"]), (3, ["new-draft-needed: CN3, CP2"]))

    def test_a_mismatch_beside_a_draft_disagreement_exits_one_and_lists_both(self):
        s = summary([role("CN5", "negative", 1, match=False)], status="MISMATCH")
        s["draft"].update(agreement="disagree", roles=["CN3"])
        got = ro.assess(s)
        self.assertEqual(got["exit"], 1)
        self.assertEqual(got["problems"], ["mismatch: CN5", "new-draft-needed: CN3"])
        self.assertEqual(got["controls"], "NEW-DRAFT-NEEDED (CN3)")

    def test_an_environment_ending_exits_two_and_wins_over_a_mismatch(self):
        s = summary([role("CN5", "negative", 1, match=False)], status="ENVIRONMENT")
        got = ro.assess(s)
        self.assertEqual(got["exit"], 2)
        # the evaluator is built, so the label does not say it is not: it says what the error leaves undone
        self.assertEqual((got["evaluator"], got["controls"]), (BUILT_ERROR, CONTROLS_ERROR))
        self.assertIn("calibration environment error", got["problems"])
        self.assertIn("mismatch: CN5", got["problems"])

    def test_a_failed_boundary_probe_is_an_environment_error_with_the_same_labels(self):
        s = summary()
        s["boundary"]["failed"] = 1
        got = ro.assess(s)
        self.assertEqual((got["exit"], got["evaluator"], got["controls"]), (2, BUILT_ERROR, CONTROLS_ERROR))

    def test_no_environment_error_label_is_the_pending_label_or_the_plain_built_label(self):
        # counter-control: each state keeps its own label, so a label can fail the test only by being wrong
        error = ro.assess(summary(status="ENVIRONMENT"))
        for label in (error["evaluator"], error["controls"]):
            self.assertNotIn(label, (PENDING, BUILT))
        self.assertEqual(ro.assess(None)["evaluator"], PENDING)
        self.assertEqual(ro.assess(summary())["evaluator"], BUILT)
        self.assertEqual(ro.assess(summary())["controls"], BUILT)

    def test_the_exit_is_one_of_zero_to_three_for_every_combination(self):
        for mismatch in (False, True):
            for disagree in (False, True):
                for env in (False, True):
                    s = summary([role("CN5", "negative", 1, match=not mismatch)], status="ENVIRONMENT" if env else "BUILT")
                    s["draft"].update(agreement="disagree" if disagree else "agree", roles=["CN3"] if disagree else [])
                    want = 2 if env else 1 if mismatch else 3 if disagree else 0
                    self.assertEqual(ro.assess(s)["exit"], want, (mismatch, disagree, env))


class ReadSummary(TempCase):
    def test_a_missing_file_is_none(self):
        self.assertIsNone(ro.read_summary(self.ev))

    def test_a_clean_summary_is_returned_as_data(self):
        self.put(summary())
        self.assertEqual(ro.read_summary(self.ev), summary())

    def refuses(self, data, why):
        self.put(data)
        with self.assertRaisesRegex(ro.Unusable, why):
            ro.read_summary(self.ev)

    def test_text_that_is_not_json_or_not_an_object_is_refused(self):
        self.refuses("not json", "not readable JSON")
        self.refuses("[1, 2]", "top-level keys")

    def test_a_summary_that_claims_calibration_is_refused(self):
        self.refuses(summary(calibrated=True), "calibrated flag")

    def test_a_wrong_schema_or_label_is_refused(self):
        self.refuses(summary(schema="h04-calibration/2"), "schema, the label")
        self.refuses(summary(label="a model result"), "schema, the label")

    def test_a_key_outside_the_schema_is_refused_at_every_level(self):
        extra_top = summary()
        extra_top["failed"] = ["x"]
        self.refuses(extra_top, "top-level keys")
        extra_role = summary()
        extra_role["roles"][0]["failed"] = []
        self.refuses(extra_role, "a role record is wrong")
        extra_draft = summary()
        extra_draft["draft"]["text"] = "x"
        self.refuses(extra_draft, "the draft record is wrong")
        extra_count = summary()
        extra_count["counts"]["set"] = 1
        self.refuses(extra_count, "the counts are wrong")
        extra_boundary = summary()
        extra_boundary["boundary"]["reason"] = "x"
        self.refuses(extra_boundary, "the boundary counts are wrong")
        extra_kind = summary()
        extra_kind["counts"]["by_kind"]["positive"]["set"] = 1
        self.refuses(extra_kind, "the counts by kind are wrong")

    def test_a_check_id_anywhere_in_the_text_is_refused(self):
        s = summary()
        s["pending"] = ["E3 failed."]
        self.refuses(s, "a check id appears")
        t = summary()
        t["roles"][0]["kind"] = "E7"
        self.refuses(t, "a check id appears")

    def test_a_malformed_hash_kind_or_role_id_is_refused(self):
        self.refuses(summary(evaluator_sha256="zz"), "a hash is malformed")
        bad = summary()
        bad["roles"][0]["id"] = "not a role; $(x)"
        self.refuses(bad, "a role record is wrong")
        kind = summary()
        kind["roles"][0]["kind"] = "qualified"
        self.refuses(kind, "a role record is wrong")
        short = summary()
        short["draft"]["blob"] = "abc"
        self.refuses(short, "a draft hash is malformed")
        draft_role = summary(status="NEW-DRAFT-NEEDED")
        draft_role["draft"].update(agreement="disagree", roles=["x; y"])
        self.refuses(draft_role, "the draft roles are wrong")

    def test_a_summary_that_disagrees_with_itself_is_refused(self):
        counts = summary()
        counts["counts"]["mismatched"] = 5
        self.refuses(counts, "the counts disagree with the roles")
        partial = summary(partial=True)
        self.refuses(partial, "the partial flag disagrees")
        kinds = summary()
        kinds["counts"]["by_kind"]["positive"]["matched"] = 0
        self.refuses(kinds, "the counts by kind disagree")
        twice = summary([role("CP1"), role("CP1")])
        self.refuses(twice, "a role appears twice")
        agree = summary()
        agree["draft"]["roles"] = ["CN3"]
        self.refuses(agree, "the draft roles are wrong")
        pending = summary()
        pending["pending_count"] = 9
        self.refuses(pending, "the pending list is wrong")
        status = summary(status="CALIBRATED")
        self.refuses(status, "the status or the partial flag is wrong")

    def test_the_unusable_message_never_echoes_the_file(self):
        self.put("SECRET-TEXT not json")
        with self.assertRaises(ro.Unusable) as caught:
            ro.read_summary(self.ev)
        self.assertNotIn("SECRET", str(caught.exception))
        self.put(summary(status="SECRET-STATUS"))
        with self.assertRaises(ro.Unusable) as caught:
            ro.read_summary(self.ev)
        self.assertNotIn("SECRET", str(caught.exception))


def run_main(argv, *, audit=fake_audit, dry=fake_dry_run):
    out = io.StringIO()
    with mock.patch.object(ro.ha, "audit_actual", audit), mock.patch.object(ro.hs, "capture_dry_run", dry), redirect_stdout(out):
        code = ro.main(argv)
    return code, out.getvalue()


class Main(TempCase):
    def test_with_no_summary_it_prints_every_label_the_audit_and_exits_zero(self):
        code, text = run_main(["--evidence", str(self.ev)])
        self.assertEqual(code, 0)
        lines = text.splitlines()
        self.assertEqual(lines[:2], [f"EVALUATOR: {PENDING}", f"CONTROLS: {PENDING}"])
        for line in (*LABELS, "problems: []", "AUDIT: BLOCKED", "A property 3: UNKNOWN [hook-dispatch-unobserved, host-surface-unlisted]"):
            self.assertIn(line, lines)
        self.assertEqual(sum(1 for ln in lines if ln.startswith("ready_for_live")), 1)

    def test_the_built_labels_come_from_the_summary(self):
        self.put(summary())
        code, text = run_main(["--evidence", str(self.ev)])
        self.assertEqual(code, 0)
        self.assertIn(f"EVALUATOR: {BUILT}", text)
        self.assertIn(f"CONTROLS: {BUILT}", text)

    def test_a_mismatch_sets_exit_one_and_prints_the_problem(self):
        self.put(summary([role("CN5", "negative", 1, match=False)], status="MISMATCH"))
        code, text = run_main(["--evidence", str(self.ev)])
        self.assertEqual(code, 1)
        self.assertIn('problems: ["mismatch: CN5"]', text)
        self.assertIn("AUDIT: BLOCKED", text)

    def test_a_draft_disagreement_prints_the_label_and_exits_three(self):
        s = summary(status="NEW-DRAFT-NEEDED")
        s["draft"].update(agreement="disagree", roles=["CN3"])
        self.put(s)
        code, text = run_main(["--evidence", str(self.ev)])
        self.assertEqual(code, 3)
        self.assertIn("CONTROLS: NEW-DRAFT-NEEDED (CN3)", text)

    def test_an_unusable_summary_exits_two_with_a_fixed_phrase_and_still_prints_the_labels(self):
        self.put("SECRET not json")
        code, text = run_main(["--evidence", str(self.ev)])
        self.assertEqual(code, 2)
        self.assertNotIn("SECRET", text)
        # nothing in the file can be trusted, so neither label claims a state: the evaluator is not called unbuilt and not called built
        self.assertIn(f"EVALUATOR: {UNUSABLE}", text)
        self.assertIn(f"CONTROLS: {UNUSABLE}", text)
        self.assertNotIn(PENDING, text)
        self.assertIn("calibration summary is unusable", text)
        for line in LABELS:
            self.assertIn(line, text)

    def test_an_environment_error_summary_prints_the_built_and_error_labels_and_exits_two(self):
        self.put(summary(status="ENVIRONMENT"))
        code, text = run_main(["--evidence", str(self.ev)])
        self.assertEqual(code, 2)
        self.assertIn(f"EVALUATOR: {BUILT_ERROR}", text)
        self.assertIn(f"CONTROLS: {CONTROLS_ERROR}", text)
        self.assertNotIn(PENDING, text)
        self.assertIn('problems: ["calibration environment error"]', text)
        for line in LABELS:
            self.assertIn(line, text)

    def test_the_audit_outcome_is_a_datum_and_never_the_exit(self):
        for outcome in ("AUDIT: PASS", "AUDIT: DISCLOSED-EXPOSURE", "AUDIT: BLOCKED"):
            def audit(outcome=outcome):
                return {**fake_audit(), "outcome": outcome}
            code, text = run_main(["--evidence", str(self.ev)], audit=audit)
            self.assertEqual(code, 0, outcome)
            self.assertIn(outcome, text.splitlines())

    def test_ready_for_live_is_false_whatever_the_audit_says(self):
        code, text = run_main(["--evidence", str(self.ev)], audit=lambda: {**fake_audit(), "ready_for_live": True})
        self.assertIn("ready_for_live: false", text)
        self.assertNotIn("ready_for_live: true", text)

    def test_it_writes_exactly_the_two_receipts_and_leaves_every_other_file_alone(self):
        self.put(summary())
        (self.ev / "validation.json").write_text('{"keep": true}\n')
        before = {p.name: p.read_bytes() for p in self.ev.iterdir()}
        run_main(["--evidence", str(self.ev)])
        after = {p.name: p.read_bytes() for p in self.ev.iterdir()}
        self.assertEqual(set(after) - set(before), {"audit.json", "capture-schema.json"})
        for name, data in before.items():
            self.assertEqual(after[name], data, name)

    def test_the_capture_schema_receipt_drops_the_digests_that_change_between_runs(self):
        run_main(["--evidence", str(self.ev)])
        record = json.loads((self.ev / "capture-schema.json").read_text())
        self.assertNotIn("digest_incl_git", json.dumps(record))
        self.assertNotIn("repo_tree_digest_incl_git", json.dumps(record))
        self.assertEqual(record["grade"], {"status": "stub"})

    def test_the_audit_receipt_is_the_audit_result_as_json(self):
        run_main(["--evidence", str(self.ev)])
        self.assertEqual(json.loads((self.ev / "audit.json").read_text()), fake_audit())

    def test_an_audit_that_cannot_run_exits_two_names_only_the_error_type_and_writes_no_receipt(self):
        def broken():
            raise OSError("/Users/someone/secret/path")
        code, text = run_main(["--evidence", str(self.ev)], audit=broken)
        self.assertEqual(code, 2)
        self.assertIn("OSError", text)
        self.assertNotIn("/Users/", text)
        self.assertEqual(sorted(p.name for p in self.ev.iterdir()), [])

    def test_a_dry_run_that_cannot_run_exits_two_and_writes_no_receipt(self):
        def broken(arm, dest, *, grade=None):
            raise ValueError("x")
        code, _ = run_main(["--evidence", str(self.ev)], dry=broken)
        self.assertEqual(code, 2)
        self.assertEqual(sorted(p.name for p in self.ev.iterdir()), [])

    def test_a_directory_outside_the_evidence_and_temp_areas_is_refused_before_any_work(self):
        outside = HERE / "h04-not-allowed"
        self.addCleanup(shutil.rmtree, outside, ignore_errors=True)
        calls = []
        code, text = run_main(["--evidence", str(outside)], audit=lambda: calls.append("audit") or fake_audit())
        self.assertEqual(code, 2)
        self.assertEqual(calls, [])
        self.assertEqual(json.loads(text)["status"], "refused")
        self.assertFalse(outside.exists())

    def test_a_receipt_directory_that_cannot_be_written_exits_two_and_names_only_the_error_type(self):
        blocker = self.tmp / "blocker"
        blocker.write_text("a file, not a directory")
        code, text = run_main(["--evidence", str(blocker)])
        self.assertEqual(code, 2)
        self.assertIn("a receipt could not be written (", text)
        self.assertNotIn(str(self.tmp), text)
        self.assertEqual(blocker.read_text(), "a file, not a directory")

    def test_the_default_evidence_directory_is_the_h04_evidence_directory(self):
        self.assertEqual(ro.EVIDENCE_DIR, hv.EVIDENCE_DIR)
        self.assertEqual(ro.EVIDENCE_DIR.relative_to(common.REPO_ROOT), Path("docs/specs/125-v3-poc/evidence/h04"))

    def test_the_stand_in_dry_run_uses_arm_a_and_no_grade(self):
        seen = []

        def dry(arm, dest, *, grade=None):
            seen.append((arm, grade))
            return fake_dry_run(arm, dest)
        run_main(["--evidence", str(self.ev)], dry=dry)
        self.assertEqual(seen, [("A", None)])


class RealRun(unittest.TestCase):
    """The real audit and the real stand-in dry run of the frozen bytes, through two concurrent processes. The first directory holds no
    summary and the second holds a synthetic built one. Both are temp directories, so no committed receipt is touched."""

    @classmethod
    def setUpClass(cls):
        if not all(hl.arm_snapshot(arm).is_dir() for arm in hl.ARMS):
            raise unittest.SkipTest("the frozen A and B snapshots are absent from the retained cache")
        for pin in export_h04.PINS.values():
            if subprocess.run(["git", "rev-parse", "--verify", "-q", pin["ref"] + "^{commit}"], cwd=common.REPO_ROOT,
                              capture_output=True).returncode != 0:
                raise unittest.SkipTest("the H04 pin refs are absent from this repository")
        cls._tmp = tempfile.TemporaryDirectory(prefix="h04-offline-real-")
        cls.addClassCleanup(cls._tmp.cleanup)
        base = Path(cls._tmp.name).resolve()
        cls.one, cls.two = base / "one", base / "two"
        cls.one.mkdir()
        cls.two.mkdir()
        (cls.two / "calibration.json").write_text(json.dumps(summary()))
        procs = [subprocess.Popen([sys.executable, str(HERE / "run_h04_offline.py"), "--evidence", str(d)], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True) for d in (cls.one, cls.two)]
        cls.done = [p.communicate(timeout=900) + (p.returncode,) for p in procs]

    def test_each_process_exits_zero(self):
        for out, err, code in self.done:
            self.assertEqual(code, 0, err[-400:])

    def test_the_process_without_a_summary_prints_the_pending_labels_and_the_blocked_audit(self):
        lines = self.done[0][0].splitlines()
        self.assertEqual(lines[:2], [f"EVALUATOR: {PENDING}", f"CONTROLS: {PENDING}"])
        for line in (*LABELS, "problems: []", "AUDIT: BLOCKED"):
            self.assertIn(line, lines)

    def test_the_process_with_a_built_summary_prints_the_built_labels(self):
        lines = self.done[1][0].splitlines()
        self.assertEqual(lines[:2], [f"EVALUATOR: {BUILT}", f"CONTROLS: {BUILT}"])
        for line in (*LABELS, "problems: []", "AUDIT: BLOCKED"):
            self.assertIn(line, lines)

    def test_the_real_audit_is_blocked_and_never_ready_for_live(self):
        audit = json.loads((self.one / "audit.json").read_text())
        self.assertEqual((audit["outcome"], audit["ready_for_live"], audit["problems"]), ("AUDIT: BLOCKED", False, []))
        self.assertEqual(sorted(audit["arms"]), ["A", "B"])
        for arm in "AB":
            self.assertEqual(sorted(audit["arms"][arm]["properties"]), ["1", "2", "3"])
            self.assertNotEqual(audit["arms"][arm]["properties"]["3"]["status"], "PASS", arm)

    def test_the_real_capture_schema_receipt_is_the_stub_schema(self):
        record = json.loads((self.one / "capture-schema.json").read_text())
        self.assertEqual((record["schema"], record["grade"]["status"], record["arm"]), ("h04-capture/1", "stub", "A"))
        self.assertIn("not a model result", record["label"])

    def test_the_receipts_are_the_same_bytes_on_every_run(self):
        for name in ("audit.json", "capture-schema.json"):
            self.assertEqual((self.one / name).read_bytes(), (self.two / name).read_bytes(), name)

    def test_the_receipts_hold_no_machine_path_or_session_reference(self):
        for name in ("audit.json", "capture-schema.json"):
            text = (self.one / name).read_text()
            for word in ("/Users/", "/tmp/", "/private/", "session-state", ".copilot"):
                self.assertNotIn(word, text, (name, word))

    def test_each_directory_holds_only_its_receipts_and_the_summary_it_was_given(self):
        self.assertEqual(sorted(p.name for p in self.one.iterdir()), ["audit.json", "capture-schema.json"])
        self.assertEqual(sorted(p.name for p in self.two.iterdir()), ["audit.json", "calibration.json", "capture-schema.json"])


class Shape(unittest.TestCase):
    def test_the_command_has_no_credential_network_launch_or_grader_code(self):
        text = (HERE / "run_h04_offline.py").read_text()
        for word in ("GhAuthToken", "RealUpstream", "verify_identity", "preflight_only", "run_trial", "import grading", "grading.",
                     "c3_proxy", "socket", "urllib", "http.client", "gh auth", "Popen", "approve", "i-have-owner-approval"):
            self.assertNotIn(word, text, word)

    def test_the_command_never_resolves_a_trusted_path_name(self):
        text = (HERE / "run_h04_offline.py").read_text()
        for word in ("hidden", "oracle", "calibrate.py", "gate_grade", "controls/", "/controls", "evaluator-draft", "target/"):
            self.assertNotIn(word, text, word)

    def test_the_command_offers_no_kind_credential_prompt_or_approval_option(self):
        text = (HERE / "run_h04_offline.py").read_text()
        for flag in ("--kind", "--token", "--prompt", "--approval", "--ref", "--live", "--smoke", "--trial"):
            self.assertNotIn(flag, text, flag)
        # the only quoted flags are the evidence directory, the zero-model listing's own switch and `--plugin-dir`, the name of the launch's
        # own flag that the plan reads the arm's snapshot from; it is not an option of the command (the Process and Shape tests of the
        # listing pin that the command accepts `--evidence` after the switch and nothing else)
        self.assertEqual(sorted(set(re.findall(r'"(--[\w-]+)"', text))), ["--cli-inventory", "--evidence", "--plugin-dir"])

    def test_it_reads_nothing_but_the_sanitized_summary_name(self):
        text = (HERE / "run_h04_offline.py").read_text()
        self.assertEqual(sorted(set(re.findall(r'"([\w-]+\.json)"', text))),
                         ["audit.json", "calibration.json", "capture-schema.json", "cli-inventory.json"])

    def test_the_docstring_names_every_label_the_command_can_print(self):
        for word in ("PENDING (not built)", "PARTIAL", "BUILT", "ERROR", "UNKNOWN", "NEW-DRAFT-NEEDED", "--cli-inventory"):
            self.assertIn(word, ro.__doc__, word)
        for word in ("not built yet", "proposed"):
            self.assertNotIn(word, ro.__doc__, word)


if __name__ == "__main__":
    unittest.main()
