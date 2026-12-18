"""GH-288: `Jig-Hold: owner-check` keeps the Stop hook quiet while the owner tries the work, before any review."""
import json
import unittest

from support import FIXED_SRC, TESTS, Repo, payload
from test_feature import SLICE, FeatureRepo

HOLD = "Jig-Hold: owner-check"


class Held(FeatureRepo):
    def commit(self, text, *lines, file="feat2.py"):
        """One code commit for slice 001-02 that closes with these trailer lines."""
        self.write(file, text)
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: two\n\n" + "\n".join(("Jig-Spec: 001-02", *lines)))

    def turn(self):
        return self.jig("check", "--turn")

    def assertHeld(self):
        r = self.turn()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("jig check: ok (review on hold: 001-02)", r.stdout)

    def finish_one(self):
        """Slice 1 is done and reviewed before the owner looks at slice 2."""
        self.build(1)
        self.review("001-01")

    def merge_side(self, *lines, **files):
        self.g("checkout", "-qb", "side", "main")
        self.commit_files("feat: side", **(files or {"side__py": "s = 1\n"}))
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-ff", "-m", "merge side" + "".join(f"\n\n{ln}" for ln in lines), "side")

    def row(self, sid):
        return next(ln for ln in self.jig("status").stdout.splitlines() if sid in ln)

    def stop(self, active=False):
        return self.jig("hook", "stop", stdin=payload(cwd=self.dir, stop_hook_active=active)).stdout


class WhileTheOwnerTriesIt(Held):
    def test_the_stop_hook_is_quiet_and_the_pr_check_still_wants_the_review(self):
        self.commit("x = 1\n", HOLD)
        self.assertHeld()
        self.assertEqual(self.stop(), "")
        self.assertBlocked(self.jig("check", "--pr"), "REVIEW_MISSING")

    def test_tweaks_the_owner_asks_for_stay_on_hold(self):
        self.commit("x = 1\n", HOLD)
        self.commit("x = 2\n")
        self.assertHeld()
        self.assertEqual(self.stop(), "")

    def test_an_empty_commit_can_start_the_hold(self):  # work already pushed cannot be amended
        self.commit("x = 1\n")
        self.assertBlocked(self.turn(), "REVIEW_MISSING")
        self.g("commit", "-q", "--allow-empty", "-m", f"chore: the owner is trying it\n\n{HOLD}")
        self.assertHeld()

    def test_only_the_exact_value_is_a_hold(self):
        for value in ("later", "owner-check done", "owner-check-done"):
            self.commit(f"x = {value!r}\n", f"Jig-Hold: {value}")
            self.assertBlocked(self.turn(), "REVIEW_MISSING")


class TheReviewEndsIt(Held):
    def test_a_review_on_the_held_commit_counts_and_a_later_edit_is_stale(self):
        self.commit("x = 1\n", HOLD)
        self.review("001-02")
        self.ok()
        self.commit("x = 2\n")
        self.blocked("REVIEW_STALE")

    def test_a_failed_review_ends_it_too(self):
        self.commit("x = 1\n", HOLD)
        self.review("001-02", verdict="fail")
        self.blocked("REVIEW_VERDICT")

    def test_a_tweak_after_the_review_can_go_back_to_the_owner(self):
        self.commit("x = 1\n")
        self.review("001-02")
        self.commit("x = 2\n", HOLD)
        self.assertHeld()
        self.assertBlocked(self.jig("check", "--pr"), "REVIEW_STALE")


