"""Spec 132-04: the CI gate runs the checker from the PR base, not from the PR head."""
import re
import sys
import unittest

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
