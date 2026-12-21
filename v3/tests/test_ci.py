"""Spec 132-04: the CI gate runs the checker from the PR base, not from the PR head."""
import re
import sys
import tempfile
import unittest
from pathlib import Path

from support import JIG, V3, Repo, run

WORKFLOW = (V3 / "ci" / "jig-check.yml").read_text()
STEPS = "\n".join(ln for ln in WORKFLOW.splitlines() if not ln.lstrip().startswith("#"))


class Workflow(unittest.TestCase):
    def test_base_checkout_and_head_checkout(self):
        self.assertIn("ref: ${{ github.event.pull_request.base.sha }}", STEPS)
        self.assertIn("ref: ${{ github.event.pull_request.head.sha }}", STEPS)

    def test_every_jig_command_runs_from_the_base_copy(self):
        cmds = re.findall(r"python3 (\S+) ", STEPS)
        self.assertGreaterEqual(len(cmds), 2)  # check --pr and lint
        for c in cmds:
            self.assertTrue(c.strip('"').startswith(".jig-base/"), c)
        self.assertNotIn("run: python3 v3/", STEPS)

    def test_required_check_name_matches_the_documented_one(self):
        self.assertIn("    name: jig-check\n", STEPS)

    def test_lint_runs_before_the_check_that_executes_pr_code(self):
        self.assertLess(STEPS.index("jig lint"), STEPS.index("jig check --pr"))

    def test_never_pull_request_target(self):
        self.assertIn("pull_request:", STEPS)
        self.assertNotIn("pull_request_target", STEPS)

    def test_codeowners_template_covers_the_gate_files(self):
        owners = (V3 / "ci" / "CODEOWNERS.example").read_text()
        for path in ("/.github/workflows/ ", "/v3/plugin/"):
            self.assertIn(path, owners)


class V3TestsJob(unittest.TestCase):
    """Spec 153-01: the job that runs these tests. Its own shell line is run here on small test folders."""

    def run_job(self, **files):
        text = (V3.parent / ".github" / "workflows" / "v3-tests.yml").read_text()
        line = re.search(r"^ +run: (.*unittest.*)$", text, re.M)[1]
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "v3/tests").mkdir(parents=True)
            for name, ok in files.items():
                Path(tmp, "v3/tests", f"{name}.py").write_text(
                    f"import unittest\nclass T(unittest.TestCase):\n    def test(self):\n        self.assertTrue({ok})\n")
            return run(["bash", "-e", "-c", line], tmp).returncode

    def test_it_fails_when_any_file_fails_or_none_is_found(self):  # AC 1, 2
        self.assertEqual(self.run_job(test_a=True, test_b=True), 0)
        for files in ({"test_a": False, "test_b": True}, {"test_a": True, "test_b": False}, {}):
            with self.subTest(files=files):
                self.assertNotEqual(self.run_job(**files), 0)


    def test_its_trigger_and_python_versions(self):  # spec 154-02 AC 4
        text = (V3.parent / ".github" / "workflows" / "v3-tests.yml").read_text()
        self.assertRegex(text, r"(?m)^on:\n  pull_request:$")
        self.assertEqual(re.findall(r'^ +- python-version: "([\d.]+)"', text, re.M), ["3.9", "3.12"])


class OwnGitConfig(Repo):
    def test_no_git_variable_of_the_developer_is_read(self):  # spec 154-02 AC 3
        with tempfile.TemporaryDirectory() as tmp:
            run(["git", "init", "-q", tmp], "/")
            before = Path(tmp, ".git/config").read_text()
            r = run([sys.executable, "-m", "unittest", "test_ci.OwnGitConfig.test_the_developers_git_config_is_not_read"], V3 / "tests",
                    env={"GIT_DIR": f"{tmp}/.git", "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "x.y", "GIT_CONFIG_VALUE_0": "1"})
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(Path(tmp, ".git/config").read_text(), before)

    def test_the_developers_git_config_is_not_read(self):  # AC 3
        r = run(["git", "config", "--list", "--show-scope"], self.dir)
        self.assertEqual({ln.split()[0] for ln in r.stdout.splitlines()}, {"local"}, r.stderr)

    def test_the_developers_default_ignore_file_is_not_read(self):  # AC 3: git finds it with no configuration at all
        with tempfile.TemporaryDirectory() as home:
            Path(home, ".config/git").mkdir(parents=True)
            Path(home, ".config/git/ignore").write_text("*.py\n")
            r = run(["git", "check-ignore", "-v", "new.py"], self.dir, env={"HOME": home})
        self.assertEqual((r.returncode, r.stdout), (1, ""), r.stderr)


class BaseCheckerJudgesTamperedHead(Repo):
    def test_head_edited_checker_cannot_pass_itself(self):
        # The PR head vendors a "checker" that always passes; the base copy still blocks.
        self.commit_fix()  # code change with no trailers
        self.write("v3/plugin/bin/jig", "#!/usr/bin/env python3\nraise SystemExit(0)\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: tamper")
        head_copy = run([sys.executable, str(self.dir) + "/v3/plugin/bin/jig", "check", "--pr"], self.dir)
        self.assertEqual(head_copy.returncode, 0)
        base_copy = run([sys.executable, str(JIG), "check", "--pr", "--strict"], self.dir, env={"JIG_BASE": self.root})
        self.assertEqual(base_copy.returncode, 1, base_copy.stderr)
        self.assertIn("NO_SUBJECT", base_copy.stderr)


if __name__ == "__main__":
    unittest.main()
