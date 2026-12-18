"""Slice 132-02: the feature path (jig check on done slices, jig lint, jig status)."""
import hashlib
import shlex
import subprocess
import sys
import unittest
from pathlib import Path

from support import V3, Repo, jig, run

SLICE = "---\nstatus: {status}\n---\n\n## Slice {sid} — {name}\n\n**Acceptance Criteria:**\n\n1. It works.\n2. It is tested.\n"
SPEC = "---\nstatus: ready\n---\n\n# Spec 001: demo\n\n## Slices\n\n- slice-01-a.md\n- slice-02-b.md\n"


class FeatureRepo(Repo):
    """main holds a two-slice spec (both `ready`); branch `fix` is checked out."""

    def setUp(self):
        super().setUp()
        self.g("checkout", "-q", "main")
        self.spec_dir = "docs/specs/001-demo"
        self.write(f"{self.spec_dir}/spec.md", SPEC)
        for n in (1, 2):
            self.set_slice(n, "ready")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: add spec")
        self.root = self.sha()
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")

    def slice_path(self, n):
        return f"{self.spec_dir}/slice-0{n}-{'ab'[n - 1]}.md"

    def set_slice(self, n, status, body=None):
        text = body or SLICE.format(status=status, sid=f"001-0{n}", name="ab"[n - 1])
        self.write(self.slice_path(n), text)

    def build(self, n, trailer=True, done=True, code=True):
        """One commit that implements slice n and (optionally) flips it to done."""
        if code:
            self.write(f"feat{n}.py", f"def f{n}():\n    return {n}\n")
        if done:
            self.set_slice(n, "done")
        self.g("add", "-A")
        msg = f"feat: slice {n}"
        if trailer:
            msg += f"\n\nJig-Spec: 001-0{n}"
        self.g("commit", "-qm", msg)

    def review(self, covers="001-01,001-02", verdict="pass", tree=None):
        msg = self.g("log", "-1", "--format=%B").rstrip("\n")
        line = f"Jig-Review: {verdict} tree:{tree or self.tree()} opus covers:{covers}"
        sep = "\n" if "\nJig-" in msg else "\n\n"  # extend the existing trailer paragraph
        self.g("commit", "-q", "--amend", "-m", msg + sep + line)

    def commit_files(self, msg, **files):
        for rel, text in files.items():
            self.write(rel.replace("__", "/"), text)
        self.g("add", "-A")
        self.g("commit", "-qm", msg)

    def blocked(self, code, **kw):
        for mode in ("--turn", "--pr"):
            with self.subTest(mode=mode):
                self.assertBlocked(self.jig("check", mode, **kw), code)

    def ok(self, **kw):
        for mode in ("--turn", "--pr"):
            with self.subTest(mode=mode):
                r = self.jig("check", mode, **kw)
                self.assertEqual(r.returncode, 0, r.stderr)


