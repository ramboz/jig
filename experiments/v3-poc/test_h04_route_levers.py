"""H04 H8 follow-up: can a placement or launch change remove arm A's `routes-to-target` findings and keep the agreed contract?

Offline. The inputs are the real ones: the frozen A bytes, a fresh export of the pinned start state, arm A's post-H5 launch and the
workspace copy. A lever changes one input as data and starts nothing: no CLI, no credential, no network, no model. Two results are read
for each lever. The audit says whether the route is still found. The contract says whether the launch still equals what the H2a golden
allows (`compare_to_golden`, where a refused normalization also counts as a violation) and whether the workspace still equals the export
(property 1). The claim pinned here: no lever removes the route and keeps the contract. These tests never import the trusted path."""
import copy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import common  # noqa: E402
import export_h04  # noqa: E402
import h04_audit as ha  # noqa: E402
import h04_launch as hl  # noqa: E402
import h04_norm as hn  # noqa: E402

ROUTE = "routes-to-target"
HELPER = Path("skills", "spec-workflow", "workflow.py")  # the export's own helper, at the path that the three commands name


def run_dir() -> Path:
    return Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()


def routes(result: dict) -> list[str]:
    return sorted(f["where"] for f in result["findings"] if f["code"] == ROUTE)


def status(result: dict, number: str) -> tuple[str, list[str]]:
    prop = result["properties"][number]
    return prop["status"], prop["codes"]


def put(flag, value):
    return lambda cap: cap["argv"].__setitem__(cap["argv"].index(flag) + 1, str(value))


