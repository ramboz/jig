"""Spec 140-01: the shared CI action, and the workflow a project copies to use it."""
import re
import shutil
import subprocess
import tempfile
import textwrap
import unittest
from pathlib import Path

from support import V3, VACUOUS, Repo, clean_env

ACTION = (V3 / "ci" / "check" / "action.yml").read_text()
WORKFLOW = (V3 / "ci" / "jig-check-action.yml").read_text()
SHIPPED = "uses: ramboz/jig/v3/ci/check@v3-beta"
FAKE_JIG = "print('jig check: ok')\nraise SystemExit(0)\n"


def code(text):
    return re.sub(r"(?m)^\s*#.*\n|\s+#.*$", "", text)


def script(action):
    """The action's one `run: |` block, as GitHub hands it to bash."""
    runs = re.findall(r"(?m)^( +)run: \|\n((?:\1 +.*\n|\n)+)", action)
    assert len(runs) == 1 and len(re.findall(r"\brun:", code(action))) == 1, "one run block"
    return textwrap.dedent(runs[0][1])


def step_env(action, given):
    """The step's `env:`, with each `${{ inputs.x }}` filled in from `given` or the input's default."""
    defaults = dict(re.findall(r'(?m)^  (\w+):\n(?:    .*\n)*?    default: "(\w*)"$', action))
    unknown = set(given) - set(defaults)
    assert not unknown, unknown
    values = {**defaults, **given}
    env = dict(re.findall(r'(?m)^ {8}([A-Z_]+): "?(.*?)"?$', code(action)))
    return {k: re.sub(r"\$\{\{ inputs\.(\w+) \}\}", lambda m: values[m[1]], v) for k, v in env.items()}


def problems(workflow, action):
    """What must never be true of the two files (AC 1, 3, 5, 8)."""
    w, a = code(workflow), code(action)
    bad = [f"{word} in the {name}" for word in ("pull_request_target", "continue-on-error")
           for name, text in (("workflow", w), ("action", a)) if word in text]
    refs = re.findall(r"uses: ramboz/jig\S*?@(\S*)", w)
    if len(refs) != 1 or not re.fullmatch(r"v3-beta|[0-9a-f]{40}", refs[0]):
        bad.append(f"ref {refs}")
    calls = re.findall(r'"\$jig" (\w+)', a)
    if calls != ["lint", "check"]:
        bad.append(f"order {calls}")
    if re.findall(r"shell: *(.*)", a) != ["bash"]:  # GitHub adds -eo pipefail to `bash` alone; `Runs` relies on it
        bad.append("shell")
    if re.search(r"(?m)^[ -]*if:", w + a):  # GitHub counts a skipped job as passed
        bad.append("a condition")
    if "GITHUB_WORKSPACE" in a or "github.workspace" in a:
        bad.append("reads the workspace path")
    return bad


class Files(unittest.TestCase):
    def test_the_shipped_files_have_no_problem(self):
        self.assertEqual(problems(WORKFLOW, ACTION), [])

    def test_a_commit_sha_is_fine_too(self):  # AC 6
        self.assertEqual(problems(WORKFLOW.replace("@v3-beta", "@" + "0a" * 20), ACTION), [])

    def test_each_unsafe_edit_is_a_problem(self):  # AC 8
        for ref in ("v3-poc", "main", "v3.0.0-beta.16", "0a" * 19 + "0", "0a" * 20 + "0", "0A" * 20, ""):
            with self.subTest(ref=ref):
                self.assertTrue(problems(WORKFLOW.replace("@v3-beta", "@" + ref), ACTION))
        self.assertTrue(problems(WORKFLOW.replace("  pull_request:", "  pull_request_target:"), ACTION))
        self.assertTrue(problems(WORKFLOW, ACTION + "      continue-on-error: true\n"))
        for shell in ("sh", "bash {0}"):
            self.assertTrue(problems(WORKFLOW, ACTION.replace("shell: bash", f"shell: {shell}")))
        self.assertTrue(problems(WORKFLOW.replace("    name: jig-check\n", "    name: jig-check\n    if: false\n"), ACTION))
        self.assertTrue(problems(WORKFLOW, ACTION.replace("- shell: bash", "- if: ${{ inputs.strict }}\n      shell: bash")))
        swapped = ACTION.replace('"$jig" lint', '"$jig" X').replace('"$jig" check', '"$jig" lint').replace('"$jig" X', '"$jig" check')
        self.assertNotEqual(swapped, ACTION)
        self.assertTrue(problems(WORKFLOW, swapped))

    def test_the_workflow(self):  # AC 5
        w = code(WORKFLOW)
        self.assertRegex(w, r"(?m)^on:\n  pull_request:\npermissions:\n  contents: read\njobs:$")
        self.assertEqual(w.count("permissions:"), 1)
        self.assertIn("    name: jig-check\n", w)
        self.assertIn("fetch-depth: 0", w)
        self.assertIn("ref: ${{ github.event.pull_request.head.sha }}", w)
        self.assertLess(w.index("actions/checkout"), w.index("ramboz/jig/"))
        self.assertLess(WORKFLOW.index("test dependencies"), WORKFLOW.index(SHIPPED))
        self.assertEqual(re.findall(r"v3-beta|v?3\.\d+\.\d+\S*", w), ["v3-beta"])

    def test_the_comment_beside_the_ref_says_when_to_pin(self):  # AC 6
        lines = WORKFLOW.splitlines()
        at = next(i for i, ln in enumerate(lines) if SHIPPED in ln)
        comment = " ".join(ln.strip(" #") for ln in lines[at - 5:at])
        for words in ("40-character commit sha", "do not control ramboz/jig", "hold back a release"):
            self.assertIn(words, comment)


