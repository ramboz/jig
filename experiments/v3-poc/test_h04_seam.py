"""H04 H9a: the dispatch refusal surface, the entry-point classification and the capture schema of the offline dry run.

Offline. No pinned CLI starts, no credential is read, no network connection opens, no model request is made and no grader runs. A stand-in
CLI (the driver's own dry-run script) takes the place of the real one, and its grade is a stub. Spies replace the credential source, the
network callables, the launch callables and the grader, and a positive test shows that each one can fire, so an empty call list means
something. Nothing here is a model result. These tests never import the trusted path."""
import ast
import contextlib
import importlib
import inspect
import io
import json
import os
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
import c3_proxy as px  # noqa: E402
import common  # noqa: E402
import export_h04  # noqa: E402
import grading  # noqa: E402
import h04_launch as hl  # noqa: E402
import h04_seam as hs  # noqa: E402

KINDS = ("live", "smoke", "trial", "candidate-grading")
REFS = {"empty": "", "bogus": "tasks.md#not-an-approval", "H02 A": d.APPROVAL_REF, "consumed B": d.B_APPROVAL_REF, "none": None}
# Entry points by group. The classification test requires the discovered set to equal the union, and the groups to be disjoint.
# kinds: a process entry point that takes a kind and calls dispatch_live. t3: the zero-model listing exception, which has no kind.
# offline: a command that starts no pinned CLI, looks up no credential, runs no grader and takes no kind.
GROUPS = {
    "kinds": {"h04_seam.main"},
    "t3": {"run_h04_offline.cli_inventory"},
    "offline": {"export_h04.main", "h04_validate.main", "run_h04_offline.main"},
}
RECORD_KEYS = ["arm", "artifacts", "candidate", "grade", "label", "launch", "schema"]
CAPTURE_FILES = {"capture.json", "export-head.txt", "git-evidence", "patch.diff", "proxy-log.json", "repo", "stderr.txt", "stream.jsonl",
                 "usage.json"}
DUMMY_TOKEN_RX = r"gho_[0-9a-f]{36}"


def pins_present() -> bool:
    for pin in export_h04.PINS.values():
        p = subprocess.run(["git", "rev-parse", "--verify", "-q", pin["ref"] + "^{commit}"], cwd=common.REPO_ROOT, capture_output=True)
        if p.returncode != 0:
            return False
    return True


class Spies:
    """The callables that must never run in an H04 refusal or offline path. Each records its call and raises. `order` keeps every call,
    including the gate when a test wraps it, in call order. The lists mirror the H02 refusal tests: `launched` for the launch callables,
    `runs` for the credential source, `upcalls` for the network callables and `graded` for the grader."""

    def __init__(self):
        self.order, self.launched, self.runs, self.upcalls, self.graded = [], [], [], [], []

    def _spy(self, name, into):
        def fire(*args, **kw):
            into.append(name)
            self.order.append(name)
            raise AssertionError(f"spy fired: {name}")
        return fire

    def __enter__(self):
        spy = self._spy
        self.stack = contextlib.ExitStack()
        for owner, attr, into in ((px.GhAuthToken, "token", self.runs), (d, "RealUpstream", self.upcalls), (d, "verify_identity", self.upcalls),
                                  (d, "preflight_only", self.launched), (d, "run_trial", self.launched), (d, "_run_trial", self.launched),
                                  (grading, "grade", self.graded)):
            self.stack.enter_context(mock.patch.object(owner, attr, spy(f"{owner.__name__}.{attr}", into)))
        return self

    def __exit__(self, *exc):
        return self.stack.__exit__(*exc)

    def untouched(self) -> bool:
        return not (self.launched or self.runs or self.upcalls or self.graded)


def run_entry(entry, args):
    """Call an entry point in this process with stdout captured. A spy firing raises AssertionError out of the entry point."""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        rc = entry(args)
    return rc, out.getvalue()


