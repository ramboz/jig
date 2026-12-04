"""H04 H5: the H04 launch wrapper (pure), the workspace copy, and the comparisons with the H2a goldens and between the two arms.

Offline. The wrapper calls the driver's two pure builders and starts nothing: no CLI, no credential source, no network, no model
request. The tokens are made-up strings from `new_dummy_pat()`. These tests never import the trusted path."""
import copy
import os
import random
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import common  # noqa: E402
import export_h04  # noqa: E402
import h04_launch as hl  # noqa: E402
import h04_norm as hn  # noqa: E402

ARMS = ("A", "B")
DEV = "/Library/Developer/CommandLineTools"
FIVE = (("the request", "-p"), ("the model", "--model"), ("the effort pair", "--reasoning-effort"),
        ("the credit limit", "--max-ai-credits"), ("the autopilot continues", "--max-autopilot-continues"))


def after(argv, flag):
    return argv[argv.index(flag) + 1]


def launch(case, arm, **kw):
    """One H04 launch in a fresh run directory, with a random proxy port and a fresh dummy token."""
    base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
    case.addCleanup(shutil.rmtree, base, ignore_errors=True)
    kw.setdefault("proxy_port", random.randint(20000, 60000))
    kw.setdefault("dummy_token", d.new_dummy_pat())
    return hl.build_h04_launch(arm, base=base, **kw)


def changed(cap, edit):
    out = copy.deepcopy(cap)
    edit(out)
    return out


def set_after(flag, value):
    return lambda c: c["argv"].__setitem__(c["argv"].index(flag) + 1, value)


