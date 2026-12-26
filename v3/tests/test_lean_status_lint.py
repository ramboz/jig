"""Spec 160-03: `jig status` and `jig lint` of jig-lean. Each test names the criterion it covers."""
import json
import os
import sys
import unittest
from pathlib import Path

from support import V3, Repo, run

JIG = V3 / "lean" / "bin" / "jig"
SPEC = "docs/specs/004-money/spec.md"
SLICE = "docs/specs/004-money/slice-01-total.md"
ACS = "# 004-01: Total\n\n## Acceptance Criteria\n\n1. It adds up.\n"


class LeanCli(Repo):
    def setUp(self):
        super().setUp()
        self.g("rm", "-rq", "docs/specs")
        self.write(SPEC, "---\nstatus: ready\n---\n# Spec 004\n")
        self.write("acceptance/test_004_01.py", "")
        self.slice()

    def slice(self, *lines, status="ready", path=SLICE, body=ACS):
        self.write(path, "\n".join(["---", f"status: {status}", *lines, "---", "", body]))

    def cli(self, *args, cwd=None):
        return run([sys.executable, str(JIG), *args], cwd or self.dir)

    def data(self, cwd=None):
        r = self.cli("status", "--json", cwd=cwd)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return json.loads(r.stdout)

    def row(self):
        return self.data()["specs"][0]["slices"][0]

    def lint(self, *args, code, cwd=None):
        r = self.cli("lint", *args, cwd=cwd)
        self.assertEqual((r.returncode, r.stderr), (code, ""), r.stdout)
        return r.stdout


class Status(LeanCli):
    def test_ac1_every_key_of_version_1_and_tests(self):
        self.slice("tests: acceptance/test_004_01.py", "repos: [Acme/app]")
        self.assertEqual(self.data(), {"version": 1, "specs": [
            {"project": None, "id": "004-money", "path": SPEC, "status": "ready", "release": None, "slices": [
                {"id": "004-01", "path": SLICE, "status": "ready", "repos": ["acme/app"], "tests": ["acceptance/test_004_01.py"],
                 "spec_trailer": False, "review": None}]}]})

    def test_ac1_no_tests_line_is_an_empty_list(self):
        self.assertEqual((self.row()["tests"], self.row()["repos"]), ([], None))

    def test_ac1_trailers_say_nothing_any_more(self):
        self.g("add", "-A")
        self.g("commit", "-qm", f"feat: x\n\nJig-Spec: 004-01\nJig-Review: pass tree:{self.tree()} opus covers:004-01")
        self.assertEqual((self.row()["spec_trailer"], self.row()["review"]), (False, None))

    def test_ac1_the_same_as_the_old_plugin_but_for_tests(self):
        """hopper and gauge read this: on odd files, on projects and from subfolders."""
        self.write("docs/specs/004-money/slice-final.md", "no frontmatter\n")
        self.write("docs/specs/002-old/spec.md", "---\nstatus: DONE\nrelease: V1\n---\n")
        self.write("docs/specs/002-old/slice-01a-x.md", "---\nstatus: Done\n---\n")
        self.write("part/docs/specs/001-p/spec.md", "---\nstatus:\n---\n")
        self.write("tracks/one/specs/001-t/spec.md", "---\nstatus: ready\n---\n")
        self.write("tracks/one/specs/001-t/slice-01-x.md", "---\nstatus: ready\n---\n")
        for listed in (None, "one tracks/one\n", "one tracks/one\nmain docs\n"):
            if listed:
                self.write(".jig/projects", listed)
            for folder in ("", "docs", "part", "tracks/one"):
                with self.subTest(listed=listed, folder=folder):
                    at = os.path.join(self.dir, folder)
                    new = self.data(at)
                    for spec in new["specs"]:
                        for row in spec["slices"]:
                            self.assertEqual(row.pop("tests"), [])
                    old = run([sys.executable, str(V3 / "plugin" / "bin" / "jig"), "status", "--json"], at)
                    self.assertEqual(new, json.loads(old.stdout))

    def test_ac1_no_specs(self):
        self.g("rm", "-rqf", "--cached", ".")
        Path(self.dir, SPEC).unlink()
        self.assertEqual(self.data(), {"version": 1, "specs": []})

    def test_text_lists_open_slices_and_all(self):
        self.slice(status="done", path="docs/specs/004-money/slice-02-b.md")
        self.slice(status="draft", path="docs/specs/004-money/slice-00-c.md")
        self.assertEqual(self.cli("status").stdout, "  004-01  ready  (004-money)\n  004-00  draft  (004-money)\n1 done slice hidden; jig status --all\n")
        self.assertEqual(self.cli("status", "--all").stdout, "004-money: ready\n  004-00  draft\n  004-01  ready\n  004-02  done\n")

    def test_a_list_of_projects_with_a_mistake_is_an_error(self):
        self.write(".jig/projects", "one\n")
        r = self.cli("status", "--json")
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertIn(".jig/projects: line 1 is not `<name> <folder>`", r.stderr)