def reaches_gate_first(entry, kind, ref="tasks.md#not-an-approval") -> bool:
    """True when the first recorded call is the gate, no spy fired and the entry point exits 2."""
    with Spies() as sp:
        real = hs.dispatch_live

        def gate(k, r):
            sp.order.append("dispatch_live")
            return real(k, r)
        with mock.patch.object(hs, "dispatch_live", gate):
            try:
                rc, _ = run_entry(entry, [kind, ref])
            except AssertionError:
                return False
    return sp.order == ["dispatch_live"] and sp.untouched() and rc == 2


# ---------------------------------------------------------------------------- entry-point discovery
def is_main_guard(test) -> bool:
    return (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name) and test.left.id == "__name__"
            and len(test.comparators) == 1 and isinstance(test.comparators[0], ast.Constant) and test.comparators[0].value == "__main__")


def reads_argv(fn) -> bool:
    return any(isinstance(n, ast.Attribute) and n.attr == "argv" and isinstance(n.value, ast.Name) and n.value.id == "sys"
               for n in ast.walk(fn))


def builds_parser(fn) -> bool:
    return any(isinstance(n, ast.Call) and ((isinstance(n.func, ast.Attribute) and n.func.attr == "ArgumentParser")
                                            or (isinstance(n.func, ast.Name) and n.func.id == "ArgumentParser")) for n in ast.walk(fn))


def discover(paths) -> set:
    """The entry points of the given modules, read from code: the module function each `__main__` guard calls (or the guard itself when
    it calls none), every function that reads `sys.argv` and every function that builds an argument parser."""
    found = set()
    for path in paths:
        module = Path(path).stem
        tree = ast.parse(Path(path).read_text())
        defined = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        for node in tree.body:
            if isinstance(node, ast.If) and is_main_guard(node.test):
                called = {c.func.id for c in ast.walk(node) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in defined}
                found |= {f"{module}.{name}" for name in called} or {f"{module}.<__main__>"}
        for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
            if reads_argv(fn) or builds_parser(fn):
                found.add(f"{module}.{fn.name}")
    return found


def h04_modules():
    return sorted(p for p in HERE.glob("*h04*.py") if not p.name.startswith("test_"))


def classification_gaps(paths, groups) -> tuple[set, set]:
    """(entry points found in code but in no group, group members that no code defines as an entry point)."""
    union = set().union(*groups.values())
    found = discover(paths)
    return found - union, union - found


def temp_base() -> Path:
    """A fresh run directory under /tmp, removed by the test that asks for it with `hl.remove_workspace`."""
    return Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()


# ---------------------------------------------------------------------------- the refusal surface
class Dispatch(unittest.TestCase):
    def test_every_kind_with_every_reference_is_refused_and_exits_nothing(self):
        for kind in KINDS:
            for label, ref in REFS.items():
                with self.subTest(kind=kind, ref=label):
                    out = hs.dispatch_live(kind, ref)
                    self.assertEqual(sorted(out), ["detail", "status"])
                    self.assertEqual(out["status"], "refused")
                    self.assertTrue(isinstance(out["detail"], str) and out["detail"])

    def test_an_unknown_kind_is_refused_with_every_reference(self):
        for kind in ("", "run", "LIVE", "live ", "dry-run", "candidate_grading", None, 7, ["live"]):
            for ref in REFS.values():
                with self.subTest(kind=kind, ref=ref):
                    out = hs.dispatch_live(kind, ref)
                    self.assertEqual(out["status"], "refused")
                    self.assertIn("unknown kind", out["detail"])

    def test_the_h04_approval_constant_is_none_and_no_reference_matches_it(self):
        self.assertIsNone(hs.H04_APPROVAL_REF)
        self.assertEqual(hs.KINDS, KINDS)
        for kind in KINDS:
            self.assertEqual(hs.dispatch_live(kind, hs.H04_APPROVAL_REF)["status"], "refused")

    def test_the_consumed_h02_references_are_named_as_consumed_and_unlock_nothing(self):
        for kind in KINDS:
            for ref in (d.APPROVAL_REF, d.B_APPROVAL_REF):
                detail = hs.dispatch_live(kind, ref)["detail"]
                self.assertIn("H02", detail)
                self.assertIn("consumed", detail)

    def test_the_gate_has_no_default_and_no_accepting_branch(self):
        sig = inspect.signature(hs.dispatch_live)
        self.assertEqual(list(sig.parameters), ["kind", "ref"])
        self.assertTrue(all(p.default is inspect.Parameter.empty for p in sig.parameters.values()))
        tree = ast.parse(inspect.getsource(hs.dispatch_live))
        returns = [n for n in ast.walk(tree) if isinstance(n, ast.Return)]
        self.assertTrue(returns)
        for node in returns:  # every return is a call of the one refusal builder
            self.assertTrue(isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == "_refused")
        self.assertEqual(hs._refused("x"), {"status": "refused", "detail": "x"})

    def test_the_gate_never_echoes_its_input(self):
        secret = "SECRET-" + "x" * 20
        for kind in (*KINDS, secret):
            self.assertNotIn(secret, json.dumps(hs.dispatch_live(kind, secret)))


