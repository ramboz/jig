"""Spec 152-01: `jig check` lists every gap; a PR with gaps passes with a warning unless --strict (ADR-0085)."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

from support import FIXED_SRC, UNATTENDED, V3, VACUOUS, Repo, clean_env, jig

AWS = "AKI" + "A" + "QWERTYUIOP5678ABCD"  # assembled so this file holds no secret literal
PR = ("check", "--pr", "--base-ref", "main")


class GapRepo(Repo):
    def soft(self, *extra, env=None, args=PR):
        """What CI runs without --strict. The shared helper adds --strict to every --pr, so it is not used here."""
        return jig(self.dir, *args, *extra, env=env, strict=False)

    def codes(self, r):
        return [ln.split()[3].rstrip(":") for ln in r.stderr.splitlines() if ln.startswith("jig check: GAP ")]

    def assertGaps(self, r, *codes):
        self.assertEqual((r.returncode, self.codes(r)), (0, list(codes)), r.stdout + r.stderr)
        self.assertNotIn("jig check: ok", r.stdout + r.stderr)
        self.assertIn(f"{len(codes)} gap", r.stdout)


class Gaps(GapRepo):
    def test_a_pr_with_gaps_passes_and_names_each(self):  # AC 1
        self.good_fix(teeth=None, review=None)
        self.assertGaps(self.soft(), "TEETH_MISSING", "REVIEW_MISSING")

    def test_one_gap(self):
        self.good_fix(review=None)
        self.assertGaps(self.soft(), "REVIEW_MISSING")

    def test_no_subject_is_a_gap_and_so_is_its_missing_review(self):
        self.commit_fix()
        self.assertGaps(self.soft(), "NO_SUBJECT", "REVIEW_MISSING")

    def test_proven_work_still_says_ok(self):
        self.good_fix()
        for extra in ((), ("--strict",)):
            r = self.soft(*extra)
            self.assertEqual((r.returncode, r.stdout), (0, "jig check: ok\n"), r.stderr)

    def test_strict_stops_at_the_first_gap(self):  # AC 2
        self.good_fix(teeth=None, review=None)
        r = self.soft("--strict")
        self.assertBlocked(r, "TEETH_MISSING")
        self.assertNotIn("REVIEW_MISSING", r.stderr)

    def test_an_unattended_run_is_strict(self):  # AC 3
        self.good_fix(review=None)
        self.assertBlocked(self.soft(env=UNATTENDED), "REVIEW_MISSING")

    def test_refused_without_strict(self):  # AC 4
        for kw, code in (({"teeth": VACUOUS}, "TEETH_VACUOUS"), ({"review": "fail"}, "REVIEW_VERDICT")):
            with self.subTest(code=code):
                self.g("checkout", "-q", "-B", "fix", "main")
                self.good_fix(**kw)
                self.assertBlocked(self.soft(), code)

    def test_a_test_that_fails_with_the_fix_is_refused(self):  # AC 4
        self.good_fix()
        self.write("mod.py", "def add(a, b):\n    return a * b\n")
        self.g("commit", "-qam", "fix: break it again")
        self.assertBlocked(self.soft(), "TEETH_HEAD_NOT_GREEN")

    def test_a_gap_does_not_hide_a_refusal(self):  # AC 4: each of these gaps came first, and ended the check
        for kw in ({"teeth": None}, {"teeth": None, "bug": None}):
            with self.subTest(kw=kw):
                self.g("checkout", "-q", "-B", "fix", "main")
                self.good_fix(review="fail", **kw)
                r = self.soft()
                self.assertBlocked(r, "REVIEW_VERDICT")
                self.assertEqual(self.codes(r), ["NO_SUBJECT" if "bug" in kw else "TEETH_MISSING"])  # and it is still named

    def test_a_gap_in_one_bug_does_not_hide_a_false_claim_in_another(self):  # AC 4
        self.good_fix(teeth=VACUOUS, review=None)
        self.write("other.py", "y = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "fix: other\n\nJig-Bug: B2")
        self.assertBlocked(self.soft(), "TEETH_VACUOUS")

    def test_a_secret_is_refused(self):  # AC 4
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.good_fix(review=None)
        self.assertBlocked(self.soft(), "SECRET_COMMITTED")

    def test_no_base_is_refused(self):  # AC 5: nothing was scanned
        self.good_fix()
        self.g("branch", "-m", "main", "elsewhere")
        self.g("checkout", "-q", "--orphan", "alone")
        self.g("commit", "-qm", "alone")
        for args in (("check", "--pr"), ("check", "--pr", "--base-ref", "gone")):
            with self.subTest(args=args):
                self.assertBlocked(self.soft(args=args), "NO_BASE")

    def test_only_the_own_pushed_copy_to_compare_with_is_refused(self):  # AC 5: what was pushed was not scanned
        origin = self.dir + "-origin"
        self.addCleanup(shutil.rmtree, origin, True)
        self.g("init", "-q", "--bare", origin)
        self.g("remote", "add", "origin", origin)
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.good_fix(teeth=VACUOUS, review="fail")
        self.g("push", "-q", "-u", "origin", "fix")
        self.g("branch", "-D", "main")
        self.assertBlocked(self.soft(args=("check", "--pr")), "NO_BASE")
        out = json.loads(self.soft("--json", args=("check", "--pr")).stdout)
        self.assertEqual((out["code"], out["gaps"]), ("NO_BASE", []))  # nobody may accept it here

    def legs(self, base, head):
        """Teeth whose test exits as told on the base, where mod.py subtracts, and on HEAD."""
        self.g("checkout", "-q", "-B", "fix", "main")
        self.write("mod.py", FIXED_SRC)
        self.write("test_legs.py", "import sys\nimport mod\n"
                   f"end = {head!r} if mod.add(1, 1) == 2 else {base!r}\n"
                   "print(end[1])\nsys.exit(end[0])\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "fix: add")
        self.amend_trailers(self.trailer_args(teeth=["python3", "test_legs.py"]))

    def test_a_leg_that_could_not_run_does_not_hide_a_false_claim(self):  # AC 4
        ok, red, env, imp, none = (0, ""), (1, "AssertionError"), (3, ""), (1, "ImportError"), (5, "no tests ran")
        for base, head, code in ((imp, red, "TEETH_HEAD_NOT_GREEN"), (env, red, "TEETH_HEAD_NOT_GREEN"),
                                 (none, red, "TEETH_HEAD_NOT_GREEN"),
                                 # it ran on the base, so HEAD must pass: no guess about the status or the output
                                 *((red, head, "TEETH_HEAD_NOT_GREEN") for head in (
                                     env, none, (255, ""), (137, ""), (1, "python3: No module named tool"), (1, "collected 0 items"))),
                                 (ok, env, "TEETH_VACUOUS"), (ok, none, "TEETH_VACUOUS")):
            with self.subTest(base=base, head=head):
                self.legs(base, head)
                self.assertBlocked(self.soft(), code)
                self.assertEqual(self.soft("--strict").returncode, 1)
        for base, head, code in ((imp, ok, "TEETH_COLLECTION_ERROR"), (env, ok, "TEETH_ENV"), (env, env, "TEETH_ENV"), (none, ok, "TEETH_NO_TESTS")):
            with self.subTest(base=base, head=head):
                self.legs(base, head)
                self.assertGaps(self.soft(), code)

    def test_already_fixed_on_the_base_branch_is_refused_though_the_old_base_could_not_run(self):  # AC 4
        self.legs((1, "ImportError"), (0, ""))
        self.g("checkout", "-q", "main")
        self.write("mod.py", FIXED_SRC)
        self.g("commit", "-qam", "fix: the same, landed first")
        self.g("checkout", "-q", "fix")
        self.assertBlocked(self.soft(), "TEETH_ALREADY_FIXED")

    def test_a_fix_parent_that_cannot_run_does_not_hide_a_red_head(self):  # AC 4
        self.g("checkout", "-q", "-B", "fix", "main")
        Path(self.dir, "real").mkdir()
        Path(self.dir, "tests").symlink_to("real")
        self.write("newmod.py", "def two():\n    return 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: new module")
        Path(self.dir, "tests").unlink()
        self.write("newmod.py", "def two():\n    return 3\n")  # still wrong
        self.write("tests/test_newmod.py", "import sys, unittest\nsys.path.insert(0, '.')\nimport newmod\n"
                   "class T(unittest.TestCase):\n    def test(self):\n        self.assertEqual(newmod.two(), 2)\nunittest.main()\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "fix: two")
        self.amend_trailers(self.trailer_args(teeth=["python3", "tests/test_newmod.py"]))
        r = self.soft()
        self.assertBlocked(r, "TEETH_HEAD_NOT_GREEN")
        self.assertIn("test on fix parent", r.stderr)

    def test_the_message_says_when_head_cannot_be_imported_either(self):
        self.legs((1, "ImportError"), (1, "SyntaxError\nImportError"))
        self.assertIn("HEAD", self.soft().stderr.split("GAP TEETH_COLLECTION_ERROR", 1)[1].splitlines()[0])

    def test_a_failed_review_is_refused_when_its_line_is_malformed_too(self):  # AC 4
        self.good_fix(review=None)
        self.amend_trailers(["Jig-Review: fail"])
        self.assertBlocked(self.soft(), "REVIEW_VERDICT")
        self.assertBlocked(self.soft("--strict"), "TRAILER_MALFORMED")  # AC 2

    def test_turn_names_every_gap_and_fails(self):  # AC 6
        self.good_fix(teeth=None, review=None)
        self.write("mod.py", "x = 1\n")
        r = self.jig("check", "--turn")
        for code in ("UNCOMMITTED", "TEETH_MISSING", "REVIEW_MISSING"):
            self.assertBlocked(r, code)
        self.assertEqual(r.stdout, "")
        self.assertEqual(self.jig("check", "--turn", "--strict").stderr.count("BLOCK"), 1)

    def test_the_note_about_the_base_is_given_once(self):
        self.g("config", "jig.enforce", "true")
        self.jig("hook", "session-start", stdin="{}")
        self.g("checkout", "-q", "main")
        self.write("theirs.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "theirs")
        self.g("checkout", "-q", "-b", "next")
        r = self.jig("check", "--turn")
        self.assertEqual((r.stderr.count("BLOCK"), r.stderr.count("the base was set on")), (2, 1), r.stderr)

    def test_json(self):  # AC 7
        self.good_fix(teeth=None, review=None)
        r = self.soft("--json")
        d = json.loads(r.stdout)
        self.assertEqual((r.returncode, d["version"], d["ok"]), (0, 1, True))
        self.assertEqual([(g["code"], g["kind"]) for g in d["gaps"]],
                         [("TEETH_MISSING", "substantive"), ("REVIEW_MISSING", "substantive")])
        self.assertIn("B1", d["gaps"][0]["detail"])
        self.assertNotIn("code", d)
        for args, n in ((("check", "--turn", "--json"), 2), ((*PR, "--strict", "--json"), 1)):
            with self.subTest(args=args):
                r = self.soft(args=args)
                d = json.loads(r.stdout)
                self.assertEqual((r.returncode, d["ok"], d["code"], len(d["gaps"])), (1, False, "TEETH_MISSING", n))
                self.assertEqual({k: d[k] for k in ("code", "kind", "detail")}, d["gaps"][0])

    def test_json_for_a_refusal_keeps_the_gaps_found_before_it(self):  # AC 7
        self.good_fix(teeth=None, review="fail")
        d = json.loads(self.soft("--json").stdout)
        self.assertEqual((d["ok"], d["code"], [g["code"] for g in d["gaps"]]), (False, "REVIEW_VERDICT", ["TEETH_MISSING"]))


class GitHubActions(GapRepo):  # AC 8
    def ci(self, *extra, **env):
        summary = Path(self.dir + "-summary")
        self.addCleanup(summary.unlink, missing_ok=True)
        r = self.soft(*extra, env={"GITHUB_STEP_SUMMARY": str(summary), **env})
        return r, summary.read_text() if summary.exists() else ""

    def test_gaps_reach_the_summary_in_plain_words(self):
        self.good_fix(teeth=None, review=None)
        for extra in ((), ("--json",)):
            with self.subTest(extra=extra):
                r, text = self.ci(*extra, GITHUB_ACTIONS="true")
                self.assertIn("Nobody has reviewed this", text)
                self.assertIn("No test proves the fix", text)
                self.assertNotIn("REVIEW_MISSING", text)
                self.assertEqual(sum(ln.startswith("::warning") for ln in r.stderr.splitlines()), 1)
                self.assertNotIn("::warning", r.stdout)

    def test_gaps_next_to_a_refusal_reach_the_summary_too(self):
        self.good_fix(teeth=None, review="fail")
        r, text = self.ci(GITHUB_ACTIONS="true")
        self.assertBlocked(r, "REVIEW_VERDICT")
        self.assertIn("No test proves the fix", text)
        self.assertNotIn("not fail", text + r.stderr)
        self.assertEqual(r.stderr.count("::warning"), 1)

    def test_a_crash_cannot_add_a_command_either(self):
        p = Path(self.dir, "docs/specs/001-x/slice-01-##[error]owned.md")
        p.parent.mkdir(parents=True)
        p.symlink_to("gone")
        r = self.jig("lint", "docs/specs")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Traceback", r.stderr)
        self.assertNoCommand(r)

    def test_a_crash_message_with_line_breaks_cannot_add_a_command(self):
        code = (f"import sys; sys.path.insert(0, {str(V3 / 'plugin')!r}); from jig.progress import crash; sys.excepthook = crash\n"
                "%s\ntry:\n    compile('x = (', 'a\\n  ::error::owned.py', 'exec')\n"
                "except SyntaxError as e:\n    raise ValueError('b\\n::error::owned\\r::error::owned') from e\n")
        r = subprocess.run([sys.executable, "-c", code % ""], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr.count("\n: :error::owned")), (1, 2), r.stderr)  # the file name's and the message's
        self.assertNoCommand(r)
        r = subprocess.run([sys.executable, "-c", code % "sys.stderr = None"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (1, "", ""))  # no stderr: not on stdout either

    def test_a_test_file_that_cannot_be_placed_is_a_gap_not_a_crash(self):
        self.g("checkout", "-q", "main")
        self.write("tests", "a file here\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "a file named tests")
        self.g("checkout", "-q", "-B", "fix", "main")
        Path(self.dir, "tests").unlink()
        self.write("tests/##[error]owned/test_a.py", "x = 1\n")
        self.good_fix()
        r, _ = self.ci(GITHUB_ACTIONS="true")
        self.assertGaps(r, "TEETH_ENV")
        self.assertNoCommand(r)

    def test_lint_cannot_add_a_command_either(self):
        self.write("docs/specs/001-x/slice-01-a.md", "---\nstatus: '##[error]owned'\n---\n\n## Slice 001-01\n")
        r = self.jig("lint", "docs/specs")
        self.assertEqual(r.returncode, 1)
        self.assertNoCommand(r)

    def test_a_reader_that_left_does_not_change_the_result(self):
        self.good_fix(review=None)
        r = subprocess.run(["bash", "-c", f"'{sys.executable}' -u '{V3}/plugin/bin/jig' check --pr --base-ref main 2>&1 | head -1; exit ${{PIPESTATUS[0]}}"],
                           cwd=self.dir, env=clean_env({"GITHUB_ACTIONS": "true"}), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_nothing_is_written_without_gaps_or_outside_actions(self):
        self.good_fix()
        r, text = self.ci(GITHUB_ACTIONS="true")
        self.assertEqual((text, "::warning" in r.stderr), ("", False))
        self.g("checkout", "-q", "-B", "fix", "main")
        self.good_fix(review=None)
        r, text = self.ci()
        self.assertEqual((r.returncode, text, "::warning" in r.stderr), (0, "", False))

    def test_an_unwritable_summary_does_not_change_the_result(self):
        self.good_fix(review=None)
        self.assertGaps(self.soft(env={"GITHUB_ACTIONS": "true", "GITHUB_STEP_SUMMARY": "/nonexistent/x"}), "REVIEW_MISSING")

    def assertNoCommand(self, r):
        self.assertIn("owned", r.stdout + r.stderr)  # the text is printed, so this checks something
        for ln in (r.stdout + r.stderr).splitlines():
            if not ln.startswith("::warning title=jig check::"):
                self.assertFalse(ln.lstrip().startswith("::") or "##[" in ln, ln)  # the runner's two command forms
            else:
                self.assertNotIn("owned", ln)

    def test_text_from_the_pr_cannot_add_a_command(self):
        self.good_fix(review=None, teeth=None, bug="B1##[error]owned")
        for extra in ((), ("--json",)):
            self.assertNoCommand(self.ci(*extra, GITHUB_ACTIONS="true")[0])
        self.assertIn("##[error]owned", json.loads(self.soft("--json").stdout)["gaps"][0]["detail"])  # escaped, not changed

    def test_a_file_name_cannot_add_a_command(self):
        self.g("checkout", "-q", "main")
        Path(self.dir, "real").mkdir()
        Path(self.dir, "tests").symlink_to("real")
        self.g("add", "-A")
        self.g("commit", "-qm", "a symlink")
        self.g("checkout", "-q", "-B", "fix", "main")
        Path(self.dir, "tests").unlink()
        self.write("tests/a\n::error::owned.py", "x = 1\n")  # the base leg cannot place it, and names it
        self.good_fix(review=None)
        r, _ = self.ci(GITHUB_ACTIONS="true")
        self.assertNoCommand(r)
        self.write("a\n::error::owned.env", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        r, _ = self.ci(GITHUB_ACTIONS="true")
        self.assertBlocked(r, "SECRET_COMMITTED")
        self.assertNoCommand(r)


class Words(unittest.TestCase):
    def test_every_gap_has_plain_words_and_refusals_have_none(self):
        sys.path.insert(0, str(V3 / "plugin"))
        from jig.reasons import GAPS, REASONS
        self.assertEqual(set(REASONS) - set(GAPS), {"SECRET_COMMITTED", "TEETH_VACUOUS", "TEETH_ALREADY_FIXED",
                                                   "TEETH_HEAD_NOT_GREEN", "REVIEW_VERDICT", "PROJECTS_INVALID"})

    def test_docs_say_gaps_warn_and_how_to_refuse_them(self):  # AC 10
        for p in ("ci/jig-check.yml", "ci/README.md", "README.md", "plugin/skills/adopt/SKILL.md"):
            with self.subTest(p=p):
                text = (V3 / p).read_text()
                self.assertIn("--strict", text)
                self.assertRegex(text, r"missing\s+(#\s+)?review[^.]*warn|warn[^.]*\.?[^.]*--strict|a\s+warning\s+in\s+the\s+job\s+summary")


if __name__ == "__main__":
    unittest.main()
