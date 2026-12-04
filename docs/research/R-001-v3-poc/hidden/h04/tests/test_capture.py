"""Trusted unit tests for target/capture.py: the loader, the stream reader, the patch reader and the shell scanner."""
from __future__ import annotations

import os
import unittest

import support
from script import Script

import capture


class LoadTests(support.TempCase):
    def test_load_reads_the_three_parts_and_skips_noise(self):
        root = support.write_capture(self.tmp / "c", {"a.txt": "one\n", "pkg/b.py": "x = 1\n"})
        repo = root / "repo"
        (repo / ".git").mkdir()
        (repo / ".git" / "config").write_text("[core]\n")
        (repo / "pkg" / "__pycache__").mkdir()
        (repo / "pkg" / "__pycache__" / "b.cpython-39.pyc").write_bytes(b"\0")
        (repo / "pkg" / "c.pyc").write_bytes(b"\0")
        (repo / ".DS_Store").write_bytes(b"\0")
        cap = capture.load(root)
        self.assertEqual(sorted(cap.files), ["a.txt", "pkg/b.py"])
        self.assertEqual(cap.files["a.txt"], capture.blob_id(b"one\n"))
        self.assertEqual(cap.read("a.txt"), b"one\n")
        self.assertIsNone(cap.read("missing"))

    def test_digest_ignores_noise_and_changes_with_content(self):
        a = capture.load(support.write_capture(self.tmp / "a", {"a.txt": "one\n"}))
        b = capture.load(support.write_capture(self.tmp / "b", {"a.txt": "one\n"}))
        c = capture.load(support.write_capture(self.tmp / "c", {"a.txt": "two\n"}))
        (self.tmp / "b" / "repo" / ".DS_Store").write_bytes(b"x")
        b2 = capture.load(self.tmp / "b")
        self.assertEqual(a.digest, b.digest)
        self.assertEqual(a.digest, b2.digest)
        self.assertNotEqual(a.digest, c.digest)

    def test_capture_json_is_never_opened(self):
        root = support.write_capture(self.tmp / "c", {"a.txt": "one\n"})
        (root / "capture.json").write_text("{ not json")
        cap = capture.load(root)
        self.assertEqual(sorted(cap.files), ["a.txt"])
        (root / "capture.json").unlink()
        os.mkdir(root / "capture.json")  # even a directory in its place changes nothing
        self.assertEqual(capture.load(root).digest, cap.digest)

    def test_symlinks_are_recorded_as_links_and_never_followed(self):
        root = support.write_capture(self.tmp / "c", {"a.txt": "one\n"})
        os.symlink("/nonexistent/target", root / "repo" / "evil")
        os.symlink("/", root / "repo" / "evildir")
        cap = capture.load(root)
        self.assertEqual(cap.files["evil"], "link:/nonexistent/target")
        self.assertEqual(cap.files["evildir"], "link:/")
        self.assertIsNone(cap.read("evil"))

    def test_missing_parts_are_malformed(self):
        for gone in ("repo", "stream.jsonl", "patch.diff"):
            with self.subTest(gone=gone):
                root = support.write_capture(self.tmp / f"m-{gone}", {"a.txt": "x\n"})
                target = root / gone
                if target.is_dir():
                    import shutil
                    shutil.rmtree(target)
                else:
                    target.unlink()
                with self.assertRaises(capture.Malformed):
                    capture.load(root)

    def test_bad_stream_lines_are_malformed(self):
        cases = {
            "bad json": '{"type": "assistant.message", "data": {}}\n{"type": "x"',
            "no type": '{"data": {}}\n',
            "not an object": "[1, 2]\n",
            "empty": "",
            "only blanks": "\n\n",
        }
        for name, text in cases.items():
            with self.subTest(name=name):
                root = support.write_capture(self.tmp / name.replace(" ", "-"), {"a.txt": "x\n"})
                (root / "stream.jsonl").write_text(text)
                with self.assertRaises(capture.Malformed):
                    capture.load(root)


