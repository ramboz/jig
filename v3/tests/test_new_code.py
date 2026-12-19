"""Spec 146-01: a fix to code the branch itself added is proven against its fix commit's parent."""
import os
import shlex
import subprocess
import unittest
from pathlib import Path

from support import REAL, Repo, not_on_macos

NEW_BUG = "def scale(x):\n    return x * 3\n"
NEW_FIXED = "def scale(x):\n    return x * 2\n"
NEW_TEST = ("import unittest\nimport newpkg\n\n\n"
            "class TestScale(unittest.TestCase):\n    def test_scale(self):\n        self.assertEqual(newpkg.scale(2), 4)\n")
CMD = ["python3", "-m", "unittest", "test_newpkg.TestScale"]


class NewCode(Repo):
    """main has no newpkg.py; the branch adds it with a bug, then fixes it with a Jig-Bug commit."""

    def commit(self, files, msg):
        for rel, text in files.items():
            self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-qm", msg)
        return self.sha()

    def read(self, rel):
        return open(f"{self.dir}/{rel}").read()

    def read_at(self, rel, ref):
        return self.g("show", f"{ref}:{rel}") + "\n"

    def add_package(self):
        return self.commit({"newpkg.py": NEW_BUG}, "feat: add newpkg")

    def fix(self, files=None, base=None, teeth=CMD, covers="B1"):
        self.commit(files or {"newpkg.py": NEW_FIXED, "test_newpkg.py": NEW_TEST}, "fix: scale")
        self.amend_trailers(self.trailer_args(teeth=teeth, base=base, covers=covers))
        return self.sha()

    def pr(self, *extra, env=None):
        return self.jig("check", "--pr", "--base-ref", "main", *extra, env=env)

    def main_moves_on(self):
        self.g("checkout", "-q", "main")
        self.commit({"other.py": "x = 1\n"}, "chore: other")
        self.g("checkout", "-q", "fix")

    def test_fix_to_branch_new_code_passes_on_its_parent(self):  # AC 1, 7
        parent = self.add_package()
        self.fix()
        r = self.pr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(f"test on fix parent {parent[:12]}", r.stderr)

    def test_no_base_ref_pr_also_falls_back(self):  # AC 1: --pr, whatever names the base
        self.add_package()
        self.fix()
        r = self.jig("check", "--pr", env={"JIG_BASE": self.root})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("test on fix parent", r.stderr)

    def test_trailer_base_is_not_read(self):  # AC 2
        parent = self.add_package()
        for base in (self.root, parent, "0" * 40):
            with self.subTest(base=base[:12]):
                self.g("reset", "-q", "--soft", parent)
                self.fix(base=base)
                r = self.pr()
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn(f"test on fix parent {parent[:12]}", r.stderr)

    def test_fix_touching_code_on_the_pr_base_gets_no_fallback(self):  # AC 3
        self.add_package()
        self.fix({"newpkg.py": NEW_FIXED, "test_newpkg.py": NEW_TEST,
                  "mod.py": "def add(a, b):\n    return a - b  # touched\n"})
        r = self.pr()
        self.assertBlocked(r, "TEETH_COLLECTION_ERROR")
        self.assertNotIn("fix parent", r.stderr)

    def test_fix_to_existing_code_whose_test_imports_a_new_helper_gets_no_fallback(self):  # AC 3
        test = ("import unittest\nimport mod\nimport helper\n\n\n"
                "class TestAdd(unittest.TestCase):\n    def test_add(self):\n"
                "        self.assertEqual(mod.add(2, helper.THREE), 5)\n")
        self.commit({"helper.py": "THREE = 3\n"}, "feat: helper")  # so the fix's parent is not the PR base
        self.fix({"mod.py": "def add(a, b):\n    return a + b\n", "test_mod.py": test}, teeth=REAL)
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_fix_touching_only_test_files_gets_no_fallback(self):  # AC 1: there must be non-test code to be new
        self.commit({"newpkg.py": NEW_FIXED, "test_newpkg_helper.py": "X = 1\n"}, "feat: add newpkg")
        self.fix({"test_newpkg.py": NEW_TEST})
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    HELPER_TEST = ("import unittest\nimport mod\nimport helper\n\n\n"
                   "class TestAdd(unittest.TestCase):\n    def test_add(self):\n"
                   "        self.assertEqual(mod.add(2, helper.THREE), 5)\n")

    def test_trailer_on_a_new_file_commit_cannot_pick_the_base(self):  # AC 3: code on the base changed after the parent
        self.commit({"mod.py": "def add(a, b):\n    return a + b\n"}, "main correct")  # make main correct
        self.g("branch", "-f", "main")
        self.root = self.sha()
        self.commit({"mod.py": "def add(a, b):\n    return 0\n", "helper.py": "THREE = 3\n"}, "wip: break add")
        self.fix({"helper.py": "THREE = 3  # x\n", "test_mod.py": self.HELPER_TEST}, teeth=REAL)
        self.commit({"mod.py": "def add(a, b):\n    return a + b\n"}, "restore add")
        r = self.pr()
        self.assertBlocked(r, "TEETH_COLLECTION_ERROR")
        self.assertNotIn("fix parent", r.stderr)

    def test_existing_code_fixed_after_the_trailer_commit_gets_no_fallback(self):  # AC 3
        self.commit({"helper.py": "THREE = 3\n"}, "feat: helper")
        self.fix({"helper.py": "THREE = 3  # x\n", "test_mod.py": self.HELPER_TEST}, teeth=REAL)
        self.commit({"mod.py": "def add(a, b):\n    return a + b\n"}, "the actual fix")
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_later_docs_and_new_code_keep_the_fallback(self):  # AC 1: only code the base has matters after the fix
        self.write("README.md", "# x\n")
        self.write("test_other.py", "X = 1\n")  # a test file the base has: copied onto both legs, so it may change
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: readme")
        self.g("branch", "-f", "main")
        self.root = self.sha()
        self.add_package()
        self.fix()
        self.commit({"README.md": "# x\n\nnewpkg\n", "newpkg_extra.py": "Y = 1\n",
                     "test_other.py": "X = 2\n"}, "docs, tests and more new code")
        r = self.pr()
        self.assertEqual(r.returncode, 1, r.stderr)  # no review covers the later commit; teeth itself must pass
        self.assertIn("test on fix parent", r.stderr)
        self.assertNotIn("TEETH_", r.stderr)

    def test_non_ascii_name_on_the_base_is_seen(self):  # AC 3: git quotes such names unless asked not to
        name = "m\u00f3dulo"
        self.commit({f"{name}.py": "def add(a, b):\n    return a - b\n"}, "base module")
        self.g("branch", "-f", "main")
        self.root = self.sha()
        self.commit({"helper.py": "THREE = 3\n"}, "feat: helper")
        test = self.HELPER_TEST.replace("import mod\n", f"import {name} as mod\n")
        self.fix({f"{name}.py": "def add(a, b):\n    return a + b\n", "test_mod.py": test}, teeth=REAL)
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_uncommitted_change_to_base_code_gets_no_fallback(self):  # AC 1: the HEAD leg runs in the working tree
        self.add_package()
        self.fix()
        self.write("mod.py", "def add(a, b):\n    return a + b\n")
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def on_main(self, files):
        self.commit(files, "base files")
        self.g("branch", "-f", "main")
        self.root = self.sha()

    def test_non_ascii_test_file_on_the_base_is_copied_or_counted(self):  # AC 1: the copied list must be exact
        self.on_main({"test_ayud\u00e1.py": "def expected():\n    return 999\n"})
        self.commit({"newpkg.py": NEW_FIXED}, "feat: add newpkg")
        test = NEW_TEST.replace("import newpkg\n", "import newpkg\nfrom test_ayud\u00e1 import expected\n").replace(
            "newpkg.scale(2), 4)", "newpkg.scale(2), expected())")
        self.fix({"newpkg.py": NEW_FIXED + "# x\n", "test_newpkg.py": test, "test_ayud\u00e1.py": "def expected():\n    return 4\n"})
        self.assertBlocked(self.pr(), "TEETH_VACUOUS")

    def test_non_ascii_product_code_under_a_test_like_path_cannot_flip(self):  # AC 3
        self.on_main({"spec/r\u00e9gle.py": "FACTOR = 3\n"})
        self.commit({"newpkg.py": "import importlib\nFACTOR = importlib.import_module('spec.r\u00e9gle').FACTOR\n\n\n"
                                  "def scale(x):\n    return x * FACTOR\n"}, "feat: add newpkg")
        self.fix({"newpkg.py": self.read("newpkg.py") + "# x\n", "test_newpkg.py": NEW_TEST, "spec/r\u00e9gle.py": "FACTOR = 2\n"})
        self.assertBlocked(self.pr(), "TEETH_VACUOUS")

    def test_untracked_file_shadowing_base_code_gets_no_fallback(self):  # AC 1: untracked files are in the HEAD leg
        self.on_main({"shim.py": "FACTOR = 3\n"})
        self.g("rm", "-q", "shim.py")
        self.commit({"newpkg.py": "try:\n    from shim import FACTOR\nexcept ImportError:\n    FACTOR = 3\n\n\n"
                                  "def scale(x):\n    return x * FACTOR\n"}, "feat: add newpkg, drop shim")
        self.fix({"newpkg.py": self.read("newpkg.py") + "# x\n", "test_newpkg.py": NEW_TEST})
        self.write("shim.py", "FACTOR = 2\n")  # untracked, a path the base has
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_fix_to_base_code_reverted_later_gets_no_fallback(self):  # AC 1 bullet 2 on its own
        self.add_package()
        self.fix({"newpkg.py": NEW_FIXED, "test_newpkg.py": NEW_TEST, "mod.py": "def add(a, b):\n    return a + b\n"})
        self.commit({"mod.py": self.read_at("mod.py", self.root)}, "revert mod")
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_symlink_on_the_parent_cannot_redirect_a_copied_test_file(self):  # AC 1: copies land where they say
        self.on_main({"mod.py": "def add(a, b):\n    return a + b\n"})
        self.commit({"helper.py": "THREE = 3\n"}, "feat: helper")
        Path(self.dir, "spec").symlink_to(".")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: link")
        self.g("rm", "-q", "spec")
        self.fix({"helper.py": "THREE = 3  # x\n", "test_mod.py": self.HELPER_TEST,
                  "spec/mod.py": "def add(a, b):\n    return 0\n"}, teeth=REAL)
        r = self.pr()
        self.assertBlocked(r, "TEETH_ENV")
        self.assertIn("symlink", r.stderr)

    def test_parent_that_cannot_collect_the_test_says_so(self):  # AC 1: red by assertion on the parent
        self.commit({"newpkg.py": "def other():\n    return 1\n"}, "feat: add newpkg")
        self.fix({"newpkg.py": "def other():\n    return 1\n\n\n" + NEW_FIXED,
                  "test_newpkg.py": NEW_TEST.replace("import newpkg\n", "import newpkg\nfrom newpkg import scale\n")})
        r = self.pr()
        self.assertBlocked(r, "TEETH_COLLECTION_ERROR")
        self.assertIn("the fix commit's parent", r.stderr)

    def test_each_bug_falls_back_to_its_own_parent(self):  # 146-03 with 146-01: gauge's two fixes to new code
        first = self.add_package()
        self.commit({"newpkg.py": NEW_FIXED, "test_newpkg.py": NEW_TEST}, "fix: scale")
        self.amend_trailers(["Jig-Bug: B0", f"Jig-Teeth: base:{first[:12]} cmd:{shlex.join(CMD)}"])
        second = self.commit({"newpkg2.py": NEW_BUG}, "feat: add newpkg2")
        self.fix({"newpkg2.py": NEW_FIXED, "test_newpkg2.py": NEW_TEST.replace("newpkg", "newpkg2")},
                 teeth=["python3", "-m", "unittest", "test_newpkg2.TestScale"], covers="B0,B1")
        r = self.pr()
        self.assertEqual(r.returncode, 0, r.stderr)
        for parent in (first, second):
            self.assertIn(f"test on fix parent {parent[:12]}", r.stderr)

    def test_submodule_on_the_base_is_seen(self):  # AC 3: a gitlink is a path the base has
        lib = f"{self.dir}/lib"
        for args in (["init", "-q"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "a"]):
            subprocess.run(["git", "-C", lib, *args] if args[0] != "init" else ["git", "init", "-q", lib], check=True)
        self.g("add", "lib")
        self.g("commit", "-qm", "base gitlink")
        self.g("branch", "-f", "main")
        self.root = self.sha()
        self.add_package()
        subprocess.run(["git", "-C", lib, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "b"], check=True)
        self.fix({"newpkg.py": NEW_FIXED, "test_newpkg.py": NEW_TEST})  # add -A picks up the bumped gitlink
        self.assertIn("lib", self.g("show", "--name-only", "--format=", "HEAD"))
        self.assertBlocked(self.pr(), "TEETH_COLLECTION_ERROR")

    def test_fix_already_green_on_its_parent_is_vacuous(self):  # AC 4
        self.add_package()
        self.commit({"newpkg.py": NEW_FIXED}, "fix: scale, untested")
        self.fix({"newpkg.py": NEW_FIXED + "# proven\n", "test_newpkg.py": NEW_TEST})
        r = self.pr()
        self.assertBlocked(r, "TEETH_VACUOUS")
        self.assertIn("commit that carries", r.stderr)

    def test_fallback_runs_no_tip_leg(self):  # AC 5
        self.add_package()
        self.fix()
        self.main_moves_on()
        r = self.pr()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("test on branch tip", r.stderr)

    def test_turn_and_teeth_are_unchanged(self):  # AC 6
        self.add_package()
        self.fix()
        self.assertBlocked(self.jig("check", "--turn", env={"JIG_BASE": self.root}), "TEETH_COLLECTION_ERROR")
        self.assertBlocked(self.jig("teeth", "--base", self.root, "--", *CMD), "TEETH_COLLECTION_ERROR")

    def test_parent_red_but_head_not_green_still_blocks(self):  # AC 1: the HEAD leg is not skipped
        self.add_package()
        self.fix({"newpkg.py": "def scale(x):\n    return x * 5\n", "test_newpkg.py": NEW_TEST})
        self.assertBlocked(self.pr(), "TEETH_HEAD_NOT_GREEN")


class NonUtf8Names(Repo):
    """B-review-4: reading paths with -z must not crash on a name that is not UTF-8 (git used to quote it)."""

    @not_on_macos
    def test_turn_check_still_names_loose_files(self):
        with open(os.fsencode(self.dir) + b"/b\xe9.py", "wb") as f:
            f.write(b"x = 1\n")
        self.write("mod.py", "def add(a, b):\n    return a + b\n")
        r = self.jig("check", "--turn", env={"JIG_BASE": self.root})
        self.assertBlocked(r, "UNCOMMITTED")
        self.assertIn("mod.py", r.stderr)


if __name__ == "__main__":
    unittest.main()