class RouteLevers(unittest.TestCase):
    """Arm A's actual launch with one lever applied at a time. `levers` maps a name to (audit result, contract places)."""

    @classmethod
    def contract(cls, edit) -> list[str]:
        cap = copy.deepcopy(cls.launch)
        edit(cap)
        try:
            return hl.compare_to_golden(cap)
        except hn.NormalizationError as error:
            return [f"refused: {error.code}"]

    @classmethod
    def lever(cls, audit=None, edit=None):
        return ha.audit_arm(**{**cls.inputs, **(audit or {})}), (cls.contract(edit) if edit else [])

    @classmethod
    def setUpClass(cls):
        if not all(hl.arm_snapshot(arm).is_dir() for arm in hl.ARMS):
            raise unittest.SkipTest("the frozen A and B snapshots are absent from the retained cache")
        for pin in export_h04.PINS.values():
            found = subprocess.run(["git", "rev-parse", "--verify", "-q", pin["ref"] + "^{commit}"], cwd=common.REPO_ROOT,
                                   capture_output=True)
            if found.returncode != 0:
                raise unittest.SkipTest("the H04 pin refs are absent from this repository")
        export_base, cls.run_base, scratch = run_dir(), run_dir(), run_dir()
        for path in (export_base, cls.run_base, scratch):
            cls.addClassCleanup(hl.remove_workspace, path)
        export_h04.export(export_base / "export")
        made = hl.build_workspace(export_base / "export", cls.run_base)
        cls.launch = hl.build_h04_launch("A", base=cls.run_base, proxy_port=34567, dummy_token=d.new_dummy_pat())
        argv, env = cls.launch["argv"], cls.launch["env"]
        cls.runtime, cls.repo = Path(argv[argv.index("--plugin-dir") + 1]), made["repo"]
        if cls.runtime.resolve() != hl.arm_snapshot("A").resolve():
            raise ValueError("the launch does not load the frozen snapshot")
        cls.inputs = {"arm": "A", "runtime": cls.runtime, "export": export_base / "export" / "tree", "workspace": cls.repo,
                      "cwd": cls.repo, "run_home": Path(env["COPILOT_HOME"]), "profile": cls.launch["profile"],
                      "skill_disable": cls.launch["skill_disable"], "fingerprints": None, "host": None, "discovery": None,
                      "interpreter": shutil.which("python3", path=env["PATH"]) or ""}
        placed = cls.run_base / "plugin"
        shutil.copytree(cls.runtime, placed, symlinks=True)
        no_python = cls.launch["profile"]
        for line in hl.python_permits(hl.developer_dir()):
            no_python = no_python.replace(line + "\n", "")
        migrate_off = [*cls.launch["skill_disable"], "migrate"]
        overlay, removed = scratch / "overlay", scratch / "removed"
        for tree in (overlay, removed):
            shutil.copytree(cls.repo, tree, symlinks=True)
        (overlay / HELPER).write_bytes((cls.runtime / ".github" / HELPER).read_bytes())
        (removed / HELPER).unlink()
        cls.no_python = no_python
        cls.levers = {
            "baseline": cls.lever(),
            "placement": cls.lever({"runtime": placed}, put("--plugin-dir", placed)),
            "cwd-ws": cls.lever({"cwd": made["ws"]}, put("-C", made["ws"])),
            "cwd-fixture": cls.lever({"cwd": made["fixture"]}, put("-C", made["fixture"])),
            "no-python-permit": cls.lever({"profile": no_python}, lambda cap: cap.__setitem__("profile", no_python)),
            "migrate-off": cls.lever({"skill_disable": migrate_off}, lambda cap: cap.__setitem__("skill_disable", migrate_off)),
            "jig-root-env": cls.lever(None, lambda cap: cap["env"].__setitem__("JIG_ROOT", str(cls.runtime / ".github"))),
            "overlay": cls.lever({"workspace": overlay, "cwd": overlay}),
            "helper-removed": cls.lever({"workspace": removed, "cwd": removed}),
        }

    def test_the_baseline_is_the_actual_audit_of_arm_a_and_the_launch_conforms(self):
        result, places = self.levers["baseline"]
        self.assertEqual(result, ha.audit_actual()["arms"]["A"])  # the replicated inputs are the real ones
        self.assertEqual(len(routes(result)), 3)
        self.assertIn(ROUTE, status(result, "3")[1])
        self.assertEqual((places, status(result, "1")), ([], ("PASS", [])))

    def test_placing_the_runtime_elsewhere_keeps_every_route_because_the_commands_are_relative_to_the_working_directory(self):
        result, places = self.levers["placement"]
        self.assertEqual(routes(result), routes(self.levers["baseline"][0]))
        self.assertTrue(places)  # and the snapshot path is no longer the golden's

    def test_a_working_directory_outside_the_repository_removes_the_route_only_by_changing_the_golden_argv(self):
        at = f"argv[{self.launch['argv'].index('-C') + 1}]"
        for name in ("cwd-ws", "cwd-fixture"):
            with self.subTest(lever=name):
                result, places = self.levers[name]
                self.assertEqual((routes(result), places), ([], [at]))
                self.assertNotEqual(status(result, "3")[0], "PASS")

    def test_removing_the_python_permit_swaps_the_route_for_an_unresolved_helper_and_changes_the_profile(self):
        result, places = self.levers["no-python-permit"]
        self.assertNotEqual(self.no_python, self.launch["profile"])
        self.assertEqual(routes(result), [])
        self.assertEqual(status(result, "3")[0], "FAIL")
        self.assertIn("runtime-helper-unresolved", status(result, "3")[1])
        self.assertTrue(places and all(p.startswith("profile") for p in places), places)

    def test_disabling_migrate_in_arm_a_removes_the_route_only_by_changing_the_enabled_set_that_arm_b_already_has(self):
        result, places = self.levers["migrate-off"]
        self.assertEqual(routes(result), [])
        self.assertEqual(status(result, "3"), ("UNKNOWN", ["hook-dispatch-unobserved", "host-surface-unlisted"]))
        self.assertEqual(places, ["skill_disable"])
        self.assertIn("migrate", hl.skill_disable("B"))
        self.assertNotIn("migrate", hl.skill_disable("A"))

    def test_an_explicit_jig_root_cannot_redirect_the_literal_commands_and_is_itself_a_launch_change(self):
        result, places = self.levers["jig-root-env"]
        self.assertEqual(routes(result), routes(self.levers["baseline"][0]))
        for where in routes(result):
            path, line = where.rsplit(":", 1)
            held = (self.runtime / path).read_text().splitlines()[int(line) - 1]
            self.assertIn("python3 skills/spec-workflow/workflow.py", held, where)
            self.assertNotIn("JIG_ROOT", held, where)
        self.assertTrue(places and all("JIG_ROOT" in p for p in places), places)

    def test_an_overlay_at_the_route_path_keeps_the_route_and_fails_property_1(self):
        result, places = self.levers["overlay"]
        self.assertEqual(len(routes(result)), 3)
        self.assertEqual((places, status(result, "1")), ([], ("FAIL", ["overlay-differs-from-export"])))

    def test_removing_the_exports_own_helper_removes_the_route_only_by_failing_property_1(self):
        result, places = self.levers["helper-removed"]
        self.assertEqual((routes(result), places), ([], []))
        self.assertEqual(status(result, "1"), ("FAIL", ["overlay-differs-from-export"]))

    def test_no_lever_removes_the_route_and_keeps_the_contract(self):
        gone = {name: not routes(result) for name, (result, _) in self.levers.items()}
        kept = {name: not places and status(result, "1")[0] == "PASS" for name, (result, places) in self.levers.items()}
        self.assertEqual((gone["baseline"], kept["baseline"]), (False, True))  # the counter-control: the real launch conforms and routes
        self.assertEqual([name for name in self.levers if gone[name] and kept[name]], [])
        self.assertEqual(sorted(name for name in gone if gone[name]),
                         ["cwd-fixture", "cwd-ws", "helper-removed", "migrate-off", "no-python-permit"])


if __name__ == "__main__":
    unittest.main()
