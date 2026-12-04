"""H04 H2a: the narrow additions that `h04_norm.py` makes beyond the contract's wording, and what each one can hide.

The tasks.md Normalization contract is a closed list, and it is widened only by a reviewed edit. Three things sit in the normalizer
that the contract does not name: `<USER_TMP>` and `<USER_TMP_ALIAS>` (the per-user temp directory that the Chrome profile fragment and
its metadata chain spell), and `<ANC>` (the machine-specific ancestor directories of the G2 and G3 roots in a profile's metadata
lists), with the collapse of a run of side-by-side `<ANC>` metadata literals into one. They are a proposal for that reviewed edit and
are not owner-approved. These tests state in bytes what each addition hides and what it does not, so a reviewer can judge the proposal
without reading the normalizer. Each negative has a clean counter-control, and `ControlsBite` shows that every negative stops
detecting its change when the normalizer is widened, so none of them is vacuous.

The captures are synthetic: made-up paths, a made-up token and no driver call. Nothing starts and no stored golden is touched or
regenerated. The only read is of the stored goldens, for the placeholder list."""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import h04_launch as hl  # noqa: E402
import h04_norm as hn  # noqa: E402
import seatbelt  # noqa: E402

CLASSES = hn.H02_PRESERVATION
NEW_TOKENS = ("<USER_TMP>", "<USER_TMP_ALIAS>", "<ANC>")
ORG = 'org\\.chromium\\.'  # the Chrome fragment's own bundle prefix, as the profile spells it


def make(root="/opt/work/src/repo", *, node="/opt/node/v20", cli_dir="/opt/cli/1.0", tmp="ab/cdef", swap=False, home="/Users/alice"):
    """A synthetic capture in the shape of a driver capture. The profile lines are the ones that name each root: the Chrome fragment
    with the per-user temp directory (real and alias form), and the two metadata lists that `seatbelt.ancestor_metadata` writes."""
    run_base = "/private/tmp/v3p-c3-abcd1234"
    ctx = {"run_base": run_base, "checkout_root": root, "cli": f"{cli_dir}/copilot", "node_bin": f"{node}/bin/node",
           "node_bin_dir": f"{node}/bin", "node_read_roots": [node], "chrome_bin": "/Applications/Chrome.app/Contents/MacOS/Chrome",
           "chrome_app": "/Applications/Chrome.app", "user_tmp": [f"/private/var/folders/{tmp}/T", f"/var/folders/{tmp}/T"],
           "proxy_port": 24680, "dummy_token": "gho_" + "0" * 36, "home": home}
    app, (real, alias), rx = ctx["chrome_app"], ctx["user_tmp"], seatbelt.rx
    first, second = (alias, real) if swap else (real, alias)
    plugin = f"{root}/experiments/v3-poc/.cache/jig-plugin-aaaa"
    lines = [
        "(version 1)", "(deny default)",
        f'(allow file-read* file-write* (require-all (regex #"^{rx(first)}/({ORG}|\\.?com\\.google\\.Chrome)") (process-path-regex #"^{rx(app)}/")))',
        f'(allow network-bind network-inbound (require-all (local unix-socket (path-regex #"^{rx(second)}/({ORG}|\\.?com\\.google\\.Chrome)")) '
        f'(process-path-regex #"^{rx(app)}/")))',
        seatbelt.ancestor_metadata([app, real]).rstrip("\n"),
        seatbelt.ancestor_metadata([f"{run_base}/ws", node, plugin, f"{run_base}/trust", "/bin/sh", "/usr/bin/openssl", ctx["cli"]]).rstrip("\n"),
        f'(allow file-read* (subpath "{plugin}"))',
    ]
    return {"arm": "A", "argv": [ctx["cli"], "-p", "x", "--plugin-dir", plugin],
            "env": {"PATH": f"{node}/bin:/usr/bin:/bin", "HOME": f"{run_base}/home", "COPILOT_GITHUB_TOKEN": ctx["dummy_token"],
                    "HTTPS_PROXY": "http://127.0.0.1:24680"},
            "profile": "\n".join(lines) + "\n", "skill_disable": ["x"], "context": ctx}


def norm(cap, classes=CLASSES):
    return hn.normalize(cap, classes)


def edited(cap, old, new):
    """The capture with one exact piece of its profile replaced. The piece must be there exactly once, so an edit cannot miss."""
    if cap["profile"].count(old) != 1:
        raise AssertionError(f"the edit target is not in the profile exactly once: {old!r}")
    return {**cap, "profile": cap["profile"].replace(old, new)}


