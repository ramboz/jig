"""Spec 143-01: `.md` under a plugin root is product, not docs."""
import json

from support import UNATTENDED, Repo

MANIFEST = json.dumps({"name": "p", "version": "0.1.0"}) + "\n"


class PluginMarkdown(Repo):
    hook_env = UNATTENDED

    def setUp(self):
        super().setUp()
        self.g("config", "jig.enforce", "true")
        self.g("checkout", "-q", "main")
        self.files({".claude-plugin/plugin.json": MANIFEST, "skills/x/SKILL.md": "# x\n", "agents/r.md": "# r\n",
                    "hosts/codex/.codex-plugin/plugin.json": MANIFEST, "hosts/codex/skills/y/SKILL.md": "# y\n",
                    "notes/notes.md": "n\n"}, "chore: plugin")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")
        self.jig("base", self.sha())

    def files(self, files, msg="docs: edit"):
        for rel, text in files.items():
            self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def modes(self):
        return [self.jig("check", m) for m in ("--turn", "--pr")]

    def blocked(self, code="NO_SUBJECT"):
        for r in self.modes():
            self.assertBlocked(r, code)

    def passes(self):
        for r in self.modes():
            self.assertEqual(r.returncode, 0, r.stderr)

    def each(self, files, check):
        for rel, text in files.items():
            with self.subTest(path=rel):
                self.g("reset", "-q", "--hard", self.pinned())
                self.files({rel: text})
                check()

    def test_skill_agent_command_and_context_files_are_product(self):  # AC 1, 2
        self.each({"skills/x/SKILL.md": "# x, rewritten\n", "agents/r.md": "# r2\n", "commands/c.md": "# c\n",
                   "index.md": "# context\n", "skills/x/README-advanced.md": "# loaded by the skill\n",
                   "CHANGELOG-notes.md": "# n\n"}, self.blocked)
        stop = json.loads(self.jig("hook", "stop", stdin=json.dumps({"cwd": self.dir})).stdout)
        self.assertIn("NO_SUBJECT", stop["reason"])

    def test_the_stop_hook_sees_an_uncommitted_skill_edit(self):  # AC 2: review of the branch
        def stop():
            r = self.jig("hook", "stop", stdin=json.dumps({"cwd": self.dir, "session_id": "s"}))
            return json.loads(r.stdout) if r.stdout else {}
        self.assertEqual(stop(), {})  # a quiet turn: nothing changed
        self.write("skills/x/SKILL.md", "# x, edited but not committed\n")
        out = stop()
        self.assertEqual(out.get("decision"), "block", out)
        self.assertIn("UNCOMMITTED", out["reason"])

    def test_from_a_subfolder_too(self):  # AC 2: the session's folder is not the repo root
        from support import jig as run_jig
        self.files({"skills/x/SKILL.md": "# x, rewritten\n"})
        for sub in ("skills", "hosts/codex"):
            with self.subTest(sub=sub):
                for mode in ("--turn", "--pr"):
                    self.assertBlocked(run_jig(f"{self.dir}/{sub}", "check", mode), "NO_SUBJECT")
        self.g("reset", "-q", "--hard", self.pinned())
        self.files({"hosts/codex/skills/y/SKILL.md": "# y2\n"})
        self.assertBlocked(run_jig(f"{self.dir}/hosts", "check", "--turn"), "NO_SUBJECT")

    def test_docs_under_a_plugin_root_stay_docs(self):  # AC 3
        self.each({"README.md": "# r\n", "skills/x/README.md": "r\n", "CHANGELOG.md": "# c\n", "CHANGELOG": "c\n",
                   "LICENSE.md": "MIT\n", "docs/guide.md": "# g\n", "hosts/codex/docs/g.md": "# g\n"}, self.passes)

    def test_a_nested_root_covers_its_own_folder_only(self):  # AC 8
        self.each({"hosts/codex/skills/y/SKILL.md": "# y2\n"}, self.blocked)

    def test_deleting_the_manifest_does_not_make_skills_docs(self):  # AC 4
        self.g("rm", "-q", ".claude-plugin/plugin.json")
        self.files({"skills/x/SKILL.md": "# x, rewritten\n"})
        self.blocked()

    def test_a_manifest_added_on_the_branch_counts(self):  # AC 1: roots are read at HEAD too
        self.g("checkout", "-q", "main")
        self.g("rm", "-rq", ".claude-plugin")  # the repo root is no plugin, so nothing at the base covers new/
        self.g("commit", "-qm", "chore: root is not a plugin")
        self.g("checkout", "-q", "fix")
        self.g("reset", "-q", "--hard", "main")
        self.jig("base", self.sha())
        self.files({"new/.plugin/plugin.json": MANIFEST, "new/skills/z/SKILL.md": "# z\n", "docs/specs/001-a/spec.md": "x\n",
                    "docs/specs/001-a/slice-01-a.md": "---\nstatus: ready\n---\n\n**Acceptance Criteria:**\n\n1. a\n"},
                   "feat: new plugin\n\nJig-Spec: 001-01")
        self.g("commit", "-q", "--amend", "-m", f"feat: new plugin\n\nJig-Spec: 001-01\nJig-Review: pass tree:{self.tree()} r covers:001-01")
        self.passes()
        self.files({"new/skills/z/SKILL.md": "# z, after review\n"}, "docs: tweak\n\nJig-Spec: 001-01")
        for r in self.modes():  # base has no manifest there: only HEAD's makes the skill product
            self.assertBlocked(r, "REVIEW_STALE")

    def test_only_markdown_changes_rule(self):  # review of 143-01: other files keep today's rule
        self.each({"hosts/codex/docs/run.py": "x = 1\n", "README.txt": "r\n", "LICENSE.rst": "r\n"}, self.blocked)
        self.g("reset", "-q", "--hard", self.pinned())
        import os
        os.symlink("mod.py", self.dir + "/CHANGELOG.txt")
        self.files({}, "chore: link")
        self.blocked()

    def test_md_outside_every_root_keeps_todays_rule(self):  # AC 8: only a nested root, and a look-alike folder
        self.g("checkout", "-q", "main")
        self.g("rm", "-rq", ".claude-plugin")
        self.files({"plug/.plugin/plugin.json": MANIFEST}, "chore: roots")
        self.g("checkout", "-q", "fix")
        self.g("reset", "-q", "--hard", "main")
        self.jig("base", self.sha())
        self.each({"notes/notes.md": "m\n", "plugin/x.md": "x\n", "skills/x/SKILL.md": "# not in a plugin\n"}, self.passes)
        self.each({"plug/skills/s/SKILL.md": "# s\n", "hosts/codex/skills/y/SKILL.md": "# y2\n"}, self.blocked)

    def test_a_manifest_removed_after_review_still_makes_skill_edits_stale(self):  # AC 4: roots read at the base
        self.write("docs/specs/001-a/spec.md", "x\n")
        self.write("docs/specs/001-a/slice-01-a.md", "---\nstatus: ready\n---\n\n**Acceptance Criteria:**\n\n1. a\n")
        self.g("rm", "-q", ".claude-plugin/plugin.json")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: drop manifest\n\nJig-Spec: 001-01")
        self.g("commit", "-q", "--amend", "-m", f"chore: drop manifest\n\nJig-Spec: 001-01\nJig-Review: pass tree:{self.tree()} r covers:001-01")
        self.passes()
        self.files({"skills/x/SKILL.md": "# x, after review\n"}, "docs: tweak\n\nJig-Spec: 001-01")
        for r in self.modes():
            self.assertBlocked(r, "REVIEW_STALE")

    def test_bare_readme_and_license_stay_code(self):  # AC 3
        self.each({"LICENSE": "MIT\n", "skills/x/README": "r\n"}, self.blocked)

    def test_no_manifest_keeps_todays_rule(self):  # AC 5
        self.g("checkout", "-q", "main")
        self.g("rm", "-rq", ".claude-plugin", "hosts")
        self.g("commit", "-qm", "chore: not a plugin")
        self.g("checkout", "-q", "fix")
        self.g("reset", "-q", "--hard", "main")
        self.jig("base", self.sha())
        self.files({"skills/x/SKILL.md": "# x, rewritten\n", "notes/notes.md": "m\n"})
        self.passes()

    def test_a_skill_edit_after_review_makes_it_stale(self):  # AC 6
        self.write("feat.py", "x = 1\n")
        self.files({"skills/x/SKILL.md": "# x, v2\n"}, "feat: x\n\nJig-Spec: 001-01")
        self.write("docs/specs/001-a/spec.md", "---\nstatus: ready\n---\n")
        self.write("docs/specs/001-a/slice-01-a.md", "---\nstatus: ready\n---\n\n**Acceptance Criteria:**\n\n1. a\n")
        self.g("add", "-A")
        self.g("commit", "-qm", f"docs: spec\n\nJig-Spec: 001-01\nJig-Review: pass tree:{self.tree_after()} r covers:001-01")
        self.passes()
        self.files({"skills/x/SKILL.md": "# x, v3 after review\n"}, "docs: tweak skill\n\nJig-Spec: 001-01")
        for r in self.modes():
            self.assertBlocked(r, "REVIEW_STALE")

    def tree_after(self):
        return self.g("write-tree")

    def test_a_manifest_version_bump_is_still_routine(self):  # spec 142 holds
        self.files({".claude-plugin/plugin.json": json.dumps({"name": "p", "version": "0.2.0"}) + "\n"}, "chore: release")
        self.passes()