class H04Launch(unittest.TestCase):
    def test_the_argv_is_the_golden_argv_plus_exactly_the_new_allow_entries(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                cap = launch(self, arm)
                norm = hn.normalize(cap, hn.H04_COMPARISON)
                gold = hn.hide(hl.load_golden(arm))
                self.assertEqual(len(norm["argv"]), len(gold["argv"]) + len(hl.H04_ALLOW_ENTRIES))
                kept = [a for a in norm["argv"] if a not in hl.H04_ALLOW_ENTRIES]
                self.assertEqual(kept, gold["argv"])
                at = norm["argv"].index(hl.H04_ALLOW_ENTRIES[0])
                self.assertTrue(norm["argv"][at - 1].startswith("--allow-tool="))
                self.assertTrue(norm["argv"][at + len(hl.H04_ALLOW_ENTRIES)].startswith("--deny-tool="))
                self.assertEqual(hl.compare_to_golden(cap), [])

    def test_the_new_allow_entries_are_python_only_and_git_is_not_added_at_the_cli_layer(self):
        self.assertEqual(hl.H04_ALLOW_ENTRIES, ("--allow-tool=shell(python3:*)",))
        self.assertIn("shell(git:*)", d.ALLOW_TOOLS)

    def test_the_env_equals_the_golden_env_and_the_path_is_unchanged(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                cap = launch(self, arm)
                self.assertEqual(hn.normalize(cap, hn.H04_COMPARISON)["env"], hl.load_golden(arm)["env"])
                self.assertEqual(cap["env"]["PATH"].split(":")[-2:], ["/usr/bin", "/bin"])
                self.assertEqual(hl.INTERPRETER_DIR, None)

    def test_the_profile_is_the_golden_profile_plus_exactly_the_new_permit_lines(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                cap = launch(self, arm)
                norm = hn.normalize(cap, hn.H04_COMPARISON)["profile"]
                gold = hl.load_golden(arm)["profile"]
                self.assertTrue(norm.startswith(gold))
                self.assertEqual(norm[len(gold):], "\n".join(hl.validation_permits(hl.developer_dir())) + "\n")
                self.assertEqual(hl.compare_to_golden(cap), [])

    def test_the_new_permit_lines_are_read_and_exec_only_for_python_and_git(self):
        lines = hl.validation_permits(DEV)
        text = "\n".join(lines)
        for forbidden in ("file-write", "network", "mach-lookup", "(allow default)", "process-fork", "sysctl", "iokit", "signal"):
            self.assertNotIn(forbidden, text)
        execs = sorted(ln for ln in lines if "process-exec" in ln)
        self.assertEqual(execs, sorted([
            '(allow file-read* process-exec* (literal "/usr/bin/python3"))',
            f'(allow file-read* process-exec* (literal "{DEV}/usr/bin/python3"))',
            f'(allow file-read* process-exec* (subpath "{DEV}/Library/Frameworks/Python3.framework"))',
            '(allow file-read* process-exec* (literal "/usr/bin/git"))',
            f'(allow file-read* process-exec* (literal "{DEV}/usr/bin/git"))',
            f'(allow file-read* process-exec* (subpath "{DEV}/usr/libexec/git-core"))']))
        for ln in lines:
            self.assertTrue(ln.startswith("(allow file-read"), ln)
            self.assertNotIn("/Users/", ln)

    def test_the_two_permit_groups_are_separate_and_git_can_be_left_out(self):
        both = hl.validation_permits(DEV)
        no_git = hl.validation_permits(DEV, git=False)
        self.assertEqual(no_git, hl.python_permits(DEV))
        self.assertEqual(both, hl.python_permits(DEV) + hl.git_permits(DEV))
        self.assertFalse([ln for ln in no_git if "git" in ln])
        self.assertTrue([ln for ln in hl.git_permits(DEV) if "git" in ln])

    def test_each_group_reaches_the_developer_directory_its_own_shim_resolves(self):
        """The developer directory's `python3` is a link into the framework, so following it skips `usr/bin`. The shim reads the metadata of
        `usr/bin` itself, and the python group must name it and not lean on the git group."""
        with tempfile.TemporaryDirectory() as t:
            dev = Path(t).resolve() / "Developer"
            framework_bin = dev / "Library/Frameworks/Python3.framework/Versions/3.9/bin"
            framework_bin.mkdir(parents=True)
            (framework_bin / "python3.9").write_text("")
            (dev / "usr/bin").mkdir(parents=True)
            (dev / "usr/bin/python3").symlink_to("../../Library/Frameworks/Python3.framework/Versions/3.9/bin/python3.9")
            (dev / "usr/bin/git").write_text("")
            for sub in ("usr/lib", "SDKs", "usr/share/git-core", "usr/libexec/git-core"):
                (dev / sub).mkdir(parents=True)
            for name, lines in (("python", hl.python_permits(dev)), ("git", hl.git_permits(dev))):
                with self.subTest(group=name):
                    self.assertIn(f'(literal "{dev}/usr/bin")', lines[0])
            self.assertNotIn("git-core", hl.python_permits(dev)[0])

    def test_the_permits_follow_the_developer_directory(self):
        other = "/Applications/Xcode.app/Contents/Developer"
        text = "\n".join(hl.validation_permits(other))
        self.assertIn(f'"{other}/usr/bin/python3"', text)
        self.assertNotIn(DEV, text)

    def test_the_developer_directory_is_the_xcode_select_link_or_the_default(self):
        with mock.patch.object(os, "readlink", return_value="/opt/dev/CommandLineTools"):
            self.assertEqual(hl.developer_dir(), "/opt/dev/CommandLineTools")
        with mock.patch.object(os, "readlink", side_effect=OSError):
            self.assertEqual(hl.developer_dir(), DEV)

    def test_the_request_is_the_one_expected_raw_difference(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                cap = launch(self, arm)
                self.assertEqual(after(cap["argv"], "-p"), hl.request_text())
                self.assertNotEqual(after(cap["argv"], "-p"), d.FROZEN_PROMPT.read_text())
                self.assertEqual(after(hl.load_golden(arm)["argv"], "-p"), d.FROZEN_PROMPT.read_text())
                self.assertEqual(after(hn.normalize(cap, hn.H04_COMPARISON)["argv"], "-p"), "<REQUEST>")
                wrong = changed(cap, set_after("-p", d.FROZEN_PROMPT.read_text()))
                self.assertIn("the request is not the H04 request", hl.compare_to_golden(wrong))

    def test_the_h02_values_are_carried_and_labelled_pending_for_decision_a(self):
        self.assertEqual(hl.H02_VALUES_LABEL, "H02 value carried; decision (a) pending")
        for arm in ARMS:
            with self.subTest(arm=arm):
                cap = launch(self, arm)
                for key, flag in (("model", "--model"), ("reasoning_effort", "--reasoning-effort"),
                                  ("max_ai_credits", "--max-ai-credits"), ("max_autopilot_continues", "--max-autopilot-continues")):
                    self.assertEqual(after(cap["argv"], flag), d.APPROVED[key])
                self.assertEqual(hl.compare_to_golden(changed(cap, set_after("--model", "other-model"))), [])  # G7 hides it by design

    def test_a_changed_byte_that_is_no_placeholder_is_a_mismatch_against_the_golden(self):
        cap = launch(self, "A")
        cases = {
            "a flag": (lambda c: c["argv"].__setitem__(c["argv"].index("--no-ask-user"), "--no-ask-usex"), "argv["),
            "an env value": (lambda c: c["env"].__setitem__("LANG", "D"), "env[LANG]"),
            "a profile line": (lambda c: c.__setitem__("profile", c["profile"].replace("(deny default)", "(deny defaulx)")), "profile line"),
            "an added allow entry": (lambda c: c["argv"].insert(c["argv"].index("--deny-tool=shell(git push)"), "--allow-tool=shell(ls:*)"),
                                     "argv"),
            "an added permit": (lambda c: c.__setitem__("profile", c["profile"] + '(allow file-read* (subpath "/opt/x"))\n'), "profile line"),
        }
        for name, (edit, where) in cases.items():
            with self.subTest(change=name):
                found = hl.compare_to_golden(changed(cap, edit))
                self.assertTrue(found)
                self.assertTrue(any(f.startswith(where) for f in found), found)

    def test_a_missing_allow_entry_or_permit_is_a_mismatch(self):
        cap = launch(self, "B")
        no_allow = changed(cap, lambda c: c["argv"].remove(hl.H04_ALLOW_ENTRIES[0]))
        self.assertTrue(hl.compare_to_golden(no_allow))
        no_permit = changed(cap, lambda c: c.__setitem__("profile", c["profile"].replace(hl.git_permits(hl.developer_dir())[-1] + "\n", "")))
        self.assertTrue(hl.compare_to_golden(no_permit))

    def test_the_arms_read_the_same_request_bytes_through_the_h04_launch(self):
        a, b = launch(self, "A"), launch(self, "B")
        self.assertEqual(after(a["argv"], "-p").encode(), after(b["argv"], "-p").encode())
        with mock.patch.object(d, "build_launch", wraps=d.build_launch) as bl:
            launch(self, "A")
            launch(self, "B")
        self.assertEqual({c.kwargs["prompt"] for c in bl.call_args_list}, {hl.request_text()})
        self.assertEqual(common.sha256_bytes(hl.request_text().encode()), hl.H04_REQUEST_SHA256)

    def test_the_builder_calls_the_unmodified_driver_builders_once_each_and_never_edits_them(self):
        allow_before, deny_before = d.ALLOW_TOOLS, d.DENY_TOOLS
        with mock.patch.object(d, "build_launch", wraps=d.build_launch) as bl, \
                mock.patch.object(d, "worker_profile_for", wraps=d.worker_profile_for) as wp:
            launch(self, "A")
        self.assertEqual((bl.call_count, wp.call_count), (1, 1))
        self.assertEqual(wp.call_args.kwargs["extra_permits"], tuple(hl.validation_permits(hl.developer_dir())))
        self.assertEqual((d.ALLOW_TOOLS, d.DENY_TOOLS), (allow_before, deny_before))

    def test_the_builder_starts_nothing_and_holds_no_credential_or_network_code(self):
        real = subprocess.Popen

        def only_getconf(cmd, *a, **k):
            if list(cmd)[:1] != ["/usr/bin/getconf"]:
                raise AssertionError(f"the launch wrapper started a process: {cmd[0]}")
            return real(cmd, *a, **k)
        with mock.patch.object(subprocess, "Popen", side_effect=only_getconf):
            for arm in ARMS:
                launch(self, arm)
        source = (HERE / "h04_launch.py").read_text()
        for word in ("socket", "urllib", "http.client", "gh auth", "GhAuthToken", "__main__", "argparse", "sys.argv"):
            self.assertNotIn(word, source)

    def test_an_unknown_arm_is_refused(self):
        with self.assertRaises(ValueError):
            launch(self, "C")

    def test_the_launch_carries_a_dummy_token_and_no_credential_variable(self):
        cap = launch(self, "A")
        self.assertRegex(cap["env"]["COPILOT_GITHUB_TOKEN"], r"^gho_[0-9a-f]{36}$")
        self.assertFalse({"GH_TOKEN", "GITHUB_TOKEN", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"} & set(cap["env"]))

    def test_the_launch_has_the_same_schema_as_the_h02_capture(self):
        cap, ref = launch(self, "A"), None
        base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        ref = hl.capture_h02("A", base=base, proxy_port=20001, dummy_token=d.new_dummy_pat())
        self.assertEqual(sorted(cap), sorted(ref))
        self.assertEqual(sorted(cap["context"]), sorted(ref["context"]))


class PathRule(unittest.TestCase):
    """The H04 PATH equals the golden PATH, or the golden plus exactly one recorded interpreter directory appended after it."""

    def setUp(self):
        self.cap = launch(self, "A")
        self.golden_path = hl.load_golden("A")["env"]["PATH"]
        self.recorded = "/opt/python/bin"

    def check(self, path, recorded=None):
        cap = changed(self.cap, lambda c: c["env"].__setitem__("PATH", path))
        return hl.compare_to_golden(cap, interpreter_dir=recorded)

    def with_path(self, tail):  # the raw PATH of the capture, so the node directory stays a real path the normalizer replaces
        return self.cap["env"]["PATH"] + tail

    def test_unchanged_passes(self):
        self.assertEqual(self.check(self.cap["env"]["PATH"]), [])
        self.assertEqual(self.check(self.cap["env"]["PATH"], self.recorded), [])

    def test_the_recorded_entry_appended_after_the_golden_entries_passes(self):
        self.assertEqual(self.check(self.with_path(":" + self.recorded), self.recorded), [])

    def test_one_extra_entry_fails(self):
        self.assertEqual(self.check(self.with_path(":/opt/extra")), ["env[PATH]"])
        self.assertEqual(self.check(self.with_path(":" + self.recorded + ":/opt/extra"), self.recorded), ["env[PATH]"])

    def test_the_recorded_entry_placed_first_fails(self):
        self.assertEqual(self.check(self.recorded + ":" + self.cap["env"]["PATH"], self.recorded), ["env[PATH]"])

    def test_a_changed_recorded_path_fails(self):
        self.assertEqual(self.check(self.with_path(":/opt/other/bin"), self.recorded), ["env[PATH]"])

    def test_the_recorded_entry_without_a_recorded_value_fails(self):
        self.assertEqual(self.check(self.with_path(":" + self.recorded), None), ["env[PATH]"])


class EffortPair(unittest.TestCase):
    """G7 hides the effort value and never the flag, so an added or a dropped pair is a mismatch."""

    def test_dropping_the_effort_pair_from_a_capture_that_has_it_fails(self):
        cap = launch(self, "A")

        def drop(c):
            i = c["argv"].index("--reasoning-effort")
            del c["argv"][i:i + 2]
        self.assertTrue(hl.compare_to_golden(changed(cap, drop)))

    def test_adding_the_effort_pair_to_a_capture_that_lacks_it_fails(self):
        gold = hl.load_golden("A")
        i = gold["argv"].index("--reasoning-effort")
        bare = {**gold, "argv": gold["argv"][:i] + gold["argv"][i + 2:]}
        cap = launch(self, "A")
        self.assertTrue(hl.compare_to_golden(cap, golden=bare))


class CrossArm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_dirs = []

    def pair(self):
        return launch(self, "A"), launch(self, "B")

    def test_the_arms_differ_only_where_they_name_their_own_snapshot(self):
        a, b = self.pair()
        self.assertEqual(hl.compare_arms(a, b), [])
        na, nb = hn.normalize(a, hn.CROSS_ARM), hn.normalize(b, hn.CROSS_ARM)
        found = hn.diff(na, nb)
        plugin_at = a["argv"].index("--plugin-dir") + 1
        mine, theirs = f"jig-plugin-{d.A_PROFILE_DIGEST[:12]}", f"jig-plugin-{d.B_EXPECTED_DIGEST[:12]}"
        self.assertIn(f"argv[{plugin_at}]", found)
        self.assertIn("skill_disable", found)
        profile_lines = [int(f.rsplit(" ", 1)[1]) for f in found if f.startswith("profile line ")]
        self.assertTrue(profile_lines)
        for n in profile_lines:  # a profile line differs only where it names an arm's own snapshot
            self.assertIn(mine, na["profile"].split("\n")[n - 1])
            self.assertIn(theirs, nb["profile"].split("\n")[n - 1])
        self.assertEqual(sorted(found), sorted([f"argv[{plugin_at}]", "skill_disable", *(f"profile line {n}" for n in profile_lines)]))

    def test_each_raw_value_made_unequal_in_one_arm_fails_one_case_each(self):
        a, b = self.pair()
        for label, flag in FIVE:
            with self.subTest(value=label):
                problems = hl.compare_arms(a, changed(b, set_after(flag, after(b["argv"], flag) + "1")))
                self.assertIn(f"{label} differs between the arms", problems)

    def test_a_pair_present_in_only_one_arm_fails(self):
        a, b = self.pair()

        def drop(c):
            i = c["argv"].index("--reasoning-effort")
            del c["argv"][i:i + 2]
        self.assertIn("the effort pair differs between the arms", hl.compare_arms(a, changed(b, drop)))

    def test_the_cross_arm_normalization_leaves_the_five_values_and_the_path_untouched(self):
        a, _ = self.pair()
        norm = hn.normalize(a, hn.CROSS_ARM)
        for label, flag in FIVE:
            with self.subTest(value=label):
                self.assertEqual(after(norm["argv"], flag), after(a["argv"], flag))
        self.assertEqual(norm["env"]["PATH"], a["env"]["PATH"])

    def test_a_difference_outside_the_snapshot_path_fails(self):
        a, b = self.pair()
        cases = {
            "an env value": lambda c: c["env"].__setitem__("PATH", c["env"]["PATH"] + ":/opt/x"),
            "a profile line": lambda c: c.__setitem__("profile", c["profile"] + '(allow file-read* (subpath "/opt/x"))\n'),
            "a flag": lambda c: c["argv"].append("--extra"),
        }
        for name, edit in cases.items():
            with self.subTest(change=name):
                self.assertTrue(hl.compare_arms(a, changed(b, edit)))

    def test_an_arm_that_names_the_other_arms_snapshot_fails(self):
        a, b = self.pair()
        a_snapshot = after(a["argv"], "--plugin-dir")
        crossed = changed(b, set_after("--plugin-dir", a_snapshot))
        self.assertTrue(hl.compare_arms(a, crossed))

    def test_the_skill_disable_list_differs_by_design_and_is_reported_apart(self):
        a, b = self.pair()
        self.assertTrue(set(a["skill_disable"]) < set(b["skill_disable"]))
        self.assertNotIn("skill_disable", " ".join(hl.compare_arms(a, b)))
        self.assertEqual(len(b["skill_disable"]) - len(a["skill_disable"]), 15)


class Workspace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="h04-ws-test-"))
        cls.export = cls.tmp / "export"
        export_h04.export(cls.export)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def build(self):
        base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
        self.addCleanup(hl.remove_workspace, base)
        return base, hl.build_workspace(self.export, base)

    def test_the_repo_copy_equals_the_export_tree_byte_for_byte_including_git(self):
        _, ws = self.build()
        self.assertEqual(common.tree_digest(ws["repo"], skip_dirs=()), common.tree_digest(self.export / "tree", skip_dirs=()))

    def test_the_trusted_metadata_never_enters_the_run_directory(self):
        base, ws = self.build()
        names = {p.name for p in base.rglob("*") if ".git" not in p.relative_to(base).parts}
        self.assertFalse({"trusted", "metadata.json"} & names)
        self.assertTrue((self.export / "trusted" / "metadata.json").is_file())

    def test_the_layout_matches_the_driver_run_directory(self):
        base, ws = self.build()
        self.assertEqual(ws["repo"], base / "ws" / "repo")
        self.assertEqual(ws["fixture"], base / "ws" / "fixture")
        self.assertEqual(list(ws["fixture"].iterdir()), [])
        for name in ("home", "copilot-home", "logs", "out"):
            self.assertTrue((base / name).is_dir(), name)
        self.assertTrue((base / "ws" / ".tmp").is_dir())

    def test_the_copy_is_a_clean_two_commit_repository(self):
        _, ws = self.build()
        git = ["git", "-C", str(ws["repo"])]
        self.assertEqual(subprocess.run([*git, "status", "--porcelain"], capture_output=True, text=True).stdout, "")
        count = subprocess.run([*git, "rev-list", "--count", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.assertEqual(count, "2")

    def test_the_copy_is_independent_of_the_export(self):
        _, ws = self.build()
        (ws["repo"] / "scratch.txt").write_text("x")
        self.assertFalse((self.export / "tree" / "scratch.txt").exists())

    def test_an_existing_base_workspace_is_refused(self):
        base, _ = self.build()
        with self.assertRaises(FileExistsError):
            hl.build_workspace(self.export, base)

    def test_a_missing_export_is_refused(self):
        base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
        self.addCleanup(shutil.rmtree, base, ignore_errors=True)
        with self.assertRaises(FileNotFoundError):
            hl.build_workspace(self.tmp / "nothing-here", base)

    def test_remove_workspace_removes_read_only_git_objects(self):
        base, ws = self.build()
        hl.remove_workspace(base)
        self.assertFalse(base.exists())


if __name__ == "__main__":
    unittest.main()
