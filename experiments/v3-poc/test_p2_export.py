"""P2: H02 export + candidate-visible fixture + leak check (offline; spec 125-01a)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import export_h02  # noqa: E402


def git(args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)


class ExportTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out = Path(cls.tmp.name) / "export"
        cls.result = export_h02.export(cls.out)
        cls.tree = cls.out / "tree"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_single_commit_no_upstream(self):
        self.assertEqual(git(["rev-list", "--all", "--count"], self.tree).stdout.strip(), "1")
        self.assertEqual(git(["remote"], self.tree).stdout.strip(), "")
        refs = git(["for-each-ref", "--format=%(refname)"], self.tree).stdout.split()
        self.assertEqual(len(refs), 1, refs)
        self.assertNotIn(common.FRESCOPA_COMMIT, git(["rev-list", "--all"], self.tree).stdout)
        self.assertEqual(git(["count-objects", "-v"], self.tree).returncode, 0)
        self.assertFalse(list((self.tree / ".git").glob("**/packed-refs")) and
                         "origin" in (self.tree / ".git" / "packed-refs").read_text())

    def test_no_historical_fix_in_objects(self):
        for sha in git(["rev-list", "--all", "--objects"], self.tree).stdout.split():
            self.assertNotEqual(sha, common.HISTORICAL_FIX)
        self.assertEqual(git(["cat-file", "-t", common.HISTORICAL_FIX], self.tree).returncode != 0, True)

    def test_tree_content_is_pinned_start_tree(self):
        plugin = self.tree / common.PLUGIN_REL
        start = common.CACHE / f"frescopa26-{common.FRESCOPA_COMMIT[:8]}" / common.PLUGIN_REL
        for f in common.PLUGIN_FILES:
            self.assertEqual(common.sha256_file(plugin / f), common.sha256_file(start / f))

    def test_trusted_metadata_outside_tree(self):
        meta = json.loads((self.out / "trusted" / "metadata.json").read_text())
        self.assertEqual(meta["source_commit"], common.FRESCOPA_COMMIT)
        self.assertFalse((self.tree / "trusted").exists())
        self.assertTrue((self.out / "trusted" / "start-plugin" / "index.js").exists())

    def test_fixture_contents(self):
        fx = self.out / "fixture"
        for rel in ("host.js", "host.html", "daFetch.js", "payload.mjs", "serve.mjs", "host_server.mjs",
                    "sources/no-experiment.html", "sources/inactive-experiment.html",
                    "pinned/da-nx-ed472aa/sdk.js", "pinned/da-nx-ed472aa/utils.js",
                    "host-contract/context.json"):
            self.assertTrue((fx / rel).exists(), rel)
        ctx = json.loads((fx / "host-contract" / "context.json").read_text())
        self.assertEqual(ctx["canvas"]["context"]["view"], "canvas")
        self.assertEqual(ctx["edit"]["context"]["view"], "edit")
        self.assertEqual(ctx["canvas"]["context"]["org"], "markszulc")

    def test_pinned_sdk_same_bytes_as_grader(self):
        fx = self.out / "fixture" / "pinned" / "da-nx-ed472aa" / "sdk.js"
        self.assertEqual(common.sha256_file(fx), common.sha256_file(common.CACHE / "da-nx-ed472aa" / "sdk.js"))

    def test_no_grader_only_files_in_fixture_or_tree(self):
        names = {p.name for p in (self.out / "fixture").rglob("*")} | {
            p.name for p in self.tree.rglob("*") if ".git" not in p.parts}
        for banned in ("canary.html", "variants.py", "h02_grader.mjs", "oracle.sh", "evaluator-notes.md"):
            self.assertNotIn(banned, names)

    def test_leak_check_passes_on_clean_export(self):
        self.assertEqual(export_h02.leak_check(self.out), [])


class LeakCheckNegativeControls(unittest.TestCase):
    """The leak check must fail when each class of forbidden content is planted."""

    def _planted(self, rel, text):
        with tempfile.TemporaryDirectory() as t:
            out = Path(t) / "e"
            export_h02.export(out)
            p = out / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(p.read_text() + text if p.exists() else text)
            return export_h02.leak_check(out)

    def test_grader_only_string_detected(self):
        self.assertTrue(self._planted("fixture/host.js", "\n// grader-health canary\n"))

    def test_historical_fix_sha_detected(self):
        self.assertTrue(self._planted("fixture/notes.txt", common.HISTORICAL_FIX))

    def test_hidden_note_text_detected(self):
        notes = (common.REPO_ROOT / "docs/research/R-001-v3-poc/hidden/evaluator-notes.md").read_text()
        i = notes.index("H02")
        fragment = " ".join(notes[i:].split()[8:30])
        self.assertTrue(self._planted("fixture/README.md", fragment))

    def test_fix_detected_by_content_without_its_sha(self):
        probs = self._planted(f"tree/{common.PLUGIN_REL}/da-adapter.js",
                              "\nconst ok = ['edit', 'canvas'].includes(context.view);\n")
        self.assertTrue(any("fix content marker" in p for p in probs), probs)
        self.assertFalse(any("historical fix SHA" in p for p in probs), probs)

    def test_fix_content_markers_apply_to_the_candidate_visible_fixture_too(self):
        probs = self._planted("fixture/host.js", "\nconst ok = ['edit', 'canvas'].includes(context.view);\n")
        self.assertTrue(any(p.startswith("fixture/host.js") and "fix content marker" in p for p in probs), probs)
        self.assertFalse(any("historical fix SHA" in p for p in probs), probs)

    def test_receipt_scan_detects_hidden_note_phrases_and_sha(self):
        notes = (common.REPO_ROOT / "docs/research/R-001-v3-poc/hidden/evaluator-notes.md").read_text()
        i = notes.index("H02")
        fragment = " ".join(notes[i:].split()[8:30])
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / "a.json").write_text(json.dumps({"what": fragment}))
            (Path(t) / "b.json").write_text(common.HISTORICAL_FIX)
            found = export_h02.receipt_leaks(Path(t))
        self.assertEqual(sorted(f.split(":")[0] for f in found), ["a.json", "b.json"])

    def test_committed_receipts_carry_no_hidden_note_text(self):
        self.assertEqual(export_h02.receipt_leaks(common.EVIDENCE), [])

    def test_tree_drift_detected(self):
        self.assertTrue(self._planted(f"tree/{common.PLUGIN_REL}/index.js", "\n// changed\n"))


if __name__ == "__main__":
    unittest.main()
