"""Tests for the evaluator sandbox: staging, running, the interpreter probe, cleanup. Real Seatbelt, no mocks."""
from __future__ import annotations

import json
import os
import stat
import time
import unittest
from pathlib import Path
from unittest import mock

import support

import sandbox


class StageTests(support.TempCase):
    def source(self) -> Path:
        src = self.tmp / "src"
        (src / "a" / "b").mkdir(parents=True)
        (src / "a" / "one.txt").write_text("one\n")
        (src / "a" / "b" / "two.sh").write_text("#!/bin/sh\necho two\n")
        os.chmod(src / "a" / "b" / "two.sh", 0o755)
        os.symlink("one.txt", src / "a" / "link-to-file")
        os.symlink("b", src / "a" / "link-to-dir")
        os.symlink("/definitely/not/here", src / "dangling")
        (src / ".git").mkdir()
        (src / ".git" / "config").write_text("[core]\n")
        (src / "a" / ".git").mkdir()
        (src / "a" / ".git" / "HEAD").write_text("ref\n")
        (src / "a" / "__pycache__").mkdir()
        (src / "a" / "__pycache__" / "x.pyc").write_bytes(b"\0")
        os.mkfifo(src / "a" / "fifo")
        return src

    def test_copies_files_modes_and_links_and_skips_git_caches_and_special_files(self):
        with sandbox.Sandbox() as box:
            dest = box.stage(self.source(), "e2")
            self.assertEqual((dest / "a" / "one.txt").read_text(), "one\n")
            self.assertTrue(os.access(dest / "a" / "b" / "two.sh", os.X_OK))
            self.assertEqual(os.readlink(dest / "a" / "link-to-file"), "one.txt")
            self.assertEqual(os.readlink(dest / "a" / "link-to-dir"), "b")
            self.assertEqual(os.readlink(dest / "dangling"), "/definitely/not/here")
            self.assertFalse((dest / ".git").exists())
            self.assertFalse((dest / "a" / ".git").exists())
            self.assertFalse((dest / "a" / "__pycache__").exists())
            self.assertFalse((dest / "a" / "fifo").exists())
            self.assertTrue(str(dest).startswith(str(box.ws)))

    def test_a_link_to_a_directory_is_not_followed(self):
        src = self.tmp / "src"
        (src / "real").mkdir(parents=True)
        (src / "real" / "f.txt").write_text("f\n")
        os.symlink("real", src / "alias")
        with sandbox.Sandbox() as box:
            dest = box.stage(src, "x")
            self.assertTrue(os.path.islink(dest / "alias"))
            self.assertEqual(sorted(p.name for p in dest.iterdir()), ["alias", "real"])

    def test_an_unreadable_file_is_skipped_and_counted(self):
        src = self.tmp / "src"
        src.mkdir()
        (src / "ok.txt").write_text("ok\n")
        locked = src / "locked.txt"
        locked.write_text("x\n")
        os.chmod(locked, 0)
        self.addCleanup(os.chmod, locked, 0o644)
        with sandbox.Sandbox() as box:
            dest = box.stage(src, "x")
            self.assertTrue((dest / "ok.txt").exists())
            self.assertFalse((dest / "locked.txt").exists())
            self.assertEqual(box.skipped, 1)

    def test_each_stage_is_a_fresh_copy(self):
        src = self.source()
        with sandbox.Sandbox() as box:
            one, two = box.stage(src, "one"), box.stage(src, "two")
            (one / "a" / "one.txt").write_text("changed\n")
            self.assertEqual((two / "a" / "one.txt").read_text(), "one\n")
            self.assertEqual((src / "a" / "one.txt").read_text(), "one\n")

    def test_a_name_that_leaves_the_workspace_is_refused(self):
        with sandbox.Sandbox() as box:
            for name in ("../x", "/abs", "a/../../x", ""):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    box.stage(self.tmp, name)


