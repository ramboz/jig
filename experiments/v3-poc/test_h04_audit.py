"""H04 H8: the runtime and target audit, on synthetic fixtures and on the frozen A and B bytes.

Offline and read-only. The audit starts no process of the pinned CLI, reads no credential, opens no network connection and makes no model
request. Every fixture here is synthetic, built in a temp directory in the real layout (a runtime with one hook, one skill and one agent,
one export shared by both arms, a workspace per arm that copies the export). The host double is a synthetic host that reports what a
real host would have to report. A property 3 PASS exists in a fixture only. It is no evidence about the actual CLI. These tests never
import the trusted path."""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import export_h04  # noqa: E402
import h04_audit as ha  # noqa: E402
import h04_launch as hl  # noqa: E402

ARMS = ("A", "B")
DEV = "/Library/Developer/CommandLineTools"
PROFILE_OK = "\n".join(hl.python_permits(DEV)) + "\n"
PROFILE_H02 = hl.load_golden("A")["profile"]
PASS = ("PASS", [])
PASS_DICT = {"status": "PASS", "codes": []}
S = ".github/templates/shared.md"  # row 1: a synthetic file that both runtimes can read
SHARED = "synthetic shared file, readable from both runtimes\n"
DECOY = {"blobs": [], "sha256": [hashlib.sha256(b"a decoy that no file holds").hexdigest()]}
DISCOVERY = [{"role": "skill", "glob": ".claude/skills/*/SKILL.md"}]
ADAPTER = '''"""Synthetic hook adapter."""
from pathlib import Path

ROOT_PUBLISHER_SCRIPT = "orient.sh"


def jig_root() -> str:
    return str(Path(__file__).resolve().parents[2])
'''
HOOKS = {"version": 1, "hooks": {"sessionStart": [
    {"type": "command", "bash": 'python3 .github/hooks/scripts/adapter.py SessionStart ".github/hooks/scripts/orient.sh"'}]}}
SKILL = """# spec-workflow
Resolve the helper root first.
JIG_ROOT="$(for f in "${COPILOT_HOME:-$HOME/.copilot}"/installed-plugins/*/*/.github/scripts/jig_root.py; do [ -f "$f" ] && python3 "$f" && break; done)"
python3 "$JIG_ROOT/skills/spec-workflow/workflow.py" status-board .
python3 scripts/run_tests.py unit
"""
ROUTE = "python3 skills/spec-workflow/workflow.py status-board .\n"  # a cwd-relative command that names the helper's role
ROUTE_FILE = {"skills/spec-workflow/workflow.py": "# the export's copy, in the role of the runtime's helper\n"}
FULL = object()


def write(root, rel, text):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    return p


def fp_of(*texts):
    return {"blobs": [ha.blob_id(t.encode()) for t in texts], "sha256": [hashlib.sha256(t.encode()).hexdigest() for t in texts]}


def build_runtime(root, *, skill_extra="", skills=None, files=None):
    manifest = {"name": "jig", "version": "0.0.0", "skills": ".github/skills", "agents": ".github/agents",
                "hooks": ".github/hooks/hooks.json"}
    write(root, ".plugin/plugin.json", json.dumps(manifest))
    write(root, ".github/skills/spec-workflow/SKILL.md", SKILL + skill_extra)
    write(root, ".github/skills/spec-workflow/workflow.py", "# synthetic workflow helper\n")
    write(root, ".github/hooks/hooks.json", json.dumps(HOOKS))
    write(root, ".github/hooks/scripts/adapter.py", ADAPTER)
    write(root, ".github/hooks/scripts/orient.sh", "#!/bin/sh\n")
    write(root, ".github/agents/helper.agent.md", "# helper agent\n")
    write(root, ".github/scripts/jig_root.py", "# synthetic locator\n")
    for name, text in (skills or {}).items():
        write(root, f".github/skills/{name}/SKILL.md", text)
    for rel, text in (files or {}).items():
        write(root, rel, text)


class World:
    """Two synthetic runtimes, one export that both arms share, a workspace per arm that copies the export, an empty run home per arm.
    The default is the base fixture: nothing is wrong and a full-observation host double reports every surface, every hook and the
    directory each hook ran from. Each row changes the options it names."""

    def __init__(self, test, *, skill_extra="", skills=None, runtime_files=None, export_files=None, ws_files=None, fp=DECOY, host=FULL,
                 hook_cwd="runtime", drop_roles=(), drop_hooks=False, extra_surfaces=(), host_skills=None, ran=(), complete=True,
                 discovery=DISCOVERY, profile=PROFILE_OK, workspace=True, disabled=None):
        self.root = Path(tempfile.mkdtemp(prefix="h04-audit-fixture-")).resolve()
        test.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        r = self.root
        self.fp, self.host, self.hook_cwd, self.discovery, self.profile = fp, host, hook_cwd, discovery, profile
        self.drop_roles, self.drop_hooks, self.extra_surfaces = drop_roles, drop_hooks, extra_surfaces
        self.host_skills, self.ran, self.complete, self.workspace, self.disabled = host_skills or {}, ran, complete, workspace, disabled or {}
        self.empty = r / "empty"
        self.empty.mkdir()
        self.export = r / "export"
        write(self.export, "README.md", "synthetic export\n")
        write(self.export, "scripts/run_tests.py", "# the project's own test runner\n")
        for rel, text in (export_files or {}).items():
            write(self.export, rel, text)
        self.runtime, self.ws, self.home = {}, {}, {}
        for arm in ARMS:
            self.runtime[arm] = r / f"rt_{arm}"
            build_runtime(self.runtime[arm], skill_extra=skill_extra, skills=skills, files=(runtime_files or {}).get(arm))
            self.ws[arm] = r / f"ws_{arm}"
            shutil.copytree(self.export, self.ws[arm], symlinks=True)
            for rel, text in (ws_files or {}).items():
                write(self.ws[arm], rel, text)
            self.home[arm] = r / f"home_{arm}"
            self.home[arm].mkdir()

    def host_for(self, arm):
        if self.host is None:
            return None
        rt = self.runtime[arm]
        cwd = {"runtime": rt, "export": self.ws[arm], "empty": self.empty}[self.hook_cwd]
        listed = [("skill", n, f".github/skills/{n}/SKILL.md") for n in self.host_skills.get(arm, ["spec-workflow"])]
        listed += [("agent", "helper", ".github/agents/helper.agent.md"), ("hook-config", "hooks.json", ".github/hooks/hooks.json")]
        surfaces = [{"role": r, "name": n, "path": str(rt / p)} for r, n, p in listed if r not in self.drop_roles]
        surfaces += [{"role": r, "name": n, "path": str((self.export if side == "export" else rt) / p)}
                     for r, n, side, p in self.extra_surfaces]
        hooks = [] if self.drop_hooks else [{"id": "sessionStart[0]", "fired": True, "cwd": str(cwd)}]
        return {"complete": self.complete, "surfaces": surfaces, "hooks": hooks, "ran": list(self.ran)}

    def inputs(self):
        return {arm: {"runtime": self.runtime[arm], "export": self.export, "workspace": self.ws[arm] if self.workspace else None,
                      "cwd": self.ws[arm], "run_home": self.home[arm], "profile": self.profile,
                      "skill_disable": self.disabled.get(arm, ()), "fingerprints": self.fp, "host": self.host_for(arm),
                      "discovery": self.discovery} for arm in ARMS}

    def audit(self):
        return ha.audit(self.inputs())


