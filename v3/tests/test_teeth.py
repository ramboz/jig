"""AC 1: jig teeth proves teeth."""
import itertools
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

from support import IMPORT_ERR, REAL, V3, VACUOUS, Repo

sys.path.insert(0, str(V3 / "plugin"))
from jig import teeth  # noqa: E402
from jig.reasons import GAPS, Block  # noqa: E402


class EveryCombination(unittest.TestCase):
    """What each mix of leg results means, with and without `soft` (spec 152-01 AC 2, 4). The legs are stubbed."""
    KINDS = ("pass", "assertion", "collection-error", "no-tests", "env", "raise")  # raise: the test files could not be placed
    HEAD = (*KINDS[:-1], "exit")  # exit: it ran, and exited with a status other than 0 or 1

    def prove(self, soft, legs):
        def at(repo, ref, overlay, argv):
            if legs[ref] == "raise":
                raise Block("TEETH_ENV", f"not placed at {ref}")
            return legs[ref]
        with mock.patch.object(teeth, "leg_at_base", at), mock.patch.object(teeth, "run_leg", lambda *a: legs["head"]), \
                mock.patch.object(teeth, "_overlay", lambda *a: ["test_x.py"]):
            try:
                teeth.prove(".", "base", ["test_x.py"], "tip" if "tip" in legs else None,
                            new_code=lambda: "parent" if "parent" in legs else None, soft=soft)
            except Block as b:
                return b.code
        return "ok"

    def test_a_base_that_exits_with_another_status_gave_no_verdict(self):
        for soft in (False, True):
            self.assertEqual(self.prove(soft, {"base": "exit", "head": "pass"}), "TEETH_ENV")

    def test_all(self):
        for base, parent, head, tip in itertools.product(self.KINDS, (None, *self.KINDS), self.HEAD, (None, *self.KINDS)):
            legs = {k: v for k, v in (("base", base), ("parent", parent), ("head", head), ("tip", tip)) if v}
            moved = parent and base == "collection-error"  # the proof is at the fix's parent, and the tip is not asked
            red, tip = (parent, None) if moved else (base, tip)
            false_claim = red == "pass" or head == "assertion" or tip == "pass" or \
                red == "assertion" and head in ("collection-error", "exit")  # it ran there, so here it fails
            proven = (red, head) == ("assertion", "pass") and tip not in ("pass", "raise")
            with self.subTest(**legs):
                strict, soft = self.prove(False, legs), self.prove(True, legs)
                self.assertEqual(strict == "ok", proven)
                self.assertEqual("ok" if soft == "ok" else "gap" if soft in GAPS else "refused",
                                 "refused" if false_claim else "ok" if proven else "gap")
                if strict not in GAPS:  # what stopped it before stops it now, for the same reason
                    self.assertEqual(soft, strict)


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

    def test_pinned_base_fallback(self):
        self.g("checkout", "-q", "main")
        self.commit_fix()
        self.jig("base", self.root)
        self.assertEqual(self.jig("teeth", "--", *REAL).returncode, 0)

    def test_stop_timeouts_leave_margin_for_two_legs(self):
        import json
        import sys

        from support import V3
        sys.path.insert(0, str(V3 / "plugin"))
        from jig.teeth import LEG_TIMEOUT
        spare = 60  # a margin for git overhead, not a bound: git calls have no timeout
        for name, event, key in (("hooks.json", "Stop", "timeout"), ("copilot-hooks.json", "agentStop", "timeoutSec")):
            data = json.loads((V3 / "plugin" / "hooks" / name).read_text())
            entries = [h for e in data["hooks"][event] for h in e.get("hooks", [e])
                       if "hook stop" in (h.get("command") or h.get("bash") or "")]
            self.assertEqual(len(entries), 1, name)
            entry = entries[0]
            self.assertGreaterEqual(entry[key] - 2 * LEG_TIMEOUT, spare, name)

    def test_leg_over_timeout_is_env(self):
        start = time.monotonic()
        with mock.patch.object(teeth, "LEG_TIMEOUT", 0.2):
            leg = teeth.run_leg(Path(self.dir), ["python3", "-c", "import time; time.sleep(5)"])
        self.assertEqual(leg, "env")
        self.assertLess(time.monotonic() - start, 4)  # the timeout cut the sleep short, not a spawn failure

        self.commit_fix()
        slow = ["python3", "-c", "import time; time.sleep(5)  # test_mod"]
        with mock.patch.object(teeth, "LEG_TIMEOUT", 0.2), self.assertRaises(Block) as cm:
            teeth.prove(self.dir, self.root, slow)
        self.assertEqual(cm.exception.code, "TEETH_ENV")

    def test_missing_runner_module_is_env(self):
        cwd = Path(self.dir)
        self.assertEqual(teeth.run_leg(cwd, ["python3", "-m", "nonexistent_module_xyz", "tests/x.py"]), "env")

    def test_import_error_inside_test_stays_collection_error(self):
        cwd = Path(self.dir)
        (cwd / "t_imp.py").write_text("import nonexistent_dep_xyz\n")
        self.assertEqual(teeth.run_leg(cwd, ["python3", "-m", "unittest", "t_imp"]), "collection-error")

    def test_assertion_stays_assertion(self):
        cwd = Path(self.dir)
        (cwd / "t_fail.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n        self.assertEqual(1, 2)\n")
        self.assertEqual(teeth.run_leg(cwd, ["python3", "-m", "unittest", "t_fail"]), "assertion")

    def test_assertion_mentioning_no_module_named_stays_assertion(self):
        cwd = Path(self.dir)
        (cwd / "t_msg.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_a(self):\n"
            "        print('No module named foo')\n        self.fail('No module named foo')\n")
        self.assertEqual(teeth.run_leg(cwd, ["python3", "-m", "unittest", "t_msg"]), "assertion")

    def test_missing_runner_block_names_the_environment(self):
        self.commit_fix()
        with self.assertRaises(Block) as cm:
            teeth.prove(self.dir, self.root, ["python3", "-m", "nonexistent_module_xyz", "test_mod.py"])
        self.assertEqual(cm.exception.code, "TEETH_ENV")
        self.assertIn("installed", str(cm.exception))


if __name__ == "__main__":
    unittest.main()
