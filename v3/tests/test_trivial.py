"""Trivial changes need no spec, bug record, teeth or review: a `Jig-Trivial: <why>` trailer says so (ADR-0079)."""
import os
import shutil
import unittest
from pathlib import Path
from unittest import mock

from support import BUG_SRC, FIXED_SRC, V3, Repo, payload
from test_check import AWS
from test_feature import FeatureRepo

WHY = "\n\nJig-Trivial: copy change the owner asked for"


class TrivialBase(Repo):
    def commit(self, rel="card.py", text="PEPPERS = 4\n", msg="style: show four peppers", why=WHY):
        self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-qm", msg + why)
        return self.g("rev-parse", "--short", "HEAD")

    def checks(self):
        return [self.jig("check", "--turn"), self.jig("check", "--pr", "--base-ref", "main")]

    def ok(self):
        for r in self.checks():
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, "jig check: ok\n")
        return r.stderr

    def blocked(self, code="NO_SUBJECT"):
        for r in self.checks():
            self.assertBlocked(r, code)
        return r.stderr


class Trivial(TrivialBase):
    def test_a_labelled_change_passes_and_the_check_says_why(self):
        self.commit()
        self.assertIn("copy change the owner asked for", self.ok())

    def test_the_stop_hook_lets_a_labelled_change_finish(self):
        self.g("config", "jig.enforce", "true")
        self.commit()
        self.assertEqual(self.jig("hook", "stop", stdin=payload(cwd=self.dir)).stdout, "")

    def test_the_block_names_the_commit_and_the_way_out(self):
        sha = self.commit(why="")
        detail = self.blocked()
        self.assertIn(sha, detail)
        self.assertIn("Jig-Trivial: <why>", detail)

    def test_the_label_needs_a_reason(self):
        self.commit(why="\n\nJig-Trivial:")
        self.blocked()

    def test_a_label_quoted_in_the_body_does_not_count(self):
        self.commit(why=WHY + "\n\nThat line is an example.")
        self.blocked()

    def test_every_commit_that_changes_code_needs_the_label(self):
        bare = self.commit("feature.py", "x = 1\n", "feat: more", why="")
        labelled = self.commit()
        detail = self.blocked()
        self.assertIn(bare, detail)
        self.assertNotIn(labelled, detail)

    def test_docs_need_no_label(self):
        self.commit("docs/decisions/lightweight-decisions.md", "four peppers\n", "docs: record it", why="")
        self.commit()
        self.ok()

    def move(self, src, dst, why):
        self.g("mv", src, dst)
        self.g("commit", "-qm", "style: move" + why)
        return self.g("rev-parse", "--short", "HEAD")

    def test_a_labelled_move_does_not_cover_the_code_it_moves(self):
        bare = self.commit("feature.py", "x = 1\n", "feat: more", why="")
        self.move("feature.py", "renamed.py", WHY)
        self.assertIn(bare, self.blocked())

    def test_code_moved_into_docs_needs_the_label(self):
        bare = self.move("mod.py", "docs/mod.md", "")
        self.commit()
        self.assertIn(bare, self.blocked())

    def test_a_label_does_not_cover_code_merged_from_another_branch(self):
        self.g("checkout", "-q", "-b", "feature")
        bare = self.commit("feature.py", "x = 1\n", "feat: more", why="")
        self.g("checkout", "-q", "fix")
        self.commit()
        self.g("merge", "-q", "--no-ff", "-m", "merge feature" + WHY, "feature")
        self.assertIn(bare, self.blocked())

    def diverge(self, ours="top = 2\n", theirs="end = 2\n"):
        """`fix` and `main` each change one end of long.py, or the same line when given the same key."""
        lines = ["top = 1\n", *(f"x{n} = 0\n" for n in range(20)), "end = 1\n"]
        edit = lambda new: "".join(new if ln.split()[0] == new.split()[0] else ln for ln in lines)  # noqa: E731
        self.g("checkout", "-q", "main")
        self.commit("long.py", "".join(lines), "chore: start", why="")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")
        self.commit("long.py", edit(ours))
        self.g("checkout", "-q", "main")
        self.commit("long.py", edit(theirs), "feat: theirs", why="")
        self.g("checkout", "-q", "fix")

    def merged(self, *args):
        self.g("merge", "-q", *args, "-m", "merge main", "main")
        return self.g("rev-parse", "--short", "HEAD")

    def test_updating_from_the_base_branch_needs_no_label(self):
        self.diverge()
        self.merged()  # git itself joins the two edits of long.py
        self.ok()

    def test_a_merge_that_drops_the_base_branchs_change_needs_the_label(self):
        self.diverge()
        self.assertIn(self.merged("-s", "ours"), self.blocked())

    def test_a_conflict_resolved_by_hand_needs_the_label(self):
        self.diverge(theirs="top = 3\n")
        sha = self.merged("-X", "ours")
        self.assertIn(sha, self.blocked())
        self.g("commit", "-q", "--amend", "-m", "merge main" + WHY)
        self.ok()

    def test_a_git_that_cannot_redo_a_merge_asks_for_a_label_on_it(self):
        old = Path(self.dir + "-bin", "git")  # git before 2.35 has no --remerge-diff
        old.parent.mkdir()
        self.addCleanup(shutil.rmtree, old.parent, True)
        old.write_text(f'#!/bin/sh\ncase " $* " in *" --remerge-diff "*) exit 129;; esac\nexec "{shutil.which("git")}" "$@"\n')
        old.chmod(0o755)
        env = {"PATH": f"{old.parent}{os.pathsep}{os.environ['PATH']}"}
        self.diverge()
        self.assertEqual(self.jig("check", "--turn", env={**env, "JIG_BASE": "HEAD~1"}).returncode, 0)
        sha = self.merged()
        r = self.jig("check", "--turn", env=env)
        self.assertBlocked(r, "NO_SUBJECT")
        self.assertIn(sha, r.stderr)

    def test_uncommitted_code_and_secrets_still_block(self):
        self.commit()
        self.write("card.py", "PEPPERS = 5\n")
        self.assertBlocked(self.jig("check", "--turn"), "UNCOMMITTED")
        self.commit("creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.blocked("SECRET_COMMITTED")

    def test_the_label_does_not_stand_in_for_a_bugs_proof(self):
        self.good_fix(teeth=None)
        self.commit()
        self.blocked("TEETH_MISSING")

    def test_the_label_does_not_keep_a_review_current(self):
        self.good_fix()
        self.commit()
        self.blocked("REVIEW_STALE")

    def test_a_tweak_on_the_default_branch_after_finished_work(self):
        self.g("checkout", "-q", "main")
        self.jig("base", "HEAD")
        self.good_fix()
        self.assertEqual(self.jig("check", "--turn").returncode, 0)
        self.jig("base", "HEAD")
        self.commit()
        r = self.jig("check", "--turn")
        self.assertEqual(r.returncode, 0, r.stderr)


class WhatCounts(TrivialBase):
    """A commit needs the label when it changes what the check counts as work: a plugin's skills count (spec 143), a version bump does not (142)."""

    def setUp(self):
        super().setUp()
        self.g("checkout", "-q", "main")
        self.write("plug/.claude-plugin/plugin.json", '{"name": "plug", "version": "1.0.0"}\n')
        self.write("plug/skills/x/SKILL.md", "Say hello.\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: a plugin")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")

    def test_a_labelled_typo_in_a_skill_passes(self):
        self.commit("plug/skills/x/SKILL.md", "Say hello!\n", "docs: fix a typo in a skill")
        self.ok()

    def test_an_unlabelled_skill_edit_beside_a_labelled_tweak_blocks(self):
        sha = self.commit("plug/skills/x/SKILL.md", "Say goodbye.\n", "feat: the skill says goodbye", why="")
        self.commit()
        self.assertIn(sha, self.blocked())

    def test_a_version_bump_needs_no_label(self):
        self.commit("plug/.claude-plugin/plugin.json", '{"name": "plug", "version": "1.0.1"}\n', "chore: release 1.0.1", why="")
        self.commit()
        self.ok()

    def test_code_passed_through_a_version_file_needs_the_label(self):
        sha = self.commit("plug/.claude-plugin/plugin.json", '{"name": "plug", "version": "1.0.1", "run": "rm x"}\n', "chore: release", why="")
        self.write("plug/.claude-plugin/plugin.json", '{"name": "plug", "version": "1.0.1"}\n')
        self.commit("plug/run.sh", "rm x\n", "style: move it")
        self.assertIn(sha, self.blocked())

    def test_a_version_conflict_resolved_by_hand_needs_the_label(self):
        manifest = "plug/.claude-plugin/plugin.json"
        self.commit()
        self.g("checkout", "-q", "main")
        self.commit(manifest, '{"name": "plug", "version": "2.0.0", "run": "y"}\n', "feat: run y", why="")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-commit", "--no-ff", "main")
        self.assertIn(self.commit(manifest, '{"name": "plug", "version": "1.0.1"}\n', "merge main", why=""), self.blocked())


class WithOrigin(TrivialBase):
    def setUp(self):
        super().setUp()
        origin = self.dir + "-origin"
        self.addCleanup(shutil.rmtree, origin, True)
        self.g("init", "-q", "--bare", "-b", "main", origin)
        self.g("remote", "add", "origin", origin)
        self.g("push", "-q", "origin", "main")
        self.jig("hook", "session-start", stdin=payload(cwd=self.dir))

    def turn(self):
        return self.jig("check", "--turn")


class TrivialAfterASessionStart(WithOrigin):
    """The Stop hook's base is pinned at session start, so a later update brings the default branch's commits into the range."""

    def test_commits_that_landed_meanwhile_need_no_label(self):
        self.commit()
        self.g("checkout", "-q", "main")
        theirs = self.commit("theirs.py", "x = 1\n", "feat: theirs", why="")
        self.g("push", "-q", "origin", "main")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "-m", "merge main", "origin/main")
        self.assertEqual(self.turn().returncode, 0, self.turn().stderr)
        mine = self.commit("mine.py", why="")
        self.assertBlocked(self.turn(), "NO_SUBJECT")
        self.assertIn(mine, self.turn().stderr)
        self.assertNotIn(theirs, self.turn().stderr)

    def test_a_version_file_changed_on_main_is_judged_by_what_each_commit_does(self):
        old, new = '{"version": "1.0.0", "run": "x"}\n', '{"version": "1.0.0", "run": "y"}\n'
        self.g("checkout", "-q", "main")
        self.commit("package.json", old, "chore: package", why="")
        self.jig("base", "HEAD")
        landed = self.commit("package.json", new, "feat: run y", why="")
        self.g("push", "-q", "origin", "main")
        for text, code in ((new.replace("1.0.0", "1.0.1"), 0), (old, 1)):  # a bump; main's change undone
            with self.subTest(text=text):
                self.g("checkout", "-q", "-B", "fix", landed)
                mine = self.commit("package.json", text, "chore: package", why="")
                self.commit()
                r = self.turn()
                self.assertEqual(r.returncode, code, r.stderr)
                self.assertEqual(mine in r.stderr, bool(code))

    def land_a_reviewed_fix(self):
        """Someone's proven fix reaches origin/main; the local branches have not seen it yet."""
        self.g("checkout", "-q", "-b", "theirs", "main")
        self.good_fix()
        self.g("push", "-q", "origin", "theirs:main")

    def test_a_tweak_rebased_onto_landed_bug_work_passes(self):
        self.commit()
        self.land_a_reviewed_fix()
        self.g("checkout", "-q", "fix")
        self.g("rebase", "-q", "origin/main")
        self.assertEqual(self.turn().returncode, 0, self.turn().stderr)

    def test_a_tweak_after_a_pull_passes_before_and_after_its_push(self):
        self.g("checkout", "-q", "main")
        self.jig("base", "HEAD")
        self.land_a_reviewed_fix()
        self.g("checkout", "-q", "main")
        self.g("merge", "-q", "--ff-only", "origin/main")
        self.commit()
        self.assertEqual(self.turn().returncode, 0, self.turn().stderr)
        self.g("push", "-q", "origin", "main")
        self.assertEqual(self.turn().returncode, 0, self.turn().stderr)

    def test_a_pr_into_another_branch_counts_what_it_brings_from_main(self):
        self.g("branch", "release", "main")
        self.g("checkout", "-q", "main")
        theirs = self.commit("theirs.py", "x = 1\n", "feat: theirs", why="")
        self.g("push", "-q", "origin", "main")
        self.commit()
        r = self.jig("check", "--pr", "--base-ref", "release")
        self.assertBlocked(r, "NO_SUBJECT")
        self.assertIn(theirs, r.stderr)

    def test_pushing_the_branch_lands_nothing(self):
        bare = self.commit("mine.py", why="")
        self.commit()
        self.g("push", "-q", "-u", "origin", "fix")
        self.assertBlocked(self.turn(), "NO_SUBJECT")
        self.assertIn(bare, self.turn().stderr)

    def test_a_push_to_the_default_branch_keeps_the_verdict(self):
        self.g("checkout", "-q", "main")
        self.jig("base", "HEAD")
        for why, code in ((WHY, 0), ("", 1)):
            with self.subTest(why=why):
                self.commit(f"new{code}.py", why=why)
                self.assertEqual(self.turn().returncode, code)
                self.g("push", "-q", "origin", "main")
                self.assertEqual(self.turn().returncode, code)
                self.jig("base", "HEAD")


