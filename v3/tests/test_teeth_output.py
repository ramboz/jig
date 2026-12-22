"""Spec 156-03: a test run that did not go as it should shows the end of its output."""
import contextlib
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

from support import REAL, V3, Repo, jig

sys.path.insert(0, str(V3 / "plugin"))
from jig import teeth  # noqa: E402
from jig.check import check  # noqa: E402
from jig.reasons import Block  # noqa: E402

PR = ("check", "--pr", "--base-ref", "main")
HEADER = "what the test printed at "
# a runner of our own, named for a test file: `fixed()` tells the base (no fix yet) from HEAD
RUNNER = "import sys\ndef fixed():\n    return 'a + b' in open('mod.py').read()\n"


class TeethOutput(Repo):
    def fix(self, body):
        """The fix with tests/run_test.py, whose body decides what each leg does; the command that runs it."""
        self.commit_fix()
        self.write("tests/run_test.py", RUNNER + body)
        self.g("add", "-A")
        self.g("commit", "-q", "--amend", "--no-edit")
        return ["python3", "tests/run_test.py"]

    def blocks(self, r):
        """{leg: the lines shown for it}, each without jig's prefix."""
        out, at = {}, None
        for ln in r.stderr.splitlines():
            _, _, text = ln.partition(": ")
            if text.startswith(HEADER):
                at = text[len(HEADER):].split(" (")[0].rstrip(":")
                self.assertNotIn(at, out)
                out[at] = []
            elif text.startswith("| "):
                out[at].append(text[2:])
            else:
                at = None
        return out

    def ways(self, cmd):
        """Each command that reports a proof's result, on the same work."""
        self.amend_trailers(self.trailer_args(teeth=cmd))
        return {"teeth": self.jig("teeth", "--", *cmd), "turn": self.jig("check", "--turn"),
                "pr": self.jig(*PR), "pr not strict": jig(self.dir, *PR, strict=False)}

    def assertShows(self, body, code, want):
        for way, r in self.ways(self.fix(body)).items():
            with self.subTest(way=way):
                self.assertRegex(r.stderr, rf"(BLOCK|GAP) {code} ")
                self.assertEqual(self.blocks(r), want, r.stderr)

    def test_not_green_on_head(self):  # AC 1
        self.assertShows("print('out', fixed())\nprint('err', fixed(), file=sys.stderr)\nsys.exit(1)\n",
                         "TEETH_HEAD_NOT_GREEN", {"HEAD": ["out True", "err True"]})

    def test_an_import_error_on_the_base(self):
        self.assertShows("if not fixed():\n    print('ImportError: no mul')\n    sys.exit(1)\nprint('fine')\n",
                         "TEETH_COLLECTION_ERROR", {"base": ["ImportError: no mul"]})

    def test_no_tests_on_both_legs(self):
        self.assertShows("print('Ran 0 tests', fixed())\n", "TEETH_NO_TESTS",
                         {"base": ["Ran 0 tests False"], "HEAD": ["Ran 0 tests True"]})

    def test_only_the_leg_that_caused_it(self):
        self.assertShows("print('says', fixed())\nsys.exit(1 if not fixed() else 3)\n", "(TEETH_ENV|TEETH_HEAD_NOT_GREEN)", {"HEAD": ["says True"]})

    def test_the_fix_parent_is_named(self):
        self.write("new.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "new code")
        self.write("new.py", "x = 2\n")
        self.write("tests/run_test.py", "import os\nhere = open('new.py').read() if os.path.exists('new.py') else 'nothing'\n"
                   "if '2' not in here:\n    print('ImportError with', here)\n    raise SystemExit(1)\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "fix: new")
        self.amend_trailers(self.trailer_args(teeth=["python3", "tests/run_test.py"]))
        r = self.jig(*PR)
        self.assertIn("test on fix parent", r.stderr)
        self.assertEqual(self.blocks(r), {"fix parent": ["ImportError with x = 1"]}, r.stderr)

    def test_an_import_error_on_head_too(self):
        self.assertShows("print('ImportError', fixed())\nsys.exit(1)\n", "TEETH_COLLECTION_ERROR",
                         {"base": ["ImportError False"], "HEAD": ["ImportError True"]})

    def test_a_proof_shows_the_red_in_teeth_and_nothing_in_check(self):  # AC 2, 3
        ways = self.ways(self.fix("print('fixed' if fixed() else 'expected 5, got -1')\nsys.exit(not fixed())\n"))
        self.assertEqual(self.blocks(ways["teeth"]), {"base": ["expected 5, got -1"]})
        self.assertRegex(ways["teeth"].stdout, r"\AJig-Teeth: [^\n]*\n\Z")
        for way in ("turn", "pr", "pr not strict"):
            self.assertEqual((ways[way].returncode, self.blocks(ways[way])), (0, {}), ways[way].stderr)

    def test_the_last_twenty_lines_that_are_not_blank_each_cut(self):  # AC 4
        self.assertShows("for i in range(30):\n    print(i, 'x' * 300 if i == 29 else '', '\\n  \\n')\nsys.exit(1)\n",
                         "TEETH_HEAD_NOT_GREEN", {"HEAD": [f"{i}  " for i in range(10, 29)] + [("29 " + "x" * 300)[:200]]})

    def test_warnings_on_stderr_do_not_push_out_the_failure(self):  # B-teeth-output-hides-failure
        noise = "for i in range(25):\n    print('warning', i, file=sys.stderr)\n"
        shown = ["expected 5, got -1"] + [f"warning {i}" for i in range(5, 25)]
        self.assertShows(f"print('expected 5, got -1')\n{noise}sys.exit(1)\n", "TEETH_HEAD_NOT_GREEN", {"HEAD": shown})
        with mock.patch.object(teeth, "LEG_TIMEOUT", 1):
            leg = teeth.run_leg(Path(self.dir), [sys.executable, "-uc",
                                f"import sys, time\nprint('expected 5, got -1')\n{noise}time.sleep(20)"])
        self.assertEqual(leg.said, [f"| {ln}" for ln in shown] + ["stopped by the time limit of 1 seconds"])

    def test_a_run_that_was_stopped_or_never_started(self):  # AC 5
        with mock.patch.object(teeth, "LEG_TIMEOUT", 1):
            leg = teeth.run_leg(Path(self.dir), [sys.executable, "-uc",
                                "import sys, time; print('caf\\u00e9 so far'); print('and', file=sys.stderr); time.sleep(20)"])
        self.assertEqual((leg, leg.said), ("env", ["| caf\u00e9 so far", "| and", "stopped by the time limit of 1 seconds"]))
        with mock.patch.object(teeth, "LEG_TIMEOUT", 0.2):
            leg = teeth.run_leg(Path(self.dir), [sys.executable, "-c", "import time; time.sleep(20)"])
        self.assertEqual((leg, leg.said), ("env", ["stopped by the time limit of 0.2 seconds"]))
        self.fix("")
        r = self.jig("teeth", "--", "no-such-runner", "tests/run_test.py")
        self.assertBlocked(r, "TEETH_ENV")
        self.assertEqual(r.stderr.count("the command could not start: "), 2, r.stderr)
        self.assertIn("no-such-runner", r.stderr)

    def test_a_run_that_printed_nothing_says_so(self):
        r = self.jig("teeth", "--", *self.fix("sys.exit(1)\n"))
        self.assertIn(HEADER + "HEAD (assertion): nothing\n", r.stderr)

    def test_output_cannot_start_an_actions_command(self):  # AC 6
        body = "print('::error::x')\nprint('  ::error::x')\nprint('##[error]x')\nprint('a\\r::error::x')\nsys.exit(1)\n"
        for way, r in self.ways(self.fix(body)).items():
            with self.subTest(way=way):
                self.assertNotRegex(r.stderr, r"(?m)^\s*::|##\[|\r")
                self.assertIn("| ::error::x", r.stderr)

    def test_the_rest_stays_as_it_was(self):  # AC 7
        cmd = self.fix("print('SAID-THIS')\nsys.exit(1)\n")
        self.amend_trailers(self.trailer_args(teeth=cmd))
        r = self.jig(*PR, "--json")
        self.assertEqual((r.returncode, json.loads(r.stdout)["code"], json.loads(r.stdout)["detail"]),
                         (1, "TEETH_HEAD_NOT_GREEN", "the test is not green on HEAD (assertion)"))
        self.assertNotIn("SAID-THIS", r.stdout)
        self.assertIn("SAID-THIS", r.stderr)
        # as the hooks call it, without a stream to write to; the Stop hook runs no test at all (test_teeth_trust.py)
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err), self.assertRaises(Block) as cm:
            check(self.dir, "pr", "main")
        self.assertEqual((cm.exception.code, out.getvalue(), err.getvalue()), ("TEETH_HEAD_NOT_GREEN", "", ""))

    def test_output_that_is_not_utf8(self):  # AC 8
        body = "sys.stdout.buffer.write(b'caf\\xe9 \\xff\\n')\nsys.exit(1)\n"
        for env in ({}, {"LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}):
            r = self.jig("teeth", "--", *self.fix(body), env=env)
            self.assertBlocked(r, "TEETH_HEAD_NOT_GREEN")
            self.assertRegex(r.stderr, r"\| caf\S+ \S+\n")
            self.g("reset", "-q", "--soft", "HEAD~1")

    def test_a_real_runner(self):
        self.commit_fix()
        r = self.jig("teeth", "--", *REAL)
        self.assertTrue(any("AssertionError" in ln for ln in self.blocks(r)["base"]), r.stderr)


if __name__ == "__main__":
    unittest.main()
