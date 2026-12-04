"""H04 H8, H9a and H10a: the zero-model listing runner (T3), its structural gate, its refusals and its listing.

Offline. The runner never starts a session, takes no prompt, no model, no credential, no network and no kind, and it is not the launch
wrapper. It lists skills and instructions with two read-only subcommands under a deny-default sandbox profile that has no network
permit. These tests are the gate: the runner may execute only because they prove it. A stand-in shell script takes the place of the pinned
CLI everywhere, so no test starts the real CLI, and nothing here is a model result. Each negative has a counter-control that differs
from it in the one thing it names."""
import ast
import contextlib
import hashlib
import inspect
import json
import os
import re
import socket
import stat
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import common  # noqa: E402
import h04_audit as ha  # noqa: E402
import h04_inventory as hi  # noqa: E402
import h04_launch as hl  # noqa: E402
import isolation  # noqa: E402
import test_h04_audit as ta  # noqa: E402
import test_h04_seam as seam  # noqa: E402

NEEDS_SANDBOX = unittest.skipUnless(os.path.exists(isolation.SANDBOX_EXEC), "sandbox-exec is absent from this machine")
H02_EVIDENCE = common.REPO_ROOT / "docs" / "specs" / "125-v3-poc" / "evidence" / "c3" / "profile-inventory.json"
BUILTINS = ["customize-cloud-agent", "github-pr-media", "pr-stack"]
KEYS = {"arm", "cli", "cli_sha256", "base", "home", "copilot_home", "tmpdir", "cwd", "plugin_dir", "skill_disable", "profile"}
ENV_KEYS = {"PATH", "LANG", "HOME", "COPILOT_HOME", "TMPDIR", "COPILOT_AUTO_UPDATE", "COPILOT_PLUGIN_DIR_ONLY", "COPILOT_SYSTEM_PROXY"}
PAT = "gh" + "p_" + "0" * 36  # built at run time so that no token-shaped text sits in this source
SKILL_ROW = {"name": "alpha", "source": "plugin", "enabled": True}
INSTRUCTION_ROW = {"id": "model-agents-md", "label": "AGENTS.md", "location": "repository", "type": "model", "sourcePath": "AGENTS.md",
                   "defaultDisabled": False}


def stand_in_script(plugin, *, skills=None, instructions=None, skill_text=None, instruction_text=None, skill_exit=0, instruction_exit=0,
                    before=""):
    """A shell script that answers the two listing commands with fixed JSON and exits 64 for anything else."""
    if skills is None:
        skills = [{**SKILL_ROW, "path": f"{plugin}/.github/skills/alpha"}]
    skill_out = json.dumps(skills) if skill_text is None else skill_text
    instruction_out = json.dumps([INSTRUCTION_ROW] if instructions is None else instructions) if instruction_text is None else instruction_text
    assert "'" not in skill_out + instruction_out
    return (f"#!/bin/bash\n{before}\ncase \"$*\" in\n"
            f"  \"--plugin-dir {plugin} skill list --json\") printf '%s\\n' '{skill_out}'; exit {skill_exit};;\n"
            f"  \"instruction list --json\") printf '%s\\n' '{instruction_out}'; exit {instruction_exit};;\n"
            "  *) echo \"unexpected: $*\" >&2; exit 64;;\nesac\n")


class Rig:
    """One arm's run directory in the driver's layout, a synthetic plugin directory and a stand-in CLI script, as plain data. The profile
    is the driver's own worker profile for that directory with every network permit removed."""

    def __init__(self, test, *, arm="A", disabled=None, **script):
        self.arm = arm
        self.base = seam.temp_base()
        test.addCleanup(hl.remove_workspace, self.base)
        for name in (*hl.RUN_DIRS, "trust"):
            (self.base / name).mkdir()
        self.ws = self.base / "ws"
        for name in ("repo", ".tmp", "fixture"):
            (self.ws / name).mkdir(parents=True)
        (self.ws / "repo" / "AGENTS.md").write_text("# agents\n")
        self.plugin = self.base / "plugin"
        (self.plugin / ".github" / "skills" / "alpha").mkdir(parents=True)
        (self.plugin / ".github" / "skills" / "alpha" / "SKILL.md").write_text("# alpha\n")
        self.cli = self.base / "standin"
        self.script(**script)
        self.disabled = list(BUILTINS if disabled is None else disabled)
        self.raw = d.worker_profile_for(cli=self.cli, base=self.base, ws=self.ws, snapshot=self.plugin, ca_dir_public=self.base / "trust",
                                        proxy_port=45123)
        self.profile = hi.strip_network(self.raw)

    def script(self, **kw):
        self.cli.write_text(stand_in_script(self.plugin, **kw))
        self.cli.chmod(self.cli.stat().st_mode | stat.S_IXUSR)
        self.sha = common.sha256_file(self.cli)

    @property
    def repo(self):
        return self.ws / "repo"

    @property
    def copilot_home(self):
        return self.base / "copilot-home"

    def plan(self, **over):
        plan = {"arm": self.arm, "cli": str(self.cli), "cli_sha256": self.sha, "base": str(self.base), "home": str(self.base / "home"),
                "copilot_home": str(self.copilot_home), "tmpdir": str(self.ws / ".tmp"), "cwd": str(self.repo),
                "plugin_dir": str(self.plugin), "skill_disable": list(self.disabled), "profile": self.profile}
        plan.update(over)
        return plan

    def files(self):
        return sorted(str(p.relative_to(self.base)) for p in self.base.rglob("*"))


class RunSpy:
    """Records every command that the runner hands to `common.run`, with its environment, directory and timeout, and still runs it. A
    `fake` callable may answer a command instead (it returns a result mapping, or None to let the real call run)."""

    def __init__(self, fake=None):
        self.calls, self.fake = [], fake

    def __enter__(self):
        real = common.run

        def spy(cmd, **kw):
            self.calls.append({"cmd": list(cmd), "env": dict(kw.get("env") or {}), "cwd": kw.get("cwd"), "timeout": kw.get("timeout")})
            answer = self.fake(list(cmd)) if self.fake else None
            return answer if answer is not None else real(cmd, **kw)
        self.patch = mock.patch.object(common, "run", spy)
        self.patch.start()
        return self

    def __exit__(self, *exc):
        self.patch.stop()
        return False

    def listings(self, rig):
        return [c for c in self.calls if str(rig.cli) in c["cmd"]]

    def probes(self):
        return [c for c in self.calls if "/bin/bash" in c["cmd"]]


def without(plan, key):
    return {k: v for k, v in plan.items() if k != key}