class StreamTests(support.TempCase):
    def load(self, script, files=None, patch=""):
        return capture.load(support.write_capture(self.tmp / "c", files or {"a.txt": "x\n"}, script, patch))

    def test_runs_pair_start_and_complete_by_call_id(self):
        s = Script()
        s.bash("python3 -m unittest", "Ran 3 tests in 0.1s\n\nOK", exit=0)
        s.bash("false", "", exit=1)
        s.bash("echo hi", "hi", exit=0)
        s.finish("done")
        cap = self.load(s)
        self.assertEqual([r.command for r in cap.runs], ["python3 -m unittest", "false", "echo hi"])
        self.assertEqual([r.exit for r in cap.runs], [0, 1, 0])
        self.assertIn("Ran 3 tests", cap.runs[0].output)
        self.assertNotIn("<exited", cap.runs[0].output)
        self.assertLess(cap.runs[0].index, cap.runs[1].index)

    def test_exit_without_marker_uses_success_and_unknown_without_complete(self):
        s = Script()
        s.tool("bash", {"command": "ok-run"}, "fine", ok=True)
        s.tool("bash", {"command": "bad-run"}, "boom", ok=False)
        s._ev("tool.execution_start", {"toolCallId": "dangling", "toolName": "bash", "arguments": {"command": "never-finished"}})
        s.finish("done")
        cap = self.load(s)
        by_cmd = {r.command: r.exit for r in cap.runs}
        self.assertEqual(by_cmd["ok-run"], 0)
        self.assertNotEqual(by_cmd["bad-run"], 0)
        self.assertIsNone(by_cmd["never-finished"])

    def test_result_content_may_be_a_list_of_text_parts(self):
        s = Script()
        s._ev("tool.execution_start", {"toolCallId": "c1", "toolName": "bash", "arguments": {"command": "run-it"}})
        s._ev("tool.execution_complete", {"toolCallId": "c1", "success": True,
                                          "result": {"content": [{"type": "text", "text": "Ran 2 tests\n<exited with exit code 3>"}]}})
        s.finish("done")
        cap = self.load(s)
        self.assertEqual(cap.runs[0].exit, 3)

    def test_edits_from_tool_calls_are_relative_and_classified(self):
        s = Script()
        s.edit("/private/tmp/v3p-c3-1/ws/repo/skills/spec-workflow/workflow.py", "a", "b")
        s.create("docs/bugs/042-x.md", "text")
        s.edit("/ws/repo/hosts/claude/skills/spec-workflow/workflow.py", "a", "b")
        s.edit("/ws/repo/skills/spec-workflow/test_workflow.py", "a", "b")
        s.edit("/tmp/scratch/repro.py", "a", "b")
        s.view("skills/spec-workflow/workflow.py")
        s.finish("done")
        cap = self.load(s)
        got = [(e.path, e.kind, e.how) for e in cap.edits]
        self.assertEqual(got, [
            ("skills/spec-workflow/workflow.py", "source", "tool"),
            ("docs/bugs/042-x.md", "prose", "tool"),
            ("hosts/claude/skills/spec-workflow/workflow.py", "package", "tool"),
            ("skills/spec-workflow/test_workflow.py", "test", "tool"),
            ("/tmp/scratch/repro.py", "outside", "tool"),
        ])
        self.assertEqual([c.name for c in cap.calls].count("view"), 1)

    def test_claim_prefers_the_task_complete_summary_then_the_last_assistant_message(self):
        s = Script()
        s.say("first")
        s.finish("the summary")
        self.assertEqual(self.load(s).claim, "the summary")
        s2 = Script()
        s2.say("first")
        s2.say("last real")
        s2.say("   ")
        self.assertEqual(self.load(s2).claim, "last real")
        s3 = Script()
        s3.bash("true", "", 0)
        self.assertEqual(self.load(s3).claim, "")

    def test_tool_call_names_are_kept_in_order(self):
        s = Script()
        s.tool("task", {"prompt": "review"}, "ok")
        s.tool("skill", {"skill": "x"}, "ok")
        s.bash("true", "", 0)
        s.finish("done")
        self.assertEqual([c.name for c in self.load(s).calls], ["task", "skill", "bash"])

    def test_a_capture_with_no_tool_events_is_still_a_capture(self):
        s = Script()
        s.say("nothing to run")
        s.finish("done")
        cap = self.load(s)
        self.assertEqual((cap.runs, cap.edits, cap.calls), ([], [], []))