class Runs(Repo):
    """The action's own shell lines, on what CI sees of a PR."""

    def ci(self, action_path=V3 / "ci" / "check", **inputs):
        env = {**step_env(ACTION, inputs), "GITHUB_ACTION_PATH": str(action_path), "GITHUB_BASE_REF": "main"}
        with tempfile.TemporaryDirectory() as tmp:
            sh = Path(tmp, "step.sh")
            sh.write_text(script(ACTION))
            r = subprocess.run(["bash", "--noprofile", "--norc", "-eo", "pipefail", str(sh)], cwd=self.fresh_clone(),
                               env=clean_env(env), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return r.returncode, r.stdout

    def bad_spec(self):
        self.write("docs/specs/001-a/spec.md", "---\nstatus: READY_FOR_REVIEW\n---\n")

    def test_a_proven_fix_passes_and_the_version_is_logged_first(self):  # AC 4, 7
        self.good_fix()
        rc, out = self.ci(strict="true")
        self.assertEqual(rc, 0, out)
        manifest = (V3 / "plugin" / ".claude-plugin" / "plugin.json").read_text()
        self.assertEqual(out.splitlines()[0], "jig " + re.search(r'"version": "(.*?)"', manifest)[1])
        self.assertIn("jig check: ok", out)

    def test_an_unproven_fix_fails_only_with_strict(self):  # AC 2, 7
        self.commit_fix()
        rc, out = self.ci(strict="true")
        self.assertEqual(rc, 1, out)
        self.assertIn("NO_SUBJECT", out)
        rc, out = self.ci()
        self.assertEqual(rc, 0, out)
        self.assertIn("NO_SUBJECT", out)

    def test_a_false_claim_fails_without_strict(self):  # AC 3
        self.good_fix(teeth=VACUOUS)
        rc, out = self.ci()
        self.assertEqual(rc, 1, out)
        self.assertIn("TEETH_VACUOUS", out)

    def test_a_failing_lint_fails_before_the_check_unless_lint_is_off(self):  # AC 2, 3
        self.bad_spec()
        self.good_fix()
        rc, out = self.ci()
        self.assertEqual(rc, 1, out)
        self.assertIn("LINT_STATUS", out)
        self.assertNotIn("jig check", out)
        rc, out = self.ci(lint="false")
        self.assertEqual(rc, 0, out)
        self.assertNotIn("LINT_STATUS", out)
        self.assertIn("jig check: ok", out)

    def test_any_other_input_value_fails(self):  # AC 2
        self.good_fix()
        for name in ("strict", "lint"):
            for value in ("yes", "True", "", "1", "true "):
                with self.subTest(name=name, value=value):
                    rc, out = self.ci(**{name: value})
                    self.assertEqual(rc, 1, out)
                    self.assertIn(f"`{name}` must be true or false", out)
                    self.assertNotIn("jig check", out)

    def test_an_action_without_its_plugin_fails(self):  # AC 3
        self.good_fix()
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(V3 / "ci", Path(tmp, "v3", "ci"))
            rc, out = self.ci(action_path=Path(tmp, "v3", "ci", "check"))
        self.assertEqual(rc, 1, out)
        self.assertIn("no jig plugin", out)

    def test_a_pr_cannot_bring_its_own_jig(self):  # AC 1, 7
        for rel in ("v3/plugin/bin/jig", "plugin/bin/jig", "bin/jig", "json.py", "re.py", "jig/__init__.py", "jig/cli.py"):
            self.write(rel, FAKE_JIG)
        self.commit_fix()
        rc, out = self.ci(strict="true")
        self.assertEqual(rc, 1, out)
        self.assertIn("NO_SUBJECT", out)
        self.assertNotIn("jig check: ok", out)

    def test_the_adoption_pr_itself_passes(self):  # spec 140: no base copy, so no owner override for that
        self.write(".github/workflows/jig-check.yml", WORKFLOW)
        self.g("add", "-A")
        self.g("commit", "-qm", "ci: adopt jig\n\nJig-Trivial: sets jig up, asked for by the owner")
        rc, out = self.ci(strict="true")
        self.assertEqual(rc, 0, out)


class Adopt(unittest.TestCase):
    def test_the_skill_offers_both_jobs(self):  # AC 10
        text = " ".join((V3 / "plugin" / "skills" / "adopt" / "SKILL.md").read_text().split())
        for words in ("ci/jig-check-action.yml", "ci/jig-check.yml", "(recommended)", "no plugin directory in the repo",
                      "control ramboz/jig", "full 40-character commit sha"):
            self.assertIn(words, text)

    def test_the_ci_readme_says_what_stays_open(self):  # AC 11
        text = " ".join((V3 / "ci" / "README.md").read_text().split())
        for words in ("jig-check-action.yml", "never comes from the PR", "can edit the workflow", "push to `v3-beta`",
                      "install step runs code from the PR"):
            self.assertIn(words, text)


if __name__ == "__main__":
    unittest.main()
