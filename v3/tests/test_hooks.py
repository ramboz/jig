"""AC 3 + AC 7 (deterministic part): hook denies, payload shapes, session start, stop."""
import hashlib
import json
import os
import shutil
import sys
import unittest
from pathlib import Path

from support import FIXED_SRC, TESTS, UNATTENDED, V3, VACUOUS, Repo, jig, payload


def digest(text):
    return hashlib.sha256(text.rstrip("\n").encode()).hexdigest()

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
        sys.path.insert(0, str(V3 / "plugin"))
        from jig.hook import _pathspec_or_all as f
        for a in (" -qm wip", " -sm 'fix'", " -mwip", " -m wip"):
            self.assertFalse(f(a), a)
        for a in (" -am wip", " -m wip a.py", " -o x"):
            self.assertTrue(f(a), a)

    def test_deny_reason_also_goes_to_stdout_json(self):
        r = self.pre(CLAUDE_WRITE(self.dir, "a.py", AWS))
        self.assertEqual(json.loads(r.stdout)["permissionDecision"], "deny")

    def test_owner_approved_fixture_is_allowed_but_not_edits_or_self_approval(self):
        hdr = "-----BEGIN " + "PRIVATE KEY-----"
        fixture = f"const sample = '{hdr}\\nabc';\n"
        owner = self.dir + ".owner-allow"
        self.addCleanup(lambda: os.path.exists(owner) and os.remove(owner))
        env = {"JIG_SECRET_ALLOW_FILE": owner}
        line = f"rig/f.mjs | PEM private key block | {digest(fixture)} | inert detector fixture\n"
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, "rig/f.mjs", fixture), env).returncode, 2)  # strict by default
        with open(owner, "w") as f:
            f.write(line)
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, "rig/f.mjs", fixture), env).returncode, 0)
        in_context = "import x from 'x';\n" + fixture + "export { sample };\n"
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, "rig/f.mjs", in_context), env).returncode, 0)  # same finding, other lines
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, "rig/f.mjs", fixture + "MIIEvQIBADANBgkq\n"), env).returncode, 2)
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, "rig/g.mjs", fixture), env).returncode, 2)
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, owner, line), env).returncode, 2)  # the agent cannot edit approvals
        recased = owner.replace("owner-allow", "OWNER-Allow")
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, recased, line), env).returncode, 2)  # case-insensitive filesystems
        patch = f"*** Begin Patch\n*** Add File: {owner}\n+x\n*** End Patch"
        self.assertEqual(self.pre(payload(cwd=self.dir, tool_name="apply_patch", tool_input={"command": patch}), env).returncode, 2)
        self.write("rig/f.mjs", fixture)
        self.assertEqual(self.pre(BASH(self.dir, "git add rig/f.mjs && git commit -m wip"), env).returncode, 0)  # untracked, same command
        self.g("add", "rig/f.mjs")
        self.assertEqual(self.pre(BASH(self.dir, "git commit -m wip"), env).returncode, 0)
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: own pushed branch as upstream")
        self.g("branch", "pushed")
        self.g("branch", "--set-upstream-to=pushed")
        self.write(".jig/secret-allow", line)
        self.g("add", ".jig/secret-allow")
        self.g("commit", "-qm", "chore: allow")
        self.g("branch", "-f", "pushed", "HEAD")  # "pushed": the branch's own upstream now carries the entry
        self.write("later.txt", "x")  # work after the push, so the upstream is a proper ancestor base
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: later")
        self.assertEqual(self.pre(CLAUDE_WRITE(self.dir, "rig/f.mjs", fixture)).returncode, 2)
        self.write("rig/k.mjs", fixture)
        self.g("add", "-A")
        self.assertEqual(self.pre(BASH(self.dir, "git commit -m wip")).returncode, 2)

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
                    "git clean --force", "git clean -fd", "git clean -xfd", 'git push origin "+main"', "git -C d clean -fd",
                    "git push origin fix#12 --force", "git push origin issue#3 -f", "git clean -fd src#1", "git clean src#1 -f"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.pre(BASH(self.dir, cmd)).returncode, 2)

    def test_safe_commands_pass(self):
        for cmd in ("git push origin fix", "git status", "rm file.txt", "python3 -m unittest", "git reset --soft HEAD~1",
                    "git push origin main", "git clean -n", "git clean --dry-run", "git push origin main && echo +1",
                    "git push origin main\nrm -f x", "git clean -n\nls -f", "git push origin main # +1",
                    "git push origin main # --force", "git clean -n # -f"):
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
    hook_env = UNATTENDED

    def adopt(self):
        self.g("config", "jig.enforce", "true")

    def test_session_start_injects_index_and_pins_base(self):
        r = self.jig("hook", "session-start", stdin=payload(cwd=self.dir, hook_event_name="SessionStart"))
        out = json.loads(r.stdout)
        text = out["additionalContext"]
        self.assertEqual(text, out["hookSpecificOutput"]["additionalContext"])
        self.assertIn("python3 " + str(V3 / "plugin" / "bin" / "jig"), text)
        self.assertNotIn("{{JIG}}", text)
        self.assertEqual(self.pinned(), self.root)

    def test_session_start_keeps_existing_pin(self):
        self.commit_fix()
        mid = self.sha()
        self.jig("base", mid)  # a pin set on this branch before the session: must be kept
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.assertEqual(self.pinned(), mid)

    def test_session_start_repins_our_pin_on_another_branch(self):
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.g("checkout", "-q", "main")
        self.write("later.txt", "x")
        self.g("add", "-A")
        self.g("commit", "-qm", "later")
        later = self.sha()
        self.g("checkout", "-qb", "next")
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.assertEqual(self.pinned(), later)

    def test_session_start_pins_head_on_default_without_upstream(self):
        self.g("checkout", "-q", "main")
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.assertEqual(self.pinned(), self.root)

    def test_a_session_in_another_worktree_leaves_this_worktrees_base(self):  # GH-275
        self.g("checkout", "-q", "main")
        self.write("earlier.py", "x = 1\n")  # work from before this session, with no trailer
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: earlier")
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))  # no upstream: pins HEAD
        self.assertEqual(self.jig("check", "--turn").returncode, 0)
        other = self.dir + "-other"
        self.addCleanup(shutil.rmtree, other, True)
        self.g("worktree", "add", "-q", "-b", "other", other, self.root)
        jig(other, "hook", "session-start", stdin=payload(cwd=other))
        r = self.jig("check", "--turn")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(jig(other, "base").stdout.split()[2], self.root)  # the other session pinned its own

    def test_an_old_pin_in_the_shared_git_config_is_ignored(self):  # GH-275
        self.commit_fix()
        self.g("config", "jig.base", self.sha())  # what an older jig left in the config all worktrees share
        self.g("config", "jig.base-branch", "elsewhere")
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.assertEqual(self.pinned(), self.root)
        self.assertEqual(self.g("config", "jig.base-branch"), "elsewhere")  # left for an older jig elsewhere

    def test_base_command_shows_sets_and_replaces_the_pin(self):
        self.assertEqual(self.jig("base").stdout.strip(), "jig base: none")
        self.assertEqual(self.jig("base", "main").returncode, 0)
        self.assertEqual(self.pinned(), self.root)
        self.assertIn("(pinned on fix)", self.jig("base").stdout)
        self.commit_fix()
        self.jig("base", "HEAD")
        self.assertEqual(self.pinned(), self.sha())
        self.assertEqual(self.jig("base", "no-such-ref").returncode, 2)
        self.assertEqual(self.pinned(), self.sha())  # a bad ref leaves the pin as it was

    def test_stop_blocks_code_without_evidence(self):
        self.adopt()
        self.commit_fix()
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=False))
        out = json.loads(r.stdout)
        self.assertEqual(out["decision"], "block")
        self.assertIn("NO_SUBJECT", out["reason"])
        self.assertIn("act on it yourself", out["reason"])

    def turn(self, active=False):
        """What the Stop hook answers: "block", "message" or "" (silent), and its text."""
        out = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=active)).stdout or "{}")
        return (out.get("decision") or ("message" if out else "")), out.get("reason") or out.get("systemMessage") or ""

    def test_a_turn_that_changed_nothing_ends_in_silence(self):  # GH-287
        self.adopt()
        self.commit_fix()
        self.assertEqual(self.turn()[0], "block")
        self.assertEqual(self.turn(active=True), ("", ""))  # the agent was waiting for the user, so it stops again
        for _ in range(3):  # the user asks questions: each stop is the first of a new turn
            self.assertEqual(self.turn(), ("", ""))
        self.write("notes.md", "an answer, written down\n")
        self.assertEqual(self.turn(), ("", ""))
        self.assertBlocked(self.jig("check", "--turn"), "NO_SUBJECT")  # silent is not proven

    def test_a_discussion_after_proven_work_runs_no_check(self):
        self.adopt()
        self.good_fix()
        self.assertEqual(self.turn(), ("", ""))
        cache = Path(self.dir, ".git", "jig-secret-scan-cache.json")
        cache.unlink()  # every check writes it
        self.assertEqual(self.turn(), ("", ""))
        self.assertFalse(cache.exists())
        self.write("mod.py", "x = 1\n")
        self.assertIn("UNCOMMITTED", self.turn()[1])
        self.assertTrue(cache.exists())

    def test_the_same_block_after_more_work_in_one_loop_is_one_line(self):
        self.adopt()
        self.commit_fix()
        self.assertEqual(self.turn()[0], "block")
        self.g("commit", "-q", "--amend", "-m", "fix: add, reworded")
        kind, text = self.turn(active=True)
        self.assertEqual(kind, "message")
        self.assertIn("NO_SUBJECT", text)
        self.assertIn("as a hand-off", text)
        self.assertNotIn("\n", text)
        self.assertEqual(self.turn(), ("", ""))

    def test_a_turn_that_changed_code_is_blocked_again(self):
        self.adopt()
        self.commit_fix()
        self.assertEqual(self.turn()[0], "block")
        self.write("more.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: more")
        self.assertEqual(self.turn()[0], "block")  # the same code, NO_SUBJECT, on a new commit
        self.assertEqual(self.turn(), ("", ""))
        for path in ("new.py", "mod.py"):  # untracked, then tracked
            for text in ("y = 1\n", "y = 22\n"):  # the second edit leaves `git status` as it was
                with self.subTest(path=path, text=text):
                    self.write(path, text)
                    self.assertIn("UNCOMMITTED", self.turn()[1])
                    self.write(path, text + "# more\n")
                    self.assertEqual(self.turn()[0], "block")
                    self.assertEqual(self.turn(), ("", ""))

    def test_an_edit_is_seen_from_a_subfolder_too(self):
        self.adopt()
        self.write("sub/keep.py", "z = 1\n")
        self.good_fix()
        self.write("mod.py", "y = 1\n")
        top, self.dir = self.dir, self.dir + "/sub"
        self.assertEqual([self.turn()[0], self.turn()[0]], ["block", ""])
        Path(top, "mod.py").write_text("y = 22\n")
        self.assertEqual(self.turn()[0], "block")

    def start(self, source="startup"):
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir, source=source))

    def test_a_session_on_unproven_work_is_told_once(self):  # spec 151-01 AC 4: an earlier session's work is this run's to prove
        self.adopt()
        self.commit_fix()
        for source in ("startup", "resume", "clear"):
            with self.subTest(source=source):
                self.start(source)
                self.assertEqual([self.turn()[0] for _ in range(3)], ["block", "", ""])
        self.assertBlocked(self.jig("check", "--turn"), "NO_SUBJECT")
        self.write("mod.py", "y = 1\n")
        self.assertIn("UNCOMMITTED", self.turn()[1])

    def test_a_compaction_in_the_middle_of_a_turn_hides_nothing(self):
        self.adopt()
        self.start()
        self.commit_fix()
        self.start("compact")
        self.assertEqual(self.turn()[0], "block")

    def test_a_secret_from_before_the_session_blocks_its_first_turn(self):
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        self.jig("base", self.root)
        self.start()
        self.assertEqual([self.turn()[0] for _ in range(3)], ["block"] * 3)

    def test_work_behind_an_approved_secret_is_still_reported(self):
        self.adopt()
        line = f"sample {AWS}"
        self.write("creds.txt", line + "\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: unproven, with a false positive")
        self.assertIn("SECRET_COMMITTED", self.turn()[1])
        allow = self.dir + "-allow"
        self.addCleanup(os.remove, allow)
        Path(allow).write_text(f"creds.txt | AWS access key id | {digest(line)} | a test value\n")
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=True), env={"JIG_SECRET_ALLOW_FILE": allow})
        self.assertIn("NO_SUBJECT", json.loads(r.stdout or "{}").get("reason", ""))

    def test_another_session_that_starts_in_the_checkout_hides_nothing(self):  # one that also stops first does: the state is shared
        self.adopt()
        stop = lambda sid: self.jig("hook", "stop", stdin=payload(cwd=self.dir, session_id=sid)).stdout  # noqa: E731
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir, session_id="a"))
        self.commit_fix()
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir, session_id="b"))
        self.assertIn("NO_SUBJECT", stop("a"))
        self.assertEqual([stop("a"), stop("b")], ["", ""])

    def test_a_changed_environment_is_checked(self):
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.adopt()
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        for env, code in (({"JIG_BASE": "no-such-ref"}, "NO_BASE"), ({"JIG_BASE": self.root, "JIG_SECRET_SCAN_APPROVED": "1"}, "NO_SUBJECT"),
                          ({"JIG_BASE": self.root}, "SECRET_COMMITTED")):
            r = self.jig("hook", "stop", stdin=payload(cwd=self.dir), env=env)
            self.assertIn(code, json.loads(r.stdout)["reason"])

    def test_a_state_file_that_is_not_ours_counts_as_none(self):
        self.adopt()
        self.commit_fix()
        for text in ("", "[]", "3", '{"count": 1, "reason": "NO_SUBJECT"}'):  # the last is beta.10's
            with self.subTest(text=text):
                Path(self.dir, ".git", "jig-stop-state.json").write_text(text)
                self.assertEqual(self.turn()[0], "block")

    def test_a_new_base_is_checked(self):
        self.adopt()
        self.commit_fix()
        self.write("more.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: more")
        self.assertEqual(self.turn()[0], "block")
        self.jig("base", "HEAD~1")
        self.assertEqual(self.turn()[0], "block")  # more.py is still unproven

    def test_a_loop_let_go_after_three_blocks_stays_let_go(self):
        self.adopt()
        self.write("mod.py", FIXED_SRC)
        self.assertIn("UNCOMMITTED", self.turn()[1])
        self.commit_fix()
        self.assertIn("NO_SUBJECT", self.turn(active=True)[1])
        self.amend_trailers(self.trailer_args(teeth=None, review=None))
        self.assertIn("TEETH_MISSING", self.turn(active=True)[1])
        self.amend_trailers(self.trailer_args(review=None))
        kind, text = self.turn(active=True)
        self.assertEqual(kind, "message")
        self.assertIn("REVIEW_MISSING", text)
        self.assertEqual(self.turn(), ("", ""))  # the next turn changed nothing

    def test_a_committed_secret_blocks_every_turn(self):
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        self.assertEqual([self.turn()[0] for _ in range(5)], ["block"] * 5)

    def test_stop_skips_a_subagent(self):
        self.adopt()
        # Shape recorded in 133-02: subagent agentStop carries agentId/agentType/parentAgentId; the main agent's carries none.
        self.commit_fix()  # would block the main agent with NO_SUBJECT
        for extra in ({"agentId": "a1", "agentType": "explore", "parentAgentId": "p1"}, {"agentId": "a1"},
                      {"parentAgentId": "p1"}):
            with self.subTest(extra=extra):
                r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, sessionId="s", **extra))
                self.assertEqual(r.stdout, "")
        recorded = payload(  # slice 02 Findings, run 4 (general-purpose subagent), cwd swapped for the test repo
            sessionId="fc2a53e2-f3bb-448d-9aec-f9b43a99456d", timestamp=1796866956487, cwd=self.dir,
            transcriptPath="<events.jsonl>", stopReason="end_turn", stop_hook_active=False,
            agentId="fc2a53e2-f3bb-448d-9aec-f9b43a99456d", agentType="general-purpose",
            parentAgentId="316544b0-5b35-4c44-a6f6-57aee5a84607")
        self.assertEqual(self.jig("hook", "stop", stdin=recorded).stdout, "")
        main = self.jig("hook", "stop", stdin=payload(cwd=self.dir, sessionId="s"))
        self.assertIn("NO_SUBJECT", json.loads(main.stdout)["reason"])

    def test_stop_skips_a_subagent_on_uncommitted_code_but_blocks_the_main_agent(self):
        self.adopt()
        self.good_fix()
        self.write("mod.py", open(self.dir + "/mod.py").read() + "# wip\n")
        sub = self.jig("hook", "stop", stdin=payload(cwd=self.dir, agentId="a1", parentAgentId="p1"))
        self.assertEqual(sub.stdout, "")
        main = self.jig("hook", "stop", stdin=payload(cwd=self.dir))
        self.assertIn("UNCOMMITTED", json.loads(main.stdout)["reason"])

    def test_stop_skips_a_subagent_even_with_a_committed_secret(self):
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        sub = self.jig("hook", "stop", stdin=payload(cwd=self.dir, agentId="a1", parentAgentId="p1"),
                       env={"JIG_BASE": self.root})
        self.assertEqual(sub.stdout, "")
        main = self.jig("hook", "stop", stdin=payload(cwd=self.dir), env={"JIG_BASE": self.root})
        self.assertIn("SECRET_COMMITTED", json.loads(main.stdout)["reason"])

    def test_pre_tool_use_reads_tool_args_given_as_an_object(self):
        body = payload(sessionId="s", cwd=self.dir, toolName="create",
                       toolArgs={"path": "a.txt", "file_text": f"k={AWS}\n"})
        r = self.jig("hook", "pre-tool-use", stdin=body)
        self.assertEqual(r.returncode, 2)
        self.assertIn("secret", json.loads(r.stdout)["permissionDecisionReason"])

    def test_stop_never_releases_a_committed_secret(self):
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        for _ in range(6):
            r = self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=True), env={"JIG_BASE": self.root})
            self.assertEqual(json.loads(r.stdout)["decision"], "block")

    def test_stop_allows_proven_work_and_no_code(self):
        self.adopt()
        self.assertEqual(self.jig("hook", "stop", stdin=payload(cwd=self.dir)).stdout, "")
        self.good_fix()
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir))
        self.assertEqual((r.returncode, r.stdout), (0, ""))

    def stop(self):
        return self.jig("hook", "stop", stdin=payload(cwd=self.dir))

    def test_stop_writes_no_progress(self):  # spec 135-01 AC 7: only the decision, on stdout
        self.adopt()
        self.good_fix()
        r = self.stop()
        self.assertEqual((r.stdout, r.stderr), ("", ""))
        self.write("other.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: other")
        r = self.stop()
        self.assertEqual((json.loads(r.stdout)["decision"], r.stderr), ("block", ""))

    def test_stop_ignores_unsubjected_work_in_a_non_adopted_repo(self):
        self.commit_fix()
        self.assertEqual(self.stop().stdout, "")

    def test_stop_ignores_uncommitted_code_in_a_non_adopted_repo(self):
        self.write("mod.py", FIXED_SRC)
        self.assertEqual(self.stop().stdout, "")

    def test_stop_enforces_with_the_ci_workflow_config_or_a_trailer(self):
        self.commit_fix()
        self.write(".github/workflows/jig-check.yml", "name: jig\n")
        self.assertEqual(json.loads(self.stop().stdout)["decision"], "block")
        os.remove(self.dir + "/.github/workflows/jig-check.yml")
        self.assertEqual(self.stop().stdout, "")
        self.adopt()
        self.assertIn("NO_SUBJECT", json.loads(self.stop().stdout)["reason"])

    def test_stop_enforces_when_the_work_carries_a_jig_trailer(self):
        self.write("mod.py", FIXED_SRC)
        self.g("add", "-A")
        self.g("commit", "-qm", "fix: add\n\nJig-Bug: b1")
        self.assertIn("TEETH_MISSING", json.loads(self.stop().stdout)["reason"])

    def test_stop_still_blocks_a_committed_secret_in_a_non_adopted_repo(self):
        self.write("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir), env={"JIG_BASE": self.root})
        self.assertIn("SECRET_COMMITTED", json.loads(r.stdout)["reason"])

    def test_stop_resolves_the_pinned_base(self):
        self.g("checkout", "-q", "main")
        self.jig("base", self.root)
        self.good_fix()
        self.assertEqual(self.jig("hook", "stop", stdin=payload(cwd=self.dir)).stdout, "")

    def test_stop_without_base_blocks_naming_jig_base(self):
        self.adopt()
        self.g("checkout", "-q", "main")
        self.commit_fix()
        out = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir)).stdout)
        self.assertIn("JIG_BASE", out["reason"])


