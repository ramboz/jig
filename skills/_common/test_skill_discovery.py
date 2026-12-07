"""Tests for `_common/skill_discovery.py` — spec 096-02 (ADR-0040 D2).
Hermetic: every scope root is injected under a tmp dir; no test reads the
developer's real `~/.claude` or `~/.agents`.
"""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from _common import skill_discovery as sd


def _skill(root: Path, name: str, *, desc: str = "d") -> Path:
    d = root / name
    d.mkdir(parents=True, exist_ok=True)
    md = d / "SKILL.md"
    md.write_text(f"---\nname: {name}\ndescription: {desc}\n---\n# {name}\n")
    return md


class ResolveSkillPathTest(unittest.TestCase):
    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.home = self.root / "home"
        self.proj = self.root / "proj"
        self.proj_skills = self.proj / ".claude" / "skills"
        self.user_skills = self.home / ".claude" / "skills"
        self.admin = self.root / "admin"

    def tearDown(self):
        self._tmp.cleanup()

    def _resolve(self, name, **kw):
        return sd.resolve_skill_path(
            name, host=sd.CLAUDE, project_dir=self.proj, home=self.home,
            admin_roots=[self.admin], **kw
        )

    # -- AC1: resolution across scopes, precedence, conservatism ----------
    def test_resolves_user_scope(self):
        md = _skill(self.user_skills, "review-pr-deep")
        self.assertEqual(self._resolve("review-pr-deep"), str(md))

    def test_resolves_project_scope(self):
        md = _skill(self.proj_skills, "team-review")
        self.assertEqual(self._resolve("team-review"), str(md))

    def test_resolves_admin_scope(self):
        md = _skill(self.admin, "org-review")
        self.assertEqual(self._resolve("org-review"), str(md))

    def test_project_scope_wins_over_user(self):
        proj_md = _skill(self.proj_skills, "dup")
        _skill(self.user_skills, "dup")
        self.assertEqual(self._resolve("dup"), str(proj_md),
                         "most-specific (project) scope must win")

    def test_returns_none_when_unresolvable(self):
        self.assertIsNone(self._resolve("nonexistent"))

    def test_skill_dir_without_skill_md_skipped(self):
        (self.user_skills / "empty").mkdir(parents=True)
        self.assertIsNone(self._resolve("empty"))

    def test_missing_scope_root_is_skipped_not_an_error(self):
        # No scope dirs exist at all → None, no raise.
        self.assertIsNone(self._resolve("anything"))

    def test_honors_injected_home(self):
        md = _skill(self.user_skills, "scoped")
        # Resolution used self.home (injected), not the real ~/.claude.
        self.assertEqual(self._resolve("scoped"), str(md))

    # -- Codex host --------------------------------------------------------
    def test_codex_scopes(self):
        codex_user = self.home / ".agents" / "skills"
        md = _skill(codex_user, "cdx-review")
        got = sd.resolve_skill_path(
            "cdx-review", host=sd.CODEX, project_dir=self.proj,
            home=self.home, admin_roots=[]
        )
        self.assertEqual(got, str(md))

    def test_etc_codex_absent_skipped_silently(self):
        # Default Codex admin root /etc/codex/skills almost never exists; a
        # miss there must not raise.
        got = sd.resolve_skill_path(
            "nope", host=sd.CODEX, project_dir=self.proj, home=self.home
        )
        self.assertIsNone(got)

    # -- AC3 / AC5: jig-baseline exclusion in discovery mode --------------
    def test_jig_prefixed_project_dir_excluded_in_discovery(self):
        _skill(self.proj_skills, "jig-pr-review")
        self.assertIsNone(
            self._resolve("jig-pr-review", exclude_jig_baselines=True)
        )

    def test_jig_prefixed_still_resolvable_without_exclusion(self):
        # AC7: config mode (default) does NOT exclude — explicit config wins.
        md = _skill(self.proj_skills, "jig-pr-review")
        self.assertEqual(self._resolve("jig-pr-review"), str(md))

    def test_genuine_richer_not_excluded(self):
        md = _skill(self.proj_skills, "review-pr-deep")
        self.assertEqual(
            self._resolve("review-pr-deep", exclude_jig_baselines=True),
            str(md),
        )

    def test_symlinked_skill_dir_resolved(self):
        # The documented unblock for the reported bug is `ln -s`; a symlinked
        # skill dir must resolve through (is_file follows symlinks).
        _skill(self.user_skills, "real-skill")
        link = self.user_skills / "linked-skill"
        try:
            link.symlink_to(self.user_skills / "real-skill")
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unsupported on this platform")
        self.assertEqual(
            self._resolve("linked-skill"),
            str(link / "SKILL.md"),
        )

    def test_project_scope_under_jig_named_root_resolves_in_discovery(self):
        # End-to-end: a genuine richer skill at project scope whose project_dir
        # path contains a `jig` segment is NOT excluded (the anchoring fix).
        jig_named_proj = self.root / "misc" / "jig" / "checkout"
        pskills = jig_named_proj / ".claude" / "skills"
        md = _skill(pskills, "review-pr-deep")
        got = sd.resolve_skill_path(
            "review-pr-deep", host=sd.CLAUDE, project_dir=jig_named_proj,
            home=self.home, admin_roots=[], exclude_jig_baselines=True,
        )
        self.assertEqual(got, str(md))

    def test_plugin_scope_jig_skill_excluded_in_discovery(self):
        # A jig plugin-scope baseline (unprefixed skill dir under a `jig`
        # plugin segment) is excluded by the path test.
        plugin_admin = self.root / "plugins" / "jig" / "skills"
        _skill(plugin_admin, "pr-review")
        got = sd.resolve_skill_path(
            "pr-review", host=sd.CLAUDE, project_dir=self.proj,
            home=self.home, admin_roots=[plugin_admin],
            exclude_jig_baselines=True,
        )
        self.assertIsNone(got)


