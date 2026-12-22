"""Spec 156-02: `jig check` names the existing test files that lost lines. A note: it never changes the result."""
from __future__ import annotations

import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from support import TESTS, UNATTENDED, V3, VACUOUS, Repo, jig

sys.path.insert(0, str(V3 / "plugin"))
from jig.check import lost_tests  # noqa: E402

PR = ("check", "--pr", "--base-ref", "main")
TURN = ("check", "--turn")
OLD = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(1, 1)\n"
NOTE = "jig check: existing tests that lost lines"


class LostTests(Repo):
    def setUp(self):
        super().setUp()
        self.on_main({"tests/test_old.py": OLD, "tests/test_gone.py": OLD.replace("test_a", "test_gone_away")})

    def on_main(self, files):
        self.g("checkout", "-q", "main")
        for rel, text in files.items():
            self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-qm", "tests on main")
        self.g("checkout", "-q", "-B", "fix", "main")
        self.root = self.sha()

    def commit(self, msg="work"):
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def run_check(self, *args, env=None):
        return jig(self.dir, *args, env={"JIG_BASE": self.root, **(env or {})}, strict=False)

    def note(self, r):
        lines = [ln for ln in r.stderr.splitlines() if ln.startswith(NOTE)]
        self.assertLessEqual(len(lines), 1, r.stderr)
        return lines[0].partition(": ")[2].partition(": ")[2] if lines else None

    def assertNote(self, want, *args):
        for a in (args,) if args else (PR, TURN):
            with self.subTest(args=a):
                r = self.run_check(*a)
                self.assertEqual(self.note(r), want, r.stderr)

    def weaken(self):
        self.write("tests/test_old.py", OLD.replace("self.assertEqual(1, 1)", "pass"))

    def test_an_edited_and_a_deleted_test_are_named(self):  # AC 1
        self.weaken()
        Path(self.dir, "tests/test_gone.py").unlink()
        self.commit()
        self.assertNote("tests/test_gone.py (deleted), tests/test_old.py")

    def test_an_empty_test_file_that_is_deleted_is_named(self):
        self.on_main({"tests/__init__.py": ""})
        Path(self.dir, "tests/__init__.py").unlink()
        self.commit()
        self.assertNote("tests/__init__.py (deleted)")

    def test_added_tests_added_lines_product_code_and_a_plain_move_are_not_named(self):  # AC 2
        self.write("mod.py", "x = 1\n")
        self.write("tests/test_new.py", "import os\n" * 9)
        self.write("tests/test_old.py", OLD + "        self.assertTrue(True)\n")
        Path(self.dir, "tests/unit").mkdir()
        self.g("mv", "tests/test_gone.py", "tests/unit/test_gone.py")
        self.commit()
        self.assertNote(None)
        self.g("config", "diff.renames", "false")
        self.assertNote(None)

    def test_a_pr_is_compared_with_its_own_target_not_the_default_branch(self):  # AC 6
        self.g("branch", "release", "main")
        self.on_main({"tests/test_old.py": OLD.replace("self.assertEqual(1, 1)", "pass")})
        self.write("mod.py", "x = 1\n")
        self.commit()
        self.assertNote("tests/test_old.py", "check", "--pr", "--base-ref", "release")
        self.assertNote(None, *PR)

    def test_a_binary_fixture_is_named_when_changed_not_when_added(self):  # git counts no lines in one, nor under `-diff`
        self.on_main({"tests/shot.bin": "a\0b\n"})
        self.write("tests/new.bin", "a\0b\n")
        self.write(".gitattributes", "*.py -diff\n")
        self.write("tests/test_new.py", OLD)
        self.commit()
        self.assertNote(None)
        self.write("tests/shot.bin", "a\0c\n")
        self.commit()
        self.assertNote("tests/shot.bin")

    def test_a_binary_fixture_only_moved_or_made_executable_is_not_named(self):  # AC 2
        self.on_main({"tests/shot.bin": "a\0b\n", "tests/run.bin": "c\0d\n"})
        self.g("mv", "tests/shot.bin", "tests/shot2.bin")
        Path(self.dir, "tests/run.bin").chmod(0o755)
        self.commit()
        self.assertNote(None)

    def test_a_moved_and_edited_test_is_named_with_both_paths(self):
        self.g("mv", "tests/test_old.py", "tests/test_moved.py")
        self.write("tests/test_moved.py", OLD.replace("self.assertEqual(1, 1)", "pass"))
        self.commit()
        self.assertNote("tests/test_old.py (moved to tests/test_moved.py)")

    def test_a_deleted_test_that_git_takes_for_a_moved_one_is_still_named(self):
        Path(self.dir, "tests/test_old.py").unlink()
        self.write("tests/test_brand_new.py", OLD.replace("test_a", "test_other"))
        self.commit()
        self.assertNote("tests/test_old.py (moved to tests/test_brand_new.py)")

    def test_a_subfolder_and_diff_relative_change_nothing(self):
        self.g("config", "diff.relative", "true")
        self.write("sub/x.py", "x = 1\n")
        self.weaken()
        self.commit()
        r = jig(self.dir + "/sub", *TURN, env={"JIG_BASE": self.root})
        self.assertEqual(self.note(r), "tests/test_old.py", r.stderr)

    def test_a_test_moved_to_where_nothing_runs_it_is_named(self):
        self.g("mv", "tests/test_old.py", "old.py.off")
        self.commit()
        self.assertNote("tests/test_old.py (moved to old.py.off)")

    def test_the_result_and_stdout_stay_the_same(self):  # AC 3
        self.weaken()
        self.write("mod.py", "def add(a, b):\n    return a + b\n")
        self.write("test_mod.py", TESTS)
        self.commit("fix: add")
        self.amend_trailers(self.trailer_args())
        for args in (PR, (*PR, "--strict"), TURN):
            for extra, out in (((), "jig check: ok\n"), (("--json",), '{"version": 1, "ok": true, "gaps": []}\n')):
                with self.subTest(args=args, extra=extra):
                    r = self.run_check(*args, *extra)
                    self.assertEqual((r.returncode, r.stdout), (0, out), r.stderr)
                    self.assertEqual(self.note(r), "tests/test_old.py")

    def test_trivial_work_gets_the_note(self):  # AC 4
        self.weaken()
        self.commit("test: tidy\n\nJig-Trivial: tidy")
        self.assertNote("tests/test_old.py")
        self.assertEqual(self.run_check(*PR).returncode, 0)

    def test_the_note_comes_with_gaps_and_before_a_refusal(self):  # AC 5
        self.weaken()
        self.commit()
        for args in (PR, (*PR, "--strict"), TURN):
            self.assertNote("tests/test_old.py", *args)
        r = self.run_check(*PR, "--strict")
        self.assertBlocked(r, "NO_SUBJECT")
        self.assertLess(r.stderr.index(NOTE), r.stderr.index("BLOCK"))
        self.write("mod.py", "def add(a, b):\n    return a + b\n")
        self.write("test_mod.py", TESTS)
        self.commit("fix: add")
        self.amend_trailers(self.trailer_args(teeth=VACUOUS))
        self.assertBlocked(self.run_check(*PR), "TEETH_VACUOUS")
        self.assertNote("tests/test_old.py", *PR)

    def test_a_missing_base_is_refused_without_a_note(self):  # AC 5
        self.weaken()
        self.commit()
        r = self.run_check("check", "--pr", "--base-ref", "nowhere")
        self.assertBlocked(r, "NO_BASE")
        self.assertIsNone(self.note(r))

    def test_what_a_merge_of_the_base_branch_brought_in_is_not_named(self):  # AC 6
        self.write("mod.py", "x = 1\n")
        self.commit()
        self.g("checkout", "-q", "main")
        self.weaken()
        self.commit("main weakens it")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-edit", "main")
        self.assertNote(None)  # --turn too: its base stays where the work started
        Path(self.dir, "tests/test_gone.py").unlink()
        self.commit()
        self.assertNote("tests/test_gone.py (deleted)")

    def test_a_merge_after_a_base_set_on_the_branch_is_not_named(self):  # AC 6: a second slice, `jig base HEAD`
        self.g("checkout", "-q", "main")
        self.write("tests/test_shared.py", "a = 1\nb = 2\n" + "\n" * 9 + "c = 3\n")
        self.write("tests/test_moving.py", "d = 1\ne = 2\nf = 3\ng = 4\n")
        self.commit("more tests")
        self.g("checkout", "-q", "-B", "fix", "main")
        self.write("tests/test_mine.py", "m = 1\nn = 2\n")
        self.write("tests/test_shared.py", "a = 1\nb = 2\n" + "\n" * 9 + "c = 3\nadded_by_the_first_slice = 4\n")
        self.write("tests/test_mine_too.py", "o = 1\np = 2\n")
        self.g("mv", "tests/test_moving.py", "tests/test_moved.py")
        self.commit("the first slice")
        pin = {"JIG_BASE": self.sha()}
        self.g("checkout", "-q", "main")
        self.weaken()
        Path(self.dir, "tests/test_gone.py").unlink()
        self.write("tests/test_shared.py", "a = 1\n" + "\n" * 9 + "c = 3\n")
        self.write("tests/test_moving.py", "d = 1\ne = 2\nf = 3\n")
        self.commit("main loses lines")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-edit", "main")
        self.assertIsNone(self.note(self.run_check(*TURN, env=pin)))
        # what this work itself takes away after the pin is still named, whether main has the file, changed it too, or never had it
        self.write("tests/test_shared.py", "a = 1\n" + "\n" * 9 + "c = 3\n")  # as main has it, less what the first slice added
        self.write("tests/test_mine.py", "m = 1\n")
        Path(self.dir, "tests/test_mine_too.py").unlink()
        self.commit("the second slice")
        self.assertEqual(self.note(self.run_check(*TURN, env=pin)),
                         "tests/test_mine.py, tests/test_mine_too.py (deleted), tests/test_shared.py")

    def test_git_that_cannot_redo_a_merge_names_the_merged_changes_too(self):  # AC 6: before 2.38
        self.write("mod.py", "x = 1\n")
        self.commit()
        pin = self.sha()
        self.g("checkout", "-q", "main")
        self.weaken()
        self.commit()
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-edit", "main")
        with mock.patch.dict(os.environ, {"JIG_BASE": pin}):
            self.assertEqual(lost_tests(self.dir), [])
            with mock.patch("jig.gitx.remerge", return_value=None):
                self.assertEqual(lost_tests(self.dir), ["tests/test_old.py"])

    def test_work_on_the_default_branch_itself_is_compared_with_the_base(self):
        self.g("checkout", "-q", "main")
        self.weaken()
        self.commit()
        self.assertNote("tests/test_old.py", *TURN)

    def test_more_than_ten_are_counted(self):  # AC 7
        names = [f"tests/test_{i:02}.py" for i in range(12)]
        self.on_main({n: f"x = {n!r}\ny = 2\n" for n in names})
        for n in names[:10]:
            self.write(n, f"x = {n!r}\n")
        self.commit()
        self.assertNote(", ".join(names[:10]))
        for n in names[10:]:
            self.write(n, f"x = {n!r}\n")
        self.commit()
        self.assertNote(", ".join(names[:10]) + " and 2 more")
        self.assertIn("names the first 10", self.ci(*PR)[1])

    def ci(self, *args):
        summary = Path(self.dir + "-summary")
        summary.unlink(missing_ok=True)
        self.addCleanup(summary.unlink, missing_ok=True)
        r = self.run_check(*args, env={"GITHUB_ACTIONS": "true", "GITHUB_STEP_SUMMARY": str(summary)})
        return r, summary.read_text() if summary.exists() else ""

    def test_the_job_summary_holds_the_number_and_no_file_name(self):  # AC 8
        bad = "tests/a\n::error::owned##[error]owned.py"
        self.on_main({bad: "x = 1\ny = 2\n"})
        self.write(bad, "x = 1\n")
        self.weaken()
        self.commit("test: tidy\n\nJig-Trivial: tidy")  # no gap
        for extra in ((), ("--strict",), ("--json",)):
            with self.subTest(extra=extra):
                r, text = self.ci(*PR, *extra)
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("2 existing test files lost lines", text)
                self.assertIn("job log", text)
                self.assertNotIn("owned", text)
                self.assertNotIn("not fully proven", text)
                self.assertIn("owned", r.stderr)
                for ln in r.stderr.splitlines():
                    self.assertFalse(ln.lstrip().startswith("::") or "##[" in ln, ln)

    def test_the_job_summary_beside_gaps_and_a_refusal(self):  # AC 8
        self.weaken()
        self.commit()
        for extra in ((), ("--strict",)):
            with self.subTest(extra=extra):
                self.assertIn("1 existing test file lost lines", self.ci(*PR, *extra)[1])
        self.assertIn("not fully proven", self.ci(*PR)[1])
        r, text = self.ci(*TURN)  # an agent's own check inside a job
        self.assertEqual((self.note(r), text), ("tests/test_old.py", ""))

    def test_the_job_summary_is_empty_when_no_test_lost_lines(self):
        self.write("tests/test_new.py", OLD)
        self.commit("test: more\n\nJig-Trivial: more")
        self.assertEqual(self.ci(*PR)[1], "")

    def test_the_stop_hook_says_nothing_of_it(self):  # AC 9
        self.weaken()
        self.commit()
        self.g("config", "jig.enforce", "true")
        data = json.dumps({"cwd": self.dir, "session_id": "s", "hook_event_name": "Stop"})
        r = self.jig("hook", "stop", env={**UNATTENDED, "JIG_BASE": self.root}, stdin=data)
        self.assertIn("NO_SUBJECT", r.stdout)  # it ran and blocked
        self.assertNotIn("lost lines", r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