class BlockAfterABranchSwitch(Repo):
    """The session started on `fix`, so the base is pinned there. Then someone else's commit lands on main."""
    hook_env = UNATTENDED

    LEAVE_OUT, TAKE_IN = "`jig base <ref this work started from>`", "prove and review them with yours"

    def setUp(self):
        super().setUp()
        self.g("config", "jig.enforce", "true")
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))
        self.g("checkout", "-q", "main")
        self.commit("theirs.py")

    def commit(self, name, text="x = 1\n"):
        self.write(name, text)
        self.g("add", "-A")
        self.g("commit", "-qm", f"add {name}")

    def blocked(self, code, *args, env=None):
        """The block as `jig check` prints it. The Stop hook must give the same detail."""
        r = self.jig("check", *(args or ("--turn",)), env=env)
        self.assertBlocked(r, code)
        detail = r.stderr.split(f"BLOCK {code} ", 1)[1].split(": ", 1)[1].split("\njig check: ")[0].strip()
        if not args:
            Path(self.dir, ".git", "jig-stop-state.json").unlink(missing_ok=True)  # as if this turn changed something
            out = json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir), env=env).stdout)
            self.assertIn(f"{code}: {detail}. Fix this", out["reason"])
        return detail

    def test_the_block_says_where_the_base_was_set_and_gives_the_choice(self):
        self.g("checkout", "-q", "-b", "next")  # same session: no new session start
        detail = self.blocked("NO_SUBJECT")
        self.assertIn("the base was set on `fix`", detail)
        self.assertIn(self.LEAVE_OUT, detail)
        self.assertIn(self.TAKE_IN, detail)
        self.jig("base", "main")  # leave it out
        self.assertEqual(self.jig("check", "--turn").returncode, 0)
        self.commit("mine.py")
        self.assertNotIn("jig base", self.blocked("NO_SUBJECT"))  # the pin is this branch's own now

    def test_other_peoples_trailers_in_the_range_get_the_choice_too(self):
        self.good_fix()  # on main: theirs, proven and reviewed
        self.g("checkout", "-q", "-b", "next")
        self.commit("mine.py")
        self.assertIn(self.LEAVE_OUT, self.blocked("REVIEW_STALE"))

    def test_a_base_that_is_not_another_branchs_pin_gets_no_choice(self):
        self.g("checkout", "-q", "-b", "next")
        for args, env in (((), {"JIG_BASE": self.root}), (("--turn", "--base-ref", self.root), None), (("--pr",), None)):
            with self.subTest(args=args, env=env):
                self.assertNotIn("jig base", self.blocked("NO_SUBJECT", *args, env=env))
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "main")
        self.assertNotIn("jig base", self.blocked("NO_SUBJECT"))

    def test_a_block_the_base_does_not_explain_gets_no_choice(self):
        self.g("checkout", "-q", "-b", "next")
        self.write("loose.py", "x = 1\n")
        self.assertNotIn("jig base", self.blocked("UNCOMMITTED"))
        self.commit("loose.py", f"k = '{AWS}'\n")
        self.assertNotIn("jig base", self.blocked("SECRET_COMMITTED"))
        Path(self.dir, ".git", "jig-base").write_text("3" * 40 + "\nfix\n")  # a commit that is gone
        self.assertNotIn("the base was set on", self.blocked("NO_BASE"))

    def test_a_range_that_is_all_your_own_work_gets_no_choice(self):  # GH-287
        self.g("checkout", "-q", "fix")
        self.g("checkout", "-q", "-b", "next")  # cut before theirs.py: only mine.py is in the range
        self.commit("mine.py")
        self.assertNotIn("jig base", self.blocked("NO_SUBJECT"))
        self.g("branch", "stacked")  # now it is on another branch too, so it may be from before this work
        self.assertIn(self.LEAVE_OUT, self.blocked("NO_SUBJECT", "--turn"))

    def test_a_pin_set_on_a_detached_head_reads_well(self):
        self.g("checkout", "-q", "--detach")
        self.jig("base", self.root)
        self.assertNotIn("jig base", self.blocked("NO_SUBJECT"))
        self.g("checkout", "-q", "-b", "next")
        self.assertIn("the base was set on a detached HEAD, so", self.blocked("NO_SUBJECT"))