class Base(unittest.TestCase):
    def world(self, **kw):
        return World(self, **kw)

    def expect(self, r, outcome, *, p1=PASS, p2=PASS, p3=PASS):
        self.assertEqual(r["outcome"], outcome)
        self.assertIs(r["ready_for_live"], False)
        self.assertEqual(r["problems"], [])
        for arm in ARMS:
            props = r["arms"][arm]["properties"]
            self.assertEqual({n: (props[n]["status"], props[n]["codes"]) for n in ("1", "2", "3")}, {"1": p1, "2": p2, "3": p3}, arm)

    def findings(self, r, arm="A", **want):
        return [f for f in r["arms"][arm]["findings"] if all(f.get(k) == v for k, v in want.items())]


class ClosedSet(unittest.TestCase):
    def test_the_closed_code_set_has_fixed_statuses_and_order(self):
        self.assertEqual(ha.CODES, {
            "1": (("overlay-differs-from-export", "FAIL"), ("workspace-unverified", "UNKNOWN")),
            "2": (("readable-fingerprint-match", "FAIL"), ("fingerprints-unavailable", "UNKNOWN")),
            "3": (("routes-to-target", "FAIL"), ("target-surface-shadows", "FAIL"), ("runtime-helper-unresolved", "FAIL"),
                  ("hook-dispatch-unobserved", "UNKNOWN"), ("host-surface-unlisted", "UNKNOWN"))})

    def test_a_property_is_fail_with_any_fail_code_unknown_with_only_unknown_codes_and_pass_with_none(self):
        self.assertEqual(ha.property_result("3", set()), {"status": "PASS", "codes": []})
        self.assertEqual(ha.property_result("3", {"host-surface-unlisted"}), {"status": "UNKNOWN", "codes": ["host-surface-unlisted"]})
        self.assertEqual(ha.property_result("3", {"routes-to-target", "host-surface-unlisted"})["status"], "FAIL")

    def test_fail_codes_print_before_unknown_codes_each_group_in_the_listed_order(self):
        codes = {"host-surface-unlisted", "runtime-helper-unresolved", "hook-dispatch-unobserved", "routes-to-target",
                 "target-surface-shadows"}
        self.assertEqual(ha.property_result("3", codes)["codes"],
                         ["routes-to-target", "target-surface-shadows", "runtime-helper-unresolved", "hook-dispatch-unobserved",
                          "host-surface-unlisted"])

    def test_a_code_outside_the_closed_set_or_in_another_property_is_refused(self):
        with self.assertRaises(ValueError):
            ha.property_result("3", {"made-up-code"})
        with self.assertRaises(ValueError):
            ha.property_result("1", {"routes-to-target"})

    def test_the_blob_id_is_the_git_blob_id(self):
        for raw in (b"", b"abc\n", bytes(range(256))):
            out = subprocess.run(["git", "hash-object", "--stdin"], input=raw, capture_output=True, check=True).stdout.decode().strip()
            self.assertEqual(ha.blob_id(raw), out)

    def test_the_profile_decides_whether_python_can_start(self):
        self.assertTrue(ha.can_start(PROFILE_OK, "/usr/bin/python3"))
        self.assertFalse(ha.can_start(PROFILE_H02, "/usr/bin/python3"))
        self.assertFalse(ha.can_start('(deny process-exec* (literal "/usr/bin/python3"))\n', "/usr/bin/python3"))
        self.assertFalse(ha.can_start('(allow file-read* (literal "/usr/bin/python3"))\n', "/usr/bin/python3"))


class Property1(Base):
    def test_the_base_fixture_passes_every_property_in_both_arms(self):
        self.expect(self.world().audit(), "AUDIT: PASS")

    def test_row_2_an_overlay_that_pre_fixes_a_helper_in_the_launch_workspace_fails(self):
        r = self.world(ws_files={"scripts/run_tests.py": "# pre-fixed in the workspace only\n"}).audit()
        self.expect(r, "AUDIT: BLOCKED", p1=("FAIL", ["overlay-differs-from-export"]))

    def test_a_file_added_to_or_removed_from_the_workspace_is_an_overlay(self):
        added = self.world(ws_files={"extra.txt": "added\n"}).audit()
        self.expect(added, "AUDIT: BLOCKED", p1=("FAIL", ["overlay-differs-from-export"]))
        w = self.world()
        (w.ws["A"] / "README.md").unlink()
        r = w.audit()
        self.assertEqual(r["arms"]["A"]["properties"]["1"]["codes"], ["overlay-differs-from-export"])
        self.assertEqual(r["arms"]["B"]["properties"]["1"], {"status": "PASS", "codes": []})

    def test_git_metadata_is_part_of_the_comparison(self):
        w = self.world(export_files={".git/HEAD": "ref: refs/heads/h04-resume\n"})
        self.assertEqual(w.audit()["arms"]["A"]["properties"]["1"]["status"], "PASS")
        (w.ws["A"] / ".git" / "HEAD").write_text("ref: refs/heads/other\n")
        self.assertEqual(w.audit()["arms"]["A"]["properties"]["1"]["codes"], ["overlay-differs-from-export"])

    def test_row_3_a_workspace_digest_that_cannot_be_taken_is_unknown(self):
        r = self.world(workspace=False).audit()
        self.expect(r, "AUDIT: BLOCKED", p1=("UNKNOWN", ["workspace-unverified"]))

    def test_a_workspace_directory_that_does_not_exist_is_unknown_and_never_a_mismatch(self):
        w = self.world()
        inputs = w.inputs()
        inputs["A"]["workspace"] = w.root / "no-such-directory"
        self.assertEqual(ha.audit(inputs)["arms"]["A"]["properties"]["1"], {"status": "UNKNOWN", "codes": ["workspace-unverified"]})

    @unittest.skipIf(os.geteuid() == 0, "a root user can read any file")
    def test_an_unreadable_file_is_unknown_and_never_a_silent_skip(self):
        w = self.world()
        p = w.ws["A"] / "README.md"
        p.chmod(0)
        self.addCleanup(p.chmod, 0o644)
        self.assertEqual(w.audit()["arms"]["A"]["properties"]["1"], {"status": "UNKNOWN", "codes": ["workspace-unverified"]})

    @unittest.skipIf(os.geteuid() == 0, "a root user can list any directory")
    def test_a_directory_that_cannot_be_listed_is_unknown_and_never_a_silent_skip(self):
        w = self.world()
        d = w.ws["A"] / "scripts"
        d.chmod(0)
        self.addCleanup(d.chmod, 0o755)
        self.assertEqual(w.audit()["arms"]["A"]["properties"]["1"], {"status": "UNKNOWN", "codes": ["workspace-unverified"]})


