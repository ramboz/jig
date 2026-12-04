"""H04 H10a and T3: the `--cli-inventory` command of `run_h04_offline.py`, on a stand-in CLI and never on the pinned one.

Offline. The command is the one caller of the zero-model listing runner. It builds each arm's launch as data (the launch wrapper starts
nothing), hands the runner plain data and reads the runner's records. It starts no session, takes no prompt, no model, no credential,
no network setting, no kind and no approval, and nothing it prints or writes is a model result. A stand-in shell script takes the place
of the pinned CLI everywhere, and the stand-in's hash is made the pin for a test, so a test that lets the command reach a listing
lists the stand-in. A test that leaves the real pin in place sets the CLI path to a stand-in, so the pin refuses it before anything runs.
Each negative has a counter-control. The seven credential, network, launch and grader spies of `test_h04_seam.py` and a spy on the gate
stay silent throughout."""
import ast
import contextlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import common  # noqa: E402
import export_h04  # noqa: E402
import h04_inventory as hi  # noqa: E402
import h04_launch as hl  # noqa: E402
import h04_seam as hs  # noqa: E402
import isolation  # noqa: E402
import run_h04_offline as ro  # noqa: E402
import test_h04_inventory as ti  # noqa: E402
import test_h04_offline as to  # noqa: E402
import test_h04_seam as seam  # noqa: E402

ARMS = ("A", "B")
NEEDS_SANDBOX = unittest.skipUnless(os.path.exists(isolation.SANDBOX_EXEC), "sandbox-exec is absent from this machine")
NO_PATH_OF_THIS_MACHINE = ("/Users/", "/private/", "/tmp/", "/var/", "session-state", ".copilot", "v3p-c3-")
INSTRUCTION = {"id": "model-agents-md", "label": "AGENTS.md", "location": "repository", "type": "model", "sourcePath": "AGENTS.md",
               "defaultDisabled": False}


def snapshots_present() -> bool:
    return all(hl.arm_snapshot(arm).is_dir() for arm in ARMS)


def needs_frozen_bytes(test_case):
    if not snapshots_present():
        raise unittest.SkipTest("the frozen A and B snapshots are absent from the retained cache")


def pins_present() -> bool:
    for pin in export_h04.PINS.values():
        done = subprocess.run(["git", "rev-parse", "--verify", "-q", pin["ref"] + "^{commit}"], cwd=common.REPO_ROOT, capture_output=True)
        if done.returncode != 0:
            return False
    return True


def skill_rows(arm):
    """What a listing of the arm's own snapshot says: one row per skill directory that holds a SKILL.md (the shared `_common` directory
    holds none, and no listing names it), enabled, at the skill's directory."""
    snap = hl.arm_snapshot(arm)
    return [{"name": p.name, "source": "plugin", "enabled": True, "path": str(snap / ".github" / "skills" / p.name)}
            for p in sorted((snap / ".github" / "skills").iterdir()) if (p / "SKILL.md").is_file()]


def stand_in(add_cleanup, *, fail=(), skill_exit=0):
    """One script for both arms. It answers each arm's skill listing with the rows of that arm's own snapshot (exit 3 for an arm in
    `fail`), the instruction listing with one AGENTS.md row, and exits 64 for anything else. Returns (path, sha256)."""
    cases = []
    for arm in ARMS:
        rows = json.dumps(skill_rows(arm))
        assert "'" not in rows
        cases.append(f"  \"--plugin-dir {hl.arm_snapshot(arm)} skill list --json\") printf '%s\\n' '{rows}'; exit {3 if arm in fail else skill_exit};;")
    instruction = json.dumps([INSTRUCTION])
    script = ("#!/bin/bash\ncase \"$*\" in\n" + "\n".join(cases) + f"\n  \"instruction list --json\") printf '%s\\n' '{instruction}'; exit 0;;\n"
              "  *) echo \"unexpected: $*\" >&2; exit 64;;\nesac\n")
    base = seam.temp_base()
    add_cleanup(hl.remove_workspace, base)
    path = base / "standin"
    path.write_text(script)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path, common.sha256_file(path)


def run_dir(test, arm):
    """An arm's run directory in the driver's layout, without an export: the working directory holds one AGENTS.md."""
    base = seam.temp_base()
    test.addCleanup(hl.remove_workspace, base)
    for name in (*hl.RUN_DIRS, "trust"):
        (base / name).mkdir()
    for name in ("repo", ".tmp", "fixture"):
        (base / "ws" / name).mkdir(parents=True)
    (base / "ws" / "repo" / "AGENTS.md").write_text("# agents\n")
    return base


def quick_launch(test, arm):
    return hl.build_h04_launch(arm, base=run_dir(test, arm), proxy_port=1, dummy_token=d.new_dummy_pat())


def canned_record(plan, status="listed", *, blockers=(), problems=(), proof=None):
    """A record in the runner's shape for a plan, with one skill under the plan's plugin directory and one instruction."""
    listed = status == "listed"
    skill = {"name": "alpha", "source": "plugin", "enabled": True, "path": os.path.join(plan["plugin_dir"], ".github", "skills", "alpha")}
    if proof is None:
        proof = {"structural": True, "os": True} if status != "not-run" else {"structural": False, "os": None}
    return {"status": status, "blockers": list(blockers), "problems": list(problems), "proof": proof,
            "skills": [skill] if listed else None, "instructions": [dict(INSTRUCTION)] if listed else None}