class WhatItDoesNotCover(Held):
    def test_a_finished_slice_keeps_its_own_review(self):
        self.build(1)
        self.review("001-01")
        self.commit("x = 1\n", HOLD)  # slice 2 goes to the owner while slice 1 is done
        self.assertHeld()
        self.assertBlocked(self.jig("check", "--pr"), "REVIEW_STALE")

    def test_a_slice_marked_done_needs_its_review(self):
        self.commit("x = 1\n", HOLD)
        self.set_slice(2, "done")
        self.commit_files("docs: done\n\nJig-Spec: 001-02")
        r = self.turn()
        self.assertBlocked(r, "REVIEW_MISSING")
        self.assertIn("A hold does not cover a slice marked done: set 001-02 back to `ready`", r.stderr)
        self.set_slice(2, "ready")
        self.commit_files("docs: not done yet")
        self.assertHeld()
        self.assertIn("on-hold:owner-check", self.row("001-02"))

    def test_a_slice_marked_done_is_not_covered_by_another_ones_review(self):
        self.build(1)
        self.review("001-01")
        self.build(2)
        self.g("commit", "-q", "--allow-empty", "-m", f"chore: hold\n\n{HOLD}")
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_a_reviewed_slice_changed_on_hold_cannot_be_marked_done(self):
        self.commit("x = 1\n")
        self.review("001-02")
        self.commit("x = 2\n", HOLD)
        self.set_slice(2, "done")
        self.commit_files("docs: done\n\nJig-Spec: 001-02")
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_a_done_slice_changed_on_hold_is_stale(self):
        self.build(2)
        self.review("001-02")
        self.commit("x = 2\n", HOLD)
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_later_work_on_another_slice_needs_its_own_review(self):
        self.commit("x = 1\n", HOLD)
        self.build(1, done=False)
        r = self.turn()
        self.assertBlocked(r, "REVIEW_MISSING")
        self.assertIn("this change (001-01) has not been reviewed yet", r.stderr)
        self.assertIn(f"add `{HOLD}`", r.stderr)  # it could go to the owner too
        self.review("001-01")
        self.assertHeld()  # slice 2 still waits for the owner
        self.commit("x = 3\n")
        self.assertHeld()

    def test_a_finished_slice_changed_next_to_held_work_is_stale(self):
        self.build(1)
        self.review("001-01")
        self.commit("x = 1\n", HOLD)
        self.write("feat1.py", "y = 9\n")
        self.g("commit", "-qam", "feat: more one\n\nJig-Spec: 001-01")
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_other_gates_still_block(self):
        self.commit_files(f"feat: no subject\n\n{HOLD}", feat__py="x = 1\n")
        self.assertBlocked(self.turn(), "NO_SUBJECT")
        self.commit("x = 1\n", HOLD)
        self.write("feat2.py", "x = 2\n")
        self.assertBlocked(self.turn(), "UNCOMMITTED")

    def test_a_hold_merged_in_from_another_branch_is_not_ours(self):
        self.g("checkout", "-qb", "theirs")
        self.commit("t = 1\n", HOLD, file="theirs.py")
        self.g("checkout", "-q", "fix")
        self.commit("x = 1\n")
        self.g("merge", "-q", "--no-ff", "-m", "merge theirs", "theirs")
        self.assertBlocked(self.turn(), "REVIEW_MISSING")


