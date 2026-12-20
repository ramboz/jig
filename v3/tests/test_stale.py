"""Spec 154-01: a review is stale when this branch's own commits changed something after it."""
import sys
import unittest

from support import V3, run
from test_feature import SLICE, FeatureRepo

sys.path.insert(0, str(V3 / "plugin"))
from jig.gitx import own_paths_since  # noqa: E402

PR = ("check", "--pr", "--base-ref", "main")
LIB = "def a():\n    return 1\n" + "\n" * 20 + "def z():\n    return 1\n"


class Stale(FeatureRepo):
    def setUp(self):
        super().setUp()
        self.g("checkout", "-q", "main")
        self.commit("lib", lib__py=LIB)
        self.g("checkout", "-q", "-B", "fix")
        self.root = self.sha()
        self.write("lib.py", LIB.replace("def a():\n    return 1", "def a():\n    return 2"))
        self.build(1, done=False)
        self.review("001-01")

    def commit(self, msg, **files):
        for name, text in files.items():
            self.write(name.replace("__", "."), text)
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def on(self, branch, msg, **files):
        self.g("checkout", "-q", branch)
        self.commit(msg, **files)
        self.g("checkout", "-q", "fix")

    def flip(self):
        self.set_slice(1, "done")
        self.commit("docs: done\n\nJig-Spec: 001-01")

    def results(self):
        """The codes of --pr against main, and of --turn from the base at the start of the work."""
        out = []
        for args, env in ((PR, None), (("check", "--turn"), {"JIG_BASE": self.root})):
            r = self.jig(*args, env=env)
            out.append("ok" if r.returncode == 0 else r.stderr.split("BLOCK ", 1)[1].split()[0])
        return out

    def test_merging_the_base_keeps_the_review(self):  # AC 1, 3: there is no remote here
        self.on("main", "theirs", other__py="x = 1\n", lib__py=LIB.replace("def z():\n    return 1", "def z():\n    return 3"))
        self.g("merge", "-q", "--no-edit", "main")
        self.assertIn("return 2", self.g("show", "HEAD:lib.py"))
        self.assertIn("return 3", self.g("show", "HEAD:lib.py"))  # a reviewed file, changed by the merge
        self.assertEqual(self.results(), ["ok", "ok"])
        self.flip()
        self.assertEqual(self.results(), ["ok", "ok"])
        self.commit("feat: more\n\nJig-Spec: 001-01", feat1__py="def f1():\n    return 9\n")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_the_default_branch_on_origin(self):  # AC 3
        origin = self.dir + "/.git/origin.git"
        self.g("init", "-q", "--bare", origin)
        self.g("remote", "add", "origin", origin)
        self.on("main", "theirs", other__py="x = 1\n")
        self.g("push", "-q", "origin", "main")
        self.g("merge", "-q", "--no-edit", "origin/main")
        self.assertEqual(self.results(), ["ok", "ok"])
        self.on("main", "only here, not pushed", more__py="x = 1\n")
        self.g("merge", "-q", "--no-edit", "main")
        self.assertEqual(self.results()[1], "REVIEW_STALE")  # with a remote, the local main is not the base branch

    def test_code_edited_in_the_merge(self):  # AC 2
        self.on("main", "theirs", lib__py=LIB.replace("def a():\n    return 1", "def a():\n    return 5"))
        run(["git", "merge", "-q", "main"], self.dir)  # a conflict
        self.commit("merge", lib__py=LIB.replace("def a():\n    return 1", "def a():\n    return 7"))
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_code_slipped_into_a_clean_merge(self):  # AC 2
        self.on("main", "theirs", other__py="x = 1\n")
        self.g("merge", "-q", "--no-commit", "--no-ff", "main")
        self.commit("merge", sneaky__py="x = 1\n")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_a_branch_that_has_not_landed(self):  # AC 2
        self.g("branch", "theirs", "main")
        self.on("theirs", "theirs", other__py="x = 1\n")
        self.g("merge", "-q", "--no-edit", "theirs")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_work_on_main_itself(self):  # AC 2: main holds the branch's own commits, so it is no base to leave out
        self.g("checkout", "-q", "-B", "main", "fix")
        self.assertEqual(self.results()[1], "ok")
        self.commit("feat: more\n\nJig-Spec: 001-01", more__py="x = 1\n")
        self.assertEqual(self.results()[1], "REVIEW_STALE")

    def test_a_file_name_git_quotes(self):  # AC 2
        self.write("caf\u00e9 \"x\".py", "x = 1\n")
        self.commit("feat: more\n\nJig-Spec: 001-01")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_nothing_can_be_left_out_by_a_setting_or_a_heading(self):  # AC 4
        self.g("config", "jig.reviewIgnorePath", "*")
        self.commit("feat: more\n\nJig-Spec: 001-01", more__py="x = 1\n")
        r = self.jig(*PR, env={"JIG_REVIEW_IGNORE_PATHS": "*"})
        self.assertBlocked(r, "REVIEW_STALE")
        self.g("reset", "-q", "--keep", "HEAD^")
        self.write(self.slice_path(1), SLICE.format(status="ready", sid="001-01", name="a") + "\n## Deviation log\n- note 1\n")
        self.commit("docs: note")
        self.assertEqual(self.results(), ["REVIEW_STALE"] * 2)

    def test_no_text_names_what_is_gone(self):  # AC 4
        for p in [*V3.glob("plugin/**/*.md"), *V3.glob("plugin/jig/*.py"), *V3.glob("ci/*"), V3 / "README.md"]:
            for word in ("reviewIgnorePath", "JIG_REVIEW_IGNORE", "deviation"):
                self.assertNotIn(word, p.read_text(), p)

    def test_when_git_cannot_tell(self):  # AC 5
        self.assertIsNone(own_paths_since(self.dir, "0" * 40, self.root, None))
        self.assertEqual(own_paths_since(self.dir, "HEAD", self.root, None), set())


if __name__ == "__main__":
    unittest.main()
