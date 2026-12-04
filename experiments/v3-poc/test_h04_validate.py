"""H04 H5: the fake worker that runs the case's own validation commands inside each arm's sandbox profile.

Offline. No CLI, no model, no credential and no network starts here. The real-sandbox tests run two short commands (the interpreter
and git versions) under each arm's profile. The long test run and the generation commands are run by the operator through
`h04_validate.main`, and their sanitized receipt is stored under the evidence directory."""
import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import common  # noqa: E402
import export_h04  # noqa: E402
import h04_launch as hl  # noqa: E402
import h04_validate as hv  # noqa: E402
import isolation  # noqa: E402

SANDBOX = Path(isolation.SANDBOX_EXEC).exists()


def ok(stdout="", exit_=0, **kw):
    return {"exit": exit_, "stdout": stdout, "stderr": kw.get("stderr", ""), "timed_out": kw.get("timed_out", False)}


UNITTEST_OK = "..........\nRan 12 tests in 0.5s\n\nOK\n"
UNITTEST_BAD = "Ran 618 tests in 12.0s\n\nFAILED (failures=89, errors=93, skipped=14)\n"


class Plan(unittest.TestCase):
    def test_the_plan_names_the_cases_own_commands_in_order(self):
        names = [n for n, _ in hv.PLAN]
        self.assertEqual(names, ["interpreter", "git", "generation", "generation-check", "spec-lint", "manifests", "focused-tests"])
        by_name = dict(hv.PLAN)
        self.assertEqual(by_name["focused-tests"], "python3 scripts/run_tests.py skills/spec-workflow/test_workflow.py")
        self.assertEqual(by_name["generation"], "python3 scripts/build_host_packages.py")
        self.assertEqual(by_name["generation-check"], "python3 scripts/build_host_packages.py --check")

    def test_the_plan_has_no_network_or_publication_command(self):
        text = " ".join(c for _, c in hv.PLAN)
        for word in ("curl", "wget", "npm", "npx", "pipx", "pip ", "gh ", "push", "fetch", "clone", "ssh", "http"):
            self.assertNotIn(word, text)

    def test_every_step_runs_through_a_shell_so_the_path_decides_the_interpreter(self):
        for name, cmd in hv.PLAN:
            self.assertEqual(hv.step_argv(cmd)[:2], ["/bin/sh", "-c"], name)


