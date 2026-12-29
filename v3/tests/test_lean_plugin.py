"""How jig is packaged for each host. The numbers in the names of tests are those of the criteria."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from support import V3, run
from test_lean_context import LEAN, LeanRepo, start

ROOT = V3.parent


def load(*parts):
    return json.loads(Path(*parts).read_text())


class Hosts(LeanRepo):
    def hook(self, host, stdin=None, env=None):
        """What the command in the hooks file of a host prints, run as the host runs it."""
        if host == "copilot":
            var, command = "COPILOT_PLUGIN_ROOT", load(LEAN, "hooks/copilot-hooks.json")["hooks"]["sessionStart"][0]["bash"]
        else:  # Claude Code and Codex
            var, command = "CLAUDE_PLUGIN_ROOT", load(LEAN, "hooks/hooks.json")["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        stdin = json.dumps({"cwd": self.dir}) if stdin is None else stdin
        r = run(["bash", "-c", command], self.dir, env={var: str(LEAN), **(env or {})}, stdin=stdin)
        self.assertEqual((r.returncode, r.stderr), (0, ""))
        return r.stdout

    def forms(self, stdin=None, env=None):
        """The text of each host, after a look that its output has that host's form and no more."""
        claude = json.loads(self.hook("claude", stdin, env))
        copilot = json.loads(self.hook("copilot", stdin, env))
        self.assertEqual(list(copilot), ["additionalContext"])
        self.assertEqual(list(claude), ["hookSpecificOutput"])
        self.assertEqual(claude["hookSpecificOutput"], {"hookEventName": "SessionStart", "additionalContext": claude["hookSpecificOutput"]["additionalContext"]})
        return claude["hookSpecificOutput"]["additionalContext"], copilot["additionalContext"]

    def test_ac11_the_output_has_the_form_each_host_reads(self):
        self.adr("0014")
        claude, copilot = self.forms()
        self.assertIn("0014", claude)
        self.assertEqual(claude, copilot)

    def test_the_hooks_file_alone_decides_on_the_form(self):
        self.adr("0014")
        claude, copilot = self.forms(env={name: str(LEAN) for name in ("CLAUDE_PLUGIN_ROOT", "COPILOT_PLUGIN_ROOT", "PLUGIN_ROOT")})
        self.assertEqual(claude, copilot)

    def test_input_that_cannot_be_read_is_said_in_each_form(self):
        self.adr("0014")
        for stdin in ("", "x", "[]", '{"cwd": 7}'):
            for text in self.forms(stdin=stdin):
                self.assertRegex(text, r"\Ajig: the decisions could not be loaded: [^\n]*\Z")

    def test_nothing_to_say_prints_nothing(self):
        self.assertEqual((self.hook("claude"), self.hook("copilot")), ("", ""))

    def test_ac11_each_hosts_command_runs(self):
        self.adr("0014")
        claude = load(LEAN, "hooks/hooks.json")["hooks"]["SessionStart"][0]["hooks"][0]["command"]
        copilot = load(LEAN, "hooks/copilot-hooks.json")["hooks"]["sessionStart"][0]["bash"]
        for var, command in (("CLAUDE_PLUGIN_ROOT", claude), ("COPILOT_PLUGIN_ROOT", copilot)):
            r = run(["bash", "-c", command], self.dir, env={var: str(LEAN)}, stdin=json.dumps({"cwd": self.dir}))
            self.assertIn("0014 The log is append-only", r.stdout, r.stderr)

    def test_ac12_a_copy_works_with_nothing_of_the_old_plugin_near(self):
        self.adr("0014")
        with tempfile.TemporaryDirectory() as d:
            copy = Path(shutil.copytree(LEAN, Path(d, "cached")))
            self.assertIn("0014", start(self.dir, plugin=copy).stdout)
            r = run([sys.executable, str(copy / "bin" / "jig"), "lint"], self.dir)
            self.assertEqual((r.returncode, r.stderr), (0, ""))


class Package(unittest.TestCase):
    def test_ac11_a_manifest_for_each_host_as_the_old_plugin_has(self):
        for host in (".claude-plugin", ".codex-plugin", ".plugin"):
            self.assertEqual(load(LEAN, host, "plugin.json")["name"], "jig")
        self.assertEqual(load(LEAN, ".codex-plugin/plugin.json")["interface"]["displayName"], "jig")
        self.assertEqual(load(LEAN, ".plugin/plugin.json")["hooks"], "hooks/copilot-hooks.json")
        self.assertTrue(os.access(LEAN / "bin" / "jig", os.X_OK))

    def test_ac11_each_marketplace_offers_it(self):
        for market in (".claude-plugin", ".agents/plugins", ".github/plugin"):
            offers = load(ROOT, market, "marketplace.json")
            (entry,) = offers["plugins"]
            self.assertEqual((offers["name"], entry["name"], offers.get("interface", {}).get("displayName", "jig")), ("jig", "jig", "jig"))
            source = entry["source"]
            self.assertEqual((source if isinstance(source, str) else source["path"]).replace("./", ""), "v3/lean")
            if market == ".claude-plugin":  # with no ref, Claude Code would fetch the default branch
                self.assertEqual(source["ref"], "v" + load(LEAN, ".claude-plugin", "plugin.json")["version"])

    def test_the_old_address_goes_on_offering_the_old_name_at_its_last_release(self):
        """Who has jig-lean from it keeps it: neither the name nor the tag moves with a release."""
        market = load(LEAN, ".claude-plugin", "marketplace.json")
        (entry,) = market["plugins"]
        self.assertEqual((market["name"], entry["name"], entry["source"]["ref"]), ("jig-lean", "jig-lean", "v3.0.0-beta.17"))

    def test_the_old_name_is_in_no_other_file_of_the_plugin(self):
        found = [p.relative_to(LEAN).as_posix() for p in LEAN.rglob("*")
                 if p.is_file() and "__pycache__" not in p.parts and b"jig-lean" in p.read_bytes()]
        self.assertEqual(found, [".claude-plugin/marketplace.json"])

    def test_the_two_hooks(self):
        for name, events in (("hooks.json", ["SessionStart", "PreToolUse"]), ("copilot-hooks.json", ["sessionStart", "preToolUse"])):
            hooks = load(LEAN, "hooks", name)["hooks"]
            self.assertEqual(list(hooks), events)
            self.assertEqual([len(hooks[event]) for event in events], [1, 1])


if __name__ == "__main__":
    unittest.main()
