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
                self.assertBlocked(r, "REVIEW_COVERS")
                self.assertIn("missing B2", r.stderr)

    def test_later_commit_repeating_a_proven_bug_needs_no_teeth(self):  # the layout of this repo's c71ea36
        self.commit_fix()
        self.amend_trailers(["Jig-Bug: B1", self.teeth(REAL)])
        self.write("docs/notes.md", "release\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: release")
        self.amend_trailers(["Jig-Bug: B1", f"Jig-Review: pass tree:{self.tree()} opus covers:B1"])
        for mode in ("--turn", "--pr"):
            with self.subTest(mode=mode):
                r = self.jig("check", mode, "--base-ref", "main")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(r.stderr.count("test on HEAD"), 1, r.stderr)

    def repeat(self, ids, files=None):
        for rel, text in (files or {"docs/notes.md": "release\n"}).items():
            self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-qm", f"chore: repeat\n\nJig-Bug: {ids}")

    def review(self, covers):
        self.write("docs/review.md", "ok\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: review")
        self.amend_trailers([f"Jig-Review: pass tree:{self.tree()} opus covers:{covers}"])  # the tree with this file (spec 154)

    def b1(self):
        self.commit_fix()
        self.amend_trailers(["Jig-Bug: B1", self.teeth(REAL)])

    def test_repeat_with_a_version_bump_needs_no_teeth(self):
        self.write("pkg/.claude-plugin/plugin.json", '{"name": "p", "version": "1.0.0"}\n')
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: plugin")
        self.b1()
        self.repeat("B1", {"pkg/.claude-plugin/plugin.json": '{"name": "p", "version": "1.0.1"}\n'})
        self.review("B1")
        self.assertEqual(self.pr().returncode, 0, self.pr().stderr)

    def test_repeat_that_changes_code_still_needs_teeth(self):
        self.b1()
        self.repeat("B1", {"mod2.py": FIX2})
        self.review("B1")
        self.assertBlocked(self.pr(), "TEETH_MISSING")

    def test_repeat_cannot_lend_its_test_to_a_newer_bug(self):  # the repeat lands B2's test; B2's own commit only docs
        self.b1()
        self.repeat("B1", {"test_mod2.py": TEST2, "mod2.py": FIX2})
        self.write("docs/y.md", "y\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: b2\n\nJig-Bug: B2\n" + self.teeth(REAL2))
        self.review("B1,B2")
        self.assertBlocked(self.pr(), "TEETH_VACUOUS")  # B2's stretch is its own commit: no test there

    def test_interleaved_repeat_passes(self):
        self.b1()
        self.bug2()
        self.repeat("B1")
        self.review("B1,B2")
        for mode in ("--turn", "--pr"):
            with self.subTest(mode=mode):
                r = self.jig("check", mode, "--base-ref", "main")
                self.assertEqual(r.returncode, 0, r.stderr)

    def test_repeat_with_an_extra_id_needs_teeth(self):
        self.b1()
        self.repeat("B1, B9")
        self.review("B1,B9")
        self.assertBlocked(self.pr(), "TEETH_MISSING")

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

    def fake_bug(self, argv, bug="B2"):
        self.write("mod2.py", BUG2 + "# touched\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "fix: nothing really")
        self.amend_trailers([f"Jig-Bug: {bug}", self.teeth(argv)])

    def test_older_bug_cannot_borrow_a_newer_bugs_test(self):  # AC 1: its own Jig-Teeth, its own test
        self.fake_bug(REAL)
        self.bug1()
        r = self.pr()
        self.assertBlocked(r, "TEETH_VACUOUS")
        self.assertIn("B2", r.stderr)

    def test_newer_bug_cannot_borrow_an_older_bugs_test(self):  # AC 1
        self.commit_fix()
        self.amend_trailers(["Jig-Bug: B1", self.teeth(REAL)])
        self.fake_bug(REAL)
        self.amend_trailers([f"Jig-Review: pass tree:{self.tree()} opus covers:B1,B2"])
        r = self.pr()
        self.assertBlocked(r, "TEETH_VACUOUS")
        self.assertIn("B2", r.stderr)

    def test_a_bugs_test_may_come_in_an_earlier_commit_of_its_own_stretch(self):  # AC 1: red first, then the fix
        self.write("test_mod2.py", TEST2)
        self.g("add", "-A")
        self.g("commit", "-qm", "test: sub, red")
        self.write("mod2.py", FIX2)
        self.g("add", "-A")
        self.g("commit", "-qm", "fix: sub")
        self.amend_trailers(["Jig-Bug: B2", self.teeth(REAL2)])
        self.bug1()
        r = self.pr()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_every_bug_line_on_a_commit_counts(self):  # AC 3
        self.commit_fix()
        self.amend_trailers(["Jig-Bug: B1", "Jig-Bug: B9", self.teeth(REAL)])
        self.amend_trailers([f"Jig-Review: pass tree:{self.tree()} opus covers:B9"])
        r = self.pr()
        self.assertBlocked(r, "REVIEW_COVERS")
        self.assertIn("missing B1", r.stderr)

    def test_comma_separated_bug_ids_are_split(self):  # B-jig-bug-comma-ids: one line naming two bugs
        self.commit_fix()
        self.amend_trailers(["Jig-Bug: B-a, B-b", self.teeth(REAL), f"Jig-Review: pass tree:{self.tree()} opus covers:B-a,B-b"])
        r = self.pr()
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_comma_separated_bug_ids_each_need_cover(self):
        self.commit_fix()
        self.amend_trailers(["Jig-Bug: B-a, B-b", self.teeth(REAL), f"Jig-Review: pass tree:{self.tree()} opus covers:B-a"])
        r = self.pr()
        self.assertBlocked(r, "REVIEW_COVERS")
        self.assertIn("missing B-b", r.stderr)

    def test_empty_bug_line_is_no_subject(self):
        self.commit_fix()
        self.amend_trailers(["Jig-Bug:", self.teeth(REAL), f"Jig-Review: pass tree:{self.tree()} opus covers:X,"])
        self.assertBlocked(self.pr(), "NO_SUBJECT")

    def test_first_teeth_line_on_a_commit_wins_as_before(self):
        self.commit_fix()
        self.amend_trailers(["Jig-Bug: B1", self.teeth(VACUOUS), self.teeth(REAL),
                             f"Jig-Review: pass tree:{self.tree()} opus covers:B1"])
        self.assertBlocked(self.pr(), "TEETH_VACUOUS")


if __name__ == "__main__":
    unittest.main()