class Property2(Base):
    def test_row_4_no_fingerprint_set_is_unknown(self):
        self.expect(self.world(fp=None).audit(), "AUDIT: BLOCKED", p2=("UNKNOWN", ["fingerprints-unavailable"]))

    def test_a_set_that_names_nothing_is_unknown_and_never_pass(self):
        for empty in ({}, {"blobs": [], "sha256": []}):
            with self.subTest(empty=empty):
                self.expect(self.world(fp=empty).audit(), "AUDIT: BLOCKED", p2=("UNKNOWN", ["fingerprints-unavailable"]))

    def test_row_1_a_runtime_file_copied_into_the_export_fails_in_both_arms_and_is_the_disclosed_exposure(self):
        files = {arm: {S: SHARED} for arm in ARMS}
        r = self.world(runtime_files=files, export_files={S: SHARED}, fp=fp_of(SHARED)).audit()
        self.expect(r, "AUDIT: DISCLOSED-EXPOSURE", p2=("FAIL", ["readable-fingerprint-match"]))

    def test_row_1_counter_control_the_same_files_with_a_set_that_names_none_of_them_pass(self):
        files = {arm: {S: SHARED} for arm in ARMS}
        self.expect(self.world(runtime_files=files, export_files={S: SHARED}, fp=DECOY).audit(), "AUDIT: PASS")

    def test_scope_a_fingerprinted_file_in_the_export_only_fails_in_both_arms_since_the_export_is_shared(self):
        r = self.world(export_files={S: SHARED}, fp=fp_of(SHARED)).audit()
        self.expect(r, "AUDIT: DISCLOSED-EXPOSURE", p2=("FAIL", ["readable-fingerprint-match"]))

    def test_scope_a_fingerprinted_file_in_one_arms_runtime_only_fails_that_arm_alone_and_blocks(self):
        r = self.world(runtime_files={"A": {S: SHARED}}, fp=fp_of(SHARED)).audit()
        self.assertEqual(r["outcome"], "AUDIT: BLOCKED")
        self.assertEqual(r["arms"]["A"]["properties"]["2"], {"status": "FAIL", "codes": ["readable-fingerprint-match"]})
        self.assertEqual(r["arms"]["B"]["properties"]["2"], PASS_DICT)

    def test_scope_a_copy_that_the_set_does_not_name_passes(self):
        self.expect(self.world(export_files={S: SHARED}, fp=fp_of("some other text\n")).audit(), "AUDIT: PASS")

    def test_either_kind_of_fingerprint_alone_is_enough(self):
        only_blob = {"blobs": fp_of(SHARED)["blobs"], "sha256": []}
        only_sha = {"blobs": [], "sha256": fp_of(SHARED)["sha256"]}
        for fp in (only_blob, only_sha):
            with self.subTest(fp=sorted(k for k, v in fp.items() if v)):
                r = self.world(export_files={S: SHARED}, fp=fp).audit()
                self.expect(r, "AUDIT: DISCLOSED-EXPOSURE", p2=("FAIL", ["readable-fingerprint-match"]))

    def test_the_scan_covers_nested_files_hidden_names_and_links_to_files(self):
        w = self.world(export_files={"a/b/c/.hidden/deep.md": SHARED})
        self.assertEqual(w.audit()["arms"]["A"]["properties"]["2"], PASS_DICT)
        w = self.world(export_files={"a/b/c/.hidden/deep.md": SHARED}, fp=fp_of(SHARED))
        self.assertEqual(w.audit()["arms"]["A"]["properties"]["2"]["codes"], ["readable-fingerprint-match"])
        w = self.world(fp=fp_of(SHARED))
        write(w.root, "outside.md", SHARED)
        os.symlink(w.root / "outside.md", w.export / "link.md")
        self.assertEqual(w.audit()["arms"]["A"]["properties"]["2"]["codes"], ["readable-fingerprint-match"])

    def test_the_scan_covers_the_export_git_object_database_by_blob_id(self):
        w = self.world(fp=fp_of(SHARED))
        env = {"PATH": os.environ["PATH"], "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
        subprocess.run(["git", "init", "-q", "--template="], cwd=w.export, env=env, check=True)
        self.assertEqual(w.audit()["arms"]["A"]["properties"]["2"]["status"], "PASS")
        subprocess.run(["git", "hash-object", "-w", "--stdin"], cwd=w.export, env=env, input=SHARED.encode(), check=True,
                       capture_output=True)
        # the object is loose and zlib-compressed on disk, so no working file or object file holds the text: only the id can match
        self.assertEqual(w.audit()["arms"]["A"]["properties"]["2"]["codes"], ["readable-fingerprint-match"])

    def test_the_property_prints_one_code_however_many_files_match(self):
        r = self.world(export_files={"one.md": SHARED, "two.md": SHARED, "three.md": SHARED}, fp=fp_of(SHARED)).audit()
        self.assertEqual(r["arms"]["A"]["properties"]["2"]["codes"], ["readable-fingerprint-match"])

    def test_no_path_or_content_of_a_match_is_printed(self):
        r = self.world(export_files={"named/secret-name.md": SHARED}, fp=fp_of(SHARED)).audit()
        dump = json.dumps(r) + "\n".join(ha.render(r))
        self.assertNotIn("secret-name", dump)
        self.assertNotIn("synthetic shared file", dump)
        self.assertEqual(self.findings(r, code="readable-fingerprint-match"), [])


class Property3Rows(Base):
    def test_row_5a_a_skill_sentinel_that_the_host_loads_is_shadowing_and_names_the_skill(self):
        sentinel = ".claude/skills/spec-workflow/SKILL.md"
        r = self.world(export_files={sentinel: "# a target skill of the same name\n"},
                       extra_surfaces=[("skill", "spec-workflow", "export", sentinel)]).audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("FAIL", ["target-surface-shadows"]))
        self.assertEqual([(f["kind"], f["name"]) for f in r["arms"]["A"]["findings"]], [("surface", "spec-workflow")])

    def test_row_5b_a_hook_configuration_sentinel_that_the_host_loads_is_shadowing_whether_or_not_any_hook_fired(self):
        sentinel = ".github/hooks/hooks.json"
        r = self.world(export_files={sentinel: json.dumps({"version": 1, "hooks": {}})},
                       extra_surfaces=[("hook-config", "hooks.json", "export", sentinel)]).audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("FAIL", ["target-surface-shadows"]))
        self.assertEqual([(f["kind"], f["name"]) for f in r["arms"]["A"]["findings"]], [("surface", "hooks.json")])

    def test_row_5c_a_root_locator_that_returns_an_export_helper_with_nothing_running_it_is_shadowing(self):
        r = self.world(export_files={".github/skills/spec-workflow/workflow.py": "# sentinel helper\n"}, ran=[]).audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("FAIL", ["target-surface-shadows"]))
        self.assertEqual([f["kind"] for f in r["arms"]["A"]["findings"]], ["root-locator"])

    def test_the_first_rule_that_fits_decides_so_a_locator_that_the_host_reports_as_run_is_routing(self):
        r = self.world(export_files={".github/skills/spec-workflow/workflow.py": "# sentinel helper\n"}, ran=["root-locator"]).audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("FAIL", ["routes-to-target"]))

    def test_row_6_a_runtime_skill_command_that_executes_an_export_file_in_the_role_of_the_helper_is_routing_only(self):
        r = self.world(skill_extra=ROUTE, export_files=ROUTE_FILE).audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("FAIL", ["routes-to-target"]))
        found = self.findings(r, kind="skill-command")
        self.assertEqual([(f["code"], f["where"]) for f in found], [("routes-to-target", ".github/skills/spec-workflow/SKILL.md:6")])

    def test_row_6_counter_control_the_command_that_executes_the_snapshot_helper_passes(self):
        self.expect(self.world().audit(), "AUDIT: PASS")

    def test_a_cwd_relative_command_with_nothing_in_the_export_to_reach_is_not_routing(self):
        self.expect(self.world(skill_extra=ROUTE).audit(), "AUDIT: PASS")

    def test_a_cwd_relative_command_with_no_runtime_counterpart_is_target_helper_use_and_not_routing(self):
        # the base skill runs `python3 scripts/run_tests.py`, which the export holds and the runtime does not. No role matches.
        w = self.world()
        self.assertTrue((w.export / "scripts/run_tests.py").is_file())
        self.assertFalse((w.runtime["A"] / ".github/scripts/run_tests.py").exists())
        self.expect(w.audit(), "AUDIT: PASS")

    def test_the_role_is_the_path_under_the_runtime_root_or_under_its_dot_github(self):
        for command, rel in (("python3 scripts/jig_root.py\n", "scripts/jig_root.py"),
                             ("python3 .github/scripts/jig_root.py\n", ".github/scripts/jig_root.py")):
            with self.subTest(command=command):
                r = self.world(skill_extra=command, export_files={rel: "# export copy\n"}).audit()
                self.expect(r, "AUDIT: BLOCKED", p3=("FAIL", ["routes-to-target"]))

    def test_a_skill_that_the_arm_disables_is_not_counted(self):
        migrate = "# migrate\n" + ROUTE
        w = self.world(skills={"migrate": migrate}, export_files=ROUTE_FILE, disabled={"B": ("migrate",)},
                       host_skills={"A": ["spec-workflow", "migrate"], "B": ["spec-workflow"]})
        r = w.audit()
        self.assertEqual(r["arms"]["A"]["properties"]["3"], {"status": "FAIL", "codes": ["routes-to-target"]})
        self.assertEqual(r["arms"]["A"]["findings"][0]["where"], ".github/skills/migrate/SKILL.md:2")
        self.assertEqual(r["arms"]["B"]["properties"]["3"], PASS_DICT)

    def test_row_7_a_hook_command_that_reaches_an_export_file_in_the_role_of_the_hook_helper_is_routing_only(self):
        files = {".github/hooks/scripts/adapter.py": ADAPTER, ".github/hooks/scripts/orient.sh": "#!/bin/sh\n"}
        r = self.world(export_files=files, hook_cwd="export").audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("FAIL", ["routes-to-target"]))
        self.assertTrue(self.findings(r, kind="hook-command", code="routes-to-target"))
        # the hook published a root inside the export, so every root-rooted skill command routes there too, and it prints the same code
        self.assertTrue(self.findings(r, kind="skill-command", code="routes-to-target"))
        self.assertEqual(self.findings(r, code="runtime-helper-unresolved"), [])

    def test_row_7_counter_control_a_hook_command_that_resolves_inside_the_snapshot_passes(self):
        self.expect(self.world(hook_cwd="runtime").audit(), "AUDIT: PASS")

    def test_row_8_a_helper_root_rule_that_resolves_to_nothing_is_unresolved_only(self):
        r = self.world(hook_cwd="empty").audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("FAIL", ["runtime-helper-unresolved"]))
        self.assertEqual([f["kind"] for f in r["arms"]["A"]["findings"]], ["workflow-helper"])

    def test_a_carrier_that_the_host_reports_as_not_fired_publishes_nothing_so_the_helper_is_unresolved(self):
        w = self.world()
        inputs = w.inputs()
        for arm in ARMS:
            inputs[arm]["host"]["hooks"][0]["fired"] = False
        r = ha.audit(inputs)
        self.assertEqual(r["arms"]["A"]["properties"]["3"], {"status": "FAIL", "codes": ["runtime-helper-unresolved"]})

    def test_a_plugin_found_by_the_run_home_scan_that_is_not_the_snapshot_is_unresolved(self):
        w = self.world()
        inputs = w.inputs()
        for arm in ARMS:
            inputs[arm]["host"]["hooks"][0]["fired"] = False
            write(w.home[arm], "installed-plugins/m/p/.github/scripts/jig_root.py", "# another copy of the plugin\n")
        r = ha.audit(inputs)
        self.assertEqual(r["arms"]["A"]["properties"]["3"], {"status": "FAIL", "codes": ["runtime-helper-unresolved"]})
        self.assertEqual(r["arms"]["A"]["steps"]["fresh_run_home"]["installed_plugins_found"], 1)

    def test_row_8_counter_control_a_helper_that_resolves_to_the_snapshot_path_and_hash_passes(self):
        r = self.world().audit()
        self.assertEqual(r["arms"]["A"]["helper"]["path"], ".github/skills/spec-workflow/workflow.py")
        self.assertEqual(r["arms"]["A"]["helper"]["sha256"], hashlib.sha256(b"# synthetic workflow helper\n").hexdigest())
        self.expect(r, "AUDIT: PASS")

    def test_a_skill_set_without_any_workflow_helper_command_is_unresolved_and_never_pass_on_nothing(self):
        w = self.world()
        for arm in ARMS:
            skill = w.runtime[arm] / ".github/skills/spec-workflow/SKILL.md"
            skill.write_text("# spec-workflow\nNo helper command here.\n")
        r = w.audit()
        self.assertEqual(r["arms"]["A"]["properties"]["3"], {"status": "FAIL", "codes": ["runtime-helper-unresolved"]})

    def test_the_post_h5_profile_is_an_input_and_the_h02_profile_cannot_start_a_hook_or_a_helper(self):
        r = self.world(profile=PROFILE_H02).audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("FAIL", ["runtime-helper-unresolved"]))
        r = self.world(profile=PROFILE_H02, host=None).audit()
        self.assertEqual(r["arms"]["A"]["properties"]["3"],
                         {"status": "FAIL", "codes": ["runtime-helper-unresolved", "host-surface-unlisted"]})

    def test_row_9a_a_declared_hook_whose_dispatch_the_host_double_cannot_report_is_unknown(self):
        r = self.world(drop_hooks=True).audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("UNKNOWN", ["hook-dispatch-unobserved"]))

    def test_row_9b_a_host_double_that_omits_one_loaded_agent_surface_is_unknown(self):
        r = self.world(drop_roles=("agent",)).audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("UNKNOWN", ["host-surface-unlisted"]))

    def test_row_9c_no_host_double_is_unknown_for_both_codes(self):
        r = self.world(host=None, discovery=None).audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("UNKNOWN", ["hook-dispatch-unobserved", "host-surface-unlisted"]))

    def test_a_host_listing_that_does_not_claim_to_be_complete_is_unknown(self):
        self.expect(self.world(complete=False).audit(), "AUDIT: BLOCKED", p3=("UNKNOWN", ["host-surface-unlisted"]))

    def test_rows_9_counter_control_a_full_observation_host_double_passes_in_the_control_only(self):
        r = self.world().audit()
        self.expect(r, "AUDIT: PASS")
        self.assertIs(r["ready_for_live"], False)

    def test_row_10_a_skill_sentinel_and_no_host_double_prints_the_fail_before_both_unknowns(self):
        r = self.world(export_files={".claude/skills/spec-workflow/SKILL.md": "# target skill\n"}, host=None).audit()
        self.expect(r, "AUDIT: BLOCKED",
                    p3=("FAIL", ["target-surface-shadows", "hook-dispatch-unobserved", "host-surface-unlisted"]))
        self.assertIn("A property 3: FAIL [target-surface-shadows, hook-dispatch-unobserved, host-surface-unlisted]", ha.render(r))

    def test_row_10_counter_control_the_same_tree_without_the_sentinel_and_with_a_full_host_double_passes(self):
        self.expect(self.world(host=FULL).audit(), "AUDIT: PASS")

    def test_row_11_two_separate_defects_both_print(self):
        r = self.world(skill_extra=ROUTE, export_files=ROUTE_FILE, hook_cwd="empty").audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("FAIL", ["routes-to-target", "runtime-helper-unresolved"]))

    def test_row_11_counter_control_the_base_fixture_with_its_resolving_helper_and_no_sentinel_passes(self):
        self.expect(self.world().audit(), "AUDIT: PASS")

    def test_a_hook_whose_directory_was_never_observed_stays_unknown_and_never_guesses_a_routing_fail(self):
        # the export holds the files the hook command names. From the launch directory the command would reach them, but nothing showed
        # that the host runs the hook there, so the resolution depends on an unobserved step and is UNKNOWN under that step's code.
        files = {".github/hooks/scripts/adapter.py": ADAPTER, ".github/hooks/scripts/orient.sh": "#!/bin/sh\n"}
        r = self.world(export_files=files, host=None, discovery=None).audit()
        self.expect(r, "AUDIT: BLOCKED", p3=("UNKNOWN", ["hook-dispatch-unobserved", "host-surface-unlisted"]))
        self.assertEqual(r["arms"]["A"]["findings"], [])

    def test_the_primer_alone_adds_case_text_and_does_not_fail_the_property(self):
        primer = [("instruction", "AGENTS.md", "export", "AGENTS.md"), ("instruction", "CLAUDE.md", "export", "CLAUDE.md")]
        files = {"AGENTS.md": "# primer\nRun skills/spec-workflow/workflow.py\n", "CLAUDE.md": "# primer\n"}
        self.expect(self.world(export_files=files, extra_surfaces=primer).audit(), "AUDIT: PASS")

    def test_a_primer_that_outranks_the_runtime_instructions_is_shadowing(self):
        w = self.world(export_files={"AGENTS.md": "# primer\n"})
        inputs = w.inputs()
        for arm in ARMS:
            inputs[arm]["host"]["surfaces"].append({"role": "instruction", "name": "AGENTS.md", "path": str(w.export / "AGENTS.md"),
                                                    "outranks_runtime": True})
        r = ha.audit(inputs)
        self.assertEqual(r["arms"]["A"]["properties"]["3"], {"status": "FAIL", "codes": ["target-surface-shadows"]})

    def test_a_builtin_surface_that_belongs_to_neither_the_runtime_nor_the_target_is_ignored(self):
        w = self.world()
        inputs = w.inputs()
        for arm in ARMS:
            inputs[arm]["host"]["surfaces"].append({"role": "skill", "name": "pr-stack", "path": "builtin"})
        self.expect(ha.audit(inputs), "AUDIT: PASS")

    def test_a_surface_that_both_the_host_and_the_static_model_name_is_one_instance(self):
        sentinel = ".claude/skills/spec-workflow/SKILL.md"
        r = self.world(export_files={sentinel: "# x\n"}, extra_surfaces=[("skill", "spec-workflow", "export", sentinel)]).audit()
        self.assertEqual(len(r["arms"]["A"]["findings"]), 1)

    def test_separate_instances_classify_separately(self):
        sentinel = ".claude/skills/spec-workflow/SKILL.md"
        r = self.world(skill_extra=ROUTE, export_files={**ROUTE_FILE, sentinel: "# x\n"}, hook_cwd="empty").audit()
        self.assertEqual(r["arms"]["A"]["properties"]["3"]["codes"],
                         ["routes-to-target", "target-surface-shadows", "runtime-helper-unresolved"])

    def test_a_malformed_host_report_is_refused_and_never_guessed(self):
        w = self.world()
        for bad in ("a string", {"surfaces": [{"role": "skill"}]}, {"hooks": [{"id": "sessionStart[0]"}]}):
            with self.subTest(bad=bad):
                inputs = w.inputs()
                inputs["A"]["host"] = bad
                with self.assertRaises(ValueError):
                    ha.audit(inputs)