def edited_first(cap, old, new):
    """The same for a piece that two lines share: the first occurrence changes and the second stays, so exactly one line differs."""
    if old not in cap["profile"]:
        raise AssertionError(f"the edit target is not in the profile: {old!r}")
    return {**cap, "profile": cap["profile"].replace(old, new, 1)}


def with_env(cap, key, value):
    return {**cap, "env": {**cap["env"], key: value}}


def places(found):
    """The kinds of place that a diff names, without line numbers: `profile line`, `env[PATH]` and so on."""
    return sorted({re.sub(r"\d+", "N", f) for f in found})


class Baseline(unittest.TestCase):
    """The counter-control of every negative below: the capture as made, compared with itself, is equal. It also holds each addition,
    so the negatives guard bytes that exist."""

    def test_two_normalizations_of_one_capture_are_equal_and_hold_every_addition(self):
        one, two = norm(make()), norm(make())
        self.assertEqual(hn.diff(one, two), [])
        for token in NEW_TOKENS:
            self.assertIn(token, one["profile"])
        self.assertNotIn("/opt/work", one["profile"])  # control: a machine path is not left behind

    def test_the_ancestors_of_every_root_become_one_literal_per_run_and_the_stable_ones_stay(self):
        text = norm(make())["profile"]
        self.assertIn('(literal "<USER_TMP>") (literal "<ANC>") (literal "/private/var/folders") (literal "/private/var") (literal "/private") '
                      '(literal "/var")', text)  # two ancestors of the temp directory, one literal; the stable ones stay as written
        self.assertIn('(literal "<NODE_PREFIX>") (literal "<ANC>") (literal "<CHECKOUT>/', text)
        self.assertIn('(literal "<CHECKOUT>") (literal "<ANC>") (literal "<RUN_BASE>/trust")', text)
        self.assertIn('(literal "<CLI>") (literal "<ANC>")', text)


class UserTmp(unittest.TestCase):
    def test_another_machines_temp_directory_normalizes_to_the_same_bytes(self):
        other = make(tmp="zz/qqqq")
        self.assertNotEqual(make()["profile"], other["profile"])  # control: the raw profiles differ
        self.assertEqual(hn.diff(norm(make()), norm(other)), [])

    def test_a_changed_byte_after_the_placeholder_is_a_mismatch(self):
        base = norm(make())
        cases = {"the bundle prefix": (ORG, "org\\.chromiux\\."), "the process path": ("Chrome\\.app/", "Chrome\\.app/x/"),
                 "the optional prefix": ("\\.?com\\.google", "\\.?com\\.googlx"), "the separator after the directory": ("/T/(org", "/T/x(org")}
        for name, (old, new) in cases.items():
            with self.subTest(change=name):
                found = hn.diff(base, norm(edited_first(make(), old, new)))
                self.assertEqual(places(found), ["profile line N"], found)
                self.assertEqual(len(found), 1, found)  # exactly the one line that was edited
        self.assertEqual(hn.diff(base, norm(make())), [])  # counter-control: unchanged is equal

    def test_the_alias_and_the_real_form_are_not_interchangeable(self):
        found = hn.diff(norm(make()), norm(make(swap=True)))
        self.assertEqual(places(found), ["profile line N"])
        self.assertEqual(len(found), 2, found)  # the file line and the socket line both change

    def test_the_cross_arm_normalization_leaves_the_temp_directory_and_every_ancestor_as_written(self):
        out = norm(make(), hn.CROSS_ARM)["profile"]
        for token in (*NEW_TOKENS, "<CHECKOUT>", "<CLI>"):
            self.assertNotIn(token, out)
        for raw in ("/private/var/folders/ab/cdef/T", "/opt/work/src", "/opt/cli/1.0"):
            self.assertIn(raw, out)

    def test_a_raw_capture_that_already_holds_a_new_placeholder_stops_the_step(self):
        for token in NEW_TOKENS:
            for where in ("profile", "env", "argv"):
                with self.subTest(token=token, where=where):
                    cap = make()
                    if where == "profile":
                        cap = edited(cap, "(version 1)", f'(version 1) (literal "{token}")')
                    elif where == "env":
                        cap = with_env(cap, "EXTRA", token)
                    else:
                        cap = {**cap, "argv": [*cap["argv"], token]}
                    with self.assertRaises(hn.NormalizationError) as caught:
                        norm(cap)
                    self.assertEqual(caught.exception.code, "token-collision")
        self.assertEqual(hn.diff(norm(make()), norm(make())), [])  # counter-control: no placeholder, no stop

    def test_every_placeholder_in_a_stored_golden_is_in_the_closed_token_list_and_each_addition_is_there(self):
        for name in hl.GOLDEN_FILES:
            with self.subTest(golden=name):
                found = set(re.findall(r"<[A-Z][A-Z_]*>", (hl.GOLDEN_DIR / name).read_text()))
                self.assertTrue(found)
                self.assertLessEqual(found, set(hn.TOKENS))
        for token in NEW_TOKENS:
            self.assertIn(token, (hl.GOLDEN_DIR / "a.sb").read_text(), token)