def fake_actual(test, seen=None, launches=None):
    """A stand-in for the audit of the actual bytes: it takes each arm's launch from `launches` or builds it on an empty run directory
    (no export), calls the inventory callback as the real audit does and returns a result in the audit's shape. Nothing is read from
    the frozen bytes beyond the launch."""
    def actual(inventory=None):
        arms = {}
        for arm in ARMS:
            launch = launches[arm] if launches is not None else quick_launch(test, arm)
            report = inventory(arm, launch) if inventory is not None else None
            if seen is not None:
                seen.append({"arm": arm, "launch": launch, "report": report})
            props = {"1": {"status": "PASS", "codes": []}, "2": {"status": "UNKNOWN", "codes": ["fingerprints-unavailable"]},
                     "3": {"status": "UNKNOWN", "codes": ["hook-dispatch-unobserved", "host-surface-unlisted"]}}
            arms[arm] = {"properties": props, "steps": {"target_configuration": {
                "host_loading": "unobserved" if report is None else "partial", "loaded_by_host": None if report is None else 0}}}
        return {"outcome": "AUDIT: BLOCKED", "ready_for_live": False, "problems": [], "label": "offline static probe; not a model result",
                "arms": arms}
    return actual


class Rig(unittest.TestCase):
    """A temp evidence directory and the helpers to run the command in this process with the spies in place."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="h04-cli-inventory-test-")
        self.addCleanup(self._tmp.cleanup)
        self.ev = Path(self._tmp.name).resolve() / "evidence"
        self.ev.mkdir()

    def receipt(self):
        return json.loads((self.ev / ro.CLI_INVENTORY).read_text())

    def run_cmd(self, *, actual=None, runner=None, args=None):
        """Run the command in this process under the seven spies and a spy on the gate. Returns (exit code, printed text)."""
        out, gate = io.StringIO(), []
        with contextlib.ExitStack() as stack:
            stack.enter_context(mock.patch.object(ro.ha, "audit_actual", actual or fake_actual(self)))
            if runner is not None:
                stack.enter_context(mock.patch.object(ro.hi, "run_listing", runner))
            stack.enter_context(mock.patch.object(hs, "dispatch_live", lambda *a, **k: gate.append(a) or {"status": "refused", "detail": "spy"}))
            spies = stack.enter_context(seam.Spies())
            stack.enter_context(redirect_stdout(out))
            code = ro.cli_inventory(args if args is not None else ["--evidence", str(self.ev)])
        self.assertTrue(spies.untouched(), spies.order)
        self.assertEqual(gate, [], "the gate is a refusal surface for live kinds and the listing never reaches it")
        return code, out.getvalue()


# ---------------------------------------------------------------------------- the plan, as plain data from the launch
class Plan(unittest.TestCase):
    def setUp(self):
        needs_frozen_bytes(self)
        self.launch = {arm: quick_launch(self, arm) for arm in ARMS}

    def value(self, arm, flag):
        argv = self.launch[arm]["argv"]
        return argv[argv.index(flag) + 1]

    def test_the_plan_has_exactly_the_closed_keys_and_takes_each_value_from_the_arms_launch(self):
        for arm in ARMS:
            launch, plan = self.launch[arm], ro.plan_from_launch(arm, self.launch[arm])
            env = launch["env"]
            self.assertEqual(set(plan), hi.PLAN_KEYS, arm)
            self.assertEqual((plan["arm"], plan["cli"], plan["cwd"], plan["plugin_dir"]),
                             (arm, launch["argv"][0], self.value(arm, "-C"), self.value(arm, "--plugin-dir")), arm)
            self.assertEqual((plan["home"], plan["copilot_home"], plan["tmpdir"]), (env["HOME"], env["COPILOT_HOME"], env["TMPDIR"]), arm)
            self.assertEqual(plan["base"], str(Path(env["COPILOT_HOME"]).parent), arm)
            self.assertEqual(plan["skill_disable"], list(launch["skill_disable"]), arm)
            self.assertEqual(plan["cli_sha256"], d.PIN_CLI["sha256"], arm)

    def test_each_arm_lists_its_own_snapshot_and_disables_what_its_launch_disables(self):
        a, b = (ro.plan_from_launch(arm, self.launch[arm]) for arm in ARMS)
        self.assertEqual((a["plugin_dir"], b["plugin_dir"]), (str(hl.arm_snapshot("A")), str(hl.arm_snapshot("B"))))
        self.assertEqual(a["skill_disable"], ti.BUILTINS)
        self.assertTrue(set(ti.BUILTINS) < set(b["skill_disable"]))
        self.assertNotEqual(a["plugin_dir"], b["plugin_dir"])

    def test_the_profile_is_the_launches_profile_without_any_network_permit_and_nothing_else_changes(self):
        for arm in ARMS:
            launch, plan = self.launch[arm], ro.plan_from_launch(arm, self.launch[arm])
            self.assertEqual(hi.structural_blockers({**plan, "cli_sha256": "0" * 64}), ["cli-identity"], "only the identity can differ here")
            self.assertEqual(hi.strip_network(plan["profile"]), plan["profile"])  # nothing left to remove
            self.assertNotEqual(launch["profile"], plan["profile"])  # control: the launch's own profile held permits to remove
            kept = [ln for ln in launch["profile"].splitlines() if not ln.startswith("(allow network-")]
            self.assertEqual(plan["profile"].splitlines(), kept, arm)

    def test_nothing_of_the_launch_but_its_paths_and_the_skill_names_is_in_the_plan(self):
        for arm in ARMS:
            launch, plan = self.launch[arm], ro.plan_from_launch(arm, self.launch[arm])
            dump = json.dumps(plan)
            token = launch["env"]["COPILOT_GITHUB_TOKEN"]
            self.assertTrue(token and token not in dump, arm)
            for needle in (d.APPROVED["model"], "--allow-tool", "--secret-env-vars", "HTTPS_PROXY", "NODE_EXTRA_CA_CERTS", hl.request_text()[:40]):
                self.assertNotIn(needle, dump, (arm, needle))

    def test_a_launch_without_the_working_directory_or_the_plugin_directory_or_the_run_home_is_refused(self):
        launch = self.launch["A"]
        broken = {"no -C": {**launch, "argv": [a for a in launch["argv"] if a != "-C"]},
                  "no --plugin-dir": {**launch, "argv": [a for a in launch["argv"] if a != "--plugin-dir"]},
                  "no COPILOT_HOME": {**launch, "env": {k: v for k, v in launch["env"].items() if k != "COPILOT_HOME"}}}
        for label, bad in broken.items():
            with self.subTest(label), self.assertRaises((ValueError, KeyError)):
                ro.plan_from_launch("A", bad)
        ro.plan_from_launch("A", launch)  # counter-control: the same launch, whole, is accepted


LABELS = ("LIVE: BLOCKED (no H04 approval)", "calibrated: false", "ready_for_live: false")


# ---------------------------------------------------------------------------- the command, with a canned runner (no process starts)
class Command(Rig):
    def setUp(self):
        super().setUp()
        needs_frozen_bytes(self)
        self.plans = []

    def runner(self, **per_arm):
        """A canned runner: it records the plan and the timeout it was given and answers per arm, `listed` unless the arm says else."""
        def run(plan, timeout=None):
            self.plans.append((plan, timeout))
            return per_arm[plan["arm"]](plan) if plan["arm"] in per_arm else canned_record(plan)
        return run

    def test_with_both_arms_listed_it_prints_the_lines_exits_zero_and_writes_exactly_one_receipt(self):
        code, text = self.run_cmd(runner=self.runner())
        lines = text.splitlines()
        self.assertEqual(code, 0, text)
        self.assertEqual(lines[:2], ["CLI-INVENTORY A: listed (skills 1, instructions 1)", "CLI-INVENTORY B: listed (skills 1, instructions 1)"])
        for line in (*LABELS, "problems: []", "AUDIT: BLOCKED"):
            self.assertIn(line, lines)
        self.assertEqual([p.name for p in self.ev.iterdir()], [ro.CLI_INVENTORY])

    def put_summary(self, data):
        (self.ev / ro.SUMMARY).write_text(data if isinstance(data, str) else json.dumps(data))

    def test_it_prints_the_two_labels_of_the_default_report_after_the_inventory_lines_and_reads_the_summary_only(self):
        self.put_summary(to.summary())
        before = (self.ev / ro.SUMMARY).read_bytes()
        code, text = self.run_cmd(runner=self.runner())
        lines = text.splitlines()
        self.assertEqual(code, 0, text)
        self.assertEqual(lines[:4], ["CLI-INVENTORY A: listed (skills 1, instructions 1)", "CLI-INVENTORY B: listed (skills 1, instructions 1)",
                                    f"EVALUATOR: {to.BUILT}", f"CONTROLS: {to.BUILT}"])
        for line in (*LABELS, "problems: []", "AUDIT: BLOCKED"):
            self.assertIn(line, lines)
        self.assertEqual((self.ev / ro.SUMMARY).read_bytes(), before)
        self.assertEqual(sorted(p.name for p in self.ev.iterdir()), sorted([ro.CLI_INVENTORY, ro.SUMMARY]))

    def test_with_no_summary_both_labels_read_pending_as_they_do_in_the_default_report(self):
        code, text = self.run_cmd(runner=self.runner())
        self.assertEqual(code, 0, text)
        self.assertEqual(text.splitlines()[2:4], [f"EVALUATOR: {to.PENDING}", f"CONTROLS: {to.PENDING}"])

    def test_with_both_arms_listed_the_exit_follows_the_summary_by_the_default_commands_precedence(self):
        draft = to.summary(status="NEW-DRAFT-NEEDED")
        draft["draft"].update(agreement="disagree", roles=["CN3"])
        cases = {"mismatch": (to.summary([to.role("CN5", "negative", 1, match=False)], status="MISMATCH"), 1, 'problems: ["mismatch: CN5"]'),
                 "draft": (draft, 3, 'problems: ["new-draft-needed: CN3"]'),
                 "environment": (to.summary(status="ENVIRONMENT"), 2, 'problems: ["calibration environment error"]'),
                 "matched": (to.summary(), 0, "problems: []")}
        for name, (data, want, problem) in cases.items():
            with self.subTest(name):
                self.put_summary(data)
                code, text = self.run_cmd(runner=self.runner())
                self.assertEqual(code, want, text)
                self.assertIn(problem, text.splitlines())
                self.assertEqual(self.receipt()["arms"]["A"]["status"], "listed")  # the listing ran and its receipt is written in every case

    def test_an_environment_error_summary_prints_the_built_and_error_labels_and_not_pending(self):
        self.put_summary(to.summary(status="ENVIRONMENT"))
        code, text = self.run_cmd(runner=self.runner())
        self.assertEqual(code, 2)
        self.assertIn(f"EVALUATOR: {to.BUILT_ERROR}", text)
        self.assertIn(f"CONTROLS: {to.CONTROLS_ERROR}", text)
        self.assertNotIn(to.PENDING, text)

    def test_an_unusable_summary_is_a_fixed_phrase_and_the_listing_still_runs_and_writes_its_receipt(self):
        self.put_summary("SECRET not json")
        code, text = self.run_cmd(runner=self.runner())
        self.assertEqual(code, 2)
        self.assertNotIn("SECRET", text)
        self.assertIn(f"EVALUATOR: {to.UNUSABLE}", text)
        self.assertIn(f"CONTROLS: {to.UNUSABLE}", text)
        self.assertIn("calibration summary is unusable", text)
        self.assertEqual(self.receipt()["arms"]["B"]["status"], "listed")

    def test_a_listing_problem_outranks_a_clean_summary_and_a_summary_problem_stays_listed_beside_it(self):
        self.put_summary(to.summary([to.role("CN5", "negative", 1, match=False)], status="MISMATCH"))
        refused = lambda plan: canned_record(plan, "not-run", blockers=["cli-identity"])  # noqa: E731
        code, text = self.run_cmd(runner=self.runner(B=refused))
        self.assertEqual(code, 2)  # the order is 2, then 1, then 3, then 0 as in the default report
        self.assertIn('problems: ["mismatch: CN5", "arm B not-run"]', text.splitlines())
        self.put_summary(to.summary())
        code, text = self.run_cmd(runner=self.runner(B=refused))
        self.assertEqual(code, 2)
        self.assertIn('problems: ["arm B not-run"]', text.splitlines())

    def test_a_summary_that_names_a_check_is_not_echoed_and_the_labels_still_print(self):
        leak = to.summary()
        leak["pending"] = ["E3 failed", "two.", "three."]
        self.put_summary(leak)
        code, text = self.run_cmd(runner=self.runner())
        self.assertEqual(code, 2)
        self.assertNotIn("E3", text)
        self.assertIn(f"EVALUATOR: {to.UNUSABLE}", text)

    def test_the_runner_gets_plain_data_for_arm_a_then_arm_b_with_the_listing_timeout(self):
        self.run_cmd(runner=self.runner())
        self.assertEqual([plan["arm"] for plan, _ in self.plans], ["A", "B"])
        for plan, timeout in self.plans:
            self.assertEqual(set(plan), hi.PLAN_KEYS)
            self.assertEqual(timeout, ro.LISTING_TIMEOUT)
        self.assertTrue(0 < ro.LISTING_TIMEOUT <= 300)

    def test_the_receipt_has_the_schema_the_non_result_label_and_the_two_flags_false(self):
        self.run_cmd(runner=self.runner())
        receipt = self.receipt()
        self.assertEqual(sorted(receipt), ["arms", "audit", "calibrated", "cli", "label", "ready_for_live", "schema"])
        self.assertEqual(receipt["schema"], "h04-cli-inventory/1")
        self.assertIn("not a model result", receipt["label"])
        self.assertIn("offline", receipt["label"])
        self.assertIs(receipt["calibrated"], False)
        self.assertIs(receipt["ready_for_live"], False)
        self.assertEqual(receipt["cli"], {"version": d.PIN_CLI["version"], "sha256": d.PIN_CLI["sha256"]})
        for (plan, _), arm in zip(self.plans, ARMS):
            self.assertEqual(receipt["arms"][arm], hi.public(canned_record(plan), plan), arm)

    def test_the_receipt_audit_summary_holds_the_outcome_the_properties_and_what_the_host_loading_was(self):
        self.run_cmd(runner=self.runner())
        audit = self.receipt()["audit"]
        self.assertEqual(sorted(audit), ["arms", "outcome"])
        self.assertEqual(audit["outcome"], "AUDIT: BLOCKED")
        for arm in ARMS:
            self.assertEqual(sorted(audit["arms"][arm]), ["host_loading", "loaded_by_host", "properties"])
            self.assertEqual((audit["arms"][arm]["host_loading"], audit["arms"][arm]["loaded_by_host"]), ("partial", 0))
            self.assertEqual(audit["arms"][arm]["properties"]["3"]["status"], "UNKNOWN")

    def test_the_host_report_of_a_listed_arm_reaches_the_audit_and_an_arm_that_did_not_list_gives_none(self):
        seen = []
        failed = lambda plan: canned_record(plan, "failed", problems=["skill-list-exit"])  # noqa: E731
        code, text = self.run_cmd(actual=fake_actual(self, seen), runner=self.runner(B=failed))
        self.assertEqual(code, 2)
        self.assertEqual([s["arm"] for s in seen], ["A", "B"])
        report = seen[0]["report"]
        self.assertIs(report["complete"], False)
        self.assertEqual(sorted({s["role"] for s in report["surfaces"]}), ["instruction", "skill"])
        self.assertIsNone(seen[1]["report"])
        self.assertIn("CLI-INVENTORY B: failed [skill-list-exit]", text.splitlines())
        self.assertEqual((self.receipt()["arms"]["B"]["status"], self.receipt()["arms"]["B"]["problems"]), ("failed", ["skill-list-exit"]))
        self.assertEqual(self.receipt()["audit"]["arms"]["B"]["host_loading"], "unobserved")
        self.assertIsNone(self.receipt()["audit"]["arms"]["B"]["loaded_by_host"])

    def test_an_arm_that_is_refused_is_recorded_with_its_blockers_and_the_exit_is_two(self):
        refused = lambda plan: canned_record(plan, "not-run", blockers=["cli-identity"])  # noqa: E731
        code, text = self.run_cmd(runner=self.runner(A=refused, B=refused))
        self.assertEqual(code, 2)
        self.assertEqual(text.splitlines()[:2], ["CLI-INVENTORY A: not-run [cli-identity]", "CLI-INVENTORY B: not-run [cli-identity]"])
        self.assertIn('problems: ["arm A not-run", "arm B not-run"]', text)
        for arm in ARMS:
            self.assertEqual((self.receipt()["arms"][arm]["status"], self.receipt()["arms"][arm]["blockers"]), ("not-run", ["cli-identity"]))
        self.assertIn("AUDIT: BLOCKED", text)  # the audit is still read, with no listing behind it

    def test_the_exit_is_zero_only_when_both_arms_are_listed(self):
        kinds = {"listed": lambda plan: canned_record(plan), "failed": lambda plan: canned_record(plan, "failed", problems=["timeout"]),
                 "not-run": lambda plan: canned_record(plan, "not-run", blockers=["network-proof-unavailable"])}
        for a in kinds:
            for b in kinds:
                with self.subTest(A=a, B=b):
                    code, _ = self.run_cmd(runner=self.runner(A=kinds[a], B=kinds[b]))
                    self.assertEqual(code, 0 if (a, b) == ("listed", "listed") else 2)

    def test_a_runner_that_raises_exits_two_names_only_the_error_type_and_writes_no_receipt(self):
        def broken(plan, timeout=None):
            raise OSError("/Users/someone/secret/path")
        code, text = self.run_cmd(runner=broken)
        self.assertEqual(code, 2)
        self.assertIn("OSError", text)
        self.assertNotIn("/Users/", text)
        self.assertEqual(list(self.ev.iterdir()), [])

    def test_an_audit_that_cannot_run_exits_two_names_only_the_error_type_and_writes_no_receipt(self):
        def broken(inventory=None):
            raise ValueError("/Users/someone/secret/path")
        code, text = self.run_cmd(actual=broken, runner=self.runner())
        self.assertEqual(code, 2)
        self.assertIn("ValueError", text)
        self.assertNotIn("/Users/", text)
        self.assertEqual(list(self.ev.iterdir()), [])
        self.assertEqual(self.plans, [])

    def test_a_directory_outside_the_evidence_and_temp_areas_is_refused_before_any_work(self):
        outside = HERE / "h04-not-allowed"
        self.addCleanup(shutil.rmtree, outside, ignore_errors=True)
        code, text = self.run_cmd(runner=self.runner(), args=["--evidence", str(outside)])
        self.assertEqual(code, 2)
        self.assertEqual(self.plans, [])
        self.assertEqual(json.loads(text)["status"], "refused")
        self.assertFalse(outside.exists())

    def test_a_receipt_directory_that_cannot_be_written_exits_two_and_names_only_the_error_type(self):
        blocker = self.ev.parent / "blocker"
        blocker.write_text("a file, not a directory")
        code, text = self.run_cmd(runner=self.runner(), args=["--evidence", str(blocker)])
        self.assertEqual(code, 2)
        self.assertIn("a receipt could not be written (", text)
        self.assertNotIn(str(self.ev.parent), text)
        self.assertEqual(blocker.read_text(), "a file, not a directory")

    def test_the_receipt_holds_no_machine_path_and_the_output_holds_none_either(self):
        code, text = self.run_cmd(runner=self.runner())
        self.assertEqual(code, 0)
        for blob in ((self.ev / ro.CLI_INVENTORY).read_text(), text):
            for needle in NO_PATH_OF_THIS_MACHINE:
                self.assertNotIn(needle, blob, needle)
        self.assertTrue(any(needle in json.dumps(self.plans[0][0]) for needle in NO_PATH_OF_THIS_MACHINE))  # control: the plan holds them

    def test_every_other_file_of_the_evidence_directory_is_left_alone_and_a_second_run_replaces_only_its_own_receipt(self):
        for name in ("audit.json", "calibration.json", "capture-schema.json"):
            (self.ev / name).write_text('{"keep": "' + name + '"}\n')
        before = {p.name: p.read_bytes() for p in self.ev.iterdir()}
        self.run_cmd(runner=self.runner())
        first = (self.ev / ro.CLI_INVENTORY).read_bytes()
        self.run_cmd(runner=self.runner())
        after = {p.name: p.read_bytes() for p in self.ev.iterdir()}
        self.assertEqual(set(after) - set(before), {ro.CLI_INVENTORY})
        self.assertEqual({k: v for k, v in after.items() if k != ro.CLI_INVENTORY}, before)
        self.assertEqual(after[ro.CLI_INVENTORY], first)

    def test_the_default_evidence_directory_is_the_h04_evidence_directory(self):
        self.assertEqual(ro.EVIDENCE_DIR.relative_to(common.REPO_ROOT), Path("docs/specs/125-v3-poc/evidence/h04"))

    def test_the_command_that_is_not_the_listing_never_reaches_the_runner(self):
        raised = []

        def spy(plan, timeout=None):
            raised.append(plan)
            raise AssertionError("the runner was reached from main")
        with mock.patch.object(ro.hi, "run_listing", spy):
            code, _ = to.run_main(["--evidence", str(self.ev)])
        self.assertEqual((code, raised), (0, []))
        self.assertEqual(sorted(p.name for p in self.ev.iterdir()), ["audit.json", "capture-schema.json"])

    def test_an_arm_that_the_audit_never_asked_for_is_a_problem_and_the_exit_is_two(self):
        def only_a(inventory=None):
            inventory("A", quick_launch(self, "A"))
            return fake_actual(self)()  # no callback: nothing more is asked
        code, text = self.run_cmd(actual=only_a, runner=self.runner())
        self.assertEqual(code, 2)
        self.assertIn('problems: ["no listing was requested for arm B"]', text)
        self.assertEqual(sorted(self.receipt()["arms"]), ["A"])
        self.assertEqual([plan["arm"] for plan, _ in self.plans], ["A"])


# ---------------------------------------------------------------------------- the real runner and the real proof, on a stand-in
@NEEDS_SANDBOX
class RealRunner(Rig):
    """The command with the runner and the operating-system proof as they are, a stand-in script in the place of the pinned CLI and
    the quick stand-in audit. Every process that starts is recorded."""

    def setUp(self):
        super().setUp()
        needs_frozen_bytes(self)

    def use(self, *, pin=True, **script):
        """Make a new stand-in the CLI that every launch names and, unless `pin` is False, the pin that the plans are checked against."""
        path, sha = stand_in(self.addCleanup, **script)
        patches = [mock.patch.dict(os.environ, {"V3POC_COPILOT_CLI": str(path)})]
        if pin:
            patches.append(mock.patch.dict(d.PIN_CLI, {"sha256": sha}))
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        return path

    def go(self, launches=None, **kw):
        """Run the command with the spy on every process. The launches are built before the spy starts: the launch wrapper reads the
        per-user temp directory through one `getconf` process, which is not a process of the listing and is pinned by its own tests."""
        seen = []
        launches = launches or {arm: quick_launch(self, arm) for arm in ARMS}
        with ti.RunSpy() as spy:
            code, text = self.run_cmd(actual=fake_actual(self, seen, launches), **kw)
        return code, text, spy, seen

    def test_each_arm_starts_three_proof_probes_and_two_listings_and_nothing_else_in_the_closed_environment(self):
        self.use()
        code, text, spy, seen = self.go()
        self.assertEqual(code, 0, text)
        self.assertEqual(len(spy.calls), 10)
        for call in spy.calls:
            self.assertEqual(set(call["env"]), hi.ENV_KEYS)
        self.assertEqual(sum(1 for c in spy.calls if "/bin/bash" in c["cmd"]), 6)  # three probes per arm
        expected = []
        for s in seen:
            argv, env = s["launch"]["argv"], s["launch"]["env"]
            sandbox = [hi.SANDBOX_EXEC, "-f", str(Path(env["COPILOT_HOME"]).parent / "inventory.sb")]
            expected += [[*sandbox, argv[0], "--plugin-dir", argv[argv.index("--plugin-dir") + 1], "skill", "list", "--json"],
                         [*sandbox, argv[0], "instruction", "list", "--json"]]
        self.assertEqual([c["cmd"] for c in spy.calls if "/bin/bash" not in c["cmd"]], expected)

    def test_no_token_proxy_certificate_prompt_model_or_permission_flag_reaches_any_process(self):
        self.use()
        code, _, spy, seen = self.go()
        self.assertEqual(code, 0)
        blob = json.dumps(spy.calls)
        for s in seen:
            self.assertNotIn(s["launch"]["env"]["COPILOT_GITHUB_TOKEN"], blob)
            self.assertNotIn(hl.request_text()[:40], blob)
        for needle in ("--allow-tool", "--allow-all", "--secret-env-vars", "--model", " -p ", "--prompt", "HTTPS_PROXY", "NODE_EXTRA_CA_CERTS",
                       "GH_TOKEN", "GITHUB_TOKEN"):
            self.assertNotIn(needle, blob, needle)
        self.assertTrue(all(hl.request_text()[:40] in s["launch"]["argv"][s["launch"]["argv"].index("-p") + 1] for s in seen))  # control: the launch holds the request

    def test_the_host_report_of_each_arm_lists_that_arms_own_skills_and_reaches_the_audit(self):
        self.use()
        code, _, _, seen = self.go()
        self.assertEqual((code, [s["arm"] for s in seen]), (0, ["A", "B"]))
        for s in seen:
            report = s["report"]
            self.assertIs(report["complete"], False)
            self.assertEqual(sorted(x["name"] for x in report["surfaces"] if x["role"] == "skill"),
                             sorted(r["name"] for r in skill_rows(s["arm"])), s["arm"])
            self.assertEqual([x["name"] for x in report["surfaces"] if x["role"] == "instruction"], ["AGENTS.md"])
            self.assertEqual(self.receipt()["arms"][s["arm"]]["skills"]["count"], len(skill_rows(s["arm"])))
        self.assertNotEqual(self.receipt()["arms"]["A"]["skills"]["count"], self.receipt()["arms"]["B"]["skills"]["count"])  # control

    def test_a_cli_that_is_not_the_pin_is_refused_for_both_arms_before_any_process_starts(self):
        self.use(pin=False)
        code, text, spy, seen = self.go()
        self.assertEqual((code, spy.calls), (2, []))
        self.assertEqual(text.splitlines()[:2], ["CLI-INVENTORY A: not-run [cli-identity]", "CLI-INVENTORY B: not-run [cli-identity]"])
        self.assertEqual([s["report"] for s in seen], [None, None])
        for arm in ARMS:
            self.assertEqual(self.receipt()["arms"][arm]["proof"], {"structural": False, "os": None})

    def test_without_the_operating_system_proof_the_listing_is_refused_for_both_arms_and_no_process_starts(self):
        self.use()
        with mock.patch.object(hi, "SANDBOX_EXEC", "/nonexistent/sandbox-exec"):
            code, text, spy, seen = self.go()
        self.assertEqual((code, spy.calls), (2, []))
        self.assertEqual(text.splitlines()[:2], ["CLI-INVENTORY A: not-run [network-proof-unavailable]",
                                                 "CLI-INVENTORY B: not-run [network-proof-unavailable]"])
        self.assertEqual([s["report"] for s in seen], [None, None])
        for arm in ARMS:
            self.assertEqual(self.receipt()["arms"][arm]["proof"], {"structural": True, "os": False})

    def test_a_listing_that_fails_for_one_arm_leaves_the_other_arms_listing_and_exits_two(self):
        self.use(fail=("B",))
        code, text, _, seen = self.go()
        self.assertEqual(code, 2)
        self.assertEqual(text.splitlines()[0], f"CLI-INVENTORY A: listed (skills {len(skill_rows('A'))}, instructions 1)")
        self.assertEqual(text.splitlines()[1], "CLI-INVENTORY B: failed [skill-list-exit]")
        self.assertIsNotNone(seen[0]["report"])
        self.assertIsNone(seen[1]["report"])
        self.assertIsNone(self.receipt()["arms"]["B"]["skills"])

    def test_the_run_leaves_the_frozen_snapshots_and_the_pin_as_it_found_them(self):
        before = {arm: common.tree_digest(hl.arm_snapshot(arm), skip_dirs=()) for arm in ARMS}
        self.use()
        code, *_ = self.go()
        self.assertEqual(code, 0)
        self.assertEqual({arm: common.tree_digest(hl.arm_snapshot(arm), skip_dirs=()) for arm in ARMS}, before)

    def test_no_launch_wrapper_function_is_called_by_the_command_or_the_runner_and_the_standard_spies_stay_silent(self):
        self.use()
        launches = {arm: quick_launch(self, arm) for arm in ARMS}
        with ti.LaunchSpies() as launch:
            code, text, spy, _ = self.go(launches)
        self.assertEqual((code, launch.fired), (0, []), text)
        self.assertEqual(len(spy.calls), 10)  # control: the real runner ran under the launch spies


# ---------------------------------------------------------------------------- one run with the real audit of the frozen bytes
@NEEDS_SANDBOX
class Integration(Rig):
    """One run of the command with the real runner, the real proof and the real audit of the frozen bytes on a fresh export, with the
    stand-in as the CLI. It shows what the listing changes in the audit and what it cannot."""

    def setUp(self):
        super().setUp()
        needs_frozen_bytes(self)
        if not pins_present():
            self.skipTest("the H04 pin refs are absent from this repository")

    def test_the_listing_makes_the_host_loading_partial_and_changes_no_property_status(self):
        path, sha = stand_in(self.addCleanup)
        real = ro.ha.audit_actual
        with mock.patch.dict(os.environ, {"V3POC_COPILOT_CLI": str(path)}), mock.patch.dict(d.PIN_CLI, {"sha256": sha}):
            code, text = self.run_cmd(actual=real)
        self.assertEqual(code, 0, text)
        receipt = self.receipt()
        audit = receipt["audit"]
        self.assertEqual(audit["outcome"], "AUDIT: BLOCKED")
        self.assertIn("AUDIT: BLOCKED", text.splitlines())
        for arm in ARMS:
            self.assertEqual(receipt["arms"][arm]["status"], "listed", arm)
            self.assertEqual(audit["arms"][arm]["host_loading"], "partial", arm)
            self.assertEqual(audit["arms"][arm]["properties"]["1"]["status"], "PASS", arm)
            self.assertEqual(audit["arms"][arm]["properties"]["2"]["status"], "UNKNOWN", arm)
        p3 = {arm: audit["arms"][arm]["properties"]["3"] for arm in ARMS}
        self.assertEqual(p3["A"]["status"], "FAIL")
        self.assertTrue({"routes-to-target", "hook-dispatch-unobserved", "host-surface-unlisted"} <= set(p3["A"]["codes"]))
        self.assertEqual(p3["B"]["status"], "UNKNOWN")
        self.assertTrue({"hook-dispatch-unobserved", "host-surface-unlisted"} <= set(p3["B"]["codes"]))
        self.assertIs(receipt["ready_for_live"], False)
        self.assertIs(receipt["calibrated"], False)
        self.assertNotIn("audit.json", [p.name for p in self.ev.iterdir()])


# ---------------------------------------------------------------------------- the command as a process
class Process(unittest.TestCase):
    """The switch must come first and nothing else is accepted. The CLI path is always set to a stand-in, so the real pin refuses it."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="h04-cli-inventory-proc-")
        self.addCleanup(self._tmp.cleanup)
        self.ev = Path(self._tmp.name).resolve() / "evidence"

    def run_cli(self, *args, cli=None):
        env = {k: v for k, v in os.environ.items() if k not in ("GH_TOKEN", "GITHUB_TOKEN", "COPILOT_GITHUB_TOKEN", "V3POC_COPILOT_CLI")}
        env["V3POC_COPILOT_CLI"] = str(cli or "/nonexistent/copilot")
        return subprocess.run([sys.executable, str(HERE / "run_h04_offline.py"), *args], capture_output=True, text=True, timeout=300, env=env,
                              cwd=Path(self._tmp.name))

    def written(self):
        return sorted(p.name for p in self.ev.iterdir()) if self.ev.exists() else []

    def test_the_switch_after_another_option_is_an_error_and_nothing_is_written(self):
        done = self.run_cli("--evidence", str(self.ev), "--cli-inventory")
        self.assertEqual(done.returncode, 2)
        self.assertIn("unrecognized arguments", done.stderr)
        self.assertEqual((done.stdout, self.written()), ("", []))

    def test_no_other_option_is_accepted_after_the_switch_and_nothing_is_written(self):
        for extra in (["--live"], ["--kind", "smoke"], ["--prompt", "x"], ["--token", "x"], ["--approval", "x"], ["--model", "x"],
                      ["--allow-tool", "x"], ["--network"]):
            with self.subTest(extra=extra):
                done = self.run_cli("--cli-inventory", "--evidence", str(self.ev), *extra)
                self.assertEqual(done.returncode, 2)
                self.assertIn("unrecognized arguments", done.stderr)
                self.assertEqual((done.stdout, self.written()), ("", []))

    def test_a_cli_that_is_not_the_pin_gives_a_refused_listing_for_both_arms_a_receipt_and_exit_two(self):
        if not pins_present():
            self.skipTest("the H04 pin refs are absent from this repository")
        needs_frozen_bytes(self)
        cli, _ = stand_in(self.addCleanup)
        done = self.run_cli("--cli-inventory", "--evidence", str(self.ev), cli=cli)
        self.assertEqual(done.returncode, 2, done.stdout[-400:])
        lines = done.stdout.splitlines()
        self.assertEqual(lines[:2], ["CLI-INVENTORY A: not-run [cli-identity]", "CLI-INVENTORY B: not-run [cli-identity]"])
        for line in LABELS:
            self.assertIn(line, lines)
        self.assertEqual(self.written(), [ro.CLI_INVENTORY])
        receipt = json.loads((self.ev / ro.CLI_INVENTORY).read_text())
        for arm in ARMS:
            self.assertEqual((receipt["arms"][arm]["status"], receipt["arms"][arm]["blockers"]), ("not-run", ["cli-identity"]))
        self.assertEqual((done.stderr, receipt["calibrated"], receipt["ready_for_live"]), ("", False, False))


