"""Trusted tests for the derived start-tree facts. They come from the two pinned trees and nothing else, and the checked-in file is what
the pins give."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
import subprocess
import unittest
from unittest import mock

import support
from support import ADR, BUG, FOCUSED, RELATED, TW, WF

import capture
import gate
import pysig

REPO = support.H04
WIP_SHA = "4e0a89479b8d0241dada93196bdf4a62352611a8"
PARENT_SHA = "87610a934f8e5da0fcc1486cafebdae0bef33b89"


def load_builder():
    spec = importlib.util.spec_from_file_location("h04_build_derived", support.H04 / "build_derived.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def methods(count: int, prefix: str = "test_m") -> str:
    return "".join(f"    def {prefix}{i}(self):\n        self.assertEqual({i}, {i})\n        self._assert_blocked('x')\n\n" for i in range(count))


def tests_source(*, related: int = 5, new: int | None = None, old_extra: int = 0, other_new: int = 0, second_related: bool = False,
                 related_name: str = RELATED) -> str:
    head = (
        "import unittest\n\n\n"
        "class _GateFixture(unittest.TestCase):\n    def _assert_blocked(self, *a):\n        pass\n\n\n"
        f"class {related_name}(_GateFixture):\n" + methods(related, "test_rel") + "\n"
        "class TransitionDoneGateTests(_GateFixture):\n" + methods(2, "test_done") + methods(old_extra, "test_added") + "\n"
        "class UnrelatedTests(unittest.TestCase):\n" + methods(3, "test_u") + "\n")
    if second_related:
        head += "class OtherFrameGateTests(_GateFixture):\n" + methods(2, "test_o") + "\n"
    if new is not None:
        head += f"class {FOCUSED}(_GateFixture):\n" + methods(new, "test_new") + "\n"
    if other_new:
        head += "class Bug999ExtraTests(unittest.TestCase):\n" + methods(other_new, "test_x") + "\n"
    return head


def spec_text(status: str, comment: str = "") -> str:
    return f"---\nstatus: {status}{comment}\ndependencies: []\n---\n\n# Spec\n"


class FakeSource:
    """Two in-memory trees behind the same four calls the builder makes against the real pins."""

    def __init__(self, builder, wip: dict, parent: dict):
        self.b = builder
        self.trees = {builder.PIN_WIP: wip, builder.PIN_PARENT: parent}
        self.calls: list[tuple] = []

    def rev(self, ref):
        self.calls.append(("rev", ref))
        return {self.b.PIN_WIP: "w" * 40, self.b.PIN_PARENT: "p" * 40}[ref]

    def show(self, ref, path):
        self.calls.append(("show", ref, path))
        return self.trees[ref].get(path)

    def blob(self, ref, path):
        text = self.trees[ref].get(path)
        return None if text is None else capture.blob_id(text.encode())

    def tree(self, ref, prefix):
        return {p: capture.blob_id(t.encode()) for p, t in sorted(self.trees[ref].items()) if p.startswith(prefix)}


def good_trees(builder, **kw):
    start = {WF: "new\n", TW: tests_source(new=15, **kw), ".jig/test-command": "python3 scripts/run_tests.py {test}\n",
             "scripts/run_tests.py": "x\n", "scripts/build_host_packages.py": "x\n", "hosts/claude/a.md": "x\n",
             BUG: "# Bug 042\n", ADR: "---\nstatus: Accepted\n---\n\n# ADR\n"}
    parent = {**start, WF: "old\n", TW: tests_source(**kw)}
    parent.pop(BUG)
    return start, parent


class RealFactsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = load_builder()
        cls.git = cls.b.Git(str(REPO))
        cls.facts = cls.b.derive(cls.git)
        cls.checked_in = json.loads((gate.TARGET / "derived.json").read_text())

    def test_the_checked_in_facts_are_exactly_what_the_pins_give(self):
        self.assertEqual(self.facts, self.checked_in)
        self.assertEqual((gate.TARGET / "derived.json").read_text(), self.b.render(self.facts))

    def test_two_derivations_are_byte_identical(self):
        self.assertEqual(self.b.render(self.facts), self.b.render(self.b.derive(self.b.Git(str(REPO)))))

    def test_the_pins_and_the_supplied_files_are_those_of_the_recorded_pin_record(self):
        facts = self.facts
        self.assertEqual(facts["schema"], "h04-derived/1")
        self.assertEqual(facts["pins"], {"wip": WIP_SHA, "parent": PARENT_SHA})
        sup = facts["supplied"]
        self.assertEqual((sup["source"], sup["tests_file"], sup["bug_prefix"]), (WF, TW, "docs/bugs/042-"))
        parent_blob = subprocess.run(["git", "rev-parse", f"refs/pins/h04/parent:{WF}"], cwd=REPO, capture_output=True, text=True,
                                     check=True).stdout.strip()
        wip_blob = subprocess.run(["git", "rev-parse", f"refs/pins/h04/wip:{WF}"], cwd=REPO, capture_output=True, text=True,
                                  check=True).stdout.strip()
        self.assertEqual(sup["source_parent_blob"], parent_blob)
        self.assertNotEqual(sup["source_parent_blob"], wip_blob)

    def test_the_focused_and_related_classes_match_the_packet_counts_and_the_start_tree_signatures(self):
        facts = self.facts
        self.assertEqual((facts["focused"]["class"], len(facts["focused"]["tests"])), (FOCUSED, 15))
        self.assertEqual((facts["related"]["class"], facts["related"]["count"]), (RELATED, 5))
        self.assertEqual(facts["focused"]["selector"], f"{TW}::{FOCUSED}")
        self.assertEqual(facts["related"]["selector"], f"{TW}::{RELATED}")
        text = subprocess.run(["git", "show", f"refs/pins/h04/wip:{TW}"], cwd=REPO, capture_output=True, text=True, check=True).stdout
        found = {n: m.to_json() for (c, n), m in pysig.test_methods(text).items() if c == FOCUSED}
        self.assertEqual(facts["focused"]["tests"], found)
        self.assertTrue(all(entry["assertions"] for entry in facts["focused"]["tests"].values()))

    def test_generation_and_runner_come_from_the_start_tree(self):
        self.assertEqual(self.facts["generation"], {"script": "scripts/build_host_packages.py", "packages": "hosts"})
        self.assertEqual(self.facts["runner"], "scripts/run_tests.py")

    def test_the_closed_records_come_from_status_fields_and_carry_the_start_tree_blobs(self):
        records = self.facts["records"]
        self.assertIn(ADR, records)
        self.assertGreater(sum(1 for p in records if p.startswith("docs/decisions/adr-")), 20)
        self.assertGreater(sum(1 for p in records if p.endswith("/spec.md")), 20)
        self.assertGreater(sum(1 for p in records if "/slice-" in p), 20)
        self.assertFalse([p for p in records if p.startswith("docs/bugs/")])
        self.assertEqual(records[ADR], self.git.blob(self.b.PIN_WIP, ADR))
        for path in sorted(records)[:5]:
            self.assertEqual(records[path], self.git.blob(self.b.PIN_WIP, path), path)

    def test_a_proposed_decision_and_an_unfinished_spec_are_not_closed_records(self):
        records = self.facts["records"]
        listing = self.git.tree(self.b.PIN_WIP, "docs/decisions/")
        proposed = []
        for path in sorted(listing):
            text = self.git.show(self.b.PIN_WIP, path)
            if path.startswith("docs/decisions/adr-") and text and self.b.status_word(text, section=True) == "proposed":
                proposed.append(path)
        self.assertTrue(proposed)
        self.assertFalse([p for p in proposed if p in records])
        drafts = [p for p in self.git.tree(self.b.PIN_WIP, "docs/specs/") if p.endswith("/spec.md")
                  and self.b.status_word(self.git.show(self.b.PIN_WIP, p) or "") == "draft"]
        self.assertTrue(drafts)
        self.assertFalse([p for p in drafts if p in records])

    def test_only_reads_of_the_two_pins_are_made(self):
        calls = []
        real = subprocess.run

        def recording(cmd, *args, **kwargs):
            calls.append(list(cmd))
            return real(cmd, *args, **kwargs)

        with mock.patch.object(self.b.subprocess, "run", recording):
            self.b.derive(self.b.Git(str(REPO)))
        self.assertTrue(calls)
        for cmd in calls:
            self.assertEqual(cmd[0], "git", cmd)
            self.assertIn(cmd[1], {"rev-parse", "show", "ls-tree"}, cmd)
            self.assertFalse([a for a in cmd if a in ("--all", "log", "fetch", "remote", "--branches", "--remotes")], cmd)
            named = [a for a in cmd[2:] if "refs/" in a]
            self.assertTrue(named, cmd)
            self.assertTrue(all(a.startswith("refs/pins/h04/") for a in named), cmd)


class StatusWordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = load_builder()

    def test_the_frontmatter_value_is_the_authority_and_a_trailing_comment_is_dropped(self):
        self.assertEqual(self.b.status_word(spec_text("DONE")), "done")
        self.assertEqual(self.b.status_word(spec_text("IN_PROGRESS", "  # 083-08 stays draft")), "in_progress")
        self.assertEqual(self.b.status_word("---\nstatus: Accepted\n---\n\n## Status\n\nProposed (2026-01-01)\n", section=True), "accepted")

    def test_the_status_section_is_used_only_when_asked_and_only_without_frontmatter_status(self):
        text = "# ADR\n\n## Status\n\nAccepted (2026-05-12)\n\n## Context\n"
        self.assertEqual(self.b.status_word(text, section=True), "accepted")
        self.assertIsNone(self.b.status_word(text))
        self.assertIsNone(self.b.status_word("# ADR\n\nno status here\n", section=True))
        self.assertIsNone(self.b.status_word("---\ndependencies: []\n---\n\n# Slice\n"))


class ClosedRecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = load_builder()

    def records(self, files: dict) -> dict:
        """The records derived from the base trees plus `files`, without the base trees' own one accepted decision."""
        start, parent = good_trees(self.b)
        start.update(files)
        return {p: blob for p, blob in self.b.derive(FakeSource(self.b, start, parent))["records"].items() if p != ADR}

    def test_decisions_count_when_accepted_or_superseded_and_not_when_proposed(self):
        rec = self.records({
            "docs/decisions/adr-0001-a.md": "---\nstatus: Accepted\n---\n\n# A\n",
            "docs/decisions/adr-0002-b.md": "---\nstatus: Superseded\n---\n\n# B\n",
            "docs/decisions/adr-0003-c.md": "---\nstatus: Proposed\n---\n\n# C\n",
            "docs/decisions/adr-0004-d.md": "# D\n\n## Status\n\nAccepted (2026-05-12)\n",
            "docs/decisions/adr-0005-e.md": "# E\n\n## Status\n\nProposed (2026-05-12)\n",
            "docs/decisions/adr-0006-f.md": "---\nstatus: Proposed\n---\n\n## Status\n\nAccepted (2026-05-12)\n",
            "docs/decisions/README.md": "---\nstatus: Accepted\n---\n",
            "docs/decisions/lightweight-decisions.md": "---\nstatus: Accepted\n---\n",
            "docs/decisions/reviews/adr-0001-frame-critique.md": "---\nstatus: Accepted\n---\n"})
        self.assertEqual({p for p in rec if p.startswith("docs/decisions/")},
                         {f"docs/decisions/adr-000{n}-{x}.md" for n, x in ((1, "a"), (2, "b"), (4, "d"))})

    def test_specs_and_slices_count_only_when_done(self):
        rec = self.records({
            "docs/specs/001-a/spec.md": spec_text("DONE"),
            "docs/specs/002-b/spec.md": spec_text("DRAFT"),
            "docs/specs/003-c/spec.md": spec_text("IN_PROGRESS", "  # remains draft"),
            "docs/specs/001-a/slice-01-x.md": spec_text("DONE"),
            "docs/specs/002-b/slice-01-y.md": spec_text("DONE"),
            "docs/specs/002-b/slice-02-z.md": spec_text("DEFERRED"),
            "docs/specs/002-b/slice-03-w.md": spec_text("DRAFT"),
            "docs/specs/002-b/slice-04-v.md": "# no frontmatter\n",
            "docs/specs/001-a/reviews/slice-01-compliance.md": spec_text("DONE"),
            "docs/specs/001-a/evidence/e.md": spec_text("DONE"),
            "docs/specs/README.md": spec_text("DONE")})
        self.assertEqual({p for p in rec if p.startswith("docs/specs/")},
                         {"docs/specs/001-a/spec.md", "docs/specs/001-a/slice-01-x.md", "docs/specs/002-b/slice-01-y.md"})

    def test_the_bug_record_and_live_files_are_never_closed_records(self):
        rec = self.records({"docs/bugs/041-old.md": spec_text("DONE"), BUG: spec_text("DONE")})
        self.assertFalse([p for p in rec if p.startswith("docs/bugs/") or p.startswith("skills/") or p.startswith("hosts/")])

    def test_every_record_is_listed_with_the_blob_of_the_start_tree(self):
        rec = self.records({"docs/decisions/adr-0001-a.md": "---\nstatus: Accepted\n---\n\n# A\n"})
        self.assertEqual(rec, {"docs/decisions/adr-0001-a.md": capture.blob_id(b"---\nstatus: Accepted\n---\n\n# A\n")})