class EachCommitCounts(Held):
    """A commit's work is on hold when every id it names is on hold, or it changes nothing that needs a review."""

    def test_a_hold_line_alone_does_not_hold_the_code_beside_it(self):
        self.build(1)
        self.review("001-01")
        self.commit("x = 1\n")
        self.write("feat1.py", "y = 9\n")
        self.g("commit", "-qam", f"tweak\n\n{HOLD}")
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_a_commit_that_names_nothing_needs_its_review(self):
        self.commit("x = 1\n", HOLD)
        self.commit_files("feat: other", other__py="o = 1\n")
        r = self.turn()
        self.assertBlocked(r, "REVIEW_MISSING")
        self.assertIn("name its slice in its commit", r.stderr)

    def test_a_branch_merged_in_after_the_hold_needs_its_review(self):
        self.commit("x = 1\n", HOLD)
        self.g("checkout", "-qb", "side")
        self.commit_files("feat: one\n\nJig-Spec: 001-01", feat1__py="y = 1\n")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-ff", "-m", "merge side", "side")
        self.assertBlocked(self.turn(), "REVIEW_MISSING")

    def test_an_empty_hold_after_a_review_holds_that_work_again(self):
        self.commit("x = 1\n")
        self.review("001-02")
        self.g("commit", "-q", "--allow-empty", "-m", f"chore: owner check\n\n{HOLD}")
        self.assertHeld()
        self.commit("x = 2\n")
        self.assertHeld()
        self.assertIn("on-hold:owner-check", next(ln for ln in self.jig("status").stdout.splitlines() if "001-02" in ln))

    def test_a_review_recorded_on_held_work_still_counts_for_the_rest(self):
        self.build(1)
        self.commit("x = 1\n", HOLD)
        self.review("001-01")  # amended onto the held commit: its tree has slice 2's code too
        self.assertHeld()

    def test_updating_from_main_keeps_the_hold(self):
        self.build(1)
        self.review("001-01")
        self.commit("x = 1\n", HOLD)
        self.g("checkout", "-q", "main")
        self.commit_files("docs: note", notes__md="n\n")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-ff", "-m", "merge main", "main")
        r = self.jig("check", "--turn", env={"JIG_BASE": self.root})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("review on hold: 001-02", r.stdout)

    def test_a_review_jig_cannot_read_ends_the_hold(self):
        for review in ("pass tree:abc opus", "pass tree:nothex opus covers:001-01"):
            with self.subTest(review=review):
                self.commit(f"x = {review!r}\n", HOLD)
                self.g("commit", "-q", "--allow-empty", "-m", f"chore: review\n\nJig-Review: {review}")
                self.assertBlocked(self.turn(), "TRAILER_MALFORMED")
                self.assertNotIn("on-hold", next(ln for ln in self.jig("status").stdout.splitlines() if "001-02" in ln))

    def test_a_malformed_review_is_named_even_when_all_work_waits(self):
        self.commit("x = 1\n", "Jig-Review: pass tree:abc opus covers:001-01, 001-02")
        self.commit("x = 2\n", HOLD)
        self.assertBlocked(self.turn(), "TRAILER_MALFORMED")

    def test_a_slice_marked_done_without_code_needs_its_review(self):
        self.commit("x = 1\n", HOLD)
        self.set_slice(1, "done")
        self.commit_files("docs: one done\n\nJig-Spec: 001-01")
        self.assertBlocked(self.turn(), "REVIEW_MISSING")

    def test_held_rework_may_reword_its_own_criteria(self):
        self.build(1, done=False)
        self.commit("x = 1\n")
        self.review("001-01,001-02")
        self.set_slice(1, "done")
        self.commit_files("docs: one done\n\nJig-Spec: 001-01")
        self.set_slice(2, "ready", body=SLICE.format(status="ready", sid="001-02", name="b") + "3. More.\n")
        self.commit("z = 2\n", HOLD, file="more.py")
        self.assertHeld()

    def test_status_does_not_mark_a_done_slice_on_hold(self):
        self.commit("x = 1\n", HOLD)
        self.set_slice(2, "done")
        self.commit_files("docs: done\n\nJig-Spec: 001-02")
        self.assertNotIn("on-hold", next(ln for ln in self.jig("status").stdout.splitlines() if "001-02" in ln))


class NextToWorkThatIsNotHeld(Held):
    """A hold never hides a change to work that is not on hold, whatever commits come after it."""

    def edit_one(self):
        self.write("feat1.py", "def f1():\n    return 99\n")

    def test_held_work_that_edits_a_finished_slice_is_stale(self):
        self.build(1)
        self.review("001-01")
        self.edit_one()
        self.commit("x = 1\n", HOLD)
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def flip_after_a_held_edit(self, msg):
        self.build(1, done=False)
        self.review("001-01")
        self.edit_one()
        self.commit("x = 1\n", HOLD)
        self.set_slice(1, "done")
        self.commit_files(msg)
        return self.turn()

    def test_marking_it_done_later_is_stale_when_the_flip_names_nothing(self):
        self.assertBlocked(self.flip_after_a_held_edit("docs: one done"), "REVIEW_STALE")

    def test_marking_it_done_later_is_stale_when_the_flip_names_it(self):
        self.assertBlocked(self.flip_after_a_held_edit("docs: one done\n\nJig-Spec: 001-01"), "REVIEW_STALE")

    def test_a_slice_flipped_on_top_of_its_review_stays_finished(self):
        self.build(1, done=False)
        self.review("001-01")
        self.set_slice(1, "done")
        self.commit_files("docs: one done\n\nJig-Spec: 001-01")
        self.commit("x = 1\n", HOLD)
        self.assertHeld()

    def reworded(self):
        return SLICE.format(status="done", sid="001-01", name="a") + "3. It also does more.\n"

    def test_an_unnamed_change_to_a_done_slices_criteria_is_stale(self):
        self.build(1)
        self.review("001-01")
        self.commit("x = 1\n", HOLD)
        self.set_slice(1, "done", body=self.reworded())
        self.commit_files("docs: reword")
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_held_work_that_rewrites_a_done_slices_criteria_is_stale(self):
        self.build(1)
        self.review("001-01")
        self.set_slice(1, "done", body=self.reworded())
        self.commit("x = 1\n", HOLD)
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_a_commit_naming_a_done_slice_is_not_held(self):
        self.build(1)
        self.review("001-01")
        self.commit("x = 1\n", HOLD)
        self.commit_files("feat: both\n\nJig-Spec: 001-01,001-02", feat2__py="x = 2\n")
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_a_review_on_held_work_goes_stale_when_other_work_follows(self):
        self.build(1, done=False)
        self.commit("x = 1\n", HOLD)
        self.review("001-01")  # recorded on the held commit
        self.edit_one()
        self.g("commit", "-qam", "feat: one more\n\nJig-Spec: 001-01")
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_a_stale_done_slice_is_not_offered_a_hold(self):
        self.finish_one()
        self.edit_one()
        self.g("commit", "-qam", "feat: more one\n\nJig-Spec: 001-01")
        r = self.turn()
        self.assertBlocked(r, "REVIEW_STALE")
        self.assertNotIn("Jig-Hold", r.stderr)  # a hold would not cover it


