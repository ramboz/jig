"""Spec 138-01 and ADR-0085: in an unattended run (PEGBOARD_UNATTENDED=1) no hook message asks for the user,
and every refusal names a next step the agent can take alone."""
import json
import re
import sys
from pathlib import Path

from support import V3, VACUOUS, Repo, payload

sys.path.insert(0, str(V3 / "plugin"))
from jig import hook  # noqa: E402
from jig.reasons import REASONS  # noqa: E402

AWS = "AKI" + "A" + "QWERTYUIOP5678ABCD"  # assembled so this file holds no secret literal

ASK = re.compile(r"ask (?:the )?(?:user|owner)", re.I)
ON = {"PEGBOARD_UNATTENDED": "1"}
# The attended wording, pinned so the unattended branch cannot drift it (AC 5).
DESTRUCTIVE = ("Blocked destructive command (force-push, hard reset, git clean -f, recursive force delete). "
               "Ask the owner.")


class Unattended(Repo):
    def stop(self, active, env=None):
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=active), env=env)
        self.assertEqual(r.returncode, 0)
        return json.loads(r.stdout) if r.stdout else None

    def loop(self, env):
        """First block, repeat message, then (reason changes) blocks until the release."""
        self.g("config", "jig.enforce", "true")
        self.commit_fix()
        outs = [self.stop(False, env)]
        self.assertIsNone(self.stop(True, env))  # nothing changed: silent (GH-287)
        self.g("commit", "-q", "--amend", "-m", "fix: add, reworded")
        outs.append(self.stop(True, env))
        Path(self.dir, ".git", "jig-stop-state.json").write_text(json.dumps({"count": 3, "reason": "OTHER"}))
        outs.append(self.stop(True, env))  # 4th consecutive: the release
        return outs

    def text(self, out):
        return (out or {}).get("reason") or (out or {}).get("systemMessage") or ""

    def test_the_name_lives_in_one_constant(self):  # AC 1
        hits = [(p, s.count("PEGBOARD_UNATTENDED")) for p in (V3 / "plugin").rglob("*")
                if p.is_file() and p.suffix in (".py", ".md", ".json", "") and "__pycache__" not in p.parts
                for s in [p.read_text(errors="replace")] if "PEGBOARD_UNATTENDED" in s]
        self.assertEqual([(p.name, n) for p, n in hits], [("hook.py", 1)])

    def test_no_stop_message_asks_for_the_user(self):  # AC 2, 6; AC 3 as ADR-0085 changed it
        first, repeat, release = self.loop(ON)
        self.assertEqual(first["decision"], "block")
        self.assertNotIn("decision", repeat)
        self.assertNotIn("decision", release)
        self.assertIn("letting this stop", release["systemMessage"])
        for out in (first, repeat):
            t = self.text(out)
            self.assertNotRegex(t, ASK)
            for words in ("hand off", "commit what you have", "leave it on this branch", "do not mark a slice done", "and stop"):
                self.assertIn(words, t)
        self.assertNotRegex(self.text(release), ASK)

    def test_a_missing_review_sends_the_agent_to_launch_one(self):  # ADR-0085: it was required and forbidden at once
        self.good_fix(review=None)
        reason = self.stop(False, ON)["reason"]
        self.assertIn("REVIEW_MISSING", reason)
        self.assertNotRegex(reason, re.compile(r"do not launch", re.I))
        self.assertIn("launch a fresh reviewer", reason)
        self.assertIn("at most two reviews", reason)
        self.assertIn("hand off", reason)

    def test_a_stale_review_sends_the_agent_to_launch_one(self):
        self.good_fix()
        self.write("mod.py", "def add(a, b):\n    return b + a\n")
        self.g("commit", "-qam", "refactor: swap")
        reason = self.stop(False, ON)["reason"]
        self.assertIn("REVIEW_STALE", reason)
        self.assertIn("launch a fresh reviewer", reason)

    def test_every_reason_has_a_next_step(self):
        self.assertEqual(set(hook.NEXT_STEP), set(REASONS) - {"SECRET_COMMITTED"})  # that block says how to rewrite
        for code in hook.NEXT_STEP:
            with self.subTest(code=code):
                self.assertNotRegex(hook.next_step(code), ASK)
                self.assertIn("hand off", hook.next_step(code))

    def test_a_bug_already_gone_is_handed_off_not_forced_red(self):  # the fix skill: "never just to get a red"
        self.good_fix(teeth=VACUOUS)
        reason = self.jig("check", "--turn", env=ON).stderr  # the stop hook runs no test (B-unattended-stop-runs-trailer-command)
        self.assertIn("TEETH_VACUOUS", reason)
        self.assertIn("never force a red", reason)
        self.assertIn("already gone on the base", reason)

    def test_each_step_says_the_thing_that_clears_it(self):
        for code, words in {"REVIEW_VERDICT": "fix what the reviewer found", "TEETH_MISSING": "run `jig teeth --",
                            "TEETH_COLLECTION_ERROR": "`jig check --pr`", "TEETH_HEAD_NOT_GREEN": "finish the fix",
                            "TEETH_ENV": "test command", "TEETH_ALREADY_FIXED": "rebase", "SLICE_ALREADY_DONE": "rebase",
                            "NO_SUBJECT": "not a `Jig-Trivial`", "UNCOMMITTED": "commit your changes", "NO_BASE": "jig base",
                            "TRAILER_MALFORMED": "commit message", "WORKSPACE_MISSING": "JIG_WORKSPACE",
                            "PROJECTS_INVALID": ".jig/projects"}.items():
            with self.subTest(code=code):
                self.assertIn(words, hook.NEXT_STEP[code])
        for code in ("REVIEW_MISSING", "REVIEW_STALE", "REVIEW_COVERS"):
            self.assertIn("no longer covers the work", hook.NEXT_STEP[code])

    def test_the_advice_for_branch_new_code_leads_to_ok(self):
        """Do only what each message says, from the first refusal to a passing PR check."""
        self.write("newmod.py", "def add(a, b):\n    return a - b\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: newmod")
        self.write("newmod.py", "def add(a, b):\n    return a + b\n")
        self.write("test_newmod.py", "import unittest\nimport newmod\n\n\nclass T(unittest.TestCase):\n"
                   "    def test_add(self):\n        self.assertEqual(newmod.add(2, 3), 5)\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "fix: add\n\nJig-Bug: B1")
        cmd = "python3 -m unittest test_newmod"
        r = self.jig("teeth", "--base", "main", "--", *cmd.split(), env=ON)
        self.assertBlocked(r, "TEETH_COLLECTION_ERROR")
        line = re.search(r"`(Jig-Teeth: [^`]+)`", r.stderr)  # teeth prints no line here, so the advice must give its shape
        self.assertIsNotNone(line, r.stderr)
        self.amend_trailers([line[1].replace("<sha12>", self.root[:12]).replace("<command>", cmd)])
        r = self.jig("check", "--pr", "--base-ref", "main", env=ON)
        self.assertBlocked(r, "REVIEW_MISSING")
        self.assertIn("launch a fresh reviewer", r.stderr)
        self.amend_trailers([f"Jig-Review: pass tree:{self.tree()} opus covers:B1"])
        r = self.jig("check", "--pr", "--base-ref", "main", env=ON)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.g("config", "jig.enforce", "true")
        # --turn cannot prove this one, so its block may not call proven work a hand-off; the stop hook leaves it to CI
        self.assertIn("proven once it prints ok", self.jig("check", "--turn", env=ON).stderr)
        self.assertIn("`jig check --pr` runs it", self.stop(False, ON)["systemMessage"])

    def test_a_hand_off_takes_back_a_done_flip_and_leaves_the_criteria(self):
        self.assertIn("set it back if you did", hook.HAND_OFF)
        r = self.jig("hook", "session-start", stdin=payload(cwd=self.dir), env=ON)
        self.assertIn("never change an acceptance criterion", json.loads(r.stdout)["additionalContext"])

    def test_letting_go_does_not_also_ask_for_work(self):
        _, repeat, release = self.loop(ON)
        for out in (repeat, release):
            self.assertNotIn("Nothing to do now", out["systemMessage"])
            self.assertNotIn("act on it yourself", out["systemMessage"])

    def test_jig_check_names_the_step_only_when_unattended(self):
        self.good_fix(review=None)
        self.assertIn("launch a fresh reviewer", self.jig("check", "--turn", env=ON).stderr)
        self.assertNotIn("launch a fresh reviewer", self.jig("check", "--turn").stderr)

    def test_the_session_context_says_so_only_when_unattended(self):
        def context(env):
            r = self.jig("hook", "session-start", stdin=payload(cwd=self.dir), env=env)
            return json.loads(r.stdout)["additionalContext"]
        self.assertIn("No user is present in this run", context(ON))
        self.assertIn("launch a fresh reviewer yourself", context(ON))
        self.assertNotIn("o user is present", context({}))

    def test_a_committed_secret_still_blocks_and_does_not_ask(self):  # AC 2, 6
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        for active in (False, True, True, True, True):
            out = self.stop(active, {**ON, "JIG_BASE": self.root})
            self.assertEqual(out["decision"], "block")
            self.assertNotRegex(out["reason"], ASK)
            self.assertIn("say in your hand-off that the credential needs replacing", out["reason"])  # spec 151-03 AC 4

    def test_destructive_deny_leaves_it_for_the_owner(self):  # AC 4, 6
        body = payload(hook_event_name="PreToolUse", cwd=self.dir, tool_name="Bash",
                       tool_input={"command": "git push --force origin main"})
        r = self.jig("hook", "pre-tool-use", stdin=body, env=ON)
        self.assertEqual(r.returncode, 2)
        reason = json.loads(r.stdout)["permissionDecisionReason"]
        self.assertNotRegex(reason, ASK)
        self.assertIn("leave it for the owner", reason)

    def write_deny(self, path, env=None, tool="Write"):
        env = {**(env or {}), "JIG_SECRET_ALLOW_FILE": self.dir + "/owner-allow"}
        args = {"command": f"*** Begin Patch\n*** Update File: {path}\n+x\n*** End Patch"} if tool == "apply_patch" else \
            {"file_path": f"{self.dir}/{path}", "content": "x"}
        r = self.jig("hook", "pre-tool-use", stdin=payload(cwd=self.dir, tool_name=tool, tool_input=args), env=env)
        self.assertEqual(r.returncode, 2)
        return json.loads(r.stdout)["permissionDecisionReason"]

    def test_owner_files_are_left_for_the_owner(self):  # spec 151-03 AC 5, 7
        for tool in ("Write", "apply_patch"):
            for path in ("docs/conventions.md", "owner-allow"):
                with self.subTest(tool=tool, path=path):
                    attended, alone = self.write_deny(path, tool=tool), self.write_deny(path, ON, tool)
                    self.assertIn("leave it for the owner", alone)
                    self.assertNotIn("JIG_PROTECTED_APPROVED", alone)
                    self.assertNotIn("user is present", attended)
                    self.assertTrue(attended.endswith("Only the owner changes it (JIG_PROTECTED_APPROVED=1)." if "conv" in path
                                                      else "Only the owner approves a secret false positive."), attended)

    def test_the_missing_review_advice_leads_to_ok(self):  # spec 151-03 AC 6
        self.good_fix(review=None)
        reason = self.stop(False, ON)["reason"]
        self.assertIn("launch a fresh reviewer yourself with the `review` skill and record its verdict", reason)
        skill = (V3 / "plugin" / "skills" / "review" / "SKILL.md").read_text()
        line = re.search(r"^Jig-Review: pass tree:.*$", skill, re.M)[0]  # recorded as the skill gives it
        self.amend_trailers([line.replace("<git rev-parse HEAD^{tree}>", self.tree()).replace("<reviewer-name>", "opus").replace("<ids>", "B1")])
        self.assertNotIn("decision", self.stop(True, ON))  # only the note that CI runs the test
        r = self.jig("check", "--pr", "--base-ref", "main", env=ON)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_rebase_advice_leaves_nothing_to_review(self):  # spec 151-03 AC 2
        self.jig("base", "main")
        self.good_fix(review=None)
        self.g("checkout", "-q", "main")
        self.write("mod.py", "def add(a, b):\n    return a + b\n")  # the same bug, fixed another way
        self.g("commit", "-qam", "fix: add, elsewhere")
        self.g("checkout", "-q", "fix")
        r = self.jig("check", "--pr", "--base-ref", "main", env=ON)
        self.assertBlocked(r, "TEETH_ALREADY_FIXED")
        self.assertIn("rebase onto it", r.stderr)
        self.assertIn("`jig base <the base branch>`", r.stderr)
        self.g("rebase", "-q", "-X", "ours", "main")  # keeps what main has
        self.g("checkout", "-q", "main", "--", "mod.py")
        self.g("rm", "-qf", "test_mod.py")
        self.g("commit", "-q", "--amend", "--allow-empty", "-m", "chore: nothing left")
        self.jig("base", "main")
        self.assertIsNone(self.stop(False, ON))
        self.assertEqual(self.jig("check", "--turn", env=ON).returncode, 0)

    def test_a_fix_and_its_test_in_two_commits_go_in_one(self):  # spec 151-03 AC 1
        """The three ways `--pr` refuses them; each time the step, followed, leaves only the review."""
        apart, one = "if the fix and its test are in separate commits, put them in one", "put the fix and its test in one commit"
        body = "import unittest\nimport {0}\n\n\nclass T(unittest.TestCase):\n    def test_add(self):\n        self.assertEqual({0}.add(2, 3), 5)\n"
        bad, good = "def add(a, b):\n    return a - b\n", "def add(a, b):\n    return a + b\n"
        for name, tweak, both, code, step in (("mod", "", True, "TEETH_VACUOUS", apart), ("newmod", "# tidy\n", False, "TEETH_VACUOUS", apart),
                                              ("newmod", "", False, "TEETH_COLLECTION_ERROR", one)):
            with self.subTest(module=name, code=code):
                self.g("reset", "-q", "--hard", self.root)
                if name == "newmod":
                    self.write("newmod.py", bad)
                    self.g("add", "-A")
                    self.g("commit", "-qm", "feat: newmod")
                start = self.sha()
                trailers = f"\n\nJig-Bug: B1\nJig-Teeth: base:{self.root[:12]} cmd:python3 -m unittest test_{name}x"
                self.write(f"{name}.py", good)
                self.g("commit", "-qam", "fix: add" + (trailers if both else ""))
                self.write(f"{name}.py", good + tweak)
                self.write(f"test_{name}x.py", body.format(name))
                self.g("add", "-A")
                self.g("commit", "-qm", "test: add" + trailers)
                r = self.jig("check", "--pr", "--base-ref", "main", env=ON)
                self.assertBlocked(r, code)
                self.assertIn(step, r.stderr)
                self.g("reset", "-q", "--soft", start)
                self.g("commit", "-qm", "fix: add" + trailers)
                self.assertBlocked(self.jig("check", "--pr", "--base-ref", "main", env=ON), "REVIEW_MISSING")  # proven

    def test_the_session_context_rules_out_the_trivial_label(self):  # spec 151-03 AC 3
        r = self.jig("hook", "session-start", stdin=payload(cwd=self.dir), env=ON)
        self.assertIn("Never label this work `Jig-Trivial`", json.loads(r.stdout)["additionalContext"])

    def test_any_other_value_keeps_todays_words(self):  # AC 5
        for value in (None, "", "0", "true", "yes"):
            with self.subTest(value=value):
                env = {} if value is None else {"PEGBOARD_UNATTENDED": value}
                Path(self.dir, ".git", "jig-stop-state.json").unlink(missing_ok=True)
                self.g("reset", "-q", "--hard", self.root)
                self.assertEqual(self.loop(env), [None] * 3)  # ADR-0085: quiet with a user present
                body = payload(hook_event_name="PreToolUse", cwd=self.dir, tool_name="Bash",
                               tool_input={"command": "git reset --hard"})
                reason = json.loads(self.jig("hook", "pre-tool-use", stdin=body, env=env).stdout)
                self.assertEqual(reason["permissionDecisionReason"], DESTRUCTIVE)