class BlockAfterAPush(Repo):
    """origin has `main`, the default, and `poc`, one commit of someone else's ahead. `new` starts from origin/poc."""
    hook_env = UNATTENDED

    LEAVE_OUT, COPY = BlockAfterABranchSwitch.LEAVE_OUT, "the upstream is this branch's own pushed copy"
    commit, blocked = BlockAfterABranchSwitch.commit, BlockAfterABranchSwitch.blocked

    def setUp(self):
        super().setUp()
        self.g("config", "jig.enforce", "true")
        origin = self.dir + "-origin"
        self.addCleanup(shutil.rmtree, origin, True)
        self.g("init", "-q", "--bare", origin)
        self.g("remote", "add", "origin", origin)
        self.g("checkout", "-q", "main")
        self.g("push", "-q", "-u", "origin", "main")
        self.g("remote", "set-head", "origin", "main")
        self.g("checkout", "-q", "-b", "poc")
        self.commit("theirs.py")
        self.g("push", "-q", "-u", "origin", "poc")
        self.poc = self.sha()
        self.g("checkout", "-q", "-b", "new", "--track", "origin/poc")

    def start(self):
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))

    def test_pushed_unproven_work_still_blocks_in_a_new_session(self):
        self.commit("mine.py")
        self.g("push", "-q", "-u", "origin", "new")
        self.start()
        detail = self.blocked("NO_SUBJECT")
        self.assertEqual(self.pinned(), self.root)
        self.assertIn(self.COPY, detail)  # the base goes back to main, so the block says how to leave poc's commits out
        self.assertIn(self.LEAVE_OUT, detail)
        self.jig("base", "origin/poc")
        self.assertNotIn("jig base", self.blocked("NO_SUBJECT"))  # the choice is made; mine.py is still unproven
        self.g("reset", "-q", "--hard", "origin/poc")
        self.assertEqual(self.jig("check", "--turn").returncode, 0)  # theirs.py is left out

    def test_other_peoples_commits_on_a_shared_branch_keep_the_choice(self):
        self.g("checkout", "-q", "poc")
        self.g("branch", "-D", "new")  # no other branch holds theirs.py: only its committer tells
        self.g("-c", "user.email=someone@else", "commit", "-q", "--amend", "--reset-author", "-m", "add theirs.py")
        self.g("push", "-q", "--force", "origin", "poc")
        self.commit("mine.py")
        self.start()
        self.assertIn(self.LEAVE_OUT, self.blocked("NO_SUBJECT"))

    def test_a_check_with_no_pin_blocks_pushed_work_too(self):
        self.commit("mine.py")
        self.g("push", "-q", "-u", "origin", "new")
        self.commit("later.py")
        self.assertIn(self.LEAVE_OUT, self.blocked("NO_SUBJECT"))
        self.assertIn(f"base {self.root[:12]}", self.jig("check", "--turn").stderr)

    def test_an_upstream_that_is_another_branch_is_still_the_base(self):
        self.start()
        self.assertEqual(self.pinned(), self.poc)
        self.commit("mine.py")
        self.g("push", "-q", "-u", "origin", "new")  # the pin from before the push stays, and it is right
        self.start()
        self.assertEqual(self.pinned(), self.poc)
        self.assertNotIn("jig base", self.blocked("NO_SUBJECT"))

    def test_the_default_branchs_upstream_is_still_the_base(self):
        self.g("checkout", "-q", "main")
        self.commit("pushed.py")
        self.g("push", "-q", "origin", "main")
        pushed = self.sha()
        self.commit("mine.py")
        for default in ("main", "gone"):  # "gone": origin/HEAD still names a branch that was renamed and pruned
            with self.subTest(default=default):
                self.g("symbolic-ref", "refs/remotes/origin/HEAD", f"refs/remotes/origin/{default}")
                Path(self.dir, ".git", "jig-base").unlink(missing_ok=True)
                self.start()
                self.assertEqual(self.pinned(), pushed)
                self.assertNotIn("jig base", self.blocked("NO_SUBJECT"))

    def test_a_tag_with_the_branchs_name_changes_nothing(self):
        self.commit("mine.py")
        self.g("push", "-q", "-u", "origin", "new")
        self.g("tag", "new")  # git now abbreviates the branch to heads/new
        self.start()
        self.assertEqual(self.pinned(), self.root)
        self.assertIn(self.LEAVE_OUT, self.blocked("NO_SUBJECT"))

    def test_someone_elses_old_secret_can_be_left_out_and_your_own_cannot(self):
        self.g("checkout", "-q", "poc")
        self.commit("fixture.txt", f"k = '{AWS}'\n")
        self.g("push", "-q")
        self.g("checkout", "-q", "new")
        self.g("merge", "-q", "poc")
        self.commit("mine.py")
        self.g("push", "-q", "-u", "origin", "new")
        self.start()
        for env in (UNATTENDED, {"PEGBOARD_UNATTENDED": ""}):  # the Stop hook gives the same note with a user present
            detail = self.blocked("SECRET_COMMITTED", env=env)
            self.assertIn(self.COPY, detail)
            self.assertIn("do not rewrite that commit", detail)
            self.assertIn(self.LEAVE_OUT, detail)
            self.assertNotIn("take them in", detail)
        self.jig("base", "origin/poc")
        self.blocked("NO_SUBJECT")
        self.commit("creds.txt", f"k = '{AWS}'\n")
        self.assertNotIn("jig base", self.blocked("SECRET_COMMITTED"))

    def test_after_a_switch_your_own_secret_gets_no_choice(self):
        self.commit("creds.txt", f"k = '{AWS}'\n")
        self.g("push", "-q", "-u", "origin", "new")
        self.start()
        self.g("checkout", "-q", "-b", "next", "--no-track")  # same session: the secret is from before `next`
        self.assertNotIn("jig base", self.blocked("SECRET_COMMITTED"))

    def test_work_straight_on_a_shared_branch_can_leave_its_past_out(self):
        self.g("checkout", "-q", "poc")
        self.commit("mine.py")
        self.start()
        self.assertIn(self.LEAVE_OUT, self.blocked("NO_SUBJECT"))
        self.jig("base", "origin/poc")  # the ref this work started from
        self.assertEqual(self.pinned(), self.poc)
        self.assertNotIn("jig base", self.blocked("NO_SUBJECT"))