class WhatNeedsNoReview(Held):
    """A commit that changes nothing jig wants reviewed never ends a hold, whether or not it has a trailer."""

    def test_docs_and_release_commits_without_a_trailer(self):
        self.set_slice(2, "ready", body=SLICE.format(status="ready", sid="001-02", name="b") + "3. Tried by the owner.\n")
        self.commit_files("docs: spec")
        self.commit("x = 1\n", HOLD)
        self.commit_files("docs: decision", **{"docs/decisions/x.md": "d\n", "README.md": "r\n", "CHANGELOG.md": "c\n", "CHANGELOG": "c\n"})
        self.assertHeld()

    def test_the_same_commits_next_to_a_finished_slice(self):
        self.finish_one()
        self.set_slice(2, "ready", body=SLICE.format(status="ready", sid="001-02", name="b") + "3. Tried by the owner.\n")
        self.commit_files("docs: spec")
        self.commit("x = 1\n", HOLD)
        self.commit_files("docs: decision", **{"docs/decisions/x.md": "d\n", "CHANGELOG": "c\n"})
        self.assertHeld()

    def test_the_files_that_adopt_jig(self):
        self.commit_files("chore: adopt jig", tools__jig__bin__jig="#!/bin/sh\n",
                          **{".github/workflows/jig-check.yml": "env:\n  JIG_PLUGIN: tools/jig\n"})
        self.commit("x = 1\n", HOLD)
        self.assertHeld()

    def test_a_version_bump_but_not_a_script_next_to_it(self):
        self.g("checkout", "-q", "main")
        self.commit_files("chore: package", **{"package.json": '{"version": "1.0.0", "scripts": {}}\n'})
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")
        self.commit("x = 1\n", HOLD)
        self.commit_files("chore: release", **{"package.json": '{"version": "1.0.1", "scripts": {}}\n'})
        self.assertHeld()
        self.commit_files("chore: script", **{"package.json": '{"version": "1.0.1", "scripts": {"a": "b"}}\n'})
        self.assertBlocked(self.turn(), "REVIEW_MISSING")

    def test_paths_the_owner_told_reviews_to_ignore(self):
        self.finish_one()
        self.commit("x = 1\n", HOLD)
        self.commit_files("chore: build", gen__out__js="g\n")
        self.assertBlocked(self.turn(), "REVIEW_STALE")
        self.g("config", "jig.reviewIgnorePath", "gen/*")
        self.assertHeld()


    def test_a_docs_commit_that_names_the_next_slice(self):
        for finished in (False, True):
            with self.subTest(finished=finished):
                self.g("checkout", "-q", "-B", "fix", self.root)
                if finished:
                    self.finish_one()
                self.commit("x = 1\n", HOLD)
                self.write(f"{self.spec_dir}/slice-03-c.md", SLICE.format(status="ready", sid="001-03", name="c"))
                self.commit_files("docs: next slice\n\nJig-Spec: 001-03")
                self.assertHeld()

    def test_a_version_bump_after_held_work_changed_the_same_file(self):
        self.commit("x = 1\n", file="package.json")
        self.write("package.json", '{"version": "1.0.0", "scripts": {"a": "b"}}\n')
        self.commit("x = 1\n", HOLD)
        self.commit_files("chore: release", **{"package.json": '{"version": "1.0.1", "scripts": {"a": "b"}}\n'})
        self.assertHeld()


    def test_docs_with_an_accented_name(self):
        self.commit("x = 1\n", HOLD)
        self.commit_files("docs: note", **{"docs/n\u00e9.md": "n\n", "n\u00e9.md": "n\n"})
        self.assertHeld()

    def test_a_trivial_label_is_not_a_hold(self):  # ADR-0079: beside a slice, a tweak is reviewed with it
        self.commit("x = 1\n", HOLD)
        self.commit_files("style: space\n\nJig-Trivial: spacing", **{"other.py": "o = 1\n"})
        self.assertBlocked(self.turn(), "REVIEW_MISSING")