class LintTests(LeanCli):
    def test_ac2_refuses_an_entry_that_is_not_one_file_of_the_repo(self):
        Path(self.dir, "acceptance", "out.py").symlink_to(V3 / "ruff.toml")
        cases = {"acceptance/none.py": "names no file", "acceptance": "names no file", "": "names no file", "[]": "names no file",
                 "[acceptance/test_004_01.py, ]": "names no file", str(Path(self.dir, "acceptance/test_004_01.py")): "absolute",
                 "../x.py": "leaves the repo", "acceptance/../../x.py": "leaves the repo", "acceptance/out.py": "leaves the repo",
                 "[acceptance/test_004_01.py, acceptance/test_004_01.py]": "given twice",
                 "[acceptance/test_004_01.py, ./acceptance/test_004_01.py]": "given twice"}
        for status in ("draft", "ready", "done"):
            for value, why in cases.items():
                with self.subTest(status=status, value=value):
                    self.slice(f"tests: {value}", status=status)
                    self.assertRegex(self.lint(code=1), rf"{SLICE}: LINT_TESTS: .*{why}")

    def test_ac2_a_list_on_lines_of_its_own_is_refused_not_ignored(self):
        self.slice("tests:", "  - acceptance/test_004_01.py")
        self.assertIn("LINT_TESTS", self.lint(code=1))

    def test_ac2_entries_count_from_the_top_of_the_repo_wherever_lint_runs(self):
        self.slice("tests: acceptance/test_004_01.py")
        self.assertNotIn("LINT", self.lint(code=0, cwd=os.path.join(self.dir, "docs")))
        self.assertNotIn("LINT", self.lint("slice-01-total.md", code=0, cwd=os.path.join(self.dir, "docs/specs/004-money")))

    def test_ac3_only_a_ready_slice_without_tests_is_noted(self):
        note = f"{SLICE}: note: ready, but it names no acceptance tests"
        self.assertIn(note, self.lint(code=0))
        for status in ("draft", "done"):
            self.slice(status=status)
            self.assertEqual(self.lint(code=0).strip(), "")
        self.slice("tests: acceptance/test_004_01.py")
        self.assertEqual(self.lint(code=0).strip(), "")

    def test_ac4_one_file_or_a_list_of_one(self):
        for value in ("acceptance/test_004_01.py", "[acceptance/test_004_01.py]"):
            self.slice(f"tests: {value}")
            self.assertEqual(self.row()["tests"], ["acceptance/test_004_01.py"])
            self.lint(code=0)

    def test_ac4_a_list_of_two(self):
        self.write("acceptance/test_b.py", "")
        self.slice("tests: [acceptance/test_004_01.py, acceptance/test_b.py]")
        self.assertEqual(self.row()["tests"], ["acceptance/test_004_01.py", "acceptance/test_b.py"])
        self.lint(code=0)

    def test_ac6_two_slices_may_name_the_same_file(self):
        self.slice("tests: acceptance/test_004_01.py")
        self.slice("tests: acceptance/test_004_01.py", path="docs/specs/004-money/slice-02-b.md")
        self.assertEqual(self.lint(code=0).strip(), "")

    def test_ac7_the_name_keeps_its_letter_case(self):
        self.write("acceptance/MoneyTest.java", "")
        self.slice("tests: acceptance/MoneyTest.java")
        self.assertEqual(self.row()["tests"], ["acceptance/MoneyTest.java"])
        self.assertEqual(self.lint(code=0).strip(), "")
        self.slice("tests: acceptance/moneytest.java")  # a Mac would find it, CI would not
        self.assertRegex(self.lint(code=1), "LINT_TESTS: .*names no file")