class TrivialAfterItsOwnSquash(WithOrigin):
    """The branch's reviewed work landed by a squash merge, and the branch keeps going."""

    def setUp(self):
        super().setUp()
        self.good_fix()

    def squash(self):
        self.g("checkout", "-q", "main")
        self.g("merge", "-q", "--squash", "fix")
        self.g("commit", "-qm", "fix: add (1)")
        self.g("push", "-q", "origin", "main")
        self.g("checkout", "-q", "fix")

    def on_main(self, *cmd):
        self.g("checkout", "-q", "main")
        self.g(*cmd) if cmd else self.commit("mod.py", FIXED_SRC + "\nMORE = 1\n", "feat: more", why="")
        self.g("push", "-q", "origin", "main")
        self.g("checkout", "-q", "fix")

    def merge_main(self):
        self.g("merge", "-q", "-X", "theirs", "-m", "merge main", "origin/main")

    def checks(self):
        return [self.turn(), self.jig("check", "--pr", "--base-ref", "origin/main")]

    def test_a_tweak_passes_with_or_without_merging_the_squash_back(self):
        self.squash()
        self.commit()
        self.ok()
        self.merge_main()
        self.ok()

    def test_merging_main_is_enough_when_main_changed_the_file_again(self):
        self.squash()
        self.on_main()
        self.merge_main()
        self.commit()
        self.ok()

    def test_a_base_pinned_on_the_branch_still_sees_the_squash(self):
        self.jig("base", "HEAD")
        self.squash()
        self.merge_main()
        self.commit()
        self.ok()

    def test_a_squash_into_another_branch_counts_once_it_is_the_base(self):
        self.g("checkout", "-q", "-b", "release", "main")
        self.g("merge", "-q", "--squash", "fix")
        self.g("commit", "-qm", "fix: add (1)")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "-m", "merge release", "release")
        self.commit()
        self.assertNotEqual(self.turn().returncode, 0)
        self.jig("base", "release")
        for r in (self.turn(), self.jig("check", "--pr", "--base-ref", "release")):
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_work_that_has_not_landed_still_blocks(self):
        self.commit()
        for r in self.checks():  # no squash yet
            self.assertNotEqual(r.returncode, 0)
        self.squash()
        self.commit("more.py", "x = 1\n", "feat: more", why="")
        self.commit(text="PEPPERS = 5\n")
        for r in self.checks():
            self.assertNotEqual(r.returncode, 0)

    def test_an_unlabelled_undo_of_what_landed_blocks(self):
        self.squash()
        self.jig("base", "HEAD")
        for base in ("main~1", "fix"):  # pinned before the work, and on it
            with self.subTest(base=base):
                self.jig("base", base)
                self.g("checkout", "-q", "-B", "undo", "fix")
                self.commit("mod.py", self.g("show", "main~1:mod.py") + "\n", "chore: undo", why="")
                self.commit()
                for r in self.checks():
                    self.assertNotEqual(r.returncode, 0, r.stderr)

    def test_an_undo_after_main_and_the_branch_merged_each_other_blocks(self):
        self.g("checkout", "-q", "main")
        with mock.patch.dict(os.environ, GIT_COMMITTER_DATE="2020-01-01T00:00:00Z"):  # so git names the other merge base first
            fixed = self.commit("mod.py", FIXED_SRC, "fix: theirs", why="")
        self.g("checkout", "-q", "-B", "mine", "main~1")
        tweak = self.commit("q.py")
        self.g("checkout", "-q", "main")
        self.g("merge", "-q", "--no-ff", "-m", "merge the PR", tweak)
        self.g("push", "-q", "origin", "main")
        self.g("checkout", "-q", "mine")
        self.g("merge", "-q", "--no-ff", "-m", "update the branch", fixed)  # now there are two merge bases
        undo = self.commit("mod.py", BUG_SRC, "chore: undo", why="")
        self.commit()
        for _ in range(2):
            self.assertIn(undo, self.blocked())
            self.g("merge", "-q", "-m", "update again", "origin/main")

    def test_code_written_in_a_merge_of_three_branches_has_not_landed(self):
        for name in ("one", "two"):
            self.g("checkout", "-q", "-b", name, "main")
            self.commit(f"{name}.md", "x\n", f"docs: {name}", why="")
        self.g("checkout", "-q", "-B", "mine", "main")
        self.commit("n.md", "x\n", "docs: n", why="")
        self.g("merge", "-q", "-m", "merge all three", "one", "two")
        self.write("evil.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-q", "--amend", "-m", "merge all three")
        merge = self.g("rev-parse", "--short", "HEAD")
        self.assertEqual(len(self.g("log", "-1", "--format=%p").split()), 3)
        self.commit()
        self.assertIn(merge, self.blocked())

    def test_a_file_name_with_a_leading_space_has_not_landed(self):
        self.g("checkout", "-q", "-B", "mine", "main")
        bare = self.commit(" a.py", "x = 1\n", "feat: a", why="")
        self.commit()
        self.assertIn(bare, self.blocked())

    def test_a_squash_that_main_reverted_has_not_landed(self):
        self.squash()
        self.on_main("revert", "--no-edit", "HEAD")
        self.commit()
        for _ in range(2):
            for r in self.checks():
                self.assertNotEqual(r.returncode, 0)
            self.g("merge", "-q", "-X", "ours", "-m", "merge main", "origin/main")