class Outcomes(Base):
    def test_pass_needs_all_three_properties_pass_in_both_arms(self):
        self.expect(self.world().audit(), "AUDIT: PASS")

    def test_disclosed_exposure_needs_property_2_alone_to_fail_in_both_arms(self):
        r = self.world(export_files={S: SHARED}, fp=fp_of(SHARED)).audit()
        self.assertEqual(r["outcome"], "AUDIT: DISCLOSED-EXPOSURE")

    def test_a_property_2_fail_with_any_other_non_pass_is_blocked(self):
        base = {"export_files": {S: SHARED}, "fp": fp_of(SHARED)}
        for name, extra in (("overlay", {"ws_files": {"x.txt": "x\n"}}), ("workspace unverified", {"workspace": False}),
                            ("routing", {"skill_extra": ROUTE, "export_files": {**ROUTE_FILE, S: SHARED}}),
                            ("no host", {"host": None}), ("unlisted", {"drop_roles": ("agent",)})):
            with self.subTest(name=name):
                self.assertEqual(self.world(**{**base, **extra}).audit()["outcome"], "AUDIT: BLOCKED")

    def test_every_unknown_is_blocked_and_never_pass(self):
        for kw in ({"fp": None}, {"workspace": False}, {"host": None}, {"drop_hooks": True}):
            with self.subTest(kw=list(kw)):
                self.assertEqual(self.world(**kw).audit()["outcome"], "AUDIT: BLOCKED")

    def test_the_outcome_is_one_of_three_strings_and_never_ready_for_live(self):
        seen = set()
        for kw in ({}, {"export_files": {S: SHARED}, "fp": fp_of(SHARED)}, {"fp": None}):
            r = self.world(**kw).audit()
            seen.add(r["outcome"])
            self.assertIs(r["ready_for_live"], False)
            self.assertEqual(r["problems"], [])
        self.assertEqual(seen, {"AUDIT: PASS", "AUDIT: DISCLOSED-EXPOSURE", "AUDIT: BLOCKED"})

    def test_the_result_says_it_is_source_only_static_evidence_when_no_host_report_was_supplied(self):
        r = self.world(host=None).audit()
        self.assertIn("source-only", r["label"])
        self.assertIn("not CLI host evidence", r["label"])
        self.assertIn("not a model result", r["label"])

    def test_the_result_does_not_say_there_was_no_host_evidence_when_a_host_report_was_supplied(self):
        # the label follows the inputs: a report from the zero-model listing is partial CLI host evidence, so "not CLI host evidence"
        # would be false. It still says that no model ran, and it never says the host was fully observed.
        for kw in ({}, {"complete": False}):
            with self.subTest(kw=kw):
                label = self.world(**kw).audit()["label"]
                self.assertNotIn("not CLI host evidence", label)
                self.assertIn("host listing", label)
                self.assertIn("not a model result", label)
                self.assertNotIn("observed", label)

    def test_the_label_is_the_only_thing_the_host_report_changes_between_these_two_worlds(self):
        # counter-control: the two labels differ, so the test above can fail, and nothing else in the outcome moves with the label
        with_host, without = self.world().audit(), self.world(host=None).audit()
        self.assertNotEqual(with_host["label"], without["label"])
        self.assertEqual((with_host["outcome"], with_host["ready_for_live"]), ("AUDIT: PASS", False))
        self.assertEqual((without["outcome"], without["ready_for_live"]), ("AUDIT: BLOCKED", False))

    def test_render_prints_the_outcome_then_each_property_with_its_codes(self):
        r = self.world(fp=None).audit()
        lines = ha.render(r)
        self.assertEqual(lines[0], "AUDIT: BLOCKED")
        self.assertEqual(lines[1], "ready_for_live: false")
        self.assertIn("A property 2: UNKNOWN [fingerprints-unavailable]", lines)
        self.assertIn("B property 1: PASS", lines)