class LintAsToday(LeanCli):
    """AC 5: each rule fires here, and the findings are the old plugin's, word for word."""

    def same(self, code, *args):
        new = [ln for ln in self.cli("lint", *args).stdout.splitlines() if ": note: " not in ln]
        old = run([sys.executable, str(V3 / "plugin" / "bin" / "jig"), "lint", *args], self.dir).stdout.splitlines()
        self.assertEqual(new, [ln for ln in old if ln])
        self.assertIn(code, "\n".join(new))

    def test_ac5_status(self):
        self.slice(status="READY_FOR_REVIEW")
        self.same("LINT_STATUS")

    def test_ac5_frontmatter(self):
        self.write(SLICE, ACS)
        self.same("LINT_FRONTMATTER")

    def test_ac5_numbered_criteria(self):
        self.slice(body="# 004-01\n\n## Acceptance Criteria\n\n- not numbered\n")
        self.same("LINT_NO_ACS")

    def test_ac5_numbers_used_twice(self):
        self.write("docs/specs/004-other/spec.md", "---\nstatus: draft\n---\n")
        for slug in "ab":
            self.write(f"docs/decisions/adr-0001-{slug}.md", "---\nstatus: accepted\n---\n")
        self.same("LINT_DUP_NUMBER")
        self.assertEqual(self.lint(code=1).count("LINT_DUP_NUMBER"), 2)

    def test_ac5_slice_names(self):
        self.slice(path="docs/specs/004-money/slice-2b_x.md")
        self.same("LINT_SLICE_NAME")

    def test_ac5_a_spec_without_slices(self):
        Path(self.dir, SLICE).unlink()
        self.same("LINT_NO_SLICES")

    def test_ac5_release(self):
        self.write(SPEC, "---\nstatus: ready\nrelease: v1\n---\n")
        self.same("LINT_RELEASE")
        self.write("docs/releases/v1.md", "# plan\n")
        self.assertNotIn("LINT", self.lint(code=0))

    def test_ac5_repos(self):
        for bad in ("[]", "app", "[acme/app, acme/app]", "../x/y"):
            with self.subTest(repos=bad):
                self.slice(f"repos: {bad}")
                self.same("LINT_REPOS")
        self.slice("repos: [acme/app, gitlab.example.com/acme/lib]")
        self.assertNotIn("LINT", self.lint(code=0))

    def test_ac5_projects_and_missing_paths(self):
        self.same("LINT_MISSING", "nowhere")
        self.write(".jig/projects", "one tracks/one\n")
        self.same("LINT_PROJECTS")


class Reader(LeanCli):
    def test_a_reader_that_leaves_does_not_change_the_exit_code(self):
        self.slice(status="bogus")
        r = run(["bash", "-c", f'set -o pipefail; "{sys.executable}" "{JIG}" lint | true'], self.dir)
        self.assertEqual((r.returncode, r.stderr), (1, ""))


if __name__ == "__main__":
    unittest.main()
