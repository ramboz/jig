"""AC 3 + AC 7 (deterministic part): hook denies, payload shapes, session start, stop."""
import json
import os
import unittest

from support import Repo, V3, jig, payload

AWS = "AKI" + "A" + "QWERTYUIOP5678ABCD"  # assembled so this file holds no secret literal
PEM = "-----BEGIN " + "RSA PRIVATE KEY-----\nabc\n"
TOKEN_LINE = "API_" + "TOKEN=" + "ghp_" + "a1B2c3D4e5F6g7H8i9J0"

CLAUDE_WRITE = lambda cwd, path, content: payload(  # noqa: E731
    hook_event_name="PreToolUse", cwd=cwd, tool_name="Write", tool_input={"file_path": path, "content": content})
COPILOT_SNAKE = lambda cwd, path, text: payload(  # noqa: E731
    hook_event_name="PreToolUse", session_id="s", cwd=cwd, tool_name="create",
    tool_input={"path": path, "file_text": text})
COPILOT_CAMEL = lambda cwd, path, text: payload(  # noqa: E731
    sessionId="s", cwd=cwd, toolName="create", toolArgs=json.dumps({"path": path, "file_text": text}))
BASH = lambda cwd, cmd: payload(  # noqa: E731
    hook_event_name="PreToolUse", cwd=cwd, tool_name="Bash", tool_input={"command": cmd})