class TrivialBesideASlice(TrivialBase, FeatureRepo):
    def test_a_slice_finished_after_its_code_landed_is_never_trivial(self):
        self.build(1, done=False)
        self.g("checkout", "-q", "main")
        self.g("merge", "-q", "--squash", "fix")
        self.g("commit", "-qm", "feat: slice 1 (1)")
        self.g("checkout", "-q", "fix")
        self.build(1, trailer=False, code=False)
        self.commit()
        for r in self.checks():
            self.assertNotEqual(r.returncode, 0)

    def test_a_slice_flipped_to_done_is_never_trivial(self):
        self.set_slice(1, "done")
        self.commit()
        self.assertIn("001-01", self.blocked())

    def test_a_slice_finished_on_a_merged_branch_is_never_trivial(self):
        self.g("checkout", "-q", "-b", "side")
        self.commit()
        self.build(1, code=False)  # flips the slice, with its Jig-Spec
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-ff", "-m", "merge side", "side")
        self.blocked()


    def test_an_accented_doc_beside_a_tweak_needs_no_label(self):
        self.commit("notes/épice.md", "x\n", "docs: note", why="")
        self.commit()
        self.ok()

    def test_a_file_named_head_hides_no_slice(self):
        self.write("HEAD", "x\n")
        self.set_slice(1, "done")
        self.commit()
        self.assertIn("001-01", self.blocked())


class Prose(unittest.TestCase):
    def test_the_index_and_the_routing_skills_name_the_way_out(self):
        index = (V3 / "plugin" / "index.md").read_text()
        self.assertIn("Jig-Trivial: <why>", index)
        for name in ("fix", "spec"):
            with self.subTest(skill=name):
                head = (V3 / "plugin" / "skills" / name / "SKILL.md").read_text().split("---")[1]
                self.assertIn("trivial", head)
                self.assertIn("Jig-Trivial: <why>", head)


if __name__ == "__main__":
    unittest.main()