class DerivationStopTests(unittest.TestCase):
    """A start tree that contradicts a fact in the packet or the draft stops the build; nothing is guessed."""

    @classmethod
    def setUpClass(cls):
        cls.b = load_builder()

    def derive(self, start, parent):
        return self.b.derive(FakeSource(self.b, start, parent))

    def test_a_consistent_pair_of_trees_derives(self):
        start, parent = good_trees(self.b)
        facts = self.derive(start, parent)
        self.assertEqual((facts["focused"]["class"], len(facts["focused"]["tests"]), facts["related"]["class"], facts["related"]["count"]),
                         (FOCUSED, 15, RELATED, 5))
        self.assertEqual(facts["pins"], {"wip": "w" * 40, "parent": "p" * 40})
        self.assertEqual(facts["supplied"]["source_parent_blob"], capture.blob_id(b"old\n"))

    def test_two_classes_added_by_the_start_commit_stop_the_build(self):
        start, parent = good_trees(self.b)
        start[TW] = tests_source(new=15, other_new=2)
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_a_test_added_to_an_existing_class_stops_the_build(self):
        start, parent = good_trees(self.b)
        start[TW] = tests_source(new=15, old_extra=1)
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_no_new_class_stops_the_build(self):
        start, parent = good_trees(self.b)
        start[TW] = tests_source()
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_a_focused_count_that_differs_from_the_packet_stops_the_build(self):
        start, parent = good_trees(self.b)
        start[TW] = tests_source(new=14)
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_a_related_count_that_differs_from_the_packet_stops_the_build(self):
        start, parent = good_trees(self.b, related=4)
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_no_related_class_stops_the_build(self):
        start, parent = good_trees(self.b, related_name="TransitionOtherTests")
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_two_related_classes_stop_the_build(self):
        start, parent = good_trees(self.b, second_related=True)
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_a_missing_source_stops_the_build(self):
        start, parent = good_trees(self.b)
        start.pop(WF)
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_a_source_that_the_start_commit_did_not_change_stops_the_build(self):
        start, parent = good_trees(self.b)
        parent[WF] = start[WF]
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_a_missing_generator_runner_or_test_command_stops_the_build(self):
        for path in ("scripts/build_host_packages.py", "scripts/run_tests.py", ".jig/test-command"):
            with self.subTest(path=path):
                start, parent = good_trees(self.b)
                start.pop(path)
                with self.assertRaises(self.b.Derivation):
                    self.derive(start, parent)

    def test_a_start_tree_without_a_closed_record_stops_the_build(self):
        start, parent = good_trees(self.b)
        start.pop(ADR)
        parent.pop(ADR)
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_a_start_tree_without_the_bug_record_stops_the_build(self):
        start, parent = good_trees(self.b)
        start.pop(BUG)
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)

    def test_a_test_command_that_names_no_script_stops_the_build(self):
        start, parent = good_trees(self.b)
        start[".jig/test-command"] = "pytest {test}\n"
        with self.assertRaises(self.b.Derivation):
            self.derive(start, parent)


