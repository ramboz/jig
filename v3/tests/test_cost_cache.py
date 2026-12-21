"""Slice 155-01: `cost.py --cache DIR`, always against a run without it, on synthetic logs only."""
import contextlib
import hashlib
import importlib.util
import io
import itertools
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import test_cost as logs
from support import V3

COST = V3 / "tools" / "cost.py"
PEGBOARD = V3 / "tests" / "fixtures" / "pegboard"
ENTRY = "[0-9a-f]" * 64 + ".json"
OUTPUTS = ([], ["--by", "project,task"], ["--json"], ["--records"])
SELECTIONS = ([], ["--since", "2026-12-02"], ["--host", "claude"])
fresh_module = itertools.count()


def changed_digit(entry: bytes) -> bytes:
    """The entry with its first call's amount changed, which is still valid JSON."""
    if b'"calls":[[' not in entry:
        return entry + b" "
    at = entry.index(b",", entry.index(b'"calls":[[')) + 1  # past the span number
    return entry[:at] + (b"7" if entry[at : at + 1] != b"7" else b"8") + entry[at + 1 :]


def forged(entry: bytes) -> bytes:
    """The entry with a history that is no list of lists, and a checksum that matches."""
    head, body = entry.split(b"\n", 1)
    body = body.replace(b'"history":null', b'"history":[1,2]').replace(b'"history":[[', b'"history":[1,[')
    return json.dumps({**json.loads(head), "sum": hashlib.sha256(body).hexdigest()}).encode() + b"\n" + body


def older(path: Path, seconds: int) -> None:
    """Make `path` look `seconds` older than now: logs are read oldest first."""
    t = time.time() - seconds
    os.utime(path, (t, t))


class CacheBase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(os.path.realpath(tmp.name))
        self.home = self.tmp / "home"
        self.home.mkdir()
        self.dir = self.tmp / "cache"
        self.homes = dict.fromkeys(("COPILOT_HOME", "CLAUDE_CONFIG_DIR", "CODEX_HOME"), str(self.home))

    def module(self, code: Path = COST):
        """cost.py as a fresh module: nothing it keeps in memory carries over from another run."""
        spec = importlib.util.spec_from_file_location(f"cost_cache_{next(fresh_module)}", code)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod  # its dataclasses look their module up
        self.addCleanup(sys.modules.pop, spec.name, None)
        spec.loader.exec_module(mod)
        return mod

    scratch = None  # cost.py's pattern for folders that are no project; temporary folders match the default

    def cost(self, *args, cache=None, naive=False, code=COST, reads=None):
        """(exit code, stdout, stderr) of one run; `reads` counts the logs it parsed."""
        mod = self.module(code)
        mod.SCRATCH = self.scratch or mod.SCRATCH
        if naive:  # what a cache keyed only by each log's own size and time would do

            class Naive(mod.Cache):
                def holds(self, e, basis, reader, seen):
                    return e["basis"][2][0] == basis[2][0]

            mod.Cache = Naive
        if reads is not None:
            for cls in (mod.Copilot, mod.Claude, mod.Codex):
                def read(s, _orig=cls.read):
                    reads.append(s.path)
                    return _orig(s)

                cls.read = read
        argv = [*args, *(["--cache", str(cache)] if cache is not None else [])]
        out, err = io.StringIO(), io.StringIO()
        env = {**self.homes, "HOME": str(self.tmp)}
        with mock.patch.dict(os.environ, env), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                rc = mod.main(argv)
            except SystemExit as e:
                rc = e.code
        return rc, out.getvalue(), err.getvalue()

    def assertSameAsFresh(self, *args, cache=None):
        """With the cache, stdout and exit code are those of a run without it."""
        want = self.cost(*args)
        got = self.cost(*args, cache=cache or self.dir)
        self.assertEqual(got[:2], want[:2], args)
        return got

    def entries(self, folder=None):
        return sorted((folder or self.dir).glob(ENTRY))