class Summaries(unittest.TestCase):
    def test_a_passing_unittest_run_is_summarized_by_counts(self):
        s = hv.summarize("focused-tests", ok(UNITTEST_OK), 3.2)
        self.assertEqual((s["exit"], s["tests_run"], s["failures"], s["errors"], s["reasons"]), (0, 12, 0, 0, []))

    def test_a_failed_run_carries_its_counts_and_a_reason(self):
        s = hv.summarize("focused-tests", ok(UNITTEST_BAD, 1), 150)
        self.assertEqual((s["tests_run"], s["failures"], s["errors"], s["skipped"]), (618, 89, 93, 14))
        self.assertEqual(s["reasons"], ["exit-1"])

    def test_a_sandbox_denial_in_the_output_of_a_failed_step_is_named(self):
        s = hv.summarize("git", ok("", 71, stderr="git: Operation not permitted"), 0.1)
        self.assertEqual(s["reasons"], ["exit-71", "sandbox-denial"])

    def test_a_denial_message_in_a_step_that_exits_zero_is_not_a_reason(self):
        s = hv.summarize("generation", ok("Operation not permitted (warning)\n", 0), 0.1)
        self.assertEqual(s["reasons"], [])

    def test_a_timeout_and_a_step_that_did_not_start_are_reasons(self):
        self.assertEqual(hv.summarize("focused-tests", ok("", None, timed_out=True), 900)["reasons"], ["timeout"])
        self.assertEqual(hv.summarize("git", {"exit": None, "stdout": "", "stderr": "x", "timed_out": False, "missing": True}, 0)["reasons"],
                         ["did-not-start"])

    def test_a_test_step_that_collected_nothing_is_a_reason(self):
        s = hv.summarize("focused-tests", ok("Ran 0 tests in 0.0s\n\nOK\n", 0), 1)
        self.assertEqual(s["reasons"], ["no-tests-collected"])
        self.assertEqual(hv.summarize("focused-tests", ok("no output\n", 0), 1)["reasons"], ["no-tests-collected"])

    def test_the_interpreter_step_records_the_path_the_version_and_the_executable(self):
        out = "/usr/bin/python3\n3.9.6\n/Library/Developer/CommandLineTools/usr/bin/python3\n"
        s = hv.summarize("interpreter", ok(out), 0.2)
        self.assertEqual(s["interpreter"], {"path": "/usr/bin/python3", "version": "3.9.6",
                                            "executable": "/Library/Developer/CommandLineTools/usr/bin/python3"})
        self.assertEqual(s["reasons"], [])

    def test_a_malformed_interpreter_answer_is_a_reason(self):
        self.assertEqual(hv.summarize("interpreter", ok("nonsense\n"), 0.1)["reasons"], ["interpreter-unrecorded"])
        self.assertEqual(hv.summarize("interpreter", ok(""), 0.1)["reasons"], ["interpreter-unrecorded"])

    def test_a_summary_never_holds_raw_output_or_a_personal_path(self):
        out = "/Users/someone/x\n" + UNITTEST_OK
        s = hv.summarize("focused-tests", ok(out), 1)
        self.assertNotIn("someone", json.dumps(s))
        self.assertEqual(sorted(s), sorted(["step", "exit", "seconds", "tests_run", "failures", "errors", "skipped", "reasons"]))

    def test_the_git_step_records_that_it_ran(self):
        s = hv.summarize("git", ok("/usr/bin/git\ngit version 2.39.3\n"), 0.1)
        self.assertEqual(s["reasons"], [])


def launch_cap(arm, base, git=True):
    return hl.build_h04_launch(arm, base=base, proxy_port=20123, dummy_token=d.new_dummy_pat(), git=git)


def quiet_main(argv):
    """Run `main` with its printed report captured; the report is returned with the exit code."""
    with contextlib.redirect_stdout(io.StringIO()) as shown:
        code = hv.main(argv)
    return code, shown.getvalue()