class RenamesAndDeletions(Held):
    """Held work that moves a reviewed file changes it, whatever git makes of the move."""

    def held(self):
        self.commit("x = 1\n", HOLD)
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_a_reviewed_file_moved_away(self):
        self.finish_one()
        self.g("mv", "feat1.py", "moved.py")
        self.held()

    def test_a_reviewed_file_deleted(self):
        self.finish_one()
        self.g("rm", "-q", "feat1.py")
        self.held()

    def test_a_finished_slices_file_moved_and_reworded(self):
        self.finish_one()
        self.g("rm", "-q", self.slice_path(1))
        self.write(f"{self.spec_dir}/slice-01-z.md", SLICE.format(status="done", sid="001-01", name="a").replace("It works", "It may work"))
        self.held()

    def test_a_file_the_reviewed_work_moved_away_put_back(self):
        self.g("mv", "mod.py", "moved.py")
        self.finish_one()
        self.write("mod.py", "m = 1\n")
        self.held()

    def test_reviewed_work_undone(self):
        self.write("mod.py", FIXED_SRC)
        self.finish_one()
        self.g("checkout", self.root, "--", "mod.py")  # no net change since the base any more
        self.held()

    def test_criteria_of_a_slice_marked_done_after_its_review(self):
        self.build(1, done=False)
        self.review("001-01")
        self.set_slice(1, "done")
        self.commit_files("docs: one done\n\nJig-Spec: 001-01")
        self.set_slice(1, "done", body=SLICE.format(status="done", sid="001-01", name="a") + "3. It also does more.\n")
        self.held()


class MergesOfOtherBranches(Held):
    """A merge is work like any commit: on hold when it names only work on hold."""

    def test_next_to_a_finished_slice(self):
        self.finish_one()
        self.commit("x = 1\n", HOLD)
        self.merge_side()
        self.assertBlocked(self.turn(), "REVIEW_STALE")

    def test_one_that_names_the_held_slice_is_held(self):
        self.finish_one()
        self.commit("x = 1\n", HOLD)
        self.merge_side("Jig-Spec: 001-02")
        self.assertHeld()

    def test_a_slice_finished_on_the_other_branch_is_not_held(self):
        self.commit("x = 1\n")
        self.g("checkout", "-qb", "side", "main")
        self.build(1)
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-ff", "-m", "merge side\n\nJig-Spec: 001-01", "side")
        self.g("commit", "-q", "--allow-empty", "-m", f"chore: hold\n\n{HOLD}")
        self.assertBlocked(self.turn(), "REVIEW_MISSING")
        self.assertNotIn("on-hold", self.row("001-01"))

    def test_one_of_main_and_another_branch_at_once(self):
        self.commit("x = 1\n", HOLD)
        self.g("checkout", "-qb", "side", "main")
        self.commit_files("feat: side", side__py="s = 1\n")
        self.g("checkout", "-q", "main")
        self.commit_files("docs: note", notes__md="n\n")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-ff", "-m", "merge both", "main", "side")
        self.assertBlocked(self.turn(), "REVIEW_MISSING")