class Process(unittest.TestCase):
    """Each entry point of the four kinds, run as a process, prints the refusal record and exits 2. An argparse exit 2 would prove
    nothing, so the entry point takes the kind as plain data and never sets choices."""

    def run_process(self, *args):
        with tempfile.TemporaryDirectory(prefix="v3p-c3-") as home:
            env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": home, "PYTHONDONTWRITEBYTECODE": "1"}
            return subprocess.run([sys.executable, str(HERE / "h04_seam.py"), *args], capture_output=True, text=True, env=env, timeout=120)

    def test_each_kind_prints_the_record_and_exits_2(self):
        for kind in KINDS:
            for ref in ("tasks.md#not-an-approval", d.APPROVAL_REF, d.B_APPROVAL_REF):
                with self.subTest(kind=kind, ref=ref):
                    p = self.run_process(kind, ref)
                    self.assertEqual(p.returncode, 2)
                    self.assertEqual(json.loads(p.stdout), hs.dispatch_live(kind, ref))
                    self.assertEqual(p.stderr, "")

    def test_an_unknown_kind_and_no_argument_print_the_record_and_exit_2(self):
        for args in (("bogus",), ("bogus", d.APPROVAL_REF), ()):
            with self.subTest(args=args):
                p = self.run_process(*args)
                self.assertEqual(p.returncode, 2)
                self.assertEqual(json.loads(p.stdout)["status"], "refused")
                self.assertEqual(p.stderr, "")

    def test_a_flag_is_data_and_never_an_option(self):
        p = self.run_process("--live", "--i-have-owner-approval", d.APPROVAL_REF)
        self.assertEqual(p.returncode, 2)
        self.assertEqual(json.loads(p.stdout)["status"], "refused")