class Unchanged(CacheBase):
    def setUp(self):
        super().setUp()
        for host in ("copilot", "claude", "codex"):
            shutil.copytree(PEGBOARD / host, self.home / host)
        self.homes = {"COPILOT_HOME": str(self.home / "copilot"), "CLAUDE_CONFIG_DIR": str(self.home / "claude"),
                      "CODEX_HOME": str(self.home / "codex")}

    def test_every_output_and_selection_is_the_same_on_an_empty_and_a_filled_cache(self):  # AC 2
        for n, (out, pick) in enumerate(itertools.product(OUTPUTS, SELECTIONS)):
            cache = self.tmp / f"c{n}"
            for _ in ("empty", "filled"):
                self.assertSameAsFresh(*out, *pick, cache=cache)
            self.assertTrue(self.entries(cache), (out, pick))

    def test_no_log_is_parsed_again_when_none_changed(self):  # AC 3
        first, second = [], []
        self.cost("--records", cache=self.dir, reads=first)
        self.cost("--records", cache=self.dir, reads=second)
        self.assertEqual(len(first), 5)
        self.assertEqual(second, [])

    def test_two_spellings_of_one_encoding_share_entries_and_another_encoding_does_not(self):
        def read_with(name):
            reads = []
            with mock.patch("locale.getpreferredencoding", return_value=name):
                self.cost("--records", cache=self.dir, reads=reads)
            return len(reads)

        # With no locale set, Python names it "utf-8" in a parent process and "UTF-8" in its child.
        self.assertEqual([read_with(n) for n in ("utf-8", "UTF-8", "ISO-8859-1", "latin-1")], [5, 0, 5, 0])

    def test_without_the_option_nothing_is_written_and_with_it_only_inside_dir(self):  # AC 1

        def tree():
            return {p: (p.stat().st_size, p.stat().st_mtime_ns) for p in self.tmp.rglob("*")}

        before = tree()
        self.cost("--records")
        self.cost()
        self.assertEqual(tree(), before)
        self.cost("--records", cache=self.dir / "new" / "dir")
        after = tree()
        changed = {p for p in after if before.get(p) != after[p]}
        self.assertTrue(changed)
        self.assertTrue(all(self.dir in (p, *p.parents) for p in changed), changed)

    def test_an_empty_dir_is_a_usage_error(self):  # AC 1
        rc, out, err = self.cost("--records", "--cache", "")
        self.assertEqual((rc, out), (2, ""))
        self.assertIn("--cache", err)

    def test_a_new_folder_and_its_entries_are_the_users_only(self):  # AC 9
        folder = self.tmp / "a" / "b"
        self.cost("--records", cache=folder)
        self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)
        for f in self.entries(folder):
            self.assertEqual(stat.S_IMODE(f.stat().st_mode), 0o600, f)

    def test_a_corrupt_or_truncated_entry_is_read_as_if_there_were_none(self):  # AC 6
        self.cost("--records", cache=self.dir)
        broken = {
            "truncated": lambda b: b[: len(b) // 2],
            "a digit changed": changed_digit,
            "not json": lambda b: b"\x00\xffnot json",
            "empty": lambda b: b"",
            "a valid sum, a wrong shape": forged,
            "valid but foreign": lambda b: (
                json.dumps({"log": "x", "sum": hashlib.sha256(b"{}").hexdigest()}).encode() + b"\n{}"),
        }
        for how, change in broken.items():
            for f in self.entries():
                f.write_bytes(change(f.read_bytes()))
            self.assertSameAsFresh("--records")
            self.assertSameAsFresh("--json", "--host", "codex")
            reads = []
            self.cost("--records", cache=self.dir, reads=reads)
            self.assertEqual(reads, [], how)  # each broken entry was written again

    def test_a_folder_that_cannot_be_written_gives_one_line_and_the_same_answer(self):  # AC 6
        blocker = self.tmp / "file"
        blocker.write_text("not a folder")
        places = [blocker, blocker / "below"]
        if os.geteuid() != 0:  # root writes anywhere
            locked = self.tmp / "locked"
            locked.mkdir(mode=0o500)
            self.addCleanup(locked.chmod, 0o700)
            places.append(locked)
        for place in places:
            rc, out, err = self.assertSameAsFresh("--records", cache=place)
            self.assertEqual(len(err.splitlines()), 1, (place, err))
            self.assertIn("--cache", err)
        self.assertEqual(blocker.read_text(), "not a folder")

    def test_two_runs_at_once_on_one_folder(self):  # AC 7
        want = self.cost("--records")[1]
        env = {**os.environ, **self.homes, "HOME": str(self.tmp)}
        cmd = [sys.executable, str(COST), "--records", "--cache", str(self.dir)]
        for _ in range(2):
            runs = [subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                    for _ in range(3)]
            for r in runs:
                out, err = r.communicate(timeout=120)
                self.assertEqual((r.returncode, out, err), (0, want, ""))
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), [p.name for p in self.entries()])
        reads = []
        self.assertEqual(self.cost("--records", cache=self.dir, reads=reads)[1], want)
        self.assertEqual(reads, [])

    def test_entries_are_plain_data_without_request_text_commands_or_descriptions(self):  # AC 9
        c = logs.ClaudeLog(self.home / "claude", "c-secret")
        c.ask("please fix SITES-77 SECRET-ASK-WORDS")
        (tool,) = c.call(10, ("Agent", {"description": "SECRET-AGENT-DESC", "prompt": "SECRET-AGENT-PROMPT"}))
        c.spawn("a1", "Explore", "SECRET-AGENT-DESC", tool)
        c.call(5, logs.bash("echo SECRET-COMMAND"), agent="a1")
        c.total(claude_sonnet_5_5=(1.0, 15))
        p = logs.Log(self.home / "copilot", "p-secret")
        p.ask("SECRET-ASK-WORDS")
        p.spawn("x1", "rubber-duck", "SECRET-AGENT-DESC")
        p.call(2, logs.bash("echo SECRET-COMMAND"), agent="x1")
        p.end()
        x = logs.CodexLog(self.home / "codex", "x-secret")
        x.ask("SECRET-ASK-WORDS")
        x.run("echo SECRET-COMMAND")
        x.count(10, 10)
        self.assertSameAsFresh("--records")
        files = sorted(self.dir.iterdir())
        self.assertEqual(files, self.entries())
        for f in files:
            head, body = f.read_bytes().split(b"\n", 1)
            json.loads(head)
            json.loads(body)
            self.assertNotIn(b"SECRET", head + body, f)
        self.assertNotIn("pickle", COST.read_text())

    def test_the_readme_describes_the_option(self):  # AC 10
        readme = (V3 / "README.md").read_text()
        section = readme[readme.index("### A cache between runs"):]
        for words in ("--cache DIR", "read again", "readable by you only", "request text"):
            self.assertIn(words, section)
        self.assertIn("--cache", self.module().__doc__)


