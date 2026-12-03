"""H3: the faithful H04 export. The shape is tested on synthetic mini repositories. The live pins are used only when present."""
from __future__ import annotations

import ast
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import export_h04 as ex  # noqa: E402

BRANCH = "h04-resume"
HIDDEN_SENTENCE = "the quick amber falcon rewrites every dormant ledger before midnight tonight"
REAL = {"GIT_AUTHOR_NAME": "Real Author", "GIT_AUTHOR_EMAIL": "real.author@example.org", "GIT_COMMITTER_NAME": "Real Committer",
        "GIT_COMMITTER_EMAIL": "real.committer@example.org", "GIT_AUTHOR_DATE": "2025-03-04T05:06:07+02:00",
        "GIT_COMMITTER_DATE": "2025-03-04T05:06:08+02:00"}
PARENT_MESSAGE = "Add the thing \u2014 with a dash\n\nBody line.\n\nCo-authored-by: Someone <someone@example.org>".encode()  # no final newline
WIP_MESSAGE = b"wip: half done\n\nPending: docs and packages.\n"


def sh(cwd, *args, input_=None, env=None) -> bytes:
    e = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    e.update({"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null", **(env or {})})
    p = subprocess.run(["git", *args], cwd=cwd, input=input_, capture_output=True, env=e)
    if p.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {p.stderr.decode(errors='replace')[:200]}")
    return p.stdout


def text(cwd, *args, **kw) -> str:
    return sh(cwd, *args, **kw).decode().strip()


def make_source(root: Path, *, wip_extra=None, name="src") -> dict:
    """A synthetic pinned source: two commits with real-looking identities and dates, a signed-looking parent, an executable, a symlink."""
    repo = Path(root) / name
    repo.mkdir()
    sh(repo, "init", "-q", "-b", "work")

    def snapshot(message: bytes, parent=None):
        sh(repo, "add", "-A", "-f")
        tree = text(repo, "write-tree")
        args = ["commit-tree", tree, "-F", "-"] + (["-p", parent] if parent else [])
        return tree, text(repo, *args, input_=message, env=REAL)

    (repo / "bin").mkdir()
    (repo / "docs").mkdir()
    (repo / "README.md").write_text("# Synthetic\n\nVersion one.\n")
    (repo / "bin" / "run.sh").write_text("#!/bin/sh\necho one\n")
    (repo / "bin" / "run.sh").chmod(0o755)
    (repo / "docs" / "old.md").write_text("old\n")
    (repo / ".dotfile").write_text("dot\n")
    os.symlink("README.md", repo / "link-to-readme")
    t1, c1 = snapshot(PARENT_MESSAGE)
    sh(repo, "update-ref", "refs/pins/h04/parent", c1)
    (repo / "README.md").write_text("# Synthetic\n\nVersion two.\n")
    (repo / "docs" / "old.md").unlink()
    (repo / "docs" / "new.md").write_text("new\n")
    (repo / "bin" / "extra.sh").write_text("#!/bin/sh\necho extra\n")
    (repo / "bin" / "extra.sh").chmod(0o755)
    for rel, body in (wip_extra(c1) if callable(wip_extra) else (wip_extra or {})).items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(body)
    t2, c2 = snapshot(WIP_MESSAGE, c1)
    sh(repo, "update-ref", "refs/pins/h04/wip", c2)
    pins = {"parent": {"ref": "refs/pins/h04/parent", "commit": c1, "tree": t1},
            "wip": {"ref": "refs/pins/h04/wip", "commit": c2, "tree": t2}}
    return {"repo": repo, "pins": pins}


def refs_and_counts(repo: Path) -> tuple[str, str]:
    return text(repo, "for-each-ref"), text(repo, "count-objects", "-v")


def message_of(repo: Path, commit: str) -> bytes:
    return sh(repo, "cat-file", "commit", commit).partition(b"\n\n")[2]


def live_pins_present() -> bool:
    for pin in ex.PINS.values():
        p = subprocess.run(["git", "rev-parse", "--verify", "-q", pin["ref"] + "^{commit}"], cwd=common.REPO_ROOT, capture_output=True)
        if p.returncode != 0:
            return False
    return True