class EveryHintWorks(Held):
    """A block names a way to wait for the owner only when following it clears the block."""

    OFFER, NAME, REOPEN = f"add `{HOLD}`", "name its slice in its commit", "back to `ready` until the review passes"

    def hints(self):
        r = self.turn()
        self.assertEqual(r.returncode, 1, r.stdout)
        return [h for h in (self.OFFER, self.NAME, self.REOPEN) if h in r.stderr]

    def hold(self):
        self.g("commit", "-q", "--allow-empty", "-m", f"chore: hold\n\n{HOLD}")

    def test_an_unnamed_tweak_next_to_a_finished_slice(self):
        self.finish_one()
        self.commit("x = 1\n", HOLD)
        self.commit_files("tweak", **{"feat2.py": "x = 2\n"})
        self.assertEqual(self.hints(), [self.NAME])
        self.g("commit", "-q", "--amend", "-m", "tweak\n\nJig-Spec: 001-02")
        self.assertHeld()

    def test_later_work_next_to_a_finished_slice(self):
        self.finish_one()
        self.commit("x = 1\n")
        self.assertEqual(self.hints(), [self.OFFER])
        self.hold()
        self.assertHeld()

    def test_a_merged_branch_is_not_offered_a_hold_it_cannot_have(self):
        self.commit("x = 1\n")
        self.merge_side()
        self.assertEqual(self.hints(), [])
        self.hold()
        self.assertEqual(self.hints(), [self.NAME])
        self.g("reset", "-q", "--soft", "HEAD~1")  # drop the empty hold, then name the merge
        self.g("commit", "-q", "--amend", "-m", "merge side\n\nJig-Spec: 001-02")
        self.hold()
        self.assertHeld()

    def test_held_work_that_edits_a_finished_slice(self):
        self.finish_one()
        self.write("feat1.py", "y = 9\n")
        self.commit("x = 1\n", HOLD)
        self.assertEqual(self.hints(), [self.REOPEN])
        self.set_slice(1, "ready")
        self.commit_files("docs: one again")
        r = self.turn()
        self.assertIn("review on hold: 001-01, 001-02", r.stdout, r.stderr)

    def test_work_marked_done_without_a_hold_is_only_asked_for_its_review(self):
        self.build(1)
        self.assertEqual(self.hints(), [])


class SeveralSlicesAndHolds(Held):
    def test_one_commit_can_hold_several_slices(self):
        self.commit_files(f"feat: both\n\nJig-Spec: 001-01,001-02\n{HOLD}", feat1__py="y = 1\n", feat2__py="x = 1\n")
        r = self.turn()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("jig check: ok (review on hold: 001-01, 001-02)", r.stdout)

    def test_the_newest_hold_holds_all_the_work_before_it(self):
        self.build(1, done=False)
        review = f"Jig-Review: pass tree:{self.tree()} opus covers:001-01"  # ends the first hold
        self.g("commit", "-q", "--allow-empty", "-m", f"chore: hold\n\n{HOLD}\n{review}")
        self.commit("x = 1\n", HOLD)  # the owner tries both
        r = self.turn()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("jig check: ok (review on hold: 001-01, 001-02)", r.stdout)