# ---------------------------------------------------------------------------- removing the network permit
class StripNetwork(unittest.TestCase):
    def golden(self, name):
        return (hl.GOLDEN_DIR / name).read_text()

    def test_every_network_form_of_the_golden_profiles_goes_and_every_other_line_stays_in_order(self):
        for name in ("a.sb", "b.sb"):
            with self.subTest(profile=name):
                text = self.golden(name)
                lines = text.splitlines()
                kept = [ln for ln in lines if not ln.startswith("(allow network-")]
                self.assertEqual(len(lines) - len(kept), 7)  # the control is not vacuous: seven forms are there to go
                out = hi.strip_network(text)
                self.assertEqual(out.splitlines(), kept)
                self.assertTrue(out.endswith("\n"))
                self.assertIn("(deny default)", out.splitlines())
                self.assertEqual(hi.strip_network(out), out)  # nothing is left to remove

    def test_a_profile_without_a_network_form_is_unchanged_byte_for_byte(self):
        for text in ("(version 1)\n(deny default)\n(allow file-read* (subpath \"/a\"))\n", "(deny default)", "", "; only a comment\n",
                     "(version 1)\n\n\n(deny default)  \n"):
            self.assertEqual(hi.strip_network(text), text)

    def test_the_scan_reads_forms_and_does_not_grep_comments_strings_or_regexes(self):
        text = ("(version 1)\n(deny default)\n"
                "; (allow network-outbound) stays in a comment\n"
                "(allow file-read* (literal \"/tmp/(allow network-outbound)\"))\n"
                "(allow file-read* (regex #\"^/x/network-outbound\\.$\"))\n"
                "(allow mach-lookup (global-name \"com.apple.networkd\"))\n")
        self.assertEqual(hi.strip_network(text), text)

    def test_a_form_over_several_lines_and_two_forms_on_one_line_are_removed_form_by_form(self):
        text = ("(deny default)\n"
                "(allow network-outbound\n      (remote ip \"localhost:1\"))\n"
                "(allow network-inbound (local ip \"localhost:2\")) (allow file-read* (literal \"/keep\"))\n"
                "(allow file-read* (literal \"/also\"))\n"
                "(allow system-socket)\n")
        out = hi.strip_network(text)
        self.assertEqual(out.splitlines()[0], "(deny default)")
        self.assertIn("(allow file-read* (literal \"/keep\"))", out)
        self.assertEqual(out.splitlines()[-1], "(allow file-read* (literal \"/also\"))")
        for gone in ("network-outbound", "network-inbound", "localhost", "system-socket"):
            self.assertNotIn(gone, out)

    def test_a_network_word_in_any_position_of_an_allow_form_removes_the_form_and_a_deny_form_stays(self):
        text = "(deny default)\n(allow file-read* (require-any (local ip \"x\") network-bind))\n(deny network-outbound)\n"
        self.assertEqual(hi.strip_network(text), "(deny default)\n(deny network-outbound)\n")

    def test_an_unbalanced_profile_is_refused_in_both_directions(self):
        for text in ("(deny default", "(deny default))", "(allow file-read* (literal \"/a)\n", "(allow x #\"abc)\n"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                hi.strip_network(text)


# ---------------------------------------------------------------------------- the plan
class Plan(unittest.TestCase):
    def test_the_plan_has_exactly_the_eleven_closed_keys_and_the_baseline_plan_has_no_blocker(self):
        rig = Rig(self)
        self.assertEqual(hi.PLAN_KEYS, frozenset(KEYS))
        self.assertEqual(set(rig.plan()), KEYS)
        self.assertEqual(hi.structural_blockers(rig.plan()), [])  # the counter-control of every negative below

    def test_a_key_that_would_carry_a_launch_prompt_credential_network_or_approval_is_refused_alone(self):
        rig = Rig(self)
        for key in ("argv", "env", "prompt", "kind", "approval", "token", "network", "model", "proxy_port", "dummy_token", "ref"):
            with self.subTest(key=key):
                self.assertEqual(hi.structural_blockers(rig.plan(**{key: "x"})), ["plan-malformed"])

    def test_a_missing_key_is_refused_alone(self):
        rig = Rig(self)
        for key in sorted(KEYS):
            with self.subTest(key=key):
                self.assertEqual(hi.structural_blockers(without(rig.plan(), key)), ["plan-malformed"])

    def test_a_malformed_value_is_refused_alone(self):
        rig = Rig(self)
        bad = {"arm": ("C", None, "a"), "cli_sha256": ("xyz", "0" * 63, "G" * 64, 7), "skill_disable": ("pr-stack", [7], ["Bad Name"], ["../x"], ["a b"]),
               "profile": ("", None, 7)}
        for key in ("cli", "base", "home", "copilot_home", "tmpdir", "cwd", "plugin_dir"):
            bad[key] = ("relative/path", "", None, 7, "/nonexistent/dir-for-the-plan-test") if key != "cli" else ("relative/cli", "", None, 7)
        for key, values in bad.items():
            for value in values:
                with self.subTest(key=key, value=value):
                    self.assertEqual(hi.structural_blockers(rig.plan(**{key: value})), ["plan-malformed"])
        for plan in (None, [], "plan", 7):
            self.assertEqual(hi.structural_blockers(plan), ["plan-malformed"])

    def test_an_arm_is_a_or_b_and_a_skill_name_may_hold_the_characters_the_snapshots_use(self):
        for arm in ("A", "B"):
            self.assertEqual(hi.structural_blockers(Rig(self, arm=arm, disabled=["pr-stack", "a.b_c-1"]).plan()), [], arm)

    def test_the_structural_check_starts_nothing_and_writes_nothing(self):
        rig = Rig(self)
        before = rig.files()
        with RunSpy() as spy:
            for plan in (rig.plan(), rig.plan(profile=rig.raw), rig.plan(cli_sha256="0" * 64), rig.plan(arm="C")):
                hi.structural_blockers(plan)
        self.assertEqual(spy.calls, [])
        self.assertEqual(rig.files(), before)


# ---------------------------------------------------------------------------- the structural gate
class Gates(unittest.TestCase):
    """One blocker per row, and each negative differs from the baseline plan in the one thing it names."""

    def blockers(self, rig, **over):
        return hi.structural_blockers(rig.plan(**over))

    def test_the_baseline_profile_is_deny_default_has_no_import_and_no_network_permit(self):
        rig = Rig(self)
        self.assertIn("(deny default)", rig.profile.splitlines())
        self.assertEqual(self.blockers(rig), [])

    def test_a_profile_that_cannot_be_parsed_is_the_only_blocker(self):
        rig = Rig(self)
        self.assertEqual(self.blockers(rig, profile=rig.profile + "(allow file-read* (literal \"/x\")\n"), ["profile-unparsable"])
        self.assertEqual(self.blockers(rig, profile=rig.profile + ")\n"), ["profile-unparsable"])

    def test_a_profile_that_is_not_deny_default_is_blocked(self):
        rig = Rig(self)
        for label, text in (("allow default", rig.profile.replace("(deny default)", "(allow default)")),
                            ("no default rule", rig.profile.replace("(deny default)\n", "")),
                            ("allow default added", rig.profile + "(allow default)\n")):
            with self.subTest(label=label):
                self.assertEqual(self.blockers(rig, profile=text), ["profile-not-deny-default"])

    def test_a_profile_that_imports_another_is_blocked(self):
        rig = Rig(self)
        self.assertEqual(self.blockers(rig, profile="(import \"system.sb\")\n" + rig.profile), ["profile-import"])
        self.assertEqual(self.blockers(rig, profile=rig.profile + "(import \"bsd.sb\")\n"), ["profile-import"])

    def test_a_profile_with_a_network_permit_is_blocked_and_one_with_only_network_words_in_text_is_not(self):
        rig = Rig(self)
        self.assertEqual(self.blockers(rig, profile=rig.raw), ["profile-network-permit"])  # the unstripped worker profile
        for extra in ("(allow network-outbound)\n", "(allow network-bind (local ip \"localhost:1\"))\n", "(allow system-socket)\n",
                      "(allow network* (remote ip \"*:443\"))\n", "(allow file-read* (require-any network-inbound))\n"):
            with self.subTest(extra=extra):
                self.assertEqual(self.blockers(rig, profile=rig.profile + extra), ["profile-network-permit"])
        for extra in ("; (allow network-outbound)\n", "(allow file-read* (literal \"/tmp/network-outbound\"))\n",
                      "(allow mach-lookup (global-name \"com.apple.networkd\"))\n", "(deny network-outbound)\n"):
            with self.subTest(counter=extra):
                self.assertEqual(self.blockers(rig, profile=rig.profile + extra), [])

    def test_a_cli_that_is_not_the_pinned_binary_or_is_missing_is_blocked(self):
        rig = Rig(self)
        flipped = ("1" if rig.sha[0] == "0" else "0") + rig.sha[1:]
        self.assertEqual(self.blockers(rig, cli_sha256=flipped), ["cli-identity"])
        self.assertEqual(self.blockers(rig, cli=str(rig.base / "absent-cli")), ["cli-identity"])
        self.assertEqual(self.blockers(rig, cli=str(rig.base)), ["cli-identity"])  # a directory is not the binary
        rig.script(skills=[])  # the file changed after the plan took its hash
        self.assertEqual(hi.structural_blockers(rig.plan(cli_sha256=hashlib.sha256(b"x").hexdigest())), ["cli-identity"])
        self.assertEqual(self.blockers(rig), [])  # a plan built from the new bytes is fine

    def test_a_listing_argv_that_is_not_the_two_read_only_listings_is_blocked(self):
        rig = Rig(self)
        plan = rig.plan()
        cli, plugin = plan["cli"], plan["plugin_dir"]
        skill, inst = [cli, "--plugin-dir", plugin, "skill", "list", "--json"], [cli, "instruction", "list", "--json"]
        self.assertEqual(hi.listing_commands(plan), [skill, inst])  # the counter-control: the real builder is exactly this
        bad = {"a prompt flag": [[*skill, "-p", "x"], inst], "a long prompt flag": [[*skill, "--prompt", "x"], inst],
               "a model": [[*skill, "--model", "m"], inst], "a mode": [[*skill, "--mode", "autopilot"], inst],
               "yolo": [[*skill, "--yolo"], inst], "allow tool": [[*skill, "--allow-tool=shell"], inst],
               "allow all": [[*skill, "--allow-all"], inst], "secret env": [[*skill, "--secret-env-vars", "X"], inst],
               "add dir": [skill, [*inst, "--add-dir", "/tmp"]], "log dir": [skill, [*inst, "--log-dir", "/tmp"]],
               "login": [skill, [cli, "login"]], "auth": [skill, [cli, "auth", "status"]], "update": [skill, [cli, "update"]],
               "mcp": [skill, [cli, "mcp", "list"]], "skill disable": [[cli, "skill", "disable", "x"], inst],
               "skill enable": [[cli, "skill", "enable", "x"], inst], "plugin install": [skill, [cli, "plugin", "install", "x"]],
               "a third command": [skill, inst, [cli, "instruction", "list"]], "one command": [skill], "no command": [],
               "a shell string": [["/bin/sh", "-c", "copilot skill list --json"], inst], "another binary": [["/bin/ls", *skill[1:]], inst],
               "another plugin directory": [[cli, "--plugin-dir", "/etc", "skill", "list", "--json"], inst],
               "a plugin directory on the instruction listing": [skill, [cli, "--plugin-dir", plugin, "instruction", "list", "--json"]],
               "plain text output": [[cli, "--plugin-dir", plugin, "skill", "list"], inst], "reordered": [inst, skill]}
        for label, commands in bad.items():
            with self.subTest(label=label), mock.patch.object(hi, "listing_commands", lambda p, c=commands: c):
                self.assertEqual(hi.structural_blockers(plan), ["argv-not-listing-only"])

    def test_an_environment_that_is_not_the_closed_credential_free_set_is_blocked(self):
        rig = Rig(self)
        plan = rig.plan()
        env = hi.listing_env(plan)
        self.assertEqual(set(env), ENV_KEYS)  # the counter-control: the real builder is exactly the closed set
        self.assertEqual((env["PATH"], env["LANG"]), ("/usr/bin:/bin", "C"))
        for key in ("GH_TOKEN", "GITHUB_TOKEN", "COPILOT_GITHUB_TOKEN", "HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY", "NODE_EXTRA_CA_CERTS",
                    "SSL_CERT_FILE", "NODE_OPTIONS"):
            with self.subTest(extra=key), mock.patch.object(hi, "listing_env", lambda p, k=key: {**env, k: "x"}):
                self.assertEqual(hi.structural_blockers(plan), ["env-not-credential-free"])
        with mock.patch.object(hi, "listing_env", lambda p: without(env, "LANG")):
            self.assertEqual(hi.structural_blockers(plan), ["env-not-credential-free"])
        for key in ("HOME", "TMPDIR", "COPILOT_HOME"):
            with self.subTest(token_in=key), mock.patch.object(hi, "listing_env", lambda p, k=key: {**env, k: PAT}):
                self.assertEqual(hi.structural_blockers(plan), ["env-not-credential-free"])
        with mock.patch.object(hi, "listing_env", lambda p: {**env, "HOME": "Bearer abc"}):
            self.assertEqual(hi.structural_blockers(plan), ["env-not-credential-free"])

    def test_the_host_environment_never_reaches_the_listing_environment(self):
        rig = Rig(self)
        host = {"GH_TOKEN": PAT, "GITHUB_TOKEN": PAT, "COPILOT_GITHUB_TOKEN": PAT, "HTTPS_PROXY": "http://127.0.0.1:1", "NODE_OPTIONS": "--x"}
        with mock.patch.dict(os.environ, host):
            env = hi.listing_env(rig.plan())
            self.assertEqual(hi.structural_blockers(rig.plan()), [])
        self.assertEqual(set(env), ENV_KEYS)
        self.assertNotIn(PAT, json.dumps(env))
        self.assertEqual((env["HOME"], env["COPILOT_HOME"], env["TMPDIR"]), (rig.plan()["home"], rig.plan()["copilot_home"], rig.plan()["tmpdir"]))
        self.assertEqual((env["COPILOT_AUTO_UPDATE"], env["COPILOT_PLUGIN_DIR_ONLY"], env["COPILOT_SYSTEM_PROXY"]), ("false", "true", "false"))

    def test_the_blockers_come_in_the_closed_order_and_each_code_is_named(self):
        self.assertEqual(hi.BLOCKERS, ("plan-malformed", "profile-unparsable", "profile-not-deny-default", "profile-import",
                                       "profile-network-permit", "cli-identity", "argv-not-listing-only", "env-not-credential-free",
                                       "network-proof-unavailable", "network-reachable"))
        rig = Rig(self)
        text = "(import \"x.sb\")\n" + rig.raw.replace("(deny default)", "(allow default)")
        got = hi.structural_blockers(rig.plan(profile=text, cli_sha256="0" * 64))
        self.assertEqual(got, ["profile-not-deny-default", "profile-import", "profile-network-permit", "cli-identity"])
        self.assertEqual(got, [b for b in hi.BLOCKERS if b in got])


# ---------------------------------------------------------------------------- the refusals
class NotRun(unittest.TestCase):
    """A plan that fails a structural gate is refused before anything starts or is written. The record says not-run and names the one
    blocker, and a listing is never in it."""

    def refuse(self, rig, plan, blockers):
        before = rig.files()
        with RunSpy() as spy:
            record = hi.run_listing(plan)
        self.assertEqual((record["status"], record["blockers"], record["problems"]), ("not-run", blockers, []))
        self.assertEqual((record["skills"], record["instructions"]), (None, None))
        self.assertEqual(record["proof"], {"structural": False, "os": None})
        self.assertEqual(spy.calls, [])  # not even the probes
        self.assertEqual(rig.files(), before)  # no profile file, no settings file
        self.assertEqual(sorted(p.name for p in rig.copilot_home.iterdir()), [])

    def test_each_structural_blocker_refuses_the_run_alone(self):
        rig = Rig(self)
        cases = {"plan-malformed": rig.plan(prompt="a request"),
                 "profile-unparsable": rig.plan(profile=rig.profile + "("),
                 "profile-not-deny-default": rig.plan(profile=rig.profile.replace("(deny default)", "(allow default)")),
                 "profile-import": rig.plan(profile="(import \"system.sb\")\n" + rig.profile),
                 "profile-network-permit": rig.plan(profile=rig.raw),
                 "cli-identity": rig.plan(cli_sha256="0" * 64)}
        for code, plan in cases.items():
            with self.subTest(blocker=code):
                self.refuse(rig, plan, [code])

    def test_a_listing_that_would_carry_a_prompt_or_a_credential_is_refused_before_anything_starts(self):
        rig = Rig(self)
        plan = rig.plan()
        skill = [plan["cli"], "--plugin-dir", plan["plugin_dir"], "skill", "list", "--json"]
        instruction = [plan["cli"], "instruction", "list", "--json"]
        with mock.patch.object(hi, "listing_commands", lambda p: [[*skill, "-p", "do the work"], instruction]):
            self.refuse(rig, plan, ["argv-not-listing-only"])
        env = hi.listing_env(plan)
        with mock.patch.object(hi, "listing_env", lambda p: {**env, "COPILOT_GITHUB_TOKEN": PAT}):
            self.refuse(rig, plan, ["env-not-credential-free"])

    def test_the_counter_control_is_the_same_plan_without_the_defect(self):
        rig = Rig(self)
        with RunSpy():
            self.assertEqual(hi.run_listing(rig.plan())["status"], "listed")


# ---------------------------------------------------------------------------- the listing
def closed_env(rig):
    plan = rig.plan()
    return {"PATH": "/usr/bin:/bin", "LANG": "C", "HOME": plan["home"], "COPILOT_HOME": plan["copilot_home"], "TMPDIR": plan["tmpdir"],
            "COPILOT_AUTO_UPDATE": "false", "COPILOT_PLUGIN_DIR_ONLY": "true", "COPILOT_SYSTEM_PROXY": "false"}


GOOD_SKILL = {"name": "alpha", "source": "plugin", "enabled": True, "path": "/x/y"}


@NEEDS_SANDBOX
class Listing(unittest.TestCase):
    def run_it(self, rig, plan=None, **kw):
        with RunSpy() as spy:
            record = hi.run_listing(plan or rig.plan(), **kw)
        return record, spy

    def test_when_both_listings_answer_the_record_is_listed_after_five_spawns_in_the_closed_order(self):
        rig = Rig(self)
        plan = rig.plan()
        before = rig.files()
        record, spy = self.run_it(rig, plan)
        self.assertEqual((record["status"], record["blockers"], record["problems"]), ("listed", [], []))
        self.assertEqual(record["proof"], {"structural": True, "os": True})
        sb = [hi.SANDBOX_EXEC, "-f", str(rig.base / "inventory.sb")]
        self.assertEqual(len(spy.calls), 5)
        self.assertEqual(spy.calls[0]["cmd"][:2], ["/bin/bash", "-c"])  # the unsandboxed connect
        self.assertEqual(spy.calls[1]["cmd"][:4], [hi.SANDBOX_EXEC, "-f", str(rig.base / "inventory-probe.sb"), "/bin/bash"])
        self.assertEqual(spy.calls[2]["cmd"][:4], [*sb, "/bin/bash"])  # the denied connect, under the listing profile itself
        self.assertEqual([c["cmd"] for c in spy.calls[3:]],
                         [[*sb, plan["cli"], "--plugin-dir", plan["plugin_dir"], "skill", "list", "--json"],
                          [*sb, plan["cli"], "instruction", "list", "--json"]])
        for call in spy.calls:
            self.assertEqual(call["env"], closed_env(rig))
            self.assertEqual(call["cwd"], plan["cwd"])
        self.assertEqual((rig.base / "inventory.sb").read_text(), plan["profile"])
        self.assertEqual(sorted(set(rig.files()) - set(before)), ["copilot-home/settings.json", "inventory.sb"])  # the only two writes
        self.assertEqual(record["skills"], [{**SKILL_ROW, "path": f"{rig.plugin}/.github/skills/alpha"}])
        self.assertEqual(record["instructions"], [dict(INSTRUCTION_ROW)])

    def test_the_settings_file_is_the_one_the_h02_launch_wrote_for_the_three_builtins(self):
        rig = Rig(self)
        self.run_it(rig)
        wrote = json.loads(H02_EVIDENCE.read_text())["builtin_skills_disabled"]["wrote"]["sha256"]
        self.assertEqual(common.sha256_file(rig.copilot_home / "settings.json"), wrote)
        self.assertEqual(hl.skill_disable("A"), BUILTINS)  # the list that the launch of arm A disables
        longer = Rig(self, arm="B", disabled=["pr-stack", "zeta", "alpha"])
        self.run_it(longer)
        self.assertEqual(json.loads((longer.copilot_home / "settings.json").read_text()), {"disabledSkills": ["pr-stack", "zeta", "alpha"]})

    def test_a_different_settings_file_in_the_run_home_is_a_conflict_and_nothing_is_listed(self):
        rig = Rig(self)
        other = '{"disabledSkills": ["other"]}\n'
        (rig.copilot_home / "settings.json").write_text(other)
        record, spy = self.run_it(rig)
        self.assertEqual((record["status"], record["problems"], record["blockers"]), ("failed", ["settings-conflict"], []))
        self.assertEqual((record["skills"], record["instructions"]), (None, None))
        self.assertEqual(spy.listings(rig), [])
        self.assertEqual((rig.copilot_home / "settings.json").read_text(), other)  # left as it was found

    def test_the_same_settings_file_already_there_is_not_a_conflict(self):
        rig = Rig(self)
        self.run_it(rig)
        record, _ = self.run_it(rig)  # a second run over the same run home writes the same bytes
        self.assertEqual((record["status"], record["problems"]), ("listed", []))

    def test_each_way_a_listing_can_fail_has_its_own_code_and_no_other(self):
        for label, script, code, failed in (("skill exit", dict(skill_exit=3), "skill-list-exit", "skills"),
                                            ("skill text", dict(skill_text="not json"), "skill-list-unparsable", "skills"),
                                            ("instruction exit", dict(instruction_exit=1), "instruction-list-exit", "instructions"),
                                            ("instruction text", dict(instruction_text="{}"), "instruction-list-unparsable", "instructions")):
            with self.subTest(label=label):
                rig = Rig(self, **script)
                record, _ = self.run_it(rig)
                self.assertEqual((record["status"], record["problems"], record["blockers"]), ("failed", [code], []))
                self.assertIsNone(record[failed])  # a failed listing leaves no rows, even when it printed some
                self.assertIsNotNone(record["instructions" if failed == "skills" else "skills"])  # the other listing still answered

    def test_a_row_that_is_not_the_cli_shape_is_unparsable_and_an_extra_key_or_a_missing_optional_one_is_not(self):
        bad_skills = {"no path": [without(GOOD_SKILL, "path")], "path not a string": [{**GOOD_SKILL, "path": 7}],
                      "enabled not a bool": [{**GOOD_SKILL, "enabled": "yes"}], "name not a string": [{**GOOD_SKILL, "name": 7}],
                      "name with a space": [{**GOOD_SKILL, "name": "bad name"}], "empty name": [{**GOOD_SKILL, "name": ""}],
                      "source not a string": [{**GOOD_SKILL, "source": 7}], "row not a mapping": ["alpha"], "a mapping, not a list": {"a": 1},
                      "a number": 7}
        for label, skills in bad_skills.items():
            with self.subTest(skills=label):
                record, _ = self.run_it(Rig(self, skills=skills))
                self.assertEqual((record["status"], record["problems"]), ("failed", ["skill-list-unparsable"]))
        bad_instructions = {"no id": [without(INSTRUCTION_ROW, "id")], "no label": [without(INSTRUCTION_ROW, "label")],
                            "no source path": [without(INSTRUCTION_ROW, "sourcePath")], "source path not a string": [{**INSTRUCTION_ROW, "sourcePath": 7}],
                            "default flag not a bool": [{**INSTRUCTION_ROW, "defaultDisabled": "no"}], "row not a mapping": ["x"],
                            "a mapping, not a list": {"a": 1}}
        for label, rows in bad_instructions.items():
            with self.subTest(instructions=label):
                record, _ = self.run_it(Rig(self, instructions=rows))
                self.assertEqual((record["status"], record["problems"]), ("failed", ["instruction-list-unparsable"]))
        ok = Rig(self, skills=[{**GOOD_SKILL, "source": None, "secret": "kept?"}, {"name": "beta", "path": "/x/z"}],
                 instructions=[{"id": "i", "label": "l", "sourcePath": "p", "extra": "kept?"}])
        record, _ = self.run_it(ok)
        self.assertEqual((record["status"], record["problems"]), ("listed", []))
        self.assertEqual(record["skills"], [{"name": "alpha", "source": None, "enabled": True, "path": "/x/y"},
                                            {"name": "beta", "source": None, "enabled": True, "path": "/x/z"}])  # an absent flag reads as enabled
        self.assertEqual(record["instructions"], [{"id": "i", "label": "l", "location": None, "type": None, "sourcePath": "p",
                                                   "defaultDisabled": None}])
        self.assertNotIn("kept?", json.dumps(record))

    def test_a_listing_that_does_not_finish_is_killed_and_recorded_as_a_timeout(self):
        # a shell builtin loop, since the profile does not allow another program to start
        rig = Rig(self, before='if [[ "$*" == *"skill list"* ]]; then while :; do :; done; fi')
        record, spy = self.run_it(rig, timeout=2)
        self.assertEqual((record["status"], record["problems"]), ("failed", ["timeout"]))
        self.assertIsNone(record["skills"])
        self.assertIsNotNone(record["instructions"])
        self.assertEqual(spy.listings(rig)[0]["timeout"], 2)
        self.assertEqual(spy.probes()[0]["timeout"], 20)  # the proof's own bound does not follow the listing's

    def test_a_listing_command_that_cannot_start_is_did_not_start(self):
        rig = Rig(self)
        gone = {"exit": None, "stdout": "", "stderr": "", "timed_out": False, "missing": True}
        with RunSpy(fake=lambda cmd: gone if str(rig.cli) in cmd else None):
            record = hi.run_listing(rig.plan())
        self.assertEqual((record["status"], record["problems"]), ("failed", ["did-not-start"]))
        self.assertEqual((record["skills"], record["instructions"]), (None, None))

    def test_a_listing_that_writes_into_the_working_directory_is_recorded_and_a_write_elsewhere_is_not(self):
        rig = Rig(self, before="echo x > ./stray.txt")
        record, _ = self.run_it(rig)
        self.assertEqual((record["status"], record["problems"]), ("failed", ["cwd-modified"]))
        self.assertTrue((rig.repo / "stray.txt").exists())
        elsewhere = Rig(self, before='echo x > "$COPILOT_HOME/elsewhere.txt"')
        record, _ = self.run_it(elsewhere)
        self.assertEqual((record["status"], record["problems"]), ("listed", []))
        self.assertTrue((elsewhere.copilot_home / "elsewhere.txt").exists())

    def test_the_command_sees_only_the_closed_environment_and_cannot_open_a_connection(self):
        with socket.socket() as server:
            server.bind(("127.0.0.1", 0))
            server.listen(8)
            port = server.getsockname()[1]
            connect = f"exec 3<>/dev/tcp/127.0.0.1/{port}"
            self.assertEqual(common.run(["/bin/bash", "-c", connect])["exit"], 0)  # the counter-control: the listener is reachable
            rig = Rig(self, before=f'export -p > "$COPILOT_HOME/env.txt"\n(' + connect + ') 2>/dev/null; echo $? > "$COPILOT_HOME/net.txt"')
            record, _ = self.run_it(rig)
        self.assertEqual((record["status"], record["problems"]), ("listed", []))
        keys = set(re.findall(r"^declare -x ([A-Za-z_][A-Za-z0-9_]*)=", (rig.copilot_home / "env.txt").read_text(), re.M))
        self.assertEqual(keys - {"OLDPWD", "PWD", "SHLVL", "_"}, ENV_KEYS)  # the shell adds those four itself
        self.assertNotEqual((rig.copilot_home / "net.txt").read_text().strip(), "0")

    def test_the_host_environment_is_not_passed_to_any_spawn(self):
        rig = Rig(self)
        with mock.patch.dict(os.environ, {"GH_TOKEN": PAT, "GITHUB_TOKEN": PAT, "COPILOT_GITHUB_TOKEN": PAT, "HTTPS_PROXY": "http://127.0.0.1:1"}):
            record, spy = self.run_it(rig)
        self.assertEqual(record["status"], "listed")
        for call in spy.calls:
            self.assertEqual(call["env"], closed_env(rig))
        self.assertNotIn(PAT, json.dumps(spy.calls))


# ---------------------------------------------------------------------------- the operating-system proof
@NEEDS_SANDBOX
class NetworkProof(unittest.TestCase):
    FAIL = {"exit": 1, "stdout": "", "stderr": "", "timed_out": False}
    TIMED_OUT = {"exit": None, "stdout": "", "stderr": "", "timed_out": True}
    MISSING = {"exit": None, "stdout": "", "stderr": "", "timed_out": False, "missing": True}

    def test_the_proof_passes_for_the_stripped_profile_with_its_two_controls_and_leaves_no_probe_profile(self):
        rig = Rig(self)
        seen = {}

        def peek(cmd):
            if len(cmd) > 2 and cmd[2].endswith("inventory-probe.sb"):
                seen["probe"] = Path(cmd[2]).read_text()
            return None
        with RunSpy(fake=peek) as spy:
            self.assertEqual(hi.network_proof(rig.plan()), [])
        self.assertEqual(len(spy.calls), 3)
        self.assertTrue(seen["probe"].startswith(rig.profile))  # the control is the listing profile plus one permit for the listener
        self.assertRegex(seen["probe"][len(rig.profile):], r'^\s*\(allow network-outbound \(remote ip "localhost:\d+"\)\)\s*$')
        self.assertFalse((rig.base / "inventory-probe.sb").exists())

    def test_a_profile_that_leaves_the_network_open_is_reported_reachable(self):
        rig = Rig(self)
        for label, text in (("a blanket outbound permit", rig.profile + "(allow network-outbound)\n"),
                            ("allow default", "(version 1)\n(allow default)\n")):
            with self.subTest(label=label):
                self.assertEqual(hi.network_proof(rig.plan(profile=text)), ["network-reachable"])

    def test_the_os_proof_alone_does_not_catch_the_proxy_port_permit_so_the_structural_gate_does(self):
        rig = Rig(self)
        self.assertEqual(hi.network_proof(rig.plan(profile=rig.raw)), [])  # it permits one fixed port and not the probe's listener
        self.assertEqual(hi.structural_blockers(rig.plan(profile=rig.raw)), ["profile-network-permit"])

    def test_a_missing_sandbox_exec_means_the_proof_cannot_be_made_and_nothing_is_spawned(self):
        rig = Rig(self)
        with mock.patch.object(hi, "SANDBOX_EXEC", "/nonexistent/sandbox-exec"), RunSpy() as spy:
            self.assertEqual(hi.network_proof(rig.plan()), ["network-proof-unavailable"])
        self.assertEqual(spy.calls, [])

    def test_a_probe_that_cannot_tell_a_denial_from_another_failure_means_the_proof_cannot_be_made(self):
        rig = Rig(self)
        is_probe = lambda cmd, name: cmd[0] == hi.SANDBOX_EXEC and cmd[2].endswith(name)  # noqa: E731
        broken = {"the unsandboxed connect fails": lambda cmd: self.FAIL if cmd[0] == "/bin/bash" else None,
                  "the connect that has its permit fails": lambda cmd: self.FAIL if is_probe(cmd, "inventory-probe.sb") else None,
                  "the denied connect times out": lambda cmd: self.TIMED_OUT if is_probe(cmd, "/inventory.sb") else None,
                  "the denied connect cannot start": lambda cmd: self.MISSING if is_probe(cmd, "/inventory.sb") else None}
        for label, fake in broken.items():
            with self.subTest(label=label), RunSpy(fake=fake):
                self.assertEqual(hi.network_proof(rig.plan()), ["network-proof-unavailable"])
                self.assertFalse((rig.base / "inventory-probe.sb").exists())
        with RunSpy(fake=lambda cmd: None):
            self.assertEqual(hi.network_proof(rig.plan()), [])  # the counter-control: with no fake the same plan passes

    def test_through_the_runner_an_os_blocker_refuses_after_the_probes_and_before_any_listing_or_settings(self):
        rig = Rig(self)
        plan = rig.plan(profile=rig.profile + "(allow network-outbound)\n")
        with mock.patch.object(hi, "structural_blockers", lambda p: []), RunSpy() as spy:
            record = hi.run_listing(plan)
        self.assertEqual((record["status"], record["blockers"], record["problems"]), ("not-run", ["network-reachable"], []))
        self.assertEqual(record["proof"], {"structural": True, "os": False})
        self.assertEqual(spy.listings(rig), [])
        self.assertFalse((rig.copilot_home / "settings.json").exists())
        gone = Rig(self)
        with mock.patch.object(hi, "SANDBOX_EXEC", "/nonexistent/sandbox-exec"), RunSpy() as spy:
            record = hi.run_listing(gone.plan())
        self.assertEqual((record["status"], record["blockers"]), ("not-run", ["network-proof-unavailable"]))
        self.assertEqual(spy.calls, [])


# ---------------------------------------------------------------------------- what the receipt and the audit get
def listed(skills, instructions):
    return {"status": "listed", "blockers": [], "problems": [], "proof": {"structural": True, "os": True}, "skills": skills,
            "instructions": instructions}


class Public(unittest.TestCase):
    def setUp(self):
        self.rig = Rig(self)
        self.plan = self.rig.plan()
        plugin, repo = self.plan["plugin_dir"], self.plan["cwd"]
        self.skills = [{"name": "zeta", "source": "plugin", "enabled": True, "path": f"{plugin}/.github/skills/zeta"},
                       {"name": "alpha", "source": "plugin", "enabled": False, "path": f"{plugin}/.github/skills/alpha"},
                       {"name": "mine", "source": "project", "enabled": True, "path": f"{repo}/.github/skills/mine"},
                       {"name": "pr-stack", "source": "builtin", "enabled": False, "path": "/opt/builtin/pr-stack"}]
        self.instructions = [dict(INSTRUCTION_ROW),
                             {"id": "x", "label": "X", "location": "user", "type": "model", "sourcePath": "/etc/passwd", "defaultDisabled": True},
                             {"id": "y", "label": "Y", "location": None, "type": None, "sourcePath": "../outside.md", "defaultDisabled": None}]

    def test_the_public_entry_has_the_closed_keys_counts_and_rows_sorted_by_name_with_where_each_is_rooted(self):
        entry = hi.public(listed(self.skills, self.instructions), self.plan)
        self.assertEqual(sorted(entry), ["arm", "blockers", "instructions", "problems", "proof", "skills", "status"])
        self.assertEqual((entry["arm"], entry["status"], entry["blockers"], entry["problems"]), ("A", "listed", [], []))
        self.assertEqual(entry["proof"], {"structural": True, "os": True})
        self.assertEqual((entry["skills"]["count"], entry["skills"]["enabled"], entry["skills"]["disabled"]), (4, 2, 2))
        self.assertEqual(entry["skills"]["rows"], [{"name": "alpha", "source": "plugin", "enabled": False, "rooted_at": "plugin"},
                                                   {"name": "mine", "source": "project", "enabled": True, "rooted_at": "cwd"},
                                                   {"name": "pr-stack", "source": "builtin", "enabled": False, "rooted_at": "other"},
                                                   {"name": "zeta", "source": "plugin", "enabled": True, "rooted_at": "plugin"}])
        self.assertEqual(entry["instructions"]["count"], 3)
        self.assertEqual([(r["id"], r["source_path"], r["default_disabled"]) for r in entry["instructions"]["rows"]],
                         [("model-agents-md", "AGENTS.md", False), ("x", "<outside>", True), ("y", "<outside>", None)])

    def test_the_public_entry_holds_no_machine_path_and_no_raw_output(self):
        text = json.dumps(hi.public(listed(self.skills, self.instructions), self.plan))
        for word in (str(self.rig.base), "/tmp", "/private", str(Path.home()), "/opt/", "/etc/", "passwd", "outside.md", "stdout", "stderr"):
            self.assertNotIn(word, text, word)

    def test_a_refused_or_failed_record_keeps_its_codes_and_has_no_rows(self):
        not_run = {"status": "not-run", "blockers": ["cli-identity"], "problems": [], "proof": {"structural": False, "os": None},
                   "skills": None, "instructions": None}
        failed = {"status": "failed", "blockers": [], "problems": ["timeout"], "proof": {"structural": True, "os": True}, "skills": None,
                  "instructions": listed([], [INSTRUCTION_ROW])["instructions"]}
        entry = hi.public(not_run, self.plan)
        self.assertEqual((entry["status"], entry["blockers"], entry["skills"], entry["instructions"]), ("not-run", ["cli-identity"], None, None))
        entry = hi.public(failed, self.plan)
        self.assertEqual((entry["status"], entry["problems"], entry["skills"]), ("failed", ["timeout"], None))
        self.assertEqual(entry["instructions"]["count"], 1)


class HostReport(unittest.TestCase):
    def test_only_a_listed_record_gives_a_report(self):
        rig = Rig(self)
        self.assertIsNone(hi.host_report({"status": "failed", "skills": None, "instructions": None}, rig.plan()))
        self.assertIsNone(hi.host_report({"status": "not-run", "skills": None, "instructions": None}, rig.plan()))
        self.assertIsNotNone(hi.host_report(listed([], []), rig.plan()))

    def test_the_report_has_the_enabled_skills_and_the_instruction_files_and_never_claims_to_be_complete(self):
        rig = Rig(self)
        plan = rig.plan()
        skills = [{"name": "jig:alpha", "source": "plugin", "enabled": True, "path": f"{rig.plugin}/.github/skills/alpha"},
                  {"name": "beta", "source": "plugin", "enabled": False, "path": f"{rig.plugin}/.github/skills/beta"}]
        report = hi.host_report(listed(skills, [dict(INSTRUCTION_ROW)]), plan)
        self.assertEqual(report, {"complete": False, "hooks": [], "ran": [], "surfaces": [
            {"role": "skill", "name": "alpha", "path": f"{rig.plugin}/.github/skills/alpha"},
            {"role": "instruction", "name": "AGENTS.md", "path": f"{rig.repo}/AGENTS.md"}]})
        checked = ha._host(report)  # the audit accepts it as a host report
        self.assertIs(checked["complete"], False)
        self.assertEqual(len(checked["surfaces"]), 2)

    def test_the_listing_of_a_run_feeds_the_report_end_to_end(self):
        rig = Rig(self)
        with RunSpy():
            record = hi.run_listing(rig.plan())
        report = hi.host_report(record, rig.plan())
        self.assertEqual([s["role"] for s in report["surfaces"]], ["skill", "instruction"])


class AuditTakesTheListing(unittest.TestCase):
    """The listing is observation that the audit already knows how to read. It can add a shadowing finding and it can never complete the
    host: agents, hook files and hook dispatch are not in a listing, so property 3 never reads PASS from it."""

    def audit(self, *, enabled):
        w = ta.World(self, host=None, discovery=None, export_files={".claude/skills/spec-workflow/SKILL.md": "# target skill\n"})
        inputs = w.inputs()
        for arm in ta.ARMS:
            rows = [{"name": "spec-workflow", "source": "plugin", "enabled": True, "path": str(w.runtime[arm] / ".github/skills/spec-workflow")},
                    {"name": "spec-workflow", "source": "project", "enabled": enabled, "path": str(w.export / ".claude/skills/spec-workflow")}]
            inputs[arm]["host"] = hi.host_report(listed(rows, []), {"cwd": str(w.ws[arm])})
        return ha.audit(inputs)

    def test_an_enabled_skill_that_the_host_loads_from_the_target_is_shadowing_and_a_disabled_one_is_not(self):
        shadowed = self.audit(enabled=True)["arms"]["A"]["properties"]["3"]
        self.assertEqual(shadowed["status"], "FAIL")
        self.assertIn("target-surface-shadows", shadowed["codes"])
        clear = self.audit(enabled=False)["arms"]["A"]["properties"]["3"]  # the counter-control: the same tree with the skill disabled
        self.assertNotIn("target-surface-shadows", clear["codes"])

    def test_a_listing_alone_leaves_property_three_unknown_and_the_outcome_blocked(self):
        result = self.audit(enabled=False)
        for arm in ta.ARMS:
            p3 = result["arms"][arm]["properties"]["3"]
            self.assertEqual(p3["status"], "UNKNOWN")
            self.assertIn("host-surface-unlisted", p3["codes"])
            self.assertIn("hook-dispatch-unobserved", p3["codes"])
        self.assertEqual(result["outcome"], "AUDIT: BLOCKED")
        self.assertIs(result["ready_for_live"], False)


# ---------------------------------------------------------------------------- spies on every path the runner must never reach
def launch_functions():
    return sorted(n for n, f in inspect.getmembers(hl, inspect.isfunction) if f.__module__ == hl.__name__ and not n.startswith("_"))


class LaunchSpies:
    """A raising spy on every public function of the launch wrapper's module."""

    def __init__(self):
        self.fired = []

    def __enter__(self):
        self.stack = contextlib.ExitStack()
        for name in launch_functions():
            def fire(*args, _name=name, **kw):
                self.fired.append(_name)
                raise AssertionError(f"spy fired: h04_launch.{_name}")
            self.stack.enter_context(mock.patch.object(hl, name, fire))
        return self

    def __exit__(self, *exc):
        return self.stack.__exit__(*exc)


class Spied(unittest.TestCase):
    def test_every_public_launch_function_and_every_standard_spy_can_fire(self):
        names = launch_functions()
        for must in ("build_h04_launch", "build_workspace", "capture_h02", "remove_workspace", "request_text", "arm_snapshot",
                     "skill_disable", "load_golden", "compare_to_golden"):
            self.assertIn(must, names)
        with LaunchSpies() as spies:
            for name in names:
                with self.assertRaises(AssertionError):
                    getattr(hl, name)()
        self.assertEqual(spies.fired, names)
        with seam.Spies() as std:
            for call in (lambda: d.preflight_only(), lambda: d.run_trial(), lambda: d.verify_identity(), lambda: d.RealUpstream()):
                with self.assertRaises(AssertionError):
                    call()
        self.assertFalse(std.untouched())

    @NEEDS_SANDBOX
    def test_the_runner_called_directly_fires_no_standard_spy_and_no_launch_spy_whether_it_lists_or_refuses(self):
        listing, refused = Rig(self), Rig(self)
        with seam.Spies() as std, LaunchSpies() as launch:
            self.assertEqual(hi.run_listing(listing.plan())["status"], "listed")
            self.assertEqual(hi.run_listing(refused.plan(profile=refused.raw))["status"], "not-run")
        self.assertTrue(std.untouched())
        self.assertEqual((std.order, launch.fired), ([], []))

    def test_the_runner_never_reads_a_credential_from_the_host_environment(self):
        rig = Rig(self)
        with mock.patch.dict(os.environ, {"GH_TOKEN": PAT, "GITHUB_TOKEN": PAT, "COPILOT_GITHUB_TOKEN": PAT}):
            self.assertEqual(hi.listing_env(rig.plan())["PATH"], "/usr/bin:/bin")
            self.assertEqual(hi.structural_blockers(rig.plan()), [])
        self.assertNotIn(PAT, json.dumps(hi.listing_env(rig.plan())))


# ---------------------------------------------------------------------------- the module
class ModuleShape(unittest.TestCase):
    SOURCE = (HERE / "h04_inventory.py").read_text()

    def test_the_runner_is_a_library_with_no_entry_point_of_its_own(self):
        self.assertEqual(seam.discover([HERE / "h04_inventory.py"]), set())

    def test_the_runner_names_no_launch_credential_network_grader_or_trusted_path_code(self):
        for word in ("Popen", "subprocess", "urllib", "http.client", "gh auth", "h04_launch", "c3_driver", "c3_proxy", "grading", "approve",
                     "i-have-owner-approval", "hidden", "calibrate", "oracle", "GhAuthToken", "RealUpstream", "verify_identity",
                     "preflight_only", "run_trial", "os.environ", "getenv", "dispatch_live", "build_h04_launch"):
            self.assertNotIn(word, self.SOURCE, word)

    def test_the_runner_imports_only_the_standard_modules_it_needs_and_the_run_helper(self):
        names = set()
        for node in ast.walk(ast.parse(self.SOURCE)):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
        self.assertEqual(names, {"__future__", "common", "json", "os", "re", "socket", "sys", "pathlib"})

    def test_the_runner_spawns_only_through_the_shared_run_helper(self):
        calls = {f"{n.func.value.id}.{n.func.attr}" for n in ast.walk(ast.parse(self.SOURCE))
                 if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and isinstance(n.func.value, ast.Name)}
        self.assertIn("common.run", calls)
        self.assertEqual({c for c in calls if c.split(".")[0] in ("os", "subprocess", "socket") and c.split(".")[1] in
                          ("system", "popen", "spawn", "exec", "execv", "execve", "fork", "run", "Popen", "call", "check_call", "check_output")}, set())

    def test_the_closed_names_are_the_ones_the_spec_lists(self):
        self.assertEqual(hi.SANDBOX_EXEC, isolation.SANDBOX_EXEC)
        self.assertEqual(hi.STATUSES, ("listed", "failed", "not-run"))
        self.assertEqual(hi.PROBLEMS, ("settings-conflict", "did-not-start", "timeout", "skill-list-exit", "skill-list-unparsable",
                                       "instruction-list-exit", "instruction-list-unparsable", "cwd-modified"))
        self.assertEqual(hi.ENV_KEYS, frozenset(ENV_KEYS))
        self.assertEqual(hi.PLAN_KEYS, frozenset(KEYS))


if __name__ == "__main__":
    unittest.main()