class SpyHarness(unittest.TestCase):
    """A call list that stays empty means something only if each spy can fire."""

    def test_each_spy_can_fire_and_records_its_call(self):
        with Spies() as sp:
            calls = (lambda: px.GhAuthToken(cmd=("/nonexistent/gh",)).token(), lambda: d.RealUpstream(), lambda: d.verify_identity("t", "l", None),
                     lambda: d.preflight_only(None, None, None), lambda: d.run_trial(), lambda: d._run_trial(),
                     lambda: grading.grade(Path("/nonexistent")))
            for call in calls:
                with self.assertRaises(AssertionError):
                    call()
            self.assertEqual((len(sp.runs), len(sp.upcalls), len(sp.launched), len(sp.graded)), (1, 2, 3, 1))
            self.assertEqual(len(sp.order), 7)
            self.assertFalse(sp.untouched())

    def test_the_spies_are_removed_afterwards(self):
        with Spies():
            pass
        for owner, attr in ((d, "RealUpstream"), (d, "verify_identity"), (d, "preflight_only"), (d, "run_trial"), (d, "_run_trial"),
                            (grading, "grade"), (px.GhAuthToken, "token")):
            self.assertNotIn("spy fired", repr(getattr(owner, attr)))
            self.assertNotEqual(getattr(getattr(owner, attr), "__name__", ""), "fire")

    def test_the_gate_check_catches_an_entry_point_that_skips_or_delays_the_gate(self):
        def skips(args):
            return 2

        def fires_first(args):
            with contextlib.suppress(AssertionError):
                d.run_trial()
            hs.dispatch_live(args[0], args[1])
            return 2

        def swallowed_spy_after_gate(args):
            hs.dispatch_live(args[0], args[1])
            d.run_trial()
            return 2
        for bad in (skips, fires_first, swallowed_spy_after_gate):
            self.assertFalse(reaches_gate_first(bad, "live"), bad.__name__)
        self.assertTrue(reaches_gate_first(hs.main, "live"))


class Integration(unittest.TestCase):
    def test_every_entry_point_of_the_four_kinds_reaches_the_gate_before_any_spy(self):
        for name in sorted(GROUPS["kinds"]):
            module, func = name.split(".")
            entry = getattr(importlib.import_module(module), func)
            for kind in (*KINDS, "bogus"):
                for ref in REFS.values():
                    with self.subTest(entry=name, kind=kind, ref=ref):
                        self.assertTrue(reaches_gate_first(entry, kind, ref))

    def test_the_entry_point_prints_exactly_the_gates_record(self):
        for kind in KINDS:
            rc, out = run_entry(hs.main, [kind, d.B_APPROVAL_REF])
            self.assertEqual(rc, 2)
            self.assertEqual(json.loads(out), hs.dispatch_live(kind, d.B_APPROVAL_REF))


class Classification(unittest.TestCase):
    def test_every_entry_point_found_in_code_is_in_exactly_one_group(self):
        union = set().union(*GROUPS.values())
        self.assertEqual(sum(len(g) for g in GROUPS.values()), len(union), "a member is in two groups")
        self.assertEqual(classification_gaps(h04_modules(), GROUPS), (set(), set()))

    def test_every_group_member_exists(self):
        for group, members in GROUPS.items():
            for name in members:
                module, func = name.split(".")
                self.assertTrue(callable(getattr(importlib.import_module(module), func, None)), (group, name))

    def test_the_discovery_finds_each_kind_of_entry_point_in_a_synthetic_module(self):
        sources = {
            "a_h04": "import sys\ndef main():\n    pass\nif __name__ == '__main__':\n    sys.exit(main())\n",
            "b_h04": "def go():\n    pass\nif __name__ == '__main__':\n    raise SystemExit(go())\n",
            "c_h04": "import sys\ndef reader():\n    return sys.argv[1:]\n",
            "d_h04": "import argparse\ndef build():\n    return argparse.ArgumentParser()\n",
            "e_h04": "print('x')\nif __name__ == '__main__':\n    print('ungated')\n",
            "f_h04": "def helper():\n    return 1\n",
        }
        with tempfile.TemporaryDirectory(prefix="v3p-c3-") as tmp:
            paths = []
            for name, text in sources.items():
                (Path(tmp) / f"{name}.py").write_text(text)
                paths.append(Path(tmp) / f"{name}.py")
            self.assertEqual(discover(paths), {"a_h04.main", "b_h04.go", "c_h04.reader", "d_h04.build", "e_h04.<__main__>"})

    def test_an_entry_point_in_no_group_and_a_group_member_without_code_are_both_reported(self):
        with tempfile.TemporaryDirectory(prefix="v3p-c3-") as tmp:
            new = Path(tmp) / "new_h04.py"
            new.write_text("def main():\n    return 0\nif __name__ == '__main__':\n    raise SystemExit(main())\n")
            groups = {"kinds": {"h04_seam.main"}, "offline": {"ghost_h04.main"}}
            unclassified, missing = classification_gaps([new, HERE / "h04_seam.py"], groups)
            self.assertEqual(unclassified, {"new_h04.main"})
            self.assertEqual(missing, {"ghost_h04.main"})