class UpdatingFromMain(Held):
    def update(self, **files):
        self.g("checkout", "-q", "main")
        self.commit_files("docs: note", **(files or {"notes__md": "n\n"}))
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-ff", "-m", "merge main", "main")

    def test_merging_main_into_held_work_keeps_the_hold(self):
        self.commit("x = 1\n", HOLD)
        self.update()
        self.assertHeld()
        r = self.jig("check", "--turn", env={"JIG_BASE": self.root})  # a pinned base keeps the merge in range
        self.assertIn("review on hold: 001-02", r.stdout, r.stderr)

    def test_a_hold_after_merging_main_holds(self):
        self.commit("x = 1\n")
        self.update()
        self.g("commit", "-q", "--allow-empty", "-m", f"chore: hold\n\n{HOLD}")
        r = self.jig("check", "--turn", env={"JIG_BASE": self.root})
        self.assertIn("review on hold: 001-02", r.stdout, r.stderr)

    def test_rebasing_onto_main_keeps_the_hold(self):
        for lines in ((), ("Jig-Spec: 001-01",)):  # main's own commits, with or without a trailer
            for after in (False, True):
                with self.subTest(lines=lines, after=after):
                    self.g("checkout", "-q", "-B", "main", self.root)
                    self.commit_files("feat: export" + "".join(f"\n\n{ln}" for ln in lines), **{"export.py": "e = 1\n"})
                    if lines:
                        self.set_slice(1, "done")
                        self.commit_files("docs: one done\n\nJig-Spec: 001-01")
                    self.g("checkout", "-q", "-B", "fix", "main" if after else self.root)
                    self.commit("x = 1\n", HOLD)
                    self.g("rebase", "-q", "main")
                    r = self.jig("check", "--turn", env={"JIG_BASE": self.root})  # SessionStart pinned the old base
                    self.assertIn("ok (review on hold: 001-02)", r.stdout, r.stderr)
                    self.assertNotIn("on-hold", self.jig("status", "--all", env={"JIG_BASE": self.root}).stdout.split("001-02")[0])

    def test_work_on_an_unpushed_main_is_still_due(self):
        self.g("update-ref", "refs/remotes/origin/main", self.root)
        self.g("checkout", "-q", "main")
        self.build(1)
        self.g("checkout", "-q", "-B", "fix", "main")
        self.commit("x = 1\n", HOLD)
        self.assertBlocked(self.turn(), "REVIEW_MISSING")

    def test_a_landed_slice_flipped_on_top_of_its_review(self):
        self.build(1, done=False)
        self.review("001-01")
        self.set_slice(1, "done")
        self.commit_files("docs: one done\n\nJig-Spec: 001-01")
        self.g("checkout", "-q", "main")
        self.g("merge", "-q", "--squash", "fix")
        self.g("commit", "-qm", "feat: one (squashed)")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-ff", "-m", "merge main", "main")
        self.write("feat1.py", "y = 9\n")  # slice 2 builds on what landed
        self.commit("x = 1\n", HOLD)
        r = self.jig("check", "--turn", env={"JIG_BASE": self.root})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("001-02", r.stdout)

    def test_held_work_may_edit_what_only_main_changed(self):
        for pinned in (False, True):  # SessionStart pins the base, so main's merge is in range
            with self.subTest(pinned=pinned):
                self.g("checkout", "-q", "-B", "fix", self.root)
                self.build(1, done=False)
                self.update(**{"shared.py": f"a = {pinned}\n"})
                self.review("001-01")
                self.set_slice(1, "done")
                self.commit_files("docs: one done\n\nJig-Spec: 001-01")
                self.write("shared.py", f"a = {pinned}\nb = 2\n")
                self.commit("x = 1\n", HOLD)
                r = self.jig("check", "--turn", env={"JIG_BASE": self.root} if pinned else {})
                self.assertIn("review on hold: 001-02", r.stdout, r.stderr)

    def squash_landed(self):
        """Slice 1 landed on main by squash and main changed it since; the branch goes on with slice 2."""
        self.build(1)
        self.g("checkout", "-q", "main")
        self.g("merge", "-q", "--squash", "fix")
        self.g("commit", "-qm", "feat: one (squashed)")
        self.commit_files("feat: main goes on", **{"feat1.py": "def f1():\n    return 1\n\n\nz = 1\n"})
        self.g("checkout", "-q", "fix")

    def test_a_slice_that_landed_needs_nothing_more_here(self):
        for reviewed in (False, True):
            with self.subTest(reviewed=reviewed):
                self.g("checkout", "-q", "-B", "main", self.root)
                self.g("checkout", "-q", "-B", "fix", self.root)
                self.squash_landed()
                if reviewed:
                    self.review("001-01")
                self.commit("x = 1\n", HOLD)
                r = self.jig("check", "--turn", env={"JIG_BASE": self.root})
                self.assertIn("review on hold: 001-02", r.stdout, r.stderr)

    def test_more_work_on_a_landed_slice_is_held_only_when_the_hold_names_it(self):
        self.squash_landed()
        self.write("extra.py", "e = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: more one\n\nJig-Spec: 001-01")
        pinned = {"JIG_BASE": self.root}
        self.assertBlocked(self.jig("check", "--turn", env=pinned), "REVIEW_MISSING")
        self.commit("x = 1\n", HOLD)
        r = self.jig("check", "--turn", env=pinned)
        self.assertIn("review on hold: 001-01, 001-02", r.stdout, r.stderr)
        self.assertBlocked(self.jig("check", "--pr", env=pinned), "REVIEW_MISSING")

    def test_a_hold_merged_in_from_main_is_not_ours(self):
        self.commit("x = 1\n")
        self.update(**{"theirs__py": "t = 1\n"})
        self.g("checkout", "-q", "main")
        self.commit_files(f"chore: hold on main\n\n{HOLD}", other__md="o\n")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-ff", "-m", "merge main again", "main")
        self.assertBlocked(self.jig("check", "--turn", env={"JIG_BASE": self.root}), "REVIEW_MISSING")