class Prune(CacheBase):
    def setUp(self):
        super().setUp()
        for sid in ("s1", "s2"):
            s = logs.Log(self.home, sid)
            s.call(2, logs.EDIT)
            s.end()
        c = logs.ClaudeLog(self.home, "c1")
        c.call(10)
        c.total(claude_sonnet_5_5=(1.0, 10))
        x = logs.CodexLog(self.home, "x1")
        x.count(10, 10)
        self.assertSameAsFresh("--records")

    def test_the_entry_of_a_log_that_is_gone_is_deleted_and_nothing_else(self):  # AC 8
        (self.dir / "notes.txt").write_text("mine")
        (self.dir / "sub").mkdir()
        (self.dir / ("a" * 64 + ".txt")).write_text("mine too")
        old, new = self.dir / ("b" * 64 + ".x1.tmp"), self.dir / ("c" * 64 + ".x2.tmp")
        for f in (old, new):
            f.write_text("{")
        older(old, 3 * 86400)  # a run that was killed long ago
        self.assertEqual(len(self.entries()), 4)
        shutil.rmtree(self.home / "session-state" / "s2")
        self.assertSameAsFresh("--records")
        self.assertEqual(len(self.entries()), 3)
        self.assertFalse(old.exists())
        for f in ("notes.txt", "sub", "a" * 64 + ".txt", new.name):
            self.assertTrue((self.dir / f).exists(), f)

    def test_a_run_limited_by_host_or_since_keeps_the_other_entries(self):  # AC 8
        kept = self.entries()
        for pick in (["--host", "claude"], ["--host", "codex"], ["--since", "2027-01-01"]):
            self.assertSameAsFresh("--records", *pick)
            self.assertEqual(self.entries(), kept, pick)
        reads = []
        self.cost("--records", cache=self.dir, reads=reads)
        self.assertEqual(reads, [])


