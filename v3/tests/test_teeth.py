"""AC 1: jig teeth proves teeth."""
import unittest

from support import IMPORT_ERR, REAL, VACUOUS, Repo


class Teeth(Repo):
    def test_real_test_prints_trailer(self):
        self.commit_fix()
        r = self.jig("teeth", "--", *REAL)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout, rf"^Jig-Teeth: base:{self.root[:12]} cmd:python3 -m unittest test_mod.TestAdd")

    def test_works_before_commit(self):
        self.write("mod.py", "def add(a, b):\n    return a + b\n")
        self.write("test_mod.py", __import__("support").TESTS)
        self.assertEqual(self.jig("teeth", "--", *REAL).returncode, 0)

    def test_vacuous_test_refused(self):
        self.commit_fix()
        r = self.jig("teeth", "--", *VACUOUS)
        self.assertBlocked(r, "TEETH_VACUOUS")
        self.assertNotIn("Jig-Teeth:", r.stdout)

    def test_import_error_red_refused(self):
        self.commit_fix()
        self.assertBlocked(self.jig("teeth", "--", *IMPORT_ERR), "TEETH_COLLECTION_ERROR")

    def test_head_not_green_refused(self):
        self.write("test_mod.py", __import__("support").TESTS)
        self.g("add", "-A")
        self.g("commit", "-qm", "test only")
        self.assertBlocked(self.jig("teeth", "--", *REAL), "TEETH_HEAD_NOT_GREEN")

    def test_zero_tests_refused(self):
        self.commit_fix()
        self.assertBlocked(self.jig("teeth", "--", "python3", "-m", "unittest", "-k", "nomatch", "test_mod"), "TEETH_NO_TESTS")

    def test_explicit_base_and_env_base(self):
        self.commit_fix()
        self.assertEqual(self.jig("teeth", "--base", self.root, "--", *REAL).returncode, 0)
        self.assertEqual(self.jig("teeth", "--", *REAL, env={"JIG_BASE": self.root}).returncode, 0)
        # an env base at HEAD makes the test green on the base: proves JIG_BASE is read
        self.assertBlocked(self.jig("teeth", "--", *REAL, env={"JIG_BASE": self.sha()}), "TEETH_VACUOUS")

    def test_command_must_name_a_changed_test_file(self):
        self.commit_fix()
        self.assertBlocked(self.jig("teeth", "--", "python3", "-c", "import mod, sys; sys.exit(mod.add(2, 3) != 5)"),
                           "TEETH_VACUOUS")

    def test_test_file_pattern_is_path_aware(self):
        import sys
        from support import V3
        sys.path.insert(0, str(V3 / "plugin"))
        from jig.teeth import TEST_FILE_RE
        for p in ("latest.py", "inspect.py", "docs/specs/x.md", "src/respect.py"):
            self.assertIsNone(TEST_FILE_RE.search(p), p)
        for p in ("test_a.py", "tests/a.py", "a_test.go", "a.test.ts", "web/a.spec.js", "src/__tests__/a.js"):
            self.assertIsNotNone(TEST_FILE_RE.search(p), p)

    def test_no_base_fails_closed_naming_jig_base(self):
        self.g("checkout", "-q", "main")  # default branch, no upstream: nothing to compare to
        self.commit_fix()
        r = self.jig("teeth", "--", *REAL)
        self.assertBlocked(r, "NO_BASE")
        self.assertIn("JIG_BASE", r.stderr)

    def test_direct_on_default_with_jig_base(self):
        self.g("checkout", "-q", "main")
        self.commit_fix()
        self.assertEqual(self.jig("teeth", "--", *REAL, env={"JIG_BASE": self.root}).returncode, 0)

    def test_git_config_base_fallback(self):
        self.g("checkout", "-q", "main")
        self.commit_fix()
        self.g("config", "jig.base", self.root)
        self.assertEqual(self.jig("teeth", "--", *REAL).returncode, 0)


if __name__ == "__main__":
    unittest.main()