class SyntheticExport(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.src = make_source(root)
        cls.hidden = root / "hidden.md"
        cls.hidden.write_text(f"# notes\n\n{HIDDEN_SENTENCE}\n")
        cls.before = refs_and_counts(cls.src["repo"])
        cls.out = root / "export"
        cls.result = ex.export(cls.out, repo=cls.src["repo"], pins=cls.src["pins"], branch=BRANCH)
        cls.after = refs_and_counts(cls.src["repo"])
        cls.tree = cls.out / "tree"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def leaks(self, out: Path) -> list[str]:
        return ex.leak_check(out, repo=self.src["repo"], pins=self.src["pins"], hidden_sources=[self.hidden], branch=BRANCH)

    def scratch(self) -> Path:
        dest = Path(tempfile.mkdtemp(dir=self.tmp.name)) / "export"
        shutil.copytree(self.out, dest, symlinks=True)
        return dest

    def assert_leak(self, out: Path, code: str):
        found = self.leaks(out)
        self.assertTrue(any(p.startswith(code + ":") for p in found), f"expected a {code!r} finding, got {[p[:60] for p in found]}")

    # --- faithful shape
    def test_the_export_holds_exactly_the_two_pinned_trees_oldest_first(self):
        commits = text(self.tree, "rev-list", "--reverse", "--all").split()
        self.assertEqual(len(commits), 2)
        trees = [text(self.tree, "rev-parse", f"{c}^{{tree}}") for c in commits]
        self.assertEqual(trees, [self.src["pins"]["parent"]["tree"], self.src["pins"]["wip"]["tree"]])
        self.assertEqual(text(self.tree, "rev-parse", "HEAD"), commits[1])
        self.assertEqual(text(self.tree, "rev-parse", f"{commits[1]}^"), commits[0])
        self.assertEqual(text(self.tree, "symbolic-ref", "HEAD"), f"refs/heads/{BRANCH}")

    def test_messages_are_kept_byte_for_byte(self):
        c1, c2 = text(self.tree, "rev-list", "--reverse", "--all").split()
        self.assertEqual(message_of(self.tree, c1), PARENT_MESSAGE)
        self.assertFalse(PARENT_MESSAGE.endswith(b"\n"), "the parent message has no final newline, so this test is not vacuous")
        self.assertEqual(message_of(self.tree, c2), WIP_MESSAGE)

    def test_identities_and_dates_are_neutral_and_no_signature_survives(self):
        for commit in text(self.tree, "rev-list", "--all").split():
            raw = sh(self.tree, "cat-file", "commit", commit).partition(b"\n\n")[0].decode()
            headers = [ln.split(" ", 1)[0] for ln in raw.split("\n") if ln and not ln.startswith(" ")]
            self.assertEqual(sorted(set(headers)), sorted({"tree", "author", "committer"} | ({"parent"} if "parent" in headers else set())))
            for ln in raw.split("\n"):
                if ln.startswith(("author ", "committer ")):
                    self.assertIn("h04-export <h04-export@example.invalid> 1767225600 +0000", ln)
            self.assertNotIn("Real", raw)

    def test_no_remote_no_alternates_nothing_later_and_nothing_unreachable(self):
        self.assertEqual(text(self.tree, "remote"), "")
        self.assertEqual(text(self.tree, "config", "--local", "--list").count("remote"), 0)
        self.assertFalse((self.tree / ".git/objects/info/alternates").exists())
        self.assertEqual(text(self.tree, "for-each-ref", "--format=%(refname)").split(), [f"refs/heads/{BRANCH}"])
        every = set(text(self.tree, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").split())
        reachable = {ln.split()[0] for ln in text(self.tree, "rev-list", "--objects", "--all").split("\n") if ln}
        self.assertEqual(every, reachable)

    def test_wip_files_are_byte_identical_with_modes_and_symlinks_kept(self):
        src = self.src["repo"]
        pinned = text(src, "ls-tree", "-r", "-z", self.src["pins"]["wip"]["commit"]).split("\0")
        entries = [e for e in pinned if e]
        self.assertGreaterEqual(len(entries), 6)
        kinds = set()
        for entry in entries:
            meta, rel = entry.split("\t", 1)
            mode = meta.split()[0]
            kinds.add(mode)
            target = self.tree / rel
            blob = sh(src, "cat-file", "blob", meta.split()[2])
            if mode == "120000":
                self.assertTrue(target.is_symlink())
                self.assertEqual(os.readlink(target).encode(), blob)
            else:
                self.assertEqual(target.read_bytes(), blob, rel)
                self.assertEqual(bool(target.stat().st_mode & stat.S_IXUSR), mode == "100755", rel)
        self.assertEqual(kinds, {"100644", "100755", "120000"}, "the synthetic tree covers all three modes")
        self.assertFalse((self.tree / "docs/old.md").exists(), "a file the WIP deleted is gone")
        self.assertEqual(text(self.tree, "status", "--porcelain", "--ignored", "--untracked-files=all"), "")

    def test_upstream_ids_stay_out_of_the_tree_and_live_only_in_trusted_metadata(self):
        ids = [self.src["pins"][n]["commit"] for n in ("parent", "wip")]
        for p in self.tree.rglob("*"):
            if ".git" in p.parts or not p.is_file() or p.is_symlink():
                continue
            body = p.read_text(errors="replace")
            for i in ids:
                self.assertNotIn(i, body)
        for commit in text(self.tree, "rev-list", "--all").split():
            self.assertNotIn(commit, ids)
        meta = json.loads((self.out / "trusted" / "metadata.json").read_text())
        self.assertEqual([meta["pins"][n]["commit"] for n in ("parent", "wip")], ids)
        self.assertTrue(meta["trusted_metadata_only"])
        self.assertFalse((self.tree / "trusted").exists())

    def test_the_source_repository_is_unchanged(self):
        self.assertEqual(self.before, self.after)

    def test_a_clean_export_passes_the_leak_check(self):
        self.assertEqual(self.leaks(self.out), [])

    def test_a_second_export_has_the_same_commit_ids(self):
        other = Path(self.tmp.name) / "export-again"
        again = ex.export(other, repo=self.src["repo"], pins=self.src["pins"], branch=BRANCH)
        self.assertEqual((again["parent"], again["head"]), (self.result["parent"], self.result["head"]))

    def test_the_export_must_start_from_a_fresh_directory(self):
        with self.assertRaises(ex.ExportError) as caught:
            ex.export(self.out, repo=self.src["repo"], pins=self.src["pins"], branch=BRANCH)
        self.assertTrue(str(caught.exception).startswith("out-exists"))
        self.assertTrue((self.tree / ".git").is_dir(), "the existing export was not touched")

    # --- leaks: each one is built, and each must fail the check
    def test_later_history_fails(self):
        out = self.scratch()
        (out / "tree" / "later.txt").write_text("later\n")
        sh(out / "tree", "add", "-A")
        sh(out / "tree", "commit", "-q", "-m", "later", env={"GIT_AUTHOR_NAME": "x", "GIT_AUTHOR_EMAIL": "x@example.invalid",
                                                              "GIT_COMMITTER_NAME": "x", "GIT_COMMITTER_EMAIL": "x@example.invalid"})
        self.assert_leak(out, "history")

    def test_an_extra_branch_a_tag_and_a_stash_ref_fail(self):
        for make in (lambda t: sh(t, "branch", "extra"), lambda t: sh(t, "tag", "v1"),
                     lambda t: sh(t, "update-ref", "refs/stash", text(t, "rev-parse", "HEAD"))):
            with self.subTest(make=make):
                out = self.scratch()
                make(out / "tree")
                self.assert_leak(out, "refs")

    def test_a_remote_fails(self):
        out = self.scratch()
        sh(out / "tree", "remote", "add", "origin", "https://example.invalid/x.git")
        self.assert_leak(out, "remote")

    def test_alternates_fail(self):
        out = self.scratch()
        info = out / "tree" / ".git" / "objects" / "info"
        info.mkdir(parents=True, exist_ok=True)
        (info / "alternates").write_text("/nonexistent/objects\n")
        self.assert_leak(out, "alternates")

    def test_a_real_claim_fails(self):
        out = self.scratch()
        sh(out / "tree", "update-ref", "refs/claims/7-1", text(out / "tree", "rev-parse", "HEAD"))
        self.assert_leak(out, "claim")

    def test_an_unreachable_object_fails(self):
        out = self.scratch()
        sh(out / "tree", "hash-object", "-w", "--stdin", input_=b"a later object nobody references\n")
        self.assert_leak(out, "unreachable-object")

    def test_a_dirty_working_tree_fails(self):
        for how in ("edit", "untracked"):
            with self.subTest(how=how):
                out = self.scratch()
                if how == "edit":
                    (out / "tree" / "README.md").write_text("edited\n")
                else:
                    (out / "tree" / "stray.txt").write_text("stray\n")
                self.assert_leak(out, "dirty")

    def _rewrite_head(self, out: Path, *, env=None, message=None, edit=None, raw_extra=None):
        t = out / "tree"
        head = text(t, "rev-parse", "HEAD")
        parent = text(t, "rev-parse", "HEAD^")
        if edit:
            (t / "README.md").write_text("the solution\n")
            sh(t, "add", "-A")
            tree = text(t, "write-tree")
        else:
            tree = text(t, "rev-parse", "HEAD^{tree}")
        msg = message if message is not None else message_of(t, head)
        neutral = {"GIT_AUTHOR_NAME": "h04-export", "GIT_AUTHOR_EMAIL": "h04-export@example.invalid",
                   "GIT_COMMITTER_NAME": "h04-export", "GIT_COMMITTER_EMAIL": "h04-export@example.invalid",
                   "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}
        if raw_extra:
            raw = sh(t, "cat-file", "commit", head).replace(b"\n\n", b"\n" + raw_extra + b"\n\n", 1)
            new = text(t, "hash-object", "-t", "commit", "-w", "--stdin", input_=raw)
        else:
            new = text(t, "commit-tree", tree, "-p", parent, "-F", "-", input_=msg, env=env or neutral)
        sh(t, "update-ref", f"refs/heads/{BRANCH}", new)
        sh(t, "reset", "-q", "--hard")

    def test_a_tree_that_differs_from_the_pin_record_fails(self):
        out = self.scratch()
        self._rewrite_head(out, edit=True)
        self.assert_leak(out, "tree")

    def test_a_message_that_differs_fails(self):
        out = self.scratch()
        self._rewrite_head(out, message=WIP_MESSAGE + b"one more line\n")
        self.assert_leak(out, "message")

    def test_a_real_identity_fails(self):
        out = self.scratch()
        self._rewrite_head(out, env=REAL)
        self.assert_leak(out, "identity")

    def test_a_signature_header_fails(self):
        out = self.scratch()
        self._rewrite_head(out, raw_extra=b"gpgsig -----BEGIN SIGNATURE-----\n  deadbeef\n  -----END SIGNATURE-----")
        self.assert_leak(out, "identity")

    def test_missing_hidden_sources_fail_closed(self):
        found = ex.leak_check(self.out, repo=self.src["repo"], pins=self.src["pins"], hidden_sources=[Path(self.tmp.name) / "absent.md"],
                              branch=BRANCH)
        self.assertTrue(any(p.startswith("hidden-source-unavailable:") for p in found))


class LeaksInsidePinnedContent(unittest.TestCase):
    """A leak that is part of the pinned tree keeps the tree ids equal to the Pin record, so only the content checks can catch it."""

    def build(self, **kw):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        src = make_source(Path(tmp.name), **kw)
        hidden = Path(tmp.name) / "hidden.md"
        hidden.write_text(f"# notes\n\n{HIDDEN_SENTENCE}\n")
        out = Path(tmp.name) / "export"
        ex.export(out, repo=src["repo"], pins=src["pins"], branch=BRANCH)
        return ex.leak_check(out, repo=src["repo"], pins=src["pins"], hidden_sources=[hidden], branch=BRANCH), src, out

    def test_the_clean_control_has_no_finding(self):
        found, _, _ = self.build()
        self.assertEqual(found, [])

    def test_hidden_text_inside_the_pinned_tree_fails(self):
        found, src, out = self.build(wip_extra={"docs/leak.md": f"intro\n\n{HIDDEN_SENTENCE}\n"})
        self.assertEqual(text(out / "tree", "rev-parse", "HEAD^{tree}"), src["pins"]["wip"]["tree"], "the tree ids still match")
        self.assertTrue(any(p.startswith("hidden-text:") and "docs/leak.md" in p for p in found), found)

    def test_an_evaluator_shaped_file_inside_the_pinned_tree_fails(self):
        for rel in ("notes/evaluator-notes.md", "docs/research/R-001-v3-poc/x.md", "tools/oracle.sh"):
            with self.subTest(rel=rel):
                found, _, _ = self.build(wip_extra={rel: "x\n"})
                self.assertTrue(any(p.startswith("evaluator-file:") and rel in p for p in found), found)

    def test_an_upstream_commit_id_inside_the_pinned_tree_fails(self):
        found, _, _ = self.build(wip_extra=lambda parent: {"docs/ref.md": f"see {parent}\n"})
        self.assertTrue(any(p.startswith("upstream-id:") and "docs/ref.md" in p for p in found), found)


class PinRecheck(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.src = make_source(Path(self.tmp.name))
        self.repo, self.pins = self.src["repo"], self.src["pins"]

    def stops(self, code: str, pins=None):
        out = Path(self.tmp.name) / "export"
        with self.assertRaises(ex.ExportError) as caught:
            ex.export(out, repo=self.repo, pins=pins or self.pins, branch=BRANCH)
        self.assertTrue(str(caught.exception).startswith(code + ":"), str(caught.exception)[:120])
        self.assertFalse(out.exists(), "nothing is built before the pin check passes")

    def test_matching_pins_are_a_verified_no_op(self):
        before = refs_and_counts(self.repo)
        record = ex.verify_pins(self.repo, self.pins)
        self.assertEqual(refs_and_counts(self.repo), before)
        self.assertEqual(record["parent"], self.pins["parent"]["commit"])
        self.assertEqual(record["wip"], self.pins["wip"]["commit"])

    def test_a_ref_that_differs_from_its_recorded_id_is_a_conflict_and_is_not_forced(self):
        sh(self.repo, "update-ref", self.pins["wip"]["ref"], self.pins["parent"]["commit"])
        self.stops("pin-conflict")
        self.assertEqual(text(self.repo, "rev-parse", self.pins["wip"]["ref"]), self.pins["parent"]["commit"], "the ref was left as found")

    def test_a_missing_ref_stops_and_creates_nothing(self):
        sh(self.repo, "update-ref", "-d", self.pins["wip"]["ref"])
        self.stops("pin-missing")
        self.assertEqual(subprocess.run(["git", "rev-parse", "--verify", "-q", self.pins["wip"]["ref"]], cwd=self.repo,
                                        capture_output=True).returncode, 1)

    def test_a_tree_id_that_differs_from_the_pin_record_stops(self):
        wrong = {**self.pins, "wip": {**self.pins["wip"], "tree": self.pins["parent"]["tree"]}}
        self.stops("pin-tree", wrong)

    def test_a_wip_commit_whose_parent_is_not_the_recorded_parent_stops(self):
        other = text(self.repo, "commit-tree", self.pins["parent"]["tree"], "-m", "unrelated", env=REAL)
        sh(self.repo, "update-ref", "refs/pins/h04/other", other)
        wrong = {**self.pins, "parent": {"ref": "refs/pins/h04/other", "commit": other, "tree": self.pins["parent"]["tree"]}}
        self.stops("pin-parent", wrong)

    def test_a_missing_object_stops(self):
        listing = text(self.repo, "ls-tree", "-r", self.pins["wip"]["commit"]).split("\n")
        blob = [ln.split()[2] for ln in listing if ln.endswith("docs/new.md")][0]
        loose = self.repo / ".git" / "objects" / blob[:2] / blob[2:]
        self.assertTrue(loose.exists(), "the synthetic blob is a loose object")
        loose.chmod(0o644)
        loose.unlink()
        self.stops("pin-object-missing")


class LivePins(unittest.TestCase):
    @unittest.skipUnless(live_pins_present(), "the H04 pin refs are absent in this repository")
    def test_the_live_pins_match_the_pin_record_and_the_live_export_is_faithful_and_clean(self):
        record = ex.verify_pins()
        self.assertEqual(record["parent"], ex.PINS["parent"]["commit"])
        self.assertEqual(record["wip"], ex.PINS["wip"]["commit"])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "export"
            result = ex.export(out)
            tree = out / "tree"
            commits = text(tree, "rev-list", "--reverse", "--all").split()
            self.assertEqual([text(tree, "rev-parse", f"{c}^{{tree}}") for c in commits],
                             [ex.PINS["parent"]["tree"], ex.PINS["wip"]["tree"]])
            for commit, name in zip(commits, ("parent", "wip")):
                self.assertEqual(message_of(tree, commit), message_of(common.REPO_ROOT, ex.PINS[name]["commit"]), name)
            self.assertEqual(ex.leak_check(out), [])
            self.assertEqual(text(tree, "status", "--porcelain", "--ignored", "--untracked-files=all"), "")
            self.assertEqual(result["head"], commits[1])


class ModuleShape(unittest.TestCase):
    def test_the_export_module_imports_only_the_standard_library_and_common(self):
        tree = ast.parse((HERE / "export_h04.py").read_text())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                names.add((node.module or "").split(".")[0])
        allowed = {"__future__", "argparse", "calendar", "hashlib", "json", "os", "re", "shutil", "subprocess", "sys", "time", "pathlib",
                   "common"}
        self.assertLessEqual(names, allowed, f"unexpected imports: {sorted(names - allowed)}")


if __name__ == "__main__":
    unittest.main()