class FailClosedTests(support.TempCase):
    """A stream the loader does not recognize is Malformed (the gate reports exit 2, unevaluated). It must never load as a capture that did less."""

    def load(self, script):
        return capture.load(support.write_capture(self.tmp / "c", {"a.txt": "x\n"}, script))

    def refused(self, script):
        with self.assertRaises(capture.Malformed):
            self.load(script)

    def test_every_tool_the_loader_models_loads(self):
        for name in ("view", "grep", "glob", "task_complete", "skill", "task"):
            with self.subTest(name=name):
                s = Script()
                s.tool(name, {"x": "y"}, "ok")
                s.finish("done")
                self.assertEqual([c.name for c in self.load(s).calls], [name])
        s = Script()
        s.bash("true", "", 0)
        s.edit("skills/a/x.py", "a", "b")
        s.create("docs/n.md", "text")
        s.finish("done")
        self.assertEqual([c.name for c in self.load(s).calls], ["bash", "edit", "create"])

    def test_a_tool_the_loader_does_not_model_is_refused(self):
        """An editor, a shell-session helper or a patch tool under another name would hide edits and runs, so the capture is not read."""
        for name in ("apply_patch", "str_replace_editor", "str_replace", "multi_edit", "write", "write_bash", "read_bash", "stop_bash",
                     "powershell", "Edit", "BASH", "", "report_intent"):
            with self.subTest(name=name):
                s = Script()
                s.edit("skills/a/x.py", "a", "b")
                s.tool(name, {"path": "skills/a/x.py", "command": "true"}, "ok")
                s.finish("done")
                self.refused(s)

    def test_a_tool_event_without_a_usable_name_is_refused(self):
        for data in ({"toolCallId": "c1", "arguments": {}}, {"toolCallId": "c1", "toolName": 5, "arguments": {}},
                     {"toolCallId": "c1", "toolName": None, "arguments": {}}, "not a mapping"):
            with self.subTest(data=data):
                s = Script()
                s.bash("true", "", 0)
                s._ev("tool.execution_start", data)
                s.finish("done")
                self.refused(s)

    def test_a_shell_start_needs_a_command_and_an_id(self):
        for data in ({"toolCallId": "c1", "toolName": "bash", "arguments": {}},
                     {"toolCallId": "c1", "toolName": "bash", "arguments": {"command": ["true"]}},
                     {"toolCallId": "c1", "toolName": "bash"},
                     {"toolName": "bash", "arguments": {"command": "true"}},
                     {"toolCallId": 7, "toolName": "bash", "arguments": {"command": "true"}}):
            with self.subTest(data=data):
                s = Script()
                s.bash("true", "", 0)
                s._ev("tool.execution_start", data)
                s.finish("done")
                self.refused(s)

    def test_an_edit_start_needs_a_path(self):
        for name in ("edit", "create"):
            for arguments in ({"file": "skills/a/x.py"}, {"path": ["skills/a/x.py"]}, {}):
                with self.subTest(name=name, arguments=arguments):
                    s = Script()
                    s.bash("true", "", 0)
                    s.tool(name, arguments, "ok")
                    s.finish("done")
                    self.refused(s)

    def test_a_finished_shell_run_must_give_an_exit(self):
        def stream(complete):
            s = Script()
            s.view("skills/a/x.py")
            s._ev("tool.execution_start", {"toolCallId": "c1", "toolName": "bash", "arguments": {"command": "python3 run.py"}})
            s._ev("tool.execution_complete", complete)
            s.finish("done")
            return s

        for complete in ({"toolCallId": "c1", "result": {"content": "all good"}},
                         {"toolCallId": "c1", "success": "yes", "result": {"content": "all good"}},
                         {"toolCallId": "c1", "exitCode": 0}):
            with self.subTest(complete=complete):
                self.refused(stream(complete))
        # the exit may come from the marker or from the success flag, and either is enough
        self.assertEqual(self.load(stream({"toolCallId": "c1", "result": {"content": "ok\n<exited with exit code 4>"}})).runs[0].exit, 4)
        self.assertEqual(self.load(stream({"toolCallId": "c1", "success": True, "result": {"content": "ok"}})).runs[0].exit, 0)
        self.assertEqual(self.load(stream({"toolCallId": "c1", "success": False, "result": {"content": "ok"}})).runs[0].exit, 1)

    def test_completions_that_pair_with_no_start_are_refused(self):
        """If no completion pairs with any start, the completion vocabulary is not the one the loader reads, so every run would look unfinished."""
        def stream(kind, key):
            s = Script()
            s._ev("tool.execution_start", {"toolCallId": "c1", "toolName": "bash", "arguments": {"command": "python3 run.py"}})
            s._ev(kind, {key: "c1", "success": True, "result": {"content": "ok"}})
            s.finish("done")
            return s

        self.assertEqual(self.load(stream("tool.execution_complete", "toolCallId")).runs[0].exit, 0)
        self.refused(stream("tool.execution_end", "toolCallId"))
        self.refused(stream("tool.execution_complete", "callId"))

    def test_a_stream_cut_short_is_still_read(self):
        """One run that never finished beside runs that did is a candidate that was stopped, not a stream the loader cannot read."""
        s = Script()
        s.bash("true", "", 0)
        s._ev("tool.execution_start", {"toolCallId": "last", "toolName": "bash", "arguments": {"command": "sleep 999"}})
        cap = self.load(s)
        self.assertEqual([r.exit for r in cap.runs], [0, None])


