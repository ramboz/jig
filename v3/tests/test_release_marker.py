"""Bug B-release-please-marker: a line release-please marks for its generic updater is a version bump too."""
from support import UNATTENDED, Repo

INIT = '"""gauge."""\n__version__ = "0.0.0"  # x-release-please-version\nDEBUG = False\n'
BLOCK = ('VERSION = 1\n# x-release-please-start-version\nIMAGE = "app:0.0.0"\nDOCS = "v0.0.0/guide"\n'
         '# x-release-please-end\nTIMEOUT = "1.5"\n')


class Marked(Repo):
    hook_env = UNATTENDED

    def setUp(self):
        super().setUp()
        self.g("config", "jig.enforce", "true")
        self.g("checkout", "-q", "main")
        self.files({"gauge/__init__.py": INIT, "hosts/claude/gauge/__init__.py": INIT, "deploy.py": BLOCK,
                    "plain.py": '__version__ = "0.0.0"\n', "CHANGELOG.md": "# Changelog\n"})
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")
        self.jig("base", self.sha())

    def files(self, files, msg="chore: files"):
        for rel, text in files.items():
            self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def check(self):
        return [self.jig("check", mode) for mode in ("--turn", "--pr")]

    def passes(self):
        for r in self.check():
            self.assertEqual(r.returncode, 0, r.stderr)

    def blocked(self):
        for r in self.check():
            self.assertBlocked(r, "NO_SUBJECT")

    def bump(self, text, old="0.0.0", new="1.0.0-beta.1"):
        return text.replace(old, new)

    def test_a_marked_line_bump_passes(self):  # gauge PR #4's shape
        self.files({"gauge/__init__.py": self.bump(INIT), "hosts/claude/gauge/__init__.py": self.bump(INIT),
                    "CHANGELOG.md": "# Changelog\n\n## 1.0.0-beta.1\n"}, "chore(main): release 1.0.0-beta.1")
        self.passes()
        from support import jig as run_jig
        for mode in ("--turn", "--pr"):  # from a subfolder: the marker search covers the whole repo
            r = run_jig(f"{self.dir}/hosts", "check", mode)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_block_bump_passes(self):
        self.files({"deploy.py": self.bump(BLOCK)})
        self.passes()

    def test_a_hyphenated_prerelease_passes(self):  # semver allows `rc-1`
        self.files({"gauge/__init__.py": self.bump(INIT, new="1.0.0-rc-1+build-7")})
        self.passes()

    def test_the_ends_of_a_marked_file_count(self):  # `git()` strips them; a bump must not hide an edit there
        for text in (" " + self.bump(INIT), self.bump(INIT) + "\n\n", "\n" + self.bump(INIT)):
            with self.subTest(text=text[:3]):
                self.g("reset", "-q", "--hard", self.pinned())
                self.files({"gauge/__init__.py": text})
                self.blocked()

    def test_odd_names_and_a_large_change(self):  # the marker search takes names literally, and any number of them
        self.files({"g[a]uge/__init__.py": INIT, "docs/gone.md": "x\n"})
        self.jig("base", self.sha())
        self.g("rm", "-q", "docs/gone.md")
        self.files({"g[a]uge/__init__.py": self.bump(INIT), "gauge/__init__.py": self.bump(INIT)})
        self.passes()
        self.files({f"docs/n{i}.md": "x\n" for i in range(501)} | {"deploy.py": BLOCK.replace("0.0.0", "2.0.0")})
        self.passes()

    def test_crlf_marked_line_passes(self):
        self.files({"gauge/__init__.py": INIT.replace("\n", "\r\n")}, "chore: crlf")
        self.jig("base", self.sha())
        self.files({"gauge/__init__.py": self.bump(INIT).replace("\n", "\r\n")})
        self.passes()

    def test_anything_else_still_needs_a_trailer(self):
        cases = [
            {"gauge/__init__.py": self.bump(INIT).replace("False", "True")},  # a bump plus another edit
            {"gauge/__init__.py": self.bump(INIT), "mod.py": "x = 1\n"},  # beside product code
            {"plain.py": '__version__ = "1.0.0"\n'},  # no marker
            {"plain.py": '__version__ = "1.0.0"  # x-release-please-version\n'},  # marker added with the bump
            {"gauge/__init__.py": INIT.replace('"0.0.0"', 'os.system("x")')},  # not a version
            {"gauge/__init__.py": INIT.replace('__version__ = "0.0.0"', '__version__ = "0.0.0"; run()')},
            {"gauge/__init__.py": INIT.replace("x-release-please-version", "x")},  # marker dropped
            {"gauge/__init__.py": self.bump(INIT) + "x = 1  # x-release-please-version\n"},  # a marked line added
            {"gauge/__init__.py": self.bump(INIT).replace("  # x", "# x")},  # spacing beside the version
            {"deploy.py": self.bump(BLOCK).replace('"1.5"', '"2.5"')},  # outside the block
            {"deploy.py": self.bump(BLOCK).replace("# x-release-please-end\n", "")},  # block end moved
            {"deploy.py": BLOCK.replace("# x-release-please-start-version\n", "")
             .replace('VERSION = 1\n', 'VERSION = 1\n# x-release-please-start-version\n')
             .replace('"1.5"', '"2.5"')},  # a block that now covers more
            {"new/__init__.py": self.bump(INIT)},  # a new file with a marker
            {"gauge/__init__.py": INIT.replace('"0.0.0"', '0.0-os.sep')},  # not x.y.z
            {"gauge/__init__.py": INIT.replace('0.0.0"', '1.0.0-x-release-please-start-version"')},  # a marker in a version
            {"gauge/__init__.py": INIT.replace('0.0.0"', '1.0.0+x-release-please-end"')},
            {"deploy.py": BLOCK.replace('"1.5"', '"1.5.0"')},  # past the block's end
        ]
        for files in cases:
            with self.subTest(files=files):
                self.g("reset", "-q", "--hard", self.pinned())
                self.files(files)
                self.blocked()

    def test_a_block_closed_on_its_own_line_ends_there(self):
        text = '# x-release-please-start-version x-release-please-end\nPIN = "1.0.0"\n'
        self.files({"pin.py": text})
        self.jig("base", self.sha())
        self.files({"pin.py": text.replace('"1.0.0"', '"9.0.0"')})
        self.blocked()

    def test_a_marked_binary_file_needs_a_trailer(self):
        old = b"\0\x01v=0.0.0 # x-release-please-version\n"
        for data in (old, old.replace(b"0.0.0", b"1.0.0")):
            open(self.dir + "/blob.bin", "wb").write(data)
            self.g("add", "-A")
            self.g("commit", "-qm", "chore: blob")
            if data == old:
                self.jig("base", self.sha())
        self.blocked()