class Denies(Repo):
    def pre(self, body, env=None):
        return self.jig("hook", "pre-tool-use", stdin=body, env=env)

    def test_secret_in_write_all_payload_shapes(self):
        for name, mk in (("claude", CLAUDE_WRITE), ("copilot", COPILOT_SNAKE), ("copilot-camel", COPILOT_CAMEL)):
            for secret in (AWS, PEM, TOKEN_LINE):
                with self.subTest(shape=name, secret=secret[:8]):
                    r = self.pre(mk(self.dir, "cfg.py", f"x = 1\n{secret}\n"))
                    self.assertEqual(r.returncode, 2, r.stderr)
                    self.assertIn("secret", r.stderr)

    def test_secret_in_multiedit(self):
        body = payload(cwd=self.dir, tool_name="MultiEdit",
                       tool_input={"file_path": "a.py", "edits": [{"new_string": AWS}]})
        self.assertEqual(self.pre(body).returncode, 2)

    def test_secret_in_staged_commit(self):
        self.write("leak.env", TOKEN_LINE + "\n")
        self.g("add", "leak.env")
        r = self.pre(BASH(self.dir, "git commit -m wip"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("staged", r.stderr)

    def test_commit_forms_that_dodge_a_plain_commit_match(self):
        self.write("mod.py", "def add(a, b):\n    return a - b\n" + TOKEN_LINE + "\n")
        for cmd in ("git -C . commit -am wip", "git commit mod.py -m wip", "git commit -m wip -- mod.py",
                    "git -c user.name=x commit -a -m wip"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.pre(BASH(self.dir, cmd)).returncode, 2)
        self.assertEqual(self.pre(BASH(self.dir, "git commit -m wip")).returncode, 0)  # nothing staged

    def test_option_clusters_are_not_pathspecs(self):
        import sys
        sys.path.insert(0, str(V3 / "plugin"))
        from jig.hook import _pathspec_or_all as f
        for a in (" -qm wip", " -sm 'fix'", " -mwip", " -m wip"):
            self.assertFalse(f(a), a)
        for a in (" -am wip", " -m wip a.py", " -o x"):
            self.assertTrue(f(a), a)

    def test_deny_reason_also_goes_to_stdout_json(self):
        r = self.pre(CLAUDE_WRITE(self.dir, "a.py", AWS))
        self.assertEqual(json.loads(r.stdout)["permissionDecision"], "deny")

    def test_stop_blocks_a_committed_secret(self):
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir), env={"JIG_BASE": self.root})
        self.assertEqual(json.loads(r.stdout)["decision"], "block")
        self.assertIn("SECRET_COMMITTED", r.stdout)

    def test_placeholder_and_example_files_pass(self):
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, "a.env.example", TOKEN_LINE)).returncode, 0)
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, "a.py", "TOKEN = None\nx = 1\n")).returncode, 0)

    def test_secret_override(self):
        r = self.pre(CLAUDE_WRITE(self.dir, "a.py", AWS), env={"JIG_SECRET_SCAN_APPROVED": "1"})
        self.assertEqual(r.returncode, 0)

    def test_destructive_commands(self):
        for cmd in ("git push --force origin main", "git push -f origin main", "git push origin x --force-with-lease",
                    "git reset --hard HEAD~1", "rm -rf /tmp/x", "rm -fr x", "rm -r -f x", "rm -Rf x",
                    "git push origin +main", "git -C d push origin +main", "git -c x=y push origin +main",
                    "git -C d push --force", "git -C d reset --hard", "git clean -f", "git clean -ff",
                    "git clean --force", "git clean -fd", "git clean -xfd", 'git push origin "+main"', "git -C d clean -fd"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.pre(BASH(self.dir, cmd)).returncode, 2)

    def test_safe_commands_pass(self):
        for cmd in ("git push origin fix", "git status", "rm file.txt", "python3 -m unittest", "git reset --soft HEAD~1",
                    "git push origin main", "git clean -n", "git clean --dry-run", "git push origin main && echo +1",
                    "git push origin main\nrm -f x", "git clean -n\nls -f", "git push origin main # +1"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.pre(BASH(self.dir, cmd)).returncode, 0)

    def test_protected_rules_file(self):
        for mk in (CLAUDE_WRITE, COPILOT_SNAKE, COPILOT_CAMEL):
            for path in ("docs/conventions.md", os.path.join(self.dir, "docs", "..", "docs", "conventions.md")):
                with self.subTest(path=path):
                    self.assertEqual(self.pre(mk(self.dir, path, "hello")).returncode, 2)
        ok = self.pre(CLAUDE_WRITE(self.dir, "docs/conventions.md", "x"), env={"JIG_PROTECTED_APPROVED": "1"})
        self.assertEqual(ok.returncode, 0)
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, "docs/other.md", "x")).returncode, 0)

    def test_codex_apply_patch_is_checked(self):
        def patch(path, line, verb="Add"):
            return payload(cwd=self.dir, tool_name="apply_patch", tool_input={
                "command": f"*** Begin Patch\n*** {verb} File: {path}\n+{line}\n*** End Patch"})
        self.assertEqual(self.pre(patch("cfg.py", AWS)).returncode, 2)
        self.assertEqual(self.pre(patch("cfg.py", "x = 1")).returncode, 0)
        self.assertEqual(self.pre(patch("docs/conventions.md", "hi", "Update")).returncode, 2)
        move = payload(cwd=self.dir, tool_name="apply_patch", tool_input={
            "command": "*** Begin Patch\n*** Update File: a.md\n*** Move to: docs/conventions.md\n*** End Patch"})
        self.assertEqual(self.pre(move).returncode, 2)
        multi = payload(cwd=self.dir, tool_name="apply_patch", tool_input={"command":
            f"*** Begin Patch\n*** Add File: a.example\n+x\n*** Add File: cfg.py\n+{AWS}\n*** End Patch"})
        self.assertEqual(self.pre(multi).returncode, 2)
        alt = payload(cwd=self.dir, tool_name="apply_patch", tool_input={"patch":
            f"*** Begin Patch\n*** Add File: cfg.py\n+{AWS}\n*** End Patch"})
        self.assertEqual(self.pre(alt).returncode, 2)

    def test_batched_tool_calls_are_each_checked(self):
        body = payload(cwd=self.dir, toolCalls=[
            {"toolName": "bash", "toolArgs": json.dumps({"command": "ls"})},
            {"toolName": "create", "toolArgs": json.dumps({"path": "a.py", "file_text": AWS})}])
        self.assertEqual(self.pre(body).returncode, 2)

    def test_commit_that_stages_as_it_commits_is_scanned(self):
        self.write("leak.env", TOKEN_LINE + "\n")  # untracked, created outside the Write tool
        self.assertEqual(self.pre(BASH(self.dir, "git add -A && git commit -m wip")).returncode, 2)
        self.write("mod.py", TOKEN_LINE + "\n")
        self.assertEqual(self.pre(BASH(self.dir, "git commit -am wip")).returncode, 2)

    def test_garbage_input_fails_open(self):
        self.assertEqual(self.pre("not json").returncode, 0)
        self.assertEqual(self.pre("[]").returncode, 0)