class ABugFix(Repo):
    def test_the_fix_still_needs_its_proof(self):
        self.commit_fix()
        self.amend_trailers([*self.trailer_args(teeth=None, review=None), HOLD])
        self.assertBlocked(self.jig("check", "--turn"), "TEETH_MISSING")

    def test_a_proven_fix_can_wait_for_the_owner(self):
        self.commit_fix()
        self.amend_trailers([*self.trailer_args(review=None), HOLD])
        self.assertEqual(self.jig("check", "--turn").returncode, 0)
        self.assertBlocked(self.jig("check", "--pr"), "REVIEW_MISSING")
        self.write("other.py", "o = 1\n")
        self.write("test_mod.py", TESTS + "# B2\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "fix: other\n\n" + "\n".join(self.trailer_args(bug="B2", review=None)))
        self.assertBlocked(self.jig("check", "--turn"), "REVIEW_MISSING")  # the hold was for B1

    def test_the_owners_tweak_to_a_fix_is_amended_into_it(self):
        self.commit_fix()
        self.amend_trailers([*self.trailer_args(review=None), HOLD])
        self.write("mod.py", FIXED_SRC + "# tweak\n")
        self.g("commit", "-qam", "fix: tweak")
        r = self.jig("check", "--turn")
        self.assertBlocked(r, "REVIEW_MISSING")
        self.assertIn("amend it into the fix's commit", r.stderr)  # a second Jig-Bug commit would need its own proof
        self.g("reset", "-q", "--soft", "HEAD~1")
        self.g("commit", "-q", "--amend", "--no-edit")
        self.assertIn("review on hold: B1", self.jig("check", "--turn").stdout)


class WhatPeopleRead(Held):
    def test_the_block_says_it_plainly_and_names_the_way_to_wait(self):
        self.commit("x = 1\n")
        reason = json.loads(self.stop())["reason"]
        self.assertIn("this change (001-02) has not been reviewed yet", reason)
        self.assertIn(HOLD, reason)

    def test_the_pr_check_does_not_offer_a_hold_it_would_ignore(self):
        self.commit("x = 1\n")
        r = self.jig("check", "--pr")
        self.assertIn("this change (001-02) has not been reviewed yet", r.stderr)
        self.assertNotIn("Jig-Hold", r.stderr)

    def test_json_names_what_waits(self):
        self.commit("x = 1\n", HOLD)
        self.assertEqual(json.loads(self.jig("check", "--turn", "--json").stdout), {"version": 1, "ok": True, "on_hold": ["001-02"]})

    def test_the_block_names_the_commit_when_it_names_no_work(self):
        self.commit("x = 1\n", HOLD)
        self.commit_files("tweak", other__py="o = 1\n")
        self.assertIn(f"this change (commit {self.sha()[:12]}) has not been reviewed yet", self.turn().stderr)

    def test_status_lists_rework_of_a_slice_done_before_this_branch(self):
        self.g("checkout", "-q", "main")
        self.build(1)
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")
        self.write("feat1.py", "y = 9\n")
        self.g("commit", "-qam", f"feat: one again\n\nJig-Spec: 001-01\n{HOLD}")
        self.assertEqual(self.turn().returncode, 0)  # it stays done: CI refuses a second flip
        self.assertIn("on-hold:owner-check", self.row("001-01"))
        self.g("commit", "-q", "--amend", "-m", f"feat: one again\n\nJig-Spec: 001-01\n{HOLD}\n"
               f"Jig-Review: pass tree:{self.tree()} opus covers:001-01")
        for mode in (("--turn",), ("--pr", "--base", "main")):
            self.assertEqual(self.jig("check", *mode).stdout.strip(), "jig check: ok")

    def test_status_lists_held_slices_until_the_review(self):
        self.build(1)
        self.review("001-01")
        self.commit("x = 1\n", HOLD)
        self.assertIn("on-hold:owner-check", self.row("001-02"))
        self.assertNotIn("on-hold", self.row("001-01"))
        self.review("001-01,001-02")
        self.assertNotIn("on-hold", self.row("001-02"))
        self.commit("x = 2\n", HOLD)  # reviewed, changed, and back with the owner
        self.assertIn("on-hold:owner-check", self.row("001-02"))


if __name__ == "__main__":
    unittest.main()