class OfflineGroup(unittest.TestCase):
    """The offline commands run under the same credential, network, launch and grader spies, and the call lists stay empty. Each command
    must also have done its work: a receipt path that the command refuses would keep the spies silent for the wrong reason."""

    def test_each_offline_entry_point_runs_with_every_spy_silent(self):
        if not pins_present():
            self.skipTest("the H04 pin refs are absent from this repository")
        tmp = temp_base()
        self.addCleanup(hl.remove_workspace, tmp)
        receipts = Path(tempfile.mkdtemp(prefix="h04-offline-spy-"))  # under the temp directory that the receipt check allows
        self.addCleanup(shutil.rmtree, receipts, ignore_errors=True)
        runs = {"export_h04.main": (["--out", str(tmp / "export")], lambda: (tmp / "export" / "tree").is_dir()),
                "h04_validate.main": (["--arm", "A", "--only", "git", "--out", str(receipts / "receipt.json")],
                                      lambda: (receipts / "receipt.json").is_file()),
                "run_h04_offline.main": (["--evidence", str(receipts / "evidence")],
                                         lambda: {p.name for p in (receipts / "evidence").glob("*.json")} == {"audit.json", "capture-schema.json"})}
        self.assertEqual(set(runs), GROUPS["offline"])
        for name, (args, did_its_work) in runs.items():
            module, func = name.split(".")
            entry = getattr(importlib.import_module(module), func)
            with self.subTest(entry=name), Spies() as sp:
                rc, _ = run_entry(entry, args)
                self.assertTrue(sp.untouched(), sp.order)
                self.assertEqual(sp.order, [])
                self.assertTrue(did_its_work(), f"{name} did not do its work (exit {rc})")
                self.assertEqual(rc, 0, name)


