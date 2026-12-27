"""Slice 161-03: jig says its version. Each class or test names the criterion it covers."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from support import run
from test_lean_context import LEAN, LeanRepo

MANIFESTS = (".plugin", ".codex-plugin", ".claude-plugin")


def jig(cwd, *args, plugin=LEAN):
    return run([sys.executable, str(plugin / "bin" / "jig"), *args], str(cwd))


def versions(plugin):
    found = {h: json.loads((plugin / h / "plugin.json").read_text(encoding="utf-8")) for h in MANIFESTS}
    return {h: m["version"] for h, m in found.items() if "version" in m}


class Copy(LeanRepo):
    """A project, and a copy of the plugin alone."""

    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.plugin = Path(tmp.name, "lean")
        shutil.copytree(LEAN, self.plugin, ignore=shutil.ignore_patterns("__pycache__"))
        self.adr("0001")

    def manifest(self, content):
        path = self.plugin / ".plugin" / "plugin.json"
        path.unlink() if content is None else path.write_text(content, encoding="utf-8")

    def run_line(self):
        line, = [ln for ln in self.text(plugin=self.plugin).split("\n") if ln.startswith("`jig status` and `jig lint` are run")]
        return line


class Version(Copy):
    def test_ac1_in_a_project_and_outside_a_repo(self):
        with tempfile.TemporaryDirectory() as empty:
            for cwd in (self.dir, empty):
                r = jig(cwd, "--version")
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "jig 3.0.0-dev\n", ""))

    def test_ac2_and_ac4_a_copy_says_its_own(self):
        self.manifest('{"version": "9.8.7-rc.2"}')
        self.assertEqual(jig(self.dir, "--version", plugin=self.plugin).stdout, "jig 9.8.7-rc.2\n")
        self.assertTrue(self.run_line().endswith('jig"`. This is jig-lean 9.8.7-rc.2.'), self.run_line())

    def test_ac3_the_manifests_that_name_a_version_agree(self):
        found = versions(LEAN)
        self.assertEqual(set(found), {".plugin", ".codex-plugin"}, "Claude Code's names one from the first release on")
        self.assertEqual(set(found.values()), {"3.0.0-dev"})

    def test_ac5_no_version_is_made_up(self):
        for content in (None, "not JSON", "[]", "null", "{}", '{"version": ""}', '{"version": " \\n"}', '{"version": 3}'):
            with self.subTest(content=content):
                self.manifest(content)
                r = jig(self.dir, "--version", plugin=self.plugin)
                self.assertEqual((r.returncode, r.stdout), (1, ""))
                self.assertRegex(r.stderr, r"\Ajig: the version could not be read[^\n]*\n\Z")
                self.assertTrue(self.run_line().endswith(" The version of jig-lean could not be read."))
                self.assertEqual(jig(self.dir, "status", plugin=self.plugin).returncode, 0)
                self.assertEqual(jig(self.dir, "lint", plugin=self.plugin).returncode, 0)
                self.manifest("{}")

    def test_ac6_without_a_command_it_is_an_error(self):
        r = jig(self.dir)
        self.assertEqual((r.returncode, r.stdout), (2, ""))
        self.assertIn("usage: jig", r.stderr)


if __name__ == "__main__":
    unittest.main()