class AdoptionBranch(Repo):  # GH-287
    """`fix` adds what the `adopt` skill installs. No trailer fits it, and CI needs the owner's override."""
    hook_env = UNATTENDED

    JOB = ".github/workflows/jig-check.yml"

    def install(self, plugin="tools/jig-v3", checker=True, value=None):
        job = (V3 / "ci" / "jig-check.yml").read_text()
        self.assertIn("JIG_PLUGIN: v3/plugin\n", job)
        self.write(self.JOB, job.replace("JIG_PLUGIN: v3/plugin\n", f"JIG_PLUGIN: {value or plugin}\n"))
        self.write(".github/CODEOWNERS", "/.github/ @owner\n")
        self.write(f"{plugin}/jig/check.py", "x = 1\n")
        if checker:
            self.write(f"{plugin}/bin/jig", "#!/usr/bin/env python3\n")
        self.commit("chore: adopt jig")

    def commit(self, msg):
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def stop(self):
        return SessionAndStop.turn(self)[1]

    def test_the_adoption_files_need_no_trailer_in_a_turn(self):
        for value in ("tools/jig-v3", "./tools/jig-v3", '"tools/jig-v3/"  # where the plugin lives'):
            with self.subTest(value=value):
                self.g("checkout", "-q", "-B", "fix", "main")
                self.install(value=value)
                self.assertEqual(self.stop(), "")
                r = self.jig("check", "--turn")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertIn("owner's override", r.stderr)
                self.assertBlocked(self.jig("check", "--pr"), "NO_SUBJECT")  # what CI asks is unchanged

    def test_other_work_on_the_branch_still_needs_proof(self):
        self.install()
        self.write("mod.py", FIXED_SRC)
        self.assertIn("UNCOMMITTED", self.stop())
        self.commit("feat: mul")
        self.assertIn("NO_SUBJECT", self.stop())

    def test_a_labelled_tweak_beside_the_adoption_passes_in_a_turn(self):
        self.install()
        self.write("mod.py", FIXED_SRC)
        self.commit("style: one value\n\nJig-Trivial: one display value, asked for by the owner")
        self.assertEqual(self.stop(), "")
        r = self.jig("check", "--turn")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("one display value", r.stderr)
        self.assertBlocked(self.jig("check", "--pr"), "NO_SUBJECT")  # the adoption PR still needs the owner's override

    def test_after_adoption_the_same_files_need_a_trailer(self):
        self.install()
        self.g("checkout", "-q", "-b", "later")
        self.jig("base", "fix")
        self.write("tools/jig-v3/jig/check.py", "x = 2\n")
        self.commit("chore: edit the checker")
        self.assertIn("NO_SUBJECT", self.stop())

    def test_only_a_first_install_of_a_real_checker_is_an_adoption(self):
        self.install("src", checker=False)  # JIG_PLUGIN names product code
        self.assertIn("NO_SUBJECT", self.stop())
        self.g("checkout", "-q", "main")
        self.write("tools/jig-v3/bin/jig", "#!/usr/bin/env python3\n")
        self.commit("chore: vendor the plugin")
        self.g("checkout", "-q", "-B", "fix")
        self.install()  # the checker is at the base, so CI can judge this one
        self.assertIn("NO_SUBJECT", self.stop())