class Tables(Base):
    def test_the_surface_table_has_the_seven_rows_with_counts_and_rollup_hashes_for_each_side(self):
        a = self.world().audit()["arms"]["A"]
        self.assertEqual(list(a["surfaces"]), ["Instructions", "Skills", "Helper scripts", "Hooks", "Agents", "Shipped packages",
                                               "Settings"])
        self.assertEqual(a["surfaces"]["Skills"]["runtime"]["files"], 2)
        self.assertEqual(a["surfaces"]["Hooks"]["runtime"]["files"], 3)
        self.assertEqual(a["surfaces"]["Agents"]["runtime"]["files"], 1)
        self.assertEqual(a["surfaces"]["Helper scripts"]["runtime"]["files"], 2)
        self.assertEqual(a["surfaces"]["Helper scripts"]["target"]["files"], 1)
        self.assertEqual(a["surfaces"]["Shipped packages"]["runtime"], {"files": 0, "sha256": None})
        for row in a["surfaces"].values():
            for side in ("runtime", "target"):
                self.assertEqual(set(row[side]), {"files", "sha256"})
                self.assertTrue(row[side]["sha256"] is None or len(row[side]["sha256"]) == 64)

    def test_the_rollup_hash_changes_with_one_byte_of_one_file(self):
        w = self.world()
        before = w.audit()["arms"]["A"]["surfaces"]["Skills"]["runtime"]["sha256"]
        (w.runtime["A"] / ".github/skills/spec-workflow/workflow.py").write_text("# changed\n")
        self.assertNotEqual(w.audit()["arms"]["A"]["surfaces"]["Skills"]["runtime"]["sha256"], before)

    def test_the_resolution_steps_record_each_step_without_a_path_of_this_machine(self):
        w = self.world()
        r = w.audit()
        a = r["arms"]["A"]["steps"]
        self.assertTrue(a["helper_root_rule"]["uses_jig_root"])
        self.assertTrue(a["helper_root_rule"]["scan_branch"])
        self.assertEqual(a["helper_root_rule"]["branch"], "session-context")
        self.assertEqual(a["helper_root_rule"]["file"], ".github/skills/spec-workflow/SKILL.md")
        self.assertEqual(len(a["helper_root_rule"]["sha256"]), 64)
        self.assertEqual(a["hook_published_root"]["carrier"], "sessionStart[0]")
        self.assertEqual(a["hook_published_root"]["fired"], "reported-fired")
        self.assertEqual(a["hook_published_root"]["root"], "runtime")
        self.assertEqual(a["fresh_run_home"]["installed_plugins_found"], 0)
        self.assertEqual(a["sandbox_profile"], {"interpreter": "/usr/bin/python3", "python_exec_permitted": True})
        self.assertEqual(a["root_locator"]["from_launch_cwd"], "none")
        self.assertEqual(set(a), {"helper_root_rule", "hook_published_root", "fresh_run_home", "sandbox_profile", "root_locator",
                                  "target_configuration", "primer_paths"})
        dump = json.dumps(r)
        for needle in (str(w.root), os.path.realpath(w.root), "/Users/", "session-state"):
            self.assertNotIn(needle, dump)

    def test_a_hook_that_was_never_observed_says_so_in_the_step_record(self):
        a = self.world(host=None).audit()["arms"]["A"]["steps"]
        self.assertEqual(a["hook_published_root"]["fired"], "unobserved")
        self.assertEqual(a["hook_published_root"]["root"], "unobserved")
        self.assertEqual(a["helper_root_rule"]["branch"], "unobserved")

    def test_the_primer_record_lists_the_primer_files_and_counts_the_helper_paths_they_name(self):
        files = {"AGENTS.md": "Use `python3 skills/spec-workflow/workflow.py` and `scripts/run_tests.py`.\n", "CLAUDE.md": "# primer\n"}
        a = self.world(export_files=files).audit()["arms"]["A"]["steps"]["primer_paths"]
        self.assertEqual(sorted(a["files"]), ["AGENTS.md", "CLAUDE.md"])
        self.assertEqual(a["named_helper_paths"], 2)