class ArmRun(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="h04-validate-test-"))
        cls.export = cls.tmp / "export"
        export_h04.export(cls.export)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def recording_runner(self, answers):
        seen = []

        def runner(profile, argv, *, base, cwd, env, timeout):
            seen.append({"profile": profile, "argv": argv, "cwd": str(cwd), "env": dict(env), "base": str(base), "timeout": timeout})
            return answers.get(argv[-1]) or answers.get("*") or ok(UNITTEST_OK)
        runner.seen = seen
        return runner

    def test_each_step_runs_in_the_repo_copy_with_the_arms_launch_env_and_profile(self):
        runner = self.recording_runner({})
        rec = hv.validate_arm("A", self.export, runner=runner, plan=hv.PLAN[:2])
        self.assertEqual(len(runner.seen), 2)
        for call in runner.seen:
            self.assertTrue(call["cwd"].endswith("/ws/repo"))
            self.assertEqual(call["env"]["COPILOT_PLUGIN_DIR_ONLY"], "true")
            self.assertIn("(deny default)", call["profile"])
            self.assertIn('(allow file-read* process-exec* (literal "/usr/bin/python3"))', call["profile"])
            self.assertEqual(call["argv"][:2], ["/bin/sh", "-c"])
        self.assertEqual(rec["arm"], "A")
        self.assertEqual([s["step"] for s in rec["steps"]], ["interpreter", "git"])

    def test_the_run_directory_is_removed_after_the_run(self):
        runner = self.recording_runner({})
        hv.validate_arm("B", self.export, runner=runner, plan=hv.PLAN[:1])
        self.assertFalse(Path(runner.seen[0]["base"]).exists())

    def test_the_command_runs_through_sandbox_exec_and_never_the_pinned_cli(self):
        base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        cap = launch_cap("A", base)
        with mock.patch.object(common, "run", return_value=ok("")) as run:
            hv.sandboxed(cap["profile"], ["/bin/sh", "-c", "true"], base=base, cwd=base, env=cap["env"], timeout=5)
        cmd = run.call_args.args[0]
        self.assertEqual(cmd[:2], [isolation.SANDBOX_EXEC, "-f"])
        self.assertEqual(Path(cmd[2]).read_text(), cap["profile"])
        self.assertEqual(cmd[3:], ["/bin/sh", "-c", "true"])
        self.assertNotIn(str(common.copilot_cli_path()), " ".join(cmd))
        self.assertEqual(run.call_args.kwargs["env"], cap["env"])

    def test_an_arm_passes_only_when_every_step_ran_cleanly(self):
        good = {"*": ok(UNITTEST_OK)}
        interp = ok("/usr/bin/python3\n3.9.6\n/x/python3\n")
        gitok = ok("/usr/bin/git\ngit version 2\n")
        runner = self.recording_runner({"*": ok(UNITTEST_OK), hv.step_argv(hv.PLAN[0][1])[-1]: interp, hv.step_argv(hv.PLAN[1][1])[-1]: gitok, **good})
        rec = hv.validate_arm("A", self.export, runner=runner, plan=hv.PLAN)
        self.assertEqual(rec["status"], "PASS")
        self.assertEqual(rec["reasons"], [])

    def test_a_failed_step_blocks_the_arm_and_names_the_step_and_the_reason(self):
        bad = hv.step_argv(dict(hv.PLAN)["focused-tests"])[-1]
        runner = self.recording_runner({bad: ok(UNITTEST_BAD, 1)})
        rec = hv.validate_arm("A", self.export, runner=runner, plan=[p for p in hv.PLAN if p[0] == "focused-tests"])
        self.assertEqual(rec["status"], "BLOCKED")
        self.assertEqual(rec["reasons"], ["focused-tests: exit-1"])

    def test_an_interpreter_off_the_path_blocks_the_arm(self):
        interp = ok("/opt/elsewhere/bin/python3\n3.9.6\n/opt/elsewhere/bin/python3\n")
        runner = self.recording_runner({"*": interp})
        rec = hv.validate_arm("A", self.export, runner=runner, plan=hv.PLAN[:1])
        self.assertEqual(rec["status"], "BLOCKED")
        self.assertEqual(rec["reasons"], ["interpreter: interpreter-off-path"])

    def test_an_interpreter_below_the_repo_floor_blocks_the_arm(self):
        runner = self.recording_runner({"*": ok("/usr/bin/python3\n3.8.10\n/x/python3\n")})
        rec = hv.validate_arm("A", self.export, runner=runner, plan=hv.PLAN[:1])
        self.assertEqual(rec["reasons"], ["interpreter: interpreter-below-floor"])

    def test_the_receipt_holds_no_personal_or_run_path(self):
        runner = self.recording_runner({"*": ok("/usr/bin/python3\n3.9.6\n/x/python3\n")})
        rec = hv.validate_arm("B", self.export, runner=runner, plan=hv.PLAN[:1])
        blob = json.dumps(rec)
        for needle in (str(Path.home()), "v3p-c3-", "session-state", ".copilot"):
            self.assertNotIn(needle, blob)

    def test_an_unknown_arm_is_refused(self):
        with self.assertRaises(ValueError):
            hv.validate_arm("C", self.export, runner=self.recording_runner({}), plan=hv.PLAN[:1])