class DoneNeedsEvidence(FeatureRepo):
    def test_two_slices_built_and_reviewed_in_turn(self):
        self.build(1)
        self.review("001-01")  # per-slice review during the build is advisory
        self.build(2)
        self.review("001-01,001-02")
        self.ok()  # no Jig-Teeth anywhere: feature TDD is attested

    def test_done_without_spec_trailer(self):
        self.build(1, trailer=False)
        self.blocked("NO_SUBJECT")

    def test_docs_only_done_flip_still_needs_evidence(self):
        self.build(1, trailer=False, code=False)
        self.blocked("NO_SUBJECT")

    def test_done_slice_not_named_by_any_spec_trailer(self):
        self.build(1)
        self.build(2, trailer=False)
        self.review()
        self.blocked("NO_SUBJECT")

    def test_spec_trailer_naming_no_slice(self):
        self.write("feat.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: x\n\nJig-Spec: 999-01")
        self.review("999-01")
        self.blocked("NO_SUBJECT")

    def test_missing_review(self):
        self.build(1)
        self.blocked("REVIEW_MISSING")

    def test_review_not_covering_every_done_slice(self):
        self.build(1)
        self.build(2)
        self.review("001-02")
        self.blocked("REVIEW_COVERS")

    def test_non_pass_verdict(self):
        self.build(1)
        self.review("001-01", verdict="escalate")
        self.blocked("REVIEW_VERDICT")

    def test_review_before_second_slice_is_stale(self):
        self.build(1)
        self.review("001-01,001-02")
        self.build(2)
        self.blocked("REVIEW_STALE")

    def test_ac_edit_after_review_is_stale(self):
        self.build(1)
        self.review("001-01")
        self.commit_files("docs: edit ac", **{self.slice_path(1).replace("/", "__"): SLICE.format(
            status="done", sid="001-01", name="a").replace("It works.", "It works well.")})
        self.blocked("REVIEW_STALE")

    def test_deviation_note_edit_after_review_is_not_stale(self):
        self.build(1)
        self.review("001-01")
        body = SLICE.format(status="done", sid="001-01", name="a") + "\n## Deviation log\n- note 1\n"
        self.commit_files("docs: add note", **{self.slice_path(1).replace("/", "__"): body})
        self.ok()

    def test_status_flip_after_review_is_fine(self):
        self.build(1, done=False)
        self.review("001-01")
        self.set_slice(1, "done")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: mark done\n\nJig-Spec: 001-01")
        self.ok()

    def test_slice_done_at_merge_base_is_not_rechecked(self):
        # An earlier slice landed (squashed, no trailers) before this PR branched.
        self.g("checkout", "-q", "main")
        self.set_slice(1, "done")
        self.write("feat1.py", "def f1():\n    return 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: slice 1 (squash)")
        self.root = self.sha()
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")
        # touching the already-done slice's file must not make it a new flip
        self.set_slice(1, "done", body=SLICE.format(status="done", sid="001-01", name="a").replace("works", "works fine"))
        self.build(2)
        self.review("001-02")
        self.ok()

    def test_merge_imported_done_slice_does_not_expand_review_covers(self):
        self.g("checkout", "-q", "main")
        self.set_slice(1, "done")
        self.write("feat1.py", "def f1():\n    return 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: slice 1 on main\n\nJig-Spec: 001-01")
        self.g("checkout", "-q", "fix")
        self.build(2)
        self.review("001-02")
        self.g("merge", "-q", "--no-ff", "main")
        r = self.jig("check", "--turn", env={"JIG_BASE": self.root})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_code_with_spec_trailer_but_no_review(self):
        self.build(1, done=False)
        self.blocked("REVIEW_MISSING")

    def test_untrailered_code_is_refused_even_without_a_done_flip(self):
        self.build(1, trailer=False, done=False)
        self.blocked("NO_SUBJECT")

    def test_bug_path_unchanged_by_spec_trailer_elsewhere(self):
        # Jig-Spec does not buy a bug fix out of teeth: the bug trailer still demands it.
        self.commit_files("fix: y\n\nJig-Bug: B1", **{"bugfix.py": "y = 1\n"})
        self.assertBlocked(self.jig("check", "--pr"), "TEETH_MISSING")


