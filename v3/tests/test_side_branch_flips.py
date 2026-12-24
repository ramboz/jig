"""B-side-branch-flip: a slice flipped to done on a side branch is this branch's work once it is merged in; one finished on main is not."""
import unittest

import test_slice_names
from test_projects import ProjectRepo

GATES = (["--turn"], ["--pr", "--strict", "--base-ref", "main"])
A = "docs/specs/001-a/"


class SideBranch(ProjectRepo):
    projects = {"docs": "docs"}
    put, start, done, review = (getattr(test_slice_names.Names, n) for n in ("put", "start", "done", "review"))

    def on(self, branch):
        self.g("checkout", "-q", "-B", branch)

    def merge(self, *branches, into="fix"):
        self.g("checkout", "-q", into)
        self.g("merge", "-q", "--no-ff", "--no-edit", *branches)

    def note(self, name="n"):
        self.write(f"docs/{name}.md", "n\n")
        self.commit(f"docs: {name}")

    def test_a_flip_on_a_side_branch_needs_proof(self):
        self.start("001-a/slice-03-x.md")
        self.on("side")
        self.done("001-a/slice-03-x.md")
        self.merge("side")
        self.refused("NO_SUBJECT", "001-03", modes=GATES)
        self.note()
        self.review("Jig-Spec: 001-03", "001-03")
        self.ok()

    def test_proof_is_recorded_on_this_branch(self):  # as for code: a trailer on the side branch is not read, and the message says so
        self.start("001-a/slice-03-x.md")
        self.on("side")
        self.done("001-a/slice-03-x.md")
        self.review("Jig-Spec: 001-03", "001-03")
        self.merge("side")
        self.refused("NO_SUBJECT", "001-03 came in with a merged branch", modes=GATES)

    def test_the_branch_it_started_from_is_not_the_default_one(self):  # jig cannot tell it from a side branch: the message has the way out
        self.start("001-a/slice-03-x.md")
        self.g("branch", "integ", "main")
        root = self.sha()
        self.note()
        self.g("checkout", "-q", "integ")
        self.done("001-a/slice-03-x.md")
        self.merge("integ")
        r = self.jig("check", "--turn", env={"JIG_BASE": root})
        self.assertBlocked(r, "NO_SUBJECT")
        self.assertIn("run `jig base <that branch>`", r.stderr)
        r = self.jig("check", "--pr", "--strict", "--base-ref", "main")
        self.assertBlocked(r, "NO_SUBJECT")
        self.assertNotIn("jig base <that branch>", r.stderr)
        self.jig("base", "integ")
        self.assertEqual(self.jig("check", "--turn").returncode, 0)
        self.assertEqual(self.jig("check", "--pr", "--strict", "--base-ref", "integ").returncode, 0)

    def test_a_second_file_with_the_number_is_no_rename(self):
        with self.subTest("the merge renames it to that number"):
            self.start("001-a/slice-03-x.md", status="done")
            self.start("001-a/slice-03.md")
            self.done("001-a/slice-03.md")
            self.g("checkout", "-q", "main")
            self.g("mv", A + "slice-03.md", A + "slice-03-y.md")
            self.commit("docs: rename")
            self.merge("main")
            self.refused("NO_SUBJECT", "001-03", modes=GATES)
        with self.subTest("the merge flips it"):
            self.setUp()
            self.start("001-a/slice-03-x.md", "001-b/slice-03-y.md")
            self.note()
            self.g("checkout", "-q", "main")
            self.done("001-a/slice-03-x.md")
            self.g("checkout", "-q", "fix")
            self.g("merge", "-q", "--no-commit", "main")
            self.done("001-b/slice-03-y.md")
            self.assertEqual(len(self.g("log", "-1", "--format=%p").split()), 2)
            self.refused("NO_SUBJECT", "001-03", modes=GATES)

    def test_trivial_work_with_a_slice_from_main(self):
        self.start("001-a/slice-03-x.md")
        root = self.sha()
        self.write("feat.py", "x = 1\n")
        self.commit("chore: x", "Jig-Trivial: small")
        self.g("checkout", "-q", "main")
        self.done("001-a/slice-03-x.md")
        self.merge("main")
        self.ok()
        self.ok(env={"JIG_BASE": root})

    def test_a_flip_on_this_branch_is_not_called_merged(self):
        self.start("001-a/slice-03-x.md")
        self.done("001-a/slice-03-x.md")
        self.assertNotIn("merged branch", self.jig("check", "--turn").stderr)

    def test_it_does_not_ride_along_with_a_proven_slice(self):
        self.start("001-a/slice-03-x.md")
        self.on("side")
        self.done("001-a/slice-03-x.md")
        self.merge("side")
        self.done("001-a/slice-02-x.md")
        self.review("Jig-Spec: 001-02", "001-02")
        self.refused("NO_SUBJECT", "001-03", modes=GATES)
        self.review("Jig-Spec: 001-02,001-03", "001-02")
        self.refused("REVIEW_COVERS", "001-03", modes=GATES)

    def test_a_side_branch_of_a_side_branch(self):
        self.start("001-a/slice-03-x.md")
        self.on("side")
        self.note()
        self.on("deeper")
        self.done("001-a/slice-03-x.md")
        self.merge("deeper", into="side")
        self.merge("side")
        self.refused("NO_SUBJECT", "001-03", modes=GATES)

    def test_a_merge_of_three_branches(self):
        self.start("001-a/slice-03-x.md")
        self.on("one")
        self.note("one")
        self.g("checkout", "-q", "fix")
        self.on("two")
        self.done("001-a/slice-03-x.md")
        self.merge("one", "two")
        self.refused("NO_SUBJECT", "001-03", modes=GATES)

    def test_a_name_with_no_id_renamed_on_a_side_branch(self):
        self.start("001-a/slice-03.md")
        self.done("001-a/slice-03.md")
        self.on("side")
        self.g("mv", A + "slice-03.md", A + "slice-03-x.md")
        self.commit("docs: rename")
        self.merge("side")
        self.refused("NO_SUBJECT", "001-03", modes=GATES)

    def test_a_trivial_label_does_not_cover_it(self):
        self.start("001-a/slice-03-x.md")
        self.on("side")
        self.done("001-a/slice-03-x.md")
        self.merge("side")
        self.write("feat.py", "x = 1\n")
        self.commit("chore: x", "Jig-Trivial: small")
        self.refused("NO_SUBJECT", "001-03", modes=GATES)

    def test_a_flip_pushed_to_main_is_still_asked_for_there(self):
        self.start("001-a/slice-03-x.md")
        self.g("checkout", "-q", "main")
        root = self.sha()
        self.done("001-a/slice-03-x.md")
        self.g("init", "-q", "--bare", self.dir + "/.git/origin.git")
        self.g("remote", "add", "origin", self.dir + "/.git/origin.git")
        self.g("push", "-q", "origin", "main")
        self.assertBlocked(self.jig("check", "--turn", env={"JIG_BASE": root}), "NO_SUBJECT")

    def test_work_finished_on_main_is_not_asked_for(self):  # as a commit on main, or by a merged PR with its own side branch
        for by_merge in (False, True):
            for origin in (False, True):
                with self.subTest(by_merge=by_merge, origin=origin):
                    self.setUp()
                    self.start("001-a/slice-03-x.md")
                    root = self.sha()
                    self.note()
                    self.g("checkout", "-q", "main")
                    if by_merge:
                        self.on("theirs")
                    self.done("001-a/slice-03-x.md", "Jig-Spec: 001-03")
                    if by_merge:
                        self.merge("theirs", into="main")
                        self.g("branch", "-q", "-D", "theirs")
                    if origin:
                        self.g("init", "-q", "--bare", self.dir + "/.git/origin.git")
                        self.g("remote", "add", "origin", self.dir + "/.git/origin.git")
                        self.g("push", "-q", "origin", "main")
                    self.merge("main")
                    self.ok()
                    self.ok(env={"JIG_BASE": root})

    def test_work_finished_on_main_under_the_name_from_before_a_rename(self):
        for src, dst in ((A + "slice-03-x.md", A + "slice-03-y.md"), (A.rstrip("/"), "docs/specs/001-b")):
            with self.subTest(dst=dst):
                self.start("001-a/slice-03-x.md")
                self.g("mv", src, dst)
                self.commit("docs: rename")
                self.g("checkout", "-q", "main")
                self.done("001-a/slice-03-x.md")
                self.merge("main")
                self.ok()
                self.g("checkout", "-q", "main")
                self.g("revert", "--no-edit", "HEAD")

    def test_the_same_number_on_main_hides_no_flip(self):
        self.start("001-a/slice-03-x.md", "001-a/slice-03-y.md")
        self.on("side")
        self.done("001-a/slice-03-y.md")
        self.g("checkout", "-q", "main")
        self.done("001-a/slice-03-x.md")
        self.merge("main")
        self.merge("side")
        self.refused("NO_SUBJECT", "001-03", modes=GATES)

    def test_a_finished_slice_with_the_same_number_hides_no_flip(self):
        self.start("001-a/slice-03-y.md")
        self.g("checkout", "-q", "main")
        self.done("001-a/slice-03-x.md")
        self.g("checkout", "-q", "-B", "fix")
        self.done("001-a/slice-03-y.md")
        self.refused("NO_SUBJECT", "001-03", modes=GATES)


if __name__ == "__main__":
    unittest.main()
