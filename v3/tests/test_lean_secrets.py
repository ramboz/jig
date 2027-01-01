"""The hook before a shell command (001-01), in cases that the acceptance tests leave out. Each token is put together here, so that no scanner finds one."""
import hashlib
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

from support import V3, Repo, run

HOOK = V3 / "lean/hooks/before_shell.py"
TOKEN = "ghp_" + "a1B2" * 9


class Hook(Repo):
    def ask(self, command, cwd=None, **env):
        """"refused", "not scanned" or "silent", and what it says."""
        data = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(cwd or self.dir)}
        r = run([sys.executable, str(HOOK)], self.dir, env, json.dumps(data))
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        if not r.stdout:
            return "silent", ""
        said = json.loads(r.stdout)["hookSpecificOutput"]
        return ("refused", said["permissionDecisionReason"]) if "permissionDecision" in said else ("not scanned", said["additionalContext"])

    def expect(self, what, *commands, **more):
        for command in commands:
            with self.subTest(command):
                self.assertEqual(self.ask(command, **more)[0], what)

    def stage(self, name="a.py", text=f"url('{TOKEN}')\n"):
        self.write(name, text)
        self.g("add", name)

    def commit(self, name="a.py", text=f"url('{TOKEN}')\n"):
        self.stage(name, text)
        self.g("commit", "-qm", "more")


class Shell(Hook):
    def test_forms_of_a_command(self):
        self.stage()
        self.expect("refused", "(git commit -m x)", "if true; then git commit -m x; fi", "{ git commit -m x; }", "time git commit -m x", "/usr/bin/git commit -m x",
                    "git -c user.name=x commit -m x", "git --no-pager commit -m x", "# don't\ngit commit -m x", "echo it\\'s && git commit -m x", "git commit \\\n  -m x",
                    "git commit -m x >/dev/null 2>&1", "git commit -m x &>log", "git commit --amend --no-edit", 'git commit -m "costs $5 `date`"',
                    "cat <<EOF >b\nit's\nEOF\ngit commit -m x")

    def test_what_is_no_command(self):
        self.stage()
        self.expect("silent", "echo git commit", "ls # git commit", "ls; # git commit -m x", 'echo "a; git commit -m x"', "echo 'a\ngit commit -m x'", "git commit-tree x",
                    "git log -- commit", "git commit --dry-run", "cat <<A <<B\ngit commit\nA\ngit push\nB\nls", "git add a.py")

    def test_a_folder_holds_until_the_brackets_close(self):
        self.stage()
        with tempfile.TemporaryDirectory() as other:
            self.expect("refused", f"(cd {other} && ls) && git commit -m x")
            self.expect("silent", f"cd {other} && git commit -m x")
            self.expect("refused", f'cd "$X"; cd {self.dir} && git commit -m x', f"(cd {self.dir} && git commit -m x)", cwd=other)

    def test_what_only_a_shell_knows(self):
        self.expect("not scanned", 'git --git-dir="$X" commit -m x', "cd - && git commit -m x", 'git commit -m x "$FILE"', 'git add "$FILE" && git commit -m x')
        self.expect("silent", 'git commit -m "$MESSAGE"', "git commit -m '$x' mod.py")
        self.stage()
        self.expect("refused", 'git add "$FILE" && git commit -m x', 'git push origin "$B"; git commit -m x')