# ---------------------------------------------------------------------------- the capture schema
class Capture(unittest.TestCase):
    """The capture schema is exactly what the dry run emits. The stand-in CLI is the driver's own dry-run script, the launch is H5's
    argv and environment, and the grade is a stub. Three dry runs serve the class: arm A with the stub grade, arm A again with an
    injected grade (the determinism check), and arm B."""

    @classmethod
    def setUpClass(cls):
        if not pins_present():
            raise unittest.SkipTest("the H04 pin refs are absent from this repository")
        cls.base = temp_base()
        cls.addClassCleanup(hl.remove_workspace, cls.base)
        cls.seen = []

        def grade(capture_dir):
            cls.seen.append(Path(capture_dir).name)
            return {"status": "injected", "label": "synthetic"}
        cls.dest = cls.base / "a"
        with Spies() as sp:
            cls.record = hs.capture_dry_run("A", cls.dest)
            cls.again = hs.capture_dry_run("A", cls.base / "a-again", grade=grade)
            cls.other = hs.capture_dry_run("B", cls.base / "b")
        cls.spies = sp

    def test_the_dry_runs_touched_no_credential_network_launch_or_grader_callable(self):
        self.assertTrue(self.spies.untouched(), self.spies.order)

    def test_the_record_has_exactly_the_schema_keys_and_is_stored_in_the_capture(self):
        for record, name in ((self.record, "a"), (self.again, "a-again"), (self.other, "b")):
            self.assertEqual(sorted(record), RECORD_KEYS)
            self.assertEqual(json.loads((self.base / name / "capture.json").read_text()), record)
            self.assertEqual(record["schema"], hs.SCHEMA)
        self.assertEqual((self.record["arm"], self.other["arm"]), ("A", "B"))

    def test_the_capture_directory_holds_the_schema_files_and_nothing_else(self):
        self.assertEqual({p.name for p in self.dest.iterdir()}, CAPTURE_FILES)
        self.assertTrue((self.dest / "repo" / ".git").is_dir())
        self.assertTrue(any(p.name != ".git" for p in (self.dest / "repo").iterdir()))

    def test_the_label_says_stub_and_not_a_model_result(self):
        for record in (self.record, self.other):
            self.assertIn("stub", record["label"])
            self.assertIn("not a model result", record["label"])
            self.assertEqual(record["grade"]["status"], "stub")
            self.assertIn("stub", record["grade"]["label"])
            self.assertIn("not a model result", record["grade"]["label"])

    def test_the_launch_section_records_the_shape_of_the_arms_launch_and_no_machine_path(self):
        launch = self.record["launch"]
        self.assertEqual(sorted(launch), ["argv", "env_keys", "profile_sha256", "request_sha256"])
        self.assertEqual(launch["request_sha256"], hl.H04_REQUEST_SHA256)
        self.assertIn("--usage-output-file", launch["argv"])
        self.assertEqual(launch["argv"][0], "<CLI>")
        self.assertIn("<REQUEST>", launch["argv"])
        self.assertIn("COPILOT_GITHUB_TOKEN", launch["env_keys"])
        self.assertEqual(launch["env_keys"], sorted(launch["env_keys"]))
        for record in (self.record, self.again, self.other):
            dump = json.dumps(record)
            for needle in ("/Users/", "/private/", "/tmp/", "/var/", "session-state", ".copilot/", "v3p-c3-"):
                self.assertNotIn(needle, dump, needle)

    def test_the_arms_launches_differ_only_where_they_name_their_own_snapshot(self):
        a, b = self.record["launch"], self.other["launch"]
        self.assertEqual(a["env_keys"], b["env_keys"])
        self.assertEqual(a["request_sha256"], b["request_sha256"])
        self.assertNotEqual(a["profile_sha256"], b["profile_sha256"])
        self.assertEqual(len(a["argv"]), len(b["argv"]))
        at = a["argv"].index("--plugin-dir") + 1
        self.assertEqual([i for i, (x, y) in enumerate(zip(a["argv"], b["argv"])) if x != y], [at])

    def test_the_stand_in_ran_with_the_launch_and_the_stream_and_usage_are_captured(self):
        cand = self.record["candidate"]
        self.assertEqual(cand["exit"], 0)
        self.assertEqual(cand["jsonl_stream"]["lines"], 2)
        self.assertEqual(cand["usage"]["premium_requests"], {"value": 0})
        self.assertEqual(cand["completion_claim"]["completion_claim_source"], "assistant.message")
        self.assertEqual(len((self.dest / "stream.jsonl").read_text().splitlines()), 2)
        self.assertEqual(json.loads((self.dest / "usage.json").read_text())["premiumRequests"], 0)

    def test_the_dry_run_changes_nothing_so_the_patch_and_the_tree_delta_are_empty(self):
        self.assertEqual(self.record["candidate"]["final_tree"]["delta_vs_start"], {"changed": [], "added": [], "removed": []})
        self.assertEqual(self.record["artifacts"]["patch"]["bytes"], 0)
        self.assertEqual((self.dest / "patch.diff").read_text(), "")

    def test_the_artifact_hashes_match_the_files_on_disk(self):
        import hashlib
        files = self.record["artifacts"]["sha256"]
        self.assertEqual(sorted(files), ["export-head.txt", "proxy-log.json", "stderr.txt", "stream.jsonl", "usage.json"])
        for name, digest in files.items():
            self.assertEqual(hashlib.sha256((self.dest / name).read_bytes()).hexdigest(), digest, name)
        patch = self.record["artifacts"]["patch"]
        self.assertEqual(hashlib.sha256((self.dest / "patch.diff").read_bytes()).hexdigest(), patch["sha256"])

    def test_the_candidate_git_hooks_and_config_are_kept_as_inert_text_only(self):
        self.assertFalse((self.dest / "repo" / ".git" / "config").exists())
        self.assertFalse((self.dest / "repo" / ".git" / "hooks").exists())
        self.assertIn("config", self.record["artifacts"]["git_stripped_to_inert_txt"])
        self.assertTrue((self.dest / "git-evidence" / "config.txt").is_file())

    def test_the_dummy_credential_never_reaches_the_capture(self):
        import re
        for name in ("a", "a-again", "b"):
            root = self.base / name
            top = [p for p in root.iterdir() if p.is_file()] + list((root / "git-evidence").iterdir())
            self.assertTrue(top)
            for f in top:
                self.assertIsNone(re.search(DUMMY_TOKEN_RX, f.read_text(errors="replace")), f"{name}/{f.name}")

    def test_an_injected_grade_replaces_the_stub_is_called_with_the_capture_directory_and_is_recorded(self):
        self.assertEqual(self.seen, ["a-again"])
        self.assertEqual(self.again["grade"], {"status": "injected", "label": "synthetic"})

    def test_the_public_record_drops_exactly_the_fields_that_change_from_run_to_run(self):
        a, again = hs.public_record(self.record), hs.public_record(self.again)
        self.assertNotIn("digest_incl_git", a["candidate"]["final_tree"])
        self.assertNotIn("repo_tree_digest_incl_git", a["artifacts"])
        self.assertEqual(a["candidate"]["final_tree"]["files"], self.record["candidate"]["final_tree"]["files"])
        self.assertEqual({**a, "grade": None}, {**again, "grade": None})
        self.assertNotEqual(a["grade"], again["grade"])
        self.assertEqual(self.record["candidate"]["final_tree"]["files"], self.other["candidate"]["final_tree"]["files"])
        self.assertEqual(hs.public_record(self.record)["artifacts"]["sha256"], hs.public_record(self.other)["artifacts"]["sha256"])

    def test_a_grade_that_is_not_a_mapping_is_refused_and_the_stub_is_the_default(self):
        with self.assertRaises(ValueError):
            hs._grade_result(lambda capture_dir: "pass", self.dest)
        with self.assertRaises(ValueError):
            hs._grade_result(lambda capture_dir: None, self.dest)
        self.assertEqual(hs._grade_result(None, self.dest), hs.STUB_GRADE)
        self.assertIsNot(hs._grade_result(None, self.dest), hs.STUB_GRADE)

    def test_an_existing_capture_directory_an_unknown_arm_and_a_grade_that_cannot_be_called_are_refused_before_any_run(self):
        with Spies() as sp:
            with self.assertRaises(ValueError):
                hs.capture_dry_run("A", self.dest)
            with self.assertRaises(ValueError):
                hs.capture_dry_run("C", self.base / "c")
            with self.assertRaises(ValueError):
                hs.capture_dry_run("A", self.base / "d", grade="pass")
        self.assertFalse((self.base / "c").exists() or (self.base / "d").exists())
        self.assertTrue(sp.untouched())


class ModuleShape(unittest.TestCase):
    def test_the_seam_has_no_credential_network_launch_or_grader_code(self):
        text = (HERE / "h04_seam.py").read_text()
        for word in ("GhAuthToken", "RealUpstream", "verify_identity", "preflight_only", "run_trial", "import grading", "grading.",
                     "c3_proxy", "socket", "urllib", "http.client", "gh auth", "Popen", "approve", "i-have-owner-approval"):
            self.assertNotIn(word, text, word)

    def test_the_seam_never_resolves_a_trusted_path_name(self):
        text = (HERE / "h04_seam.py").read_text()
        for word in ("hidden", "oracle", "calibrate", "controls"):
            self.assertNotIn(word, text, word)


if __name__ == "__main__":
    unittest.main()
