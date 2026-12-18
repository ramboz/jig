"""Spec 146: `--pr` proves a fix to branch-new code (146-01) and every Jig-Bug commit in the range (146-03)."""
import shlex
import unittest

from support import REAL, Repo, run

NEW_BUG = "def sub(a, b):\n    return a + b\n"
NEW_FIX = "def sub(a, b):\n    return a - b\n"
NEW_TEST = ("import unittest\nimport newmod\n\n\n"
            "class TestSub(unittest.TestCase):\n    def test_sub(self):\n        self.assertEqual(newmod.sub(5, 3), 2)\n")
NEW_CMD = ["python3", "-m", "unittest", "test_newmod.TestSub"]


class Base(Repo):
    def commit(self, files, msg, trailers=()):
        for rel, text in files.items():
            self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-qm", msg + ("\n\n" + "\n".join(trailers) if trailers else ""))
        return self.sha()

    def teeth(self, cmd, base=None):
        return f"Jig-Teeth: base:{(base or self.root)[:12]} cmd:{shlex.join(cmd)}"

    def review(self, covers):
        return f"Jig-Review: pass tree:{self.tree()} opus covers:{covers}"

    def close(self, covers):
        """Record the review on a commit of its own, as a reviewer pass on top of the fixes."""
        self.write("docs/notes.md", "reviewed\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: note\n\n" + self.review(covers))

    def pr(self, *extra):
        return self.jig("check", "--pr", "--base-ref", "main", *extra)


class NewCodeFallback(Base):
    """146-01: a fix that touches only code the branch added is proven on its fix commit's parent."""

    def feature(self):
        return self.commit({"newmod.py": NEW_BUG}, "feat: add newmod")

    def fix(self, extra=None, base=None):
        files = {"newmod.py": NEW_FIX, "test_newmod.py": NEW_TEST, **(extra or {})}
        sha = self.commit(files, "fix: sub", ["Jig-Bug: B1", self.teeth(NEW_CMD, base)])
        self.close("B1")
        return sha

    def test_branch_new_code_is_proven_on_fix_parent(self):  # AC 1, 7
        parent = self.feature()
        self.fix()
        r = self.pr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"test on fix parent {parent[:12]}", r.stderr)

    def test_ci_clone_passes(self):
        self.feature()
        self.fix()
        ci = self.dir + "-ci"
        run(["git", "clone", "-q", self.dir, ci], self.dir)
        self.addCleanup(lambda: run(["rm", "-rf", ci], self.dir))
        run(["git", "checkout", "-q", "fix"], ci)
        from support import jig
        r = jig(ci, "check", "--pr", env={"GITHUB_BASE_REF": "main"})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_trailer_base_is_still_ignored(self):  # AC 2
        self.feature()
        self.fix(base="0" * 12)
        self.assertEqual(self.pr().returncode, 0)

    def test_fix_touching_base_code_gets_no_fallback(self):  # AC 3
        self.feature()
        feat = self.sha()
        self.fix(extra={"mod.py": "def add(a, b):\n    return a - b  # touched\n"}, base=feat)  # a trailer base red by assertion
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_fix_to_base_code_whose_test_imports_a_new_helper(self):  # AC 3
        self.commit({"helper.py": "TWO = 2\n"}, "feat: helper")
        test = ("import unittest\nimport helper\nimport mod\n\n\n"
                "class TestAdd(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(mod.add(helper.TWO, 3), 5)\n")
        self.commit({"mod.py": "def add(a, b):\n    return a + b\n", "test_mod.py": test}, "fix: add",
                    ["Jig-Bug: B1", self.teeth(REAL)])
        self.close("B1")
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_non_ascii_base_file_gets_no_fallback(self):  # AC 3: git quotes such paths unless told not to
        self.g("checkout", "-q", "main")
        self.root = self.commit({"café.py": "X = 1\n"}, "feat: café on main")
        self.g("checkout", "-q", "-B", "fix")
        self.feature()
        self.fix(extra={"café.py": "X = 2\n"})
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_trailer_on_new_code_while_a_later_commit_fixes_base_code(self):  # AC 3: proof is red on F^, green on F
        self.commit({"helper.py": "TWO = 2\n"}, "feat: helper")
        test = ("import unittest\nimport helper\nimport mod\n\n\n"
                "class TestAdd(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(mod.add(helper.TWO, 3), 5)\n")
        self.commit({"helper.py": "TWO = 2  # touched\n", "test_mod.py": test}, "fix: add",
                    ["Jig-Bug: B1", self.teeth(REAL)])
        self.commit({"mod.py": "def add(a, b):\n    return a + b\n"}, "refactor: mod")
        self.close("B1")
        r = self.pr()
        self.assertBlocked(r, "TEETH_HEAD_NOT_GREEN")
        self.assertIn("fix commit", r.stderr.splitlines()[-1])

    def test_earlier_commit_of_the_same_bug_touching_base_code(self):  # AC 3, fourth review
        self.commit({"helper.py": "TWO = 3\n"}, "feat: helper")
        test = ("import unittest\nimport helper\nimport mod\n\n\n"
                "class TestAdd(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual(mod.add(helper.TWO, 3), 5)\n")
        self.commit({"mod.py": "def add(a, b):\n    return a + b\n", "test_mod.py": test}, "fix: add", ["Jig-Bug: B1"])
        self.commit({"helper.py": "TWO = 2\n"}, "fix: helper", ["Jig-Bug: B1", self.teeth(REAL)])
        self.close("B1")
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_fix_parent_import_error_is_named(self):  # 146-01 deviation: the message names the leg
        self.fix()  # adds newmod.py and its test in one commit: the parent has no newmod either
        r = self.pr()
        self.assertBlocked(r, "TEETH_COLLECTION_ERROR")
        self.assertIn("fix commit's parent", r.stderr.splitlines()[-1])

    def test_split_fix_is_vacuous_with_squash_advice(self):  # AC 4
        self.feature()
        self.commit({"newmod.py": NEW_FIX}, "fix: sub, part 1")
        self.commit({"newmod.py": NEW_FIX + "# part 2\n", "test_newmod.py": NEW_TEST}, "fix: sub, part 2",
                    ["Jig-Bug: B1", self.teeth(NEW_CMD)])
        self.close("B1")
        r = self.pr()
        self.assertBlocked(r, "TEETH_VACUOUS")
        self.assertIn("in the commit that carries the trailer", r.stderr)

    def test_test_only_trailer_commit_gets_no_fallback(self):  # deviation: needs at least one code path
        self.feature()
        self.commit({"newmod.py": NEW_FIX}, "fix: sub")
        self.commit({"test_newmod.py": NEW_TEST}, "test: sub", ["Jig-Bug: B1", self.teeth(NEW_CMD)])
        self.close("B1")
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_no_tip_leg_in_the_fallback(self):  # AC 5
        self.feature()
        self.fix()
        self.g("checkout", "-q", "main")
        self.commit({"other.py": "x = 1\n"}, "chore: base moves on")
        self.g("checkout", "-q", "fix")
        r = self.pr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("test on branch tip", r.stderr)

    def test_turn_has_no_fallback(self):  # AC 6
        self.feature()
        self.fix()
        r = self.jig("check", "--turn", env={"JIG_BASE": self.root})
        self.assertBlocked(r, "TEETH_COLLECTION_ERROR")