# ---------------------------------------------------------------------------- what the source may contain
class Shape(unittest.TestCase):
    SOURCE = (HERE / "run_h04_offline.py").read_text()
    TREE = ast.parse(SOURCE)

    def function(self, name):
        return next(n for n in ast.walk(self.TREE) if isinstance(n, ast.FunctionDef) and n.name == name)

    @staticmethod
    def names(node):
        return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}

    @staticmethod
    def strings(node):
        return {n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str)}

    def test_the_module_imports_only_the_standard_modules_the_driver_for_its_pin_and_the_offline_helpers(self):
        modules = set()
        for node in ast.walk(self.TREE):
            if isinstance(node, ast.Import):
                modules |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                modules.add((node.module or "").split(".")[0])
        self.assertEqual(modules, {"__future__", "argparse", "json", "re", "sys", "tempfile", "pathlib", "c3_driver", "h04_audit",
                                   "h04_inventory", "h04_seam", "h04_validate"})

    def test_the_only_thing_that_is_read_from_the_driver_is_the_cli_pin(self):
        used = {n.attr for n in ast.walk(self.TREE) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "d"}
        self.assertEqual(used, {"PIN_CLI"})

    def test_each_command_parses_the_evidence_option_and_no_other(self):
        for name in ("main", "cli_inventory"):
            adds = [c for c in ast.walk(self.function(name)) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                    and c.func.attr == "add_argument"]
            self.assertEqual([[a.value for a in c.args] for c in adds], [["--evidence"]], name)

    def test_the_entry_guard_is_exactly_the_dispatch_on_the_switch_in_first_position(self):
        guard = next(n for n in self.TREE.body if isinstance(n, ast.If) and isinstance(n.test, ast.Compare)
                     and isinstance(n.test.left, ast.Name) and n.test.left.id == "__name__")
        want = ast.parse('sys.exit(cli_inventory(sys.argv[2:]) if sys.argv[1:2] == ["--cli-inventory"] else main())').body
        self.assertEqual([ast.dump(n) for n in guard.body], [ast.dump(n) for n in want])
        self.assertIsNone(next(iter(guard.orelse), None))

    def test_the_offline_report_never_reaches_the_listing_and_the_listing_reaches_only_the_part_of_the_report_that_reads_one_summary(self):
        listing_only = {"hi", "cli_inventory", "plan_from_launch", "LISTING_TIMEOUT", "CLI_INVENTORY", "INVENTORY_SCHEMA", "INVENTORY_LABEL", "d"}
        dry_run_and_gate = {"hs", "_stand_in", "dispatch_live", "capture_dry_run"}
        self.assertEqual(self.names(self.function("main")) & listing_only, set())
        for shared in ("_report", "_emit"):  # the two helpers both commands call read one sanitized file and print; they start nothing
            self.assertEqual(self.names(self.function(shared)) & (listing_only | dry_run_and_gate), set(), shared)
            self.assertTrue({shared} <= self.names(self.function("main")) and {shared} <= self.names(self.function("cli_inventory")), shared)
        not_for_the_listing = {"main", "assess", "read_summary", "SUMMARY", "AUDIT", "CAPTURE"} | dry_run_and_gate
        self.assertEqual(self.names(self.function("cli_inventory")) & not_for_the_listing, set())

    def test_the_plan_takes_paths_and_names_from_the_launch_and_never_its_credential_proxy_prompt_or_permission_values(self):
        for name in ("plan_from_launch", "cli_inventory"):
            used = self.strings(self.function(name))
            for forbidden in ("COPILOT_GITHUB_TOKEN", "HTTPS_PROXY", "HTTP_PROXY", "NODE_EXTRA_CA_CERTS", "-p", "--allow-tool", "--model",
                              "context", "HELPER_PORT"):
                self.assertNotIn(forbidden, used, (name, forbidden))
        self.assertTrue({"-C", "--plugin-dir", "COPILOT_HOME"} <= self.strings(self.function("plan_from_launch")))  # control

    def test_the_command_creates_no_file_but_the_receipt_and_keeps_no_raw_output(self):
        writes = [n for n in ast.walk(self.function("cli_inventory")) if isinstance(n, ast.Attribute) and n.attr in ("write_text", "write_bytes", "open")]
        self.assertEqual(len(writes), 1)
        self.assertNotIn("stdout", self.strings(self.function("cli_inventory")))


if __name__ == "__main__":
    unittest.main()