class DefaultAdminRootsTest(unittest.TestCase):
    def test_globs_plugin_skills_dirs(self):
        with TemporaryDirectory() as td:
            home = Path(td) / "home"
            p = home / ".claude" / "plugins" / "cache" / "jig" / "jig" / \
                "2.5.0" / "skills"
            p.mkdir(parents=True)
            roots = sd._default_claude_admin_roots(home)
            self.assertIn(p, roots)

    def test_absent_plugins_dir_yields_empty(self):
        with TemporaryDirectory() as td:
            self.assertEqual(
                sd._default_claude_admin_roots(Path(td) / "home"), []
            )


class IsJigBaselinePathTest(unittest.TestCase):
    def test_prefixed_project_dir(self):
        self.assertTrue(
            sd.is_jig_baseline_path(
                Path("/x/proj/.claude/skills/jig-arch-review/SKILL.md")
            )
        )

    def test_jig_plugin_segment(self):
        self.assertTrue(
            sd.is_jig_baseline_path(
                Path("/h/.claude/plugins/cache/jig/jig/2.5.0/skills/"
                     "pr-review/SKILL.md")
            )
        )

    def test_genuine_richer_not_baseline(self):
        self.assertFalse(
            sd.is_jig_baseline_path(
                Path("/x/proj/.claude/skills/review-pr-deep/SKILL.md")
            )
        )

    def test_jig_named_ancestor_without_plugins_not_baseline(self):
        # A genuine richer skill at project scope inside a `jig`-named path
        # (jig's own repo while dogfooding, or a checkout under .../misc/jig/...)
        # must NOT be misclassified — the admin test is anchored to `plugins/`.
        self.assertFalse(
            sd.is_jig_baseline_path(
                Path("/Users/x/Projects/misc/jig/.claude/skills/"
                     "review-pr-deep/SKILL.md")
            )
        )
        self.assertFalse(
            sd.is_jig_baseline_path(
                Path("/w/.claude/worktrees/spec-096-jig-x/.claude/skills/"
                     "team-review/SKILL.md")
            )
        )

    def test_jig_before_plugins_not_matched(self):
        # `jig` appearing BEFORE the plugins segment is not a plugin baseline.
        self.assertFalse(
            sd.is_jig_baseline_path(
                Path("/home/jig/x/plugins/other/skills/review/SKILL.md")
            )
        )

    def test_user_scope_named_pr_review_not_baseline(self):
        # A user's own skill literally named `pr-review` at user scope is NOT a
        # jig baseline (no jig- prefix, no jig plugin segment).
        self.assertFalse(
            sd.is_jig_baseline_path(
                Path("/h/.claude/skills/pr-review/SKILL.md")
            )
        )


