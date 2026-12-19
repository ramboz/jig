"""Spec 142-01: release-only and docs-only changes need no trailer."""
import json
import os

from support import UNATTENDED, Repo

AWS_FREE = "AKI" + "A" + "QWERTYUIOP5678ABCD"  # assembled so this file holds no secret literal

PLUGIN = {"name": "hopper", "version": "0.0.9", "description": "d"}
PYPROJECT = '[project]\nname = "hopper"\nversion = "0.0.9"\ndependencies = ["requests>=2"]\n\n[tool.x]\nversion = "9"\n'
CARGO = '[package]\nname = "h"\nversion = "0.0.9"\n\n[dependencies.serde]\nversion = "1.0"\n'
POETRY = '[tool.poetry]\nname = "h"\nversion = "0.0.9"\n'
PACKAGE = {"name": "h", "version": "0.0.9", "dependencies": {"left-pad": "1.0.0"}}
MANIFEST = {".": "0.0.9"}


def dump(obj):
    return json.dumps(obj, indent=2) + "\n"


class Routine(Repo):
    hook_env = UNATTENDED

    def setUp(self):
        super().setUp()
        self.g("config", "jig.enforce", "true")
        self.g("checkout", "-q", "main")
        self.files({".claude-plugin/plugin.json": dump(PLUGIN), ".codex-plugin/plugin.json": dump(PLUGIN),
                    ".plugin/plugin.json": dump(PLUGIN), "pyproject.toml": PYPROJECT, "Cargo.toml": CARGO,
                    "sub/pyproject.toml": POETRY, "package.json": dump(PACKAGE),
                    ".github/.release-please-manifest.json": dump(MANIFEST), "CHANGELOG.md": "# Changelog\n"})
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")
        self.jig("base", self.sha())

    def files(self, files, msg="chore: files"):
        for rel, text in files.items():
            self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def bump(self, text, old="0.0.9", new="0.1.0"):
        return text.replace(f'"{old}"', f'"{new}"', 1)

    def check(self):
        return [self.jig("check", mode) for mode in ("--turn", "--pr")]

    def passes(self):
        for r in self.check():
            self.assertEqual(r.returncode, 0, r.stderr)

    def blocked(self, code="NO_SUBJECT"):
        for r in self.check():
            self.assertBlocked(r, code)

    def test_a_release_please_pr_passes(self):  # AC 1: hopper PR #1's shape
        self.files({".claude-plugin/plugin.json": dump({**PLUGIN, "version": "0.1.0"}),
                    "pyproject.toml": self.bump(PYPROJECT),
                    ".github/.release-please-manifest.json": dump({".": "0.1.0"}),
                    "CHANGELOG.md": "# Changelog\n\n## 0.1.0\n\n- first\n"}, "chore(main): release 0.1.0")
        self.passes()

    def test_a_release_from_a_subfolder(self):  # AC 1: the check runs where the session is
        from support import jig as run_jig
        self.files({"pyproject.toml": self.bump(PYPROJECT), ".claude-plugin/plugin.json": dump({**PLUGIN, "version": "0.1.0"})})
        for mode in ("--turn", "--pr"):
            r = run_jig(f"{self.dir}/.github", "check", mode)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_each_version_file_alone(self):  # AC 2
        cases = {".claude-plugin/plugin.json": dump({**PLUGIN, "version": "1.0.0-beta.1"}),
                 ".codex-plugin/plugin.json": dump({**PLUGIN, "version": "0.1.0"}),
                 ".plugin/plugin.json": dump({**PLUGIN, "version": "0.1.0"}),
                 "package.json": dump({**PACKAGE, "version": "0.1.0"}),
                 "pyproject.toml": self.bump(PYPROJECT), "sub/pyproject.toml": self.bump(POETRY),
                 "Cargo.toml": self.bump(CARGO)}
        for path, text in cases.items():
            with self.subTest(path=path):
                self.g("reset", "-q", "--hard", self.pinned())
                self.files({path: text})
                self.passes()

    def test_anything_else_still_needs_a_trailer(self):  # AC 3
        cases = [
            {"package.json": dump({**PACKAGE, "version": "0.1.0", "dependencies": {"left-pad": "9.9.9"}})},
            {"package.json": dump({**PACKAGE, "name": "other"})},
            {".claude-plugin/plugin.json": dump({**PLUGIN, "description": "1.0.0"})},  # version-shaped, not version
            {".claude-plugin/plugin.json": dump({**PLUGIN, "version": "not a version"})},
            {".claude-plugin/plugin.json": dump({**PLUGIN, "version": 2})},
            {"pyproject.toml": PYPROJECT.replace('"9"', '"10"')},  # a version line outside [project]
            {"Cargo.toml": CARGO.replace('"1.0"', '"1.1"')},  # a dependency's version
            {"pyproject.toml": self.bump(PYPROJECT).replace("requests>=2", "requests>=3")},
            {"new/package.json": dump(PACKAGE)},  # a version file added
            {".github/.release-please-manifest.json": dump({".": "0.1.0", "x": "1.0.0"})},
            {".github/.release-please-manifest.json": dump({".": "latest"})},
            {"package-lock.json": dump({"version": "0.1.0"})},
            {"plugin.json": dump({**PLUGIN, "version": "0.1.0"})},  # not a known plugin manifest path
            {"x.plugin/plugin.json": dump({**PLUGIN, "version": "0.1.0"})},
            {"pyproject.toml": PYPROJECT.replace('"0.0.9"', '"latest"')},  # the new line is no version
            {"pyproject.toml": PYPROJECT.replace("\n", "\r\n")},  # line endings only: not a bump
            {"pyproject.toml": self.bump(PYPROJECT), "mod.py": "x = 1\n"},  # beside product code
            {"tests/test_x.py": "def test(): pass\n"},
        ]
        for files in cases:
            with self.subTest(files=list(files)):
                self.g("reset", "-q", "--hard", self.pinned())
                self.files(files)
                self.blocked()
        self.g("reset", "-q", "--hard", self.pinned())
        self.g("rm", "-q", "Cargo.toml")
        self.g("commit", "-qm", "chore: drop cargo")
        self.blocked()  # a version file deleted

    def test_a_chore_label_does_not_exempt_product_code(self):  # AC 3
        self.files({"mod.py": "x = 2\n"}, "chore: tidy")
        self.blocked()

    def test_a_changelog_of_any_kind_passes(self):  # AC 1
        self.files({"CHANGELOG": "0.1.0\n", "pkg/CHANGELOG.txt": "0.1.0\n", "CHANGELOG.rst": "x\n"})
        self.passes()

    def test_only_changelog_documents_count(self):  # AC 3: review of 142-01
        for files in ({"CHANGELOG.py": "import os\n"}, {".github/workflows/CHANGELOG.yml": "on: push\n"},
                      {"CHANGELOG-tool.sh": "rm x\n"}, {"CHANGELOG/run.py": "x = 1\n"}):
            with self.subTest(files=list(files)):
                self.g("reset", "-q", "--hard", self.pinned())
                self.files(files)
                self.blocked()

    def test_a_changelog_submodule_is_not_a_changelog(self):  # AC 3
        self.g("update-index", "--add", "--cacheinfo", f"160000,{self.sha()},CHANGELOG")
        self.g("commit", "-qm", "chore: add submodule")
        self.assertBlocked(self.jig("check", "--pr"), "NO_SUBJECT")
        self.assertEqual(self.jig("check", "--turn").returncode, 1)  # no checkout of it: UNCOMMITTED first

    def test_a_binary_file_still_needs_a_trailer(self):  # AC 3: it must block, not crash
        self.write("logo.png", "")
        open(self.dir + "/logo.png", "wb").write(bytes(range(256)) * 4)
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: logo")
        self.blocked()
        out = json.loads(self.jig("hook", "stop", stdin=json.dumps({"cwd": self.dir})).stdout)
        self.assertIn("NO_SUBJECT", out["reason"])

    def test_product_code_renamed_to_a_changelog_still_needs_a_trailer(self):  # AC 3
        self.g("rm", "-q", "CHANGELOG.md")
        self.g("commit", "-qm", "docs: drop changelog")
        self.jig("base", self.sha())
        self.g("mv", "mod.py", "CHANGELOG.md")
        self.g("commit", "-qm", "docs: changelog")
        self.blocked()

    def test_an_unreadable_version_file_fails_closed(self):  # AC 3, 6: second review of 142-01
        with open(self.dir + "/pyproject.toml", "wb") as fh:
            fh.write(self.bump(PYPROJECT).encode() + b"# \xff\n")
        self.write("mod.py", "x = 4\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: release")
        self.blocked()
        out = json.loads(self.jig("hook", "stop", stdin=json.dumps({"cwd": self.dir})).stdout)
        self.assertIn("NO_SUBJECT", out["reason"])
        self.g("reset", "-q", "--hard", self.pinned())
        self.files({"package.json": json.dumps({**PACKAGE, "version": "0.1.0", "x": [[[0]]] * 1}).replace(
            "[[[0]]]", "[" * 5000 + "]" * 5000)})
        self.blocked()

    def test_key_order_counts(self):  # AC 3: exports order decides what loads
        exports = {"node": "./safe.js", "default": "./other.js"}
        self.files({"package.json": dump({**PACKAGE, "exports": exports})})
        self.jig("base", self.sha())
        self.files({"package.json": dump({**PACKAGE, "version": "0.1.0", "exports": dict(reversed(exports.items()))})})
        self.blocked()

    def test_symlinks_and_vendored_manifests_need_a_trailer(self):  # AC 3
        for setup in (lambda: os.symlink("mod.py", self.dir + "/CHANGELOG"),
                      lambda: self.files({"node_modules/x/package.json": dump(PACKAGE)}, "chore: vendor")):
            with self.subTest():
                self.g("reset", "-q", "--hard", self.pinned())
                setup()
                if os.path.islink(self.dir + "/CHANGELOG"):
                    self.g("add", "-A")
                    self.g("commit", "-qm", "chore: link")
                else:
                    self.jig("base", self.sha())
                    self.files({"node_modules/x/package.json": dump({**PACKAGE, "version": "0.1.0"})})
                self.blocked()

    def test_toml_lines_split_only_on_newlines(self):  # AC 3: U+2028 is not a TOML line break
        base = PYPROJECT + '\n[tool.poe.tasks]\nrun = """\n# guard\nrm -rf build\n"""\n'
        self.files({"pyproject.toml": base})
        self.jig("base", self.sha())
        self.files({"pyproject.toml": self.bump(base).replace("# guard\nrm", "# guard\u2028rm")})
        self.blocked()

    def test_docs_and_adr_only_pass(self):  # AC 4
        self.files({"docs/decisions/adr-0001-x.md": "# ADR\n", "README.md": "# r\n", "docs/notes.txt": "n\n"})
        self.passes()

    def test_a_done_flip_and_a_secret_still_block(self):  # AC 5
        self.files({"docs/specs/001-x/spec.md": "---\nstatus: ready\n---\n",
                    "docs/specs/001-x/slice-01-a.md": "---\nstatus: ready\n---\n\n**Acceptance Criteria:**\n\n1. a\n"})
        self.jig("base", self.sha())
        self.files({"docs/specs/001-x/slice-01-a.md": "---\nstatus: done\n---\n\n**Acceptance Criteria:**\n\n1. a\n",
                    "pyproject.toml": self.bump(PYPROJECT)})
        self.blocked()
        self.g("reset", "-q", "--hard", self.pinned())
        self.files({"CHANGELOG.md": f"# Changelog\n\nkey {AWS_FREE}\n"})
        self.blocked("SECRET_COMMITTED")

    def test_the_stop_hook_follows(self):  # AC 6
        self.files({"pyproject.toml": self.bump(PYPROJECT)})
        self.assertEqual(self.jig("hook", "stop", stdin=json.dumps({"cwd": self.dir})).stdout, "")
        self.files({"mod.py": "x = 3\n"}, "chore: sneak")
        out = json.loads(self.jig("hook", "stop", stdin=json.dumps({"cwd": self.dir})).stdout)
        self.assertIn("NO_SUBJECT", out["reason"])