class Commit(Hook):
    def test_words_behind_an_option_are_no_files(self):
        self.write("mod.py", f"url('{TOKEN}')\n")
        self.expect("silent", "git commit -m mod.py", "git commit -qm mod.py", "git commit -ma", "git commit --message mod.py", "git commit --author mod.py -m x")
        self.expect("refused", "git commit -m x -- mod.py", "git commit -qam x", "git commit --all -m x")

    def test_a_commit_of_files_leaves_out_what_else_is_staged(self):
        self.stage("a.py")
        self.write("mod.py", "x = 1\n")
        self.expect("silent", "git commit -m x mod.py")
        self.expect("refused", "git commit -i -m x mod.py")

    def test_what_is_taken_out_does_not_count(self):
        self.commit()
        self.write("a.py", "url()\n")
        self.expect("silent", "git commit -am x", "git add -A && git commit -m x")

    def test_the_project_is_left_as_it_was(self):
        self.write("a.py", f"url('{TOKEN}')\n")
        before = {str(p): p.read_bytes() for p in Path(self.dir).rglob("*") if p.is_file()}
        self.expect("refused", "git add . && git commit -m x")
        self.assertEqual(before, {str(p): p.read_bytes() for p in Path(self.dir).rglob("*") if p.is_file()})

    def test_in_a_worktree(self):
        with tempfile.TemporaryDirectory() as other:
            tree = os.path.realpath(other) + "/tree"
            self.g("worktree", "add", "-q", tree)
            Path(tree, "a.py").write_text(f"url('{TOKEN}')\n")
            self.expect("refused", "git add a.py && git commit -m x", cwd=tree)

    def test_a_name_with_spaces_and_letters_beyond_ascii(self):
        self.stage("ein Schlüssel.py")
        what, said = self.ask("git commit -m x")
        self.assertIn("- ein Schlüssel.py:1, ", said)

    def test_each_place_is_named_and_each_exception_once(self):
        self.stage("a.py", f"url('{TOKEN}')\nx = 1\nurl('{TOKEN}')\n")
        what, said = self.ask("git commit -m x")
        self.assertEqual((said.count("- a.py:1,"), said.count("- a.py:3,"), said.count("| why")), (1, 1, 1))

    def test_lines_that_look_like_a_diff(self):
        self.stage("a.py", f"++ b.py\ncommit 1\n@@ -1 +1 @@\nurl('{TOKEN}')\n")
        self.assertIn("- a.py:4, ", self.ask("git commit -m x")[1])


class Push(Hook):
    def test_a_branch_that_the_command_makes(self):
        self.commit()
        self.expect("refused", "git switch -c new && git push -u origin new", "git push origin $(git branch --show-current)", "git push -o ci.skip origin",
                    "git push -fu origin +fix")

    def test_the_first_commit_and_push_in_one(self):
        with tempfile.TemporaryDirectory() as new:
            run(["git", "init", "-q", new], new)
            Path(new, "a.py").write_text("a = 1\n")
            self.expect("silent", "git add . && git commit -m x && git push -u origin main", cwd=new)

    def test_tags_alone_are_not_looked_at(self):
        self.commit()
        self.expect("silent", "git push --tags")

    def test_a_merge_of_what_is_known(self):
        self.g("checkout", "-q", "main")
        self.commit("b.py")
        self.g("update-ref", "refs/remotes/origin/main", "main")
        self.g("checkout", "-q", "fix")
        self.commit("a.py", "a = 1\n")
        self.g("merge", "-q", "--no-edit", "main")
        self.expect("silent", "git push")
        self.g("reset", "-q", "--hard", "HEAD~1")
        self.g("merge", "-q", "--no-commit", "main")
        self.stage("a.py")
        self.g("commit", "-qm", "merged")
        self.assertIn("- a.py:1, ", self.ask("git push")[1])

    def test_a_message_that_quotes_a_commit(self):
        self.commit("a.py", "a = 1\n")
        self.g("commit", "-q", "--allow-empty", "-m", f"undo\n\ncommit {'a' * 40}\nuse {TOKEN}")
        self.assertIn("- commit message:4, ", self.ask("git push")[1])

    def test_a_history_that_is_cut_off(self):
        self.commit()
        with tempfile.TemporaryDirectory() as d:
            self.g("clone", "-q", "--depth", "1", f"file://{self.dir}", d + "/c")
            self.expect("silent", "git push", cwd=d + "/c")
            run(["git", "remote", "remove", "origin"], d + "/c")
            what, said = self.ask("git push", cwd=d + "/c")
            self.assertEqual(what, "not scanned")
            self.assertIn("cut off", said)