class DependsOnOthers(CacheBase):
    """AC 4, 5: one log's result depends on others. Each case also shows that a cache keyed only by the
    log's own size and time gets it wrong."""

    def case(self, change, *args):
        args = args or ("--records",)
        before = self.cost(*args)
        real, naive = (Path(tempfile.mkdtemp(dir=self.tmp)) for _ in "rn")
        for folder in (real, naive):
            got = self.cost(*args, cache=folder, naive=folder is naive)
            self.assertEqual(got[:2], before[:2])
        change()
        want = self.cost(*args)
        self.assertNotEqual(want[1], before[1], "the change shows in the output")
        self.assertEqual(self.cost(*args, cache=real)[:2], want[:2])
        self.assertNotEqual(self.cost(*args, cache=naive, naive=True)[1], want[1],
                            "a cache keyed by size and time alone would be wrong here")
        reads = []
        self.assertEqual(self.cost(*args, cache=real, reads=reads)[:2], want[:2])
        self.assertEqual(reads, [])

    # Claude Code: a call first logged in one transcript is skipped where it is copied.

    def claude(self, sid, copied, age, total):
        log = logs.ClaudeLog(self.home, sid)
        if copied:
            log.call(10, mid="same")
        log.call(30)
        log.total(claude_sonnet_5_5=(total, 40 if copied else 30))
        older(log.path, age)
        return log

    def test_claude_the_log_with_the_first_copy_changes(self):
        first = self.claude("c1", True, 300, 1.0)
        self.claude("c2", True, 100, 2.0)

        def change():
            first.path.unlink()
            self.claude("c1", False, 300, 1.0)

        self.case(change)

    def test_claude_the_log_with_the_first_copy_is_deleted(self):
        first = self.claude("c1", True, 300, 1.0)
        self.claude("c2", True, 100, 2.0)
        self.case(first.path.unlink)

    def test_claude_a_log_with_an_earlier_copy_appears(self):
        self.claude("c2", True, 100, 2.0)
        self.case(lambda: self.claude("c1", True, 300, 1.0))

    def test_claude_a_subagent_file_or_its_meta_changes(self):
        c = logs.ClaudeLog(self.home, "c1")
        (tool,) = c.call(10, ("Agent", {"description": "look"}))
        c.total(claude_sonnet_5_5=(1.0, 30))
        older(c.path, 100)

        def appears():
            c.spawn("a1", "Explore", "look", tool)
            c.call(20, agent="a1")

        self.case(appears, "--by", "agent", "--json")
        meta = c.path.with_suffix("") / "subagents" / "agent-a1.meta.json"
        self.case(lambda: meta.write_text(meta.read_text().replace("Explore", "jig:reviewer")), "--by", "agent,task")

    def test_claude_a_git_remote_changes(self):
        self.scratch = re.compile("(?!)")  # this repository lives in a temporary folder
        repo = self.tmp / "shop"
        (repo / ".git").mkdir(parents=True)
        config = repo / ".git" / "config"
        config.write_text('[remote "origin"]\n\turl = git@github.com:acme/shop.git\n')
        c = logs.ClaudeLog(self.home, "c1", cwd=str(repo / ".claude" / "worktrees" / "w1"))
        c.call(10)
        c.total(claude_sonnet_5_5=(1.0, 10))
        self.case(lambda: config.write_text('[remote "origin"]\n\turl = git@github.com:acme/store.git\n'))

    # Codex: an older fork opens with a copy of its parent's history, which counts only in the parent.

    def codex(self, sid, *, fork=False, short=False):
        log = logs.CodexLog(self.home, sid, forked_from="p1" if fork else None, minute=5 if fork else 0)
        log.ask("build SITES-41")
        log.run("ls", call_id="c1")
        log.count(100, 100)
        if not short:
            log.run("pwd", call_id="c2")
            log.count(250, 150)
        if fork:
            log.count(270, 20)
        older(log.path, 300 if fork else 100)  # the fork's file looks older
        return log

    def test_codex_the_parent_changes(self):
        parent = self.codex("p1")
        self.codex("f1", fork=True)

        def change():
            parent.path.unlink()
            self.codex("p1", short=True)

        self.case(change)

    def test_codex_the_parent_is_deleted(self):
        parent = self.codex("p1")
        self.codex("f1", fork=True)
        self.case(parent.path.unlink)

    def test_codex_the_parent_appears(self):
        self.codex("f1", fork=True)
        self.case(lambda: self.codex("p1"))

    def test_codex_a_fork_that_needs_the_parents_history_appears(self):
        self.codex("p1")
        self.case(lambda: self.codex("f1", fork=True))

    # Copilot: a call copied into a later session keeps its usage id, and counts once.

    def copilot(self, sid, copied, age, name=None):
        log = logs.Log(self.home, sid)
        if copied:
            log.call(5, usage_id="same")
        log.call(1)
        log.end()
        if name:
            log.name(name)
        older(log.path, age)
        return log

    def test_copilot_the_log_with_the_first_copy_changes(self):
        first = self.copilot("s1", True, 300)
        self.copilot("s2", True, 100)

        def change():
            shutil.rmtree(first.path.parent)
            self.copilot("s1", False, 300)

        self.case(change)

    def test_copilot_the_log_with_the_first_copy_is_deleted(self):
        first = self.copilot("s1", True, 300)
        self.copilot("s2", True, 100)
        self.case(lambda: shutil.rmtree(first.path.parent))

    def test_copilot_a_log_with_an_earlier_copy_appears(self):
        self.copilot("s2", True, 100)
        self.case(lambda: self.copilot("s1", True, 300))

    def test_copilot_its_workspace_name_changes(self):
        log = self.copilot("s1", False, 100, name="first name")
        self.case(lambda: log.name("second name"), "--by", "session")

    def test_a_log_that_grows_while_it_is_read_is_read_again(self):  # AC 4: taken before the read
        log = self.copilot("s1", False, 100)
        mod = self.module()

        def read(s, _orig=mod.Copilot.read):
            _orig(s)
            log.call(3)  # the host writes on

        with mock.patch.object(mod.Copilot, "read", read), mock.patch.object(self, "module", lambda code=COST: mod):
            self.cost("--records", cache=self.dir)
        reads = []
        self.assertEqual(self.cost("--records", cache=self.dir, reads=reads)[:2], self.cost("--records")[:2])
        self.assertEqual(reads, [log.path])

    # cost.py itself

    def test_a_new_cost_py_does_not_use_old_entries(self):
        self.copilot("s1", False, 100)
        old, new = self.tmp / "v1" / "cost.py", self.tmp / "v2" / "cost.py"
        for f in (old, new):
            f.parent.mkdir()
        old.write_text(COST.read_text())
        text = COST.read_text()
        changed = text.replace("or 0) / 1e9\n", "or 0) / 2e9\n", 1)
        self.assertNotEqual(changed, text)
        new.write_text(changed)
        before = self.cost("--records", code=old, cache=self.dir)
        want = self.cost("--records", code=new)
        self.assertNotEqual(want[1], before[1])
        self.assertEqual(self.cost("--records", code=new, cache=self.dir)[:2], want[:2])


if __name__ == "__main__":
    unittest.main()