class AncestorRuns(unittest.TestCase):
    def setUp(self):
        self.base = norm(make())

    def test_a_deeper_or_renamed_chain_of_ancestors_normalizes_to_the_same_bytes(self):
        # this is the documented equivalence, and it is the whole of what the collapse hides: how many ancestors a run holds
        for name, cap in {"a deeper checkout": make("/opt/work/a/b/c/src/repo"), "renamed checkout ancestors": make("/opt/zzz/yyy/repo"),
                          "a deeper cli directory": make(cli_dir="/opt/cli/x/y/1.0"), "a deeper node prefix": make(node="/opt/node/a/b/v20")}.items():
            with self.subTest(case=name):
                self.assertNotEqual(cap["profile"], make()["profile"])  # control: the raw profile changed
                self.assertEqual(hn.diff(self.base, norm(cap)), [])

    def test_one_more_copy_of_a_real_ancestor_is_the_one_change_the_collapse_hides(self):
        cap = edited(make(), '(literal "/opt/work/src") (literal "/opt/work")', '(literal "/opt/work/src") (literal "/opt/work/src") (literal "/opt/work")')
        self.assertEqual(hn.diff(self.base, norm(cap)), [])

    def test_a_literal_that_is_no_ancestor_splits_the_run_and_is_a_mismatch(self):
        for extra in ("/opt/extra", "/opt/work/src/sibling", "/usr/local"):
            with self.subTest(extra=extra):
                cap = edited(make(), '(literal "/opt/work/src") (literal "/opt/work")',
                             f'(literal "/opt/work/src") (literal "{extra}") (literal "/opt/work")')
                self.assertEqual(places(hn.diff(self.base, norm(cap))), ["profile line N"])

    def test_a_personal_path_that_is_no_ancestor_stops_the_step_and_ancestors_of_a_personal_checkout_do_not(self):
        root = "/Users/alice/work/src/repo"
        clean = norm(make(root))
        self.assertEqual(hn.scan(clean, home="/Users/alice"), [])  # counter-control: every ancestor was replaced
        self.assertIn('(literal "<ANC>")', clean["profile"])
        cap = edited(make(root), '(literal "/Users/alice/work/src") (literal "/Users/alice/work")',
                     '(literal "/Users/alice/work/src") (literal "/Users/alice/other") (literal "/Users/alice/work")')
        with self.assertRaises(hn.NormalizationError) as caught:
            norm(cap)
        self.assertEqual(caught.exception.code, "leftover-path")
        self.assertNotIn("alice", str(caught.exception))

    def test_removing_a_stable_ancestor_is_a_mismatch(self):
        for stable in ("/private/var", "/private", "/var", "/Applications"):
            with self.subTest(stable=stable):
                found = hn.diff(self.base, norm(edited_first(make(), f' (literal "{stable}")', "")))
                self.assertEqual(places(found), ["profile line N"], found)
                self.assertEqual(len(found), 1, found)

    def test_dropping_a_whole_run_is_a_mismatch_so_the_collapse_hides_the_count_and_never_the_run(self):
        cap = edited(make(), ' (literal "/opt/work/src") (literal "/opt/work")', "")
        out = norm(cap)
        self.assertNotIn('(literal "<CHECKOUT>") (literal "<ANC>")', out["profile"])  # the run is gone from the normalized text
        self.assertEqual(places(hn.diff(self.base, out)), ["profile line N"])

    def test_an_ancestor_named_in_any_other_permit_is_an_added_line_and_a_mismatch(self):
        permits = ('(allow file-read* (subpath "/opt/work"))', '(allow file-write* (subpath "/opt/work/src"))',
                   '(allow process-exec (literal "/opt/work"))')
        for permit in permits:
            with self.subTest(permit=permit):
                cap = make()
                cap["profile"] += permit + "\n"
                out = norm(cap)
                self.assertTrue(any(f.startswith("profile line count") for f in hn.diff(self.base, out)))
                self.assertIn('"<ANC>"', out["profile"].split("\n")[-2])  # the spelling is hidden; the permit and its line are not

    def test_a_path_entry_equal_to_an_ancestor_is_not_replaced_and_is_a_mismatch(self):
        out = norm(with_env(make(), "PATH", make()["env"]["PATH"] + ":/opt/work"))
        self.assertTrue(out["env"]["PATH"].endswith(":/opt/work"))
        self.assertNotIn("<ANC>", out["env"]["PATH"])  # the ancestor class rewrites quoted profile literals and nothing in PATH
        self.assertEqual(hn.diff(self.base, out), ["env[PATH]"])
        # an ancestor of the temp directory or of a personal checkout is a machine path, so a PATH entry like it stops the step
        for entry, cap in (("/private/var/folders/ab", make()), ("/Users/alice/work", make("/Users/alice/work/src/repo"))):
            with self.subTest(entry=entry):
                self.assertEqual(hn.diff(norm(cap), norm(cap)), [])  # counter-control: the same capture without the entry normalizes
                with self.assertRaises(hn.NormalizationError) as caught:
                    norm(with_env(cap, "PATH", cap["env"]["PATH"] + ":" + entry))
                self.assertEqual(caught.exception.code, "leftover-path")

    def test_a_change_after_the_checkout_placeholder_is_a_mismatch(self):
        cap = make()
        cap = edited(cap, '(allow file-read* (subpath "/opt/work/src/repo/experiments/v3-poc/.cache/jig-plugin-aaaa"))',
                     '(allow file-read* (subpath "/opt/work/src/repo/experiments/v3-poc/.cache/jig-plugin-bbbb"))')
        found = hn.diff(self.base, norm(cap))
        self.assertEqual(places(found), ["profile line N"])