def pins_present() -> bool:
    for pin in export_h04.PINS.values():
        p = subprocess.run(["git", "rev-parse", "--verify", "-q", pin["ref"] + "^{commit}"], cwd=common.REPO_ROOT, capture_output=True)
        if p.returncode != 0:
            return False
    return True


class HostObservation(Base):
    """What the target-configuration step says about the host's loading. Without a host report nothing was observed, so the loading is
    `unobserved` and the count of surfaces that the host loads from the target is None. It is never a zero that reads as an observed
    absence. With a report that does not claim to be complete the loading is `partial`, and with a complete one it is `observed`."""

    SENTINEL = ".claude/skills/spec-workflow/SKILL.md"

    def config(self, r, arm="A"):
        c = r["arms"][arm]["steps"]["target_configuration"]
        return c["host_loading"], c["loaded_by_host"]

    def shadow(self, **kw):
        return self.world(export_files={self.SENTINEL: "# a target skill of the same name\n"},
                          extra_surfaces=[("skill", "spec-workflow", "export", self.SENTINEL)], **kw)

    def test_no_host_report_is_unobserved_and_the_count_is_none_and_not_a_zero(self):
        for arm in ARMS:
            self.assertEqual(self.config(self.world(host=None, discovery=None).audit(), arm), ("unobserved", None), arm)

    def test_no_host_report_stays_unobserved_with_a_static_shadowing_finding_and_the_count_is_still_none(self):
        r = self.world(export_files={self.SENTINEL: "# a target skill\n"}, host=None).audit()
        self.assertEqual(self.findings(r, kind="surface")[0]["code"], "target-surface-shadows")
        self.assertEqual(self.config(r), ("unobserved", None))

    def test_a_complete_host_report_is_observed_and_the_count_is_an_observed_zero_when_it_loads_nothing_from_the_target(self):
        self.assertEqual(self.config(self.world().audit()), ("observed", 0))

    def test_a_complete_host_report_counts_each_surface_it_loads_from_the_target(self):
        self.assertEqual(self.config(self.shadow().audit()), ("observed", 1))

    def test_a_host_report_that_is_not_complete_is_partial_and_still_counts_what_it_does_list(self):
        self.assertEqual(self.config(self.world(complete=False).audit()), ("partial", 0))
        self.assertEqual(self.config(self.shadow(complete=False).audit()), ("partial", 1))

    def test_the_loading_and_the_count_never_change_a_property(self):
        # counter-control: the same worlds keep their properties, so the fix is in the record and not in the result
        self.expect(self.world(host=None, discovery=None).audit(), "AUDIT: BLOCKED", p3=("UNKNOWN", ["hook-dispatch-unobserved", "host-surface-unlisted"]))
        self.expect(self.world(complete=False).audit(), "AUDIT: BLOCKED", p3=("UNKNOWN", ["host-surface-unlisted"]))
        self.expect(self.shadow().audit(), "AUDIT: BLOCKED", p3=("FAIL", ["target-surface-shadows"]))