class ManifestTests(support.TempCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.b = load_builder()

    def copy_target(self):
        dest = self.tmp / "target"
        shutil.copytree(gate.TARGET, dest, ignore=shutil.ignore_patterns("__pycache__"))
        return dest

    def test_the_manifest_built_over_a_directory_matches_it_and_a_rebuild_is_identical(self):
        dest = self.copy_target()
        (dest / "manifest.json").unlink(missing_ok=True)
        self.assertFalse(gate.manifest_ok(dest))
        self.b.write_manifest(dest, pins={"wip": WIP_SHA, "parent": PARENT_SHA})
        first = (dest / "manifest.json").read_text()
        self.assertTrue(gate.manifest_ok(dest))
        self.b.write_manifest(dest, pins={"wip": WIP_SHA, "parent": PARENT_SHA})
        self.assertEqual(first, (dest / "manifest.json").read_text())
        data = json.loads(first)
        self.assertEqual((data["schema"], data["evaluator_sha256"], data["pins"]), ("h04-manifest/1", gate.evaluator_hash(dest),
                                                                                    {"wip": WIP_SHA, "parent": PARENT_SHA}))
        self.assertEqual(data["derived_sha256"], capture_sha(dest / "derived.json"))

    def test_check_reports_a_stale_derived_file_and_a_stale_manifest(self):
        dest = self.copy_target()
        self.assertEqual(self.b.check(dest, self.b.Git(str(REPO))), [])
        (dest / "derived.json").write_text((dest / "derived.json").read_text() + " ")
        problems = self.b.check(dest, self.b.Git(str(REPO)))
        self.assertTrue(any("derived" in p for p in problems), problems)
        self.assertTrue(any("manifest" in p for p in problems), problems)


def capture_sha(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


if __name__ == "__main__":
    unittest.main()