class OnlyTheOwnCopyToCompareTo(Repo):
    """A clone that has no ref of the default branch, as `git clone --single-branch -b new` makes it."""
    hook_env = UNATTENDED

    commit, start = BlockAfterABranchSwitch.commit, BlockAfterAPush.start

    def setUp(self):
        super().setUp()
        origin = self.dir + "-origin"
        self.addCleanup(shutil.rmtree, origin, True)
        self.g("init", "-q", "--bare", origin)
        self.g("remote", "add", "origin", origin)
        self.g("checkout", "-q", "-b", "new")
        self.g("branch", "-D", "main", "fix")
        self.commit("pushed.py")
        self.g("push", "-q", "-u", "origin", "new")

    def stop(self):
        Path(self.dir, ".git", "jig-stop-state.json").unlink(missing_ok=True)  # as if this turn changed something
        return json.loads(self.jig("hook", "stop", stdin=payload(cwd=self.dir)).stdout or "{}").get("reason", "")

    def test_the_pushed_work_does_not_pass(self):
        self.g("config", "jig.enforce", "true")
        for start in (lambda: None, self.start):  # with no pin, then with the one session start sets
            start()
            r = self.jig("check", "--turn")
            self.assertBlocked(r, "NO_BASE")
            self.assertIn("this branch's own pushed copy", r.stderr)
            self.assertIn("`jig base <sha>`", r.stderr)
            self.assertIn("NO_BASE", self.stop())
        self.jig("base", self.root)
        self.assertBlocked(self.jig("check", "--turn"), "NO_SUBJECT")

    def test_a_push_that_leaves_no_ref_of_the_copy_does_not_pass(self):
        clone = self.dir + "-clone"
        self.addCleanup(shutil.rmtree, clone, True)
        self.g("clone", "-q", "--single-branch", "-b", "new", self.dir + "-origin", clone)
        self.dir = clone
        self.g("config", "user.email", "t@t")
        self.g("config", "user.name", "t")
        self.g("config", "commit.gpgsign", "false")
        self.g("checkout", "-q", "-b", "next", "--track", "origin/new")
        self.commit("mine.py")
        self.g("push", "-q", "-u", "origin", "next")
        self.assertEqual(self.g("branch", "-r"), "origin/new")  # this clone fetches `new` alone
        self.start()
        self.assertBlocked(self.jig("check", "--turn"), "NO_BASE")

    def test_stop_still_sees_this_sessions_work_where_nobody_opted_in(self):
        self.start()
        self.assertEqual(self.stop(), "")
        self.commit("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("push", "-q")
        self.assertIn("SECRET_COMMITTED", self.stop())
        self.g("reset", "-q", "--hard", "HEAD~1")
        self.commit("mine.py")
        self.amend_trailers(["Jig-Bug: B1"])
        self.assertIn("not done", self.stop())


class NonAsciiPaths(Repo):
    hook_env = UNATTENDED

    def setUp(self):
        super().setUp()
        self.g("config", "core.quotePath", "true")  # git's default, pinned against a developer's global config

    def test_commit_scan_reads_an_untracked_file_with_an_odd_name(self):
        for path in ("notes/clé.env", 'notes/"clé".env', "notes/a\u2028b.env", "notes/a\rb.env"):
            with self.subTest(path=path):
                self.write(path, TOKEN_LINE + "\n")
                r = self.jig("hook", "pre-tool-use", stdin=BASH(self.dir, "git add -A && git commit -m wip"))
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                Path(self.dir, path).unlink()

    def test_stop_still_blocks_beside_a_name_that_is_not_utf8(self):
        self.legacy_name()
        self.g("config", "jig.enforce", "true")
        self.write("new.py", "x = 1\n")
        self.g("add", "new.py")
        self.g("commit", "-qm", "feat: no trailer")
        for quote in ("true", "false"):  # a user may have turned quoting off
            with self.subTest(quote=quote):
                self.g("config", "core.quotePath", quote)
                Path(self.dir, ".git", "jig-stop-state.json").unlink(missing_ok=True)
                self.assertIn("NO_SUBJECT", self.jig("hook", "stop", stdin=payload(cwd=self.dir)).stdout)


class UndecodableContent(Repo):
    """A latin-1 file, as an editor set to a French legacy encoding saves it, must not open a gate."""
    hook_env = UNATTENDED

    def put(self, rel, data):
        Path(self.dir, rel).parent.mkdir(parents=True, exist_ok=True)
        Path(self.dir, rel).write_bytes(data)

    def commit(self, rel, data, msg="wip"):
        self.put(rel, data)
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def pre(self, cmd, env=None):
        return self.jig("hook", "pre-tool-use", stdin=BASH(self.dir, cmd), env=env)

    def assertStop(self, code):
        self.g("config", "jig.enforce", "true")
        r = self.jig("hook", "stop", stdin=payload(cwd=self.dir))
        self.assertIn(code, r.stdout, r.stderr)

    def test_commit_with_a_secret_beside_a_latin1_file(self):
        self.put("b.txt", b"caf\xe9\n")
        self.put("creds.txt", AWS.encode() + b"\n")
        self.g("add", "-A")
        for cmd in ("git commit -m wip", "git commit -am wip", "git add -A && git commit -m wip"):
            with self.subTest(cmd=cmd):
                r = self.pre(cmd)
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_commit_with_a_secret_inside_an_undecodable_file(self):
        for name, data in (("latin1", b"caf\xe9 " + AWS.encode() + b"\n"), ("nul", b"\x00\xe9\n" + AWS.encode() + b"\n")):
            with self.subTest(name):
                self.put("b.txt", data)
                self.g("add", "-A")
                r = self.pre("git commit -m wip")
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_commit_of_a_clean_latin1_file_passes_without_an_error(self):
        self.put("b.txt", b"caf\xe9\n")
        self.g("add", "-A")
        r = self.pre("git commit -m wip")
        self.assertEqual((r.returncode, r.stderr), (0, ""))

    def test_commit_when_an_approval_file_is_latin1(self):
        line = f"other.txt | AWS access key id | {'0' * 64} | cl".encode() + b"\xe9 de d\xe9mo\n"
        self.put("creds.txt", AWS.encode() + b"\n")
        self.g("add", "-A")
        with self.subTest("owner"):
            self.put(".git/owner-allow", line)
            r = self.pre("git commit -m wip", env={"JIG_SECRET_ALLOW_FILE": str(Path(self.dir, ".git/owner-allow"))})
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        with self.subTest("base"):
            self.g("rm", "-q", "--cached", "creds.txt")
            Path(self.dir, "creds.txt").unlink()
            self.commit(".jig/secret-allow", line)
            self.put("creds.txt", AWS.encode() + b"\n")
            self.g("add", "-A")
            r = self.pre("git commit -m wip", env={"JIG_BASE": self.sha()})
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_stop_sees_a_latin1_slice_flipped_to_done(self):
        self.commit("docs/specs/001-x/slice-01-y.md", b"---\nstatus: done\n---\ncaf\xe9\n")
        self.assertStop("NO_SUBJECT")

    def test_stop_judges_a_test_that_prints_latin1(self):
        self.write("mod.py", FIXED_SRC)
        self.commit("test_mod.py", TESTS.encode() + b'import sys\nsys.stdout.buffer.write(b"\\xe9")\n', "fix: add")
        self.amend_trailers(self.trailer_args(teeth=VACUOUS))
        self.assertStop("TEETH_VACUOUS")

    def test_stop_sees_one_latin1_letter_of_a_spec_change_after_the_review(self):
        spec = "docs/specs/001-x/spec.md"
        self.put(spec, b"---\nstatus: ready\n---\n1. pay\xe9\n")
        self.good_fix()
        self.commit(spec, b"---\nstatus: ready\n---\n1. pay\xe8\n", "docs: letter")
        self.assertStop("REVIEW_STALE")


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

    def test_stop_hook_shows_a_status_message(self):  # spec 135-01 AC 8 (Claude Code and Codex read hooks.json)
        stop = json.loads((V3 / "plugin" / "hooks" / "hooks.json").read_text())["hooks"]["Stop"][0]["hooks"][0]
        self.assertIn("jig: checking", stop.get("statusMessage", ""))
        for claim in ("proof", "test"):  # spec 152-02: with a user present it checks neither
            self.assertNotIn(claim, stop["statusMessage"])

    def test_reason_map_covers_every_emitted_code(self):
        import re
        sys_path = str(V3 / "plugin")
        sys.path.insert(0, sys_path)
        from jig.reasons import REASONS
        src = "".join(p.read_text() for p in (V3 / "plugin" / "jig").glob("*.py") if p.name != "reasons.py")
        used = set(re.findall(r'Block\("([A-Z_]+)"', src))
        self.assertEqual(used, set(REASONS))
        self.assertEqual(set(REASONS.values()), {"substantive", "overhead"})


if __name__ == "__main__":
    unittest.main()