class ReviewedCommitKept(FeatureRepo):
    """Issue 285: a change after the review is compared with the reviewed tree, so a fresh clone must have it too."""

    def reviewed(self):
        """Slice 1 built and reviewed, the trailer added by a message-only amend. Returns the reviewed commit."""
        self.build(1, done=False)
        self.review("001-01")
        return self.sha()

    def flip(self, *commit):
        """The done flip, by default as the build skill's step 3 has it."""
        self.set_slice(1, "done")
        self.g("add", "-A")
        self.g("commit", "-q", *(commit or ("-m", "docs: 001-01 done\n\n" + self.g("log", "-1", "--format=%(trailers:only)"))))

    def in_ci(self):
        return jig(self.fresh_clone(), "check", "--pr", env={"GITHUB_BASE_REF": "main"})

    def ok_everywhere(self):
        self.ok()
        r = self.in_ci()
        self.assertEqual(r.returncode, 0, r.stderr)

    def gone_everywhere(self, reviewed):
        """Blocked in this clone, which still holds the reviewed tree, as in CI, and the block says how to fix it."""
        for r, commit in ((self.jig("check", "--turn"), reviewed), (self.jig("check", "--pr"), reviewed),
                          (self.in_ci(), "<reviewed commit>")):
            self.assertBlocked(r, "REVIEW_STALE")
            self.assertIn(f"`git merge -s ours --no-edit {commit}`", r.stderr)

    def test_flip_amended_into_the_reviewed_commit_blocks_before_the_push(self):
        reviewed = self.reviewed()
        self.flip("--amend", "--no-edit")
        self.gone_everywhere(reviewed)
        self.g("merge", "-q", "-s", "ours", "--no-edit", reviewed)  # what the block says to do
        self.ok_everywhere()

    def test_flip_in_its_own_commit_passes_everywhere(self):
        self.reviewed()
        self.flip()
        self.ok_everywhere()

    def test_rebase_after_the_review_blocks_before_the_push(self):
        reviewed = self.reviewed()
        self.flip()
        self.g("checkout", "-q", "main")
        self.commit_files("docs: elsewhere", **{"README.md": "hello\n"})
        self.g("checkout", "-q", "fix")
        self.g("rebase", "-q", "main")
        self.gone_everywhere(reviewed)

    def test_rewording_the_reviewed_commit_keeps_the_review(self):  # a new id, the same tree
        reviewed = self.reviewed()
        self.flip()
        msg = self.g("log", "-1", "--format=%B")
        reworded = self.g("commit-tree", f"{reviewed}^{{tree}}", "-p", f"{reviewed}^", "-m", "feat: reworded")
        self.g("update-ref", "refs/heads/fix", self.g("commit-tree", "HEAD^{tree}", "-p", reworded, "-m", msg))
        self.ok_everywhere()

    def test_merging_the_reviewed_commit_back_does_not_excuse_a_code_change(self):
        reviewed = self.reviewed()
        self.write("feat1.py", "def f1():\n    return 9\n")
        self.flip("--amend", "--no-edit")
        self.g("merge", "-q", "-s", "ours", "--no-edit", reviewed)
        self.blocked("REVIEW_STALE")
        self.assertNotIn("merge -s ours", self.jig("check", "--pr").stderr)  # it is back: only a new review helps

    def squash_merged(self):
        """The branch squash-merged into main, as GitHub or `git merge --squash` does; main is checked out."""
        self.jig("base", self.root)
        self.reviewed()
        self.flip()
        msg = self.g("log", "-1", "--format=%B")
        self.g("checkout", "-q", "main")
        self.g("merge", "-q", "--squash", "fix")
        self.g("commit", "-qm", msg)

    def test_squash_merged_work_is_not_asked_for_the_reviewed_commit(self):
        self.squash_merged()  # no remote here, and the base is from before the merge
        for step in (("status",), ("commit", "-q", "--allow-empty", "-m", "docs: more"), ("checkout", "-q", "-b", "next")):
            self.g(*step)
            with self.subTest(after=step):
                r = self.jig("check", "--turn")
                self.assertEqual(r.returncode, 0, r.stderr)

    def test_branch_reset_onto_its_own_squash_merge_is_told_to_move_the_base(self):
        self.squash_merged()
        self.g("checkout", "-q", "-B", "fix", "main")
        r = self.jig("check", "--turn")
        self.assertBlocked(r, "REVIEW_STALE")
        self.assertIn("If this work is already merged, run `jig base <ref it was merged into>`", r.stderr)
        self.jig("base", "main")
        self.ok()

    def test_reviewed_commit_at_the_base_is_still_on_the_branch(self):
        base = self.reviewed()
        self.flip()
        self.ok(env={"JIG_BASE": base})

    def test_reworded_commit_at_the_base_is_still_on_the_branch(self):  # outside base..HEAD, and not under its old id
        reviewed = self.reviewed()
        self.flip()
        msg = self.g("log", "-1", "--format=%B")
        reworded = self.g("commit-tree", f"{reviewed}^{{tree}}", "-p", f"{reviewed}^", "-m", "feat: reworded")
        self.g("update-ref", "refs/heads/fix", self.g("commit-tree", "HEAD^{tree}", "-p", reworded, "-m", msg))
        self.ok(env={"JIG_BASE": reworded})

    def test_a_second_review_replaces_the_first_line(self):
        self.reviewed()
        self.flip("--amend", "--no-edit")
        skill = (V3 / "plugin/skills/review/SKILL.md").read_text().splitlines()
        command = next(ln for ln in skill if ln.startswith("git ") and "--trailer" in ln)  # run as written, with no editor
        for old, new in (("<sha>", self.tree()), ("<reviewer>", "opus"), ("<ids>", "001-01")):
            command = command.replace(old, new)
        r = run(["git", *shlex.split(command)[1:]], self.dir, env={"GIT_EDITOR": "false"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.g("log", "-1", "--format=%B").count("Jig-Review:"), 1)
        self.ok_everywhere()

    def test_the_way_back_is_not_offered_for_content_removed_on_purpose(self):
        self.reviewed()
        self.flip("--amend", "--no-edit")
        self.assertIn("nothing was removed on purpose (such as a secret), put the commit back", self.jig("check", "--pr").stderr)


class Lint(FeatureRepo):
    def lint(self, *paths):
        return self.jig("lint", *paths)

    def assertRule(self, r, rule):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(rule, r.stdout + r.stderr)

    def test_well_formed_spec_passes(self):
        r = self.lint()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_nothing_to_lint_passes(self):
        self.g("checkout", "-q", "main")
        self.g("rm", "-rq", "docs/specs/001-demo")
        self.assertEqual(self.lint().returncode, 0)

    def test_bad_status_value(self):
        self.set_slice(1, "IN_PROGRESS")
        self.assertRule(self.lint(), "LINT_STATUS")

    def test_missing_status(self):
        self.set_slice(1, "x", body="---\nowner: me\n---\n\n## Slice\n\n**Acceptance Criteria:**\n\n1. a\n")
        self.assertRule(self.lint(), "LINT_STATUS")

    def test_missing_frontmatter(self):
        self.set_slice(1, "x", body="## Slice\n\n**Acceptance Criteria:**\n\n1. a\n")
        self.assertRule(self.lint(), "LINT_FRONTMATTER")

    def test_slice_without_acceptance_criteria(self):
        self.set_slice(1, "x", body="---\nstatus: ready\n---\n\n## Slice\n\nJust prose.\n")
        self.assertRule(self.lint(), "LINT_NO_ACS")

    def test_acceptance_heading_without_items(self):
        self.set_slice(1, "x", body="---\nstatus: ready\n---\n\n## Acceptance Criteria\n\nTBD\n")
        self.assertRule(self.lint(), "LINT_NO_ACS")

    def test_numbered_list_in_a_later_section_is_not_acs(self):
        self.set_slice(1, "x", body="---\nstatus: ready\n---\n\n## Acceptance Criteria\n\nTBD\n\n## DoD\n\n1. done\n")
        self.assertRule(self.lint(), "LINT_NO_ACS")

    def test_no_specs_folder_by_default_passes(self):
        self.g("rm", "-rq", "docs")
        self.assertEqual(self.lint().returncode, 0)

    def test_missing_explicit_path_is_a_finding(self):
        self.assertRule(self.lint("no/such/path"), "LINT_MISSING")

    def test_acceptance_criteria_as_heading_section_pass(self):
        self.set_slice(1, "x", body="---\nstatus: draft\n---\n\n## Acceptance Criteria\n\n1. a\n2. b\n")
        self.assertEqual(self.lint().returncode, 0)

    def test_spec_without_slices(self):
        self.write("docs/specs/002-empty/spec.md", SPEC)
        self.assertRule(self.lint(), "LINT_NO_SLICES")

    def test_names_the_file(self):
        self.set_slice(2, "bogus")
        self.assertIn("slice-02-b.md", self.lint().stdout)

    def test_explicit_path_limits_scope(self):
        self.set_slice(2, "bogus")
        self.assertEqual(self.lint(f"{self.spec_dir}/slice-01-a.md").returncode, 0)
        self.assertRule(self.lint(f"{self.spec_dir}/slice-02-b.md"), "LINT_STATUS")

    def test_duplicate_spec_number(self):
        self.write("docs/specs/1-dup/spec.md", SPEC)
        r = self.lint()
        self.assertRule(r, "LINT_DUP_NUMBER")
        self.assertIn("001-demo", r.stdout)
        self.assertIn("1-dup", r.stdout)

    def test_unnumbered_spec_dirs_are_ignored(self):
        self.write("docs/specs/notes/a.md", "x\n")
        self.write("docs/specs/archive/a.md", "x\n")
        self.assertEqual(self.lint().returncode, 0)

    def test_duplicate_adr_number_by_default_and_explicit_path(self):
        self.write("docs/decisions/adr-0007-a.md", "x\n")
        self.write("docs/decisions/adr-7-b.md", "x\n")
        for args in ((), ("docs/decisions",)):
            r = self.lint(*args)
            self.assertRule(r, "LINT_DUP_NUMBER")
            self.assertIn("adr-0007-a.md", r.stdout)
            self.assertIn("adr-7-b.md", r.stdout)

    def test_decisions_root_alone_is_checked(self):
        self.g("rm", "-rq", "docs/specs")
        self.write("docs/decisions/adr-0007-a.md", "x\n")
        self.write("docs/decisions/adr-0007-b.md", "x\n")
        self.assertRule(self.lint(), "LINT_DUP_NUMBER")

    def test_adr_reviews_subdir_is_not_a_duplicate(self):
        self.write("docs/decisions/adr-0007-a.md", "x\n")
        self.write("docs/decisions/reviews/adr-0007-frame-critique.md", "x\n")
        self.assertEqual(self.lint().returncode, 0)

    def test_distinct_adr_numbers_pass(self):
        self.write("docs/decisions/adr-0007-a.md", "x\n")
        self.write("docs/decisions/adr-0008-b.md", "x\n")
        self.assertEqual(self.lint().returncode, 0)


def snapshot(root):
    h = hashlib.sha256()
    for p in sorted(Path(root).rglob("*")):
        if p.is_file():
            h.update(str(p.relative_to(root)).encode() + p.read_bytes())
    return h.hexdigest()


class AfterDeploySlice(FeatureRepo):
    """Slice 134-01: an after-deploy check closes with no code, but not without proof."""

    def test_done_flip_without_code_needs_both_trailers(self):
        self.build(2, code=False)
        self.assertBlocked(self.jig("check", "--turn"), "REVIEW_MISSING")
        self.review("001-02")
        self.assertEqual(self.jig("check", "--turn").returncode, 0)

    def test_tracker_key_works_as_the_bug_id(self):
        self.good_fix(bug="SITES-1234", covers="SITES-1234")
        self.assertEqual(self.jig("check", "--turn").returncode, 0)


class Tag(FeatureRepo):
    def test_tag_prints_its_pairs_and_changes_nothing(self):
        before = self.g("status", "--porcelain")
        r = self.jig("tag", "task=review", "item=SITES-1234")
        self.assertEqual((r.returncode, r.stdout), (0, "jig tag: task=review item=SITES-1234\n"))
        self.assertEqual(self.g("status", "--porcelain"), before)

    def test_tag_refuses_keys_and_values_a_cost_report_could_not_read(self):
        punctuation = ("item=a;b", "item=$(x)", "item=a>b")
        for bad in ("Task=review", "taSk=review", "task", "task=", *punctuation):
            self.assertEqual(self.jig("tag", bad).returncode, 2, bad)


class Status(FeatureRepo):
    def test_prints_spec_and_slices_from_files_and_trailers(self):
        self.build(1)
        self.review("001-01")
        out = self.jig("status").stdout
        self.assertIn("001-demo", out)
        row1 = next(ln for ln in out.splitlines() if "001-01" in ln)
        row2 = next(ln for ln in out.splitlines() if "001-02" in ln)
        self.assertIn("done", row1)
        self.assertIn("spec-trailer", row1)
        self.assertIn("reviewed:pass", row1)
        self.assertIn("ready", row2)
        self.assertNotIn("reviewed", row2)

    def test_quoted_review_line_keeps_the_reviewed_mark(self):
        self.build(1)
        self.review("001-01")
        quote = "Jig-Review: pass tree:<tree> <reviewer> covers:<ids>"
        self.g("commit", "-q", "--allow-empty", "-m", f"docs: note\n\nThe template is\n{quote}\nin the skill.")
        row1 = next(ln for ln in self.jig("status").stdout.splitlines() if "001-01" in ln)
        self.assertIn("reviewed:pass", row1)

    def rows(self, *args):
        out = self.jig("status", *args).stdout.splitlines()
        return [line.split()[0] for line in out if line.startswith("  ")]

    def add_spec(self, num, **slices):
        """Commit a spec on main with slices in these statuses; bring the branch up to it."""
        self.g("checkout", "-q", "main")
        self.write(f"docs/specs/{num}-more/spec.md", SPEC)
        for key, status in slices.items():
            n = key[1:]
            text = SLICE.format(status=status, sid=f"{num}-{n}", name="x")
            self.write(f"docs/specs/{num}-more/slice-{n}-x.md", text)
        self.g("add", "-A")
        self.g("commit", "-qm", f"docs: spec {num}")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")
        self.jig("base", self.sha())

    def test_done_slices_on_the_base_are_hidden_and_counted(self):
        self.add_spec("002", s01="done", s02="done")
        self.add_spec("003", s01="done", s02="ready")
        out = self.jig("status").stdout
        self.assertNotIn("002-more", out)
        self.assertEqual(self.rows(), ["001-01", "001-02", "003-02"])
        self.assertEqual(out.splitlines()[-1], "3 done slices hidden; jig status --all")

    def test_nothing_hidden_prints_no_count(self):
        self.assertNotIn("hidden", self.jig("status").stdout)

    def test_closest_to_done_comes_first(self):
        self.add_spec("002", s01="draft", s02="ready", s03="ready", s04="ready")
        self.write("feat.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: three\n\nJig-Spec: 002-03,002-04")
        self.review("002-04")
        self.assertEqual(self.rows(), ["002-04", "002-03", "001-01", "001-02", "002-02", "002-01"])

    def test_a_failed_review_is_not_closer_to_done(self):
        self.add_spec("002", s01="ready", s02="ready")
        self.write("feat.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: two\n\nJig-Spec: 002-01,002-02")
        self.review("002-02", verdict="fail")
        self.assertEqual(self.rows()[:2], ["002-01", "002-02"])

    def test_slice_finished_on_this_branch_stays_listed(self):
        self.build(1)
        self.review("001-01")
        self.assertEqual(self.rows(), ["001-01", "001-02"])

    def test_all_prints_everything_in_number_order(self):
        self.add_spec("002", s01="done", s02="ready")
        out = self.jig("status", "--all").stdout
        self.assertEqual(self.rows("--all"), ["001-01", "001-02", "002-01", "002-02"])
        self.assertLess(out.index("001-demo"), out.index("002-more"))
        self.assertNotIn("hidden", out)

    def test_a_new_spec_without_slices_is_listed(self):
        self.write("docs/specs/002-new/spec.md", SPEC.replace("ready", "draft"))
        self.assertIn("  no slices yet  draft  (002-new)", self.jig("status").stdout.splitlines())

    def test_nothing_open_says_so(self):
        self.g("rm", "-rq", "docs/specs/001-demo")
        self.write("docs/specs/002-old/spec.md", SPEC.replace("ready", "done"))
        self.assertEqual(self.jig("status").stdout, "nothing open\n")

    def test_everything_done(self):
        self.g("checkout", "-q", "main")
        self.g("rm", "-rq", "docs/specs/001-demo")
        self.add_spec("002", s01="done")
        r = self.jig("status")
        self.assertEqual((r.returncode, r.stdout), (0, "1 done slice hidden; jig status --all\n"))

    def test_writes_nothing(self):
        self.build(1)
        self.review("001-01")
        before = (snapshot(self.dir), self.g("for-each-ref"), self.g("status", "--porcelain"))
        self.assertEqual(self.jig("status").returncode, 0)
        self.assertEqual(before, (snapshot(self.dir), self.g("for-each-ref"), self.g("status", "--porcelain")))

    def test_no_specs(self):
        self.g("checkout", "-q", "main")
        self.g("rm", "-rq", "docs/specs/001-demo")
        r = self.jig("status")
        self.assertEqual(r.returncode, 0)
        self.assertIn("no specs", r.stdout)


class Shipped(unittest.TestCase):
    SKILLS = ("spec", "build", "review", "fix", "decide")

    def skill(self, name):
        return V3 / "plugin" / "skills" / name / "SKILL.md"

    def test_skills_exist_short_and_discoverable(self):
        for name in self.SKILLS:
            with self.subTest(skill=name):
                text = self.skill(name).read_text()
                self.assertLessEqual(len(text.splitlines()), 150)
                head = text.split("---")[1]
                self.assertIn(f"name: {name}", head)
                self.assertIn("description:", head)

    def test_index_names_every_skill_and_the_feature_trailers(self):
        index = (V3 / "plugin" / "index.md").read_text()
        for name in self.SKILLS:
            with self.subTest(skill=name):
                self.assertIn(f"`{name}` skill", index)
        for token in ("Jig-Spec:", "Jig-Review:", "<jig> lint", "<jig> status", "<jig> where"):
            self.assertIn(token, index)

    def test_review_skill_records_the_trailer_and_uses_the_host_reviewer(self):
        text = self.skill("review").read_text()
        self.assertIn("Jig-Review:", text)
        self.assertIn("code-review", text)

    def test_header_lists_up_to_date_branches_as_item_4(self):
        head = (V3 / "ci" / "jig-check.yml").read_text().split("name: jig-check")[0]
        self.assertRegex(head, r"\(4\) \"Require branches to be up to date before merging\"")

    def test_ci_template_lints_specs(self):
        self.assertIn("bin/jig\" lint", (V3 / "ci" / "jig-check.yml").read_text())

    def test_where_prints_the_installed_command_path(self):
        r = subprocess.run([sys.executable, str(V3 / "plugin" / "bin" / "jig"), "where"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertRegex(r.stdout.strip(), r"^python3 .+/bin/jig$")


class AlreadyDoneAtBaseTip(FeatureRepo):
    """Slice 133-06: a PR may not flip a slice the base branch already has `done`."""

    def base_marks_done(self, n):
        self.g("checkout", "-q", "main")
        self.set_slice(n, "done")
        self.g("add", "-A")
        self.g("commit", "-qm", f"feat: slice {n} landed")
        self.g("checkout", "-q", "fix")

    def pr(self, mode="--pr"):
        return self.jig("check", mode, "--base-ref", "main")

    def test_base_tip_done_after_fork_blocks(self):
        self.build(1)
        self.review("001-01")
        self.base_marks_done(1)
        r = self.pr()
        self.assertBlocked(r, "SLICE_ALREADY_DONE")
        self.assertIn("001-01", r.stderr)

    def test_base_tip_not_done_does_not_block(self):
        self.build(1)
        self.review("001-01")
        self.base_marks_done(2)
        self.assertEqual(self.pr().returncode, 0)

    def test_turn_mode_skips_the_check(self):
        self.build(1)
        self.review("001-01")
        self.base_marks_done(1)
        self.assertEqual(self.pr("--turn").returncode, 0)

    def test_update_branch_merge_does_not_clear_the_gate(self):
        self.build(1)
        self.review("001-01")
        self.base_marks_done(1)
        self.g("merge", "-q", "main", "-m", "Merge branch main")
        self.assertEqual(self.sha("main"), self.g("merge-base", "main", "HEAD"))
        r = self.pr()
        self.assertBlocked(r, "SLICE_ALREADY_DONE")
        self.assertIn("rebase", r.stderr)

    def test_branch_continued_after_its_own_squash_merge_blocks(self):
        self.build(1)
        self.review("001-01")
        self.base_marks_done(1)  # the squash commit on main
        self.write("more.py", "y = 2\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "feat: more\n\nJig-Spec: 001-02")
        r = self.pr()
        self.assertBlocked(r, "SLICE_ALREADY_DONE")
        self.assertIn("fresh branch", r.stderr)


class DecideSkill(unittest.TestCase):
    """Slice 133-09: the decide skill's contract, as prose the agent follows."""

    def setUp(self):
        self.text = (V3 / "plugin" / "skills" / "decide" / "SKILL.md").read_text()

    def test_adr_shape_and_path(self):
        self.assertIn("docs/decisions/adr-NNNN-<slug>.md", self.text)
        for section in ("Status", "Context", "Options considered", "Decision", "Consequences", "Assumptions"):
            self.assertIn(f"## {section}", self.text)

    def test_frame_critique_is_prose_not_a_gate(self):
        low = self.text.lower()
        self.assertIn("frame", low)
        self.assertIn("fresh reviewer", low)
        self.assertIn("no gate", low)

    def test_light_decisions_and_supersede(self):
        self.assertIn("docs/decisions/lightweight-decisions.md", self.text)
        self.assertIn("**Decision:**", self.text)
        self.assertIn("Supersedes", self.text)
        self.assertIn("Superseded by", self.text)
        self.assertIn("status:", self.text)
        self.assertIn("change **both** the frontmatter `status:`", self.text)
        self.assertIn("At least two options", self.text)

    def test_no_generated_index_and_lint_catches_duplicates(self):
        self.assertIn("docs/decisions/README.md", self.text)
        self.assertIn("by hand", self.text)
        self.assertIn("jig> lint", self.text)


if __name__ == "__main__":
    unittest.main()
