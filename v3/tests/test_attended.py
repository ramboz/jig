"""Spec 151-01 and 151-02: with a user present the Stop hook blocks only on a committed secret, and the agent asks once."""
import json
import re
import unittest
from pathlib import Path

from support import UNATTENDED, V3, VACUOUS, Repo, payload

AWS = "AKI" + "A" + "QWERTYUIOP5678ABCD"  # assembled so this file holds no secret literal
SECRET_END = "Fix this, then finish (see the fix, build and review skills)."


class QuietStop(Repo):
    def setUp(self):
        super().setUp()
        self.g("config", "jig.enforce", "true")

    def stop(self, env=None, **kw):
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, **kw), env=env)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return json.loads(r.stdout) if r.stdout else None

    def assertQuiet(self, code, starts=(False, True)):
        """Quiet with a user present, also in a loop; the same work is blocked with none (AC 1, 4, 5)."""
        self.assertIsNone(self.stop())
        self.assertIsNone(self.stop(stop_hook_active=True))
        for start in starts:  # the same session, then one a dispatcher starts later
            if start:
                self.jig("hook", "session-start", stdin=payload(cwd=self.dir, session_id="later"), env=UNATTENDED)
            self.assertIn(code, (self.stop(UNATTENDED, session_id="later") or {}).get("reason", ""))

    def test_no_trailer(self):
        self.commit_fix()
        self.assertQuiet("NO_SUBJECT")

    def test_no_teeth(self):
        self.good_fix(teeth=None, review=None)
        self.assertQuiet("TEETH_MISSING")

    def test_teeth_that_prove_nothing(self):  # B-unattended-stop-runs-trailer-command: no hook runs the test; --turn does
        self.good_fix(teeth=VACUOUS)
        self.assertIsNone(self.stop())
        self.assertIn("was not run here", self.stop(UNATTENDED)["systemMessage"])
        self.assertBlocked(self.jig("check", "--turn"), "TEETH_VACUOUS")

    def test_teeth_that_name_no_changed_test(self):  # found without running anything, so the strict hook still blocks
        self.good_fix(teeth=["python3", "-m", "unittest", "other_test"])
        self.assertQuiet("TEETH_VACUOUS")

    def test_no_review(self):
        self.good_fix(review=None)
        self.assertQuiet("REVIEW_MISSING")

    def test_a_failed_review(self):
        self.good_fix(review="fail")
        self.assertQuiet("REVIEW_VERDICT")

    def test_a_stale_review(self):
        self.good_fix()
        self.write("mod.py", "def add(a, b):\n    return b + a\n")
        self.g("commit", "-qam", "refactor: swap")
        self.assertQuiet("REVIEW_STALE")

    def test_uncommitted_code(self):
        self.write("mod.py", "x = 1\n")
        self.assertQuiet("UNCOMMITTED")

    def test_no_base(self):
        self.g("checkout", "-q", "main")
        self.commit_fix()
        self.assertQuiet("NO_BASE", starts=(False,))
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir), env=UNATTENDED)
        self.assertEqual(self.pinned(), self.sha())  # the exception in AC 5: a new session starts its base here
        self.assertIsNone(self.stop(UNATTENDED))

    def test_a_new_session_is_quiet_too(self):
        self.good_fix(review=None)
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.assertIsNone(self.stop())

    def test_it_runs_no_test_command(self):  # AC 2
        mark = Path(self.dir, ".git", "ran")
        self.good_fix(teeth=["sh", "-c", f"touch {mark}; python3 -m unittest test_mod.TestAdd"])
        self.assertIsNone(self.stop())
        self.assertFalse(mark.exists())
        self.assertIn("`jig check --pr` runs it", self.stop(UNATTENDED)["systemMessage"])  # nor does the strict one, which says so
        self.assertFalse(mark.exists())  # B-unattended-stop-runs-trailer-command
        self.assertEqual(self.jig("check", "--pr", "--base-ref", "main").returncode, 0)
        self.assertTrue(mark.exists())  # CI does, so the mark works

    def test_a_committed_secret_blocks_every_stop(self):  # AC 3
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        for enforce in ("true", "false"):
            self.g("config", "jig.enforce", enforce)
            for active in (False, True, True, True, True, False):
                out = self.stop(stop_hook_active=active)
                self.assertEqual(out["decision"], "block")
                self.assertIn("SECRET_COMMITTED", out["reason"])
                self.assertTrue(out["reason"].endswith(SECRET_END), out["reason"])

    def test_a_secret_behind_uncommitted_code_still_blocks(self):
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        self.write("mod.py", "x = 1\n")
        self.assertIn("SECRET_COMMITTED", self.stop()["reason"])

    def test_the_approval_variable_still_lets_a_secret_through(self):
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        self.assertIsNone(self.stop({"JIG_SECRET_SCAN_APPROVED": "1"}))
        self.assertIsNotNone(self.stop())

    def test_a_turn_that_ends_on_a_question_is_not_interrupted(self):  # spec 152-03
        self.good_fix(review=None)
        for text in ("Which of the two layouts do you prefer?", "I need a decision before I go on."):
            r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, last_assistant_message=text))
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_jig_check_is_as_strict_as_before(self):  # AC 6
        self.good_fix(review=None)
        self.assertIsNone(self.stop())
        for args in (("--turn",), ("--pr", "--base-ref", "main")):
            self.assertBlocked(self.jig("check", *args), "REVIEW_MISSING")


