"""
AC verification tests for slice 004-01 (review-helper).

Run from the repo root:
    python3 skills/independent-review/test_review.py
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
REVIEW = REPO_ROOT / "skills" / "independent-review" / "review.py"
SKILL_MD = REPO_ROOT / "skills" / "independent-review" / "SKILL.md"


def run_review(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    env["CLAUDE_PLUGIN_ROOT"] = str(REPO_ROOT)
    argv = list(args)
    # Spec 096-03 AC3: `--richer-skill` is required on the three extensible
    # passes. Pre-096 tests exercise baseline / prompt-structure behavior, so
    # default them to the CI-reproducible baseline path (`--richer-skill none
    # --non-interactive`) unless the test supplies its own selection args.
    if (argv and argv[0] in ("pr-review", "arch-review", "code-health")
            and "--richer-skill" not in argv):
        argv += ["--richer-skill", "none", "--non-interactive"]
    return subprocess.run(
        [sys.executable, str(REVIEW), *argv],
        capture_output=True, text=True, env=env,
        cwd=str(cwd) if cwd else None,
    )


def write_synthetic_spec(path: Path, slice_name: str, status: str = "IN_PROGRESS") -> None:
    path.write_text(
        "---\nstatus: DRAFT\n---\n\n"
        "# Spec X\n\n"
        f"## Slice {slice_name}\n\n"
        f"**STATUS: {status}**\n\n"
        "**Goal:** placeholder.\n\n"
        "**Acceptance Criteria:**\n"
        "1. Thing one happens.\n"
        "2. Thing two happens.\n\n"
        "### Deviation log (after reconciliation)\n\n"
        "Some claims about what changed.\n"
    )


# Spec 097-02 / issue #124 instance 2, question 4 — the stable anchor of the
# vacuous-test question both code-review prompts must pose. Asserting a phrase,
# not a runtime gate: a reviewer subagent reads and applies it (see the
# no-lexical-marker-gates note). Always matched against `normalize_ws()` output
# so line-wrapping in the source prompt block can't make the assertion vacuous.
#
# In slice 101-01 four tests were found to pass with the feature removed, and
# the reconciliation reviewer caught the last one essentially by asking this
# question. Making it an explicit prompt line front-loads the catch onto the
# always-on compliance and craft passes instead of a late round.
VACUOUS_TEST_ANCHOR = "would it still pass if the feature under test were deleted"


def normalize_ws(text: str) -> str:
    """Collapse all runs of whitespace to single spaces."""
    return " ".join(text.split())


class ImplementationPromptTests(unittest.TestCase):
    """`review.py implementation <spec> <slice> <deliverable>...` shape."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="jig-rev-")
        self.spec = Path(self.tmpdir) / "spec.md"
        write_synthetic_spec(self.spec, "001-01 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _prompt(self, *extra_args: str):
        result = run_review("implementation", str(self.spec), "001-01",
                            "skills/foo/foo.py", "skills/foo/test_foo.py", *extra_args)
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        return result.stdout

    def test_includes_standard_preamble(self):
        prompt = self._prompt()
        self.assertIn("You are an independent reviewer", prompt)
        self.assertIn("seeing this work for the first time", prompt)

    def test_includes_spec_path(self):
        prompt = self._prompt()
        self.assertIn(str(self.spec), prompt)

    def test_includes_slice_fragment(self):
        prompt = self._prompt()
        # The slice fragment or its full label should be present
        self.assertIn("001-01", prompt)

    def test_lists_deliverable_paths(self):
        prompt = self._prompt()
        self.assertIn("skills/foo/foo.py", prompt)
        self.assertIn("skills/foo/test_foo.py", prompt)

    def test_includes_dont_refer_to_prior(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"(?i)not.+refer.+prior|prior.+reasoning")

    def test_includes_no_soften_directive(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"(?i)soften.+feedback|not\s+soften")

    def test_includes_no_file_writes_directive(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"(?i)do not\s+(?:write|modify|edit).+files?|read-only")

    def test_includes_no_memory_writes_directive(self):
        prompt = self._prompt()
        # Must explicitly call out docs/memory/ — reviewer never defines glossary
        self.assertIn("docs/memory", prompt)

    def test_includes_output_format(self):
        prompt = self._prompt()
        # All four output sections must be present
        for marker in ("VERDICT", "REASONING", "SPECIFIC ISSUES", "RECONCILIATION NOTES"):
            self.assertIn(marker, prompt, f"missing output marker: {marker}")

    def test_includes_verdict_options(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"pass\s*\|\s*fail\s*\|\s*needs-changes")

    # Spec 097-02 AC #2 — the compliance prompt poses the vacuous-test question.
    def test_asks_vacuous_test_question(self):
        prompt = self._prompt()
        self.assertIn(
            VACUOUS_TEST_ANCHOR, normalize_ws(prompt),
            "implementation prompt must ask whether each test would still pass "
            "if the feature under test were deleted (spec 097-02 AC #2)",
        )


class InvestigationGuidanceTests(unittest.TestCase):
    """Spec 087-01: narrow-first, deliverable-anchored investigation guidance
    is present in the CODE-review prompts and absent from the PROSE/framing
    prompts (task-shaped, not blanket)."""

    # Stable distinctive marker for the investigation-discipline block.
    HEADING = "How to investigate (read efficiently)"

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="jig-rev-invest-"))
        self.spec = self.tmpdir / "spec.md"
        write_synthetic_spec(self.spec, "001-01 alpha")
        self.bug = self.tmpdir / "docs" / "bugs" / "001-x.md"
        self.bug.parent.mkdir(parents=True)
        self.bug.write_text(
            "---\nstatus: FIXING\nsecurity_surface: false\n---\n\n"
            "# Bug 001\n\n## Symptom\n\nx\n"
        )
        self.summary = self.tmpdir / "health.txt"
        self.summary.write_text("duplication: 0\ncomplexity: ok\n")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _prompt(self, mode, *extra):
        result = run_review(mode, str(self.spec), "001-01",
                            "skills/foo/foo.py", *extra)
        self.assertEqual(result.returncode, 0, f"{mode} stderr: {result.stderr}")
        return result.stdout

    # --- AC1: compliance prompt carries the block + the five narrow-first moves
    def test_implementation_includes_investigation_block(self):
        prompt = self._prompt("implementation")
        self.assertIn(self.HEADING, prompt)
        self.assertRegex(prompt, r"(?i)anchor")
        self.assertRegex(prompt, r"(?i)locate before you read|Grep/Glob")
        self.assertRegex(prompt, r"(?i)batch")
        self.assertRegex(prompt, r"(?i)focused ranges")
        self.assertRegex(prompt, r"(?i)simpler query|retry")

    # --- AC2: every other code-review pass carries the block
    def test_pr_review_includes_investigation_block(self):
        self.assertIn(self.HEADING, self._prompt("pr-review"))

    def test_arch_review_includes_investigation_block(self):
        self.assertIn(self.HEADING, self._prompt("arch-review"))

    def test_code_health_includes_investigation_block(self):
        self.assertIn(self.HEADING,
                      self._prompt("code-health", "--summary-file", str(self.summary)))

    def test_bug_review_includes_investigation_block(self):
        result = run_review("bug-review", str(self.bug), "skills/foo/foo.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(self.HEADING, result.stdout)

    # --- AC3: prose/framing passes do NOT carry the block
    def test_reconciliation_excludes_investigation_block(self):
        result = run_review("reconciliation", str(self.spec), "001-01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(self.HEADING, result.stdout)

    def test_frame_critique_excludes_investigation_block(self):
        self.assertNotIn(self.HEADING, self._prompt("frame-critique"))

    def test_design_review_excludes_investigation_block(self):
        self.assertNotIn(self.HEADING, self._prompt("design-review"))


class ReviewerAgentInvestigationTests(unittest.TestCase):
    """Spec 087-01 AC4: the standing reviewer agent definition carries an
    equivalent investigation-efficiency section."""

    def test_reviewer_agent_has_investigation_section(self):
        text = (REPO_ROOT / "agents" / "reviewer.md").read_text(encoding="utf-8")
        self.assertRegex(text, r"(?i)how to investigate")
        self.assertRegex(text, r"(?i)focused ranges|locate before you read")


class Bug033FrameCritiqueGroundingAwareTests(unittest.TestCase):
    """Bug 033 (issue #199): the frame-critique pass false-positives a blocking
    `needs-changes` on assumptions that ARE grounded — just grounded in a linked
    accepted ADR or out-of-band context the pre-implementation reviewer can't see
    from the artifact. The fix makes the adversarial depth *grounding-aware*
    (reconcile before block; separate wrong from under-documented; no
    absence-claim without a citation) WITHOUT weakening the attack (ADR-0020),
    and de-person-ifies the affect (issue #199's orchestrator-leak strand).

    Assertions run against `normalize_ws()` so source line-wrapping cannot make
    them vacuous, and each fails if the grounding-aware guidance is reverted.
    """

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="jig-rev-b033-"))
        self.spec = self.tmpdir / "spec.md"
        write_synthetic_spec(self.spec, "001-01 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _prompt(self) -> str:
        result = run_review("frame-critique", str(self.spec), "001-01",
                            "skills/foo/foo.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        return normalize_ws(result.stdout)

    # --- AC1: reconcile against linked accepted ADRs BEFORE blocking
    def test_reconcile_before_block_step_present(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"(?i)reconcile before you block")
        self.assertRegex(prompt, r"(?i)linked accepted ADR")
        self.assertRegex(prompt, r"(?i)known residual")

    # --- AC2: separate "the assumption is false" from "grounded, I just can't
    #          see it here" — the latter asks for a citation, not a block
    def test_wrong_vs_underdocumented_distinction_present(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"(?i)under-documented")
        self.assertRegex(prompt, r"(?i)cite the grounding")

    # --- AC3: no claim of absence without naming where the reviewer looked
    def test_no_absence_claim_without_citation(self):
        self.assertRegex(self._prompt(), r"(?i)without naming where you looked")

    # --- AC4: adversarial DEPTH retained (ADR-0020 — never weaken this pass)
    def test_adversarial_depth_retained(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"(?i)strongest attack")
        # still hunts the single load-bearing assumption most likely wrong
        self.assertRegex(prompt, r"(?i)load-bearing assumption")

    # --- AC5: affect de-person-ified — no person-directed disposition words
    def test_affect_is_deperson_ified(self):
        prompt = self._prompt()
        self.assertNotIn(normalize_ws("save the author"), prompt)
        self.assertNotIn(normalize_ws("strongest skeptic they will face"), prompt)


class ReconciliationPromptTests(unittest.TestCase):
    """`review.py reconciliation <spec> <slice>` shape."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="jig-rev2-")
        self.spec = Path(self.tmpdir) / "spec.md"
        write_synthetic_spec(self.spec, "001-01 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _prompt(self):
        result = run_review("reconciliation", str(self.spec), "001-01")
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        return result.stdout

    def test_includes_standard_preamble(self):
        prompt = self._prompt()
        self.assertIn("You are an independent reviewer", prompt)

    def test_frames_as_reconciliation_review(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"(?i)reconciliation\s+review")

    # Spec 109-02 — the reconciliation review sweeps for over-build:
    # abstraction / indirection / generality added beyond what the ACs need.
    def test_sweeps_for_over_build(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt,
            r"(?i)over-build",
            "reconciliation prompt must sweep for over-build (spec 109-02)",
        )
        self.assertRegex(
            prompt,
            r"(?i)over-engineering|premature abstraction|speculative generality",
            "reconciliation prompt must name the over-build failure modes "
            "(spec 109-02)",
        )
        # Anchored to spec needs: "beyond what the ACs require", not "remove
        # required behavior". Discriminating co-occurrence.
        self.assertRegex(
            prompt,
            r"(?is)beyond what the\s+acceptance criteria",
            "the over-build sweep must be anchored to the ACs "
            "(added-beyond-need), not license to strip behavior (109-02)",
        )

    def test_explicitly_excludes_ac_re_review(self):
        prompt = self._prompt()
        # Must tell the reviewer not to re-evaluate against original ACs
        self.assertRegex(prompt, r"(?i)not\s+re-?reviewing.+(?:original\s+)?ACs?")

    def test_points_at_deviation_log(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"(?i)deviation\s+log")

    def test_points_at_reconciliation_sweep(self):
        prompt = self._prompt()
        self.assertIn("Reconciliation sweep", prompt)
        self.assertRegex(prompt, r"(?i)read.+Deviation log.+Reconciliation sweep")

    def test_checks_for_sweep_omissions_across_core_artifacts(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"(?i)missing.+sweep")
        for artifact in (
            "front-door docs",
            "primers/templates",
            "inbox",
            "refinement todo",
            "memory",
            "ADR index",
            "generated status board",
        ):
            self.assertIn(artifact, prompt)

    def test_judges_sweep_disposition_quality(self):
        prompt = self._prompt()
        for disposition in ("updated", "no-op", "deferred"):
            self.assertIn(disposition, prompt)
        self.assertRegex(prompt, r"(?i)deferred.+(?:owner|trigger)")
        # Issue #160: `no-op` is now checked against the supplied changed-file
        # list (or landed behavior), not a bare "touched files" mention.
        self.assertRegex(
            prompt, r"(?is)no-op.+(?:Files this slice changed|landed behavior)")

    def test_keeps_reconciliation_scope_narrow(self):
        prompt = self._prompt()
        self.assertIn("no scope creep in doc updates", prompt)
        self.assertNotIn("test-quality", prompt)
        self.assertNotIn("implementation review", prompt.lower())

    def test_includes_output_format(self):
        prompt = self._prompt()
        for marker in ("VERDICT", "REASONING"):
            self.assertIn(marker, prompt, f"missing output marker: {marker}")

    def test_no_deliverable_paths_required(self):
        """reconciliation mode takes only spec + slice — no deliverable args."""
        # Already exercised by self._prompt() — confirms no extra args needed
        result = run_review("reconciliation", str(self.spec), "001-01")
        self.assertEqual(result.returncode, 0)


class HelperErrorTests(unittest.TestCase):
    """review.py refuses bad input with exit 2."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="jig-rev-err-")
        self.spec = Path(self.tmpdir) / "spec.md"

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_refuses_missing_spec(self):
        result = run_review("implementation", str(self.spec), "001-01", "deliv.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())

    def test_refuses_unknown_slice(self):
        write_synthetic_spec(self.spec, "001-01 alpha")
        result = run_review("implementation", str(self.spec), "999-99", "deliv.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())

    def test_refuses_ambiguous_slice(self):
        self.spec.write_text(
            "## Slice 001-01 alpha\n\n**STATUS: DRAFT**\n\n"
            "## Slice 001-01 alpha-fork\n\n**STATUS: DRAFT**\n"
        )
        result = run_review("implementation", str(self.spec), "001-01", "deliv.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("ambig", result.stderr.lower())

    def test_implementation_requires_at_least_one_deliverable(self):
        write_synthetic_spec(self.spec, "001-01 alpha")
        # No deliverable args
        result = run_review("implementation", str(self.spec), "001-01")
        self.assertNotEqual(result.returncode, 0)


class BugReviewPromptTests(unittest.TestCase):
    """Spec 058-04: bug-review prompt shape."""

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="jig-rev-bug-"))
        self.bug = self.tmpdir / "docs" / "bugs" / "001-cache-race.md"
        self.bug.parent.mkdir(parents=True)
        self.bug.write_text(
            "---\n"
            "status: FIXING\n"
            "tier: standard\n"
            "fix_class: workaround\n"
            "regression_test: tests/test_cache.py::test_race\n"
            "security_surface: false\n"
            "---\n\n"
            "# Bug 001: cache-race\n\n"
            "## Symptom\n\n"
            "Flaky stale cache.\n"
        )

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_bug_review_prompt_names_bug_specific_concerns(self):
        result = run_review(
            "bug-review", str(self.bug),
            "skills/bug-fix/bug.py", "skills/bug-fix/test_bug.py",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        prompt = result.stdout
        self.assertIn(str(self.bug), prompt)
        self.assertIn("skills/bug-fix/bug.py", prompt)
        for phrase in (
            "root cause vs. symptom",
            "regression test fails without the fix",
            "blast radius",
            "scope creep",
            "workaround honesty",
        ):
            self.assertIn(phrase, prompt)
        self.assertIn("VERDICT: pass | fail | needs-changes", prompt)


class BugReviewEvidenceRecorderTests(unittest.TestCase):
    """Spec 058-04: record-review writes bug-keyed evidence."""

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="jig-rev-bugev-"))
        self.bug = self.tmpdir / "docs" / "bugs" / "001-cache-race.md"
        self.bug.parent.mkdir(parents=True)
        self.bug.write_text(
            "---\nstatus: FIXING\nsecurity_surface: false\n---\n\n# Bug\n"
        )
        # Bug 017: this fixture is the one that hung the whole suite — it
        # inherited the runner's stdin and record-review read it. Pass the
        # body explicitly, so the fixture never depends on stdin at all.
        self.summary = self.tmpdir / "summary.md"
        self.summary.write_text("## VERDICT\npass\n")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_record_review_bug_mode_writes_bug_frontmatter(self):
        result = run_review(
            "record-review", "--bug", str(self.bug),
            "--pass", "bug-review",
            "--verdict", "pass",
            "--reviewer", "reviewer",
            "--prompt-source", "review.py bug-review docs/bugs/001-cache-race.md",
            "--summary-file", str(self.summary),
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        evidence = self.tmpdir / "docs" / "bugs" / "reviews" / "bug-001-bug-review.md"
        self.assertTrue(evidence.is_file())
        text = evidence.read_text()
        self.assertIn("bug: 001", text)
        self.assertIn("pass: bug-review", text)
        self.assertIn("verdict: pass", text)


class SkillPromotionTests(unittest.TestCase):
    """The independent-review SKILL.md must be promoted from stub to active."""

    def setUp(self):
        self.skill = SKILL_MD.read_text()

    def test_skill_frontmatter_no_disable_invocation(self):
        m = re.match(r"---\n(.*?)\n---", self.skill, re.DOTALL)
        self.assertIsNotNone(m, "SKILL.md must have frontmatter")
        fm = m.group(1)
        self.assertNotIn("disable-model-invocation: true", fm,
                         "independent-review must auto-trigger (frontmatter promoted)")

    def test_skill_is_user_invocable(self):
        m = re.match(r"---\n(.*?)\n---", self.skill, re.DOTALL)
        fm = m.group(1)
        self.assertNotIn("user-invocable: false", fm)

    def test_skill_body_no_stub_banner(self):
        self.assertNotRegex(
            self.skill,
            r"(?i)status:\s*draft\s*—\s*not\s+yet\s+implemented",
            "stub banner must be removed",
        )
        self.assertNotIn("(when implemented)", self.skill)

    def test_skill_references_review_helper(self):
        self.assertIn("review.py", self.skill,
                      "SKILL.md must reference the review.py helper")

    def test_skill_describes_all_modes(self):
        # Must explain all three modes: implementation, pr-review (slice
        # 031-01 craft pass), and reconciliation.
        self.assertRegex(self.skill, r"(?i)implementation\s+review")
        self.assertRegex(self.skill, r"(?i)reconciliation\s+review")
        self.assertRegex(self.skill, r"(?i)pr-review|craft\s+pass")


class SubagentTypeTests(unittest.TestCase):
    """`review.py subagent-type <mode>` — slice 011-02.

    Detection: presence of `${CLAUDE_PLUGIN_ROOT}/agents/reviewer.md`.
    - env var set + reviewer.md present → "reviewer"
    - env var unset → "general-purpose"
    - env var set, reviewer.md absent → "general-purpose" (graceful)
    - env var set to nonexistent path → "general-purpose" (graceful)
    """

    def _run(self, *args: str, env_overrides=None, drop_plugin_root: bool = False):
        env = os.environ.copy()
        if drop_plugin_root:
            env.pop("CLAUDE_PLUGIN_ROOT", None)
        if env_overrides:
            env.update(env_overrides)
        return subprocess.run(
            [sys.executable, str(REVIEW), *args],
            capture_output=True, text=True, env=env,
        )

    def test_returns_reviewer_when_plugin_root_set_and_agent_present(self):
        # Repo root satisfies the "installed" shape: agents/reviewer.md exists
        result = self._run(
            "subagent-type", "implementation",
            env_overrides={"CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )
        self.assertEqual(result.returncode, 0,
                         msg=f"stderr: {result.stderr}")
        self.assertEqual(result.stdout.strip(), "reviewer")

    def test_returns_general_purpose_when_plugin_root_unset(self):
        result = self._run("subagent-type", "implementation",
                           drop_plugin_root=True)
        self.assertEqual(result.returncode, 0,
                         msg=f"stderr: {result.stderr}")
        self.assertEqual(result.stdout.strip(), "general-purpose")

    def test_returns_general_purpose_when_reviewer_missing(self):
        with tempfile.TemporaryDirectory() as td:
            result = self._run(
                "subagent-type", "implementation",
                env_overrides={"CLAUDE_PLUGIN_ROOT": td},
            )
            self.assertEqual(result.returncode, 0,
                             msg=f"stderr: {result.stderr}")
            self.assertEqual(result.stdout.strip(), "general-purpose")

    def test_returns_general_purpose_when_plugin_root_path_missing(self):
        result = self._run(
            "subagent-type", "implementation",
            env_overrides={"CLAUDE_PLUGIN_ROOT": "/no/such/jig/install"},
        )
        self.assertEqual(result.returncode, 0,
                         msg=f"stderr: {result.stderr}")
        self.assertEqual(result.stdout.strip(), "general-purpose")

    def test_reconciliation_mode_returns_same_as_implementation(self):
        # AC #1: mode arg is informational only; both return same name today
        result = self._run(
            "subagent-type", "reconciliation",
            env_overrides={"CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )
        self.assertEqual(result.returncode, 0,
                         msg=f"stderr: {result.stderr}")
        self.assertEqual(result.stdout.strip(), "reviewer")

    def _installed_copy(self, td: str, name: object = "jig",
                        agent: bool = True) -> Path:
        """Copy the helper into a Claude Code plugin-cache layout
        (`<config>/plugins/cache/<marketplace>/<plugin>/<version>/`): the
        shape an installed plugin runs from. A copy, not a symlink —
        `Path(__file__).resolve()` would follow a link back to the source."""
        import shutil
        root = Path(td) / "plugins" / "cache" / "mkt" / "jig" / "9.9.9"
        for sub in ("independent-review", "_common"):
            shutil.copytree(REPO_ROOT / "skills" / sub, root / "skills" / sub,
                            ignore=shutil.ignore_patterns("__pycache__"))
        (root / ".claude-plugin").mkdir(parents=True)
        (root / ".claude-plugin" / "plugin.json").write_text(
            json.dumps({"name": name}))
        if agent:
            (root / "agents").mkdir()
            (root / "agents" / "reviewer.md").write_text("---\nname: reviewer\n---\n")
        return root / "skills" / "independent-review" / "review.py"

    def _run_copy(self, helper: Path, mode: str, env_overrides=None):
        env = os.environ.copy()
        env.pop("CLAUDE_PLUGIN_ROOT", None)
        env.update(env_overrides or {})
        return subprocess.run([sys.executable, str(helper), "subagent-type", mode],
                              capture_output=True, text=True, env=env)

    def test_installed_plugin_returns_namespaced_reviewer_without_env_var(self):
        # The Bash tool does not export CLAUDE_PLUGIN_ROOT to child processes,
        # so a 2.17.1 install answered `general-purpose` and every pass (arch
        # included) ran with every tool. The helper now finds its own install
        # and answers with the name Claude Code registers a plugin agent
        # under: `<plugin>:reviewer`.
        with tempfile.TemporaryDirectory() as td:
            helper = self._installed_copy(td)
            for mode in ("arch-review", "implementation", "pr-review"):
                with self.subTest(mode=mode):
                    r = self._run_copy(helper, mode)
                    self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
                    self.assertEqual(r.stdout, "jig:reviewer\n")

    def test_installed_plugin_answer_does_not_depend_on_env_var(self):
        with tempfile.TemporaryDirectory() as td:
            helper = self._installed_copy(td)
            root = helper.parents[2]
            r = self._run_copy(helper, "arch-review",
                               {"CLAUDE_PLUGIN_ROOT": str(root)})
            self.assertEqual(r.stdout.strip(), "jig:reviewer")

    def test_installed_plugin_without_usable_agent_or_name_falls_back(self):
        for label, kwargs in (("no agent", {"agent": False}),
                              ("no name", {"name": None}),
                              ("blank name", {"name": " "})):
            with self.subTest(label), tempfile.TemporaryDirectory() as td:
                helper = self._installed_copy(td, **kwargs)
                r = self._run_copy(helper, "arch-review")
                self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
                self.assertEqual(r.stdout.strip(), "general-purpose")

    def test_missing_mode_argument_errors(self):
        result = self._run("subagent-type", drop_plugin_root=True)
        self.assertNotEqual(result.returncode, 0,
                            msg="argparse should reject missing required arg")

    def test_unknown_mode_argument_errors(self):
        result = self._run("subagent-type", "bogus", drop_plugin_root=True)
        self.assertNotEqual(result.returncode, 0,
                            msg="argparse should reject unknown choice")

    def test_stdout_only_emits_the_name_no_trailing_noise(self):
        # SKILL.md's bash recipe relies on this: `--subagent-type "$(... subagent-type ...)"`
        result = self._run(
            "subagent-type", "implementation",
            env_overrides={"CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )
        self.assertEqual(result.returncode, 0)
        # No leading whitespace, no trailing extras beyond a single newline
        self.assertIn(result.stdout, ("reviewer\n", "reviewer"),
                      f"stdout must be clean for shell substitution; got {result.stdout!r}")


class SkillRecipeIntegrationTests(unittest.TestCase):
    """SKILL.md's bash recipe must call the new helper subcommand (AC #4)."""

    def setUp(self):
        self.skill = SKILL_MD.read_text()

    def test_skill_recipe_calls_subagent_type_subcommand(self):
        # SKILL.md must invoke `review.py … subagent-type <mode>` from its
        # bash recipe. Allow line continuations / closing quotes between
        # `review.py` and `subagent-type`.
        self.assertIn(
            "subagent-type implementation",
            self.skill,
            "SKILL.md must call `subagent-type implementation` to pick the "
            "Task argument deterministically",
        )
        self.assertIn(
            "subagent-type reconciliation",
            self.skill,
            "SKILL.md must call `subagent-type reconciliation` for the "
            "reconciliation-pass recipe",
        )

    def test_skill_no_longer_uses_hand_written_fallback_hedge(self):
        # The pre-011-02 text was: "subagent_type: \"general-purpose\" (or
        # \"reviewer\" if that filesystem-based agent is loaded)". Replace
        # that hedge with deterministic selection via the helper.
        self.assertNotRegex(
            self.skill,
            r"or\s+`?\"reviewer\"`?\s+if\s+that\s+filesystem-based\s+agent",
            "SKILL.md must drop the hand-written fallback hedge — "
            "the helper now picks deterministically",
        )


class ArchitectureNoteTests(unittest.TestCase):
    """AC #8: a sentence under 'Three subagents, no more' records that the three
    subagents are reachable as real subagent types when jig is installed as a
    plugin. Per ADR-0047 the evergreen doc states the reachability substance
    rather than citing the spec that introduced it."""

    def test_architecture_md_records_subagent_reachability(self):
        arch = (REPO_ROOT / "docs" / "architecture.md").read_text()
        # Look for a sentence under "Three subagents" that records reachability
        # as real subagent types when installed as a plugin.
        self.assertRegex(
            arch,
            r"(?is)Three\s+subagents.*?reachable.*?subagent_type.*?plugin",
            "docs/architecture.md must record that the three subagents are "
            "reachable as real subagent_type values when jig is installed as a "
            "plugin",
        )


class MixedLayoutResolutionTests(unittest.TestCase):
    """Slice 018-02 AC #4: review.py resolves slice fragments correctly
    against a mixed-layout spec dir (one slice in a sibling file, one
    embedded in spec.md). Tests both shapes are equally findable from
    the same `find_slice_label(spec_path, ...)` call."""

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="jig-rev-mixed-"))
        # Slice 018-01 lives in a sibling file
        (self.tmpdir / "slice-01-foo.md").write_text(
            "---\nstatus: DONE\ndependencies: []\nlast_verified:\n---\n\n"
            "## Slice 018-01 — alpha-via-file\n\n"
            "**Goal:** Demonstrates file-per-slice resolution.\n"
        )
        # Slice 018-02 lives inside spec.md
        self.spec = self.tmpdir / "spec.md"
        self.spec.write_text(
            "---\nstatus: DRAFT\nskill: spec-workflow\n---\n\n"
            "# Spec 018\n\n## Overview\n\nStuff.\n\n"
            "## Slice 018-02 — beta-via-section\n\n"
            "**STATUS: IN_PROGRESS**\n\n"
            "**Goal:** Demonstrates embedded resolution.\n"
        )

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_label_resolves_from_slice_file(self):
        result = run_review(
            "implementation", str(self.spec), "018-01", "x.py",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("018-01 — alpha-via-file", result.stdout)

    def test_label_resolves_from_embedded_section(self):
        result = run_review(
            "implementation", str(self.spec), "018-02", "x.py",
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("018-02 — beta-via-section", result.stdout)


# ---------------------------------------------------------------------------
# Bug 019 (issue #134) — every prompt must name the file that HOLDS the slice
# ---------------------------------------------------------------------------


# The seven spec+slice prompt modes, with the extra CLI arguments each needs
# beyond `<spec> <slice>`. `bug-review` is excluded on purpose: it takes a bug
# record, not a spec, so it has no slice to resolve.
_SPEC_SLICE_MODES = (
    "implementation",
    "pr-review",
    "arch-review",
    "code-health",
    "frame-critique",
    "design-review",
    "reconciliation",
)


def extract_what_to_read(prompt: str) -> str:
    """Return the `## What to read…` section of a reviewer prompt.

    Bounded to that one section so the assertions below test the reading
    LIST — the instruction that actually sends the reviewer to a file —
    rather than an incidental path mention elsewhere in the prompt.
    """
    start = prompt.find("## What to read")
    assert start >= 0, "prompt has no '## What to read' section"
    nxt = prompt.find("\n## ", start + 1)
    return prompt[start:] if nxt < 0 else prompt[start:nxt]


class FilePerSliceReviewTargetTests(unittest.TestCase):
    """Bug 019 / issue #134: the prompt builders resolved the slice through
    the shared dual-layout loader for its LABEL, then emitted `spec.md` as the
    path to read and dropped the resolved location.

    In a file-per-slice project — the layout `workflow.py new` emits — the
    slice's acceptance criteria, deviation log, and reconciliation sweep live
    in a sibling `slice-NN-*.md`; `spec.md` is only the overview. The
    read-only reviewer is told not to assume context beyond the files it is
    pointed at, so an unattended pass returned a verdict about a file holding
    none of the artifacts it was asked to verify.

    Red without the fix: the slice file's path never appears in the prompt.
    """

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="jig-rev-fps-"))
        # spec.md is the OVERVIEW only — no slice section, no deviation log.
        self.spec = self.tmpdir / "spec.md"
        self.spec.write_text(
            "---\nstatus: DRAFT\nskill: spec-workflow\n---\n\n"
            "# Spec 019 — file-per-slice\n\n## Overview\n\nOverview prose.\n"
        )
        # The slice — and everything a reviewer is asked to verify — is here.
        self.slice_file = self.tmpdir / "slice-01-alpha.md"
        self.slice_file.write_text(
            "---\nstatus: IN_PROGRESS\ndependencies: []\nlast_verified:\n---\n\n"
            "## Slice 019-01 — alpha\n\n"
            "**Goal:** placeholder.\n\n"
            "**Acceptance Criteria:**\n"
            "1. Thing one happens.\n\n"
            "### Deviation log (after reconciliation)\n\n"
            "Some claims about what changed.\n\n"
            "### Reconciliation sweep\n\n"
            "Swept the artifacts.\n"
        )
        self.summary = self.tmpdir / "health-summary.txt"
        self.summary.write_text("duplication: none\n")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _run(self, mode: str) -> str:
        extra = ["x.py"] if mode != "reconciliation" else []
        if mode == "code-health":
            extra += ["--summary-file", str(self.summary)]
        result = run_review(mode, str(self.spec), "019-01", *extra)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_every_mode_points_at_the_slice_file(self):
        for mode in _SPEC_SLICE_MODES:
            with self.subTest(mode=mode):
                block = extract_what_to_read(self._run(mode))
                self.assertIn(
                    str(self.slice_file), block,
                    f"{mode} sends the reviewer to a file that does not "
                    "contain the slice",
                )

    def test_every_mode_names_the_slice_file_before_the_overview(self):
        """The slice file is the reading target; `spec.md` is context. If the
        overview is named first the reviewer still opens the wrong file
        first — so ordering is part of the fix, not cosmetics."""
        for mode in _SPEC_SLICE_MODES:
            with self.subTest(mode=mode):
                block = extract_what_to_read(self._run(mode))
                slice_pos = block.find(str(self.slice_file))
                spec_pos = block.find(str(self.spec))
                self.assertGreaterEqual(
                    slice_pos, 0, f"{mode} never names the slice file")
                self.assertGreaterEqual(
                    spec_pos, 0, f"{mode} drops the spec overview entirely")
                self.assertLess(
                    slice_pos, spec_pos,
                    f"{mode} names spec.md before the slice file",
                )

    def test_reconciliation_anchors_the_deviation_log_on_the_slice_file(self):
        """The reconciliation prompt names two subsections by title. Both live
        in the slice file; `spec.md` contains neither."""
        block = extract_what_to_read(self._run("reconciliation"))
        slice_pos = block.find(str(self.slice_file))
        self.assertGreaterEqual(slice_pos, 0, "slice file not named at all")
        self.assertLess(
            slice_pos, block.find("Deviation log"),
            "the 'Deviation log' / 'Reconciliation sweep' instruction must "
            "hang off the slice file, not spec.md",
        )

    def test_implementation_focus_instruction_hangs_off_the_slice_file(self):
        """`Focus on Slice X only` is worthless if it attaches to a file with
        no slice in it."""
        block = extract_what_to_read(self._run("implementation"))
        slice_pos = block.find(str(self.slice_file))
        self.assertGreaterEqual(slice_pos, 0, "slice file not named at all")
        self.assertLess(slice_pos, block.find("Focus on Slice"))


class EmbeddedLayoutReviewTargetTests(unittest.TestCase):
    """Bug 019 guard against overcorrection: when the slice IS a section of
    `spec.md`, the prompt must keep naming `spec.md` and must NOT point at a
    sibling slice file.

    Two shapes, because they fail differently. The pure embedded dir has no
    `slice-*.md` to mis-resolve, so it only pins that nothing invents one. The
    MIXED dir is the shape that can actually go wrong: a sibling slice file
    exists, but the requested fragment lives in `spec.md`, so a fix that
    resolved "the spec dir has slice files → point at one" would send the
    reviewer to the WRONG slice's file.
    """

    def setUp(self):
        self.tmpdir = Path(tempfile.mkdtemp(prefix="jig-rev-emb-"))
        self.spec = self.tmpdir / "spec.md"
        write_synthetic_spec(self.spec, "019-02 — beta")
        # Mixed layout: a sibling slice file for a DIFFERENT slice.
        self.mixed = Path(tempfile.mkdtemp(prefix="jig-rev-mix-"))
        self.mixed_spec = self.mixed / "spec.md"
        write_synthetic_spec(self.mixed_spec, "019-02 — beta")
        self.other_slice = self.mixed / "slice-01-alpha.md"
        self.other_slice.write_text(
            "---\nstatus: DONE\ndependencies: []\nlast_verified:\n---\n\n"
            "## Slice 019-01 — alpha\n\n**Goal:** a different slice.\n"
        )

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)
        shutil.rmtree(self.mixed, ignore_errors=True)

    def _extra_args(self, mode: str, tmpdir: Path) -> list:
        extra = ["x.py"] if mode != "reconciliation" else []
        if mode == "code-health":
            summary = tmpdir / "s.txt"
            summary.write_text("ok\n")
            extra += ["--summary-file", str(summary)]
        return extra

    def test_embedded_layout_still_reads_spec_md(self):
        for mode in _SPEC_SLICE_MODES:
            with self.subTest(mode=mode):
                result = run_review(
                    mode, str(self.spec), "019-02",
                    *self._extra_args(mode, self.tmpdir))
                self.assertEqual(result.returncode, 0, result.stderr)
                block = extract_what_to_read(result.stdout)
                self.assertIn(str(self.spec), block)
                self.assertNotIn("slice-", block)

    def test_mixed_layout_reads_spec_md_not_the_other_slices_file(self):
        """The sibling `slice-01-alpha.md` holds a DIFFERENT slice. Pointing
        the reviewer at it would be worse than the original bug."""
        for mode in _SPEC_SLICE_MODES:
            with self.subTest(mode=mode):
                result = run_review(
                    mode, str(self.mixed_spec), "019-02",
                    *self._extra_args(mode, self.mixed))
                self.assertEqual(result.returncode, 0, result.stderr)
                block = extract_what_to_read(result.stdout)
                self.assertIn(str(self.mixed_spec), block)
                self.assertNotIn(
                    str(self.other_slice), block,
                    f"{mode} points at a slice file holding a different slice",
                )


# ---------------------------------------------------------------------------
# Slice 022-02 — contract-surface check conditional on architecture.md slot
# ---------------------------------------------------------------------------


CONTRACT_SURFACE_HINT = "Contract-surface check"


class ContractSurfaceCheckTests(unittest.TestCase):
    """Slice 022-02 AC #2: the implementation- and reconciliation-prompt
    builders append a `Contract-surface check` bullet to their Evaluate
    block IFF the project's `docs/architecture.md` has a
    `## Contract surfaces` section with at least one declared-surface
    bullet (matching the wizard output shape from spec 022-02 AC #1).

    Each test sets up a fixture project root with `docs/architecture.md`
    + a spec under `docs/specs/<slug>/spec.md`, runs `review.py`, and
    asserts the presence/absence of the contract-surface hint."""

    def _make_project(self, arch_md_body: str) -> Path:
        """Build a tmpdir project layout:
            <root>/docs/architecture.md   (body = arch_md_body)
            <root>/docs/specs/myspec/spec.md  (synthetic, one slice)
        Returns the spec path."""
        root = Path(tempfile.mkdtemp(prefix="jig-rev-csurf-"))
        self._tmpdirs.append(root)
        (root / "docs").mkdir(parents=True)
        (root / "docs" / "architecture.md").write_text(arch_md_body)
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        return spec

    def setUp(self):
        self._tmpdirs: list[Path] = []

    def tearDown(self):
        import shutil
        for d in self._tmpdirs:
            shutil.rmtree(d, ignore_errors=True)

    # ---- impl prompt ----

    def test_impl_prompt_omits_check_when_no_contract_surfaces_section(self):
        spec = self._make_project(
            "# Architecture\n\n## Tech stack\n\nPython.\n\n## Data model\n\nFiles.\n"
        )
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(
            CONTRACT_SURFACE_HINT, result.stdout,
            "no `## Contract surfaces` section → contract-surface "
            "hint must be absent (022-02 AC #2: no surfaces → no check)",
        )

    def test_impl_prompt_omits_check_when_surfaces_section_skipped(self):
        # Wizard wrote the section but the user skipped — no bullets.
        spec = self._make_project(
            "# Architecture\n\n"
            "<!-- elicited: 2026-05-15 / status: skipped -->\n"
            "## Contract surfaces\n\n"
            "_Skipped at elicitation; no external surfaces declared._\n"
        )
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(
            CONTRACT_SURFACE_HINT, result.stdout,
            "`## Contract surfaces` section exists but is empty/skipped → "
            "contract-surface hint must be absent",
        )

    def test_impl_prompt_includes_check_when_surfaces_declared(self):
        spec = self._make_project(
            "# Architecture\n\n"
            "<!-- elicited: 2026-05-15 / status: filled -->\n"
            "## Contract surfaces\n\n"
            "External interfaces this project commits to:\n\n"
            "- **HTTP API** (recommended: OpenAPI 3.x at `openapi.yaml`) — `/v1/foo`, `/v1/bar`\n"
            "- **Internal data shapes** (recommended: JSON Schema) — `src/events/*.schema.json`\n\n"
            "## Next section\n\nStuff.\n"
        )
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            CONTRACT_SURFACE_HINT, result.stdout,
            "declared surfaces → contract-surface hint MUST appear in the "
            "Evaluate section (022-02 AC #2)",
        )
        # Hint must be phrased as a suggestion, not a blocker (AC #4).
        self.assertIn(
            "suggestion", result.stdout.lower(),
            "contract-surface hint must frame as suggestion (not blocker) — "
            "022-02 AC #4 nudge-don't-mandate audit",
        )

    # ---- recon prompt ----

    def test_recon_prompt_omits_check_when_no_surfaces(self):
        spec = self._make_project("# Architecture\n\n## Tech stack\n\nGo.\n")
        result = run_review("reconciliation", str(spec), "099-01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn(CONTRACT_SURFACE_HINT, result.stdout)

    def test_recon_prompt_includes_check_when_surfaces_declared(self):
        spec = self._make_project(
            "# Architecture\n\n## Contract surfaces\n\n"
            "- **GraphQL** (recommended: SDL at `schema.graphql`)\n"
        )
        result = run_review("reconciliation", str(spec), "099-01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            CONTRACT_SURFACE_HINT, result.stdout,
            "022-02 AC #2: reconciliation prompt must ALSO grow the hint "
            "when surfaces are declared (both prompts get the gate)",
        )

    # ---- detection edge cases ----

    def test_detection_is_section_scoped(self):
        """A `## Contract surfaces` heading later in the doc should bound
        cleanly — bullets in OTHER sections must not satisfy the detector.
        This guards against the failure mode where a `- **Foo**` bullet
        in `## Data model` triggers a false positive."""
        spec = self._make_project(
            "# Architecture\n\n"
            "## Contract surfaces\n\n"
            "_Skipped at elicitation — no surfaces declared._\n\n"
            "## Data model\n\n"
            "- **JobStore** — append-only event log.\n"
            "- **CacheLayer** — per-customer build artefacts.\n"
        )
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        # Bullets are in `## Data model`, NOT in `## Contract surfaces`.
        # The detector must scope to the Contract-surfaces section only.
        self.assertNotIn(
            CONTRACT_SURFACE_HINT, result.stdout,
            "detector must scope to `## Contract surfaces` body — bullets "
            "elsewhere must not trigger the hint",
        )

    def test_detection_works_when_section_is_last_in_file(self):
        """No trailing H2 → section bounds extend to EOF. Reviewer prompt
        should still include the check when at least one bullet is present."""
        spec = self._make_project(
            "# Architecture\n\n## Contract surfaces\n\n"
            "- **HTTP API** (recommended: OpenAPI 3.x)\n"
        )
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(CONTRACT_SURFACE_HINT, result.stdout)

    def test_negation_bullet_is_not_a_declaration(self):
        """A bullet like `- **No external surfaces** — library only` is the
        user opting out in-bullet rather than skipping the whole section.
        Detector must NOT treat it as a declared surface (022-02
        post-impl-review fix per reviewer SPECIFIC ISSUE on
        `_DECLARED_SURFACE_BULLET_RE` false positives)."""
        for neg in [
            "- **No external surfaces** — this is a library only.",
            "- **None** — single-consumer internal tool.",
            "- **TBD** — surfaces not yet declared.",
            "- **Not yet** — pre-product-market-fit prototype.",
            "- **Skipped** — opting out for now.",
        ]:
            spec = self._make_project(
                f"# Architecture\n\n## Contract surfaces\n\n{neg}\n"
            )
            result = run_review("implementation", str(spec), "099-01", "x.py")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn(
                CONTRACT_SURFACE_HINT, result.stdout,
                f"negation-bullet {neg!r} must NOT trigger the contract "
                "hint — it's an in-bullet opt-out, not a declaration",
            )

    def test_mixed_negation_and_declaration_fires(self):
        """If even ONE bullet is a real declaration, the hint fires —
        even alongside negation bullets explaining what's NOT exposed."""
        spec = self._make_project(
            "# Architecture\n\n## Contract surfaces\n\n"
            "- **No async messaging** — synchronous only.\n"
            "- **HTTP API** (recommended: OpenAPI 3.x) — `/v1/foo`\n"
        )
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(CONTRACT_SURFACE_HINT, result.stdout)


# ---------------------------------------------------------------------------
# Slice 024-01 — unconditional principles-check block (constitution-gate)
# ---------------------------------------------------------------------------


PRINCIPLES_CHECK_HINT = "Principles check"


class PrinciplesCheckBlockTests(unittest.TestCase):
    """Slice 024-01 AC #6: the implementation- and reconciliation-prompt
    builders UNCONDITIONALLY append a `Principles check` bullet to their
    Evaluate block, asking the reviewer to verify the slice doesn't
    violate any of the seven principles in `docs/product-vision.md`
    § Design principles.

    Unlike `_contract_surface_check_block()` (which is gated on
    `has_declared_contract_surfaces`), this block has NO gate — principle
    adherence is universal.

    Tests cover:
      (a) helper returns a block containing "principles 1" and
          "principles 7" grep markers
      (b) both prompt builders include the block
      (c) the block references `docs/product-vision.md`
      (d) the block stays under 500 characters (prompt-size hygiene)
      (e) the block appends UNCONDITIONALLY (no gating on contract-surface
          presence or similar — different from 022-02's helper)
    """

    def setUp(self):
        self._tmpdirs: list[Path] = []

    def tearDown(self):
        import shutil
        for d in self._tmpdirs:
            shutil.rmtree(d, ignore_errors=True)

    def _import_review_module(self):
        """Load `review.py` as a module so we can call `_principles_check_block`
        directly. Using importlib keeps this independent of subprocess
        invocation — we just need the in-process return value."""
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "review_module_024", REVIEW,
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    # ---- (a) helper-level: block contains principle-1 and principle-7 markers

    def test_helper_block_names_principle_1_and_7(self):
        module = self._import_review_module()
        block = module._principles_check_block()
        block_lower = block.lower()
        self.assertIn(
            "principles 1", block_lower,
            "helper must reference 'principles 1' as a grep marker for "
            "principle-1 (hooks deterministic / skills judgment)",
        )
        self.assertIn(
            "principles 7", block_lower,
            "helper must reference 'principles 7' as a grep marker for "
            "principle-7 (scaffolding beats renting)",
        )

    # ---- (b) both prompt builders include the block

    def _make_minimal_spec(self) -> Path:
        """Build a tmpdir with `docs/architecture.md` containing NO
        contract-surfaces section — this proves the block appears even
        when the contract-surface check is OMITTED."""
        root = Path(tempfile.mkdtemp(prefix="jig-rev-pchk-"))
        self._tmpdirs.append(root)
        (root / "docs").mkdir(parents=True)
        (root / "docs" / "architecture.md").write_text(
            "# Architecture\n\n## Tech stack\n\nPython.\n"
        )
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        return spec

    def test_impl_prompt_includes_principles_block(self):
        spec = self._make_minimal_spec()
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            PRINCIPLES_CHECK_HINT, result.stdout,
            "024-01 AC #6: implementation prompt MUST include the "
            "Principles check block unconditionally",
        )

    def test_recon_prompt_includes_principles_block(self):
        spec = self._make_minimal_spec()
        result = run_review("reconciliation", str(spec), "099-01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            PRINCIPLES_CHECK_HINT, result.stdout,
            "024-01 AC #6: reconciliation prompt MUST include the "
            "Principles check block unconditionally",
        )

    # ---- (c) the block references docs/product-vision.md

    def test_helper_block_references_product_vision_md(self):
        module = self._import_review_module()
        block = module._principles_check_block()
        self.assertIn(
            "docs/product-vision.md", block,
            "block must cite `docs/product-vision.md` so the reviewer "
            "can grep the seven principles",
        )
        self.assertIn(
            "Design principles", block,
            "block must name the `## Design principles` section",
        )

    # ---- (d) the block stays under 500 characters (prompt-size hygiene)

    def test_helper_block_under_500_chars(self):
        module = self._import_review_module()
        block = module._principles_check_block()
        self.assertLess(
            len(block), 500,
            f"prompt-size hygiene: block must be < 500 chars; got "
            f"{len(block)}. Same precedent as `_contract_surface_check_block()`.",
        )

    # ---- (e) the block appends UNCONDITIONALLY (no gating)

    def test_block_appears_with_no_arch_md(self):
        """Even when the project has NO `docs/architecture.md` (which
        would silence the contract-surface check), the principles block
        must still fire — it has no gate."""
        # Build a tmpdir with no docs/architecture.md at all.
        root = Path(tempfile.mkdtemp(prefix="jig-rev-pchk-noarch-"))
        self._tmpdirs.append(root)
        spec = root / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(
            PRINCIPLES_CHECK_HINT, result.stdout,
            "024-01 AC #6: principles block must appear even without "
            "architecture.md — no gating",
        )
        # And the contract-surface hint must NOT appear (no arch.md).
        self.assertNotIn(
            CONTRACT_SURFACE_HINT, result.stdout,
            "no architecture.md → contract-surface hint stays absent; "
            "the two checks are independent",
        )

    def test_block_appears_alongside_contract_surface_hint(self):
        """When BOTH checks fire (declared surfaces + universal principles),
        both blocks must be present in the prompt."""
        root = Path(tempfile.mkdtemp(prefix="jig-rev-pchk-both-"))
        self._tmpdirs.append(root)
        (root / "docs").mkdir(parents=True)
        (root / "docs" / "architecture.md").write_text(
            "# Architecture\n\n## Contract surfaces\n\n"
            "- **HTTP API** (recommended: OpenAPI 3.x) — `/v1/foo`\n"
        )
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(CONTRACT_SURFACE_HINT, result.stdout)
        self.assertIn(PRINCIPLES_CHECK_HINT, result.stdout)


# ---------------------------------------------------------------------------
# Engineering-practices check block (SDD process gaps)
# ---------------------------------------------------------------------------


PRACTICES_CHECK_HINT = "Engineering-practices check"


class PracticesCheckBlockTests(unittest.TestCase):
    """The implementation- and reconciliation-prompt builders UNCONDITIONALLY
    append an `Engineering-practices check` bullet covering four SDD
    process gaps (task completeness, approach alignment, ADR signal,
    tech-debt tracking).

    Unlike `_contract_surface_check_block()` (gated on
    `has_declared_contract_surfaces`), this block has no gate — the
    reviewer self-gates on "not applicable" cases.

    Tests cover:
      (a) helper returns a block naming the four sub-checks
      (b) both prompt builders include the block
      (c) the block references jig's debt-tracking files
      (d) the block stays under 900 characters (looser than the
          500-char principles bound — four sub-bullets need more room)
      (e) the block appends UNCONDITIONALLY (no gating)
    """

    def setUp(self):
        self._tmpdirs: list[Path] = []

    def tearDown(self):
        import shutil
        for d in self._tmpdirs:
            shutil.rmtree(d, ignore_errors=True)

    def _import_review_module(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "review_module_practices", REVIEW,
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    # ---- (a) helper names the four sub-checks

    def test_helper_block_names_four_subchecks(self):
        module = self._import_review_module()
        block = module._practices_check_block()
        for marker in (
            "Task completeness",
            "Approach alignment",
            "ADR signal",
            "Tech-debt tracking",
        ):
            self.assertIn(marker, block,
                          f"helper must name '{marker}' as one of the "
                          "four sub-checks")

    # ---- (b) both prompt builders include the block

    def _make_minimal_spec(self) -> Path:
        root = Path(tempfile.mkdtemp(prefix="jig-rev-pract-"))
        self._tmpdirs.append(root)
        (root / "docs").mkdir(parents=True)
        (root / "docs" / "architecture.md").write_text(
            "# Architecture\n\n## Tech stack\n\nPython.\n"
        )
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        return spec

    def test_impl_prompt_includes_practices_block(self):
        spec = self._make_minimal_spec()
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(PRACTICES_CHECK_HINT, result.stdout,
                      "implementation prompt MUST include the "
                      "engineering-practices check block unconditionally")

    def test_recon_prompt_includes_practices_block(self):
        spec = self._make_minimal_spec()
        result = run_review("reconciliation", str(spec), "099-01")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(PRACTICES_CHECK_HINT, result.stdout,
                      "reconciliation prompt MUST include the "
                      "engineering-practices check block unconditionally")

    # ---- (c) the block references jig's debt-tracking files

    def test_helper_block_references_jig_debt_files(self):
        module = self._import_review_module()
        block = module._practices_check_block()
        self.assertIn("docs/inbox.md", block,
                      "block must cite docs/inbox.md as a tech-debt "
                      "tracking location")
        self.assertIn("docs/refinement-todo.md", block,
                      "block must cite docs/refinement-todo.md as a "
                      "deferred-decision tracking location")

    # ---- (d) the block stays under 900 characters

    def test_helper_block_under_900_chars(self):
        module = self._import_review_module()
        block = module._practices_check_block()
        self.assertLess(len(block), 900,
                        f"prompt-size hygiene: block must be < 900 chars "
                        f"(four sub-bullets need more room than the "
                        f"500-char principles bound); got {len(block)}.")

    # ---- (e) the block appends UNCONDITIONALLY (no gating)

    def test_block_appears_with_no_arch_md(self):
        """Even when the project has NO docs/architecture.md (which would
        silence the contract-surface check), the practices block must
        still fire — it has no gate."""
        root = Path(tempfile.mkdtemp(prefix="jig-rev-pract-noarch-"))
        self._tmpdirs.append(root)
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        result = run_review("implementation", str(spec), "099-01", "x.py")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(PRACTICES_CHECK_HINT, result.stdout)


# ---------------------------------------------------------------------------
# Slice 031-01 — pr-review mode (post-implementation craft pass)
# ---------------------------------------------------------------------------


class PrReviewPromptTests(unittest.TestCase):
    """Slice 031-01 AC #1: `review.py pr-review <spec> <slice> <deliverable>...`
    builds a self-contained prompt that:
      - tells the reviewer it's seeing the work for the first time
      - cites the deliverable file paths verbatim
      - does NOT re-evaluate ACs (that's the compliance pass's job)
      - names the four canonical output buckets (scope / blockers / nits /
        strengths) the `jig:pr-review` skill produces
      - instructs the reviewer to apply the craft concerns from the
        most-specific `pr-review` SKILL.md reachable
      - wraps the output in the standard VERDICT/REASONING/SPECIFIC
        ISSUES/RECONCILIATION NOTES envelope
      - tags SPECIFIC ISSUES entries [blocker]/[nit]/[strength]
    """

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="jig-rev-prr-")
        self.spec = Path(self.tmpdir) / "spec.md"
        write_synthetic_spec(self.spec, "031-01 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _prompt(self, *extra_args: str):
        result = run_review(
            "pr-review", str(self.spec), "031-01",
            "skills/foo/foo.py", "skills/foo/test_foo.py", *extra_args,
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        return result.stdout

    # AC #1 — standard preamble
    def test_includes_standard_preamble(self):
        prompt = self._prompt()
        self.assertIn("You are an independent reviewer", prompt)
        self.assertIn("seeing this work for the first time", prompt)

    # AC #1 — cites deliverable paths verbatim
    def test_lists_deliverable_paths_verbatim(self):
        prompt = self._prompt()
        self.assertIn("skills/foo/foo.py", prompt)
        self.assertIn("skills/foo/test_foo.py", prompt)

    # AC #1 — does NOT re-evaluate ACs
    def test_does_not_re_evaluate_acceptance_criteria(self):
        prompt = self._prompt()
        # The compliance pass owns AC re-evaluation; the craft pass must NOT
        # tell the reviewer to walk each AC.
        self.assertNotRegex(
            prompt,
            r"(?i)for\s+each\s+acceptance\s+criterion",
            "pr-review prompt must not re-evaluate ACs — that's the "
            "compliance pass's job (031-01 AC #1)",
        )

    # AC #1 — names the four canonical output buckets
    def test_names_four_output_buckets(self):
        prompt = self._prompt()
        for bucket in ("Scope", "Blockers", "Nits", "Strengths"):
            self.assertIn(
                bucket, prompt,
                f"pr-review prompt must name the '{bucket}' output bucket "
                f"(031-01 AC #1: scope / blockers / nits / strengths)",
            )

    # AC #1 — instructs reviewer to apply pr-review skill's craft concerns
    def test_instructs_reviewer_to_apply_pr_review_skill(self):
        prompt = self._prompt()
        # The prompt must point the reviewer at the `pr-review` SKILL.md so
        # the most-specific installed one wins (031-01 AC #4).
        self.assertRegex(
            prompt,
            r"(?is)pr-review.*SKILL\.md",
            "pr-review prompt must instruct reviewer to apply the most-"
            "specific `pr-review` SKILL.md concerns (031-01 AC #1 + #4)",
        )

    # AC #1 — wraps output in canonical envelope
    def test_includes_verdict_envelope(self):
        prompt = self._prompt()
        for marker in ("VERDICT", "REASONING", "SPECIFIC ISSUES",
                       "RECONCILIATION NOTES"):
            self.assertIn(
                marker, prompt,
                f"pr-review prompt must wrap output in the canonical "
                f"envelope; missing marker: {marker} (031-01 AC #1)",
            )
        # And the verdict options must be the same enumerated set
        self.assertRegex(prompt, r"pass\s*\|\s*fail\s*\|\s*needs-changes")

    # AC #1 — SPECIFIC ISSUES entries tagged [blocker] / [nit] / [strength]
    def test_specific_issues_entries_tagged(self):
        prompt = self._prompt()
        # The prompt must instruct the reviewer to tag SPECIFIC ISSUES
        # entries [blocker] / [nit] / [strength] so the workflow can
        # decide what blocks vs. becomes a reconciliation-log entry.
        for tag in ("[blocker]", "[nit]", "[strength]"):
            self.assertIn(
                tag, prompt,
                f"pr-review prompt must instruct reviewer to tag SPECIFIC "
                f"ISSUES entries with {tag} (031-01 AC #1)",
            )

    # AC #5 — read-only constraint (inherited from preamble + prohibitions)
    def test_includes_read_only_directive(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)do not\s+(?:write|modify|edit).+files?|read-only",
        )

    # Spec 097-02 AC #2 — the craft prompt poses the vacuous-test question too.
    def test_asks_vacuous_test_question(self):
        prompt = self._prompt()
        self.assertIn(
            VACUOUS_TEST_ANCHOR, normalize_ws(prompt),
            "pr-review prompt must ask whether each test would still pass if "
            "the feature under test were deleted (spec 097-02 AC #2)",
        )

    # Spec path appears for context
    def test_includes_spec_path(self):
        prompt = self._prompt()
        self.assertIn(str(self.spec), prompt)

    # Slice label appears for context
    def test_includes_slice_label(self):
        prompt = self._prompt()
        self.assertIn("031-01", prompt)

    # CLI surface — requires at least one deliverable
    def test_pr_review_requires_at_least_one_deliverable(self):
        result = run_review("pr-review", str(self.spec), "031-01")
        self.assertNotEqual(result.returncode, 0)

    # CLI surface — fails cleanly on missing spec
    def test_pr_review_refuses_missing_spec(self):
        missing = Path(self.tmpdir) / "nope.md"
        result = run_review("pr-review", str(missing), "031-01", "x.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())

    # CLI surface — fails cleanly on unknown slice
    def test_pr_review_refuses_unknown_slice(self):
        result = run_review("pr-review", str(self.spec), "999-99", "x.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())


class PrReviewSubagentTypeTests(unittest.TestCase):
    """Slice 031-01 AC #2: `review.py subagent-type pr-review` returns the
    same precedence the existing `subagent-type` subcommand uses for
    `jig:reviewer` (plugin) vs. `general-purpose` (running from source)."""

    def _run(self, *args: str, env_overrides=None, drop_plugin_root: bool = False):
        env = os.environ.copy()
        if drop_plugin_root:
            env.pop("CLAUDE_PLUGIN_ROOT", None)
        if env_overrides:
            env.update(env_overrides)
        return subprocess.run(
            [sys.executable, str(REVIEW), *args],
            capture_output=True, text=True, env=env,
        )

    def test_pr_review_returns_reviewer_when_plugin_root_set(self):
        # AC #2: same precedence rule as implementation/reconciliation
        result = self._run(
            "subagent-type", "pr-review",
            env_overrides={"CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )
        self.assertEqual(result.returncode, 0, msg=f"stderr: {result.stderr}")
        self.assertEqual(result.stdout.strip(), "reviewer")

    def test_pr_review_returns_general_purpose_when_plugin_root_unset(self):
        result = self._run("subagent-type", "pr-review", drop_plugin_root=True)
        self.assertEqual(result.returncode, 0, msg=f"stderr: {result.stderr}")
        self.assertEqual(result.stdout.strip(), "general-purpose")

    def test_pr_review_returns_general_purpose_when_reviewer_missing(self):
        with tempfile.TemporaryDirectory() as td:
            result = self._run(
                "subagent-type", "pr-review",
                env_overrides={"CLAUDE_PLUGIN_ROOT": td},
            )
            self.assertEqual(result.returncode, 0,
                             msg=f"stderr: {result.stderr}")
            self.assertEqual(result.stdout.strip(), "general-purpose")


# ---------------------------------------------------------------------------
# Slice 031-02 — arch-review mode (post-implementation arch pass, on-demand)
# ---------------------------------------------------------------------------


class ArchReviewPromptTests(unittest.TestCase):
    """Slice 031-02 AC #2: `review.py arch-review <spec> <slice> <deliverable>...`
    builds a self-contained prompt that:
      - tells the reviewer it's seeing the work for the first time
      - cites the deliverable file paths verbatim
      - does NOT re-evaluate ACs (compliance pass's job)
      - names the four canonical arch-review output buckets (summary /
        strengths / concerns / open questions) the `jig:arch-review`
        skill produces
      - instructs the reviewer to apply arch concerns from the
        most-specific `arch-review` SKILL.md reachable
      - wraps output in the same VERDICT/REASONING/SPECIFIC ISSUES/
        RECONCILIATION NOTES envelope as `pr-review`
    """

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="jig-rev-arr-")
        self.spec = Path(self.tmpdir) / "spec.md"
        write_synthetic_spec(self.spec, "031-02 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _prompt(self, *extra_args: str):
        result = run_review(
            "arch-review", str(self.spec), "031-02",
            "skills/foo/foo.py", "skills/foo/test_foo.py", *extra_args,
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        return result.stdout

    # AC #2 — standard preamble
    def test_includes_standard_preamble(self):
        prompt = self._prompt()
        self.assertIn("You are an independent reviewer", prompt)
        self.assertIn("seeing this work for the first time", prompt)

    # AC #2 — cites deliverable paths verbatim
    def test_lists_deliverable_paths_verbatim(self):
        prompt = self._prompt()
        self.assertIn("skills/foo/foo.py", prompt)
        self.assertIn("skills/foo/test_foo.py", prompt)

    # AC #2 — does NOT re-evaluate ACs
    def test_does_not_re_evaluate_acceptance_criteria(self):
        prompt = self._prompt()
        # The compliance pass owns AC re-evaluation; the arch pass must NOT
        # tell the reviewer to walk each AC.
        self.assertNotRegex(
            prompt,
            r"(?i)for\s+each\s+acceptance\s+criterion",
            "arch-review prompt must not re-evaluate ACs — that's the "
            "compliance pass's job (031-02 AC #2)",
        )

    # AC #2 — names the four canonical arch output buckets
    def test_names_four_output_buckets(self):
        prompt = self._prompt()
        for bucket in ("Summary", "Strengths", "Concerns", "Open questions"):
            self.assertIn(
                bucket, prompt,
                f"arch-review prompt must name the '{bucket}' output bucket "
                f"(031-02 AC #2: summary / strengths / concerns / open questions)",
            )

    # Spec 109-01 — the arch pass evaluates for leanness / minimal-viable
    # architecture (over-engineering, premature abstraction, speculative
    # generality), anchored to still satisfying the ACs.
    def test_evaluates_for_leanness(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt,
            r"(?i)simpler\s+architecture",
            "arch-review prompt must ask whether a simpler architecture "
            "satisfies the ACs (spec 109-01)",
        )
        self.assertRegex(
            prompt,
            r"(?i)over-engineer|premature abstraction|speculative generality",
            "arch-review prompt must direct the reviewer to flag "
            "over-engineering / premature abstraction / speculative "
            "generality (spec 109-01)",
        )
        # Anchored to the ACs — leaner-that-still-passes, not lean-at-any-cost.
        # Discriminating: the anchor phrase must CO-OCCUR with the leanness
        # directive, not merely appear somewhere in the prompt ("acceptance
        # criteria" also occurs at the unrelated "do NOT re-evaluate the
        # acceptance criteria" line). Requiring "simpler architecture" and
        # "acceptance criteria" within one window fails if the anchor is
        # stripped from the leanness bullet specifically.
        self.assertRegex(
            prompt,
            r"(?is)simpler\s+architecture.{0,300}acceptance criteria",
            "the leanness directive must be anchored to satisfying the "
            "acceptance criteria, not stripping required behavior (109-01)",
        )

    # AC #2 — instructs reviewer to apply arch-review skill's concerns
    def test_instructs_reviewer_to_apply_arch_review_skill(self):
        prompt = self._prompt()
        # The prompt must point the reviewer at the `arch-review` SKILL.md
        # so the most-specific installed one wins.
        self.assertRegex(
            prompt,
            r"(?is)arch-review.*SKILL\.md",
            "arch-review prompt must instruct reviewer to apply the most-"
            "specific `arch-review` SKILL.md concerns (031-02 AC #2)",
        )

    # AC #2 — wraps output in canonical envelope
    def test_includes_verdict_envelope(self):
        prompt = self._prompt()
        for marker in ("VERDICT", "REASONING", "SPECIFIC ISSUES",
                       "RECONCILIATION NOTES"):
            self.assertIn(
                marker, prompt,
                f"arch-review prompt must wrap output in the canonical "
                f"envelope; missing marker: {marker} (031-02 AC #2)",
            )
        self.assertRegex(prompt, r"pass\s*\|\s*fail\s*\|\s*needs-changes")

    # AC #2 — read-only directive (inherited from preamble + prohibitions)
    def test_includes_read_only_directive(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)do not\s+(?:write|modify|edit).+files?|read-only",
        )

    # Spec path appears for context
    def test_includes_spec_path(self):
        prompt = self._prompt()
        self.assertIn(str(self.spec), prompt)

    # Slice label appears for context
    def test_includes_slice_label(self):
        prompt = self._prompt()
        self.assertIn("031-02", prompt)

    # CLI surface — requires at least one deliverable
    def test_arch_review_requires_at_least_one_deliverable(self):
        result = run_review("arch-review", str(self.spec), "031-02")
        self.assertNotEqual(result.returncode, 0)

    # CLI surface — fails cleanly on missing spec
    def test_arch_review_refuses_missing_spec(self):
        missing = Path(self.tmpdir) / "nope.md"
        result = run_review("arch-review", str(missing), "031-02", "x.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())

    # CLI surface — fails cleanly on unknown slice
    def test_arch_review_refuses_unknown_slice(self):
        result = run_review("arch-review", str(self.spec), "999-99", "x.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())


class ArchReviewSubagentTypeTests(unittest.TestCase):
    """Slice 031-02 AC #3: `review.py subagent-type arch-review` returns the
    same precedence the existing `subagent-type` subcommand uses for
    `jig:reviewer` (plugin) vs. `general-purpose` (running from source)."""

    def _run(self, *args: str, env_overrides=None, drop_plugin_root: bool = False):
        env = os.environ.copy()
        if drop_plugin_root:
            env.pop("CLAUDE_PLUGIN_ROOT", None)
        if env_overrides:
            env.update(env_overrides)
        return subprocess.run(
            [sys.executable, str(REVIEW), *args],
            capture_output=True, text=True, env=env,
        )

    def test_arch_review_returns_reviewer_when_plugin_root_set(self):
        result = self._run(
            "subagent-type", "arch-review",
            env_overrides={"CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )
        self.assertEqual(result.returncode, 0, msg=f"stderr: {result.stderr}")
        self.assertEqual(result.stdout.strip(), "reviewer")

    def test_arch_review_returns_general_purpose_when_plugin_root_unset(self):
        result = self._run("subagent-type", "arch-review", drop_plugin_root=True)
        self.assertEqual(result.returncode, 0, msg=f"stderr: {result.stderr}")
        self.assertEqual(result.stdout.strip(), "general-purpose")

    def test_arch_review_returns_general_purpose_when_reviewer_missing(self):
        with tempfile.TemporaryDirectory() as td:
            result = self._run(
                "subagent-type", "arch-review",
                env_overrides={"CLAUDE_PLUGIN_ROOT": td},
            )
            self.assertEqual(result.returncode, 0,
                             msg=f"stderr: {result.stderr}")
            self.assertEqual(result.stdout.strip(), "general-purpose")


class FrameCritiquePromptTests(unittest.TestCase):
    """Slice 064-03 / ADR-0020 AC1: `review.py frame-critique <spec> <slice>
    <deliverable>...` builds a self-contained ADVERSARIAL prompt that:
      - directs the reviewer to find the single highest-risk load-bearing
        assumption and argue why it could be wrong
      - is explicitly NOT a conformance check / AC re-evaluation
      - wraps output in the canonical VERDICT envelope
    """

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="jig-rev-frame-")
        self.spec = Path(self.tmpdir) / "spec.md"
        write_synthetic_spec(self.spec, "064-03 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _prompt(self, *extra_args: str):
        result = run_review(
            "frame-critique", str(self.spec), "064-03",
            "skills/foo/foo.py", "skills/foo/test_foo.py", *extra_args,
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        return result.stdout

    def test_includes_standard_preamble(self):
        prompt = self._prompt()
        self.assertIn("You are an independent reviewer", prompt)
        self.assertIn("seeing this work for the first time", prompt)

    def test_lists_deliverable_paths_verbatim(self):
        prompt = self._prompt()
        self.assertIn("skills/foo/foo.py", prompt)
        self.assertIn("skills/foo/test_foo.py", prompt)

    # AC1 — adversarial: hunt the load-bearing assumption most likely wrong.
    def test_directs_reviewer_to_attack_load_bearing_assumption(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)load-bearing assumption",
            "frame-critique prompt must direct the reviewer at the "
            "load-bearing assumption (064-03 AC1)",
        )
        self.assertRegex(
            prompt, r"(?i)(most likely.*wrong|likely to be wrong|could be wrong)",
            "frame-critique prompt must ask WHY the assumption could be wrong",
        )

    # AC1 — explicitly NOT a conformance check.
    def test_explicitly_not_a_conformance_check(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)not\s+a\s+conformance\s+check",
            "frame-critique prompt must say it is NOT a conformance check "
            "(064-03 AC1)",
        )
        # And it must NOT re-evaluate ACs (that's the compliance pass).
        self.assertNotRegex(
            prompt, r"(?i)for\s+each\s+acceptance\s+criterion",
            "frame-critique must not re-evaluate ACs — it hunts the frame",
        )

    # AC1 — distinct from arch-review/pr-review (adversarial framing).
    def test_distinct_adversarial_framing_vs_conformance(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)adversarial",
            "frame-critique must frame itself as the adversarial pass",
        )
        # It runs pre-implementation: assert it says so.
        self.assertRegex(
            prompt, r"(?i)(no implementation yet|before implementation|"
                    r"pre-implementation)",
            "frame-critique must state it runs before any implementation",
        )

    def test_includes_verdict_envelope(self):
        prompt = self._prompt()
        for marker in ("VERDICT", "REASONING", "SPECIFIC ISSUES"):
            self.assertIn(marker, prompt,
                          f"frame-critique missing envelope marker: {marker}")
        self.assertRegex(prompt, r"pass\s*\|\s*fail\s*\|\s*needs-changes")

    def test_includes_read_only_directive(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)do not\s+(?:write|modify|edit).+files?|read-only",
        )

    def test_includes_spec_path(self):
        self.assertIn(str(self.spec), self._prompt())

    def test_includes_slice_label(self):
        self.assertIn("064-03", self._prompt())

    # No richer-skill detection wired (no standard external equivalent).
    def test_no_richer_skill_detection(self):
        prompt = self._prompt()
        self.assertNotRegex(
            prompt, r"(?i)richer.*frame-critique.*installed",
            "frame-critique must not detect a richer skill (none exists)",
        )

    def test_frame_critique_requires_at_least_one_deliverable(self):
        result = run_review("frame-critique", str(self.spec), "064-03")
        self.assertNotEqual(result.returncode, 0)

    def test_frame_critique_refuses_missing_spec(self):
        missing = Path(self.tmpdir) / "nope.md"
        result = run_review("frame-critique", str(missing), "064-03", "x.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())

    def test_frame_critique_refuses_unknown_slice(self):
        result = run_review("frame-critique", str(self.spec), "999-99", "x.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())


class FrameCritiqueEvidenceRoundTripTests(unittest.TestCase):
    """Slice 064-03 AC4: a frame-critique verdict round-trips through
    record-review → file at reviews/slice-NN-frame-critique.md →
    check-reviews --stage READY_FOR_REVIEW clears."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-frame-rt-"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _record(self, spec, slice_frag, verdict):
        return subprocess.run(
            [sys.executable, str(REVIEW), "record-review",
             str(spec), slice_frag, "--pass", "frame-critique",
             "--verdict", verdict, "--reviewer", "jig:reviewer",
             "--prompt-source", "review.py frame-critique x",
             "--summary-file", "-"],
            input="## VERDICT\n" + verdict + "\n", capture_output=True,
            text=True, env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )

    def _check(self, spec, slice_frag, stage="READY_FOR_REVIEW"):
        return subprocess.run(
            [sys.executable, str(REVIEW), "check-reviews",
             str(spec), slice_frag, "--stage", stage],
            capture_output=True, text=True,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )

    def test_record_lands_at_frame_critique_path(self):
        spec = _make_spec_with_slice(self.tmp / "064-a", "03", "foo",
                                     frame_review=True)
        r = self._record(spec, "0XX-03", "pass")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        f = spec.parent / "reviews" / "slice-03-frame-critique.md"
        self.assertTrue(f.is_file(), f"missing evidence file: {f}")

    def test_check_clears_after_passing_frame_verdict(self):
        spec = _make_spec_with_slice(self.tmp / "064-b", "03", "foo",
                                     frame_review=True)
        self._record(spec, "0XX-03", "pass")
        r = self._check(spec, "0XX-03")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")

    def test_check_blocks_when_frame_missing(self):
        spec = _make_spec_with_slice(self.tmp / "064-c", "03", "foo",
                                     frame_review=True)
        r = self._check(spec, "0XX-03")
        self.assertEqual(r.returncode, 2)
        self.assertIn("frame-critique", r.stderr)

    def test_check_clears_when_unflagged(self):
        # No frame_review flag → no required passes → clears freely.
        spec = _make_spec_with_slice(self.tmp / "064-d", "03", "foo",
                                     frame_review=False)
        r = self._check(spec, "0XX-03")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")


class DesignReviewPromptTests(unittest.TestCase):
    """Slice 071-01 AC1: `review.py design-review <spec> <slice>
    <deliverable>...` builds a self-contained, ATTEST-ONLY prompt that:
      - tells the reviewer it is seeing the work for the first time
      - cites the deliverable file paths verbatim
      - directs the reviewer to LOCATE and READ the external design-fidelity
        eval evidence (frozen config threshold + ledger composite)
      - directs the reviewer to ATTEST (do not re-derive): confirm the eval
        actually RAN, is NON-STALE, is HONEST (env_error ≠ pass / ≠ 0.0),
        composite >= the eval's own threshold — and RECORD that verdict
      - explicitly forbids re-running / re-deriving / re-judging the eval
        (servo runs/scores; jig attests — ADR-0022 honesty boundary)
      - wraps output in the canonical VERDICT envelope
      - does NOT detect a richer external skill (no such category exists)
    """

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="jig-rev-design-")
        self.spec = Path(self.tmpdir) / "spec.md"
        write_synthetic_spec(self.spec, "071-01 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_ac10_generic_static_prompt_and_retirement_without_pilot_instructions(self):
        prompt = self._prompt()
        for text in ("jig/static-design-freshness/1", "vellum-confirmed-source/0.2",
                     "static-css-subset/1", "static-source-contract-app/1",
                     "gate_result", "current original", "git", "retired",
                     "read/hash", "required", "overall", "actual font faces"):
            self.assertIn(text, prompt)
        for text in ("ADR-0065", "119-", "old0065", "C1", "approved_card",
                     "explicitly selected Servo pilot"):
            self.assertNotIn(text, prompt)

    def test_ac10_design_bindings_reference_is_existing_absolute_helper_sibling(self):
        prompt = self._prompt()
        match = re.search(r"Read `([^`]*design-bindings\.md)` for the exact local", prompt)
        self.assertIsNotNone(match)
        guide = Path(match.group(1))
        self.assertTrue(guide.is_absolute(), "grammar reference must survive consumer cwd")
        self.assertEqual(guide, REVIEW.resolve().with_name("design-bindings.md"))
        self.assertTrue(guide.is_file(), "emitted grammar path must exist")

    def _prompt(self, *extra_args: str):
        result = run_review(
            "design-review", str(self.spec), "071-01",
            "skills/foo/foo.py", "skills/foo/test_foo.py", *extra_args,
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        return result.stdout

    def test_includes_standard_preamble(self):
        prompt = self._prompt()
        self.assertIn("You are an independent reviewer", prompt)
        self.assertIn("seeing this work for the first time", prompt)

    def test_lists_deliverable_paths_verbatim(self):
        prompt = self._prompt()
        self.assertIn("skills/foo/foo.py", prompt)
        self.assertIn("skills/foo/test_foo.py", prompt)

    # AC1 — attest-only: explicitly NOT re-derive / re-run / re-judge.
    def test_instructs_not_to_re_derive_the_eval(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)attest",
            "design-review prompt must frame itself as ATTEST-only (071-01)",
        )
        self.assertRegex(
            prompt, r"(?i)(do not|must not|never)\s+re-?(derive|run|judge|score)",
            "design-review prompt must instruct the reviewer NOT to "
            "re-derive / re-run / re-judge the eval (071-01 / ADR-0022)",
        )

    # AC1 — directs the reviewer at the external eval evidence.
    def test_points_at_external_eval_evidence(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)design-fidelity",
            "design-review prompt must point at the design-fidelity eval",
        )
        self.assertRegex(
            prompt, r"(?i)(ledger|composite|threshold)",
            "design-review prompt must name the eval's ledger / composite / "
            "threshold evidence (071-01 AC1)",
        )

    # AC1 — honesty: env_error / infra failure is NOT a pass and NOT 0.0.
    def test_honesty_env_error_not_a_pass(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)env_error",
            "design-review prompt must call out that an env_error / infra "
            "failure is NOT a pass (071-01 AC1 honesty)",
        )

    # AC1 — non-stale: frozen definition unchanged.
    def test_non_stale_frozen_definition(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)(non-stale|frozen|unchanged)",
            "design-review prompt must require the eval definition be "
            "frozen / non-stale (071-01 AC1)",
        )

    def test_includes_verdict_envelope(self):
        prompt = self._prompt()
        # Distinct, observable attest-only buckets (071-01 AC1): summary /
        # eval-ran / non-stale / threshold-met / verdict.
        for marker in ("VERDICT", "SUMMARY", "EVAL-RAN", "NON-STALE",
                       "THRESHOLD-MET"):
            self.assertIn(marker, prompt,
                          f"design-review missing envelope marker: {marker}")
        self.assertRegex(prompt, r"pass\s*\|\s*fail\s*\|\s*needs-changes")

    def test_includes_read_only_directive(self):
        prompt = self._prompt()
        self.assertRegex(
            prompt, r"(?i)do not\s+(?:write|modify|edit).+files?|read-only",
        )

    def test_does_not_re_evaluate_acceptance_criteria(self):
        prompt = self._prompt()
        self.assertNotRegex(
            prompt, r"(?i)for\s+each\s+acceptance\s+criterion",
            "design-review attests an eval verdict — it does not re-walk ACs",
        )

    def test_includes_spec_path(self):
        self.assertIn(str(self.spec), self._prompt())

    def test_includes_slice_label(self):
        self.assertIn("071-01", self._prompt())

    # AC1 — no richer-skill detection (no standard external category).
    def test_no_richer_skill_detection(self):
        prompt = self._prompt()
        self.assertNotRegex(
            prompt, r"(?i)richer.*design-review.*installed",
            "design-review must not detect a richer skill (none exists) — it "
            "attests jig's own eval evidence",
        )

    def test_design_review_requires_at_least_one_deliverable(self):
        result = run_review("design-review", str(self.spec), "071-01")
        self.assertNotEqual(result.returncode, 0)

    def test_design_review_refuses_missing_spec(self):
        missing = Path(self.tmpdir) / "nope.md"
        result = run_review("design-review", str(missing), "071-01", "x.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())

    def test_design_review_refuses_unknown_slice(self):
        result = run_review("design-review", str(self.spec), "999-99", "x.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())


class DesignReviewEvidenceRoundTripTests(unittest.TestCase):
    """Slice 071-01 AC4: a design-review verdict round-trips through
    record-review → file at reviews/slice-NN-design-review.md →
    check-reviews --stage REVIEWED clears (and re-validates at DONE)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-design-rt-"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _record(self, spec, slice_frag, pass_name, verdict):
        return subprocess.run(
            [sys.executable, str(REVIEW), "record-review",
             str(spec), slice_frag, "--pass", pass_name,
             "--verdict", verdict, "--reviewer", "jig:reviewer",
             "--prompt-source", "review.py design-review x",
             "--summary-file", "-"],
            input="## VERDICT\n" + verdict + "\n", capture_output=True,
            text=True, env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )

    def _check(self, spec, slice_frag, stage="REVIEWED"):
        return subprocess.run(
            [sys.executable, str(REVIEW), "check-reviews",
             str(spec), slice_frag, "--stage", stage],
            capture_output=True, text=True,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )

    def test_record_review_accepts_design_review_pass(self):
        # AC2: --pass choices come from _evidence.PASSES, so design-review
        # is accepted automatically.
        spec = _make_spec_with_slice(self.tmp / "070-a", "01", "foo",
                                     design_review=True)
        r = self._record(spec, "0XX-01", "design-review", "pass")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        f = spec.parent / "reviews" / "slice-01-design-review.md"
        self.assertTrue(f.is_file(), f"missing evidence file: {f}")

    def test_check_blocks_when_design_review_missing(self):
        spec = _make_spec_with_slice(self.tmp / "070-b", "01", "foo",
                                     design_review=True)
        self._record(spec, "0XX-01", "compliance", "pass")
        self._record(spec, "0XX-01", "craft", "pass")
        r = self._check(spec, "0XX-01")
        self.assertEqual(r.returncode, 2)
        self.assertIn("design-review", r.stderr)

    def test_check_clears_after_passing_design_verdict(self):
        spec = _make_spec_with_slice(self.tmp / "070-c", "01", "foo",
                                     design_review=True)
        self._record(spec, "0XX-01", "compliance", "pass")
        self._record(spec, "0XX-01", "craft", "pass")
        self._record(spec, "0XX-01", "design-review", "pass")
        r = self._check(spec, "0XX-01")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")

    def test_check_clears_when_unflagged(self):
        spec = _make_spec_with_slice(self.tmp / "070-d", "01", "foo",
                                     design_review=False)
        self._record(spec, "0XX-01", "compliance", "pass")
        self._record(spec, "0XX-01", "craft", "pass")
        r = self._check(spec, "0XX-01")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")


class FrameCritiqueAdrCliTests(unittest.TestCase):
    """Slice 064-05: `review.py frame-critique <adr-path>` (no slice) builds an
    ADR frame-critique prompt — the command the accept-gate's refusal message
    advertises. ADRs aren't sliced, so find_slice_label must be skipped."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-frame-adr-cli-"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args):
        return subprocess.run(
            [sys.executable, str(REVIEW), "frame-critique", *args],
            capture_output=True, text=True,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )

    def test_builds_prompt_for_adr_target_without_slice(self):
        adr = self.tmp / "adr-0099-some-decision.md"
        adr.write_text("---\nstatus: Proposed\nframe_review: true\n---\n\n"
                       "# ADR-0099\n\n## Context\n\nx.\n")
        r = self._run(str(adr))
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        # Adversarial framing + the ADR label, the ADR listed as deliverable.
        self.assertIn("ADR-0099", r.stdout)
        self.assertIn("frame-critique pass", r.stdout)
        self.assertIn("adr-0099-some-decision.md", r.stdout)

    def test_spec_target_without_slice_errors(self):
        spec = self.tmp / "spec.md"
        spec.write_text("---\nstatus: DRAFT\n---\n\n# Spec X\n\n"
                        "## Slice 001-01 — a\n\n**Goal:** x.\n")
        r = self._run(str(spec))  # no slice fragment, not an ADR
        self.assertEqual(r.returncode, 2)
        self.assertIn("slice", r.stderr.lower())


class CodeHealthPromptTests(unittest.TestCase):
    """Slice 060-05 AC1/AC2: `review.py code-health <spec> <slice>
    <deliverable>... [--summary-file PATH]` builds a self-contained prompt
    that:
      - feeds in the spec + slice + deliverable paths + the health.py summary
      - states the spine ran health.py (the read-only reviewer must NOT)
      - asks for the duplication / complexity / lint judgment a tool can't make
      - tags SPECIFIC ISSUES with [blocker]/[nit]/[strength]
      - wraps output in the standard VERDICT envelope
    """

    SUMMARY = "lint: 3 findings (C901 x2, PLR0913 x1); duplication: 2 clones"

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="jig-rev-ch-")
        self.spec = Path(self.tmpdir) / "spec.md"
        write_synthetic_spec(self.spec, "060-05 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def _prompt(self, summary: str = None):
        sfile = Path(self.tmpdir) / "summary.txt"
        sfile.write_text(self.SUMMARY if summary is None else summary)
        result = run_review(
            "code-health", str(self.spec), "060-05",
            "skills/foo/foo.py", "skills/foo/test_foo.py",
            "--summary-file", str(sfile),
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        return result.stdout

    def test_includes_standard_preamble(self):
        prompt = self._prompt()
        self.assertIn("You are an independent reviewer", prompt)

    def test_includes_spec_path(self):
        prompt = self._prompt()
        self.assertIn(str(self.spec), prompt)

    def test_includes_slice_label(self):
        prompt = self._prompt()
        self.assertIn("060-05", prompt)

    def test_lists_deliverable_paths_verbatim(self):
        prompt = self._prompt()
        self.assertIn("skills/foo/foo.py", prompt)
        self.assertIn("skills/foo/test_foo.py", prompt)

    def test_injects_summary_text(self):
        prompt = self._prompt()
        self.assertIn(self.SUMMARY, prompt)

    def test_states_spine_ran_the_tool(self):
        prompt = self._prompt()
        # AC2: the reviewer must be told health.py was already run and it
        # must NOT run it (read-only, no Bash).
        self.assertRegex(
            prompt,
            r"(?is)health\.py.*(already\s+been\s+run|run by the).*",
            "prompt must state health.py was run by the spine/orchestrator",
        )
        self.assertRegex(
            prompt, r"(?i)(no Bash|must NOT (try to )?run|read-only)",
            "prompt must tell the reviewer not to run health.py itself",
        )

    def test_asks_for_duplication_and_complexity_judgment(self):
        prompt = self._prompt()
        self.assertRegex(prompt, r"(?i)duplication")
        self.assertRegex(prompt, r"(?i)complexity")
        self.assertIn("ADR-0002", prompt)

    def test_tags_blocker_nit_strength(self):
        prompt = self._prompt()
        for tag in ("[blocker]", "[nit]", "[strength]"):
            self.assertIn(tag, prompt,
                          f"prompt must instruct the {tag} tag")

    def test_includes_verdict_envelope(self):
        prompt = self._prompt()
        for marker in ("VERDICT", "REASONING", "SPECIFIC ISSUES",
                       "RECONCILIATION NOTES"):
            self.assertIn(marker, prompt, f"missing envelope marker: {marker}")
        self.assertRegex(prompt, r"pass\s*\|\s*fail\s*\|\s*needs-changes")

    def test_does_not_re_evaluate_acceptance_criteria(self):
        prompt = self._prompt()
        self.assertNotRegex(
            prompt, r"(?i)for\s+each\s+acceptance\s+criterion",
            "code-health prompt must not re-evaluate ACs",
        )

    def test_summary_read_from_stdin_when_requested(self):
        # Bug 017 amendment to slice 060-05: stdin injection still works, but
        # it must be asked for with `--summary-file -`. The old implicit
        # fallback read stdin whenever it was not a terminal, which blocked
        # forever on a pipe nobody closed.
        env = os.environ.copy()
        env["CLAUDE_PLUGIN_ROOT"] = str(REPO_ROOT)
        result = subprocess.run(
            [sys.executable, str(REVIEW), "code-health", str(self.spec),
             "060-05", "skills/foo/foo.py", "--summary-file", "-",
             "--richer-skill", "none", "--non-interactive"],
            input="STDIN-SUMMARY-SENTINEL\n",
            capture_output=True, text=True, env=env,
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        self.assertIn("STDIN-SUMMARY-SENTINEL", result.stdout)

    def test_requires_at_least_one_deliverable(self):
        env = os.environ.copy()
        env["CLAUDE_PLUGIN_ROOT"] = str(REPO_ROOT)
        result = subprocess.run(
            [sys.executable, str(REVIEW), "code-health", str(self.spec),
             "060-05"],
            input="", capture_output=True, text=True, env=env,
        )
        self.assertNotEqual(result.returncode, 0)

    def test_refuses_missing_spec(self):
        missing = Path(self.tmpdir) / "nope.md"
        result = run_review("code-health", str(missing), "060-05", "x.py")
        self.assertEqual(result.returncode, 2)
        self.assertIn("not found", result.stderr.lower())

    def test_empty_summary_degrades_gracefully(self):
        # AC2 graceful-degrade: no summary provided (no --summary-file at all;
        # stdin is not consulted since bug 017) → the prompt still builds
        # (exit 0) and tells the reviewer to judge on the deliverables, rather
        # than emitting an empty/blank summary block.
        env = os.environ.copy()
        env["CLAUDE_PLUGIN_ROOT"] = str(REPO_ROOT)
        result = subprocess.run(
            [sys.executable, str(REVIEW), "code-health", str(self.spec),
             "060-05", "skills/foo/foo.py",
             "--richer-skill", "none", "--non-interactive"],
            input="", capture_output=True, text=True, env=env,
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        self.assertIn("no health.py summary", result.stdout.lower())

    def test_missing_summary_file_errors(self):
        # --summary-file pointing at a nonexistent path → clean exit-2
        # ReviewError, not a traceback.
        missing = Path(self.tmpdir) / "no-such-summary.txt"
        result = run_review(
            "code-health", str(self.spec), "060-05", "skills/foo/foo.py",
            "--summary-file", str(missing),
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("summary file not found", result.stderr.lower())
        self.assertNotIn("traceback", result.stderr.lower())


class CodeHealthSubagentTypeTests(unittest.TestCase):
    """Slice 060-05: `review.py subagent-type code-health` returns the same
    reviewer/general-purpose precedence as the other modes."""

    def _run(self, *args, env_overrides=None, drop_plugin_root=False):
        env = os.environ.copy()
        if drop_plugin_root:
            env.pop("CLAUDE_PLUGIN_ROOT", None)
        if env_overrides:
            env.update(env_overrides)
        return subprocess.run(
            [sys.executable, str(REVIEW), *args],
            capture_output=True, text=True, env=env,
        )

    def test_returns_reviewer_when_plugin_root_set(self):
        result = self._run(
            "subagent-type", "code-health",
            env_overrides={"CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )
        self.assertEqual(result.returncode, 0, msg=f"stderr: {result.stderr}")
        self.assertEqual(result.stdout.strip(), "reviewer")

    def test_returns_general_purpose_when_plugin_root_unset(self):
        result = self._run("subagent-type", "code-health", drop_plugin_root=True)
        self.assertEqual(result.returncode, 0, msg=f"stderr: {result.stderr}")
        self.assertEqual(result.stdout.strip(), "general-purpose")


class SpecWorkflowSkillThreePassTests(unittest.TestCase):
    """Slice 031-01 AC #3 + AC #6: `skills/spec-workflow/SKILL.md`
    § "After implementation" documents the three-pass flow:
      1. Compliance (jig:independent-review) — always.
      2. Craft (pr-review) — always.
      3. (Slice 031-02 adds arch — out of scope here.)

    The SKILL.md prose must:
      - mention BOTH the compliance and craft passes under
        "After implementation"
      - name the order (compliance → craft)
      - name the block rule (only `pass` clears; spec 122-03 aligned the
        prose with ADR-0014 §3)
    """

    SKILL_MD = REPO_ROOT / "skills" / "spec-workflow" / "SKILL.md"

    def setUp(self):
        self.skill = self.SKILL_MD.read_text()

    def _after_implementation_section(self) -> str:
        """Slice the SKILL.md to just the `### After implementation`
        section (up to the next `### ` or `## ` heading)."""
        m = re.search(
            r"(?m)^###\s+After\s+implementation\s*$", self.skill,
        )
        self.assertIsNotNone(m, "SKILL.md must have '### After implementation'")
        rest = self.skill[m.end():]
        nxt = re.search(r"(?m)^(?:###|##)\s", rest)
        return rest[: nxt.start()] if nxt else rest

    def test_after_implementation_mentions_both_passes(self):
        section = self._after_implementation_section()
        section_lower = section.lower()
        # Compliance pass
        self.assertIn(
            "independent-review", section_lower,
            "After implementation must name the compliance pass via "
            "jig:independent-review (031-01 AC #3)",
        )
        # Craft pass
        self.assertIn(
            "pr-review", section_lower,
            "After implementation must name the craft pass via "
            "pr-review (031-01 AC #3)",
        )

    def test_after_implementation_names_pass_order(self):
        section = self._after_implementation_section()
        # The order must be discoverable: compliance must appear before craft
        compliance_pos = section.lower().find("independent-review")
        craft_pos = section.lower().find("pr-review")
        self.assertGreater(compliance_pos, -1)
        self.assertGreater(craft_pos, -1)
        self.assertLess(
            compliance_pos, craft_pos,
            "SKILL.md must document compliance → craft order "
            "(031-01 AC #3: compliance first, then craft)",
        )

    def test_after_implementation_names_block_rule(self):
        section = self._after_implementation_section()
        # The block rule: any `fail` / `needs-changes` blocks (ADR-0014 §3).
        # Look for "fail" + "block" in the prose.
        self.assertRegex(
            section,
            r"(?is)fail.*block|block.*fail",
            "After implementation must name the block rule "
            "(any `fail` blocks REVIEWED transition) (031-01 AC #3)",
        )

    # Slice 031-02 AC #5 + AC #6 — conditional arch pass documented
    def test_after_implementation_documents_conditional_arch_pass(self):
        section = self._after_implementation_section()
        section_lower = section.lower()
        # The arch pass must appear under "After implementation"
        self.assertIn(
            "arch-review", section_lower,
            "After implementation must name the conditional arch pass "
            "via arch-review (031-02 AC #5)",
        )
        # And it must be gated on `arch_review:` frontmatter
        self.assertIn(
            "arch_review", section,
            "After implementation must name the `arch_review:` "
            "frontmatter flag that gates the arch pass (031-02 AC #5)",
        )

    def test_arch_pass_appears_after_craft_pass(self):
        section = self._after_implementation_section()
        # Order: compliance → craft → arch
        craft_pos = section.lower().find("pr-review")
        arch_pos = section.lower().find("arch-review")
        self.assertGreater(craft_pos, -1)
        self.assertGreater(arch_pos, -1)
        self.assertLess(
            craft_pos, arch_pos,
            "SKILL.md must document craft → arch order "
            "(031-02 AC #5: arch pass runs after craft pass)",
        )


# ---------------------------------------------------------------------------
# Slice 043-04 — test-quality snapshot injection into implementation prompt
# ---------------------------------------------------------------------------


TEST_QUALITY_HEADING = "## Test-quality snapshot"
TEST_QUALITY_UNAVAIL_PREFIX = "_Test-quality snapshot unavailable"


def _run_git(cwd, *args):
    return subprocess.run(
        ["git", *args],
        cwd=cwd, capture_output=True, text=True, check=True,
        env={
            **os.environ,
            "GIT_AUTHOR_NAME": "Test",
            "GIT_AUTHOR_EMAIL": "test@example.com",
            "GIT_COMMITTER_NAME": "Test",
            "GIT_COMMITTER_EMAIL": "test@example.com",
        },
    )


def _make_repo_with_diff(root: Path) -> None:
    """Initialize a tmp git repo with a `main` branch, an initial commit,
    a feature branch with an added test file. The test file is committed
    so `git diff <merge-base>...HEAD` returns the diff."""
    _run_git(root, "init", "-q", "-b", "main")
    _run_git(root, "config", "user.email", "test@example.com")
    _run_git(root, "config", "user.name", "Test")
    (root / "README.md").write_text("baseline\n")
    _run_git(root, "add", "README.md")
    _run_git(root, "commit", "-q", "-m", "init")
    _run_git(root, "checkout", "-q", "-b", "feature")
    tests_dir = root / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_alpha.py").write_text(
        "def test_alpha():\n    assert True\n"
    )
    _run_git(root, "add", "tests/test_alpha.py")
    _run_git(root, "commit", "-q", "-m", "add tests")


def _make_repo_no_diff(root: Path) -> None:
    """Init a repo with a single commit on `main` and HEAD pointed at it
    — `git diff main...HEAD` is empty."""
    _run_git(root, "init", "-q", "-b", "main")
    _run_git(root, "config", "user.email", "test@example.com")
    _run_git(root, "config", "user.name", "Test")
    (root / "README.md").write_text("baseline\n")
    _run_git(root, "add", "README.md")
    _run_git(root, "commit", "-q", "-m", "init")


class TestQualitySnapshotHelperTests(unittest.TestCase):
    """Slice 043-04 AC #1 + #2 + #3: `_test_quality_snapshot_block(spec_path)`
    helper.

    - Happy path: tmp git repo with a slice-shaped diff → returns a block
      with the `## Test-quality snapshot (deterministic)` heading and the
      cite-or-stay-silent sentences.
    - Empty-diff path: tmp git repo with no diff against main → returns the
      `_Test-quality snapshot unavailable: <reason>._` single-line fallback.
    - Missing-merge-base path: tmp dir with no git → fallback single-line.
    """

    def setUp(self):
        self._tmpdirs: list[Path] = []

    def tearDown(self):
        import shutil
        for d in self._tmpdirs:
            shutil.rmtree(d, ignore_errors=True)

    def _import_review_module(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "review_module_043", REVIEW,
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    def test_helper_returns_block_when_diff_present(self):
        module = self._import_review_module()
        root = Path(tempfile.mkdtemp(prefix="jig-rev-tq-"))
        self._tmpdirs.append(root)
        _make_repo_with_diff(root)
        # Place the spec file inside the repo so the helper's CWD resolves.
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        block = module._test_quality_snapshot_block(spec)
        self.assertIn(TEST_QUALITY_HEADING, block)
        # YAML fence + the schema marker should both appear.
        self.assertIn("```yaml", block)
        self.assertIn("test-quality-snapshot:", block)
        # Cite-or-stay-silent sentences (AC #2)
        self.assertIn("cite the fired signal", block)
        self.assertIn(
            "absence of a signal is evidence of nothing-to-flag", block,
        )

    def test_helper_fallback_when_empty_diff(self):
        module = self._import_review_module()
        root = Path(tempfile.mkdtemp(prefix="jig-rev-tq-empty-"))
        self._tmpdirs.append(root)
        _make_repo_no_diff(root)
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        block = module._test_quality_snapshot_block(spec)
        self.assertIn(TEST_QUALITY_UNAVAIL_PREFIX, block)
        # The unavailable-line should NOT have a YAML fence.
        self.assertNotIn("```yaml", block)

    def test_helper_fallback_when_no_git_repo(self):
        module = self._import_review_module()
        root = Path(tempfile.mkdtemp(prefix="jig-rev-tq-nogit-"))
        self._tmpdirs.append(root)
        # No git init. Just a spec.
        spec = root / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        block = module._test_quality_snapshot_block(spec)
        self.assertIn(TEST_QUALITY_UNAVAIL_PREFIX, block)
        self.assertNotIn("```yaml", block)

    def test_helper_never_raises(self):
        """AC #3: prompt builder must not crash on the snapshot helper.
        Pass a non-existent path; helper must return a string."""
        module = self._import_review_module()
        block = module._test_quality_snapshot_block(
            Path("/no/such/path/spec.md"),
        )
        self.assertIsInstance(block, str)
        self.assertIn(TEST_QUALITY_UNAVAIL_PREFIX, block)

    def test_helper_fallback_when_applicable_false(self):
        """AC #3: a docs-only diff drives quality.py to emit
        `applicable: false` with a docs-only reason. The helper must
        surface that reason inline in the unavailable line.

        Closes the AC3 coverage gap flagged at review (the
        `applicable: false` branch was previously untested)."""
        module = self._import_review_module()
        root = Path(tempfile.mkdtemp(prefix="jig-rev-tq-docs-"))
        self._tmpdirs.append(root)
        # Repo with a docs-only diff between main and HEAD.
        _run_git(root, "init", "-q", "-b", "main")
        _run_git(root, "config", "user.email", "test@example.com")
        _run_git(root, "config", "user.name", "Test")
        (root / "README.md").write_text("baseline\n")
        _run_git(root, "add", "README.md")
        _run_git(root, "commit", "-q", "-m", "init")
        _run_git(root, "checkout", "-q", "-b", "feature")
        (root / "README.md").write_text("baseline\nupdated docs\n")
        _run_git(root, "add", "README.md")
        _run_git(root, "commit", "-q", "-m", "docs tweak")
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        block = module._test_quality_snapshot_block(spec)
        self.assertIn(TEST_QUALITY_UNAVAIL_PREFIX, block)
        self.assertIn("not applicable", block)
        # Reason from the YAML snapshot (docs-only-or-no-test-or-code-changes)
        # is surfaced inline so the reviewer knows why.
        self.assertIn("docs-only", block.lower())
        self.assertNotIn("```yaml", block)

    def test_helper_fallback_when_quality_py_exits_nonzero(self):
        """AC #3: simulate quality.py exiting non-zero. The git plumbing
        runs normally; only the quality.py subprocess returns rc != 0.
        Verifies the `quality.py exited non-zero` fallback message.

        Closes the AC3 coverage gap flagged at review."""
        from types import SimpleNamespace
        from unittest import mock
        module = self._import_review_module()
        root = Path(tempfile.mkdtemp(prefix="jig-rev-tq-nzexit-"))
        self._tmpdirs.append(root)
        _make_repo_with_diff(root)
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")

        real_run = module.subprocess.run

        def fake_run(cmd, *args, **kwargs):
            # Detect the quality.py call (third subprocess.run in the
            # helper) and return a non-zero exit; pass git calls through.
            if isinstance(cmd, (list, tuple)) and any(
                "quality.py" in str(c) for c in cmd
            ):
                return SimpleNamespace(returncode=2, stdout="", stderr="boom\n")
            return real_run(cmd, *args, **kwargs)

        with mock.patch.object(module.subprocess, "run", side_effect=fake_run):
            block = module._test_quality_snapshot_block(spec)
        self.assertIn(TEST_QUALITY_UNAVAIL_PREFIX, block)
        self.assertIn("exited non-zero", block)
        self.assertNotIn("```yaml", block)


class TestQualitySnapshotPromptPlacementTests(unittest.TestCase):
    """Slice 043-04 AC #1 + #4: the snapshot block lands in the
    implementation prompt only.

    Calls the prompt builders in-process so the helper's git-shell-out
    happens with the test's cwd (which may or may not be a git repo).
    The fallback path covers the no-diff / no-git cases — the assertion
    is on the heading or fallback, not on a fully-populated YAML."""

    def setUp(self):
        self._tmpdirs: list[Path] = []

    def tearDown(self):
        import shutil
        for d in self._tmpdirs:
            shutil.rmtree(d, ignore_errors=True)

    def _import_review_module(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "review_module_043_p", REVIEW,
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    def _make_repo_with_spec(self) -> Path:
        root = Path(tempfile.mkdtemp(prefix="jig-rev-tq-prompt-"))
        self._tmpdirs.append(root)
        _make_repo_with_diff(root)
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        return spec

    def test_impl_prompt_includes_snapshot_heading(self):
        module = self._import_review_module()
        spec = self._make_repo_with_spec()
        prompt = module.build_implementation_prompt(spec, "099-01 alpha", ["x.py"])
        # Either the heading (happy path) OR the fallback line — both are
        # acceptable evidence the snapshot wiring fired.
        self.assertTrue(
            TEST_QUALITY_HEADING in prompt
            or TEST_QUALITY_UNAVAIL_PREFIX in prompt,
            "implementation prompt must include the snapshot block "
            "(heading or fallback line) — AC #1",
        )
        # If the heading is present, the YAML fence must be too.
        if TEST_QUALITY_HEADING in prompt:
            self.assertIn("```yaml", prompt)

    def test_snapshot_lands_before_principles_check(self):
        """AC #1: 'between the `## Evaluate` block and the
        `_principles_check_block`.' The snapshot heading (or fallback)
        must precede the Principles-check bullet."""
        module = self._import_review_module()
        spec = self._make_repo_with_spec()
        prompt = module.build_implementation_prompt(spec, "099-01 alpha", ["x.py"])
        principles_pos = prompt.find("Principles check")
        self.assertGreater(principles_pos, -1, "principles block missing")
        # Find the snapshot marker — heading or fallback
        snap_pos = prompt.find(TEST_QUALITY_HEADING)
        if snap_pos < 0:
            snap_pos = prompt.find(TEST_QUALITY_UNAVAIL_PREFIX)
        self.assertGreater(snap_pos, -1, "snapshot marker missing")
        self.assertLess(
            snap_pos, principles_pos,
            "snapshot block must land BEFORE the principles-check "
            "block (AC #1: between Evaluate and principles)",
        )

    def test_pr_review_prompt_excludes_snapshot(self):
        """AC #4: snapshot must NOT appear in the pr-review prompt."""
        module = self._import_review_module()
        spec = self._make_repo_with_spec()
        prompt = module.build_pr_review_prompt(spec, "099-01 alpha", ["x.py"])
        self.assertNotIn(TEST_QUALITY_HEADING, prompt)
        self.assertNotIn(TEST_QUALITY_UNAVAIL_PREFIX, prompt)

    def test_arch_review_prompt_excludes_snapshot(self):
        """AC #4: snapshot must NOT appear in the arch-review prompt."""
        module = self._import_review_module()
        spec = self._make_repo_with_spec()
        prompt = module.build_arch_review_prompt(spec, "099-01 alpha", ["x.py"])
        self.assertNotIn(TEST_QUALITY_HEADING, prompt)
        self.assertNotIn(TEST_QUALITY_UNAVAIL_PREFIX, prompt)

    def test_reconciliation_prompt_excludes_snapshot(self):
        """AC #4: snapshot must NOT appear in the reconciliation prompt."""
        module = self._import_review_module()
        spec = self._make_repo_with_spec()
        prompt = module.build_reconciliation_prompt(spec, "099-01 alpha")
        self.assertNotIn(TEST_QUALITY_HEADING, prompt)
        self.assertNotIn(TEST_QUALITY_UNAVAIL_PREFIX, prompt)


# ---------------------------------------------------------------------------
# Issue #160 — the reconciliation sweep names "touched files" but never
# supplied them. `_touched_files_block` derives the changed-file list so the
# omission check runs on data, not the implementer's recollection.
# ---------------------------------------------------------------------------


TOUCHED_LABEL = "Files this slice changed"


class ReconciliationTouchedFilesTests(unittest.TestCase):
    """Issue #160: the reconciliation prompt must carry the deterministic
    list of files the slice changed (merge-base against `main`), degrading
    to a single-line fallback exactly like the test-quality snapshot."""

    def setUp(self):
        self._tmpdirs: list[Path] = []

    def tearDown(self):
        import shutil
        for d in self._tmpdirs:
            shutil.rmtree(d, ignore_errors=True)

    def _import_review_module(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location(
            "review_module_160", REVIEW,
        )
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        return module

    def _spec_in_repo_with_diff(self) -> Path:
        root = Path(tempfile.mkdtemp(prefix="jig-rev-touched-"))
        self._tmpdirs.append(root)
        _make_repo_with_diff(root)
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        return spec

    def test_helper_lists_the_changed_files(self):
        module = self._import_review_module()
        spec = self._spec_in_repo_with_diff()
        block = module._touched_files_block(spec)
        self.assertIn(TOUCHED_LABEL, block)
        # The committed diff on the feature branch is tests/test_alpha.py.
        self.assertIn("tests/test_alpha.py", block)
        # Guidance tying the list to the sweep's account-for-everything rule.
        self.assertIn("sweep", block.lower())

    def test_helper_fallback_when_empty_diff(self):
        module = self._import_review_module()
        root = Path(tempfile.mkdtemp(prefix="jig-rev-touched-empty-"))
        self._tmpdirs.append(root)
        _make_repo_no_diff(root)
        spec_dir = root / "docs" / "specs" / "myspec"
        spec_dir.mkdir(parents=True)
        spec = spec_dir / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        block = module._touched_files_block(spec)
        self.assertIn(TOUCHED_LABEL, block)
        self.assertIn("unavailable", block.lower())

    def test_helper_fallback_when_no_git_repo(self):
        module = self._import_review_module()
        root = Path(tempfile.mkdtemp(prefix="jig-rev-touched-nogit-"))
        self._tmpdirs.append(root)
        spec = root / "spec.md"
        write_synthetic_spec(spec, "099-01 alpha")
        block = module._touched_files_block(spec)
        self.assertIn("unavailable", block.lower())

    def test_helper_never_raises(self):
        module = self._import_review_module()
        block = module._touched_files_block(Path("/no/such/path/spec.md"))
        self.assertIsInstance(block, str)
        self.assertIn("unavailable", block.lower())

    def test_reconciliation_prompt_includes_touched_files(self):
        module = self._import_review_module()
        spec = self._spec_in_repo_with_diff()
        prompt = module.build_reconciliation_prompt(spec, "099-01 alpha")
        self.assertIn(TOUCHED_LABEL, prompt)

    def test_sweep_block_points_at_the_changed_file_list(self):
        """The sweep check must reference the supplied list, not bare
        'touched files' — that reference is the whole point of issue #160."""
        module = self._import_review_module()
        spec = self._spec_in_repo_with_diff()
        prompt = module.build_reconciliation_prompt(spec, "099-01 alpha")
        self.assertIn("Files this slice changed** list above", prompt)


# ---------------------------------------------------------------------------
# Slice 043-04 AC #5 + AC #6: SKILL.md + workflow.md mentions
# ---------------------------------------------------------------------------


class TddLoopSkillMentionsQualityTests(unittest.TestCase):
    """AC #5: `skills/tdd-loop/SKILL.md` mentions quality.py as a sibling
    helper and points at independent-review for the snapshot wiring."""

    TDD_SKILL_MD = REPO_ROOT / "skills" / "tdd-loop" / "SKILL.md"

    def setUp(self):
        self.skill = self.TDD_SKILL_MD.read_text()

    def test_mentions_quality_py(self):
        self.assertIn("quality.py", self.skill,
                      "tdd-loop SKILL.md must mention `quality.py`")

    def test_points_at_independent_review_for_snapshot(self):
        self.assertRegex(
            self.skill,
            r"(?is)independent-review",
            "tdd-loop SKILL.md must point at `independent-review` so "
            "readers can follow the snapshot wiring (AC #5)",
        )


class WorkflowMdMentionsSnapshotTests(unittest.TestCase):
    """AC #6: `docs/workflow.md` step 4 / post-implementation review
    section mentions the deterministic test-quality snapshot."""

    WORKFLOW_MD = REPO_ROOT / "docs" / "workflow.md"

    def setUp(self):
        self.text = self.WORKFLOW_MD.read_text()

    def test_mentions_test_quality_snapshot(self):
        self.assertRegex(
            self.text,
            r"(?i)test-quality\s+snapshot|deterministic\s+test-quality",
            "workflow.md must mention the deterministic test-quality "
            "snapshot in the post-implementation review section (AC #6)",
        )


# ---------------------------------------------------------------------------
# Slice 045-02 — review-artifact-recorder CLI (record-review / check-reviews)
# ---------------------------------------------------------------------------


def _make_spec_with_slice(spec_dir: Path, slice_no: str, slug: str,
                          *, arch_review: bool = False,
                          frame_review: bool = False,
                          design_review: bool = False) -> Path:
    """Create `spec_dir/spec.md` + a sibling `slice-NN-<slug>.md` file in
    a temp dir (NOT the real docs/specs/ tree). Returns the spec.md path."""
    spec_dir.mkdir(parents=True, exist_ok=True)
    spec = spec_dir / "spec.md"
    spec.write_text(
        "---\nstatus: IN_PROGRESS\n---\n\n# Spec\n\n## Overview\n\nStuff.\n"
    )
    fm = "---\nstatus: IN_PROGRESS\ndependencies: []\n"
    if arch_review:
        fm += "arch_review: true\n"
    if frame_review:
        fm += "frame_review: true\n"
    if design_review:
        fm += "design_review: true\n"
    fm += "---\n"
    (spec_dir / f"slice-{slice_no}-{slug}.md").write_text(
        f"{fm}\n## Slice 0XX-{slice_no} — {slug}\n\n**Goal:** placeholder.\n"
    )
    return spec


class RecordReviewTests(unittest.TestCase):
    """Slice 045-02 AC #1: `review.py record-review` writes a verdict file
    for a (slice, pass) with all ADR-required frontmatter fields, plus the
    freeform summary body."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-rec-"))
        self.spec = _make_spec_with_slice(self.tmp / "045-x", "02", "foo")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _record(self, *args, summary="## VERDICT\npass\n\n## REASONING\nok.\n"):
        return subprocess.run(
            [sys.executable, str(REVIEW), "record-review", *args,
             "--summary-file", "-"],
            input=summary, capture_output=True, text=True,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )

    def _evidence_file(self, pass_name: str) -> Path:
        return self.spec.parent / "reviews" / f"slice-02-{pass_name}.md"

    def test_writes_evidence_file_at_canonical_path(self):
        r = self._record(str(self.spec), "0XX-02",
                         "--pass", "compliance",
                         "--verdict", "pass",
                         "--reviewer", "jig:reviewer",
                         "--prompt-source", "review.py implementation x")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        f = self._evidence_file("compliance")
        self.assertTrue(f.is_file(), f"missing evidence file: {f}")

    def test_evidence_has_required_frontmatter_fields(self):
        self._record(str(self.spec), "0XX-02",
                     "--pass", "compliance",
                     "--verdict", "pass",
                     "--reviewer", "jig:reviewer",
                     "--prompt-source", "review.py implementation x")
        text = self._evidence_file("compliance").read_text()
        from _common.parsing import parse_frontmatter
        fields, _ = parse_frontmatter(text)
        for key in ("slice", "pass", "verdict", "reviewer",
                    "reviewed_at", "prompt_source"):
            self.assertIn(key, fields,
                          f"frontmatter must carry '{key}' (ADR §2)")
        self.assertEqual(fields["pass"], "compliance")
        self.assertEqual(fields["verdict"], "pass")
        self.assertEqual(fields["reviewer"], "jig:reviewer")

    def test_reviewed_at_is_iso8601(self):
        self._record(str(self.spec), "0XX-02",
                     "--pass", "craft", "--verdict", "pass",
                     "--reviewer", "pr-review",
                     "--prompt-source", "review.py pr-review x")
        text = self._evidence_file("craft").read_text()
        from _common.parsing import parse_frontmatter
        fields, _ = parse_frontmatter(text)
        # ISO-8601 UTC: YYYY-MM-DDTHH:MM:SS(.ffffff)?Z or +00:00
        self.assertRegex(
            fields["reviewed_at"],
            r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}",
            f"reviewed_at must be ISO-8601; got {fields['reviewed_at']!r}",
        )

    def test_summary_body_is_preserved(self):
        self._record(str(self.spec), "0XX-02",
                     "--pass", "compliance", "--verdict", "pass",
                     "--reviewer", "jig:reviewer",
                     "--prompt-source", "x",
                     summary="## VERDICT\npass\n\n## REASONING\nclean impl.\n")
        text = self._evidence_file("compliance").read_text()
        self.assertIn("clean impl.", text)
        self.assertIn("## REASONING", text)

    def test_accepts_summary_from_file(self):
        summary_file = self.tmp / "summary.md"
        summary_file.write_text("## VERDICT\nfail\n\n## REASONING\nbug.\n")
        r = subprocess.run(
            [sys.executable, str(REVIEW), "record-review",
             str(self.spec), "0XX-02",
             "--pass", "compliance", "--verdict", "fail",
             "--reviewer", "jig:reviewer", "--prompt-source", "x",
             "--summary-file", str(summary_file)],
            capture_output=True, text=True,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        text = self._evidence_file("compliance").read_text()
        self.assertIn("bug.", text)

    def test_re_record_overwrites_in_place(self):
        """ADR §4: re-recording the same (slice, pass) overwrites in place
        (git history is the audit trail; no append). The file must contain
        ONLY the latest verdict."""
        self._record(str(self.spec), "0XX-02",
                     "--pass", "compliance", "--verdict", "needs-changes",
                     "--reviewer", "jig:reviewer", "--prompt-source", "x",
                     summary="## VERDICT\nneeds-changes\n")
        self._record(str(self.spec), "0XX-02",
                     "--pass", "compliance", "--verdict", "pass",
                     "--reviewer", "jig:reviewer", "--prompt-source", "x",
                     summary="## VERDICT\npass\n")
        text = self._evidence_file("compliance").read_text()
        from _common.parsing import parse_frontmatter
        fields, _ = parse_frontmatter(text)
        self.assertEqual(fields["verdict"], "pass",
                         "latest verdict must win on overwrite")
        # The superseded verdict must NOT be appended/duplicated.
        self.assertEqual(text.count("---\n"), 2,
                         "exactly one frontmatter block (no append)")
        self.assertNotIn("needs-changes", text,
                         "prior verdict must not survive (overwrite, "
                         "not append — ADR §4)")

    def test_re_record_is_stable_round_trip(self):
        """AC #3 stability: recording the same inputs twice produces
        byte-identical files modulo the timestamp. We strip reviewed_at
        and compare the rest."""
        def normalized():
            self._record(str(self.spec), "0XX-02",
                         "--pass", "craft", "--verdict", "pass",
                         "--reviewer", "pr-review", "--prompt-source", "p",
                         summary="## VERDICT\npass\n")
            text = self._evidence_file("craft").read_text()
            return re.sub(r"reviewed_at: .*\n", "", text)
        first = normalized()
        second = normalized()
        self.assertEqual(first, second,
                         "record→record must be stable modulo timestamp")

    def test_rejects_unknown_pass(self):
        r = self._record(str(self.spec), "0XX-02",
                         "--pass", "smoke", "--verdict", "pass",
                         "--reviewer", "x", "--prompt-source", "x")
        self.assertEqual(r.returncode, 2,
                         f"unknown pass must exit 2; stderr={r.stderr}")

    def test_rejects_unknown_verdict(self):
        r = self._record(str(self.spec), "0XX-02",
                         "--pass", "compliance", "--verdict", "approved",
                         "--reviewer", "x", "--prompt-source", "x")
        self.assertEqual(r.returncode, 2,
                         f"unknown verdict must exit 2; stderr={r.stderr}")

    def test_rejects_invalid_slice_target(self):
        r = self._record(str(self.spec), "999-99",
                         "--pass", "compliance", "--verdict", "pass",
                         "--reviewer", "x", "--prompt-source", "x")
        self.assertEqual(r.returncode, 2,
                         f"invalid slice must exit 2; stderr={r.stderr}")

    def test_rejects_missing_spec(self):
        missing = self.tmp / "nope" / "spec.md"
        r = self._record(str(missing), "0XX-02",
                         "--pass", "compliance", "--verdict", "pass",
                         "--reviewer", "x", "--prompt-source", "x")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not found", r.stderr.lower())


class CheckReviewsTests(unittest.TestCase):
    """Slice 045-02 AC #2: `review.py check-reviews` validates the evidence
    set for a target slice and exits non-zero with actionable diagnostics
    for every edge case. Exit 0 when the required set clears."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-chk-"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _spec(self, slug, slice_no, *, arch_review=False):
        return _make_spec_with_slice(self.tmp / slug, slice_no, "foo",
                                     arch_review=arch_review)

    def _record(self, spec, slice_frag, pass_name, verdict,
                summary="## VERDICT\nx\n"):
        return subprocess.run(
            [sys.executable, str(REVIEW), "record-review",
             str(spec), slice_frag, "--pass", pass_name,
             "--verdict", verdict, "--reviewer", "jig:reviewer",
             "--prompt-source", "x", "--summary-file", "-"],
            input=summary, capture_output=True, text=True,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )

    def _check(self, spec, slice_frag, stage="REVIEWED"):
        return subprocess.run(
            [sys.executable, str(REVIEW), "check-reviews",
             str(spec), slice_frag, "--stage", stage],
            capture_output=True, text=True,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )

    # ---- clean case ----

    def test_clears_when_compliance_and_craft_pass(self):
        spec = self._spec("045-a", "02")
        self._record(spec, "0XX-02", "compliance", "pass")
        self._record(spec, "0XX-02", "craft", "pass")
        r = self._check(spec, "0XX-02")
        self.assertEqual(r.returncode, 0,
                         f"expected clean exit 0; stderr={r.stderr}\n"
                         f"stdout={r.stdout}")

    # ---- missing file ----

    def test_missing_file_exits_nonzero_with_diag(self):
        spec = self._spec("045-b", "02")
        self._record(spec, "0XX-02", "compliance", "pass")
        # craft missing
        r = self._check(spec, "0XX-02")
        self.assertEqual(r.returncode, 2)
        out = (r.stdout + r.stderr).lower()
        self.assertIn("craft", out, "diagnostic must name the missing pass")

    # ---- malformed frontmatter ----

    def test_malformed_frontmatter_exits_nonzero(self):
        spec = self._spec("045-c", "02")
        self._record(spec, "0XX-02", "compliance", "pass")
        self._record(spec, "0XX-02", "craft", "pass")
        # Corrupt the compliance file's frontmatter.
        f = spec.parent / "reviews" / "slice-02-compliance.md"
        f.write_text("not even close to frontmatter\n")
        r = self._check(spec, "0XX-02")
        self.assertEqual(r.returncode, 2)

    # ---- unknown pass name ----

    def test_unknown_pass_name_in_file_exits_nonzero(self):
        spec = self._spec("045-d", "02")
        self._record(spec, "0XX-02", "compliance", "pass")
        self._record(spec, "0XX-02", "craft", "pass")
        f = spec.parent / "reviews" / "slice-02-compliance.md"
        f.write_text(f.read_text().replace("pass: compliance",
                                           "pass: smoke-test"))
        r = self._check(spec, "0XX-02")
        self.assertEqual(r.returncode, 2)
        self.assertIn("pass", (r.stdout + r.stderr).lower())

    # ---- unknown verdict ----

    def test_unknown_verdict_in_file_exits_nonzero(self):
        spec = self._spec("045-e", "02")
        self._record(spec, "0XX-02", "compliance", "pass")
        self._record(spec, "0XX-02", "craft", "pass")
        f = spec.parent / "reviews" / "slice-02-compliance.md"
        f.write_text(f.read_text().replace("verdict: pass",
                                           "verdict: approved"))
        r = self._check(spec, "0XX-02")
        self.assertEqual(r.returncode, 2)
        self.assertIn("verdict", (r.stdout + r.stderr).lower())

    # ---- superseded-only / non-clearing verdict ----

    def test_superseded_only_fail_verdict_exits_nonzero(self):
        """A `fail` not overwritten by a later `pass` blocks (ADR §3/§4 —
        the superseded-only half of AC2's 'stale/superseded-only')."""
        spec = self._spec("045-f", "02")
        self._record(spec, "0XX-02", "compliance", "fail")
        self._record(spec, "0XX-02", "craft", "pass")
        r = self._check(spec, "0XX-02")
        self.assertEqual(r.returncode, 2)
        out = (r.stdout + r.stderr).lower()
        self.assertIn("compliance", out)
        self.assertIn("fail", out)

    def test_needs_changes_only_verdict_exits_nonzero(self):
        spec = self._spec("045-g", "02")
        self._record(spec, "0XX-02", "compliance", "needs-changes")
        self._record(spec, "0XX-02", "craft", "pass")
        r = self._check(spec, "0XX-02")
        self.assertEqual(r.returncode, 2)
        self.assertIn("needs-changes", (r.stdout + r.stderr).lower())

    # ---- invalid slice target ----

    def test_invalid_slice_target_exits_nonzero(self):
        spec = self._spec("045-h", "02")
        r = self._check(spec, "999-99")
        self.assertEqual(r.returncode, 2)

    def test_missing_spec_exits_nonzero(self):
        r = self._check(self.tmp / "nope" / "spec.md", "0XX-02")
        self.assertEqual(r.returncode, 2)
        self.assertIn("not found", r.stderr.lower())

    # ---- arch-gated behavior ----

    def test_arch_required_but_missing_exits_nonzero(self):
        spec = self._spec("045-i", "02", arch_review=True)
        self._record(spec, "0XX-02", "compliance", "pass")
        self._record(spec, "0XX-02", "craft", "pass")
        r = self._check(spec, "0XX-02")
        self.assertEqual(r.returncode, 2)
        self.assertIn("arch", (r.stdout + r.stderr).lower())

    def test_arch_present_when_flagged_clears(self):
        spec = self._spec("045-j", "02", arch_review=True)
        self._record(spec, "0XX-02", "compliance", "pass")
        self._record(spec, "0XX-02", "craft", "pass")
        self._record(spec, "0XX-02", "arch", "pass")
        r = self._check(spec, "0XX-02")
        self.assertEqual(r.returncode, 0,
                         f"stderr={r.stderr}\nstdout={r.stdout}")

    # ---- reconciliation stage ----

    def test_reconciled_stage_requires_reconciliation_pass(self):
        spec = self._spec("045-k", "02")
        r = self._check(spec, "0XX-02", stage="RECONCILED")
        self.assertEqual(r.returncode, 2)
        self.assertIn("reconciliation", (r.stdout + r.stderr).lower())

    def test_reconciled_stage_clears_with_reconciliation_pass(self):
        spec = self._spec("045-l", "02")
        self._record(spec, "0XX-02", "reconciliation", "pass")
        r = self._check(spec, "0XX-02", stage="RECONCILED")
        self.assertEqual(r.returncode, 0,
                         f"stderr={r.stderr}\nstdout={r.stdout}")


class ReviewEvidenceSkillDocTests(unittest.TestCase):
    """Slice 045-02 AC #1/#2: the new subcommands are documented in
    `skills/independent-review/SKILL.md` ('a documented command')."""

    def setUp(self):
        self.skill = SKILL_MD.read_text()

    def test_skill_documents_record_review(self):
        self.assertIn("record-review", self.skill,
                      "SKILL.md must document the record-review subcommand")

    def test_skill_documents_check_reviews(self):
        self.assertIn("check-reviews", self.skill,
                      "SKILL.md must document the check-reviews subcommand")


class ReviewEvidenceScaffoldParityTests(unittest.TestCase):
    """Slice 045-02 AC #4: a scaffolded project receives the recorder/
    validator path. The shared schema module rides `_common/`, which
    `scaffold.py`'s `_copy_skills_and_agents` copies unprefixed. Verify
    the module is included in the scaffold-copied set rather than adding
    new copy plumbing (per the slice brief)."""

    def test_review_evidence_module_exists_in_common(self):
        mod = REPO_ROOT / "skills" / "_common" / "review_evidence.py"
        self.assertTrue(mod.is_file(),
                        "review_evidence.py must live in skills/_common/ so "
                        "it rides the existing scaffold copy of _common/")

    def test_scaffold_copies_review_evidence_module(self):
        """End-to-end: scaffold into a temp dir, assert review_evidence.py
        lands at .claude/skills/_common/ (the path the unprefixed-copy
        logic produces) and its test file is excluded."""
        import importlib.util
        scaffold_py = REPO_ROOT / "skills" / "scaffold-init" / "scaffold.py"
        spec = importlib.util.spec_from_file_location("scaffold_045", scaffold_py)
        scaffold = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = scaffold
        sys.path.insert(0, str(scaffold_py.parent))
        spec.loader.exec_module(scaffold)
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "proj"
            target.mkdir()
            scaffold._copy_skills_and_agents(REPO_ROOT, target, None)
            copied = target / ".claude" / "skills" / "_common" / "review_evidence.py"
            self.assertTrue(
                copied.is_file(),
                f"scaffold must copy review_evidence.py to {copied}",
            )
            self.assertFalse(
                (target / ".claude" / "skills" / "_common"
                 / "test_review_evidence.py").exists(),
                "test files must be excluded from the scaffold copy",
            )


class RicherSkillFileReadDispatchTests(unittest.TestCase):
    """Richer-skill dispatch AFTER spec 096-03 (ADR-0040 D3, AC7).

    The legacy `detect_richer_skill` user-scope exact-name lookup is REMOVED.
    A bare user-scope skill named `pr-review` / `arch-review` is NO LONGER
    auto-detected — the richer branch is reached ONLY via the precedence chain:
    config (`review.<category>_skill`, 096-01) → a validated `--richer-skill`
    pick over the printed `candidates` tiers (096-03) → baseline. These tests
    pin the *removal* (no auto-detection) + the baseline branch; the config path
    is covered by `RicherSkillConfigTests` and the pick path by the 096-03
    channel tests.
    """

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="jig-rev-richer-")
        self.home = Path(self.tmp) / "home"
        self.home.mkdir(parents=True)
        self.spec = Path(self.tmp) / "spec.md"
        write_synthetic_spec(self.spec, "031-01 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make_user_skill(self, name: str) -> Path:
        d = self.home / ".claude" / "skills" / name
        d.mkdir(parents=True, exist_ok=True)
        path = d / "SKILL.md"
        path.write_text(f"---\nname: {name}\n---\n# Richer {name}\n")
        return path

    def _prompt(self, mode: str, *, home: Path, cwd: str = None,
                extra_env: dict = None) -> str:
        env = os.environ.copy()
        env["CLAUDE_PLUGIN_ROOT"] = str(REPO_ROOT)
        env["HOME"] = str(home)  # Path.home() honors $HOME → hermetic
        env.pop("CLAUDE_PROJECT_DIR", None)  # no inherited leakage
        if extra_env:
            env.update(extra_env)
        result = subprocess.run(
            [sys.executable, str(REVIEW), mode, str(self.spec), "031-01",
             "skills/foo/foo.py",
             "--richer-skill", "none", "--non-interactive"],
            capture_output=True, text=True, env=env, cwd=cwd,
        )
        self.assertEqual(result.returncode, 0, msg=f"stderr: {result.stderr}")
        return result.stdout

    # ---- AC7: user-scope auto-detection is REMOVED ----
    def test_pr_review_user_scope_skill_no_longer_auto_detected(self):
        skill = self._make_user_skill("pr-review")
        prompt = self._prompt("pr-review", home=self.home)
        self.assertNotIn(
            str(skill), prompt,
            "AC7: a bare user-scope skill is NO LONGER auto-detected — the "
            "richer branch is reached via config or a validated pick, not a "
            "user-scope exact-name lookup")
        self.assertRegex(prompt, r"(?i)jig's bundled `pr-review` SKILL\.md baseline")

    def test_pr_review_baseline_when_no_user_skill(self):
        prompt = self._prompt("pr-review", home=self.home)  # empty home
        self.assertNotIn(str(self.home / ".claude"), prompt)
        self.assertNotRegex(prompt, r"(?i)read that SKILL\.md in full")
        self.assertRegex(prompt, r"(?i)jig's bundled `pr-review` SKILL\.md baseline")

    def test_envelope_preserved_in_baseline_branch(self):
        prompt = self._prompt("pr-review", home=self.home)
        for marker in ("VERDICT", "REASONING", "SPECIFIC ISSUES",
                       "[blocker]", "[nit]", "[strength]"):
            self.assertIn(marker, prompt,
                          f"workflow envelope must survive: {marker}")

    # ---- arch-review ----
    def test_arch_review_user_scope_skill_no_longer_auto_detected(self):
        skill = self._make_user_skill("arch-review")
        prompt = self._prompt("arch-review", home=self.home)
        self.assertNotIn(str(skill), prompt)
        self.assertRegex(prompt,
                         r"(?i)jig's bundled `arch-review` SKILL\.md baseline")

    def test_arch_review_baseline_when_no_user_skill(self):
        prompt = self._prompt("arch-review", home=self.home)
        self.assertNotRegex(prompt, r"(?i)read that SKILL\.md in full")
        self.assertRegex(prompt,
                         r"(?i)jig's bundled `arch-review` SKILL\.md baseline")

    # ---- project-scope copy must NOT trigger richer branch (unchanged) ----
    def test_project_scope_skill_does_not_trigger_richer_branch(self):
        proj = Path(self.tmp) / "proj"
        d = proj / ".claude" / "skills" / "pr-review"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text("---\nname: pr-review\n---\n# scaffolded copy\n")
        prompt = self._prompt("pr-review", home=self.home, cwd=str(proj),
                              extra_env={"CLAUDE_PROJECT_DIR": str(proj)})
        self.assertNotRegex(
            prompt, r"(?i)read that SKILL\.md in full",
            "a project-scope `.claude/skills` copy must NOT be treated as a "
            "richer skill",
        )


class RecordReviewAdrModeTests(unittest.TestCase):
    """Slice 064-05 AC #1: `record-review --adr NNNN` writes an ADR-side
    verdict at docs/decisions/reviews/adr-NNNN-<pass>.md keyed on `adr`
    (no `slice` field), mutually exclusive with the spec+slice positionals."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-rec-adr-"))
        (self.tmp / "docs" / "decisions").mkdir(parents=True)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _record(self, *args, summary="## VERDICT\npass\n"):
        return subprocess.run(
            [sys.executable, str(REVIEW), "record-review", *args,
             "--summary-file", "-"],
            input=summary, capture_output=True, text=True, cwd=str(self.tmp),
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )

    def _evidence_file(self):
        return (self.tmp / "docs" / "decisions" / "reviews"
                / "adr-0020-frame-critique.md")

    def test_adr_verdict_lands_at_defined_path(self):
        r = self._record("--adr", "0020", "--pass", "frame-critique",
                         "--verdict", "pass", "--reviewer", "jig:reviewer",
                         "--prompt-source", "review.py frame-critique x")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        self.assertTrue(self._evidence_file().is_file(),
                        f"missing: {self._evidence_file()}")

    def test_adr_verdict_keyed_on_adr_not_slice(self):
        self._record("--adr", "20", "--pass", "frame-critique",
                     "--verdict", "pass", "--reviewer", "jig:reviewer",
                     "--prompt-source", "x")
        from _common.parsing import parse_frontmatter
        fields, _ = parse_frontmatter(self._evidence_file().read_text())
        self.assertEqual(fields.get("adr"), "0020",
                         "adr number must be zero-padded to 4 digits")
        self.assertNotIn("slice", fields,
                         "ADR verdict must NOT carry a `slice` field")
        self.assertEqual(fields.get("pass"), "frame-critique")

    def test_adr_and_spec_mutually_exclusive(self):
        # Passing both a spec positional AND --adr → argparse error (exit 2).
        spec = _make_spec_with_slice(self.tmp / "064-z", "05", "foo")
        r = self._record(str(spec), "0XX-05", "--adr", "0020",
                         "--pass", "frame-critique", "--verdict", "pass",
                         "--reviewer", "x", "--prompt-source", "x")
        self.assertEqual(r.returncode, 2, f"stdout: {r.stdout}")

    def test_neither_spec_nor_adr_refused(self):
        r = self._record("--pass", "frame-critique", "--verdict", "pass",
                         "--reviewer", "x", "--prompt-source", "x")
        self.assertEqual(r.returncode, 2, f"stdout: {r.stdout}")


# ---------------------------------------------------------------------------
# Slice 096-01 (ADR-0040 D1/D3): config-first richer-skill resolution in the
# three extensible builders + the derived `substrate: config` record.
# ---------------------------------------------------------------------------


class RicherSkillConfigTests(unittest.TestCase):
    """Config (`review.<category>_skill` in scaffold.json) WINS over the legacy
    exact-name lookup for the three extensible builders, and `record-review`
    derives `substrate: config` from config presence. Hermetic — injects $HOME
    and a tmp project with scaffold.json; never reads the real ~/.claude."""

    def setUp(self):
        # Import review in-process (builders are pure functions).
        sys.path.insert(0, str(REPO_ROOT / "skills"))
        sys.path.insert(0, str(REPO_ROOT / "skills" / "independent-review"))
        import review  # noqa: E402
        self.review = review
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-cfg-"))
        self.home = self.tmp / "home"
        (self.home / ".claude" / "skills").mkdir(parents=True)
        self._old_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        # A configured richer skill installed at user scope.
        self.richer = self.home / ".claude" / "skills" / "review-pr-deep"
        self.richer.mkdir(parents=True)
        (self.richer / "SKILL.md").write_text(
            "---\nname: review-pr-deep\n---\n# richer\n"
        )
        # A project with scaffold.json at its root and a spec under docs/specs.
        self.proj = self.tmp / "proj"
        self.specdir = self.proj / "docs" / "specs" / "099-x"
        self.spec = _make_spec_with_slice(self.specdir, "01", "cfg")

    def tearDown(self):
        import shutil
        if self._old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self._old_home
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _scaffold(self, review_block: dict) -> None:
        (self.proj / "scaffold.json").write_text(
            json.dumps({"review": review_block})
        )

    # -- AC4: config wins over the legacy exact-name lookup ---------------
    def test_pr_builder_config_wins(self):
        # Install a legacy `pr-review` at user scope AND configure a different
        # richer skill; the configured one must win.
        legacy = self.home / ".claude" / "skills" / "pr-review"
        legacy.mkdir(parents=True)
        (legacy / "SKILL.md").write_text("---\nname: pr-review\n---\n")
        self._scaffold({"pr_review_skill": "review-pr-deep"})
        prompt = self.review.build_pr_review_prompt(
            self.spec, "099-01 — cfg", ["a.py"]
        )
        self.assertIn("review-pr-deep/SKILL.md", prompt)
        self.assertNotIn(str(legacy / "SKILL.md"), prompt)

    def test_arch_builder_config_wins(self):
        self._scaffold({"arch_review_skill": "review-pr-deep"})
        prompt = self.review.build_arch_review_prompt(
            self.spec, "099-01 — cfg", ["a.py"]
        )
        self.assertIn("review-pr-deep/SKILL.md", prompt)

    # -- AC3: code-health builder now honors config (net-new dispatch) ----
    def test_code_health_builder_emits_richer_para_when_configured(self):
        self._scaffold({"code_health_skill": "review-pr-deep"})
        prompt = self.review.build_code_health_review_prompt(
            self.spec, "099-01 — cfg", ["a.py"], "clean"
        )
        self.assertIn("review-pr-deep/SKILL.md", prompt)
        self.assertIn("richer `code-health` reviewer is configured", prompt)

    def test_code_health_builder_no_richer_para_when_unconfigured(self):
        # No scaffold.json at all → baseline, no richer paragraph.
        prompt = self.review.build_code_health_review_prompt(
            self.spec, "099-01 — cfg", ["a.py"], "clean"
        )
        self.assertNotIn("reviewer is configured", prompt)

    # -- AC2: a mistyped config surfaces (does not silently fall back) -----
    def test_structural_malformed_config_propagates_from_builder(self):
        self._scaffold({"pr_review_skill": 123})
        with self.assertRaises(self.review._review_config.ReviewConfigError):
            self.review.build_pr_review_prompt(
                self.spec, "099-01 — cfg", ["a.py"]
            )

    # -- AC2: runtime absence falls back to baseline, no raise ------------
    def test_uninstalled_config_falls_back_to_baseline(self):
        self._scaffold({"pr_review_skill": "not-installed-here"})
        prompt = self.review.build_pr_review_prompt(
            self.spec, "099-01 — cfg", ["a.py"]
        )
        # No richer path named; baseline routing paragraph present.
        self.assertNotIn("not-installed-here", prompt)
        self.assertIn("bundled `pr-review` SKILL.md baseline", prompt)

    # -- _substrate_lines derivation (096-05 signature) ------------------
    def test_substrate_lines_for_configured_craft(self):
        self._scaffold({"pr_review_skill": "review-pr-deep"})
        lines = self.review._substrate_lines(self.spec, "096-01", "craft", False)
        self.assertIn("substrate: config", lines)
        # Records the PORTABLE configured identifier, not the machine-specific
        # resolved absolute path (committed evidence must not bake in $HOME).
        self.assertIn("applied_skill: review-pr-deep", lines)
        self.assertNotIn("/SKILL.md", lines)
        self.assertNotIn(str(self.home), lines)

    def test_substrate_lines_empty_for_compliance_pass(self):
        self._scaffold({"pr_review_skill": "review-pr-deep"})
        # compliance is not one of the three extensible categories → no stamp
        # (n/a = field absent).
        self.assertEqual(
            self.review._substrate_lines(self.spec, "096-01", "compliance",
                                         False), ""
        )

    def test_substrate_lines_not_shown_when_unconfigured(self):
        # No scaffold.json, no sidecar, not --non-interactive → not-shown (the
        # 096-05 defect signal; 096-01 returned "" here before the vocabulary).
        lines = self.review._substrate_lines(self.spec, "096-01", "craft", False)
        self.assertIn("substrate: not-shown", lines)

    def test_substrate_lines_non_interactive(self):
        lines = self.review._substrate_lines(self.spec, "096-01", "craft", True)
        self.assertIn("substrate: non-interactive", lines)


class CandidateChannelTests(unittest.TestCase):
    """Spec 096-03: the explicit candidate channel end-to-end via the CLI —
    `candidates` (tiered print + sidecar) + `--richer-skill` selection on the
    three passes (requiredness, validation, off-list, none, fail-fast,
    precedence)."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-cand-"))
        self.home = self.tmp / "home"
        self.user = self.home / ".claude" / "skills"
        self.user.mkdir(parents=True)
        self.proj = self.tmp / "proj"
        self.specdir = self.proj / "docs" / "specs" / "099-x"
        self.spec = _make_spec_with_slice(self.specdir, "03", "enum")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _mk_user_skill(self, name, desc):
        d = self.user / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text(f"---\nname: {name}\ndescription: {desc}\n---\n")

    def _run(self, *args):
        env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT),
               "HOME": str(self.home)}
        return subprocess.run([sys.executable, str(REVIEW), *args],
                              capture_output=True, text=True, env=env)

    def _scaffold(self, review_block):
        (self.proj / "scaffold.json").write_text(json.dumps(review_block))

    def _sidecar(self, pass_name="craft"):
        return (self.specdir / "reviews" / ".candidates"
                / f"slice-03-{pass_name}.json")

    def _candidates(self, category="pr_review", pass_name="craft"):
        return self._run("candidates", category, str(self.spec), "0XX-03",
                         "--pass", pass_name)

    # -- AC1/AC2: tiered print + sidecar write --------------------------
    def test_candidates_prints_tiered_and_writes_sidecar(self):
        self._mk_user_skill("review-pr-deep", "Deep PR review with security")
        self._mk_user_skill("morning-github", "Briefing that stages draft PR reviews")
        r = self._candidates()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("[high-confidence]", r.stdout)
        self.assertIn("review-pr-deep :: Deep PR review", r.stdout)
        self.assertIn("[speculative]", r.stdout)
        self.assertTrue(self._sidecar().is_file())
        data = json.loads(self._sidecar().read_text())
        tiers = {c["name"]: c["tier"] for c in data["candidates"]}
        self.assertEqual(tiers["review-pr-deep"], "high-confidence")
        self.assertEqual(tiers["morning-github"], "speculative")

    def test_speculative_printed_as_names_only(self):
        self._mk_user_skill("morning-github", "Briefing that stages draft PR reviews")
        out = self._candidates().stdout
        # speculative entries are bare names, no `::` description (bug 045
        # moved them onto one comma-separated line, so no `- ` bullet)
        spec_block = out.split("[speculative]")[1]
        self.assertIn("morning-github", spec_block)
        self.assertNotIn("morning-github ::", spec_block)

    # -- AC3: --richer-skill required -----------------------------------
    def test_richer_skill_required(self):
        r = self._run("pr-review", str(self.spec), "0XX-03", "a.py")
        self.assertEqual(r.returncode, 2)
        self.assertIn("--richer-skill", r.stderr)

    # -- AC4: pick validated against tiers; off-list → baseline ---------
    def test_in_tier_pick_names_resolved_path(self):
        self._mk_user_skill("review-pr-deep", "Deep PR review with security")
        self._candidates()
        r = self._run("pr-review", str(self.spec), "0XX-03", "a.py",
                      "--richer-skill", "review-pr-deep")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("review-pr-deep/SKILL.md", r.stdout)
        # pick recorded into the sidecar
        self.assertEqual(json.loads(self._sidecar().read_text())["pick"],
                         "review-pr-deep")

    def test_pick_resolves_via_stored_path_when_name_diverges_from_dir(self):
        # A skill whose frontmatter `name` differs from its directory name: the
        # orchestrator picks by the printed (frontmatter) name; the pass must
        # resolve via the sidecar's stored path, NOT re-resolve by dir name
        # (else a valid in-tier pick silently falls to baseline).
        d = self.user / "pr-deep-dir"
        d.mkdir(parents=True)
        (d / "SKILL.md").write_text(
            "---\nname: review-pr-deep\ndescription: Deep PR review\n---\n")
        self._candidates()
        r = self._run("pr-review", str(self.spec), "0XX-03", "a.py",
                      "--richer-skill", "review-pr-deep")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("pr-deep-dir/SKILL.md", r.stdout)

    def test_off_list_pick_falls_back_to_baseline_not_error(self):
        self._mk_user_skill("review-pr-deep", "Deep PR review with security")
        self._candidates()
        r = self._run("pr-review", str(self.spec), "0XX-03", "a.py",
                      "--richer-skill", "not-a-candidate")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("bundled `pr-review`", r.stdout)
        self.assertNotIn("not-a-candidate", r.stdout)

    # -- AC5: none → baseline -------------------------------------------
    def test_none_yields_baseline(self):
        self._candidates()
        r = self._run("pr-review", str(self.spec), "0XX-03", "a.py",
                      "--richer-skill", "none")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("bundled `pr-review`", r.stdout)

    # -- AC6: fail-fast + --non-interactive escape ----------------------
    def test_fail_fast_no_sidecar_no_config(self):
        r = self._run("pr-review", str(self.spec), "0XX-03", "a.py",
                      "--richer-skill", "none")
        self.assertEqual(r.returncode, 2)
        self.assertIn("no candidate sidecar", r.stderr)

    def test_non_interactive_escapes_fail_fast(self):
        r = self._run("pr-review", str(self.spec), "0XX-03", "a.py",
                      "--richer-skill", "none", "--non-interactive")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("bundled `pr-review`", r.stdout)

    # -- AC7: config wins over the supplied pick ------------------------
    def test_config_wins_over_pick(self):
        self._mk_user_skill("review-pr-deep", "Deep PR review with security")
        self._mk_user_skill("team-pr", "Team PR review standard")
        self._scaffold({"review": {"pr_review_skill": "team-pr"}})
        self._candidates()
        r = self._run("pr-review", str(self.spec), "0XX-03", "a.py",
                      "--richer-skill", "review-pr-deep")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("team-pr/SKILL.md", r.stdout)
        self.assertNotIn("review-pr-deep/SKILL.md", r.stdout)

    def test_config_needs_no_sidecar_no_fail_fast(self):
        self._mk_user_skill("team-pr", "Team PR review standard")
        self._scaffold({"review": {"pr_review_skill": "team-pr"}})
        # no candidates run, no --non-interactive, but config present → no fail
        r = self._run("pr-review", str(self.spec), "0XX-03", "a.py",
                      "--richer-skill", "none")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("team-pr/SKILL.md", r.stdout)

    def test_candidates_category_pass_mismatch_refused(self):
        # arch --pass with a pr_review category → refused (would key the sidecar
        # wrong). Coherence check (arch reviewer nit).
        r = self._run("candidates", "pr_review", str(self.spec), "0XX-03",
                      "--pass", "arch")
        self.assertEqual(r.returncode, 2)
        self.assertIn("does not match", r.stderr)

    # -- zero candidates -------------------------------------------------
    def test_zero_candidates_empty_sidecar(self):
        r = self._candidates()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(self._sidecar().read_text())["candidates"], [])


class RecordReviewSubstrateTests(unittest.TestCase):
    """`record-review` writes `substrate: config` + `applied_skill` into the
    evidence frontmatter for a configured extensible pass, and the resulting
    artifact still clears the ADR-0014 evidence gate (extra keys tolerated)."""

    def setUp(self):
        sys.path.insert(0, str(REPO_ROOT / "skills"))
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-recsub-"))
        self.home = self.tmp / "home"
        (self.home / ".claude" / "skills" / "review-pr-deep").mkdir(parents=True)
        (self.home / ".claude" / "skills" / "review-pr-deep"
         / "SKILL.md").write_text("---\nname: review-pr-deep\n---\n")
        self.proj = self.tmp / "proj"
        self.spec = _make_spec_with_slice(
            self.proj / "docs" / "specs" / "099-x", "01", "cfg"
        )

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _record(self, pass_name, review_block=None,
                summary="## VERDICT\npass\n\n## REASONING\nok.\n"):
        if review_block is not None:
            (self.proj / "scaffold.json").write_text(
                json.dumps({"review": review_block})
            )
        env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT),
               "HOME": str(self.home)}
        return subprocess.run(
            [sys.executable, str(REVIEW), "record-review",
             str(self.spec), "0XX-01",
             "--pass", pass_name, "--verdict", "pass",
             "--reviewer", "jig:reviewer",
             "--prompt-source", "review.py x", "--summary-file", "-"],
            input=summary, capture_output=True, text=True, env=env,
        )

    def _evidence(self, pass_name):
        return self.spec.parent / "reviews" / f"slice-01-{pass_name}.md"

    def test_configured_craft_stamps_substrate_config(self):
        r = self._record("craft", {"pr_review_skill": "review-pr-deep"})
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        from _common.parsing import parse_frontmatter
        fields, _ = parse_frontmatter(self._evidence("craft").read_text())
        self.assertEqual(fields.get("substrate"), "config")
        # Portable configured identifier, not an absolute $HOME path.
        self.assertEqual(fields.get("applied_skill"), "review-pr-deep")
        self.assertNotIn(str(self.home), fields.get("applied_skill", ""))

    def test_unconfigured_craft_stamps_not_shown(self):
        # Spec 096-05 superseded 096-01's config-only stamp: an unconfigured
        # extensible pass with no candidates sidecar and no --non-interactive
        # records `not-shown` — the auditable "selection step did not run"
        # defect signal (ADR-0040 D3), not an absent field.
        r = self._record("craft", review_block={})
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        from _common.parsing import parse_frontmatter
        fields, _ = parse_frontmatter(self._evidence("craft").read_text())
        self.assertEqual(fields.get("substrate"), "not-shown")
        self.assertEqual(fields.get("applied_skill"), "none")

    def test_compliance_pass_stamps_no_substrate(self):
        r = self._record("compliance", {"pr_review_skill": "review-pr-deep"})
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        from _common.parsing import parse_frontmatter
        fields, _ = parse_frontmatter(self._evidence("compliance").read_text())
        self.assertNotIn("substrate", fields)

    def test_substrate_artifact_still_parses_with_verdict_intact(self):
        # ADR-0014 gate predicate reads `verdict:` only. A substrate-bearing
        # artifact must parse cleanly with the gate's input untouched — extra
        # frontmatter keys are tolerated, the gate is not amended.
        self._record("craft", {"pr_review_skill": "review-pr-deep"})
        from _common.parsing import parse_frontmatter
        fields, _ = parse_frontmatter(self._evidence("craft").read_text())
        self.assertEqual(fields.get("verdict"), "pass")
        self.assertEqual(fields.get("substrate"), "config")
        # canonical fields still present + well-formed alongside the new keys
        for key in ("slice", "pass", "verdict", "reviewer",
                    "reviewed_at", "prompt_source"):
            self.assertIn(key, fields)


class SubstrateRecordAndConsumerTests(unittest.TestCase):
    """Spec 096-05: record-review derives the full substrate vocabulary from
    observable state (config/shown/not-shown/non-interactive), consumes the
    sidecar, keeps the ADR-0014 gate unchanged, and the two consumers
    (check-reviews advisory + status-board audit) surface the anomaly."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-sub05-"))
        self.home = self.tmp / "home"
        self.user = self.home / ".claude" / "skills"
        self.user.mkdir(parents=True)
        self.proj = self.tmp / "proj"
        self.specdir = self.proj / "docs" / "specs" / "099-x"
        self.spec = _make_spec_with_slice(self.specdir, "05", "sub")
        for n, d in [("review-pr-deep", "Deep PR review with security"),
                     ("team-pr", "Team PR review standard")]:
            sk = self.user / n
            sk.mkdir()
            (sk / "SKILL.md").write_text(
                f"---\nname: {n}\ndescription: {d}\n---\n")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _run(self, *args, stdin="b\n"):
        env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT),
               "HOME": str(self.home)}
        return subprocess.run([sys.executable, str(REVIEW), *args],
                              input=stdin, capture_output=True, text=True,
                              env=env)

    def _record(self, pass_name, *extra):
        return self._run("record-review", str(self.spec), "0XX-05",
                         "--pass", pass_name, "--verdict", "pass",
                         "--reviewer", "x", "--prompt-source", "y",
                         "--summary-file", "-", *extra)

    def _fields(self, pass_name):
        from _common.parsing import parse_frontmatter
        ev = self.specdir / "reviews" / f"slice-05-{pass_name}.md"
        fields, _ = parse_frontmatter(ev.read_text())
        return fields

    def _sidecar(self, pass_name):
        return self.specdir / "reviews" / ".candidates" / f"slice-05-{pass_name}.json"

    # -- AC1: shown, with a pick + shown-and-declined set ----------------
    def test_shown_records_pick_and_shown_set_and_consumes_sidecar(self):
        self._run("candidates", "pr_review", str(self.spec), "0XX-05",
                  "--pass", "craft")
        self._run("pr-review", str(self.spec), "0XX-05", "a.py",
                  "--richer-skill", "review-pr-deep")
        r = self._record("craft")
        self.assertEqual(r.returncode, 0, r.stderr)
        f = self._fields("craft")
        self.assertEqual(f["substrate"], "shown")
        self.assertEqual(f["applied_skill"], "review-pr-deep")
        self.assertIn("review-pr-deep:high-confidence", f["shown_candidates"])
        # sidecar consumed (staleness impossible next cycle — AC9)
        self.assertFalse(self._sidecar("craft").exists())

    def test_shown_but_no_pick_is_unknown_and_anomaly_eligible(self):
        # candidates ran but no pass recorded a pick (cheapest defection)
        self._run("candidates", "pr_review", str(self.spec), "0XX-05",
                  "--pass", "craft")
        r = self._record("craft")
        self.assertEqual(r.returncode, 0, r.stderr)
        f = self._fields("craft")
        self.assertEqual(f["substrate"], "shown")
        self.assertEqual(f["applied_skill"], "unknown")
        from _common import review_evidence as ev
        self.assertTrue(ev.substrate_anomaly(f))  # all high-confidence declined

    # -- AC1: not-shown --------------------------------------------------
    def test_no_sidecar_no_config_is_not_shown(self):
        r = self._record("craft")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self._fields("craft")["substrate"], "not-shown")

    # -- AC1: non-interactive (caller-declared) --------------------------
    def test_non_interactive_recorded(self):
        r = self._record("craft", "--non-interactive")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self._fields("craft")["substrate"], "non-interactive")

    # -- AC1: config wins ------------------------------------------------
    def test_config_wins_records_config(self):
        (self.proj / "scaffold.json").write_text(
            json.dumps({"review": {"pr_review_skill": "team-pr"}}))
        r = self._record("craft")
        self.assertEqual(r.returncode, 0, r.stderr)
        f = self._fields("craft")
        self.assertEqual(f["substrate"], "config")
        self.assertEqual(f["applied_skill"], "team-pr")

    # -- AC2: scoped by keying mode (bug-keyed craft is n/a) -------------
    def test_bug_keyed_craft_has_no_substrate(self):
        bug = self.tmp / "docs" / "bugs" / "001-x.md"
        bug.parent.mkdir(parents=True)
        bug.write_text("---\nstatus: FIXING\nsecurity_surface: false\n---\n# B\n")
        r = self._run("record-review", "--bug", str(bug), "--pass", "craft",
                      "--verdict", "pass", "--reviewer", "x",
                      "--prompt-source", "y", "--summary-file", "-")
        self.assertEqual(r.returncode, 0, r.stderr)
        from _common.parsing import parse_frontmatter
        ev = bug.parent / "reviews" / "bug-001-craft.md"
        fields, _ = parse_frontmatter(ev.read_text())
        self.assertNotIn("substrate", fields)  # n/a — never the defect signal

    # -- AC2: never-defer pass is n/a (no substrate) ---------------------
    def test_compliance_pass_has_no_substrate(self):
        r = self._record("compliance")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("substrate", self._fields("compliance"))

    # -- AC4: the ADR-0014 gate predicate is unchanged -------------------
    def test_not_shown_artifact_still_clears_gate(self):
        # substrate is recorded but NEVER gated on: a not-shown craft + a
        # compliance pass both `verdict: pass` → REVIEWED evidence clears.
        self._record("craft")            # not-shown
        self._record("compliance")
        from _common import review_evidence as ev
        diags = ev.validate_evidence(self.spec, "0XX-05", "REVIEWED")
        # No diagnostic should mention substrate/not-shown/anomaly.
        self.assertFalse(any("substrate" in str(d).lower()
                             or "not-shown" in str(d).lower()
                             or "anomaly" in str(d).lower() for d in diags),
                         f"gate must not consult substrate: {diags}")

    # -- AC5: check-reviews advisory is non-blocking ---------------------
    def test_check_reviews_advisory_does_not_change_exit(self):
        # a shown-and-declined anomaly present; the FULL evidence set clears →
        # check-reviews must still exit 0, with the advisory on stderr.
        self._run("candidates", "pr_review", str(self.spec), "0XX-05",
                  "--pass", "craft")
        self._run("pr-review", str(self.spec), "0XX-05", "a.py",
                  "--richer-skill", "review-pr-deep")  # declines team-pr
        for p in ("compliance", "craft"):
            self._record(p) if p == "compliance" else self._record("craft")
        r = self._run("check-reviews", str(self.spec), "0XX-05",
                      "--stage", "REVIEWED")
        self.assertEqual(r.returncode, 0, f"stdout={r.stdout} stderr={r.stderr}")
        self.assertIn("shown and NOT applied", r.stderr)
        self.assertIn("team-pr", r.stderr)


class Bug017RecordReviewStdinTests(unittest.TestCase):
    """Bug 017: `record-review` must never block waiting on stdin.

    The old fallback guarded `sys.stdin.read()` with `not sys.stdin.isatty()`.
    `isatty()` answers "is this a terminal", never "is there input waiting", so
    a pipe whose write end is still open passes the guard and the read blocks
    until an EOF that never arrives. A human at a prompt never hits it; an
    agent harness or CI runner always does — which is why jig's whole suite
    could hang while the bug never reproduced by hand.

    The teeth are in the pipe shape. `subprocess.run(stdin=subprocess.PIPE)`
    closes the write end immediately, the child sees EOF and exits, so a test
    written that way passes against the unfixed helper and proves nothing.
    Only a pipe whose write end the *test* holds open reproduces the hang.
    """

    # Generous: the assertion is termination-vs-hang, not latency. The
    # unfixed helper never returns, so no bound is too short to catch it.
    TIMEOUT = 15

    ARGS = (
        "record-review", "--adr", "0001", "--pass", "frame-critique",
        "--verdict", "pass", "--reviewer", "r", "--prompt-source", "p",
    )

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-bug017-"))
        (self.tmp / "docs" / "decisions").mkdir(parents=True)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _env(self):
        return {**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)}

    def _evidence_file(self):
        return (self.tmp / "docs" / "decisions" / "reviews"
                / "adr-0001-frame-critique.md")

    def test_terminates_when_stdin_is_a_pipe_nobody_closes(self):
        read_fd, write_fd = os.pipe()
        proc = None
        try:
            proc = subprocess.Popen(
                [sys.executable, str(REVIEW), *self.ARGS],
                stdin=read_fd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, cwd=str(self.tmp), env=self._env(),
            )
            os.close(read_fd)
            read_fd = -1
            try:
                proc.communicate(timeout=self.TIMEOUT)
                # Terminating by crashing would also clear the timeout, so
                # pin the exit code: this is the refusal, not a traceback.
                self.assertEqual(proc.returncode, 2)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
                self.fail(
                    "record-review did not terminate within "
                    f"{self.TIMEOUT}s with stdin a pipe whose write end is "
                    "still open — it is blocked on sys.stdin.read()"
                )
        finally:
            if read_fd != -1:
                os.close(read_fd)
            os.close(write_fd)
            if proc is not None and proc.poll() is None:
                proc.kill()

    def test_missing_body_errors_and_names_the_option(self):
        # Non-interactive with no body source at all: fail fast and say what
        # to pass, rather than recording a verdict with an empty body.
        result = subprocess.run(
            [sys.executable, str(REVIEW), *self.ARGS],
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
            cwd=str(self.tmp), env=self._env(),
        )
        self.assertEqual(result.returncode, 2, f"stdout: {result.stdout}")
        self.assertIn("--summary-file", result.stderr)
        self.assertNotIn("traceback", result.stderr.lower())
        self.assertFalse(
            self._evidence_file().exists(),
            "a refused record-review must not leave a verdict file behind",
        )

    def test_blank_body_is_refused_like_a_missing_one(self):
        # The enforcement is on the *body*, not on having typed the option:
        # a file (or a pipe) that resolves to whitespace is the verdict with
        # no body that the rule exists to refuse.
        blank = self.tmp / "blank.md"
        blank.write_text("\n   \n")
        result = subprocess.run(
            [sys.executable, str(REVIEW), *self.ARGS,
             "--summary-file", str(blank)],
            stdin=subprocess.DEVNULL, capture_output=True, text=True,
            cwd=str(self.tmp), env=self._env(),
        )
        self.assertEqual(result.returncode, 2, f"stdout: {result.stdout}")
        self.assertIn("empty verdict body", result.stderr)
        self.assertFalse(self._evidence_file().exists())

    def test_explicit_dash_reads_the_body_from_stdin(self):
        # Piping a body stays supported — it just has to be asked for, so the
        # read is the caller's choice and never an implicit gamble on stdin.
        result = subprocess.run(
            [sys.executable, str(REVIEW), *self.ARGS, "--summary-file", "-"],
            input="PIPED-BODY-SENTINEL\n", capture_output=True, text=True,
            cwd=str(self.tmp), env=self._env(),
        )
        self.assertEqual(result.returncode, 0, f"stderr: {result.stderr}")
        self.assertIn("PIPED-BODY-SENTINEL", self._evidence_file().read_text())



# ---------------------------------------------------------------------------
# Spec 122-01 — an arch `ESCALATE:` entry stops the slice for a person.
# ---------------------------------------------------------------------------


ARCH_ESCALATED_BODY = """\
VERDICT: fail

REASONING:
The slice re-implements an existing client.

SPECIFIC ISSUES:
- [blocker][spec] src/billing/client.ts:12 — ESCALATE: keep the new client or
  reuse the existing payments client (options: A keep, B reuse)
- [blocker][impl] src/billing/client.ts:40 — retry loop never backs off

RECONCILIATION NOTES:
none
"""


class ArchEscalationRecordNoticeTests(unittest.TestCase):
    """Slice 122-01 AC3: recording an escalated arch verdict prints a STOP
    notice after writing the record; every other recording is unchanged."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-rec-esc-"))
        self.spec = _make_spec_with_slice(self.tmp / "122-x", "02", "foo",
                                          arch_review=True)

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _record(self, pass_name, verdict, body):
        return subprocess.run(
            [sys.executable, str(REVIEW), "record-review", str(self.spec),
             "0XX-02", "--pass", pass_name, "--verdict", verdict,
             "--reviewer", "jig:reviewer", "--prompt-source", "review.py x",
             "--summary-file", "-"],
            input=body, capture_output=True, text=True,
            env={**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT)},
        )

    def test_escalated_arch_fail_prints_stop_notice(self):
        r = self._record("arch", "fail", ARCH_ESCALATED_BODY)
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        f = self.spec.parent / "reviews" / "slice-02-arch.md"
        self.assertTrue(f.is_file())
        self.assertIn("ESCALATE: keep the new client", f.read_text())
        out = r.stdout
        self.assertIn("recorded arch verdict", out)
        self.assertIn("STOP", out)
        self.assertIn("reuse the existing payments client", out)
        self.assertIn("memory.py add-inbox", out)
        self.assertIn("blocked_by:", out)
        self.assertNotIn("retry loop", out)

    def test_escalated_arch_needs_changes_also_prints_stop_notice(self):
        r = self._record("arch", "needs-changes", ARCH_ESCALATED_BODY)
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        self.assertIn("STOP", r.stdout)
        self.assertIn("a person must decide", r.stdout)

    def test_other_recordings_print_only_the_recorded_line(self):
        cases = (
            ("arch", "fail", "SPECIFIC ISSUES:\n- [blocker] x.py:1 — bug\n"),
            ("arch", "pass", ARCH_ESCALATED_BODY),
            ("craft", "fail", ARCH_ESCALATED_BODY),
        )
        for pass_name, verdict, body in cases:
            with self.subTest(pass_name=pass_name, verdict=verdict):
                r = self._record(pass_name, verdict, body)
                self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
                lines = r.stdout.splitlines()
                self.assertEqual(len(lines), 1, r.stdout)
                self.assertTrue(lines[0].startswith(
                    f"recorded {pass_name} verdict"), r.stdout)


class ArchEscalationPromptTests(unittest.TestCase):
    """Slice 122-01 AC4: the arch prompt states when and how to escalate."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="jig-rev-esc-")
        self.spec = Path(self.tmpdir) / "spec.md"
        write_synthetic_spec(self.spec, "031-02 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_arch_prompt_states_escalate_format(self):
        r = run_review("arch-review", str(self.spec), "031-02", "x.py")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        prompt = normalize_ws(r.stdout)
        self.assertIn("ESCALATE: <decision> (options: A, B)", prompt)
        self.assertIn("VERDICT: fail", prompt)
        for trigger in ("duplicates existing work", "effort past",
                        "no goal line", "hard-to-reverse"):
            self.assertIn(trigger, prompt, trigger)

    def test_craft_prompt_does_not_offer_escalation(self):
        r = run_review("pr-review", str(self.spec), "031-02", "x.py")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        self.assertNotIn("ESCALATE:", r.stdout)


class EscalationRecoveryDocsTests(unittest.TestCase):
    """Slice 122-01 AC5: the recovery docs cover the escalated case."""

    SPEC_WORKFLOW = REPO_ROOT / "skills" / "spec-workflow" / "SKILL.md"

    def test_spec_workflow_recovery_covers_escalation(self):
        text = normalize_ws(self.SPEC_WORKFLOW.read_text())
        start = text.find("**Escalated arch finding")
        self.assertGreater(start, -1,
                           "spec-workflow SKILL.md needs an "
                           "'Escalated arch finding' recovery case")
        case = text[start:start + 2000]
        for needle in ("ESCALATE:", "memory.py add-inbox", "blocked_by:",
                       "**Blocked:**", "re-run"):
            self.assertIn(needle, case, needle)

    def test_independent_review_points_at_the_escalated_case(self):
        text = normalize_ws(SKILL_MD.read_text())
        self.assertIn("ESCALATE:", text)
        self.assertIn("Escalated arch finding", text)



# ---------------------------------------------------------------------------
# Spec 122-02 — the arch pass reads its previous round from disk.
# ---------------------------------------------------------------------------


PREVIOUS_ARCH_RECORD = """\
---
slice: 0XX-02 — foo
pass: arch
verdict: needs-changes
reviewer: jig:reviewer
reviewed_at: 2026-11-01T00:00:00Z
prompt_source: review.py arch-review x
---

VERDICT: needs-changes

REASONING:
One boundary leak.
round: 1 · open: layering/billing-client · searched: BillingClient

SPECIFIC ISSUES:
- [blocker][impl] src/billing.py:3 — imports the web layer
"""


class ArchRoundCarryOverTests(unittest.TestCase):
    """Slice 122-02: with a previous arch record on disk, the arch prompt
    lets the reviewer read it after its own review; without one, the prompt
    is today's; other passes never change."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-rev-round-"))
        self.spec = _make_spec_with_slice(self.tmp / "122-r", "02", "foo",
                                          arch_review=True)
        self.record = self.spec.parent / "reviews" / "slice-02-arch.md"

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write_record(self, pass_name="arch"):
        path = self.spec.parent / "reviews" / f"slice-02-{pass_name}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(PREVIOUS_ARCH_RECORD)
        return path

    def _arch(self):
        r = run_review("arch-review", str(self.spec), "0XX-02", "x.py")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        return r.stdout

    def test_previous_record_turns_on_the_carry_over(self):
        self._write_record()
        prompt = self._arch()
        flat = normalize_ws(prompt)
        self.assertNotIn("seeing this work for the first time", flat)
        self.assertIn("Earlier review rounds of this slice exist only as "
                      "files", flat)
        self.assertIn("## Previous round", prompt)
        self.assertIn(str(self.record), prompt)
        self.assertIn("Only after you have reviewed the current "
                      "deliverables", flat)
        for status in ("resolved", "still open", "withdrawn"):
            self.assertIn(status, flat)
        self.assertIn("round: N · open: <ids> · searched: <anchors>", flat)
        # The ban on conversation context stays, with one named exception.
        self.assertIn("Do not refer to any prior conversation about this "
                      "task or to the implementer's reasoning. The one "
                      "exception is the previous arch record", flat)
        self.assertNotIn("Do not refer to any prior reasoning or discussion "
                         "about this task.", flat)
        # Read after the review: the section follows "Evaluate".
        self.assertLess(prompt.index("## Evaluate"),
                        prompt.index("## Previous round"))

    def test_no_record_keeps_todays_preamble_and_prohibitions(self):
        prompt = self._arch()
        flat = normalize_ws(prompt)
        self.assertIn("seeing this work for the first time", flat)
        self.assertIn("Do not refer to any prior reasoning or discussion "
                      "about this task.", flat)
        self.assertNotIn("## Previous round", prompt)

    def test_another_pass_record_does_not_turn_it_on(self):
        self._write_record("craft")
        prompt = self._arch()
        self.assertNotIn("## Previous round", prompt)
        self.assertIn("seeing this work for the first time",
                      normalize_ws(prompt))

    def test_embedded_slice_builds_as_round_one(self):
        spec = self.tmp / "embedded.md"
        write_synthetic_spec(spec, "031-02 alpha")
        r = run_review("arch-review", str(spec), "031-02", "x.py")
        self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
        self.assertNotIn("## Previous round", r.stdout)

    def test_every_arch_round_asks_for_the_round_line(self):
        line = ("round: N · open: <ids or none> · searched: "
                "<anchors or none>")
        self.assertIn(line, normalize_ws(self._arch()))
        self._write_record()
        self.assertIn(line, normalize_ws(self._arch()))

    def test_other_passes_unchanged_by_an_arch_record(self):
        # bug-review is left out: it takes a bug record, not a slice, so a
        # slice's arch record cannot reach it.
        summary = self.tmp / "health.txt"
        summary.write_text("clean\n")
        commands = (
            ("implementation", "x.py"),
            ("pr-review", "x.py"),
            ("code-health", "x.py", "--summary-file", str(summary)),
            ("reconciliation",),
            ("frame-critique", "x.py"),
            ("design-review", "x.py"),
        )

        def build_all():
            out = {}
            for cmd, *rest in commands:
                r = run_review(cmd, str(self.spec), "0XX-02", *rest)
                out[cmd] = (r.returncode, r.stdout)
            return out

        before = build_all()
        self._write_record()
        after = build_all()
        for cmd, *_ in commands:
            with self.subTest(cmd=cmd):
                self.assertEqual(before[cmd][0], 0, f"{cmd} failed to build")
                self.assertEqual(before[cmd], after[cmd])
                self.assertNotIn("## Previous round", after[cmd][1])


class ReviewerAgentRoundExceptionTests(unittest.TestCase):
    """Slice 122-02 AC5: `agents/reviewer.md` states the same exception."""

    def test_reviewer_agent_names_the_on_disk_exception(self):
        text = normalize_ws(
            (REPO_ROOT / "agents" / "reviewer.md").read_text())
        self.assertIn("previous review record", text)
        self.assertIn("after you have reviewed the current deliverables",
                      text)
        self.assertIn("evidence on disk", text)


# ---------------------------------------------------------------------------
# Spec 122-03 — one blocking rule (ADR-0014 §3) in the prompt and the docs.
# ---------------------------------------------------------------------------


# Live prose that states the REVIEWED block rule. Closed records (spec
# slices, accepted ADRs) keep their historical wording (ADR-0010) and are
# deliberately not scanned; the generated `hosts/` copies mirror `skills/`.
BLOCK_RULE_LIVE_DOCS = (
    *sorted((REPO_ROOT / "skills").glob("*/SKILL.md")),
    REPO_ROOT / "docs" / "workflow.md",
    REPO_ROOT / "templates" / "docs" / "workflow.md.template",
    *sorted((REPO_ROOT / "agents").glob("*.md")),
)
_NOT_BLOCKING_RE = re.compile(
    r"(?i)(?:does|do|is)(?:\s+not|n't)\s+block|non-blocking"
    r"|reconciliation-log\s+item")


def _prose_units(text: str):
    """Split markdown into paragraphs, then each paragraph into its list
    items, so one bullet is judged on its own."""
    for para in re.split(r"\n\s*\n", text):
        yield from re.split(r"\n(?=\s*(?:[-*]|\d+\.)\s)", para)


def _needs_changes_offenders(text: str) -> list:
    """Prose units that pair `needs-changes` with "does not block" (or a
    variant) or with "reconciliation-log items"."""
    return [normalize_ws(unit)[:120] for unit in _prose_units(text)
            if "needs-changes" in unit and _NOT_BLOCKING_RE.search(unit)]


class OneBlockingRuleTests(unittest.TestCase):
    """Slice 122-03: the shared craft/arch/code-health output format states
    ADR-0014 §3's authoring rule, and no live doc says a `needs-changes`
    does not block."""

    RULE = "`pass` when no `[blocker]` entry remains"

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp(prefix="jig-rev-rule-")
        self.spec = Path(self.tmpdir) / "spec.md"
        write_synthetic_spec(self.spec, "031-02 alpha")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir, ignore_errors=True)

    def test_craft_arch_and_code_health_prompts_state_the_rule(self):
        summary = Path(self.tmpdir) / "health.txt"
        summary.write_text("clean\n")
        for args in (("pr-review",), ("arch-review",),
                     ("code-health", "--summary-file", str(summary))):
            with self.subTest(command=args[0]):
                r = run_review(args[0], str(self.spec), "031-02", "x.py",
                               *args[1:])
                self.assertEqual(r.returncode, 0, f"stderr: {r.stderr}")
                flat = normalize_ws(r.stdout)
                self.assertIn(self.RULE, flat)
                self.assertIn("`needs-changes` or `fail` when at least one "
                              "entry is `[blocker]`", flat)

    def test_no_live_doc_says_needs_changes_does_not_block(self):
        offenders = [f"{path.relative_to(REPO_ROOT)}: {unit}"
                     for path in BLOCK_RULE_LIVE_DOCS
                     for unit in _needs_changes_offenders(path.read_text())]
        self.assertEqual(offenders, [],
                         "a live doc pairs `needs-changes` with 'does not "
                         "block' / 'reconciliation-log items' — ADR-0014 §3 "
                         "says only `pass` clears")

    def test_the_check_flags_the_old_wording(self):
        # The closed ADR-0014 Context section still carries the pre-122
        # wording; it is a record, so it is not scanned (ADR-0010). The check
        # must flag it — otherwise the live-doc scan proves nothing.
        adr = (REPO_ROOT / "docs" / "decisions" /
               "adr-0014-review-evidence-model.md").read_text()
        self.assertTrue(_needs_changes_offenders(adr))
        for variant in ("doesn't block", "do not block", "is non-blocking"):
            with self.subTest(variant=variant):
                self.assertTrue(_needs_changes_offenders(
                    f"- a craft `needs-changes` {variant}"))

    def test_spec_workflow_states_the_single_rule(self):
        text = normalize_ws(
            (REPO_ROOT / "skills" / "spec-workflow" / "SKILL.md").read_text())
        for clause in (
            "a pass clears only when its recorded verdict is `pass`",
            "Any `fail` or `needs-changes` verdict, from any pass, blocks",
            "`pass` when no `[blocker]` entry remains",
            "on into the deviation log",
            "records the verdict the reviewer returned",
            "never re-records a `needs-changes` as `pass` itself",
        ):
            with self.subTest(clause=clause):
                self.assertIn(clause, text)


class _HermeticCandidateFixture(unittest.TestCase):
    """Shared fake-HOME project for bugs 045/046. Nothing reads the real
    `~/.claude`: HOME is overridden for every subprocess. Enumeration also
    scans the Codex admin default `/etc/codex/skills`, which no CLI flag
    overrides, so a test that asserts exact counts or lists calls
    `_require_no_codex_admin` first."""

    def _require_no_codex_admin(self):
        codex_admin = Path("/etc/codex/skills")
        try:
            present = codex_admin.is_dir() and any(codex_admin.iterdir())
        except OSError:
            present = True  # unreadable: assume it could add candidates
        if present:
            self.skipTest("Codex admin skills under /etc/codex/skills would "
                          "join the enumerated set")

    def setUp(self):
        sys.path.insert(0, str(REPO_ROOT / "skills"))
        self.tmp = Path(tempfile.mkdtemp(prefix="jig-bug045-"))
        self.home = self.tmp / "home"
        self.user = self.home / ".claude" / "skills"
        self.user.mkdir(parents=True)
        self.plugins = self.home / ".claude" / "plugins"
        self.proj = self.tmp / "proj"
        self.specdir = self.proj / "docs" / "specs" / "099-x"
        self.spec = _make_spec_with_slice(self.specdir, "03", "enum")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _skill(self, root, dirname, desc, *, name=None, literal=False):
        d = root / dirname
        d.mkdir(parents=True, exist_ok=True)
        if literal:
            body = "description: |\n" + "".join(
                f"  {line}\n" for line in desc.splitlines())
        else:
            body = f"description: {desc}\n"
        (d / "SKILL.md").write_text(
            f"---\nname: {name or dirname}\n{body}---\n# x\n")

    def _run(self, *args, stdin=None):
        env = {**os.environ, "CLAUDE_PLUGIN_ROOT": str(REPO_ROOT),
               "HOME": str(self.home)}
        return subprocess.run([sys.executable, str(REVIEW), *args],
                              input=stdin, capture_output=True, text=True,
                              env=env)

    def _candidates(self, category="pr_review", pass_name="craft"):
        return self._run("candidates", category, str(self.spec), "0XX-03",
                         "--pass", pass_name)

    def _pass(self, pick, *extra):
        return self._run("pr-review", str(self.spec), "0XX-03", "a.py",
                         "--richer-skill", pick, *extra)

    def _record(self, *extra):
        return self._run("record-review", str(self.spec), "0XX-03",
                         "--pass", "craft", "--verdict", "pass",
                         "--reviewer", "x", "--prompt-source", "y",
                         "--summary-file", "-", *extra, stdin="VERDICT: pass\n")

    def _sidecar(self):
        return self.specdir / "reviews" / ".candidates" / "slice-03-craft.json"

    def _tiers(self):
        return {c["name"]: c["tier"]
                for c in json.loads(self._sidecar().read_text())["candidates"]}

    def _fields(self):
        from _common.parsing import parse_frontmatter
        ev = self.specdir / "reviews" / "slice-03-craft.md"
        return parse_frontmatter(ev.read_text())[0]


class Bug045CraftPassRicherSkillTests(_HermeticCandidateFixture):
    """Bug 045: the craft pass silently dropped a user's richer `pr-review`
    skill — a named pick lost without notice, a declared `--non-interactive`
    overriding an observable selection, and candidate tiering that ranked
    negated/substring mentions above the real reviewer."""

    _USER_PR_REVIEW = (
        "Multi-perspective code review for GitHub pull requests. Also use it "
        "when the user asks about their PR review inbox (\"what is in my PR "
        "review inbox?\").")

    # -- silent pick drop ------------------------------------------------
    def test_named_pick_with_non_interactive_and_no_sidecar_is_refused(self):
        self._skill(self.user, "pr-review", self._USER_PR_REVIEW)
        r = self._pass("pr-review", "--non-interactive")
        self.assertEqual(r.returncode, 2, r.stdout[:200])
        self.assertIn("candidates", r.stderr)
        self.assertIn("--richer-skill none", r.stderr)

    def test_unvalidated_named_pick_warns_on_stderr(self):
        self._skill(self.user, "review-pr-deep", "Deep PR review")
        self._candidates()
        r = self._pass("not-a-candidate")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("bundled `pr-review`", r.stdout)
        self.assertIn("warning: --richer-skill 'not-a-candidate' was not "
                      "applied (it is not in the `candidates` list", r.stderr)

    def test_vanished_pick_warns_with_its_reason(self):
        self._skill(self.user, "review-pr-deep", "Deep PR review")
        self._candidates()
        (self.user / "review-pr-deep" / "SKILL.md").unlink()
        r = self._pass("review-pr-deep")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("(its SKILL.md is no longer on disk)", r.stderr)

    def test_baseline_pick_warns_with_its_reason(self):
        # A shown entry whose path is a jig baseline (`jig-` prefixed) never
        # applies. Enumeration never shows one, so point a shown entry at it.
        self._skill(self.user, "review-pr-deep", "Deep PR review")
        base = self.proj / ".claude" / "skills"
        self._skill(base, "jig-pr-review", "Team baseline for PR review")
        self._candidates()
        data = json.loads(self._sidecar().read_text())
        entry = next(c for c in data["candidates"]
                     if c["name"] == "review-pr-deep")
        entry["path"] = str(base / "jig-pr-review" / "SKILL.md")
        self._sidecar().write_text(json.dumps(data))
        r = self._pass("review-pr-deep")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("(it is one of jig's own baseline skills)", r.stderr)

    def test_named_pick_with_non_interactive_and_a_sidecar_is_validated(self):
        # A sidecar means candidates were shown, so the pick is checked and
        # applied; the declaration does not refuse it.
        self._skill(self.user, "review-pr-deep", "Deep PR review")
        self._candidates()
        r = self._pass("review-pr-deep", "--non-interactive")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("review-pr-deep/SKILL.md", r.stdout)
        self.assertNotIn("warning", r.stderr)

    def test_named_pick_with_non_interactive_and_config_is_not_refused(self):
        # Config wins, so no shown list is needed and the pick is ignored.
        self._skill(self.user, "team-pr", "Team PR review standard")
        (self.proj / "scaffold.json").write_text(
            json.dumps({"review": {"pr_review_skill": "team-pr"}}))
        r = self._pass("review-pr-deep", "--non-interactive")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("team-pr/SKILL.md", r.stdout)
        self.assertNotIn("cannot be applied", r.stderr)

    def test_ci_path_runs_clean(self):
        r = self._pass("none", "--non-interactive")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("warning", r.stderr)

    def test_fail_fast_names_candidates_first_and_non_interactive_as_ci_only(self):
        r = self._pass("none")
        self.assertEqual(r.returncode, 2)
        self.assertLess(r.stderr.index("candidates"),
                        r.stderr.index("--non-interactive"))
        self.assertIn("--non-interactive with `--richer-skill none`",
                      r.stderr)

    # -- the record must not claim a rejected pick was applied -------------
    def test_rejected_pick_is_recorded_as_rejected(self):
        self._skill(self.user, "review-pr-deep", "Deep PR review")
        self._candidates()
        self.assertEqual(self._pass("not-a-candidate").returncode, 0)
        r = self._record()
        self.assertEqual(r.returncode, 0, r.stderr)
        f = self._fields()
        self.assertEqual(f["substrate"], "shown")
        self.assertEqual(f["applied_skill"], "none")
        self.assertEqual(f["rejected_pick"], "not-a-candidate")

    def test_applied_pick_has_no_rejected_line(self):
        self._skill(self.user, "review-pr-deep", "Deep PR review")
        self._candidates()
        self.assertEqual(self._pass("review-pr-deep").returncode, 0)
        self._record()
        f = self._fields()
        self.assertEqual(f["applied_skill"], "review-pr-deep")
        self.assertNotIn("rejected_pick", f)

    # -- declaration must not override an observable selection -----------
    def test_non_interactive_record_with_picked_sidecar_records_shown(self):
        self._skill(self.user, "review-pr-deep", "Deep PR review")
        self._candidates()
        self.assertEqual(self._pass("review-pr-deep").returncode, 0)
        r = self._record("--non-interactive")
        self.assertEqual(r.returncode, 0, r.stderr)
        f = self._fields()
        self.assertEqual(f["substrate"], "shown")
        self.assertEqual(f["applied_skill"], "review-pr-deep")
        self.assertFalse(self._sidecar().exists())  # consumed, never stale

    # -- tiering -----------------------------------------------------------
    def test_user_reviewer_with_incidental_word_elsewhere_is_high_confidence(self):
        self._skill(self.user, "pr-review", self._USER_PR_REVIEW)
        self._candidates()
        self.assertEqual(self._tiers()["pr-review"], "high-confidence")

    def test_negated_and_substring_mentions_are_not_high_confidence(self):
        cache = self.plugins / "cache" / "mkt" / "servo" / "0.12.0" / "skills"
        self._skill(cache, "agent-loop",
                    "Run a headless agent loop. Do NOT fire on: \"review my "
                    "PR\" / \"code review\" — out of scope. The judge is "
                    "not a PR reviewer.", name="servo:agent-loop")
        self._skill(cache, "autonomy-readiness",
                    "Decide whether a goal is ready, e.g. \"review this "
                    "prompt before I let it run\".",
                    name="servo:autonomy-readiness")
        self._skill(cache, "quality-gate",
                    "Score a target with the composite oracle.\n"
                    "Do NOT fire on:\n"
                    "- \"lint this\" / \"run my tests\"\n"
                    "- \"review my code\" / \"code review\"\n",
                    name="servo:quality-gate", literal=True)
        self._skill(self.user, "spec-review",
                    "Build a spec reviewer prompt. Do not use for ad-hoc code "
                    "review unrelated to a spec.")
        self._candidates()
        tiers = self._tiers()
        for name in ("servo:agent-loop", "servo:autonomy-readiness",
                     "servo:quality-gate", "spec-review"):
            with self.subTest(name=name):
                self.assertEqual(tiers[name], "speculative")

    def test_jig_copies_under_suffixed_or_trashed_plugin_dirs_excluded(self):
        self._skill(self.plugins / ".trash" / "123-abc" / "jig~g4" / "skills",
                    "independent-review", "Do code review of a slice")
        self._skill(self.plugins / "synced" / "s1" / "jig~g2" / "skills",
                    "pr-review", "Team baseline for PR and code review")
        self._skill(self.plugins / ".trash" / "456-def" / "other" / "skills",
                    "old-reviewer", "Deleted plugin's code review skill")
        self._candidates()
        names = set(self._tiers())
        self.assertNotIn("independent-review", names)
        self.assertNotIn("pr-review", names)
        self.assertNotIn("old-reviewer", names)

    # -- output shape ------------------------------------------------------
    def test_candidates_output_is_compact_and_leads_with_a_summary(self):
        self._require_no_codex_admin()
        self._skill(self.user, "pr-review", self._USER_PR_REVIEW)
        cache = self.plugins / "cache" / "mkt" / "tools" / "1.0" / "skills"
        self._skill(cache, "deep-review",
                    "Deep code review.\nChecks security.\nChecks tests.\n",
                    literal=True)
        for i in range(40):
            self._skill(cache, f"tool-{i:02d}", f"Unrelated tool {i}.")
        r = self._candidates()
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = r.stdout.splitlines()
        # A summary with both tier counts comes before any entry ...
        self.assertRegex(lines[1], r"^2 high-confidence, 40 speculative\.")
        # ... every candidate fits on few lines, however many there are ...
        self.assertLess(len(lines), 16, r.stdout)
        # ... a high-confidence description is collapsed onto its entry line ...
        self.assertIn("- deep-review :: Deep code review. Checks security. "
                      "Checks tests.", r.stdout)
        # ... and every speculative name survives a `head -n 12`.
        head = "\n".join(lines[:12])
        for i in range(40):
            self.assertIn(f"tool-{i:02d}", head)


class Bug046ReviewRecordSkillInventoryTests(_HermeticCandidateFixture):
    """Bug 046: a committed review record must not carry the machine's whole
    skill inventory — only the anomaly's reference class (high-confidence) and
    the applied skill."""

    def setUp(self):
        super().setUp()
        self._require_no_codex_admin()  # every test here asserts exact lists
        self._skill(self.user, "review-pr-deep", "Deep PR review")
        self._skill(self.user, "weather", "Tells you the weather")
        self._skill(self.user, "acme-internal-deploy", "Ship to staging")

    def test_shown_record_names_only_high_confidence_candidates(self):
        self._candidates()
        self.assertEqual(self._pass("review-pr-deep").returncode, 0)
        r = self._record()
        self.assertEqual(r.returncode, 0, r.stderr)
        f = self._fields()
        self.assertEqual(f["shown_candidates"],
                         ["review-pr-deep:high-confidence"])
        self.assertEqual(f["shown_speculative_count"], "2")
        text = (self.specdir / "reviews" / "slice-03-craft.md").read_text()
        self.assertNotIn("weather", text)
        self.assertNotIn("acme-internal-deploy", text)

    def test_speculative_pick_is_named_once_as_the_applied_skill(self):
        self._candidates()
        self.assertEqual(self._pass("weather").returncode, 0)
        self._record()
        f = self._fields()
        self.assertEqual(f["applied_skill"], "weather")
        self.assertNotIn("weather:speculative", f["shown_candidates"])
        text = (self.specdir / "reviews" / "slice-03-craft.md").read_text()
        self.assertEqual(text.count("weather"), 1)
        self.assertNotIn("acme-internal-deploy", text)

    def test_no_high_confidence_records_an_empty_list_and_a_count(self):
        import shutil
        shutil.rmtree(self.user / "review-pr-deep")
        self._candidates()
        self.assertEqual(self._pass("none").returncode, 0)
        self._record()
        f = self._fields()
        self.assertEqual(f["shown_candidates"], [])
        self.assertEqual(f["shown_speculative_count"], "2")
        text = (self.specdir / "reviews" / "slice-03-craft.md").read_text()
        self.assertNotIn("weather", text)

    def test_config_branch_consumes_the_sidecar(self):
        # `candidates` writes a sidecar even when config wins; the record
        # must not leave it (and the inventory it holds) behind.
        (self.proj / "scaffold.json").write_text(
            json.dumps({"review": {"pr_review_skill": "review-pr-deep"}}))
        self._candidates()
        self.assertTrue(self._sidecar().exists())
        self.assertEqual(self._pass("none").returncode, 0)
        r = self._record()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self._fields()["substrate"], "config")
        self.assertFalse(self._sidecar().exists())

    def test_anomaly_still_sees_declined_high_confidence(self):
        self._candidates()
        self.assertEqual(self._pass("weather").returncode, 0)
        self._record()
        from _common import review_evidence as ev
        self.assertEqual(ev.substrate_anomaly(self._fields()),
                         ["review-pr-deep"])


if __name__ == "__main__":
    unittest.main()
