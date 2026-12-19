"""Spec 152-01: `jig check` lists every gap; a PR with gaps passes with a warning unless --strict (ADR-0085)."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

from support import UNATTENDED, V3, VACUOUS, Repo, jig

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

    def test_text_from_the_pr_cannot_add_a_command(self):
        self.good_fix(review=None, teeth=None, bug="B1%0A::error::owned")
        self.write("a\n::error::owned.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: x\n\nJig-Spec: 001-01%0D%0A::error::owned")
        r, _ = self.ci(GITHUB_ACTIONS="true")
        self.assertEqual([ln for ln in r.stderr.splitlines() + r.stdout.splitlines() if ln.startswith("::") and not ln.startswith("::warning ")], [])
        warning = next(ln for ln in r.stderr.splitlines() if ln.startswith("::warning "))
        self.assertNotIn("owned", warning)


class Words(unittest.TestCase):
    def test_every_gap_has_plain_words_and_refusals_have_none(self):
        sys.path.insert(0, str(V3 / "plugin"))
        from jig.reasons import GAPS, REASONS
        self.assertEqual(set(REASONS) - set(GAPS), {"SECRET_COMMITTED", "TEETH_VACUOUS", "TEETH_ALREADY_FIXED",
                                                   "TEETH_HEAD_NOT_GREEN", "REVIEW_VERDICT"})

    def test_docs_name_strict(self):  # AC 10
        for p in ("ci/jig-check.yml", "ci/README.md", "README.md", "plugin/skills/adopt/SKILL.md"):
            with self.subTest(p=p):
                self.assertIn("--strict", (V3 / p).read_text())


if __name__ == "__main__":
    unittest.main()