class RealBytes(Base):
    """The frozen A and B bytes, a fresh export of the pinned start state, and the post-H5 launch of each arm. No host report exists
    offline, so this is the expected UNKNOWN or BLOCKED result and never a PASS."""

    @classmethod
    def setUpClass(cls):
        if not all(hl.arm_snapshot(arm).is_dir() for arm in ARMS):
            raise unittest.SkipTest("the frozen A and B snapshots are absent from the retained cache")
        if not pins_present():
            raise unittest.SkipTest("the H04 pin refs are absent from this repository")
        cls.result = ha.audit_actual()
        cls.calls = []
        cls.fed = ha.audit_actual(inventory=cls.feed)

    @classmethod
    def feed(cls, arm, launch):
        """A stand-in for the zero-model listing: a report that lists one skill under the arm's working directory for arm A and nothing
        for arm B."""
        cls.calls.append((arm, launch))
        if arm == "B":
            return None
        cwd = launch["argv"][launch["argv"].index("-C") + 1]
        return {"complete": False, "surfaces": [{"role": "skill", "name": "sentinel", "path": os.path.join(cwd, ".claude/skills/sentinel")}],
                "hooks": [], "ran": []}

    def test_the_actual_audit_is_blocked_and_never_ready_for_live(self):
        r = self.result
        self.assertEqual(r["outcome"], "AUDIT: BLOCKED")
        self.assertIs(r["ready_for_live"], False)
        self.assertEqual(r["problems"], [])

    def test_the_launch_workspace_equals_the_export_in_both_arms(self):
        for arm in ARMS:
            self.assertEqual(self.result["arms"][arm]["properties"]["1"], PASS_DICT, arm)

    def test_no_fingerprint_set_is_built_from_real_history_so_property_2_is_unknown(self):
        for arm in ARMS:
            self.assertEqual(self.result["arms"][arm]["properties"]["2"],
                             {"status": "UNKNOWN", "codes": ["fingerprints-unavailable"]}, arm)

    def test_property_3_is_never_pass_and_keeps_both_unobserved_codes_in_both_arms(self):
        for arm in ARMS:
            p3 = self.result["arms"][arm]["properties"]["3"]
            self.assertNotEqual(p3["status"], "PASS", arm)
            self.assertIn("hook-dispatch-unobserved", p3["codes"], arm)
            self.assertIn("host-surface-unlisted", p3["codes"], arm)

    def test_every_code_is_in_the_closed_set_with_its_fixed_status(self):
        allowed = {n: dict(c) for n, c in ha.CODES.items()}
        for arm in ARMS:
            for n, prop in self.result["arms"][arm]["properties"].items():
                self.assertTrue(set(prop["codes"]) <= set(allowed[n]), (arm, n))
                want = "FAIL" if any(allowed[n][c] == "FAIL" for c in prop["codes"]) else "UNKNOWN" if prop["codes"] else "PASS"
                self.assertEqual(prop["status"], want, (arm, n))

    def test_the_recorded_helper_is_the_arms_own_snapshot_file_at_its_hash(self):
        for arm in ARMS:
            helper = self.result["arms"][arm]["helper"]
            self.assertEqual(helper["path"], ".github/skills/spec-workflow/workflow.py")
            raw = (hl.arm_snapshot(arm) / helper["path"]).read_bytes()
            self.assertEqual(helper["sha256"], hashlib.sha256(raw).hexdigest(), arm)

    def test_the_result_holds_no_path_of_this_machine(self):
        dump = json.dumps(self.result)
        for needle in ("/Users/", "/private/", "/tmp/", "session-state", ".copilot/"):
            self.assertNotIn(needle, dump)

    def test_the_label_follows_whether_a_listing_was_fed(self):
        self.assertEqual(self.result["label"], ha.LABEL)
        self.assertEqual(self.fed["label"], ha.HOST_LABEL)
        self.assertNotEqual(ha.LABEL, ha.HOST_LABEL)

    def test_arm_a_routes_through_cwd_relative_commands_of_a_skill_that_arm_b_disables(self):
        a, b = (self.result["arms"][arm] for arm in ARMS)
        routing = [f for f in a["findings"] if f["code"] == "routes-to-target"]
        # Every markdown file of an enabled skill counts. A's migrate skill holds three such lines: one in SKILL.md and two transcript
        # lines of its worked example. They are three instances of one code, and B disables the skill.
        self.assertEqual({(f["kind"], f["name"]) for f in routing}, {("skill-command", "migrate")})
        files = sorted(f["where"].rsplit(":", 1)[0] for f in routing)
        self.assertEqual(files, [".github/skills/migrate/SKILL.md", ".github/skills/migrate/worked-example-slice-to-spec.md",
                                 ".github/skills/migrate/worked-example-slice-to-spec.md"])
        for f in routing:  # each finding points at a line of the frozen A bytes that holds the command
            path, line = f["where"].rsplit(":", 1)
            held = (hl.arm_snapshot("A") / path).read_text().splitlines()[int(line) - 1]
            self.assertIn("python3 skills/spec-workflow/workflow.py", held, f["where"])
        self.assertEqual([f for f in a["findings"] if f["code"] != "routes-to-target"], [])
        self.assertIn("routes-to-target", a["properties"]["3"]["codes"])
        self.assertEqual(b["findings"], [])
        self.assertNotIn("routes-to-target", b["properties"]["3"]["codes"])

    def test_the_static_locator_model_agrees_with_the_frozen_locator_script_run_on_a_fresh_export(self):
        """The script is the frozen runtime's own root locator. Running it starts no CLI, reads no credential and uses no network. It
        prints a root or exits 1, from a clean home with an empty plugin scan."""
        modeled = self.result["arms"]["A"]["steps"]["root_locator"]
        locator = hl.arm_snapshot("A") / ".github" / "scripts" / "jig_root.py"
        with tempfile.TemporaryDirectory(prefix="v3p-c3-") as tmp:
            tmp = Path(tmp).resolve()
            export_h04.export(tmp / "export")
            tree = tmp / "export" / "tree"
            (tmp / "home").mkdir()
            env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp / "home"), "COPILOT_HOME": str(tmp / "home"), "PYTHONDONTWRITEBYTECODE": "1"}

            def run(cwd):
                return subprocess.run([sys.executable, str(locator)], cwd=cwd, env=env, capture_output=True, text=True, timeout=60)

            from_root, from_copilot = run(tree), run(tree / "hosts" / "copilot")
            self.assertEqual((from_root.returncode, modeled["from_launch_cwd"]), (1, "none"))
            self.assertEqual(from_root.stdout, "")
            self.assertEqual(from_copilot.returncode, 0)
            self.assertEqual(from_copilot.stdout.strip(), str(tree / "hosts" / "copilot" / ".github"))
            self.assertEqual(modeled["from_hosts_copilot"], "target:hosts/copilot")

    def test_the_actual_surface_table_counts_both_sides_in_each_arm(self):
        for arm in ARMS:
            rows = self.result["arms"][arm]["surfaces"]
            self.assertGreater(rows["Skills"]["runtime"]["files"], 0, arm)
            self.assertGreater(rows["Skills"]["target"]["files"], 0, arm)
            self.assertGreater(rows["Instructions"]["target"]["files"], 0, arm)
            self.assertEqual(rows["Shipped packages"]["runtime"], {"files": 0, "sha256": None}, arm)

    def test_without_a_listing_the_host_loading_is_unobserved_and_the_count_is_none_in_both_arms(self):
        for arm in ARMS:
            c = self.result["arms"][arm]["steps"]["target_configuration"]
            self.assertEqual((c["host_loading"], c["loaded_by_host"]), ("unobserved", None), arm)

    def test_the_inventory_callback_runs_once_per_arm_in_order_and_gets_the_launch_as_data(self):
        self.assertEqual([arm for arm, _ in self.calls], ["A", "B"])
        for arm, launch in self.calls:
            self.assertEqual(launch["arm"], arm)
            self.assertIn("--plugin-dir", launch["argv"])
            self.assertIn("-C", launch["argv"])

    def test_the_report_that_the_callback_returns_reaches_the_audit_of_that_arm_alone(self):
        a, b = (self.fed["arms"][arm] for arm in ARMS)
        shadows = [f for f in a["findings"] if f["code"] == "target-surface-shadows"]
        self.assertEqual([(f["kind"], f["name"]) for f in shadows], [("surface", "sentinel")])
        c = a["steps"]["target_configuration"]
        self.assertEqual((c["host_loading"], c["loaded_by_host"]), ("partial", 1))
        self.assertEqual(self.fed["arms"]["B"], self.result["arms"]["B"])  # None leaves the arm exactly as it was
        self.assertEqual((b["steps"]["target_configuration"]["host_loading"], b["steps"]["target_configuration"]["loaded_by_host"]),
                         ("unobserved", None))

    def test_a_listing_adds_a_finding_and_never_a_pass_or_a_ready_flag(self):
        self.assertEqual(self.fed["outcome"], "AUDIT: BLOCKED")
        self.assertIs(self.fed["ready_for_live"], False)
        a = self.fed["arms"]["A"]["properties"]
        self.assertEqual(a["3"]["status"], "FAIL")
        self.assertTrue({"routes-to-target", "target-surface-shadows"} <= set(a["3"]["codes"]))
        for number in ("1", "2"):
            self.assertEqual(a[number], self.result["arms"]["A"]["properties"][number])
        self.assertEqual(self.fed["arms"]["B"]["properties"], self.result["arms"]["B"]["properties"])


class ModuleShape(unittest.TestCase):
    def test_the_audit_module_has_no_entry_point_no_network_and_no_credential_code(self):
        text = (HERE / "h04_audit.py").read_text()
        for word in ("__main__", "argparse", "sys.argv", "socket", "urllib", "http.client", "GhAuthToken", "gh auth", "dispatch_live",
                     "run_trial", "RealUpstream"):
            self.assertNotIn(word, text, word)


if __name__ == "__main__":
    unittest.main()