class ControlsBite(unittest.TestCase):
    """Each negative above, run against a normalizer that hides more than the proposal says, stops detecting its change. So each one
    is a real control: it fails when the normalizer is wrong. The widened normalizers exist only inside these tests."""

    class Everything(frozenset):
        """A set that says every path is an ancestor."""

        def __contains__(self, item):
            return True

        def __bool__(self):
            return True

    def test_a_normalizer_that_counted_every_quoted_path_as_an_ancestor_would_hide_the_inserted_literal(self):
        inserted = edited(make(), '(literal "/opt/work/src") (literal "/opt/work")', '(literal "/opt/work/src") (literal "/opt/extra") (literal "/opt/work")')
        self.assertNotEqual(hn.diff(norm(make()), norm(inserted)), [])  # the real normalizer detects it
        with mock.patch.object(hn, "_ancestor_literals", lambda ctx, classes: self.Everything()):
            self.assertEqual(hn.diff(norm(make()), norm(inserted)), [])  # the widened one does not

    def test_a_normalizer_without_stable_ancestors_would_hide_a_removed_stable_literal(self):
        removed = edited(make(), ' (literal "/private/var")', "")
        self.assertNotEqual(hn.diff(norm(make()), norm(removed)), [])
        with mock.patch.object(hn, "STABLE_ANCESTORS", frozenset()):
            self.assertEqual(hn.diff(norm(make()), norm(removed)), [])

    def test_a_normalizer_without_the_collapse_would_record_the_chain_depth(self):
        deeper = make("/opt/work/a/b/c/src/repo")
        self.assertEqual(hn.diff(norm(make()), norm(deeper)), [])
        with mock.patch.object(hn, "_ANC_RUN", re.compile(r"((?!))")):  # a pattern with the one group the replacement names, that never matches
            self.assertNotEqual(hn.diff(norm(make()), norm(deeper)), [])  # so the equivalence test depends on the collapse

    def test_a_normalizer_that_replaced_the_whole_run_would_hide_a_dropped_run(self):
        dropped = edited(make(), ' (literal "/opt/work/src") (literal "/opt/work")', "")
        self.assertNotEqual(hn.diff(norm(make()), norm(dropped)), [])
        # a collapse that also swallowed the literal next to a run would make the dropped run invisible
        wide = re.compile(r'(\(literal "<CHECKOUT>"\))(?: \(literal "<ANC>"\))*')
        with mock.patch.object(hn, "_ANC_RUN", wide):
            self.assertEqual(hn.diff(norm(make()), norm(dropped)), [])


if __name__ == "__main__":
    unittest.main()