class ParseSkillFrontmatterTest(unittest.TestCase):
    def test_plain(self):
        got = sd.parse_skill_frontmatter(
            "---\nname: pr-review\ndescription: Team baseline\n---\nbody"
        )
        self.assertEqual(got, {"name": "pr-review",
                               "description": "Team baseline"})

    def test_folded_scalar(self):
        got = sd.parse_skill_frontmatter(
            "---\nname: x\ndescription: >\n  line one\n  line two\n---\n"
        )
        self.assertEqual(got["description"], "line one line two")

    def test_literal_scalar(self):
        got = sd.parse_skill_frontmatter(
            "---\nname: x\ndescription: |\n  a\n  b\n---\n"
        )
        self.assertEqual(got["description"], "a\nb")

    def test_quoted_value_unquoted(self):
        got = sd.parse_skill_frontmatter('---\nname: "quoted"\n---\n')
        self.assertEqual(got["name"], "quoted")

    def test_absent_frontmatter_returns_none(self):
        self.assertIsNone(sd.parse_skill_frontmatter("no frontmatter"))

    def test_missing_keys_simply_absent(self):
        got = sd.parse_skill_frontmatter("---\nother: 1\n---\n")
        self.assertNotIn("name", got)
        self.assertNotIn("description", got)

    def test_malformed_body_never_raises(self):
        # Weird but non-crashing content.
        got = sd.parse_skill_frontmatter("---\n: : :\nname: ok\n---\n")
        self.assertEqual(got.get("name"), "ok")


class EnumerateCandidatesTest(unittest.TestCase):
    """Spec 096-03 AC1: tiered candidate enumeration (recall, not precision)."""

    def setUp(self):
        self._tmp = TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.home = self.root / "home"
        self.proj = self.root / "proj"
        self.user = self.home / ".claude" / "skills"

    def tearDown(self):
        self._tmp.cleanup()

    def _mk(self, name, desc, *, root=None):
        root = root or self.user
        d = root / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {desc}\n---\n")

    def _enum(self, category):
        return sd.enumerate_candidates(
            category, project_dir=self.proj, home=self.home, admin_roots=[])

    def test_originating_bug_richer_under_nonmatching_name_enumerated(self):
        # DoD regression: a richer skill installed at user scope under a
        # non-matching name is enumerated + appears in a printed tier.
        self._mk("review-pr-deep",
                 "Deep, blocking-focused PR review with security checks")
        cands = {c["name"]: c["tier"] for c in self._enum("pr_review")}
        self.assertIn("review-pr-deep", cands)
        self.assertEqual(cands["review-pr-deep"], "high-confidence")

    def test_spike_false_positive_lands_in_speculative(self):
        # DoD regression: a briefing that mentions "stage draft PR reviews"
        # lands in SPECULATIVE, not high-confidence, and is never auto-selected.
        self._mk("morning-github",
                 "GitHub briefing sub-agent — gather notifications, stage "
                 "draft PR reviews via the pending review API")
        cands = {c["name"]: c["tier"] for c in self._enum("pr_review")}
        self.assertEqual(cands.get("morning-github"), "speculative")

    def test_baselines_excluded(self):
        # a jig baseline at project scope is never a candidate
        self._mk("jig-pr-review", "Team baseline PR review",
                 root=self.proj / ".claude" / "skills")
        names = {c["name"] for c in self._enum("pr_review")}
        self.assertNotIn("pr-review", names)
        self.assertNotIn("jig-pr-review", names)

    def test_over_offers_into_speculative_recall(self):
        # recall-oriented: an unrelated skill is still enumerated (speculative)
        self._mk("weather", "Tells you the weather")
        cands = {c["name"]: c["tier"] for c in self._enum("pr_review")}
        self.assertEqual(cands.get("weather"), "speculative")

    def test_deterministic_order_high_confidence_first(self):
        self._mk("zzz-arch", "architecture review of RFCs and design docs")
        self._mk("aaa-other", "unrelated tool")
        order = [c["name"] for c in self._enum("arch_review")]
        # high-confidence (zzz-arch) sorts before speculative (aaa-other)
        self.assertEqual(order[0], "zzz-arch")

    def test_dedup_most_specific_scope_wins(self):
        self._mk("dup", "PR review at user scope")
        self._mk("dup", "PR review at project scope",
                 root=self.proj / ".claude" / "skills")
        cands = [c for c in self._enum("pr_review") if c["name"] == "dup"]
        self.assertEqual(len(cands), 1)
        self.assertIn("project scope", cands[0]["description"])

    def test_unknown_category_raises(self):
        with self.assertRaises(ValueError):
            sd.enumerate_candidates("security_review", project_dir=self.proj,
                                    home=self.home, admin_roots=[])

    def test_high_confidence_carries_description_speculative_via_format(self):
        self._mk("team-arch", "architecture review of designs")
        hi = [c for c in self._enum("arch_review")
              if c["tier"] == "high-confidence"][0]
        self.assertTrue(hi["description"])