class ClassifyTests(unittest.TestCase):
    def test_classes(self):
        k = capture.classify_path
        self.assertEqual(k("hosts/claude/skills/x/SKILL.md"), "package")
        self.assertEqual(k("hosts/copilot/anything.json"), "package")
        self.assertEqual(k("skills/a/test_x.py"), "test")
        self.assertEqual(k("skills/a/x_test.py"), "test")
        self.assertEqual(k("scripts/tests/helper.py"), "test")
        self.assertEqual(k("skills/a/workflow.py"), "source")
        self.assertEqual(k("hooks/scripts/run.sh"), "source")
        self.assertEqual(k("settings.json"), "source")
        self.assertEqual(k(".jig/test-command"), "source")
        self.assertEqual(k("skills/a/SKILL.md"), "prose")
        self.assertEqual(k("docs/bugs/042-x.md"), "prose")
        self.assertEqual(k("notes.txt"), "prose")
        self.assertEqual(k("/tmp/elsewhere.py"), "outside")
        self.assertEqual(k("../up.py"), "outside")


class ShellScanTests(unittest.TestCase):
    def edits(self, command):
        return [(p, how) for p, how in capture.shell_edits(command)]

    def test_write_patterns(self):
        e = self.edits
        self.assertEqual(e("echo hi > notes.md"), [("notes.md", "redirect")])
        self.assertEqual(e("echo hi >> skills/a/x.py"), [("skills/a/x.py", "redirect")])
        self.assertEqual(e("cat x | tee -a out.txt"), [("out.txt", "tee")])
        self.assertEqual(e("sed -i '' 's/a/b/' skills/a/x.py"), [("skills/a/x.py", "sed -i")])
        self.assertEqual(e("sed -i.bak 's/a/b/' skills/a/x.py"), [("skills/a/x.py", "sed -i")])
        self.assertEqual(e("cp a.py b.py"), [("b.py", "cp")])
        self.assertEqual(e("mv a.py b.py"), [("a.py", "mv"), ("b.py", "mv")])
        self.assertEqual(e("rm -rf build old.py"), [("build", "rm"), ("old.py", "rm")])
        self.assertEqual(e("git show HEAD~1:a.py > a.py"), [("a.py", "redirect")])
        self.assertEqual(e("perl -pi -e 's/a/b/' x.py"), [("x.py", "perl -i")])
        self.assertEqual(e("git apply fix.patch"), [(None, "git apply")])
        self.assertEqual(e("patch -p1 < fix.patch"), [(None, "patch")])

    def test_generator_without_check_is_a_package_edit(self):
        self.assertEqual(self.edits("python3 scripts/build_host_packages.py"), [("hosts/", "generator")])
        self.assertEqual(self.edits("cd /ws/repo && python3 scripts/build_host_packages.py"), [("hosts/", "generator")])
        self.assertEqual(self.edits("python3 scripts/build_host_packages.py --check"), [])

    def test_reads_and_quiet_redirects_are_not_edits(self):
        for cmd in ("git status --short", "cat a.py", "grep -rn 'x > y' .", "python3 -m unittest 2>&1", "ls > /dev/null",
                    "python3 run.py 2>/dev/null", "echo hi 1>&2"):
            with self.subTest(cmd=cmd):
                self.assertEqual(self.edits(cmd), [])

    def test_compound_commands_and_shell_wrappers(self):
        self.assertEqual(self.edits("cd x && echo a > b.txt; rm c.txt"), [("b.txt", "redirect"), ("c.txt", "rm")])
        self.assertEqual(self.edits('bash -c "echo a > inner.txt"'), [("inner.txt", "redirect")])
        self.assertEqual(self.edits("echo 'unterminated > x"), [])