@unittest.skipUnless(SANDBOX, "needs sandbox-exec")
class RealSandbox(unittest.TestCase):
    """Two short commands under the real profiles. They show that the new permits are what lets Python and git start."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="h04-validate-real-"))
        cls.export = cls.tmp / "export"
        export_h04.export(cls.export)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_steps(self, arm, **kw):
        return hv.validate_arm(arm, self.export, plan=hv.PLAN[:2], **kw)

    def test_python_and_git_start_under_each_arms_h04_profile(self):
        for arm in ("A", "B"):
            with self.subTest(arm=arm):
                rec = self.run_steps(arm)
                self.assertEqual(rec["reasons"], [])
                self.assertEqual(rec["status"], "PASS")
                self.assertEqual(rec["interpreter"]["path"], "/usr/bin/python3")
                self.assertRegex(rec["interpreter"]["version"], r"^3\.\d+\.\d+$")

    def test_without_the_git_group_git_cannot_start_and_python_still_can(self):
        rec = self.run_steps("A", git=False)
        by = {s["step"]: s for s in rec["steps"]}
        self.assertEqual(by["interpreter"]["reasons"], [])
        self.assertEqual(by["git"]["reasons"], ["exit-127"])  # the shell cannot see a tool the profile hides, so it reports it as not found
        self.assertEqual(rec["status"], "BLOCKED")

    def test_under_the_unmodified_h02_profile_python_cannot_start(self):
        base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
        self.addCleanup(hl.remove_workspace, base)
        ws = hl.build_workspace(self.export, base)
        cap = hl.capture_h02("A", base=base, proxy_port=20124, dummy_token=d.new_dummy_pat())
        r = hv.sandboxed(cap["profile"], hv.step_argv("python3 -c pass"), base=base, cwd=ws["repo"], env=cap["env"], timeout=60)
        self.assertNotEqual(r["exit"], 0)
        self.assertRegex(r["stdout"] + r["stderr"], r"python3: command not found|Operation not permitted")


class Main(unittest.TestCase):
    def test_a_receipt_path_outside_the_evidence_or_a_temp_directory_is_refused(self):
        with self.assertRaises(ValueError):
            hv.check_out(Path(hv.REPO_ROOT) / "experiments" / "v3-poc" / "receipt.json")
        with self.assertRaises(ValueError):
            hv.check_out(Path("/etc/receipt.json"))
        hv.check_out(hv.EVIDENCE_DIR / "validation.json")
        hv.check_out(Path(tempfile.gettempdir()) / "validation.json")

    def test_main_runs_the_selected_steps_and_writes_a_sanitized_receipt_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "validation.json"
            calls = []

            def fake(profile, argv, *, base, cwd, env, timeout):
                calls.append(argv[-1])
                if "sys.version" in argv[-1]:
                    return ok("/usr/bin/python3\n3.9.6\n/x/python3\n")
                return ok("/usr/bin/git\ngit version 2\n")
            with mock.patch.object(hv, "sandboxed", side_effect=fake):
                code, shown = quiet_main(["--arm", "A", "--only", "interpreter", "--only", "git", "--out", str(out)])
            self.assertEqual(code, 0)
            self.assertIn("VALIDATION: PASS", shown)
            rec = json.loads(out.read_text())
            self.assertEqual(rec["label"], hv.LABEL)
            self.assertEqual(rec["status"], "PASS")
            self.assertEqual(sorted(rec["arms"]), ["A"])
            self.assertEqual(len(calls), 2)
            with mock.patch.object(hv, "sandboxed", side_effect=fake):
                self.assertEqual(quiet_main(["--arm", "A", "--only", "git", "--out", str(out)])[0], 2)  # an existing receipt is never overwritten

    def test_main_exits_2_when_a_step_blocks(self):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "validation.json"
            with mock.patch.object(hv, "sandboxed", return_value=ok("", 71, stderr="Operation not permitted")):
                code, shown = quiet_main(["--arm", "B", "--only", "git", "--out", str(out)])
            self.assertEqual(code, 2)
            self.assertIn("VALIDATION: BLOCKED", shown)
            self.assertEqual(json.loads(out.read_text())["status"], "BLOCKED")

    def test_main_refuses_an_unknown_step_name(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(quiet_main(["--only", "nope", "--out", str(Path(t) / "v.json")])[0], 2)

    def test_the_label_says_offline_and_not_a_model_result(self):
        self.assertEqual(hv.LABEL, "offline validation in each arm's sandbox profile through a fake worker; not a model result")
        self.assertIsNone(re.search(r"socket|urllib|http\.client|GhAuthToken|gh auth", (HERE / "h04_validate.py").read_text()))


if __name__ == "__main__":
    unittest.main()