class EveryBug(Base):
    """146-03: every first-parent Jig-Bug commit in the range is proven with its own Jig-Teeth."""

    def setUp(self):
        super().setUp()
        self.g("checkout", "-q", "main")
        self.root = self.commit({"newmod.py": NEW_BUG}, "feat: newmod on main")
        self.g("checkout", "-q", "-B", "fix")

    def bug1(self, teeth=True, cmd=REAL):
        from support import FIXED_SRC, TESTS
        tr = ["Jig-Bug: B1"] + ([self.teeth(cmd)] if teeth else [])
        self.commit({"mod.py": FIXED_SRC, "test_mod.py": TESTS}, "fix: add", tr)

    def bug2(self, covers="B1,B2"):
        self.commit({"newmod.py": NEW_FIX, "test_newmod.py": NEW_TEST}, "fix: sub", ["Jig-Bug: B2", self.teeth(NEW_CMD)])
        self.close(covers)

    def test_two_bugs_both_proven(self):  # AC 1
        self.bug1()
        self.bug2()
        r = self.pr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr.count("test on HEAD"), 2, r.stderr)

    def test_older_bug_with_vacuous_teeth_blocks(self):  # AC 1
        from support import VACUOUS
        self.bug1(cmd=VACUOUS)
        self.bug2()
        self.assertBlocked(self.pr(), "TEETH_VACUOUS")

    def test_older_bug_without_its_own_teeth_names_it(self):  # AC 2
        self.bug1(teeth=False)
        self.bug2()
        r = self.pr()
        self.assertBlocked(r, "TEETH_MISSING")
        self.assertIn("B1", r.stderr.splitlines()[-1])

    def test_review_must_cover_every_bug(self):  # AC 3
        self.bug1()
        self.bug2(covers="B2")
        r = self.pr()
        self.assertBlocked(r, "REVIEW_COVERS")
        self.assertIn("B1", r.stderr)

    def test_later_commit_repeating_the_bug_without_teeth(self):  # AC 4: the layout of this repo's c71ea36
        self.bug1()
        self.write("docs/notes.md", "release\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: release\n\nJig-Bug: B1\n" + self.review("B1"))
        for mode in ("--turn", "--pr"):
            r = self.jig("check", mode, "--base-ref", "main")
            self.assertEqual(r.returncode, 0, mode + r.stderr)

    def test_one_bug_with_teeth_on_a_later_commit(self):  # AC 4: one bug behaves as today
        from support import FIXED_SRC, TESTS
        self.commit({"mod.py": FIXED_SRC, "test_mod.py": TESTS}, "fix: add", ["Jig-Bug: B1"])
        self.write("docs/notes.md", "x\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: proof\n\n" + self.teeth(REAL) + "\n" + self.review("B1"))
        self.assertEqual(self.pr().returncode, 0)

    def test_one_bug_uses_the_newest_teeth_as_before(self):  # AC 4, fourth review
        from support import FIXED_SRC, TESTS
        stale = ["python3", "-m", "unittest", "test_mod.Old"]
        self.commit({"mod.py": FIXED_SRC, "test_mod.py": TESTS}, "fix: add", ["Jig-Bug: B1", self.teeth(stale)])
        self.write("docs/notes.md", "x\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: proof\n\n" + self.teeth(REAL) + "\n" + self.review("B1"))
        self.assertEqual(self.pr().returncode, 0)

    def test_turn_proves_only_the_newest(self):  # AC 5, open question: kept as today until the owner decides
        from support import VACUOUS
        self.bug1(cmd=VACUOUS)
        self.bug2(covers="B2")  # --turn, as before: the newest bug only, for teeth and review
        r = self.jig("check", "--turn", env={"JIG_BASE": self.root})
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