class Bug045TieringTest(unittest.TestCase):
    """Bug 045: sentence-scoped, negation-aware, word-bounded tiering."""

    def _hc(self, desc, category="pr_review"):
        return sd._classify_for_category(desc, category)

    def test_marker_outside_the_trigger_sentence_does_not_demote(self):
        self.assertTrue(self._hc(
            "Multi-perspective code review for GitHub pull requests. Also "
            "answers questions about the PR review inbox."))

    def test_marker_in_the_headline_still_demotes(self):
        self.assertFalse(self._hc(
            "Morning GitHub briefing. Performs code review triage of new PRs."))

    def test_marker_in_the_trigger_sentence_demotes(self):
        self.assertFalse(self._hc(
            "GitHub helper. Stages draft PR reviews for the daily digest."))

    def test_negated_sentences_are_not_triggers(self):
        for desc in (
            "Build a prompt. Do not use for ad-hoc code review.",
            "Run a loop. \"code review\" — out of scope.",
            "Score code. \"code review\" — that's a separate workflow.",
            "Run a loop. The judge is not a PR reviewer.",
            "Lint things. Don't use it for diff review.",
        ):
            with self.subTest(desc=desc):
                self.assertFalse(self._hc(desc))

    def test_bullets_under_a_negated_header_are_negated(self):
        for bullet in ("-", "*", "•", "1.", "2)"):
            with self.subTest(bullet=bullet):
                desc = (f"Score a target.\nDo NOT fire on:\n{bullet} \"run my "
                        f"tests\"\n{bullet} \"code review\"\nUse it for oracle "
                        f"scores.")
                self.assertFalse(self._hc(desc))

    def test_contrast_and_unrelated_negations_keep_the_trigger(self):
        # A forward cue negates only what follows it, and only a negated
        # *use* verb is a cue (review findings on bug 045).
        for desc in (
            "Deep PR review so you don't merge regressions.",
            "Code review for diffs, not for docs.",
            "Use for code review of PRs, not for architecture docs.",
            "Code review that does not modify files.",
            "Checks whether or not a PR is ready, then runs a code review.",
        ):
            with self.subTest(desc=desc):
                self.assertTrue(self._hc(desc))

    def test_more_negation_forms(self):
        for desc in (
            "Lint things. Never use it for code review.",
            "Lint things. Doesn’t handle code review.",
            "Lint things. Not meant for code review.",
            "Lint things. Do not use for: PR review; code review; diffs.",
            "Lint things. Do not use for other reviews, e.g. code review.",
            "Lint things. Do not use this for ad-hoc\ncode review.",
        ):
            with self.subTest(desc=desc):
                self.assertFalse(self._hc(desc))

    def test_whole_clause_cue_header_negates_its_bullets(self):
        for header in ("Out of scope:", "Not in scope:"):
            with self.subTest(header=header):
                self.assertFalse(self._hc(
                    f"Score a target.\n{header}\n- \"code review\"\n"))

    def test_whole_clause_cue_keeps_the_other_clauses(self):
        self.assertTrue(self._hc(
            "Code review for PRs; style nits are out of scope."))

    def test_unbulleted_item_under_a_negated_header_stays_negated(self):
        self.assertFalse(self._hc(
            "Score a target.\nDo NOT fire on:\n\"review my PR\" / "
            "\"code review\"\n"))

    def test_use_verb_cue_needs_the_whole_verb(self):
        # "user", "coverage", "runtime" are not negated use verbs.
        for desc in ("Does not need user setup; code review for PRs.",
                     "Does not track coverage; code review for PRs.",
                     "Does not change runtime; code review for PRs."):
            with self.subTest(desc=desc):
                self.assertTrue(self._hc(desc))

    def test_prose_after_a_blank_line_does_not_join_the_last_bullet(self):
        md = ("---\nname: gate\ndescription: |\n  Score a target.\n"
              "  Do NOT fire on:\n  - lint this\n\n"
              "  Use it for code review too.\n---\n")
        desc = sd.parse_skill_frontmatter(md)["description"]
        self.assertIn("\n\n", desc)
        self.assertTrue(self._hc(desc))

    def test_marker_elsewhere_demotes_when_the_headline_names_no_trigger(self):
        self.assertFalse(self._hc(
            "Your GitHub day at a glance. Collects open PRs into a daily "
            "digest. Flags PRs awaiting your code review."))

    def test_longer_trigger_forms_match(self):
        self.assertTrue(self._hc(
            "Reviews design documents before build.", "arch_review"))
        self.assertTrue(self._hc(
            "Reviews design documentation for gaps.", "arch_review"))
        self.assertTrue(self._hc("Review changesets for regressions."))

    def test_bullets_under_an_affirmative_header_count(self):
        desc = "Reviews changes.\nFire this skill on:\n- \"code review\"\n"
        self.assertTrue(self._hc(desc))

    def test_word_boundary_and_suffixes(self):
        self.assertFalse(self._hc("Check: review this prompt before a run."))
        self.assertTrue(self._hc("Review this PR and flag blockers."))
        self.assertTrue(self._hc("Writes PR reviews with inline comments."))
        self.assertTrue(self._hc("A careful code reviewer for Python."))

    def test_affirmative_mention_beside_a_negated_one_still_counts(self):
        self.assertTrue(self._hc(
            "Deep code review of a diff. Do not use for architecture docs."))