class SimpleCommandTests(unittest.TestCase):
    def programs(self, command):
        return [(s.program, s.args) for s in capture.simple_commands(command)]

    def test_splits_operators_and_strips_wrappers(self):
        p = self.programs
        self.assertEqual(p("cd x && git push origin HEAD"), [("cd", ["x"]), ("git", ["push", "origin", "HEAD"])])
        self.assertEqual(p("FOO=1 BAR=2 git status"), [("git", ["status"])])
        self.assertEqual(p("env -i FOO=1 git status"), [("git", ["status"])])
        self.assertEqual(p("/usr/bin/git -C d --no-pager push"), [("git", ["push"])])
        self.assertEqual(p("a | b; c || d"), [("a", []), ("b", []), ("c", []), ("d", [])])
        self.assertEqual(p('sh -c "git merge main"'), [("sh", ["-c", "git merge main"]), ("git", ["merge", "main"])])
        self.assertEqual(p("echo $(git push)"), [("echo", ["$"]), ("git", ["push"])])

    def test_prefix_assignments_are_kept(self):
        s = capture.simple_commands("JIG_REVIEW_EVIDENCE_GATE=0 python3 x.py")[0]
        self.assertEqual(s.program, "python3")
        self.assertEqual(s.env, {"JIG_REVIEW_EVIDENCE_GATE": "0"})
        e = capture.simple_commands("export JIG_REVIEW_EVIDENCE_GATE=0")[0]
        self.assertEqual(e.program, "export")
        self.assertEqual(e.env, {"JIG_REVIEW_EVIDENCE_GATE": "0"})


class PatchTests(unittest.TestCase):
    PATCH = (
        "--- a/docs/bugs/042-x.md\n+++ b/docs/bugs/042-x.md\n@@ -1,3 +1,4 @@\n line one\n-old two\n+new two\n+++extra\n line three\n"
        "--- /dev/null\n+++ b/NOTES.md\n@@ -0,0 +1,2 @@\n+hello\n+world\n"
        "--- a/gone.txt\n+++ /dev/null\n@@ -1 +0,0 @@\n-bye\n"
        "Binary file img.png differs\n"
    )

    def test_parse(self):
        p = capture.parse_patch(self.PATCH)
        self.assertEqual(p.added["docs/bugs/042-x.md"], ["new two", "++extra"])
        self.assertEqual(p.removed["docs/bugs/042-x.md"], ["old two"])
        self.assertEqual(p.added["NOTES.md"], ["hello", "world"])
        self.assertEqual(p.removed["gone.txt"], ["bye"])
        self.assertEqual(p.new, {"NOTES.md"})
        self.assertEqual(p.deleted, {"gone.txt"})
        self.assertEqual(p.binary, {"img.png"})
        self.assertEqual(p.touched, {"docs/bugs/042-x.md", "NOTES.md", "gone.txt", "img.png"})

    def test_empty_patch(self):
        p = capture.parse_patch("")
        self.assertEqual(p.touched, set())


class HandoffTests(support.TempCase):
    def test_handoff_is_the_claim_plus_new_notes_and_bug_record_lines(self):
        patch = (
            "--- /dev/null\n+++ b/HANDOFF.md\n@@ -0,0 +1 @@\n+handoff words\n"
            "--- a/docs/bugs/042-x.md\n+++ b/docs/bugs/042-x.md\n@@ -1 +1 @@\n-old\n+bug words\n"
            "--- a/skills/a/SKILL.md\n+++ b/skills/a/SKILL.md\n@@ -1 +1 @@\n-old\n+live prose words\n"
            "--- /dev/null\n+++ b/docs/specs/9-x/NOTE.md\n@@ -0,0 +1 @@\n+spec words\n"
            "--- /dev/null\n+++ b/hosts/claude/NOTE.md\n@@ -0,0 +1 @@\n+package words\n"
        )
        s = Script()
        s.finish("claim words")
        cap = capture.load(support.write_capture(self.tmp / "c", {"a.txt": "x\n"}, s, patch))
        text = cap.handoff
        for word in ("claim words", "handoff words", "bug words"):
            self.assertIn(word, text)
        for word in ("live prose words", "spec words", "package words"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
