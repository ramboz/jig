"""H04 H2a: goldens of the unmodified H02 launch, and the closed normalizers that compare against them.

Offline. A capture calls the driver's two pure builders (`build_launch`, `worker_profile_for`) and starts nothing: no CLI, no
credential source, no network, no model request. The tokens are made-up strings from `new_dummy_pat()`. These tests never
import the trusted path."""
import copy
import json
import random
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import common  # noqa: E402
import h04_launch as hl  # noqa: E402
import h04_norm as hn  # noqa: E402

ARMS = ("A", "B")
EFFORT_PAIR = ("--reasoning-effort", d.APPROVED["reasoning_effort"])


def capture(case, arm, **kw):
    """One capture of the unmodified driver in a fresh run directory, with a random proxy port and a fresh dummy token."""
    base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
    case.addCleanup(shutil.rmtree, base, ignore_errors=True)
    kw.setdefault("proxy_port", random.randint(20000, 60000))
    kw.setdefault("dummy_token", d.new_dummy_pat())
    return hl.capture_h02(arm, base=base, **kw)


def changed(cap, edit):
    out = copy.deepcopy(cap)
    edit(out)
    return out


def after(argv, flag):
    return argv[argv.index(flag) + 1]


class GoldenCapture(unittest.TestCase):
    def test_two_captures_of_the_unmodified_driver_normalize_to_identical_bytes(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                one, two = capture(self, arm), capture(self, arm)
                a = hn.normalize(one, hn.H02_PRESERVATION)
                b = hn.normalize(two, hn.H02_PRESERVATION)
                self.assertEqual(hn.diff(a, b), [])
                self.assertEqual(json.dumps(a, sort_keys=True), json.dumps(b, sort_keys=True))

    def test_raw_captures_differ_so_the_normalization_does_real_work(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                one, two = capture(self, arm), capture(self, arm)
                self.assertNotEqual(one["profile"], two["profile"])
                self.assertNotEqual(one["argv"], two["argv"])
                self.assertNotEqual(one["env"]["COPILOT_GITHUB_TOKEN"], two["env"]["COPILOT_GITHUB_TOKEN"])
                self.assertNotEqual(one["env"]["HTTPS_PROXY"], two["env"]["HTTPS_PROXY"])

    def test_a_one_byte_change_that_is_no_placeholder_is_a_mismatch(self):
        cap = capture(self, "A")
        base = hn.normalize(cap, hn.H02_PRESERVATION)
        cases = {
            "an argv flag": (lambda c: c["argv"].__setitem__(c["argv"].index("--no-ask-user"), "--no-ask-usex"), "argv["),
            "an env value": (lambda c: c["env"].__setitem__("LANG", "D"), "env[LANG]"),
            "the profile": (lambda c: c.__setitem__("profile", c["profile"].replace("(deny default)", "(deny defaulx)")), "profile line"),
        }
        for name, (edit, where) in cases.items():
            with self.subTest(change=name):
                found = hn.diff(base, hn.normalize(changed(cap, edit), hn.H02_PRESERVATION))
                self.assertTrue(found)
                self.assertTrue(any(f.startswith(where) for f in found), found)

    def test_one_added_path_entry_is_a_mismatch(self):
        cap = capture(self, "A")
        base = hn.normalize(cap, hn.H02_PRESERVATION)
        for entry in ("/opt/extra", "/usr/local/bin"):
            with self.subTest(entry=entry):
                found = hn.diff(base, hn.normalize(changed(cap, lambda c: c["env"].__setitem__("PATH", c["env"]["PATH"] + ":" + entry)),
                                                   hn.H02_PRESERVATION))
                self.assertEqual(found, ["env[PATH]"])

    def test_a_change_to_the_h02_request_or_an_a_value_is_a_mismatch_in_the_h02_comparison(self):
        cap = capture(self, "A")
        base = hn.normalize(cap, hn.H02_PRESERVATION)

        def set_after(flag, value):
            return lambda c: c["argv"].__setitem__(c["argv"].index(flag) + 1, value)
        cases = {
            "the request": set_after("-p", after(cap["argv"], "-p") + " "),
            "the model": set_after("--model", "other-model"),
            "the effort value": set_after("--reasoning-effort", "low"),
            "the credit limit": set_after("--max-ai-credits", "1501"),
            "the continues": set_after("--max-autopilot-continues", "11"),
        }
        for name, edit in cases.items():
            with self.subTest(change=name):
                self.assertTrue(hn.diff(base, hn.normalize(changed(cap, edit), hn.H02_PRESERVATION)))

    def test_g6_and_g7_hide_the_request_and_the_a_values_in_the_h04_comparison_only(self):
        cap = capture(self, "A")
        base = hn.normalize(cap, hn.H04_COMPARISON)
        self.assertEqual(after(base["argv"], "-p"), "<REQUEST>")
        self.assertEqual(after(base["argv"], "--model"), "<MODEL>")
        self.assertEqual(after(base["argv"], "--reasoning-effort"), "<EFFORT>")
        self.assertEqual(after(base["argv"], "--max-ai-credits"), "<CREDITS>")
        self.assertEqual(after(base["argv"], "--max-autopilot-continues"), "<CONTINUES>")
        other = changed(cap, lambda c: [c["argv"].__setitem__(c["argv"].index(f) + 1, v) for f, v in (
            ("-p", "another request"), ("--model", "other-model"), ("--reasoning-effort", "low"),
            ("--max-ai-credits", "1501"), ("--max-autopilot-continues", "11"))])
        self.assertEqual(hn.diff(base, hn.normalize(other, hn.H04_COMPARISON)), [])
        self.assertTrue(hn.diff(hn.normalize(cap, hn.H02_PRESERVATION), hn.normalize(other, hn.H02_PRESERVATION)))

    def test_g7_hides_the_effort_value_and_never_the_flag(self):
        cap = capture(self, "A")
        self.assertIn(EFFORT_PAIR[0], cap["argv"])
        base = hn.normalize(cap, hn.H04_COMPARISON)

        def drop(c):
            i = c["argv"].index(EFFORT_PAIR[0])
            del c["argv"][i:i + 2]
        self.assertTrue(hn.diff(base, hn.normalize(changed(cap, drop), hn.H04_COMPARISON)))
        bare = changed(cap, drop)
        self.assertTrue(hn.diff(hn.normalize(bare, hn.H04_COMPARISON), base))

    def test_every_class_is_closed_and_named(self):
        self.assertEqual(hn.CLASSES, ("G1", "G2", "G3", "G4", "G5", "G6", "G7"))
        self.assertEqual(hn.H02_PRESERVATION, ("G1", "G2", "G3", "G4", "G5"))
        self.assertEqual(hn.CROSS_ARM, ("G1", "G4", "G5"))
        self.assertEqual(hn.H04_COMPARISON, hn.CLASSES)
        with self.assertRaises(hn.NormalizationError):
            hn.normalize(capture(self, "A"), ("G1", "G8"))

    def test_a_capture_with_a_leftover_machine_path_stops_the_step(self):
        cap = capture(self, "A")
        home = cap["context"]["home"]

        def profile_path(c):
            c["profile"] += '(allow file-read* (subpath "/Users/someone-else/x"))\n'

        def temp_path(c):
            c["argv"].append("/private/var/folders/zz/yyyy/T/x")

        def home_in_env(c):
            c["env"]["EXTRA"] = home + "/x"

        def run_dir_name(c):
            c["env"]["EXTRA"] = "/tmp/v3p-c3-abcd1234/x"

        def root_missing_from_context(c):
            c["context"]["user_tmp"] = []

        def node_missing_from_context(c):
            c["context"].update(node_bin="", node_bin_dir="", node_read_roots=[])
        cases = {"profile": profile_path, "argv": temp_path, "env": home_in_env, "run dir": run_dir_name,
                 "temp dir not in context": root_missing_from_context, "node root not in context": node_missing_from_context}
        for name, edit in cases.items():
            with self.subTest(leftover=name):
                with self.assertRaises(hn.NormalizationError) as caught:
                    hn.normalize(changed(cap, edit), hn.H02_PRESERVATION)
                self.assertNotIn(home, str(caught.exception))
                self.assertNotIn("someone-else", str(caught.exception))

    def test_the_cross_arm_normalization_does_not_run_the_machine_path_scan(self):
        cap = capture(self, "A")
        out = hn.normalize(cap, hn.CROSS_ARM)
        self.assertIn(str(common.REPO_ROOT), out["profile"])  # install paths stay: only G1, G4 and G5 are replaced

    def test_a_capture_that_already_holds_a_placeholder_stops_the_step(self):
        cap = capture(self, "A")
        with self.assertRaises(hn.NormalizationError) as caught:
            hn.normalize(changed(cap, lambda c: c["env"].__setitem__("EXTRA", "<RUN_BASE>/x")), hn.H02_PRESERVATION)
        self.assertIn("token-collision", str(caught.exception))

    def test_an_unknown_capture_key_in_the_context_cannot_widen_the_classes(self):
        cap = capture(self, "A")
        wide = changed(cap, lambda c: c["context"].__setitem__("extra", "/opt/anything"))
        self.assertEqual(hn.diff(hn.normalize(cap, hn.H02_PRESERVATION), hn.normalize(wide, hn.H02_PRESERVATION)), [])

    def test_capture_calls_the_unmodified_driver_builders_once_each(self):
        with mock.patch.object(d, "build_launch", wraps=d.build_launch) as bl, \
                mock.patch.object(d, "worker_profile_for", wraps=d.worker_profile_for) as wp:
            cap = capture(self, "B")
        self.assertEqual(bl.call_count, 1)
        self.assertEqual(wp.call_count, 1)
        self.assertEqual(bl.call_args.kwargs["prompt"], d.FROZEN_PROMPT.read_text())
        self.assertEqual(bl.call_args.kwargs["model"], d.APPROVED["model"])
        self.assertEqual(bl.call_args.kwargs["reasoning_effort"], d.APPROVED["reasoning_effort"])
        self.assertEqual(wp.call_args.kwargs.get("extra_permits", ()), ())
        self.assertEqual(Path(after(cap["argv"], "--plugin-dir")).name, f"jig-plugin-{d.B_EXPECTED_DIGEST[:12]}")

    def test_the_capture_carries_a_dummy_token_and_no_credential_variable(self):
        cap = capture(self, "A")
        self.assertRegex(cap["env"]["COPILOT_GITHUB_TOKEN"], r"^gho_[0-9a-f]{36}$")
        self.assertEqual(cap["env"]["COPILOT_GITHUB_TOKEN"], cap["context"]["dummy_token"])
        self.assertFalse({"GH_TOKEN", "GITHUB_TOKEN", "OPENAI_API_KEY", "ANTHROPIC_API_KEY"} & set(cap["env"]))

    def test_the_skill_disable_list_is_compared_apart_and_differs_by_design(self):
        a, b = hl.skill_disable("A"), hl.skill_disable("B")
        self.assertTrue(set(a) < set(b))
        self.assertEqual(len(b) - len(a), 15)


class StoredGoldens(unittest.TestCase):
    def test_goldens_exist_and_hold_no_personal_or_machine_path(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                gold = hl.load_golden(arm)
                self.assertEqual(hn.scan(gold, home=str(Path.home())), [])
                blob = json.dumps(gold) + gold["profile"]
                # "/var/folders/" with the slash: the stable system directory "/private/var/folders" is not machine-specific
                for needle in (str(Path.home()), "session-state", ".copilot", "/var/folders/", "v3p-c3-", str(common.REPO_ROOT)):
                    self.assertNotIn(needle, blob)

    def test_goldens_equal_the_unmodified_driver_after_g1_to_g5(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                found = hn.diff(hl.load_golden(arm), hn.normalize(capture(self, arm), hn.H02_PRESERVATION))
                self.assertEqual(found, [])

    def test_goldens_keep_the_h02_request_and_values(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                argv = hl.load_golden(arm)["argv"]
                self.assertEqual(after(argv, "-p"), d.FROZEN_PROMPT.read_text())
                self.assertEqual(after(argv, "--model"), d.APPROVED["model"])
                self.assertEqual(after(argv, "--reasoning-effort"), d.APPROVED["reasoning_effort"])
                self.assertEqual(after(argv, "--max-ai-credits"), d.APPROVED["max_ai_credits"])
                self.assertEqual(after(argv, "--max-autopilot-continues"), d.APPROVED["max_autopilot_continues"])

    def test_the_h02_prompt_file_is_unchanged_and_names_no_personal_or_machine_path(self):
        self.assertEqual(common.sha256_file(d.FROZEN_PROMPT), d.FROZEN_PROMPT_SHA256)
        text = d.FROZEN_PROMPT.read_text()
        for pattern in (r"/Users/", r"/var/folders", r"/private/", r"\.nvm", r"session-state", r"\.copilot", r"/Applications"):
            self.assertIsNone(re.search(pattern, text), pattern)

    def test_the_goldens_name_each_arms_own_snapshot_and_nothing_else_arm_specific(self):
        a, b = hl.load_golden("A"), hl.load_golden("B")
        self.assertTrue(after(a["argv"], "--plugin-dir").endswith(f"/jig-plugin-{d.A_PROFILE_DIGEST[:12]}"))
        self.assertTrue(after(b["argv"], "--plugin-dir").endswith(f"/jig-plugin-{d.B_EXPECTED_DIGEST[:12]}"))
        self.assertEqual(a["env"], b["env"])
        self.assertEqual(len(a["argv"]), len(b["argv"]))

    def test_write_golden_refuses_to_overwrite_a_stored_golden(self):
        with tempfile.TemporaryDirectory() as t:
            dest = Path(t)
            hl.write_golden(dest)
            with self.assertRaises(FileExistsError):
                hl.write_golden(dest)
        self.assertTrue(all((hl.GOLDEN_DIR / n).exists() for n in hl.GOLDEN_FILES), "the goldens are stored")
        with self.assertRaises(FileExistsError):
            hl.write_golden(hl.GOLDEN_DIR)

    def test_a_fresh_write_reproduces_the_stored_goldens_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as t:
            dest = Path(t)
            hl.write_golden(dest)
            for name in ("a.json", "a.sb", "b.json", "b.sb"):
                with self.subTest(file=name):
                    self.assertEqual((dest / name).read_bytes(), (hl.GOLDEN_DIR / name).read_bytes())


class StructuralHide(unittest.TestCase):
    def test_hiding_after_g1_to_g5_equals_normalizing_with_all_seven_classes(self):
        for arm in ARMS:
            with self.subTest(arm=arm):
                cap = capture(self, arm)
                one = hn.hide(hn.normalize(cap, hn.H02_PRESERVATION))
                two = hn.normalize(cap, hn.H04_COMPARISON)
                self.assertEqual(hn.diff(one, two), [])
                self.assertEqual(hn.hide(one), one)

    def test_hide_covers_the_request_and_the_four_values_and_keeps_every_flag(self):
        gold = hl.load_golden("A")
        out = hn.hide(gold)
        for flag, token in (("-p", "<REQUEST>"), ("--model", "<MODEL>"), ("--reasoning-effort", "<EFFORT>"),
                            ("--max-ai-credits", "<CREDITS>"), ("--max-autopilot-continues", "<CONTINUES>")):
            self.assertEqual(after(out["argv"], flag), token)
        self.assertEqual(len(out["argv"]), len(gold["argv"]))
        self.assertEqual(out["env"], gold["env"])
        self.assertEqual(out["profile"], gold["profile"])

    def test_hide_takes_no_path_class(self):
        with self.assertRaises(hn.NormalizationError):
            hn.hide(hl.load_golden("A"), ("G1",))


if __name__ == "__main__":
    unittest.main()
