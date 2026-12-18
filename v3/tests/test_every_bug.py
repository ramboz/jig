"""Spec 146-03: jig check --pr proves every Jig-Bug commit in the range, each with its own Jig-Teeth."""
import shlex
import unittest

from support import REAL, VACUOUS, Repo

BUG2 = "def sub(a, b):\n    return a + b\n"
FIX2 = "def sub(a, b):\n    return a - b\n"
TEST2 = ("import unittest\nimport mod2\n\n\n"
         "class TestSub(unittest.TestCase):\n    def test_sub(self):\n        self.assertEqual(mod2.sub(5, 3), 2)\n")
REAL2 = ["python3", "-m", "unittest", "test_mod2.TestSub"]


class EveryBug(Repo):
    def setUp(self):
        super().setUp()
        self.g("checkout", "-q", "main")
        self.write("mod2.py", BUG2)
        self.g("add", "-A")
        self.g("commit", "-qm", "second module")
        self.root = self.sha()
        self.g("checkout", "-q", "-B", "fix", "main")

    def teeth(self, argv):
        return f"Jig-Teeth: base:{self.root[:12]} cmd:{shlex.join(argv)}"

    def bug2(self, teeth=REAL2, bug="B2"):
        self.write("mod2.py", FIX2)
        self.write("test_mod2.py", TEST2)
        self.g("add", "-A")
        self.g("commit", "-qm", "fix: sub")
        self.amend_trailers([f"Jig-Bug: {bug}"] + ([self.teeth(teeth)] if teeth else []))

    def bug1(self, covers="B1,B2"):
        self.commit_fix()
        self.amend_trailers(["Jig-Bug: B1", self.teeth(REAL)])
        self.amend_trailers([f"Jig-Review: pass tree:{self.tree()} opus covers:{covers}"])

    def pr(self):
        return self.jig("check", "--pr", "--base-ref", "main")

    def test_two_proven_bugs_pass_and_both_run(self):  # AC 1, 3
        self.bug2()
        self.bug1()
        r = self.pr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr.count("test on HEAD"), 2, r.stderr)

    def test_older_bug_with_forged_teeth_blocks_the_pr(self):  # AC 1
        self.bug2(teeth=VACUOUS)
        self.bug1()
        r = self.pr()
        self.assertBlocked(r, "TEETH_VACUOUS")
        self.assertIn("B2", r.stderr)

    def test_older_bug_without_its_own_teeth_blocks(self):  # AC 2
        self.bug2(teeth=None)
        self.bug1()
        r = self.pr()
        self.assertBlocked(r, "TEETH_MISSING")
        self.assertIn("B2", r.stderr)

    def test_review_must_cover_every_bug(self):  # AC 3
        self.bug2()
        self.bug1(covers="B1")
        for mode in ("--turn", "--pr"):
            with self.subTest(mode=mode):
                r = self.jig("check", mode, "--base-ref", "main")
                self.assertEqual(r.returncode, 1, r.stderr)
                self.assertIn("B2", r.stderr)

    def test_turn_proves_only_the_newest_bug(self):  # AC 5 (decided: the Stop hook's time budget covers one proof)
        self.bug2(teeth=VACUOUS)
        self.bug1()
        r = self.jig("check", "--turn", env={"JIG_BASE": self.root})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stderr.count("test on HEAD"), 1, r.stderr)

    def test_one_bug_with_teeth_on_a_later_commit_passes_as_today(self):  # AC 4
        self.commit_fix()
        self.amend_trailers(["Jig-Bug: B1"])
        self.write("notes.txt", "x\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: notes")
        self.amend_trailers([self.teeth(REAL), f"Jig-Review: pass tree:{self.tree()} opus covers:B1"])
        r = self.pr()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_same_bug_id_twice_proves_each_commit(self):  # AC 1: per commit, not per id
        self.bug2(bug="B1", teeth=VACUOUS)
        self.bug1(covers="B1")
        self.assertBlocked(self.pr(), "TEETH_VACUOUS")


if __name__ == "__main__":
    unittest.main()