class SessionAndStop(Repo):
    def test_session_start_injects_index_and_pins_base(self):
        r = self.jig("hook", "session-start", stdin=payload(cwd=self.dir, hook_event_name="SessionStart"))
        out = json.loads(r.stdout)
        text = out["additionalContext"]
        self.assertEqual(text, out["hookSpecificOutput"]["additionalContext"])
        self.assertIn("python3 " + str(V3 / "plugin" / "bin" / "jig"), text)
        self.assertNotIn("{{JIG}}", text)
        self.assertEqual(self.g("config", "jig.base"), self.root)

    def test_session_start_keeps_existing_pin(self):
        self.commit_fix()
        mid = self.sha()
        self.g("config", "jig.base", mid)  # a pin the harness set: no branch key, must be kept
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.assertEqual(self.g("config", "jig.base"), mid)

    def test_session_start_repins_our_pin_on_another_branch(self):
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.g("checkout", "-q", "main")
        self.write("later.txt", "x")
        self.g("add", "-A")
        self.g("commit", "-qm", "later")
        later = self.sha()
        self.g("checkout", "-qb", "next")
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.assertEqual(self.g("config", "jig.base"), later)

    def test_session_start_pins_head_on_default_without_upstream(self):
        self.g("checkout", "-q", "main")
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.assertEqual(self.g("config", "jig.base"), self.root)

    def test_stop_blocks_code_without_evidence(self):
        self.commit_fix()
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=False))
        out = json.loads(r.stdout)
        self.assertEqual(out["decision"], "block")
        self.assertIn("NO_SUBJECT", out["reason"])

    def test_stop_stops_blocking_a_loop_the_agent_will_not_resolve(self):
        self.commit_fix()
        first = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=False)).stdout)
        self.assertEqual(first["decision"], "block")
        for _ in range(2):
            again = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=True)).stdout)
            self.assertEqual(again["decision"], "block")
        last = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=True)).stdout)
        self.assertNotIn("decision", last)
        self.assertIn("NO_SUBJECT", last["systemMessage"])
        fresh = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=False)).stdout)
        self.assertEqual(fresh["decision"], "block")  # a new turn starts a new count

    def test_stop_never_releases_a_committed_secret(self):
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        for _ in range(6):
            r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=True), env={"JIG_BASE": self.root})
            self.assertEqual(json.loads(r.stdout)["decision"], "block")

    def test_stop_allows_proven_work_and_no_code(self):
        self.assertEqual(self.jig("hook", "stop", stdin=payload(cwd=self.dir)).stdout, "")
        self.good_fix()
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir))
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def test_stop_resolves_pinned_base_via_config(self):
        self.g("checkout", "-q", "main")
        self.g("config", "jig.base", self.root)
        self.good_fix()
        self.assertEqual(self.jig("hook", "stop", stdin=payload(cwd=self.dir)).stdout, "")

    def test_stop_without_base_blocks_naming_jig_base(self):
        self.g("checkout", "-q", "main")
        self.commit_fix()
        out = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir)).stdout)
        self.assertIn("JIG_BASE", out["reason"])


class Shipped(unittest.TestCase):
    def test_index_and_skill_budgets(self):
        self.assertLessEqual(len((V3 / "plugin" / "index.md").read_bytes()), 8 * 1024)
        self.assertLessEqual(len((V3 / "plugin" / "skills" / "fix" / "SKILL.md").read_text().splitlines()), 150)

    def test_skill_is_discoverable(self):
        head = (V3 / "plugin" / "skills" / "fix" / "SKILL.md").read_text().split("---")[1]
        self.assertIn("name: fix", head)
        self.assertIn("description:", head)

    def test_hook_configs_wire_all_three_events(self):
        claude = json.loads((V3 / "plugin" / "hooks" / "hooks.json").read_text())["hooks"]
        self.assertEqual(set(claude), {"SessionStart", "PreToolUse", "Stop"})
        copilot = json.loads((V3 / "plugin" / "hooks" / "copilot-hooks.json").read_text())["hooks"]
        self.assertEqual(set(copilot), {"sessionStart", "preToolUse", "agentStop"})

    def test_reason_map_covers_every_emitted_code(self):
        import re
        sys_path = str(V3 / "plugin")
        import sys
        sys.path.insert(0, sys_path)
        from jig.reasons import REASONS
        src = "".join(p.read_text() for p in (V3 / "plugin" / "jig").glob("*.py") if p.name != "reasons.py")
        used = set(re.findall(r'Block\("([A-Z_]+)"', src))
        self.assertEqual(used, set(REASONS))
        self.assertEqual(set(REASONS.values()), {"substantive", "overhead"})


if __name__ == "__main__":
    unittest.main()