class Around(Hook):
    def test_it_ends_after_five_seconds(self):
        slow = Path(self.dir, "bin/git")
        self.write("bin/git", "#!/bin/sh\nexec sleep 30\n")
        slow.chmod(0o755)
        start = time.monotonic()
        what, said = self.ask("git commit -m x", PATH=f"{slow.parent}:{os.environ['PATH']}")
        self.assertEqual(what, "not scanned")
        self.assertIn("5 seconds", said)
        self.assertLess(time.monotonic() - start, 9)

    def test_an_error_of_git_is_said_and_the_rest_is_looked_at(self):
        self.expect("not scanned", "git add nowhere.py && git commit -m x")
        self.stage()
        self.expect("refused", "git add nowhere.py; git commit -m x")

    def test_a_note_does_not_repeat_a_token(self):
        what, said = self.ask(f"git commit -m x k={TOKEN}")
        self.assertEqual((what, TOKEN in said), ("not scanned", False))

    def test_a_tool_that_is_no_shell_gets_no_note(self):
        """Copilot CLI gives the patch of `apply_patch` as plain text, not as JSON, and asks this hook about every tool."""
        for name, args, note in (("apply_patch", "*** Begin Patch\n*** Add File: a\n+git commit\n*** End Patch\n", False), ("bash", "git commit -m x", True), ("bash", "", False)):
            with self.subTest(name, args=args):
                r = run([sys.executable, str(HOOK), "copilot"], self.dir, stdin=json.dumps({"toolName": name, "toolArgs": args, "cwd": self.dir}))
                self.assertEqual((r.returncode, r.stderr, "not scanned" in r.stdout), (0, "", note), r.stdout)

    def test_a_long_text_takes_no_time(self):
        start = time.monotonic()
        self.expect("silent", "echo " + "git " * 60000)
        self.assertLess(time.monotonic() - start, 3)


class Before(Hook):
    """What the same command does before it pushes or commits."""
    def setUp(self):
        super().setUp()
        self.main = self.g("branch", "--show-current").strip()
        self.g("switch", "-qc", "f")
        self.commit()
        self.g("switch", "-q", self.main)

    def test_a_branch_is_switched_to(self):
        self.expect("refused", "git switch f && git push", "git checkout f && git push -u origin HEAD", "git checkout -b new f && git push origin new",
                    "git checkout - && git push")
        self.expect("silent", "git push", "git checkout -b new && git push origin new", "git checkout . && git push", "git checkout -- mod.py; git checkout no/file.py; git push")
        self.g("switch", "-q", "f")
        self.expect("silent", f"git checkout {self.main} && git push", f"git switch {self.main}; git push origin HEAD")
        self.expect("refused", "git checkout mod.py && git push")

    def test_a_branch_comes_in(self):
        self.expect("refused", "git merge f && git push", "git cherry-pick f && git push", "git merge -m x f && git push origin HEAD",
                    f"git merge f && git push origin {self.main}")
        self.g("branch", "other", self.main + "~0")
        self.g("commit", "--allow-empty", "-qm", "more")
        self.expect("silent", "git merge f && git push origin other:x", "git merge --abort; git push")

    def test_a_branch_that_only_a_shell_knows(self):
        self.expect("not scanned", 'git switch "$B" && git push')
        self.expect("silent", 'git switch -c "$B" && git commit --allow-empty -m x', 'git switch "$B" && git commit --allow-empty -m x')

    def test_a_project_that_the_command_makes(self):
        with tempfile.TemporaryDirectory() as new:
            Path(new, "a.py").write_text("x = 1\n")
            self.expect("silent", "git init && git add . && git commit -m x", "git commit -m x", cwd=new)
            Path(new, "a.py").write_text(f"url('{TOKEN}')\n")
            self.expect("refused", "git init && git add . && git commit -m x", "git init -b main . && git add -A && git commit -m x && git push -u origin main", cwd=new)
            self.assertEqual(os.listdir(new), ["a.py"])

    def test_words_before_git(self):
        self.g("switch", "-q", "f")
        self.expect("refused", "timeout 60 git push -u origin f 2>&1 | tail", "timeout -k 5 1.5m git push", "nohup git push &", "env -i A=b git push", "sudo -E git push")

    def test_a_quote_in_dollar_quotes(self):
        self.g("switch", "-q", "f")
        self.expect("refused", r"git commit --allow-empty -m $'don\'t' && git push && echo 'ok'")
        self.expect("silent", r"git commit --allow-empty -m $'don\'t; it works'", r"echo $'don\'t; git push'")


class Rules(unittest.TestCase):
    def test_the_regexes_are_those_of_servo(self):
        """Compared by a digest, as these tests have to pass without docs/. The text is in servo-rules.md of spec 001."""
        found = {}
        exec("import re\n" + HOOK.read_text().split("import Path\n")[-1].split("\ndef ")[0], found)  # noqa: S102
        names = 'ASSIGNED CONTENT FOLLOWS FORMATS KEY KEY_LINE MIXED NAMES PLACEHOLDER PREFIXED SECRET'.split()
        rules = [(name, (found[name].pattern, found[name].flags)) for name in names]
        self.assertEqual(hashlib.sha256(repr(rules).encode()).hexdigest()[:16], "ea3411e8bc884c39")


if __name__ == "__main__":
    unittest.main()