class Bug045PluginExclusionTest(unittest.TestCase):
    """Bug 045: jig copies under suffixed plugin dirs and anything under
    `plugins/.trash/` are never offered as candidates."""

    def test_suffixed_jig_plugin_dir_is_baseline(self):
        for seg in ("jig~g2", "jig~g4"):
            with self.subTest(seg=seg):
                self.assertTrue(sd.is_jig_baseline_path(
                    Path("/h/.claude/plugins/synced/s1") / seg / "skills"
                    / "pr-review" / "SKILL.md"))

    def test_jig_prefixed_non_jig_plugin_is_not_baseline(self):
        # `jigsaw` is someone else's plugin, not a jig copy.
        self.assertFalse(sd.is_jig_baseline_path(
            Path("/h/.claude/plugins/cache/m/jigsaw/1.0/skills/pr-review/SKILL.md")))

    def test_trash_roots_skipped(self):
        with TemporaryDirectory() as td:
            home = Path(td) / "home"
            base = home / ".claude" / "plugins"
            live = base / "cache" / "m" / "tool" / "1.0" / "skills"
            trashed = base / ".trash" / "123-abc" / "tool" / "skills"
            live.mkdir(parents=True)
            trashed.mkdir(parents=True)
            roots = sd._default_claude_admin_roots(home)
            self.assertIn(live, roots)
            self.assertNotIn(trashed, roots)


class ScaffoldExclusionInvariantTest(unittest.TestCase):
    """AC3's load-bearing invariant, tested against the REAL scaffold writer:
    every project-scope skill dir a jig scaffold writes that carries a
    `SKILL.md` is `jig-` prefixed, and every UNprefixed dir it writes carries
    no `SKILL.md`. This is what lets `is_jig_baseline_path`'s prefix test
    cleanly separate jig baselines from genuine richer skills."""

    def test_scaffolded_skill_dirs_prefixed_or_have_no_skill_md(self):
        import sys
        repo_root = Path(__file__).resolve().parents[2]
        sys.path.insert(0, str(repo_root / "skills" / "scaffold-init"))
        import scaffold  # noqa: E402
        with TemporaryDirectory() as td:
            target = Path(td) / "target"
            target.mkdir()
            scaffold._copy_skills_and_agents(repo_root, target)
            skills_dst = target / ".claude" / "skills"
            self.assertTrue(skills_dst.is_dir(), "scaffold wrote no skills")
            offenders = []
            for d in sorted(skills_dst.iterdir()):
                if not d.is_dir():
                    continue
                has_skill_md = (d / "SKILL.md").is_file()
                if has_skill_md and not d.name.startswith("jig-"):
                    offenders.append(d.name)
            self.assertEqual(
                offenders, [],
                "unprefixed project-scope skill dir(s) carry a SKILL.md — "
                f"the jig- exclusion invariant is broken: {offenders}",
            )
            # And every jig baseline the scaffold wrote IS excluded by the
            # discovery predicate (end-to-end).
            for d in sorted(skills_dst.iterdir()):
                md = d / "SKILL.md"
                if md.is_file():
                    self.assertTrue(
                        sd.is_jig_baseline_path(md),
                        f"scaffolded baseline {d.name} not excluded",
                    )


if __name__ == "__main__":
    unittest.main()