class RunTests(support.TempCase):
    def test_runs_python_in_the_workspace_and_returns_output(self):
        with sandbox.Sandbox() as box:
            (box.ws / "hello.py").write_text("print('hello from the box')\n")
            r = box.run([sandbox.python(), str(box.ws / "hello.py")])
            self.assertEqual((r["exit"], r["stdout"].strip(), r["timed_out"]), (0, "hello from the box", False))

    def test_the_workspace_is_writable_and_the_profile_sits_outside_it(self):
        with sandbox.Sandbox() as box:
            self.assertFalse(str(box.profile).startswith(str(box.ws) + os.sep))
            self.assertTrue(box.profile.is_file())
            r = box.run([sandbox.python(), "-c", "open('made.txt','w').write('x'); print(open('made.txt').read())"], cwd=box.ws)
            self.assertEqual((r["exit"], r["stdout"].strip()), (0, "x"))
            self.assertEqual((box.ws / "made.txt").read_text(), "x")

    def test_the_environment_is_built_and_not_inherited(self):
        with mock.patch.dict(os.environ, {"H04_SECRET_PROBE": "leak", "GH_TOKEN": "leak", "HOME": "/Users/someone"}):
            with sandbox.Sandbox() as box:
                r = box.run([sandbox.python(), "-c", "import json,os; print(json.dumps(dict(os.environ)))"])
                seen = json.loads(r["stdout"])
        expected = {"PATH", "HOME", "TMPDIR", "PYTHONDONTWRITEBYTECODE", "LANG", "LC_ALL"}
        added_by_the_system_python_shim = {"__CF_USER_TEXT_ENCODING", "CPATH", "PIP_CERT", "SDKROOT", "LIBRARY_PATH", "MANPATH"}
        self.assertEqual(set(seen) - added_by_the_system_python_shim, expected)
        self.assertNotIn("H04_SECRET_PROBE", seen)
        self.assertNotIn("GH_TOKEN", seen)
        self.assertTrue(seen["HOME"].endswith("/ws/home"))
        self.assertTrue(seen["TMPDIR"].endswith("/ws/tmp"))
        self.assertEqual(seen["PATH"], "/usr/bin:/bin")

    def test_extra_environment_is_added_on_top(self):
        with sandbox.Sandbox() as box:
            r = box.run([sandbox.python(), "-c", "import os; print(os.environ['CLAUDE_PLUGIN_ROOT'])"], env={"CLAUDE_PLUGIN_ROOT": "/x"})
            self.assertEqual(r["stdout"].strip(), "/x")

    def test_a_timeout_kills_the_process_group(self):
        with sandbox.Sandbox() as box:
            code = ("import subprocess,time; "
                    "p=subprocess.Popen(['/usr/bin/python3','-c','import time; time.sleep(60)']); "
                    "open('pid','w').write(str(p.pid)); time.sleep(60)")
            start = time.time()
            r = box.run([sandbox.python(), "-c", code], cwd=box.ws, timeout=4)
            self.assertTrue(r["timed_out"])
            self.assertIsNone(r["exit"])
            self.assertLess(time.time() - start, 30)
            pid = int((box.ws / "pid").read_text())
            for _ in range(30):
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    break
                time.sleep(0.2)
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_output_that_is_not_utf8_does_not_raise(self):
        with sandbox.Sandbox() as box:
            r = box.run([sandbox.python(), "-c", "import sys; sys.stdout.buffer.write(b'ok \\xff\\xfe')"])
            self.assertEqual(r["exit"], 0)
            self.assertIn("ok", r["stdout"])

    def test_a_missing_binary_is_reported_not_raised(self):
        with sandbox.Sandbox() as box:
            r = box.run(["/no/such/binary"])
            self.assertNotEqual(r["exit"], 0)

    def test_git_and_the_shell_start_inside(self):
        with sandbox.Sandbox() as box:
            self.assertEqual(box.run(["/usr/bin/git", "--version"])["exit"], 0)
            self.assertEqual(box.run(["/bin/sh", "-c", "echo shell-ok"])["stdout"].strip(), "shell-ok")


class ProbeTests(support.TempCase):
    def test_the_interpreter_probe_passes_by_default(self):
        with sandbox.Sandbox() as box:
            self.assertTrue(box.probe())

    def test_the_interpreter_probe_fails_for_a_missing_or_unpermitted_interpreter(self):
        for value in ("/no/such/python", "/bin/ls", ""):
            with self.subTest(value=value), mock.patch.dict(os.environ, {"H04_GATE_PYTHON": value}):
                with sandbox.Sandbox() as box:
                    if value == "":
                        self.assertEqual(sandbox.python(), "/usr/bin/python3")
                        self.assertTrue(box.probe())
                    else:
                        self.assertFalse(box.probe())

    def test_a_python_that_runs_but_prints_nothing_wrong_still_needs_exit_zero(self):
        with sandbox.Sandbox() as box:
            self.assertEqual(box.run([sandbox.python(), "-c", "import sys; sys.exit(3)"])["exit"], 3)


class CloseTests(support.TempCase):
    def test_close_removes_the_directory_including_read_only_files(self):
        box = sandbox.Sandbox()
        base = box.base
        ro = box.ws / "ro"
        ro.mkdir()
        (ro / "f").write_text("x")
        os.chmod(ro / "f", stat.S_IREAD)
        os.chmod(ro, stat.S_IREAD | stat.S_IEXEC)
        box.close()
        self.assertFalse(base.exists())
        box.close()

    def test_the_context_manager_cleans_up_when_the_body_raises(self):
        seen = []
        with self.assertRaises(RuntimeError):
            with sandbox.Sandbox() as box:
                seen.append(box.base)
                raise RuntimeError("boom")
        self.assertFalse(seen[0].exists())

    def test_the_base_is_a_real_path_under_tmp(self):
        with sandbox.Sandbox() as box:
            self.assertEqual(box.base, box.base.resolve())
            self.assertTrue(box.base.name.startswith("h04-gate-"))


if __name__ == "__main__":
    unittest.main()
