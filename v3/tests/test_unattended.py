"""Spec 138-01: in an unattended run (PEGBOARD_UNATTENDED=1) no hook message asks for the user."""
import json
import re
from pathlib import Path

from support import V3, Repo, payload

AWS = "AKI" + "A" + "QWERTYUIOP5678ABCD"  # assembled so this file holds no secret literal

ASK = re.compile(r"ask (?:the )?(?:user|owner)", re.I)
ON = {"PEGBOARD_UNATTENDED": "1"}
# Today's attended wording, pinned so the unattended branch cannot drift it (AC 5).
FIRST = ("Fix this before you call the work done; ask the user before launching a new review. If you are waiting for the user, "
         "or not claiming it is done, just stop again: do not repeat your message or question.")
REPEAT = "Nothing to do now: jig is letting this stop, and CI will refuse the work until it is fixed."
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

    def test_no_stop_message_asks_for_the_user(self):  # AC 2, 3, 6
        first, repeat, release = self.loop(ON)
        self.assertEqual(first["decision"], "block")
        self.assertNotIn("decision", repeat)
        self.assertNotIn("decision", release)
        self.assertIn("letting this stop", release["systemMessage"])
        for out in (first, repeat):
            t = self.text(out)
            self.assertNotRegex(t, ASK)
            for words in ("do not launch", "commit what you have", "leave it on this branch for review", "and stop"):
                self.assertIn(words, t)
        self.assertNotRegex(self.text(release), ASK)

    def test_a_committed_secret_still_blocks_and_does_not_ask(self):  # AC 2, 6
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        for active in (False, True, True, True, True):
            out = self.stop(active, {**ON, "JIG_BASE": self.root})
            self.assertEqual(out["decision"], "block")
            self.assertNotRegex(out["reason"], ASK)

    def test_destructive_deny_leaves_it_for_the_owner(self):  # AC 4, 6
        body = payload(hook_event_name="PreToolUse", cwd=self.dir, tool_name="Bash",
                       tool_input={"command": "git push --force origin main"})
        r = self.jig("hook", "pre-tool-use", stdin=body, env=ON)
        self.assertEqual(r.returncode, 2)
        reason = json.loads(r.stdout)["permissionDecisionReason"]
        self.assertNotRegex(reason, ASK)
        self.assertIn("leave it for the owner", reason)

    def test_any_other_value_keeps_todays_words(self):  # AC 5
        for value in (None, "", "0", "true", "yes"):
            with self.subTest(value=value):
                env = {} if value is None else {"PEGBOARD_UNATTENDED": value}
                Path(self.dir, ".git", "jig-stop-state.json").unlink(missing_ok=True)
                self.g("reset", "-q", "--hard", self.root)
                first, repeat, release = self.loop(env)
                self.assertTrue(first["reason"].endswith(FIRST), first["reason"])
                self.assertTrue(repeat["systemMessage"].endswith(REPEAT), repeat["systemMessage"])
                self.assertIn("letting this stop", release["systemMessage"])
                body = payload(hook_event_name="PreToolUse", cwd=self.dir, tool_name="Bash",
                               tool_input={"command": "git reset --hard"})
                reason = json.loads(self.jig("hook", "pre-tool-use", stdin=body, env=env).stdout)
                self.assertEqual(reason["permissionDecisionReason"], DESTRUCTIVE)