class NotAdopted(Repo):
    """Spec 151-04: the plugin is installed for every project, its rules are not."""

    def context(self, env=None):
        r = self.jig("hook", "session-start", stdin=payload(cwd=self.dir), env=env)
        out = json.loads(r.stdout)
        self.assertEqual(out["additionalContext"], out["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("{{", out["additionalContext"])
        return re.sub(r"\s+", " ", out["additionalContext"])

    def test_no_rules_and_no_question(self):  # AC 1, 2, 7
        text = self.context()
        self.assertIn("has not adopted jig", text)
        for words in ("Before you call work done", "Two rules", "check --turn", "Jig-Review:", "review now"):
            self.assertNotIn(words, text)
        self.assertIn("do not bring jig up", text)
        self.assertIn("do not use its skills", text)
        self.assertEqual(self.pinned(), self.root)

    def test_the_way_in_when_the_user_asks(self):  # AC 3
        text = self.context()
        index = re.search(r"read `([^`]+index\.md)`", text)[1]
        self.assertIn("Before you call work done", Path(index).read_text())
        self.assertIn(f"python3 {V3 / 'plugin' / 'bin' / 'jig'}", text)
        self.assertIn("`adopt` skill", text)

    def test_the_guardrails_are_still_named(self):  # AC 4
        text = self.context()
        for words in ("secrets", "orce-push", "reset --hard", "clean -f", "rm -" "rf", "docs/conventions.md"):
            self.assertIn(words, text)

    def test_each_sign_of_adoption_brings_the_rules(self):  # AC 5
        def workflow():
            self.write(".github/workflows/jig-check.yml", "name: jig\n")

        def trailer():
            self.write("mod.py", "x = 1\n")
            self.g("commit", "-qam", "fix: add\n\nJig-Bug: B1")
        for sign in (workflow, lambda: self.g("config", "jig.enforce", "true"), trailer):
            with self.subTest(sign=sign):
                self.assertNotIn("Before you call work done", self.context())
                sign()
                self.assertIn("Before you call work done", self.context())
                self.g("config", "jig.enforce", "false")
                Path(self.dir, ".github/workflows/jig-check.yml").unlink(missing_ok=True)

    def test_an_unattended_run_gets_the_rules(self):  # AC 6
        self.assertIn("Two rules", self.context(UNATTENDED))


class AskOnce(unittest.TestCase):
    """What the agent is told (spec 151-02)."""

    def setUp(self):
        flat = lambda p: re.sub(r"\s+", " ", p.read_text())  # noqa: E731
        self.index = flat(V3 / "plugin" / "index.md")
        self.skills = {s: flat(V3 / "plugin" / "skills" / s / "SKILL.md") for s in ("build", "fix", "review")}
        self.ask = self.index.split("## Before you call work done", 1)[-1].split(" ## ", 1)[0]

    def test_check_then_one_question(self):  # AC 1
        for words in ("open a PR", "check --turn`", "ask the user one question that covers every gap"):
            self.assertIn(words, self.ask)

    def test_plain_words_and_a_choice(self):  # AC 2
        self.assertIn("no reason codes or trailer names", self.ask)
        example = re.search(r'"([^"]+\?)"', self.ask)[1]
        self.assertRegex(example, r"review now")
        self.assertRegex(example, r"try it first")
        self.assertNotRegex(example, r"[A-Z]{2,}_|Jig-")

    def test_the_answer_settles_it(self):  # AC 3, 4
        for words in ("already told you", "only if the gaps change", "PR description"):
            self.assertIn(words, self.ask)

    def test_one_question_at_a_time(self):  # spec 152-03
        for words in ("ends on another question or a choice for the user, ask only that", "until that work is otherwise finished"):
            self.assertIn(words, self.ask)

    def test_what_is_fixed_and_not_asked(self):  # AC 5
        fix = self.ask.split("Fix these, do not ask", 1)[1]
        for words in ("committed secret", "does not prove the fix", "failed review"):
            self.assertIn(words, fix)

    def test_the_skills_send_to_the_question(self):  # AC 6
        for name, text in self.skills.items():
            with self.subTest(skill=name):
                self.assertIn('"Before you call work done"', text)
                self.assertNotRegex(text, r"You are done (with a slice )?only when `?(<jig>|jig) check --turn`? prints `jig check: ok`\.")
        self.assertIn("leave the slice `ready`, unless they say to mark it done", self.skills["build"])


if __name__ == "__main__":
    unittest.main()
