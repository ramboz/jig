"""
jig scaffold-init — slice 001-01 greenfield-scaffold

Generates an AI-native dev workspace from `templates/` into a target directory.
Reads CLAUDE_PLUGIN_ROOT to locate the plugin's template dir.

Usage:
    python3 scaffold.py <target-dir>

The script is deterministic: no network, no user prompts. Q&A interaction
is a later slice (001-05); signal detection is 001-03.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _common import project_layout
from _common.atomic_io import atomic_write_text

# Slice 113-03 (agents): reuses the SAME `tools:` block-list parser
# `land.py`/`workflow.py`'s frontmatter reads already depend on, rather than
# writing a second one just to read a source agent's `tools:` list.
from _common.parsing import parse_frontmatter

# Sibling module in this same skill dir. Insert THIS dir on sys.path so the
# import resolves no matter how scaffold.py is loaded — as a script (dir already
# on sys.path), as a namespace-package import, or via importlib
# `spec_from_file_location` (migrate.py / build_codex_plugin.py, which do NOT
# add the dir). Owns the governance-plane renderers + protected-glob set
# (ADR-0051 / slice 106-01).
sys.path.insert(0, str(Path(__file__).resolve().parent))
import governance  # noqa: E402

# Team-signal detection + the .jig/no-people-md marker contract live in
# _common per ADR-0002's rule-of-three (slice 050-02): scaffold-init,
# memory-sync, and workflow.py stale are the three callers. Re-exported
# here so scaffold's existing public names (`count_team_contributors`,
# `detect_team`, the marker helpers) keep resolving for callers and tests.
from _common.team_signal import (  # noqa: F401  (re-export)
    NO_PEOPLE_MD_RELPATH,
    count_team_contributors,
    no_people_md_marker_path,
    people_md_path,
    team_signal_fires,
    write_no_people_md_marker,
)

# Tier 0 always installs. Tier 1 is gated on test signals (per the
# historical Spike 001a signal-detection findings:
# "default for most projects" = "most projects have tests, so most install tier-1").
# Tier 2 is offered, never auto-installed.
LLM_LIBRARIES = {
    "openai", "anthropic", "langchain", "llamaindex",
    "@anthropic-ai/sdk", "@anthropic-ai/claude-code",
}
TEST_LIBRARIES_NPM = {"vitest", "jest", "mocha", "ava"}
SKIP_DIRS = {
    "node_modules", ".git", "dist", "build", "target",
    "__pycache__", ".venv", "venv", ".tox", ".pytest_cache",
}
NODE_TEST_EXTENSIONS = {".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx"}
NODE_TEST_IMPORT_RE = re.compile(
    r"(?:from\s+[\"']node:test[\"']|require\(\s*[\"']node:test[\"']\s*\))"
)
NODE_TEST_SCRIPT_RE = re.compile(r"\bnode\b[^|&]*--test\b")

# Per-tier skill inventory (ADR-0007). The per-skill `installed_skills`
# field in scaffold.json is derived from this table plus the tier-
# selection logic. Adding a new skill to a tier means a one-line edit
# here; the manifest, brief.md, and verify_install all pick it up.
# Order within each tier is stable to keep `scaffold.json` diffs minimal.
_TIER_SKILLS = {
    "tier-0": [
        "scaffold-init",
        "memory-sync",
        "spec-workflow",
        "independent-review",
        "migrate",
        "vision-elicitation",
        "contracts",  # deliberate stub per ADR-0002 — still copied
    ],
    "tier-1": [
        "adr-workflow",
        "tdd-loop",
        "slice-land",
        "pr-review",
        "arch-review",
        "clarify",
        "analyze",
        "security-review",
        "code-health",  # spec 060 / ADR-0017 — Tier-1 detect-and-drive linter
        "explain",  # spec 065-03 — on-demand vocabulary/artifact explainer
        "bug-fix",  # spec 058 / ADR-0016 — proportional teeth-gated bug lifecycle
        "reframe",  # spec 067 / ADR-0024 — re-baseline the corpus on a moved reference
        "orient",  # read-only project-orientation briefing; zero-write, renders to stdout
    ],
    "tier-2": [],  # no Tier 2 skills land in jig yet
}

# Reverse lookup skill-name → tier, derived once from the single
# source-of-truth table above. `_enumerate_skills` walks `_TIER_SKILLS`
# forward (tier → skills); the tier-gated copy needs the inverse
# (skill → tier). Built at module load so the two traversals can't drift
# (slice 038-04 reconciliation — replaces an inline rebuild in
# `_copy_skills_and_agents`).
_SKILL_TO_TIER = {
    skill: tier
    for tier, skills in _TIER_SKILLS.items()
    for skill in skills
}


def _is_jig_source_checkout(path: Path) -> bool:
    """True if `path` is the root of a jig *source* checkout rather than any
    packaged form of jig.

    Keyed on markers that exist **only** in the source repo, not on generic
    directory names: `hosts/` (the per-host package tree, which no package
    contains — a Claude install is `hosts/claude` repackaged) plus
    `scripts/build_host_packages.py` (a dev-only builder; the release zip ships
    just four allowlisted `scripts/` files, per
    `install_contract.RELEASE_INCLUDE_SCRIPT_FILES`, and this is not one).

    The second marker earns its keep: `hosts/` + `scripts/` alone are common
    enough that an unrelated monorepo vendoring jig underneath it would trip
    the walk-up in `scaffolding_from_source_checkout`."""
    return (path / "hosts").is_dir() and (
        path / "scripts" / "build_host_packages.py"
    ).is_file()


def scaffolding_from_source_checkout(plugin: Path) -> bool:
    """Slice 099-01 (ADR-0041 OQ2) — is this run the README **clone-and-run
    shape**: driven out of a jig source checkout?

    This detects a **topology**, not the condition "no plugin is installed".
    It is a positive, host-independent signal for the largest known
    plugin-less population — README's two `git clone … && python3
    …/scaffold.py` recipes — and is **not** a general answer to "will jig work
    here". Shapes it does not catch, each of which also yields an empty
    scaffold: an unzipped release package run directly (that tree is
    `hosts/claude` repackaged, so it reads as installed-plugin-shaped), a
    hand-copied plugin tree, and a cross-host run (`--host codex` from an
    installed *Claude* plugin).

    So a quiet result is not proof that jig will work. ADR-0041 OQ2 prices that
    residual, and records the two rejected alternatives — keying on the host
    plugin-root variable being unset was one-sided, and its Codex arm rested on
    an environment claim `docs/architecture.md` does not support."""
    for candidate in (plugin, *plugin.parents):
        if _is_jig_source_checkout(candidate):
            return True
    return False


def plugin_root(host: str = "claude") -> Path:
    """Locate the jig runtime root, falling back to this script's parents."""
    env_root = os.environ.get("CLAUDE_PLUGIN_ROOT")
    if host == "claude" and env_root:
        return Path(env_root).resolve()
    script = Path(__file__).resolve()
    if (
        host == "copilot"
        and len(script.parents) > 3
        and script.parents[2].name == ".github"
        and (script.parents[3] / ".plugin" / "plugin.json").is_file()
    ):
        return script.parents[3]
    # Fallback: scaffold.py lives at <plugin-root>/skills/scaffold-init/scaffold.py
    return script.parents[2]


def default_host_for_scaffold_script(script: "Path | None" = None) -> str:
    """Infer the host when a packaged scaffold helper is invoked directly.

    Source-checkout and Claude-package invocations historically defaulted to
    Claude. A Copilot package nests this file under
    `<plugin-root>/.github/skills/scaffold-init/scaffold.py`; in that shape,
    defaulting to Claude creates the wrong primer and then looks for the wrong
    manifest. The package topology is unambiguous, so detect it before argparse
    chooses the renderer.
    """
    script = (script or Path(__file__)).resolve()
    if (
        len(script.parents) > 3
        and script.parents[2].name == ".github"
        and (script.parents[3] / ".plugin" / "plugin.json").is_file()
    ):
        return "copilot"
    return "claude"


class PluginManifestError(RuntimeError):
    """Raised when no host plugin manifest can yield a release version
    (absent, malformed JSON, or missing/empty `version`). Slice 046-02 reads
    the scaffold's recorded `jig_version` from the package manifest — the
    single source of truth — so a bad manifest must fail loudly rather than
    let scaffold output record an invented version."""


def _read_plugin_version(plugin: Path) -> str:
    """Return the release version from the package's host manifest.

    This is the canonical source for `scaffold.json.jig_version` (spec 046,
    AC #1) — no production code hard-codes the release version. Source and
    Claude packages carry `.claude-plugin/plugin.json`; Codex packages carry
    `.codex-plugin/plugin.json`. Raises `PluginManifestError`, naming the
    manifest path and the problem, when no manifest is present, the selected
    manifest is malformed JSON, or it lacks a non-empty `version`. Callers
    read this before the first scaffold file write so a bad manifest fails
    fast and leaves no partial scaffold (AC #3)."""
    candidates = [
        plugin / ".claude-plugin" / "plugin.json",
        plugin / ".codex-plugin" / "plugin.json",
        plugin / ".plugin" / "plugin.json",
    ]
    manifest_path = next((path for path in candidates if path.is_file()), None)
    if manifest_path is None:
        choices = " or ".join(str(path) for path in candidates)
        raise PluginManifestError(
            f"plugin manifest not found: {choices} — cannot derive the jig "
            "version for scaffold metadata."
        )
    try:
        manifest = json.loads(manifest_path.read_text())
    except json.JSONDecodeError as exc:
        raise PluginManifestError(
            f"plugin manifest {manifest_path} is not valid JSON: {exc}"
        ) from exc
    version = manifest.get("version")
    if not version:
        raise PluginManifestError(
            f"plugin manifest {manifest_path} has no non-empty 'version' "
            "field — cannot derive the jig version for scaffold metadata."
        )
    return version


class UnrenderedPlaceholderError(RuntimeError):
    """Raised when a template contains placeholders no substitution covered."""


def render(template_text: str, substitutions: dict) -> str:
    """Replace `{{KEY}}` placeholders. Raises if any remain — silent leftovers
    indicate a template/scaffold-code mismatch and should fail loudly."""
    out = template_text
    for key, value in substitutions.items():
        out = out.replace(f"{{{{{key}}}}}", value)
    leftover = sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", out)))
    if leftover:
        raise UnrenderedPlaceholderError(
            f"unrendered placeholders: {leftover}"
        )
    return out


def copy_template(src: Path, dst: Path, substitutions: dict,
                  pre_render=None, post_render=None) -> None:
    """Read a `.template` file, render `{{KEY}}` placeholders, write to dst.

    `post_render` (slice 046-01) is an optional `str -> str` transform
    applied to the rendered body before writing. The greenfield in-repo
    scaffold passes `_rewrite_skill_md_paths` here so documented
    `${CLAUDE_PLUGIN_ROOT}/skills/<name>/` helper paths become the copied
    `${CLAUDE_PROJECT_DIR}/.claude/skills/jig-<name>/` paths — the same
    rewrite SKILL.md bodies already get, now applied to rendered docs so
    the commands they document actually run inside the scaffolded target.
    `--plugin-only` passes `None` (no rewrite — the plugin-root path is
    correct when machinery is NOT copied locally).

    `pre_render` (bug 015) is an optional `str -> str` transform applied to the
    RAW template, *before* substitution — so it rewrites jig's own prose while
    leaving substituted values alone. Use it for the host translation
    (`Claude` -> `Codex`, `CLAUDE.md` -> `AGENTS.md`), whose blanket word
    replacements must not reach user-derived values such as `PROJECT_NAME`.
    `post_render` stays the right hook for transforms that are safe on values
    too (the layout link rewrite)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    body = src.read_text()
    if pre_render is not None:
        body = pre_render(body)
    rendered = render(body, substitutions)
    if post_render is not None:
        rendered = post_render(rendered)
    atomic_write_text(dst, rendered)


class AlreadyScaffoldedError(RuntimeError):
    """Raised when target already has a scaffold.json — refuses to overwrite."""


class UnmanagedHooksError(RuntimeError):
    """Raised by slice 016-02 when `.claude/settings.json` already exists with
    hooks present, but no jig-managed marker on any of them. Same safety
    stance as AlreadyScaffoldedError — refuses to merge silently. `--force`
    is the documented escape hatch."""


class CodexAgentInstallConflictError(RuntimeError):
    """Raised when Codex agent install would overwrite user-owned content."""


class CodexAgentRoleError(RuntimeError):
    """Raised when a Codex agent role lacks an explicit sandbox mapping."""


class CopilotSkillNameError(RuntimeError):
    """Raised when a skill's `name:` frontmatter field contains `:` — Copilot's
    skill loader rejects a namespace-unsafe name (spike 113-01 AC2 /
    ADR-0061). jig source names are already colon-free (0/20 probed at spike
    time); this guards against regression rather than papering over one."""


class CopilotAgentToolError(RuntimeError):
    """Raised when a source agent's `tools:` frontmatter names a Claude tool
    absent from `CopilotScaffoldRenderer.CLAUDE_TO_COPILOT_TOOLS` (slice
    113-03). A closed, hand-verified mapping — an unmapped tool is a source
    drift to fix (a new Claude tool added to `agents/*.md` with no Copilot
    counterpart decided yet), not something to silently drop or pass
    through unmapped into a rendered `.agent.md`."""


class CopilotHookEventError(RuntimeError):
    """Raised when a Claude hook event name is absent from
    `CopilotScaffoldRenderer.CLAUDE_TO_COPILOT_EVENTS` (slice 113-04). Mirrors
    `CopilotAgentToolError`'s stance for the event-name half of the hook
    translation: an unmapped event is a gap to fix or explicitly record as
    unmappable (ADR-0061), never a silently-passed-through PascalCase string
    written into a camelCase `.github/hooks/*.json` file."""


class LooksAlreadySpecDrivenError(RuntimeError):
    """Raised when target has no scaffold.json but ≥3 of the four migrate
    triggers (specs-or-slices, decisions-or-adrs, workflow.md,
    architecture.md). Slice 008-05 introduced this to route users to
    `/jig:migrate` instead of polluting their tree.

    The `triggers` attribute is the list of trigger paths actually found
    (Path objects relative to target), so CLI surfaces can render them
    verbatim in the user-facing message."""

    def __init__(self, message: str, triggers: list):
        super().__init__(message)
        self.triggers = triggers


# Watermark embedded in scaffolded primer templates — its presence means
# "this primer was generated by jig", which is how we distinguish a
# jig-partial state (crashed mid-scaffold, no scaffold.json) from a user's
# pre-existing spec-driven project. Slice 032-02: used by
# `_is_jig_partial_state` to short-circuit `_looks_already_spec_driven` during
# recovery from an interrupted scaffold.
_JIG_CLAUDE_MD_WATERMARK = "Generated by [jig]"


def _is_jig_partial_state(target: Path) -> bool:
    """Return True iff `target` looks like a previously-interrupted jig
    scaffold (a host primer exists with the jig watermark, but scaffold.json
    is absent). Slice 032-02: distinguishes a crashed mid-scaffold from a
    user's pre-existing spec-driven project, so the recovery re-run can
    proceed without `--force`.

    Reads known primer files best-effort — any I/O failure for one primer is
    ignored. If no jig watermark is confirmed, the safer side is to fall
    through to `_looks_already_spec_driven` and route to /jig:migrate."""
    for primer_name in ("CLAUDE.md", "AGENTS.md"):
        primer = target / primer_name
        if not primer.is_file():
            continue
        try:
            if _JIG_CLAUDE_MD_WATERMARK in primer.read_text():
                return True
        except OSError:
            continue
    return False


def _looks_already_spec_driven(target: Path) -> tuple:
    """Check whether `target` already has a spec-driven layout that
    `migrate.py` would recognize as adoptable.

    Returns `(triggered, triggers)` where `triggers` is a list of
    relative-path strings of detected artifacts. `triggered` is True iff
    ≥3 of the four trigger categories are present.

    Approximates `migrate.py`'s `compute_verdict` heuristic — broader,
    because this check fires before scaffold pollutes the tree, so a
    false positive (route to /jig:migrate when the user meant greenfield)
    is recoverable via --force, while a false negative (silently scaffold
    over real specs) is destructive. Specifically: this check treats
    `docs/specs/` and `docs/slices/` as triggers even when empty; the
    migrate verdict only counts them when they contain content. The
    safer side to err on is False-positive-routes-to-migrate."""
    triggers = []
    # 1. spec-or-slice dir
    if (target / "docs" / "specs").is_dir():
        triggers.append("docs/specs/")
    elif (target / "docs" / "slices").is_dir():
        triggers.append("docs/slices/")
    # 2. decisions-or-adrs dir
    if (target / "docs" / "decisions").is_dir():
        triggers.append("docs/decisions/")
    elif (target / "docs" / "adrs").is_dir():
        triggers.append("docs/adrs/")
    # 3. workflow doc
    if (target / "docs" / "workflow.md").is_file():
        triggers.append("docs/workflow.md")
    # 4. architecture doc
    if (target / "docs" / "architecture.md").is_file():
        triggers.append("docs/architecture.md")
    return (len(triggers) >= 3, triggers)


@dataclass
class Signals:
    """Detected project signals. Per spec 001's signal-detection findings."""
    has_llm_agent_files: bool
    has_ci: bool
    has_tests: bool
    is_team: bool


@dataclass
class Overrides:
    """Q&A wizard answers (slice 001-05). None = unset (defer to filesystem inference).
    True/False = explicit user answer that overrides the corresponding detector."""
    is_team: bool = None  # type: ignore[assignment]
    has_ci: bool = None  # type: ignore[assignment]
    has_tests: bool = None  # type: ignore[assignment]
    has_llm_agent_files: bool = None  # type: ignore[assignment]
    runtime: str = None  # type: ignore[assignment]

    def apply_to(self, signals: Signals) -> Signals:
        """Return a new Signals with overrides applied. None fields pass through."""
        return Signals(
            has_llm_agent_files=(self.has_llm_agent_files
                                 if self.has_llm_agent_files is not None
                                 else signals.has_llm_agent_files),
            has_ci=(self.has_ci if self.has_ci is not None else signals.has_ci),
            has_tests=(self.has_tests if self.has_tests is not None else signals.has_tests),
            is_team=(self.is_team if self.is_team is not None else signals.is_team),
        )


def _read_json_safe(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except Exception:
        return {}


def _read_text_safe(path: Path) -> str:
    try:
        return path.read_text()
    except Exception:
        return ""


def _detect_llm_agent(target: Path) -> bool:
    """High-confidence signals only — see spec 001's signal-detection findings."""
    # File / directory presence at root
    if (target / "AGENTS.md").is_file():
        return True
    if (target / ".cursor").is_dir():
        return True
    if (target / ".github" / "copilot-instructions.md").is_file():
        return True
    # *.prompt.md or *.system-prompt.md at root (shallow — no recursion)
    for entry in target.iterdir():
        if entry.is_file() and (entry.name.endswith(".prompt.md")
                                or entry.name.endswith(".system-prompt.md")):
            return True

    # package.json deps
    pkg = _read_json_safe(target / "package.json")
    if pkg:
        deps = set()
        for key in ("dependencies", "devDependencies", "peerDependencies"):
            deps.update((pkg.get(key) or {}).keys())
        if deps & LLM_LIBRARIES:
            return True

    # requirements.txt
    reqs = _read_text_safe(target / "requirements.txt").lower()
    if reqs:
        for lib in LLM_LIBRARIES:
            # match at line-start, optionally with version pin
            if re.search(rf"(?im)^{re.escape(lib)}\b", reqs):
                return True

    # pyproject.toml — lightweight regex match (we don't pull in a TOML parser).
    # Require the lib to appear in dependency-style position to avoid
    # description-string false positives ("openai integration helper" etc.).
    pyproject = _read_text_safe(target / "pyproject.toml")
    if pyproject:
        for lib in LLM_LIBRARIES:
            esc = re.escape(lib)
            # Quoted list entry: "lib>=1.0", "lib", "lib", "x"
            # Either followed by a version-pin op, OR closing quote then `,` or `]` (list context)
            quoted = rf'["\']{esc}(?:[><=~^!]|["\']\s*[,\]])'
            # Poetry table key: ^  lib = "..."
            table_key = rf'(?im)^\s*{esc}\s*=\s*["\']'
            if re.search(quoted, pyproject) or re.search(table_key, pyproject):
                return True

    return False


def _detect_ci(target: Path) -> bool:
    """High-confidence CI files only.

    See spec 001's signal-detection findings. Makefiles excluded.
    """
    workflows = target / ".github" / "workflows"
    if workflows.is_dir() and any(workflows.iterdir()):
        return True
    if (target / "Jenkinsfile").is_file():
        return True
    if (target / ".circleci").is_dir():
        return True
    if (target / ".travis.yml").is_file():
        return True
    if (target / ".gitlab-ci.yml").is_file():
        return True
    return False


def _package_test_script_uses_node_test(pkg: dict) -> bool:
    scripts = pkg.get("scripts") if isinstance(pkg, dict) else {}
    if not isinstance(scripts, dict):
        return False
    test_script = scripts.get("test")
    if not isinstance(test_script, str):
        return False
    return NODE_TEST_SCRIPT_RE.search(test_script) is not None


def _file_imports_node_test(path: Path) -> bool:
    if path.suffix not in NODE_TEST_EXTENSIONS:
        return False
    return NODE_TEST_IMPORT_RE.search(_read_text_safe(path)) is not None


def _has_node_test_import_shallow(target: Path) -> bool:
    try:
        for entry in target.iterdir():
            if entry.is_file() and _file_imports_node_test(entry):
                return True
            if entry.is_dir() and entry.name not in SKIP_DIRS:
                try:
                    for sub in entry.iterdir():
                        if sub.is_file() and _file_imports_node_test(sub):
                            return True
                except (PermissionError, OSError):
                    continue
    except (PermissionError, OSError, FileNotFoundError):
        return False
    return False


def _detect_tests(target: Path) -> bool:
    """High-confidence test-framework signals — see spec 001's signal-detection findings."""
    # Python
    if (target / "pytest.ini").is_file():
        return True
    if (target / "conftest.py").is_file():
        return True
    pyproject = _read_text_safe(target / "pyproject.toml")
    if "[tool.pytest" in pyproject:
        return True

    # JS/TS — vitest / jest config files
    for cfg in ("vitest.config.ts", "vitest.config.js", "vitest.config.mjs",
                "jest.config.ts", "jest.config.js", "jest.config.json"):
        if (target / cfg).is_file():
            return True
    # package.json dev/regular deps
    pkg = _read_json_safe(target / "package.json")
    if pkg:
        deps = set()
        for key in ("dependencies", "devDependencies"):
            deps.update((pkg.get(key) or {}).keys())
        if deps & TEST_LIBRARIES_NPM:
            return True
        if _package_test_script_uses_node_test(pkg):
            return True
    if _has_node_test_import_shallow(target):
        return True

    # Go — shallow scan for *_test.go at root only (per spike: ≤2 levels deep)
    for entry in target.iterdir():
        if entry.is_file() and entry.name.endswith("_test.go"):
            return True

    return False


def detect_signals(target: Path) -> Signals:
    """Compose all detectors. Each is independent and exception-safe internally."""
    if not target.exists():
        return Signals(False, False, False, False)
    return Signals(
        has_llm_agent_files=_detect_llm_agent(target),
        has_ci=_detect_ci(target),
        has_tests=_detect_tests(target),
        is_team=detect_team(target),
    )


def detect_team(target: Path) -> bool:
    """True iff `target`'s git history shows >= the team threshold of distinct
    mailmap-normalized author emails. Solo is the safe default. Thin wrapper
    over `_common.team_signal.team_signal_fires` — the count logic, the
    threshold, and the fail-soft + monorepo-guard behavior all live in the
    shared module (ADR-0002 rule-of-three, slice 050-02); this name is kept
    because `detect_signals` and `_render_brief` reference it."""
    return team_signal_fires(target)


def _select_tiers(signals: Signals) -> tuple[list, list]:
    """Map signals to (installed_tiers, offered_tiers). Per spec 001's signal-detection findings:
    permissive offer, conservative install."""
    installed = ["tier-0"]
    if signals.has_tests:
        installed.append("tier-1")
    offered = []
    if signals.has_llm_agent_files:
        offered.append("tier-2")
    return installed, offered


def _enumerate_skills(installed_tiers: list) -> list:
    """ADR-0007 — given the installed tiers, return the flat list of
    `<tier>/<skill>` strings that scaffold-init will install. Invariant:
    `set(s.split("/")[0] for s in result) == set(installed_tiers)`.
    """
    out = []
    for tier in installed_tiers:
        for skill in _TIER_SKILLS.get(tier, []):
            out.append(f"{tier}/{skill}")
    return out


# ---------- Slice 038-04: post-scaffold tier upgrade (ADR-0012) ----------
# These let `migrate.py copy-machinery` resolve and raise the installed
# tier of an already-scaffolded project from its `scaffold.json`, so a
# Tier-0 floor install can additively gain Tier 1 without re-scaffolding.

def read_installed_tiers(target: Path) -> "list | None":
    """Return `installed_tiers` from `target/scaffold.json`, or None when no
    manifest exists / is unreadable / lacks the field. None signals "tiers
    unknown" — callers treat it as copy-all (the spec-021 migrate default
    for a project that was never scaffold-init'd)."""
    manifest = target / "scaffold.json"
    if not manifest.is_file():
        return None
    try:
        data = json.loads(manifest.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    tiers = data.get("installed_tiers")
    return tiers if isinstance(tiers, list) else None


def plan_installed_tiers(target: Path, add_tiers: list) -> tuple:
    """Validate `add_tiers` against the target's `scaffold.json` and compute
    the post-upgrade tier set — **without writing anything**. Returns
    `(old_tiers, new_tiers, newly_added)`, where `new_tiers` is the union in
    canonical `_TIER_SKILLS` order and `newly_added` is the delta (empty when
    every requested tier is already installed).

    Compute-only so the caller can copy the delta skills BEFORE committing
    the manifest (`write_installed_tiers`) — a copy failure then leaves the
    manifest untouched rather than claiming tiers whose skills never landed.

    Raises `FileNotFoundError` if there is no `scaffold.json` (the project
    was never scaffolded — no tier baseline to raise), and `ValueError` if
    any requested tier is not a known `_TIER_SKILLS` key."""
    manifest_path = target / "scaffold.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"no scaffold.json at {target} — run scaffold-init first to "
            f"establish a tier baseline before upgrading"
        )
    unknown = [t for t in add_tiers if t not in _TIER_SKILLS]
    if unknown:
        raise ValueError(
            f"unknown tier(s): {', '.join(unknown)} "
            f"(valid: {', '.join(_TIER_SKILLS)})"
        )
    data = json.loads(manifest_path.read_text())
    old = list(data.get("installed_tiers", []))
    union = set(old) | set(add_tiers)
    # Re-order by the canonical tier sequence so diffs stay minimal.
    new = [t for t in _TIER_SKILLS if t in union]
    added = [t for t in new if t not in old]
    return old, new, added


def write_installed_tiers(target: Path, new_tiers: list) -> None:
    """Commit `new_tiers` to `target/scaffold.json`: rewrite `installed_tiers`
    and re-derive `installed_skills` (ADR-0007), preserving all other manifest
    fields. Atomic. Call AFTER the corresponding skills have been copied, so a
    copy failure never leaves the manifest ahead of disk."""
    manifest_path = target / "scaffold.json"
    data = json.loads(manifest_path.read_text())
    data["installed_tiers"] = list(new_tiers)
    data["installed_skills"] = _enumerate_skills(new_tiers)
    atomic_write_text(manifest_path, json.dumps(data, indent=2) + "\n")


# --- scaffold_mode + host_renderer accessors (bugs 018, 023) ---------------
#
# `scaffold_mode` is written once at scaffold time (`_build_manifest`) and,
# until bug 018, never again — so a project converted from plugin-only to
# in-repo by `migrate.py copy-machinery` kept claiming plugin mode forever.
# These are the read/write pair that lets the conversion path correct it,
# deliberately shaped like `read_installed_tiers` / `write_installed_tiers`
# (its nearest sibling: same manifest, same atomic write, same
# commit-after-the-copy-succeeds discipline).
#
# `read_host_renderer` (bug 023) joins them as the third read accessor: same
# manifest, same degrade-to-None contract. It reads `_HOST_RENDERERS`, which
# is defined further down beside the renderers themselves — a module global
# resolved at call time, so the accessor stays here with its siblings rather
# than migrating to the registry.

def read_scaffold_mode(target: Path) -> "str | None":
    """Return `scaffold_mode` from `target/scaffold.json`, or None when there
    is no manifest / it is unreadable / the field is absent or wrong-typed.

    None means "this project makes no mode claim" — a project that was never
    scaffold-init'd has nothing to contradict, so callers must leave it
    alone rather than invent a mode for it."""
    manifest = target / "scaffold.json"
    if not manifest.is_file():
        return None
    try:
        data = json.loads(manifest.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    mode = data.get("scaffold_mode")
    return mode if isinstance(mode, str) else None


def write_scaffold_mode(target: Path, mode: str) -> None:
    """Commit `mode` to `target/scaffold.json`, preserving every other field.
    Atomic.

    Call AFTER the machinery has copied cleanly, for the same reason
    `write_installed_tiers` does: a refused or failed copy must never leave
    the manifest claiming a mode the tree does not actually have."""
    manifest_path = target / "scaffold.json"
    data = json.loads(manifest_path.read_text())
    data["scaffold_mode"] = mode
    atomic_write_text(manifest_path, json.dumps(data, indent=2) + "\n")


def read_host_renderer(target: Path) -> "str | None":
    """Return `host_renderer` from `target/scaffold.json` — the host this
    project's manifest was written for — or None when the manifest cannot
    answer.

    For a scaffolded project that is the renderer that produced its docs,
    which is what bug 023's caller wants. For one adopted via
    `migrate.py adopt-layout` it is the host the corpus was adopted FOR
    (`adoption_manifest` takes it from the invocation), and the docs are
    user-authored, so no renderer produced them — there is nothing better to
    read there, and the field is still the project's own claim rather than a
    passing helper's.

    Same contract as the two accessors above: every unusable shape — no
    manifest, unreadable, field absent or wrong-typed — collapses to None,
    "this project makes no renderer claim", so callers need exactly one
    fallback branch.

    An unrecognised host collapses to None too, rather than riding
    `renderer_for_host`'s fallback to Claude: that fallback answers "give me
    some renderer", while this answers "what was this project rendered with",
    where a wrong guess is bug 023. (Whether the fallback should exist is
    open — `docs/refinement-todo.md`.)
    """
    manifest = target / "scaffold.json"
    if not manifest.is_file():
        return None
    try:
        data = json.loads(manifest.read_text())
    except (json.JSONDecodeError, OSError):
        return None
    host = data.get("host_renderer")
    # `isinstance` first: a wrong-typed field can be unhashable (a list from a
    # hand-edited manifest), and `unhashable in dict` raises rather than
    # returning False.
    return host if isinstance(host, str) and host in _HOST_RENDERERS else None


def _hook_profile(signals: Signals) -> str:
    """CI present → strict; otherwise standard. Inert until dispatch ships."""
    return "strict" if signals.has_ci else "standard"


def _render_brief(template_text: str, signals: Signals, installed: list,
                  offered: list, subs: dict, docs_root: str = "docs") -> str:
    """Build the dynamic blocks for brief.md."""
    detected_lines = []
    if signals.has_llm_agent_files:
        detected_lines.append(
            "- **LLM/agent files** — Tier 2 (`eval-harness`, `e2e-testing`, etc.) is offered."
        )
    if signals.has_ci:
        detected_lines.append(
            "- **CI configuration** — hook profile set to `strict` (dispatch deferred)."
        )
    if signals.has_tests:
        detected_lines.append(
            "- **Test framework** — Tier 1 (`tdd-loop` and friends) auto-installed."
        )
    if signals.is_team:
        people_rel = ("memory/people.md" if docs_root == "."
                      else f"{docs_root}/memory/people.md")
        detected_lines.append(
            f"- **Multiple git contributors** — `{people_rel}` was created."
        )
    if not detected_lines:
        detected_lines.append("- _(none — solo greenfield project)_")

    installed_lines = [f"- **{t}**" for t in installed]
    offered_lines = [f"- **{t}**" for t in offered] if offered else ["- _(none)_"]

    next_hint = (
        "Review the Tier 2 offer in `scaffold.json` and install if relevant."
        if offered else "Add a Tier 2 skill when you start LLM/agent work."
    )

    brief = render(template_text, {
        **subs,
        "DETECTED_BLOCK": "\n".join(detected_lines),
        "INSTALLED_BLOCK": "\n".join(installed_lines),
        "OFFERED_BLOCK": "\n".join(offered_lines),
        "HOOK_PROFILE": _hook_profile(signals),
        "NEXT_STEP_HINT": next_hint,
    })
    # Slice 084-03 (AC6): a track-local (non-default docs_root) project runs
    # jig's git side-effects against the ENCLOSING repo. Surface that rough edge
    # so the adopter is not surprised — pinned phrase "whole-repo dirty check".
    # Default layout emits NO caveat → brief.md byte-identical (AC1).
    if docs_root != "docs":
        brief = brief.rstrip("\n") + (
            "\n\n## Track-local layout\n\n"
            f"This project uses a custom docs root (`docs_root: \"{docs_root}\"`), "
            "so its specs/decisions/memory live directly under the project dir. "
            "jig runs in **local mode** here: spec/ADR reservation commits to the "
            "**enclosing git repo**, and its **whole-repo dirty check** can refuse "
            "if anything elsewhere in that repo is uncommitted. Push-mode "
            "reservation in a subtree is unsupported (spec 084 non-goal).\n"
        )
    return brief


def _copy_skills_and_agents(
    plugin: Path, target: Path, installed_tiers: "list | None" = None,
) -> None:
    """Copy `plugin/skills/<name>/` → `target/.claude/skills/jig-<name>/` and
    `plugin/agents/*.md` → `target/.claude/agents/jig-<name>.md`. Also copies
    `_`-prefixed private shared modules (e.g. `_common/`) into
    `target/.claude/skills/<name>/` (no `jig-` prefix) so helpers'
    `from _common.parsing import ...` resolves at scaffold-mode runtime —
    helpers do `sys.path.insert(0, parent.parent)` which lands on
    `.claude/skills/`, making `_common/` a sibling.

    Slice 016-01 (scaffold-mode); shared-module copy added 2026-05-20.

    Slice 038-02 (tier gating, ADR-0012): `installed_tiers` filters which
    user-facing skills are copied so the on-disk set matches the
    `scaffold.json` manifest (whose `installed_skills` is derived from the
    same tiers per ADR-0007). A skill is copied only when its tier (per
    `_TIER_SKILLS`) is in `installed_tiers`. When `installed_tiers is None`
    every tier is copied — the standing "tiers unknown → copy-all" contract
    for callers that cannot resolve a tier set (e.g. `migrate.py
    copy-machinery` against a project with no `scaffold.json`; slice 038-04
    sources tiers from the manifest when one exists). A skill dir with no
    `_TIER_SKILLS` entry has no tier to gate on; under gating it is skipped
    with a diagnostic (silently shipping it would reopen the manifest↔disk
    gap), but it is still copied under the copy-all default.

    Infrastructure is never gated: `_`-prefixed private shared modules and
    `agents/*.md` are always copied (they are runtime plumbing, not
    tier-scoped skills).

    Skips (regardless of tier):
      - skill dirs that don't have a `SKILL.md` (not user-facing);
      - `test_*.py` files anywhere under a skill dir (helper-only files
        bloat the user's tree and aren't load-bearing at runtime);
      - `__pycache__` directories.

    For each copied SKILL.md, rewrites every
    `${CLAUDE_PLUGIN_ROOT}/skills/<name>/` literal in the body to
    `${CLAUDE_PROJECT_DIR}/.claude/skills/jig-<name>/`. The frontmatter is
    left untouched (AC #5). Helper .py files (non-test) are copied
    verbatim — their `plugin_root()` fallback handles self-location at
    runtime (AC #6).

    Agent .md files are copied byte-identically with a `jig-` filename
    prefix (audit confirmed agents have zero plugin-root references)."""
    skills_src = plugin / "skills"
    agents_src = plugin / "agents"
    skills_dst = target / ".claude" / "skills"
    agents_dst = target / ".claude" / "agents"

    # Gate set; None means "copy all tiers". Skill→tier map is the shared
    # module-level `_SKILL_TO_TIER` (single source of truth, no inline rebuild).
    gate = set(installed_tiers) if installed_tiers is not None else None

    if skills_src.is_dir():
        skills_dst.mkdir(parents=True, exist_ok=True)
        for skill_dir in sorted(skills_src.iterdir()):
            if not skill_dir.is_dir():
                continue
            if skill_dir.name.startswith("_"):
                # Private shared module — copy unprefixed so the
                # helpers' `from _<name>.x import ...` resolves.
                # Never tier-gated (infrastructure, not a skill).
                _copy_skill_dir(skill_dir, skills_dst / skill_dir.name)
                continue
            if not (skill_dir / "SKILL.md").is_file():
                continue
            if gate is not None:
                tier = _SKILL_TO_TIER.get(skill_dir.name)
                if tier is None:
                    # No tier to gate on — skip rather than silently ship.
                    print(
                        f"jig scaffold: skipping skill '{skill_dir.name}' "
                        f"— not in _TIER_SKILLS, cannot tier-gate",
                        file=sys.stderr,
                    )
                    continue
                if tier not in gate:
                    continue
            dst_dir = skills_dst / f"jig-{skill_dir.name}"
            _copy_skill_dir(skill_dir, dst_dir)

    if agents_src.is_dir():
        agents_dst.mkdir(parents=True, exist_ok=True)
        for agent in sorted(agents_src.glob("*.md")):
            dst = agents_dst / f"jig-{agent.name}"
            dst.write_bytes(agent.read_bytes())


# Pattern: ${CLAUDE_PLUGIN_ROOT}/skills/<name>/ — captures <name>.
# Bash `${...}` syntax in SKILL.md bash recipes is the only place this
# token appears (verified by the spec 016 audit; 24 occurrences across 7
# SKILL.md files at the time of writing). The substitution rewrites every
# such occurrence to the project-scoped equivalent.
_PLUGIN_SKILL_PATH_RE = re.compile(
    r"\$\{CLAUDE_PLUGIN_ROOT\}/skills/([A-Za-z0-9_-]+)/"
)

# Slice 099-01 (ADR-0041 OQ3) — the Codex PROJECT-LOCAL skill path, for
# normalizing back to the plugin root. Needed because the packaged Codex
# templates ship in this shape, so plugin-mode rendering starts from it
# rather than from the canonical `${CLAUDE_PLUGIN_ROOT}` form. The `jig-`
# prefix is stripped: the copied tree namespaces skill dirs, the plugin
# root does not.
_PROJECT_LOCAL_SKILL_RE = re.compile(
    r"\$\{CODEX_PROJECT_DIR:-\$PWD\}/\.codex/skills/jig-([A-Za-z0-9_-]+)/"
)


_SKILL_DIR_EXCLUDES: frozenset[str] = frozenset({"__pycache__", "fixtures"})

# Per-skill allow-list of `test_*.py` files to RETAIN despite the general
# "test files are not shipped to scaffolded projects" rule. Keyed by the
# source skill directory name (the directory under `skills/`, NOT the
# `jig-`-prefixed scaffolded destination name).
#
# Why retain anything? Spec 043-04 wires `quality.py`'s YAML snapshot
# into the implementation-review prompt; `test_quality.py` is the test
# surface for that helper. Scaffolded adopters need it reachable so a
# fresh-scaffold project can exercise the snapshot wiring end-to-end
# without having to re-clone the source repo. The allow-list is
# deliberately narrow — only `test_quality.py` is retained; the rest of
# the test suite (e.g. `test_tdd.py`) stays excluded.
_RETAINED_TEST_FILES: dict[str, frozenset[str]] = {
    "tdd-loop": frozenset({"test_quality.py"}),
}


def _rewrite_skill_md_paths(body: str) -> str:
    """Replace every `${CLAUDE_PLUGIN_ROOT}/skills/<name>/` with
    `${CLAUDE_PROJECT_DIR}/.claude/skills/jig-<name>/`.

    For a SKILL.md the caller must carve the frontmatter off first (AC #5) —
    the substitution must not touch it. Callers passing text that has no
    frontmatter to protect (rendered docs at `scaffold()`; `.md.template`
    bodies at `_copy_claude_templates`) pass the whole text, which is why this
    is a precondition on SKILL.md callers rather than on the function.

    String substitution, not AST: SKILL.md is markdown + bash, no parsing
    needed. The Known-constraint #1 fallback (substitute absolute paths if
    `${CLAUDE_PROJECT_DIR}` is unreachable from skill bash) is a one-line
    change inside this function — left for a future slice to flip if the
    env-var path turns out to be unreachable in practice."""
    return _PLUGIN_SKILL_PATH_RE.sub(
        r"${CLAUDE_PROJECT_DIR}/.claude/skills/jig-\1/",
        body,
    )


def _copy_claude_templates(plugin: Path, target: Path) -> None:
    """Copy `plugin/templates/` → `target/.claude/templates/` (slice 095-01).

    The Claude mirror of `_copy_codex_templates`. Record helpers resolve their
    template as `CLAUDE_PLUGIN_ROOT`, else `Path(__file__).parents[2] /
    "templates"` (`decisions.py`, `adr.py` — same `_plugin_root`). For a helper
    copied to `.claude/skills/jig-<name>/<helper>.py` that fallback lands on
    `<project>/.claude`, so without this copy scaffold mode — the one install
    mode with no plugin root to fall back on — cannot seed the
    lightweight-decisions home or open an ADR. Copying the tree makes the
    existing fallback resolve, with no change to any helper's template
    *resolution* (ADR-0038; the option the maintainer picked over embedding
    templates in each helper).

    `.md.template` bodies get the same `${CLAUDE_PLUGIN_ROOT}/skills/<name>/`
    rewrite SKILL.md bodies and rendered docs already get in scaffold mode — a
    record seeded from a copied template must not teach a command naming a
    variable that is unset in the project carrying it. Everything else is
    byte-copied. Both splits mirror `_copy_codex_templates`.

    Idempotent (overwrite in place), so a `migrate copy-machinery` refresh
    leaves the tree byte-identical."""
    templates_src = plugin / "templates"
    templates_dst = target / ".claude" / "templates"
    if not templates_src.is_dir():
        return
    for entry in sorted(templates_src.rglob("*")):
        if entry.is_dir():
            continue
        rel = entry.relative_to(templates_src)
        dst = templates_dst / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if entry.name.endswith(".md.template"):
            # Explicit utf-8 both ways: `atomic_write_text` writes utf-8, and
            # the templates carry non-ASCII (em-dashes). Reading at the
            # locale's default encoding would mojibake — or raise — under
            # LANG=C, and the corruption would then propagate into every record
            # seeded from the copy. (`_copy_codex_templates` reads at default
            # encoding; `decisions.py` is the one that gets this right.)
            atomic_write_text(
                dst, _rewrite_skill_md_paths(entry.read_text(encoding="utf-8")),
            )
        else:
            dst.write_bytes(entry.read_bytes())


def _split_frontmatter(text: str) -> tuple[str, str]:
    """Split a SKILL.md into (frontmatter_with_fences, body). If the file
    has no YAML frontmatter, returns ('', text)."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].rstrip("\n") != "---":
        return ("", text)
    for i in range(1, len(lines)):
        if lines[i].rstrip("\n") == "---":
            fm = "".join(lines[: i + 1])
            body = "".join(lines[i + 1:])
            return (fm, body)
    # No closing fence found — treat as no frontmatter to stay defensive
    # (the source SKILL.md files all have well-formed fences; this branch
    # is a guard against authoring mistakes, not normal operation).
    return ("", text)


class HostRenderer(ABC):
    """Small host-adapter surface for scaffold/runtime materialization."""

    name = "host"

    def __init__(self, plugin: Path, target: Path, *, force: bool = False):
        self.plugin = plugin
        self.target = target
        self.force = force

    @abstractmethod
    def translate_hook_protocol(self, logical_result: dict) -> dict:
        raise NotImplementedError

    @abstractmethod
    def bind_paths(self) -> dict[str, str]:
        raise NotImplementedError

    @abstractmethod
    def phase_mode_substitutions(self) -> dict[str, str]:
        raise NotImplementedError

    @staticmethod
    def agent_frontmatter_value(frontmatter: str, key: str, default: str) -> str:
        """Return the value of a simple one-line `key: value` frontmatter
        field, or `default` when absent. A generic frontmatter accessor (not
        Codex-specific), used by any host renderer that needs to read a
        single-line field out of a SKILL.md/agent frontmatter block — e.g.
        Codex's agent-TOML rendering and Copilot's skill-name extraction.
        113-02 review fix: previously lived only on `CodexScaffoldRenderer`,
        which meant a sibling renderer had to reach across the hierarchy to
        use it; hoisted here so every subclass gets it via ordinary
        inheritance."""
        for line in frontmatter.splitlines():
            match = re.match(rf"^{re.escape(key)}:\s*(.*)$", line)
            if match:
                return match.group(1).strip().strip("\"'") or default
        return default


class ClaudeScaffoldRenderer(HostRenderer):
    """Claude Code scaffold renderer metadata and path rewrites."""

    name = "claude"
    SKILL_PATH_RE = _PLUGIN_SKILL_PATH_RE
    SKILL_PATH_REPLACEMENT = (
        r"${CLAUDE_PROJECT_DIR}/.claude/skills/jig-\1/"
    )
    PLUGIN_HOOK_SCRIPT_PREFIX = "${CLAUDE_PLUGIN_ROOT}/hooks/scripts/"
    PROJECT_HOOK_SCRIPT_PREFIX = "${CLAUDE_PROJECT_DIR}/.claude/hooks/scripts/"
    # The plugin-root variable this host's rendered docs cite. Codex overrides
    # it with `${PLUGIN_ROOT}` (see the symmetry table below). Declared here so
    # every renderer answers the question, and so readers outside scaffold.py
    # can ask a host what its plugin-root spelling is rather than hard-coding
    # one — bug 018 shipped a Claude-only literal in migrate.py and the Codex
    # half of the advisory silently did nothing.
    PLUGIN_ROOT_PREFIX = "${CLAUDE_PLUGIN_ROOT}"
    PLUGIN_ROOT_VAR = "CLAUDE_PLUGIN_ROOT"

    @classmethod
    def rewrite_skill_md_paths(cls, body: str) -> str:
        return cls.SKILL_PATH_RE.sub(cls.SKILL_PATH_REPLACEMENT, body)

    @classmethod
    def rewrite_hook_command(cls, command: str) -> str:
        return command.replace(
            cls.PLUGIN_HOOK_SCRIPT_PREFIX,
            cls.PROJECT_HOOK_SCRIPT_PREFIX,
        )

    def translate_hook_protocol(self, logical_result: dict) -> dict:
        translated: dict = {}
        if "continue" in logical_result:
            translated["continue"] = logical_result["continue"]
        if "additional_context" in logical_result:
            translated["additionalContext"] = logical_result["additional_context"]
        if "block_reason" in logical_result:
            translated["exit_code"] = 2
            translated["stderr"] = logical_result["block_reason"]
        return translated

    def bind_paths(self) -> dict[str, str]:
        return {
            "project_root_env": "CLAUDE_PROJECT_DIR",
            "runtime_root": "${CLAUDE_PROJECT_DIR}/.claude",
            "plugin_root_env": "CLAUDE_PLUGIN_ROOT",
        }

    def phase_mode_substitutions(self) -> dict[str, str]:
        return {
            "HOST_PHASE_MODE_TERM": "Claude Code plan mode",
            "HOST_PHASE_MODE_PRIMER": (
                "Use Claude Code plan mode for framing and normal edit mode for "
                "implementation; jig specs, slices, and review artifacts remain "
                "the source of truth."
            ),
            "HOST_PHASE_MODE_WORKFLOW": (
                "Use Claude Code plan mode to shape the slice, confirm unknowns, "
                "and decide the next action. Once the slice is "
                "`IN_PROGRESS`, switch back to normal edit mode for file changes, "
                "tests, and review follow-up. Do not create a parallel Claude plan "
                "artifact as lifecycle state; update the jig slice, `plan.md`, "
                "`tasks.md`, or review evidence instead."
            ),
        }


class CodexScaffoldRenderer(ClaudeScaffoldRenderer):
    """Codex scaffold/plugin renderer metadata and TOML agent materializer."""

    name = "codex"
    SKILL_PATH_REPLACEMENT = (
        r"${CODEX_PROJECT_DIR:-$PWD}/.codex/skills/jig-\1/"
    )
    PROJECT_HOOK_SCRIPT_PREFIX = "${CODEX_PROJECT_DIR:-$PWD}/.codex/hooks/scripts/"

    # Slice 099-01 (ADR-0041 OQ3) — plugin-mode counterparts of the three
    # PROJECT-LOCAL runtime targets (`SKILL_PATH_REPLACEMENT` just above;
    # `PROJECT_TEMPLATES_ROOT` / `PROJECT_ROOT_PREFIX` just below).
    #
    # Those targets all name `.codex/skills/`,
    # `.codex/templates/`, `.codex/` — directories that exist only because
    # in-repo mode copied the machinery there. Plugin mode copies nothing, so
    # rendering docs against them cites a tree the scaffold never created.
    #
    # The fix is the exact analogue of what Claude plugin mode already does:
    # leave the path pointing at the INSTALLED plugin rather than at the
    # project. `${PLUGIN_ROOT}` is Codex's own plugin-root variable, not an
    # invention for this slice — jig already depends on Codex expanding it for
    # every hook command in the packaged `hooks/hooks.json`, and
    # `scripts/build_codex_plugin.py` renders the plugin's own SKILL.md bodies
    # against it. That makes the two hosts symmetric:
    #
    #     in-repo   Claude  .claude/skills/jig-<name>/
    #               Codex   .codex/skills/jig-<name>/
    #     plugin    Claude  ${CLAUDE_PLUGIN_ROOT}/skills/<name>/
    #               Codex   ${PLUGIN_ROOT}/skills/<name>/
    #
    # Note the skill-name shape differs by mode, and deliberately: the copied
    # tree namespaces directories as `jig-<name>` to avoid colliding with the
    # project's own skills, while the packaged plugin owns its whole root and
    # keeps the bare `<name>`. Both mirror what each mode actually puts on disk.
    PLUGIN_SKILL_PATH_REPLACEMENT = r"${PLUGIN_ROOT}/skills/\1/"
    PLUGIN_TEMPLATES_ROOT = "${PLUGIN_ROOT}/templates/"
    PLUGIN_ROOT_PREFIX = "${PLUGIN_ROOT}"
    PLUGIN_ROOT_VAR = "PLUGIN_ROOT"
    PLUGIN_SCAFFOLD_SKILL_DIR = "scaffold-init"

    PROJECT_TEMPLATES_ROOT = "${CODEX_PROJECT_DIR:-$PWD}/.codex/templates/"
    PROJECT_ROOT_PREFIX = "${CODEX_PROJECT_DIR:-$PWD}/.codex"
    PROJECT_ROOT_VAR = "CODEX_PROJECT_DIR"
    PROJECT_SCAFFOLD_SKILL_DIR = "jig-scaffold-init"
    CODEX_AGENT_MANAGED_MARKER = "# Generated by jig. managed_by_jig: true\n"
    CODEX_AGENT_SANDBOX_BY_ROLE = {
        "architect": "read-only",
        "implementer": "workspace-write",
        "reviewer": "read-only",
    }
    CODEX_AGENT_NOTE = (
        "Codex adapter note: this custom agent is rendered from jig's "
        "canonical Markdown role prompt. The TOML sandbox_mode is the "
        "closest Codex-native posture for the role; treat any remaining "
        "Claude-specific capability language as operating intent.\n\n"
        "Semantic-index exploration: for broad architecture, lifecycle, "
        "change, or review questions, use the configured public "
        "semantic-index provider first when available, then fall back to "
        "targeted search/read.\n\n"
    )

    def phase_mode_substitutions(self) -> dict[str, str]:
        return {
            "HOST_PHASE_MODE_TERM": "Codex Plan mode",
            "HOST_PHASE_MODE_PRIMER": (
                "Use Codex Plan mode for framing and Default mode for "
                "implementation; jig specs, slices, and review artifacts remain "
                "the source of truth."
            ),
            "HOST_PHASE_MODE_WORKFLOW": (
                "Use Codex Plan mode to shape the slice, confirm unknowns, and "
                "decide the next action. Once the slice is `IN_PROGRESS`, switch "
                "to Default mode for workspace edits, tests, and review follow-up. "
                "Do not treat Codex mode state as a lifecycle gate; update the jig "
                "slice, `plan.md`, `tasks.md`, or review evidence instead."
            ),
        }

    @classmethod
    def rewrite_skill_md_paths(cls, body: str) -> str:
        """In-repo rendering: point at the machinery copied under `.codex/`.

        Unchanged by slice 099-01 — still the transform applied to SKILL.md
        bodies during the machinery copy, and to docs under `--in-repo`."""
        return cls._rewrite_host_paths(body, plugin_mode=False)

    @classmethod
    def rewrite_doc_paths_plugin_mode(cls, body: str) -> str:
        """Plugin-mode doc rendering (slice 099-01 / ADR-0041 OQ3).

        Identical host-vocabulary translation (`Claude` → `Codex`, `CLAUDE.md`
        → `AGENTS.md`, …); only the runtime-root targets differ, naming the
        installed plugin instead of a project-local `.codex/` tree that plugin
        mode never creates."""
        return cls._rewrite_host_paths(body, plugin_mode=True)

    @classmethod
    def _rewrite_host_paths(cls, body: str, *, plugin_mode: bool) -> str:
        """Shared Claude → Codex translation, parameterized on where the jig
        runtime lives. One body means the host-vocabulary rules cannot drift
        between the modes — only the root targets are mode-specific."""
        if plugin_mode:
            skill_repl = cls.PLUGIN_SKILL_PATH_REPLACEMENT
            templates_root = cls.PLUGIN_TEMPLATES_ROOT
            root_prefix = cls.PLUGIN_ROOT_PREFIX
            root_var = cls.PLUGIN_ROOT_VAR
            scaffold_skill_dir = cls.PLUGIN_SCAFFOLD_SKILL_DIR
        else:
            skill_repl = cls.SKILL_PATH_REPLACEMENT
            templates_root = cls.PROJECT_TEMPLATES_ROOT
            root_prefix = cls.PROJECT_ROOT_PREFIX
            root_var = cls.PROJECT_ROOT_VAR
            scaffold_skill_dir = cls.PROJECT_SCAFFOLD_SKILL_DIR

        if plugin_mode:
            # The input may ALREADY be Codex project-local, and usually is: the
            # packaged templates ship Codex-native (see
            # `build_codex_plugin.py` for why — runtime readers copy them
            # verbatim). `SKILL_PATH_RE` only matches `${CLAUDE_PLUGIN_ROOT}/`,
            # so on a packaged template it matches nothing and the project-local
            # shape survives — which is how plugin mode ended up emitting docs
            # citing a `.codex/skills/` tree it never creates.
            #
            # Normalize that shape to the plugin root first. Only in plugin
            # mode: in-repo WANTS the project-local paths, and re-pointing them
            # at the plugin would break the self-contained install.
            out = _PROJECT_LOCAL_SKILL_RE.sub(
                cls.PLUGIN_SKILL_PATH_REPLACEMENT, body)
            out = out.replace(cls.PROJECT_TEMPLATES_ROOT,
                              cls.PLUGIN_TEMPLATES_ROOT)
            out = out.replace(cls.PROJECT_ROOT_PREFIX, cls.PLUGIN_ROOT_PREFIX)
            body = out

        out = cls.SKILL_PATH_RE.sub(skill_repl, body)
        out = out.replace("${CLAUDE_PLUGIN_ROOT}/templates/", templates_root)
        out = out.replace("${CLAUDE_PLUGIN_ROOT}", root_prefix)
        out = out.replace("${CLAUDE_PROJECT_DIR}", "${CODEX_PROJECT_DIR:-$PWD}")
        # Bare (unbraced) prose mentions, after the `${…}` forms above.
        out = out.replace("CLAUDE_PLUGIN_ROOT", root_var)
        out = out.replace("CLAUDE_PROJECT_DIR", "CODEX_PROJECT_DIR")
        out = out.replace(".claude/", ".codex/")
        out = out.replace("CLAUDE.md", "AGENTS.md")
        out = out.replace("Claude Code", "Codex")
        out = out.replace("Claude", "Codex")
        out = cls.finalize_codex_migrate_skill(out)
        out = cls.rewrite_skill_override_guidance(out)
        scaffold_invocation = (
            f'python3 "{root_prefix}/skills/{scaffold_skill_dir}/scaffold.py" \\\n'
        )
        if scaffold_invocation in out and "--host codex" not in out:
            out = out.replace(
                scaffold_invocation,
                scaffold_invocation + "     --host codex \\\n",
            )
        return out

    @staticmethod
    def rewrite_skill_override_guidance(body: str) -> str:
        """Keep richer-skill deferral prose aligned with Codex locations.

        Canonical jig skills remain Claude-compatible at source. Codex
        renderers rewrite that prose to the documented skill locations:
        user skills under `$HOME/.agents/skills`, repo skills under
        `.agents/skills`, and installable distribution through plugins.
        """
        out = re.sub(
            r"`~/\.codex/skills/([A-Za-z0-9_-]+)/`",
            r"`$HOME/.agents/skills/\1/`",
            body,
        )
        out = out.replace(
            "Common location:\n  `$HOME/.agents/skills/",
            "Codex user location:\n  `$HOME/.agents/skills/",
        )
        out = re.sub(
            r"Common location:\s+(`\$HOME/\.agents/skills/[A-Za-z0-9_-]+/`)",
            r"Codex user location: \1",
            out,
        )
        out = out.replace(
            "the\n"
            "> Codex skill router prefers",
            "Codex\n"
            "> can prefer",
        )
        out = out.replace(
            "the Codex skill router prefers",
            "Codex can prefer",
        )
        out = out.replace(
            "The Codex skill router should route to the\n"
            "  more specific skill automatically; if you want to be sure, explicitly\n"
            "  invoke it.",
            "Codex can select the\n"
            "  more specific skill by description; if you want to be sure, explicitly\n"
            "  invoke that skill.",
        )
        out = out.replace(
            "The Codex skill router should route\n"
            "  to the more specific skill automatically; if you want to be sure,\n"
            "  explicitly invoke it.",
            "Codex can select\n"
            "  the more specific skill by description; if you want to be sure,\n"
            "  explicitly invoke that skill.",
        )
        out = out.replace(
            "Jig's\n"
            "  description tells the Codex router",
            "Jig's\n"
            "  description tells Codex",
        )
        out = out.replace(
            "Jig's description tells the Codex router",
            "Jig's description tells Codex",
        )
        out = out.replace(
            "If the router consistently picks jig's\n"
            "  baseline over such a skill",
            "If Codex consistently picks jig's\n"
            "  baseline over such a skill",
        )
        out = out.replace(
            "**This router-based deferral applies to _interactive_ use only.**",
            "**This richer-skill deferral applies to _interactive_ use only.**",
        )
        out = out.replace(
            "**This router-based deferral applies to _interactive_ use\n"
            "  only.**",
            "**This richer-skill deferral applies to _interactive_ use\n"
            "  only.**",
        )
        out = re.sub(
            r"there\s+"
            r"`review\.py` does explicit file-read dispatch \(detects\n"
            r"  `\$HOME/\.agents/skills/([A-Za-z0-9_-]+)/` and points the "
            r"reviewer at it\)\.",
            "there\n"
            "  `review.py` uses a host-specific file-read fallback outside "
            "this Codex-rendered skill-selection path. Codex-rendered "
            "guidance keeps "
            "richer-skill deferral to interactive skill selection or "
            "explicit invocation.",
            out,
        )
        out = out.replace(
            "so it cannot use the router at all",
            "so it cannot use interactive skill selection",
        )
        out = re.sub(
            r"scope and the router will prefer\s+it\.",
            "scope and Codex can prefer it.",
            out,
        )
        return out

    @staticmethod
    def replace_rendered_section(body: str, start: str, end: str,
                                 replacement: str) -> str:
        start_idx = body.find(start)
        if start_idx == -1:
            return body
        end_idx = body.find(end, start_idx)
        if end_idx == -1:
            return body
        return body[:start_idx] + replacement + body[end_idx:]

    @staticmethod
    def finalize_codex_migrate_skill(body: str) -> str:
        """Keep the rendered migrate skill honest for Codex paths."""
        if "copy-machinery" not in body:
            return body
        out = body
        if "name: migrate" in out and "Codex adapter note" not in out:
            out = out.replace(
                "user-invocable: true\n---\n",
                "user-invocable: true\n---\n\n"
                "> Codex adapter note: `rename-decisions` and "
                "`copy-machinery` are host-aware. Use `--host codex` when "
                "running them from Codex-facing docs or source checkouts; "
                "helpers copied under `.codex/skills/` infer Codex by "
                "default.\n",
                1,
            )
        out = CodexScaffoldRenderer.replace_rendered_section(
            out,
            "`migrate.py` exposes six subcommands:",
            "## How to use",
            "`migrate.py` exposes six subcommands:\n\n"
            "- `report` — strictly read-only inventory + plan.\n"
            "- `adopt-layout` — validates an existing custom-root corpus "
            "and writes only its `scaffold.json` sentinel/config; supports "
            "`--dry-run`.\n"
            "- `rename-decisions` — applies ADR-0004's rename. Idempotent; "
            "refuses on conflict; has a `--dry-run` mode; use "
            "`--host codex` when running from Codex-facing source or plugin "
            "paths.\n"
            "- `split-slices` — extracts embedded slice sections into "
            "sibling slice files.\n"
            "- `seed-decisions` — seeds "
            "`docs/decisions/lightweight-decisions.md` from jig's template. "
            "Idempotent; supports `--dry-run` and `--docs-root`; never "
            "overwrites an existing file.\n"
            "- `copy-machinery` — copies jig runtime machinery into the "
            "target's Codex scaffold runtime under `.codex/`; use "
            "`--host codex` from source or plugin paths.\n\n",
        )
        out = CodexScaffoldRenderer.replace_rendered_section(
            out,
            "Host selection:",
            "How to run it:",
            "Host selection:\n\n"
            "- Use `--host codex` when invoking from Codex-facing source "
            "or plugin docs.\n"
            "- `--host auto` infers Codex only when this helper itself runs "
            "under `.codex/skills/`; from source or plugin paths, pass "
            "`--host codex` explicitly.\n\n",
        )
        out = CodexScaffoldRenderer.replace_rendered_section(
            out,
            "What it does:",
            "### Refusal: unmanaged hooks",
            "What it does:\n\n"
            "1. Copies Codex skills into `.codex/skills/jig-<name>/`, "
            "rewriting helper paths in SKILL.md bodies to that runtime.\n"
            "2. Copies non-discoverable helper aliases under "
            "`.codex/skills/<name>/` so peer helper imports continue to "
            "resolve without duplicate discoverable skills.\n"
            "3. Copies Codex agents into `.codex/agents/jig-*.toml`.\n"
            "4. Copies hook scripts into `.codex/hooks/scripts/`, pinning "
            "each script's mode to `0o755`.\n"
            "5. Copies jig's `templates/` tree into `.codex/templates/`, "
            "rewriting `*.md.template` bodies to that runtime. This is what "
            "lets the copied helpers seed from a template with no plugin "
            "root — `decisions.py` (lightweight-decisions), `adr.py new`, "
            "`migrate.py seed-decisions`, `workflow.py`'s slice-template "
            "render, and `memory.py`'s people.md bootstrap all resolve "
            "`parents[2]/templates/`.\n"
            "6. Generates or merges Codex hook registration in "
            "`.codex/hooks.json` using Codex's native top-level `hooks` "
            "schema.\n\n"
            "Subsequent runs are idempotent: re-running `copy-machinery` "
            "overwrites copied runtime files in place and regenerates "
            "jig-managed `.codex/hooks.json` as a whole.\n\n",
        )
        out = re.sub(
            r"If the host hook configuration already exists.*?"
            r"`scaffold-init` enforces\.",
            "If `.codex/hooks.json` already exists and does not look like "
            "a jig-generated file, `copy-machinery` exits non-zero (exit "
            "code 3) and emits the `UnmanagedHooksError` refuse-message to "
            "stderr — no filesystem writes occur. This matches the same "
            "safety stance `scaffold-init` enforces.",
            out,
            flags=re.DOTALL,
        )
        out = re.sub(
            r"With `--force`, `--host claude`.*?has been backed up\.",
            "With `--force`, Codex replaces an unmanaged `.codex/hooks.json` "
            "with jig's generated hook registration. Use this only when you "
            "are sure the existing hook config should be replaced or has "
            "been backed up.",
            out,
            flags=re.DOTALL,
        )
        out = out.replace(
            "**`migrate.py` is read-only EXCEPT for `rename-decisions`.",
            "**`migrate.py report` is read-only; migration operations are "
            "bounded mutators.",
        )
        out = CodexScaffoldRenderer.replace_rendered_section(
            out,
            "- **`rename-decisions` is bounded by `<project-dir>`.",
            "- **Always `--dry-run` first.",
            "- **`rename-decisions` is bounded by `<project-dir>`.** It "
            "never reads or writes outside the directory passed on the CLI. "
            "With `--host codex`, it scans shared `docs/` plus `AGENTS.md` "
            "and `.codex/`. Well-known skip paths (`.git`, `node_modules`, "
            "`.venv`, `__pycache__`, `dist`, `build`, etc.) are excluded "
            "from cross-reference scanning.\n",
        )
        out = out.replace(
            "rename-decisions <project-dir> --dry-run",
            "rename-decisions <project-dir> --host codex --dry-run",
        )
        out = out.replace(
            "copy-machinery <project-dir> --force",
            "copy-machinery <project-dir> --host codex --force",
        )
        out = out.replace(
            "rename-decisions <project-dir>\n",
            "rename-decisions <project-dir> --host codex\n",
        )
        out = out.replace(
            "copy-machinery <project-dir>\n",
            "copy-machinery <project-dir> --host codex\n",
        )
        out = out.replace(
            "copy-machinery <project-dir>`",
            "copy-machinery <project-dir> --host codex`",
        )
        return out

    @staticmethod
    def restore_claude_only_migrate_copy_machinery(body: str) -> str:
        """Backward-compatible alias for older callers."""
        return CodexScaffoldRenderer.finalize_codex_migrate_skill(body)

    @staticmethod
    def codex_agent_file_name(name: str) -> str:
        stem = Path(name).stem.removeprefix("jig-")
        return f"jig-{stem}.toml"

    @classmethod
    def render_codex_agent(cls, agent: Path) -> str:
        return cls.render_codex_agent_toml(agent)

    @classmethod
    def render_codex_agent_toml(cls, agent: Path) -> str:
        source = agent.read_text()
        frontmatter, body = _split_frontmatter(source)
        role = agent.stem.removeprefix("jig-")
        name = f"jig-{role}"
        description = cls.agent_frontmatter_value(frontmatter, "description", role)
        sandbox_mode = cls.codex_agent_sandbox_mode(role)
        instructions = cls.CODEX_AGENT_NOTE + cls.rewrite_agent_body(body)
        if not instructions.endswith("\n"):
            instructions += "\n"
        return (
            cls.CODEX_AGENT_MANAGED_MARKER
            + f"name = {cls.toml_string(name)}\n"
            + f"description = {cls.toml_string(description)}\n"
            + f"sandbox_mode = {cls.toml_string(sandbox_mode)}\n"
            + "developer_instructions = "
            + f"{cls.toml_multiline_literal(instructions)}\n"
        )

    @classmethod
    def codex_agent_sandbox_mode(cls, role: str) -> str:
        try:
            return cls.CODEX_AGENT_SANDBOX_BY_ROLE[role]
        except KeyError as exc:
            raise CodexAgentRoleError(
                f"No Codex sandbox mapping configured for agent role: {role}"
            ) from exc

    @staticmethod
    def toml_string(value: str) -> str:
        return json.dumps(value)

    @staticmethod
    def toml_multiline_literal(value: str) -> str:
        if "'''" not in value:
            return "'''" + value + "'''"
        return json.dumps(value)

    @staticmethod
    def rewrite_agent_body(body: str) -> str:
        out = body.replace(".claude", ".codex")
        out = out.replace("CLAUDE.md", "AGENTS.md")
        out = out.replace("Claude Code", "Codex")
        out = out.replace("Claude", "Codex")
        return out

    @classmethod
    def rewrite_hook_command(cls, command: str) -> str:
        return command.replace(
            cls.PLUGIN_HOOK_SCRIPT_PREFIX,
            cls.PROJECT_HOOK_SCRIPT_PREFIX,
        )

    @classmethod
    def rewrite_hook_script_body(cls, body: str) -> str:
        out = body.replace("CLAUDE_PROJECT_DIR", "CODEX_PROJECT_DIR")
        out = out.replace("CLAUDE_PLUGIN_ROOT", "CODEX_HOME")
        out = out.replace(".claude", ".codex")
        out = out.replace("Claude", "Codex")
        out = out.replace("semantic-index-claude-hook.json",
                          "semantic-index-codex-hook.json")
        out = out.replace("host='claude'", "host='codex'")
        return out

    def bind_paths(self) -> dict[str, str]:
        return {
            "project_root_env": "CODEX_PROJECT_DIR",
            "runtime_root": "${CODEX_PROJECT_DIR:-$PWD}/.codex",
            "plugin_root_env": "PLUGIN_ROOT",
        }


class CopilotScaffoldRenderer(ClaudeScaffoldRenderer):
    """GitHub Copilot CLI scaffold/plugin renderer metadata (spec 113-02,
    hook translation added 113-04).

    Copilot's SKILL.md format is the SAME Agent-Skills shape Claude Code uses
    (spike 113-01 AC2) — unlike Codex, which needs broad Claude-vocabulary and
    path rewrites, Copilot needs none of that for skill bodies' PROSE. This
    renderer inherits `ClaudeScaffoldRenderer` wholesale except for the things
    that genuinely diverge:

      - The loader-compat invariant (113-02): Copilot's skill loader fails to
        load a skill whose `name:` contains `:` or whose `description:`
        exceeds 1024 characters (ADR-0061 / spike 113-01 AC2).
      - `translate_hook_protocol` (113-04, OVERRIDDEN): Copilot's hook
        `HookOutput` schema (`copilot-sdk/types.d.ts`) is Claude-adjacent but
        not identical — see the method's own docstring. HONESTY NOTE
        (compliance review fix): this is the designed RESPONSE-schema
        contract, not something currently wired into a runtime call path —
        `translate_hook_protocol` has zero call sites repo-wide (Claude's
        and Codex's own versions are equally unwired), and
        `copilot_hook_adapter.py` forwards each advisory hook's child
        stdout verbatim rather than post-processing it through this
        method. Wiring its RUNTIME application into the adapter is 113-05
        scope (needed once enforcing hooks require the `permissionDecision`
        deny path this method already computes).
      - The event-name map (`CLAUDE_TO_COPILOT_EVENTS` /
        `copilot_event_name`, 113-04, NEW): Claude's PascalCase hook events
        translate to Copilot's camelCase `HookType` enum.
      - The hook-matcher tool vocabulary (`HOOK_MATCHER_TOOL_MAP` /
        `copilot_hook_matcher`, 113-04, NEW): a hook's `matcher` string names
        Claude tool names that must become Copilot's own (113-03's
        `CLAUDE_TO_COPILOT_TOOLS`, extended with a hook-only `MultiEdit`
        entry no agent `tools:` list ever carries).
      - `rewrite_hook_command` / `rewrite_skill_md_paths` (113-04,
        OVERRIDDEN): the `${CLAUDE_PLUGIN_ROOT}/…` path rewrite 113-02
        honestly deferred — see their docstrings for the BEST-HYPOTHESIS,
        NOT-VERIFIED-LIVE caveat (no confirmed Copilot plugin-root env var).
      - `build_hook_command` (113-04, NEW; `enforcing=` kwarg added 113-05) +
        `copilot_hook_adapter.py` (113-04, NEW standalone script): the
        INPUT-payload half of the hook translation (AC1's "adapts the
        payload/field access the hook scripts read") — grounded (not
        deferred, unlike the plugin-root var): every rendered hook command
        now runs through the adapter, which re-shapes Copilot's camelCase
        stdin JSON (`toolName`/`toolArgs`/`sessionId`/`workingDirectory`,
        per `copilot-sdk/types.d.ts` + the shipped `app.js` tool-arg
        schemas) into the snake_case shape the UNMODIFIED jig scripts
        already read, before they ever see it.
      - `render_copilot_hook_file` (SCHEMA CORRECTED 113-05): 113-04 shipped
        Claude's OWN nested shape (`{event: [{matcher?, hooks:[{type,
        command, timeout}]}]}`) as if it were Copilot's — it is not. The
        AUTHORITATIVE on-disk schema (GitHub's own hooks reference,
        re-verified against the installed CLI 1.0.86-0's `copilot help`
        output this slice): one JSON object per `.github/hooks/*.json`
        file, `{"version": 1, "hooks": {"<camelCaseEvent>": [<flat
        entry>]}}` — entries are FLAT (no nested `hooks:[…]` array):
        `{matcher?, type: "command", bash, cwd?, env?, timeoutSec}`. Fixed
        here for BOTH the 3 advisory hooks (113-04) and the 2 new enforcing
        hooks (113-05) — the corrected shape is what makes any of them
        loadable at all.
      - `enforcing=` on `render_copilot_hook_file` / `build_hook_command`
        (113-05, NEW): a per-hook advisory-vs-enforcing mode. Advisory
        (default) renders the SAME command shape 113-04 shipped (now under
        the corrected schema). Enforcing adds a `--enforce` flag to the
        `copilot_hook_adapter.py` invocation, switching the adapter from
        its unconditional-exit-0 posture to one that PRESERVES the target
        script's exit code — the mechanism spec-gate/secret-scan's `exit 2`
        block needs to actually reach Copilot as a deny (see the adapter's
        own module docstring).
      - `render_permissions_floor_hook` (113-05, NEW; REPLACES an earlier
        `.github/copilot/settings.json` approach this same slice tried and
        the owner corrected): jig's `_PERMISSIONS_DENY_DEFAULTS` security
        floor (ADR-0013) renders as an ENFORCING `preToolUse` hook, not a
        settings.json file. OWNER-CONFIRMED FINDING (authoritative GitHub
        docs + a live probe): Copilot has NO persistent, repo-committable
        tool-deny mechanism — a repo `.github/copilot/settings.json`'s only
        confirmed persisted permission-shaped keys are `allowedUrls`/
        `deniedUrls` (URL rules); `--deny-tool`/`--allow-tool` are
        SESSION-scoped CLI flags with no settings.json counterpart
        (`copilot help config`'s own authored list of persisted keys omits
        any tool-deny key). A rendered `deniedTools` settings.json entry
        would therefore be a DEAD FILE Copilot never reads — corrected
        before ship. See `render_permissions_floor_hook`'s own docstring
        and `copilot_permissions_floor.py`'s module docstring for the
        replacement design.
      - `HOOK_MATCHER_TOOL_MAP["Read"] = "view"` (113-05, bug fix): 113-04's
        map only covered the 3 advisory hooks' shared
        `Edit|Write|MultiEdit` matcher; `jig-context-check.sh`'s
        `PreToolUse`/`Read` registration would otherwise render a literal,
        never-matching `"matcher": "Read"` — a SILENT drop disguised as a
        successful render (exactly what the AC2 inventory exists to catch).

    All of the above are enforced HERE, in the render layer, never in the
    canonical source, so Claude/Codex output stays byte-for-byte unchanged.

    `bind_paths` is still deliberately NOT overridden: no Copilot plugin-root
    ENV VAR analogous to Claude's `CLAUDE_PLUGIN_ROOT` / Codex's
    `PLUGIN_ROOT` was found (113-04 re-confirmed this — see
    `rewrite_hook_command`'s docstring) — `bind_paths`'s `plugin_root_env`
    contract has nothing honest to report for Copilot, so it stays inherited
    rather than invented. The AC4 path rewrite instead uses a
    plugin-root-RELATIVE path, a different (and independently verifiable)
    mechanism from an env var."""

    name = "copilot"
    SKILL_PATH_REPLACEMENT = r".github/skills/\1/"

    # Spike 113-01 AC2: Copilot's skill loader rejects a description over
    # 1024 characters (the same limit bug 009 already enforces for Codex —
    # `install_contract.MAX_SKILL_DESCRIPTION_CHARS`). Restated here rather
    # than imported: `install_contract` lives in `scripts/`, a layer above
    # this skill, so this module does not import it (mirrors why
    # `install_contract.py` restates `EXPECTED_SKILLS` instead of importing
    # `scaffold` — the dependency only runs one direction).
    MAX_SKILL_DESCRIPTION_CHARS = 1024
    _DESCRIPTION_TRUNCATION_SUFFIX = " (full description in skill body)"

    @classmethod
    def loader_safe_description(cls, description: str) -> str:
        """Return `description` unchanged when it already fits Copilot's
        1024-character skill-loader limit; otherwise return a truncated
        summary that fits the same budget. Never drops content silently —
        the caller (the Copilot builder) is responsible for preserving the
        untruncated original elsewhere (the SKILL.md body); this method only
        bounds the returned string's length."""
        if len(description) <= cls.MAX_SKILL_DESCRIPTION_CHARS:
            return description
        suffix = cls._DESCRIPTION_TRUNCATION_SUFFIX
        budget = cls.MAX_SKILL_DESCRIPTION_CHARS - len(suffix)
        truncated = description[:budget].rstrip()
        if " " in truncated:
            truncated = truncated.rsplit(" ", 1)[0]
        return truncated + suffix

    @classmethod
    def assert_namespace_safe_name(cls, name: str) -> None:
        """Raise `CopilotSkillNameError` if `name` contains `:`. A
        render-layer guard, not a transform: a colon-bearing skill name is a
        source defect to fix, not something this renderer silently launders
        (ADR-0061 loader-compat invariant)."""
        if ":" in name:
            raise CopilotSkillNameError(
                f"skill name {name!r} contains ':' — Copilot's skill loader "
                "rejects namespace-unsafe names; fix the source SKILL.md "
                "'name:' field"
            )

    # Slice 113-03 (agents) — the Claude -> Copilot custom-agent tool-name
    # vocabulary, hand-verified against the installed `copilot` 1.0.84-9 CLI
    # (spike 113-01 AC3 resolved the AGENT FILE FORM — `.agent.md` +
    # name/description/tools/prompt frontmatter — but not this vocabulary,
    # which is internal to the shipped binary and undocumented in the Adobe
    # guides). Evidence:
    #   - `copilot-sdk/docs/agent-author.md`: "Modify the generated
    #     extension.mjs using `edit` or `create` tools" — confirms `edit`
    #     and `create` as the two file-mutation tool names (Copilot splits
    #     Claude's single `Write` into "make a new file" (`create`) vs.
    #     "modify an existing one" (`edit`); jig's agents already list both
    #     Claude tools separately, so this is a clean 1:1, not a fan-out).
    #   - The shipped `app.js`'s tool-kind switch statements: literal
    #     `case"view"`/`case"create"`/`case"edit"`/`case"glob"`/`case"grep"`/
    #     `case"web_fetch":case"fetch"` — confirms `view` (not `read`) is the
    #     file-read tool name, and `fetch` (with `web_fetch` as a legacy
    #     alias) the URL-fetch tool.
    #   - `definitions/explore.agent.yaml` — the ONE shipped built-in agent
    #     with a genuinely restrictive (non-`"*"`) `tools:` allowlist:
    #     `grep`, `glob`, `view`, `bash`, `read_bash`, `stop_bash`,
    #     `powershell`, `read_powershell`, `stop_powershell`, `lsp`, plus
    #     namespaced MCP tools. Confirms `bash` (not `shell`) as the real,
    #     loadable shell-exec tool name.
    #   - CORRECTION vs. an initial "Bash -> shell" guess: `shell` DOES
    #     appear in the shipped binary, but only as (a) the CLI's own
    #     `--allow-tool`/`--deny-tool` SESSION-PERMISSION flag syntax
    #     (`copilot --help`'s own example: `--allow-tool='shell(git:*)'`) and
    #     (b) an internal permission-request "kind" category grouping
    #     `commands`/shell execution for allow/deny prompts — a coarser,
    #     DIFFERENT vocabulary than the concrete tool-implementation names an
    #     agent's `tools:` frontmatter allowlist actually loads. No shipped
    #     `tools:` list (custom or built-in) uses the literal string
    #     `"shell"`; `explore.agent.yaml` is the only real, working
    #     restrictive example, and it uses `bash`.
    #   - Did NOT verify live agent-load / live tool-call denial: the CLI has
    #     no non-interactive `agent list`/`agent inspect` command analogous
    #     to `copilot skill list` (113-02's AC4 evidence source), and
    #     provoking a denied tool call would need a live, credit-consuming
    #     `--agent ... -p` session. This mapping rests on the structural
    #     evidence above (the shipped agent-author guide + the one real
    #     restrictive built-in example + the tool-kind switch statements),
    #     not a live-session confirmation.
    CLAUDE_TO_COPILOT_TOOLS = {
        "Read": "view",
        "Glob": "glob",
        "Grep": "grep",
        "Write": "create",
        "Edit": "edit",
        "Bash": "bash",
        "WebSearch": "fetch",
    }

    @classmethod
    def copilot_tool_names(cls, claude_tools: list) -> list:
        """Map a jig source agent's Claude `tools:` list to Copilot's
        tool-name vocabulary (`CLAUDE_TO_COPILOT_TOOLS`), preserving order.
        Raises `CopilotAgentToolError` on any name absent from that mapping
        — a render-layer guard, not a transform, mirroring
        `assert_namespace_safe_name`'s stance: an unmapped tool is a source
        defect (or an un-updated mapping) to fix, never silently dropped or
        passed through unmapped."""
        mapped = []
        for tool in claude_tools:
            try:
                mapped.append(cls.CLAUDE_TO_COPILOT_TOOLS[tool])
            except KeyError as exc:
                raise CopilotAgentToolError(
                    f"no Copilot tool mapping for Claude tool {tool!r} — add "
                    "an entry to CopilotScaffoldRenderer.CLAUDE_TO_COPILOT_TOOLS"
                ) from exc
        return mapped

    @staticmethod
    def copilot_agent_file_name(name: str) -> str:
        """`<name>.agent.md` — the committed custom-agent file shape spike
        113-01 AC3 verified against the shipped CLI. Bare-named, with NO
        `jig-` prefix: unlike Codex (`CodexScaffoldRenderer.
        codex_agent_file_name` prefixes `jig-` because Codex's custom-agent
        namespace is global/user-scoped), Copilot agents live under this
        package's own `.github/agents/` — the same bare-name convention
        113-02 already established for `.github/skills/<name>/`."""
        return f"{Path(name).stem}.agent.md"

    @classmethod
    def render_copilot_agent(cls, agent: Path) -> str:
        """Render one `agents/<name>.md` source agent to Copilot's
        `.agent.md` form (spike 113-01 AC3): YAML frontmatter carrying
        `name`, `description`, and `tools` (mapped via
        `copilot_tool_names`), plus the source Markdown body AS-IS as the
        agent prompt.

        Design decisions (113-03):
          - No `model` field is ever written (AC2 — model selection defers
            to Copilot's own `/model`; jig's source agents carry no `model:`
            field either, so there is nothing to read and nothing to emit).
          - The body ships VERBATIM — unlike
            `CodexScaffoldRenderer.rewrite_agent_body`, this does NOT rewrite
            "Claude"/"CLAUDE.md" vocabulary. Any leftover
            `${CLAUDE_PLUGIN_ROOT}`-shaped text is the same deferred,
            documented gap 113-02 left in skill bodies — a later slice's
            concern, not one this render invents a fix for.
        """
        source = agent.read_text(encoding="utf-8")
        fields, body_offset = parse_frontmatter(source)
        body = source[body_offset:]
        name = fields.get("name", "") or agent.stem
        description = fields.get("description", "") or name
        claude_tools = fields.get("tools", [])
        if isinstance(claude_tools, str):
            claude_tools = [claude_tools] if claude_tools else []
        copilot_tools = cls.copilot_tool_names(claude_tools)
        tools_block = "".join(f"  - {tool}\n" for tool in copilot_tools)
        new_frontmatter = (
            "---\n"
            f"name: {name}\n"
            f"description: {json.dumps(description, ensure_ascii=False)}\n"
            f"tools:\n{tools_block}"
            "---\n"
        )
        return new_frontmatter + "\n" + body.lstrip("\n")

    # ------------------------------------------------------------------ #
    # Slice 113-04 (advisory-hooks) — hook-protocol translation.
    # ------------------------------------------------------------------ #

    # Claude PascalCase hook event -> Copilot camelCase `HookType`. Grounded
    # against the shipped CLI's own `schemas/api.schema.json` `HookType` enum
    # (spike 113-01 AC3) — the same source that confirmed the
    # file-configurable `.github/hooks/*.json` mechanism (as opposed to the
    # separate, callback-only `extension.mjs` SDK surface). Only jig's
    # currently-used Claude events are listed; an event jig starts using
    # later that has no entry here must be added deliberately —
    # `copilot_event_name` raises rather than passing an unmapped PascalCase
    # string through, the ADR-0061 "mapped or explicitly unmappable"
    # invariant applied to event names (113-03's `CLAUDE_TO_COPILOT_TOOLS` /
    # `CopilotAgentToolError` already applies it to tool names).
    CLAUDE_TO_COPILOT_EVENTS = {
        "PreToolUse": "preToolUse",
        "PostToolUse": "postToolUse",
        "PostToolUseFailure": "postToolUseFailure",
        "UserPromptSubmit": "userPromptSubmitted",
        "SessionStart": "sessionStart",
        "SessionEnd": "sessionEnd",
        "Stop": "agentStop",
        "SubagentStop": "subagentStop",
        "PreCompact": "preCompact",
        "Notification": "notification",
    }

    @classmethod
    def copilot_event_name(cls, claude_event: str) -> str:
        """Map one Claude PascalCase hook event to Copilot's camelCase
        `HookType`. Raises `CopilotHookEventError` on an event absent from
        `CLAUDE_TO_COPILOT_EVENTS` — a render-layer guard, not a transform,
        mirroring `copilot_tool_names`'s stance."""
        try:
            return cls.CLAUDE_TO_COPILOT_EVENTS[claude_event]
        except KeyError as exc:
            raise CopilotHookEventError(
                f"no Copilot event mapping for Claude hook event "
                f"{claude_event!r} — add an entry to "
                "CopilotScaffoldRenderer.CLAUDE_TO_COPILOT_EVENTS"
            ) from exc

    # Hook-matcher tool-name translation. Deliberately SEPARATE from
    # `CLAUDE_TO_COPILOT_TOOLS` (113-03's custom-AGENT `tools:` frontmatter
    # vocabulary) even though the mapped-to values overlap: a hook `matcher`
    # gates on the HOST's own tool-call dispatch, not an agent's declared
    # capability allowlist. `MultiEdit` — a Claude-only multi-region edit
    # tool with no listed Copilot counterpart in spike 113-01 AC3's
    # tool-kind inventory — only ever appears in a hook matcher, never in a
    # source agent's `tools:` list, so it is mapped HERE to Copilot's
    # single-target `edit` (its closest analogue) rather than adding an
    # unverified `MultiEdit` entry to the agent tool map.
    # "Read": "view" (113-05 bug fix): jig-context-check.sh's PreToolUse
    # matcher is the bare string "Read" (not the Edit|Write|MultiEdit group
    # 113-04 covered) — without this entry `copilot_hook_matcher` would pass
    # "Read" through unchanged (the unmapped-token fallback below), and
    # Copilot has no tool literally named "Read" (113-03's own
    # `CLAUDE_TO_COPILOT_TOOLS` already maps Claude's `Read` -> `view`),
    # so the rendered matcher would silently never match anything.
    HOOK_MATCHER_TOOL_MAP = {
        "Edit": "edit",
        "Write": "create",
        "MultiEdit": "edit",
        "Read": "view",
    }

    @classmethod
    def copilot_hook_matcher(cls, claude_matcher: str) -> str:
        """Translate a Claude hook `matcher` string (e.g.
        `"Edit|Write|MultiEdit"`) to Copilot's tool-name vocabulary,
        preserving order and de-duplicating (`Edit` and `MultiEdit` both map
        to `edit`). A token absent from `HOOK_MATCHER_TOOL_MAP` passes
        through unchanged: this slice renders only the two advisory hooks
        sharing the `Edit|Write|MultiEdit` matcher, and a future hook with a
        differently-shaped matcher is 113-05's mapped-or-unmappable
        inventory to resolve, not a reason to fail this render."""
        mapped: list = []
        for token in claude_matcher.split("|"):
            copilot_token = cls.HOOK_MATCHER_TOOL_MAP.get(token, token)
            if copilot_token not in mapped:
                mapped.append(copilot_token)
        return "|".join(mapped)

    def translate_hook_protocol(self, logical_result: dict) -> dict:
        """Response-schema half of the hook-protocol translation (113-04).

        HONESTY NOTE (compliance review fix, RE-CONFIRMED 113-05): this
        method is a designed DICT-TO-DICT CONTRACT and still has ZERO call
        sites repo-wide — `ClaudeScaffoldRenderer`'s and
        `CodexScaffoldRenderer`'s own copies are equally never called, and
        `copilot_hook_adapter.py` still does not import `scaffold.py` at
        all (113-05 DECISION: the adapter ships standalone into the
        Copilot package — see its own module docstring — so importing this
        BUILD-TIME render module into a runtime hook shim would add a
        cross-package dependency the standalone design deliberately
        avoids). 113-05's enforcing-mode deny path
        (`copilot_hook_adapter._deny_response`) DUPLICATES this method's
        `block_reason` -> `permissionDecision`/`permissionDecisionReason`
        mapping rather than calling it, and is pinned in sync with it by
        `test_copilot_hook_adapter.DenyResponseMatchesTranslateHookProtocolTests`
        (the same "duplicate, don't import; drift-guard the duplicate" idiom
        the adapter's own `_COPILOT_TO_CLAUDE_TOOL_NAME` reverse-map already
        established at 113-04). What follows describes the mapping this
        method COMPUTES when called directly (the unit tests below, and the
        adapter's independently-pinned duplicate) — not something invoked
        through THIS method at runtime. The one place this matters for the
        3 advisory hooks already shipped: because nothing strips `continue`
        from their real stdout, it currently passes through to Copilot
        un-translated — a harmless, documented residual (see
        `test_copilot_hook_adapter.ShippedAdvisoryOutputThroughAdapterTests`),
        since Copilot's schema simply ignores an unrecognized key.

        Maps jig's host-neutral logical hook result — the same `continue` /
        `additional_context` / `block_reason` keys
        `ClaudeScaffoldRenderer.translate_hook_protocol` reads — onto
        Copilot's `HookOutput` field names, grounded against the shipped
        CLI's `copilot-sdk/types.d.ts` (`SessionStartHookOutput`,
        `PostToolUseHookOutput`, `PreToolUseHookOutput`, and siblings):

          - `additional_context` -> `additionalContext`. Same field name
            Claude uses; every `HookOutput` variant this slice's 3 advisory
            hooks fire under (SessionStart, PostToolUse) carries it.
          - `block_reason` -> `{"permissionDecision": "deny",
            "permissionDecisionReason": ...}` — the confirmed
            `PreToolUseHookOutput` deny shape. Not exercised by this slice's
            3 advisory hooks (none set `block_reason`); kept for symmetry
            with `ClaudeScaffoldRenderer`'s method and so 113-05's enforcing-
            hook translation has a starting point rather than a gap.
          - `continue` is DROPPED, not translated. No `HookOutput` interface
            in `copilot-sdk/types.d.ts` carries a boolean `continue` field —
            Claude's whole-session stop signal has no confirmed Copilot
            equivalent among the file-configurable hook outputs this slice
            verified. Passing an unrecognized key through would be a guess
            dressed as a translation; dropping it is the honest choice, and
            harmless here since every jig hook that sets it also sets it to
            `True` (advisory, never actually stopping anything) — though,
            per the honesty note above, this method dropping it in a unit
            test is not the same as it being dropped from a real hook's
            shipped stdout today.
        """
        translated: dict = {}
        if "additional_context" in logical_result:
            translated["additionalContext"] = logical_result["additional_context"]
        if "block_reason" in logical_result:
            translated["permissionDecision"] = "deny"
            translated["permissionDecisionReason"] = logical_result["block_reason"]
        return translated

    # Slice 113-04 AC4 — the render-layer `${CLAUDE_PLUGIN_ROOT}` path
    # rewrite, owning the gap 113-02 honestly deferred (see the class
    # docstring: no confirmed Copilot plugin-root env var).
    #
    # VERIFIED LIVE BY 113-08:
    #   - No `COPILOT_*PLUGIN*` environment variable exists in the shipped
    #     CLI (grep of the bundled `app.js` and the native binary's string
    #     table; `copilot --help`'s own `environment` topic lists none).
    #   - `scripts/copilot_live_hook_smoke.py` installs the committed package
    #     in an isolated COPILOT_HOME, then invokes real Copilot sessions in
    #     fresh repositories. The advisory, deny, and safe-edit probes prove
    #     that a declared hook command resolves `.github/...` relative to the
    #     installed plugin root while `workingDirectory` remains the session
    #     repository passed to the adapter as `CLAUDE_PROJECT_DIR`.
    #   - This is deliberately distinct from CLI option paths such as
    #     `--plugin-dir`, which users resolve relative to their shell CWD.
    COPILOT_RUNTIME_PREFIX = ".github/"
    COPILOT_HOOK_SCRIPT_PREFIX = COPILOT_RUNTIME_PREFIX + "hooks/scripts/"

    # Bug 036 — the PLUGIN-MODE runtime root, which is NOT the hook prefix
    # above. The plugin-root-relative `.github/...` spelling is correct only
    # for *hook* commands, because the host executes those itself. A command
    # a SKILL.md tells the agent to run is issued as ordinary bash with
    # cwd = the session repository, and a plugin-mode project has no
    # `.github/skills/` — so the same spelling resolves to nothing there.
    #
    # Copilot exposes no plugin-root environment variable (verified by the
    # `COPILOT_*PLUGIN*` audit noted above, and re-confirmed live: `env` in a
    # session lists none), so the root is carried in a shell variable that
    # jig's own `SessionStart` hook publishes into session context, with
    # `.github/scripts/jig_root.py` as the fresh-shell fallback. Quoting is
    # load-bearing: the canonical source spells the invocation
    # `python3 "${CLAUDE_PLUGIN_ROOT}/skills/…"`, so substituting the prefix
    # alone yields `python3 "$JIG_ROOT/skills/…"` — already inside the
    # original double quotes, hence still space-safe.
    PLUGIN_ROOT_VAR = "JIG_ROOT"
    PLUGIN_RUNTIME_PREFIX = "$" + PLUGIN_ROOT_VAR + "/"
    PLUGIN_SKILL_PATH_REPLACEMENT = "$" + PLUGIN_ROOT_VAR + r"/skills/\1/"
    PLUGIN_TEMPLATES_ROOT = "$" + PLUGIN_ROOT_VAR + "/templates/"
    JIG_ROOT_LOCATOR = COPILOT_RUNTIME_PREFIX + "scripts/jig_root.py"
    # Fresh-shell bootstrap. Any installed copy of the locator can resolve the
    # canonical root (the selection logic lives inside it), so stopping at the
    # first hit is safe even when several jig installs are present. The glob is
    # quoted and iterated rather than `ls`-parsed so an install path containing
    # spaces still works, and it honours `COPILOT_HOME` — the same override the
    # locator itself reads — so the two agree on where installs live.
    JIG_ROOT_VAR_ASSIGNMENT = (
        PLUGIN_ROOT_VAR
        + '="$(for f in "${COPILOT_HOME:-$HOME/.copilot}"/installed-plugins/*/*/'
        + JIG_ROOT_LOCATOR
        + '; do [ -f "$f" ] && python3 "$f" && break; done)"'
    )

    # The INPUT half of the hook-protocol translation layer (AC1: "adapts
    # the payload/field access the hook scripts read" — completing what
    # `translate_hook_protocol` intentionally left to a companion: that
    # method is the RESPONSE-schema half, grounded in `HookOutput`
    # interfaces; this is the REQUEST-schema half, grounded in
    # `BaseHookInput`/`PostToolUseHookInput` + the shipped tool-arg
    # schemas). `copilot_hook_adapter.py` ships standalone (copied verbatim
    # by `build_copilot_plugin.py` from `skills/scaffold-init/`, never
    # touching canonical `hooks/scripts/*.sh` / `lib/*.py`) alongside the
    # scripts it fronts.
    COPILOT_HOOK_ADAPTER_FILENAME = "copilot_hook_adapter.py"
    COPILOT_HOOK_ADAPTER_PATH = COPILOT_HOOK_SCRIPT_PREFIX + COPILOT_HOOK_ADAPTER_FILENAME

    @classmethod
    def rewrite_hook_command(cls, command: str) -> str:
        return command.replace(
            cls.PLUGIN_HOOK_SCRIPT_PREFIX, cls.COPILOT_HOOK_SCRIPT_PREFIX
        )

    # The adapter argv flag that switches it from its advisory (default,
    # unconditional exit 0) posture to enforcing (exit code preserved) —
    # 113-05. A bare constant, not inlined, so the render side and the
    # adapter's own argv parser can't spell it differently.
    COPILOT_HOOK_ADAPTER_ENFORCE_FLAG = "--enforce"

    @classmethod
    def build_hook_command(
        cls, claude_event: str, command: str, *, enforcing: bool = False
    ) -> str:
        """Wrap a Claude hook command through `copilot_hook_adapter.py`
        (AC1's input-payload half) after applying the AC4 path rewrite.

        `command` is the ORIGINAL Claude-shaped command string (e.g.
        `"bash ${CLAUDE_PLUGIN_ROOT}/hooks/scripts/jig-git-freshness.sh"`).
        Returns a command that invokes the adapter with `<claude_event>
        <rewritten-script-path>` instead of the script directly — the
        adapter re-shapes Copilot's camelCase stdin JSON into what the
        (unmodified) target script already expects, then execs it (see the
        adapter's own module docstring for the full field mapping).

        `enforcing=False` (default, UNCHANGED from 113-04 — every existing
        caller/test keeps rendering the exact same command string) renders
        the adapter's ADVISORY posture: the target script's exit code is
        always masked to 0. `enforcing=True` (113-05, NEW) inserts
        `COPILOT_HOOK_ADAPTER_ENFORCE_FLAG` before the event name, telling
        the adapter to instead PRESERVE the target script's exit code (and
        emit a `permissionDecision: deny` body on a non-zero one) — the
        posture jig's blocking gates (spec-gate, secret-scan) need to keep
        their teeth under Copilot."""
        rewritten = cls.rewrite_hook_command(command)
        # `rewritten` is "bash <relative-script-path>" — extract the path
        # (the one part that varies) rather than re-deriving it, so this
        # stays correct even if `rewrite_hook_command`'s own prefix changes.
        script_path = rewritten.split(" ", 1)[1] if " " in rewritten else rewritten
        # Arch review fix: quote the script path so a space in it (or in a
        # future differently-named script) can't split into extra shell
        # words and break the command.
        mode_flag = f"{cls.COPILOT_HOOK_ADAPTER_ENFORCE_FLAG} " if enforcing else ""
        return (
            f'python3 {cls.COPILOT_HOOK_ADAPTER_PATH} {mode_flag}'
            f'{claude_event} "{script_path}"'
        )

    # Slice 113-05 AC3 (OWNER RESHAPE) — the permissions FLOOR renders as an
    # ENFORCING preToolUse hook, not a settings.json file. An EARLIER version
    # of this slice rendered `.github/copilot/settings.json` with a
    # `deniedTools` key translated from `_PERMISSIONS_DENY_DEFAULTS` via
    # Copilot's documented `--allow-tool`/`--deny-tool` CLI-flag pattern
    # syntax (`shell(command:*?)`, from `copilot help permissions`) — the
    # owner corrected this: authoritative GitHub docs plus a live probe
    # confirmed Copilot has NO persistent, repo-committable tool-deny
    # mechanism at all. `copilot help config`'s own authored list of
    # PERSISTED settings.json keys documents `allowedUrls`/`deniedUrls`
    # (URL rules) and `hooks`, but no tool-allow/deny key — `--deny-tool`
    # only ever applies to the CLI SESSION that passes the flag. A rendered
    # `deniedTools` settings.json key would be silently ignored, exactly
    # the "gate quietly stops blocking" failure ADR-0061 forbids — worse
    # than doing nothing, since it LOOKS like coverage. See
    # `copilot_permissions_floor.py`'s module docstring for the replacement
    # (a real, enforcing hook) and the shell-tool-name/toolArgs evidence.
    #
    # Copilot's own built-in tool name for a shell/bash command execution —
    # NOT the coarser `shell` category name `--allow-tool`'s own
    # `shell(...)` permission-PATTERN kind uses for a different purpose
    # (confirmed in the shipped CLI's own `explore.agent.yaml` restrictive
    # `tools:` allowlist and `copilot-sdk` `generated/rpc.d.ts`'s
    # `ToolsShellDescriptorConfig.shellToolName` config-key shape, both
    # `bash` — the SAME value 113-03's `CLAUDE_TO_COPILOT_TOOLS["Bash"]`
    # already established for the agent-`tools:`-frontmatter vocabulary,
    # reused here rather than re-hardcoded so the two cannot drift apart).
    COPILOT_PERMISSIONS_FLOOR_FILENAME = "copilot_permissions_floor.py"

    @classmethod
    def render_permissions_floor_hook(cls) -> dict:
        """Construct the Copilot-native `.github/hooks/*.json` payload for
        the destructive-command permissions FLOOR hook (AC3, owner
        reshape), in the SAME authoritative flat schema
        `render_copilot_hook_file` produces. Unlike every other hook this
        module renders, this one has NO Claude-format `hooks/hooks.json`
        source entry to translate FROM — Claude's own equivalent is its
        native `permissions.deny` engine (ADR-0013), not a jig-authored
        hook script — so this builds the payload directly instead of
        reusing `render_copilot_hook_file`'s extract-from-Claude-source
        machinery, while still reusing `build_hook_command` (the SAME
        adapter-wrapping + `--enforce` mechanism every other enforcing hook
        uses) rather than reinventing command construction.

        `matcher` is `CLAUDE_TO_COPILOT_TOOLS["Bash"]` (`"bash"`) — see the
        class attribute comment above for the evidence this is the tool
        name a `preToolUse` hook actually reports for a shell-exec call,
        not the coarser `"shell"` permission-category name.

        Always enforcing (`--enforce`): a destructive-command match must
        actually deny the tool call — the entire reason this hook exists."""
        script_command = (
            f"bash {cls.COPILOT_HOOK_SCRIPT_PREFIX}"
            f"{cls.COPILOT_PERMISSIONS_FLOOR_FILENAME}"
        )
        command = cls.build_hook_command("PreToolUse", script_command, enforcing=True)
        entry = {
            "matcher": cls.CLAUDE_TO_COPILOT_TOOLS["Bash"],
            "type": "command",
            "bash": command,
            "timeoutSec": 5,
        }
        return {"version": 1, "hooks": {cls.copilot_event_name("PreToolUse"): [entry]}}

    @classmethod
    def rewrite_skill_md_paths(cls, body: str) -> str:
        """In-repo rendering: point at the machinery copied under `.github/`.

        Unchanged by bug 036 — this is still the transform applied during the
        machinery copy and under `--in-repo`, where the project really does
        own a `.github/skills/` tree."""
        return cls._rewrite_host_paths(body, plugin_mode=False)

    @classmethod
    def rewrite_doc_paths_plugin_mode(cls, body: str) -> str:
        """Plugin-mode rendering (bug 036).

        Identical host-vocabulary translation; only the runtime-root targets
        differ, naming the installed plugin instead of a project-local
        `.github/skills/` tree that plugin mode never creates. Mirrors
        `CodexScaffoldRenderer.rewrite_doc_paths_plugin_mode` so the two
        hosts' mode handling cannot drift."""
        return cls._rewrite_host_paths(body, plugin_mode=True)

    @classmethod
    def _rewrite_host_paths(cls, body: str, *, plugin_mode: bool) -> str:
        """Shared Claude -> Copilot translation, parameterized on where the
        jig runtime lives. One body means the host-vocabulary rules cannot
        drift between the modes — only the root targets are mode-specific."""
        if plugin_mode:
            runtime_prefix = cls.PLUGIN_RUNTIME_PREFIX
            skill_repl = cls.PLUGIN_SKILL_PATH_REPLACEMENT
            root_note = (
                "- Copilot exposes no plugin-root environment variable, so "
                "jig's runtime\n"
                "  root travels in `$" + cls.PLUGIN_ROOT_VAR + "`, published "
                "into session context by\n"
                "  jig's `SessionStart` hook. In a fresh shell, resolve it "
                "with the locator:\n"
                "  `" + cls.JIG_ROOT_VAR_ASSIGNMENT + "`"
            )
        else:
            runtime_prefix = cls.COPILOT_RUNTIME_PREFIX
            skill_repl = cls.SKILL_PATH_REPLACEMENT
            root_note = (
                "- The jig machinery is copied into this project, so the "
                "packaged\n"
                "  `.github/...` relative paths shown above resolve from the "
                "project root."
            )
        out = body.replace(cls.PLUGIN_ROOT_PREFIX + "/", runtime_prefix)
        out = cls.SKILL_PATH_RE.sub(skill_repl, out)
        out = out.replace(
            "- `${CLAUDE_PLUGIN_ROOT}` is the right env var inside the plugin. "
            "Don't confuse it with\n"
            "  `$CLAUDE_PROJECT_DIR` (which is the target project's root after "
            "install).",
            root_note,
        )
        out = out.replace("CLAUDE.md", "AGENTS.md")
        out = out.replace("Claude Code", "GitHub Copilot CLI")
        out = out.replace("Claude", "Copilot")
        scaffold_invocation = (
            "python3 \"" + runtime_prefix + "skills/scaffold-init/scaffold.py\" \\\n"
        )
        if scaffold_invocation in out and "--host copilot" not in out:
            out = out.replace(
                scaffold_invocation,
                scaffold_invocation + "     --host copilot \\\n",
            )
        if plugin_mode:
            out = cls._ensure_root_note(out)
        return out

    @classmethod
    def _ensure_root_note(cls, body: str) -> str:
        """Bug 036 — a skill that *uses* `$JIG_ROOT` must also say how to
        resolve it.

        The prose substitution above only fires on the one canonical sentence
        about `${CLAUDE_PLUGIN_ROOT}`, which few skills carry, so on its own it
        would leave most skills referencing a variable they never define. The
        `SessionStart` hook publishes the value for the common path; this note
        is what makes a skill self-contained when read in isolation."""
        token = "$" + cls.PLUGIN_ROOT_VAR
        if token not in body or cls._ROOT_NOTE_MARKER in body:
            return body
        note = (
            "> **`" + token + "`** — jig's runtime root (this plugin's own "
            "directory).\n"
            "> Copilot exposes no plugin-root environment variable, so jig's "
            "`SessionStart`\n"
            "> hook publishes the value into session context. In a fresh "
            "shell, resolve it\n"
            "> with the locator:\n"
            "> `" + cls.JIG_ROOT_VAR_ASSIGNMENT + "`\n"
        )
        if body.startswith("---\n"):
            end = body.find("\n---\n", 4)
            if end != -1:
                cut = end + len("\n---\n")
                return body[:cut] + "\n" + note + body[cut:]
        return note + "\n" + body

    _ROOT_NOTE_MARKER = "jig's runtime root (this plugin's own directory)"

    def phase_mode_substitutions(self) -> dict[str, str]:
        return {
            "HOST_PHASE_MODE_TERM": "Copilot CLI session discipline",
            "HOST_PHASE_MODE_PRIMER": (
                "Frame the slice before editing and rely on jig's own "
                "`IN_PROGRESS` transition — not any particular CLI session "
                "or mode feature — to mark the switch to implementation; "
                "jig specs, slices, and review artifacts remain the source "
                "of truth."
            ),
            "HOST_PHASE_MODE_WORKFLOW": (
                "Shape the slice, confirm unknowns, and decide the next "
                "action before editing. Once the slice is `IN_PROGRESS`, "
                "move to normal implementation for file changes, tests, and "
                "review follow-up. Do not treat any Copilot CLI session "
                "state as a lifecycle gate; update the jig slice, "
                "`plan.md`, `tasks.md`, or review evidence instead."
            ),
        }


_HOST_RENDERERS = {
    "claude": ClaudeScaffoldRenderer,
    "codex": CodexScaffoldRenderer,
    "copilot": CopilotScaffoldRenderer,
}


def renderer_for_host(host: str) -> type:
    """The renderer CLASS for `host` (not an instance).

    The single place that maps a host name to its renderer. Callers outside
    scaffold.py use it to read a host's rendering constants — the path shapes
    and variable spellings a scaffold of that host actually emits — instead of
    keeping their own copy. Unknown hosts fall back to Claude, matching how
    `--host` already degrades elsewhere.
    """
    return _HOST_RENDERERS.get(host, ClaudeScaffoldRenderer)


def template_root_for_host(plugin: Path, host: str) -> Path:
    """Return the templates directory for a source or packaged host runtime."""
    if host == "copilot" and (plugin / ".github" / "templates").is_dir():
        return plugin / ".github" / "templates"
    return plugin / "templates"


def _copy_skill_dir(src: Path, dst: Path) -> None:
    """Copy a single skill directory. SKILL.md gets path-substitution on
    its body; other .py files (excluding test_*.py) are copied verbatim;
    everything else under the skill dir is mirrored verbatim too. Skips
    `__pycache__`, `fixtures/` (test data, never runtime — per spec 035),
    and `test_*.py` — except for the narrow per-skill allow-list in
    `_RETAINED_TEST_FILES` (spec 043-04 retains `test_quality.py` so
    scaffolded projects can exercise the quality.py snapshot wiring)."""
    retained = _RETAINED_TEST_FILES.get(src.name, frozenset())
    dst.mkdir(parents=True, exist_ok=True)
    for entry in src.rglob("*"):
        rel = entry.relative_to(src)
        # Skip excluded dir trees at any depth. `__pycache__` is build
        # artifact; `fixtures/` is reserved as test data, never runtime
        # (spec 035: any-depth match per Q1, no escape hatch per Q4 —
        # future skills needing runtime sample data must use `samples/`,
        # `examples/`, `data/`, etc., not `fixtures/`).
        if any(part in _SKILL_DIR_EXCLUDES for part in rel.parts):
            continue
        if entry.is_dir():
            (dst / rel).mkdir(parents=True, exist_ok=True)
            continue
        # Exclude test files anywhere in the tree, unless the per-skill
        # allow-list explicitly retains this filename. Per spec 043-04:
        # tdd-loop ships `test_quality.py` to scaffolded projects so the
        # quality.py snapshot wiring is exercisable end-to-end.
        if (
            entry.name.startswith("test_")
            and entry.name.endswith(".py")
            and entry.name not in retained
        ):
            continue
        target_path = dst / rel
        target_path.parent.mkdir(parents=True, exist_ok=True)
        if entry.name == "SKILL.md":
            text = entry.read_text()
            fm, body = _split_frontmatter(text)
            rewritten = fm + _rewrite_skill_md_paths(body)
            atomic_write_text(target_path, rewritten)
        else:
            target_path.write_bytes(entry.read_bytes())


def _iter_skill_runtime_files(src: Path) -> list[Path]:
    """Return runtime files from a skill directory using scaffold exclusions."""
    retained = _RETAINED_TEST_FILES.get(src.name, frozenset())
    files: list[Path] = []
    for entry in src.rglob("*"):
        rel = entry.relative_to(src)
        if any(part in _SKILL_DIR_EXCLUDES for part in rel.parts):
            continue
        if entry.is_dir():
            continue
        if (
            entry.name.startswith("test_")
            and entry.name.endswith(".py")
            and entry.name not in retained
        ):
            continue
        files.append(entry)
    return sorted(files)


def _copy_codex_skill_dir(src: Path, dst: Path, *, include_skill_md: bool = True) -> None:
    """Copy a skill directory into Codex runtime shape."""
    copied_any = False
    for entry in _iter_skill_runtime_files(src):
        if entry.name == "SKILL.md" and not include_skill_md:
            continue
        rel = entry.relative_to(src)
        target_path = dst / rel
        target_path.parent.mkdir(parents=True, exist_ok=True)
        if entry.name == "SKILL.md":
            atomic_write_text(
                target_path,
                CodexScaffoldRenderer.rewrite_skill_md_paths(entry.read_text()),
            )
        else:
            target_path.write_bytes(entry.read_bytes())
        copied_any = True
    if copied_any:
        dst.mkdir(parents=True, exist_ok=True)


def _copy_codex_templates(plugin: Path, target: Path) -> None:
    templates_src = plugin / "templates"
    templates_dst = target / ".codex" / "templates"
    if not templates_src.is_dir():
        return
    for entry in sorted(templates_src.rglob("*")):
        if entry.is_dir():
            continue
        rel = entry.relative_to(templates_src)
        dst = templates_dst / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        if entry.name.endswith(".md.template"):
            atomic_write_text(
                dst,
                CodexScaffoldRenderer.rewrite_skill_md_paths(entry.read_text()),
            )
        else:
            dst.write_bytes(entry.read_bytes())


def _copy_codex_skills(plugin: Path, target: Path,
                       installed_tiers: "list | None" = None) -> None:
    skills_src = plugin / "skills"
    skills_dst = target / ".codex" / "skills"
    if not skills_src.is_dir():
        return
    selected_tiers = set(installed_tiers) if installed_tiers is not None else None
    skills_dst.mkdir(parents=True, exist_ok=True)
    for skill_dir in sorted(skills_src.iterdir()):
        if not skill_dir.is_dir():
            continue
        if skill_dir.name.startswith("_"):
            _copy_codex_skill_dir(skill_dir, skills_dst / skill_dir.name)
            continue
        logical_name = skill_dir.name.removeprefix("jig-")
        if not (skill_dir / "SKILL.md").is_file():
            continue
        tier = _SKILL_TO_TIER.get(logical_name)
        if selected_tiers is not None and tier not in selected_tiers:
            continue
        _copy_codex_skill_dir(skill_dir, skills_dst / f"jig-{logical_name}")
        # Non-discoverable alias for helpers that resolve peer paths by the
        # original skill directory name. Omit SKILL.md to avoid duplicate skills.
        _copy_codex_skill_dir(
            skill_dir,
            skills_dst / logical_name,
            include_skill_md=False,
        )


def _copy_codex_agents(plugin: Path, target: Path) -> None:
    agents_src = plugin / "agents"
    agents_dst = target / ".codex" / "agents"
    if not agents_src.is_dir():
        return
    agents_dst.mkdir(parents=True, exist_ok=True)
    for agent in sorted(agents_src.glob("*.md")):
        dst = agents_dst / CodexScaffoldRenderer.codex_agent_file_name(agent.name)
        atomic_write_text(dst, CodexScaffoldRenderer.render_codex_agent_toml(agent))


# Marker stamped on every jig-managed hook entry in `.claude/settings.json`.
# Used by both the idempotent re-run path (replace-in-place rather than
# duplicate) and the AC #4 safety check (an existing settings.json with hooks
# but no jig marker is "managed by someone else" — refuse to merge without
# --force).
_JIG_HOOK_MARKER = {"managed_by_jig": True}

# Source-of-truth hook events for the project-scoped registration.
# Mirrors hooks/hooks.json shape exactly, with only the command-path rewrite.
_PLUGIN_HOOK_SCRIPT_PREFIX = "${CLAUDE_PLUGIN_ROOT}/hooks/scripts/"
_PROJECT_HOOK_SCRIPT_PREFIX = "${CLAUDE_PROJECT_DIR}/.claude/hooks/scripts/"

# Slice 052-03 — conservative `permissions.deny` defaults scaffolded into
# `.claude/settings.json` (the security floor's destructive-command guardrail,
# ADR-0013 part 3). Canonical Claude Code permission-rule shape is
# `Bash(<pattern with * wildcards>)`. The set covers the documented dangerous
# forms — force-push, hard-reset, recursive-force `rm` — plus their common
# flag permutations (`-f`, `* --force`, `--force-with-lease`, `rm -fr`,
# `rm -r -f`) so the prefix globs catch the usual orderings.
#
# HONEST FRAMING (AC #3, per ADR-0013): these deny-globs are
# DEFENSE-IN-DEPTH, NOT A FIREWALL. Glob prefixes inherently miss flag
# permutations — e.g. `git push origin main --force` is NOT matched by the
# `Bash(git push --force*)` prefix, which is why the `Bash(git push * --force*)`
# wildcard form is also listed — but coverage is still not exhaustive, and a
# permission rule lives inside the agent's own trust boundary (it can be
# relaxed). The PRIMARY control therefore stays behavioral + out-of-band: CI,
# server-side git hooks, and branch protection. "Deny rules are
# defense-in-depth, not a firewall." (guidelines `04-configuration/permissions.md`).
_PERMISSIONS_DENY_DEFAULTS = (
    "Bash(git push --force*)",
    "Bash(git push -f *)",
    "Bash(git push * --force*)",
    "Bash(git push *--force-with-lease*)",
    "Bash(git reset --hard*)",
    "Bash(rm -rf*)",
    "Bash(rm -fr*)",
    "Bash(rm -r -f*)",
)


def _is_jig_managed(entry: dict) -> bool:
    """An entry counts as jig-managed iff its `metadata.managed_by_jig` is
    truthy. Stable across re-runs."""
    return bool((entry.get("metadata") or {}).get("managed_by_jig"))


def _rewrite_hook_command(command: str) -> str:
    """Rewrite a single hook command's `${CLAUDE_PLUGIN_ROOT}/hooks/scripts/`
    prefix to `${CLAUDE_PROJECT_DIR}/.claude/hooks/scripts/`. Hooks scripts
    themselves use `$CLAUDE_PROJECT_DIR` internally (audit-confirmed), so
    only the dispatch path needs rewriting."""
    return command.replace(_PLUGIN_HOOK_SCRIPT_PREFIX,
                           _PROJECT_HOOK_SCRIPT_PREFIX)


_CODEX_HOOK_STATUS_MESSAGES = {
    "jig-boundary-change-warn.sh": "jig: warn on boundary changes",
    "jig-claim-check.sh": "jig: verify spec/slice/ADR claims",
    "jig-entry-gate.sh": "jig: nudge on out-of-lifecycle edits",
    "jig-context-check.sh": "jig: check context budget",
    "jig-git-freshness.sh": "jig: check branch freshness",
    "jig-memory-scan.sh": "jig: scan memory references",
    "jig-post-edit-verify.sh": "jig: verify edit landed",
    "jig-project-orient.sh": "jig: orient project state",
    "jig-secret-scan.sh": "jig: scan for secrets",
    "jig-skill-trace.sh": "jig: record skill usage",
    "jig-spec-gate.sh": "jig: enforce spec gate",
    "jig-task-capture.sh": "jig: capture follow-up tasks",
    "jig-telemetry.sh": "jig: record task telemetry",
}


def _codex_hook_status_message(command: str) -> str:
    match = re.search(r"(jig-[A-Za-z0-9-]+\.sh)", command)
    if not match:
        return "jig: run hook"
    script = match.group(1)
    if script in _CODEX_HOOK_STATUS_MESSAGES:
        return _CODEX_HOOK_STATUS_MESSAGES[script]
    stem = script.removeprefix("jig-").removesuffix(".sh").replace("-", " ")
    return f"jig: {stem}"


def _build_codex_hooks_from_source(source: dict, command_rewriter=None) -> dict:
    """Render source hooks into Codex-compatible hook entries.

    The canonical hook source is still Claude-compatible, where async command
    hooks are valid. Codex currently skips handlers with ``async: true`` and
    renders unnamed handlers as "Hook N", so the Codex adapter strips async
    metadata and supplies stable status messages for command hooks.
    """
    if command_rewriter is None:
        def identity_command_rewriter(command):
            return command

        command_rewriter = identity_command_rewriter

    out: dict = {}
    for event, entries in (source.get("hooks") or {}).items():
        new_entries = []
        for entry in entries:
            new_inner = []
            for h in entry.get("hooks", []):
                rewritten = dict(h)
                rewritten.pop("async", None)
                command = rewritten.get("command")
                if isinstance(command, str):
                    rewritten["command"] = command_rewriter(command)
                    rewritten.setdefault(
                        "statusMessage",
                        _codex_hook_status_message(rewritten["command"]),
                    )
                new_inner.append(rewritten)
            new_entry = {}
            if "matcher" in entry:
                new_entry["matcher"] = entry["matcher"]
            new_entry["hooks"] = new_inner
            new_entries.append(new_entry)
        out[event] = new_entries
    return out


def render_codex_plugin_hooks(source: dict, command_rewriter=None) -> dict:
    """Render a Codex plugin ``hooks/hooks.json`` payload from source hooks."""
    return {"hooks": _build_codex_hooks_from_source(source, command_rewriter)}


def render_copilot_hook_file(
    source: dict,
    claude_event: str,
    script_name: str,
    *,
    renderer_cls,
    enforcing: bool = False,
) -> dict | None:
    """Extract the hook entries for `script_name` under `claude_event` from a
    Claude-format `hooks/hooks.json` payload (`source`, already
    `json.loads`-parsed) and render them into ONE Copilot
    `.github/hooks/*.json` file payload, in the AUTHORITATIVE on-disk shape
    (SCHEMA CORRECTED 113-05 — GitHub's own hooks reference, re-verified
    against the installed CLI 1.0.86-0's `copilot help` output this slice):

        {"version": 1, "hooks": {"<camelCaseEvent>": [<flat entry>, ...]}}

    where each entry is FLAT — `{matcher?, type: "command", bash,
    timeoutSec?}` — NOT Claude's nested `{matcher?, hooks: [{type, command,
    timeout}]}` shape 113-04 shipped by mistake (that shape is simply not
    what Copilot's loader reads; fixing it here makes the ALREADY-SHIPPED
    advisory hooks loadable too, not only the enforcing ones this slice
    adds). `bash` (not `command`) carries the invocation string — Unix-only,
    matching every other jig hook script; `timeout` (Claude's key) becomes
    `timeoutSec` (Copilot's).

    Returns `None` when no entry under `claude_event` references
    `script_name` — nothing to render (the caller skips writing a file for
    that hook). `async` hook metadata is dropped (Codex's own
    `_build_codex_hooks_from_source` already established this precedent;
    Copilot's schema, like Codex's, has no confirmed file-configurable-hook
    async concept). `matcher` and `command` are translated via
    `renderer_cls.copilot_hook_matcher` / `renderer_cls.rewrite_hook_command`
    — `renderer_cls` is a parameter (not a hardcoded
    `CopilotScaffoldRenderer` reference) so this function stays a pure
    source-to-dict render, testable without importing the builder.

    A single source entry may bundle several hooks under one shared matcher
    (jig's `Edit|Write|MultiEdit` PostToolUse entry bundles
    jig-post-edit-verify.sh, jig-boundary-change-warn.sh, and
    jig-entry-gate.sh together; its `Edit|Write|MultiEdit` PreToolUse sibling
    bundles jig-spec-gate.sh and jig-secret-scan.sh) — this function
    extracts only the hook(s) matching `script_name`, so two calls against
    the same shared entry (one per `script_name`) each produce their own
    single-hook file, matching this slice's per-script
    `.github/hooks/<script-stem>.json` emission.

    The rendered `bash` command routes through `renderer_cls.build_hook_command`
    (AC1's input-payload adapter + AC4's path rewrite), not the bare
    path-rewritten script — so the rendered hook's stdin gets translated
    from Copilot's camelCase shape before the (unmodified) jig script ever
    sees it. `enforcing=True` (113-05, NEW) forwards to
    `build_hook_command(..., enforcing=True)`, switching the adapter
    invocation from its advisory (always-exit-0) posture to one that
    preserves the target script's exit code — the mechanism a blocking gate
    (spec-gate, secret-scan) needs to keep its teeth under Copilot."""
    entries = (source.get("hooks") or {}).get(claude_event) or []
    flat_entries: list = []
    for entry in entries:
        inner = [
            h
            for h in entry.get("hooks", [])
            if script_name in (h.get("command") or "")
        ]
        if not inner:
            continue
        matcher = None
        if "matcher" in entry:
            matcher = renderer_cls.copilot_hook_matcher(entry["matcher"])
        for h in inner:
            flat_entry: dict = {}
            if matcher is not None:
                flat_entry["matcher"] = matcher
            flat_entry["type"] = h.get("type", "command")
            command = h.get("command")
            if isinstance(command, str):
                flat_entry["bash"] = renderer_cls.build_hook_command(
                    claude_event, command, enforcing=enforcing
                )
            if "timeout" in h:
                flat_entry["timeoutSec"] = h["timeout"]
            flat_entries.append(flat_entry)

    if not flat_entries:
        return None
    copilot_event = renderer_cls.copilot_event_name(claude_event)
    return {"version": 1, "hooks": {copilot_event: flat_entries}}


def _build_jig_hook_entries(plugin: Path) -> dict:
    """Read `plugin/hooks/hooks.json` and produce a dict keyed by event name
    of hook entries with:
      - command paths rewritten to `${CLAUDE_PROJECT_DIR}/.claude/hooks/scripts/`
      - a `metadata: {managed_by_jig: true}` marker on every entry
      - matchers, timeouts, async flags, and inner shape carried over verbatim
    """
    source = json.loads((plugin / "hooks" / "hooks.json").read_text())
    out: dict = {}
    for event, entries in (source.get("hooks") or {}).items():
        new_entries = []
        for entry in entries:
            new_inner = []
            for h in entry.get("hooks", []):
                rewritten = dict(h)
                if "command" in rewritten:
                    rewritten["command"] = _rewrite_hook_command(rewritten["command"])
                new_inner.append(rewritten)
            new_entry = {}
            if "matcher" in entry:
                new_entry["matcher"] = entry["matcher"]
            new_entry["hooks"] = new_inner
            new_entry["metadata"] = dict(_JIG_HOOK_MARKER)
            new_entries.append(new_entry)
        out[event] = new_entries
    return out


def _merge_permissions_deny(existing_perms: dict | None) -> dict:
    """Slice 052-03 — merge jig's conservative `permissions.deny` defaults
    into a (possibly pre-existing) `permissions` block.

    Marker = SET-MEMBERSHIP. `permissions.deny` is a plain array of strings,
    so it cannot carry a per-entry `metadata.managed_by_jig` marker the way
    hook entries do. jig-ownership of a deny entry is therefore identified by
    membership in `_PERMISSIONS_DENY_DEFAULTS` — the faithful adaptation of
    the hooks block's metadata-marker mechanism for a string array (AC #2:
    "same jig-managed marker mechanism").

    Strategy: keep every existing deny entry that is NOT in jig's set (so
    user-added denies survive verbatim and in order), then append jig's full
    set. This is idempotent (re-running yields the same set, no duplicates)
    and never drops user entries. `allow`, `ask`, and any other
    `permissions.*` keys are preserved untouched — only `deny` is
    jig-managed. Returns a new dict; does not mutate `existing_perms`."""
    perms: dict = dict(existing_perms) if existing_perms else {}
    current_deny = list(perms.get("deny") or [])
    jig_set = set(_PERMISSIONS_DENY_DEFAULTS)
    user_deny = [d for d in current_deny if d not in jig_set]
    perms["deny"] = user_deny + list(_PERMISSIONS_DENY_DEFAULTS)
    return perms


def _merge_settings(existing: dict, jig_hooks: dict) -> dict:
    """Merge jig's hook registration into a (possibly pre-existing) settings
    dict. Strategy: append-with-marker.

    - Non-hook top-level fields pass through untouched.
    - Per event: keep all non-jig-managed entries verbatim; replace any
      jig-managed entries with the fresh set (idempotent re-run).
    - `permissions.deny` gains jig's conservative destructive-command
      defaults via `_merge_permissions_deny` (slice 052-03); `permissions`'s
      other keys (`allow` / `ask` / …) are preserved untouched. Because this
      function is on the shared copy path, BOTH greenfield `scaffold()` and
      `migrate copy-machinery` emit the deny defaults.
    - Returns a new dict; does not mutate `existing`."""
    merged: dict = dict(existing) if existing else {}
    hooks = dict(merged.get("hooks") or {})
    for event, fresh_entries in jig_hooks.items():
        current = hooks.get(event) or []
        survivors = [e for e in current if not _is_jig_managed(e)]
        hooks[event] = survivors + fresh_entries
    merged["hooks"] = hooks
    merged["permissions"] = _merge_permissions_deny(merged.get("permissions"))
    return merged


def _read_settings_json(settings_path: Path) -> dict:
    """Parse `settings.json` if present, else `{}`. Raises on invalid JSON
    rather than silently overwriting a user's file.

    One home for the message: `_write_permissions_deny_floor` and
    `_check_hooks_safety` both need this, and a duplicated error string drifts
    silently."""
    if not settings_path.is_file():
        return {}
    try:
        return json.loads(settings_path.read_text())
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"{settings_path} exists but is not valid JSON: {exc}"
        ) from exc


def _write_permissions_deny_floor(target: Path) -> None:
    """Slice 099-01 (ADR-0041 OQ1) — seed the `permissions.deny` security floor
    on the **plugin-mode** path.

    ADR-0013 part 3 puts the destructive-command guardrail in the *project's*
    `.claude/settings.json`, which a plugin cannot inject — so before 099-01
    made plugin mode the default, only `--in-repo` projects got it (it rides
    `_merge_settings` inside `_copy_hooks_and_register`). Flipping the default
    without this would have left the floor's one project-scoped part off by
    default in every new project.

    Deliberately **settings-only**: it writes `permissions.deny` and nothing
    else — no hooks block, no hook scripts, no skills. Plugin mode's whole
    point is that the machinery stays under the plugin root; this is the one
    datum that provably cannot live there.

    Consequences of being hooks-free:

    - It reuses `_merge_permissions_deny` (set-membership marker, user denies
      preserved in order, idempotent), NOT `_merge_settings` — the latter
      would materialize an empty `hooks` key that plugin mode has no business
      writing.
    - It does **not** run the `UnmanagedHooksError` check. That refusal
      protects third-party *hook* configuration from being clobbered; this
      write never touches `hooks`, so the hazard does not exist. Plugin mode
      therefore stays refusal-free, as slice 099-01's test contract requires.

    An existing `settings.json` that is not valid JSON still raises, rather
    than being silently overwritten."""
    settings_path = target / ".claude" / "settings.json"
    existing = _read_settings_json(settings_path)
    merged = dict(existing)
    merged["permissions"] = _merge_permissions_deny(merged.get("permissions"))
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(settings_path, json.dumps(merged, indent=2) + "\n")


def _check_hooks_safety(target: Path, *, force: bool = False) -> dict:
    """Inbox 2026-05-15 — extract the settings.json safety check so callers
    that orchestrate multiple copy steps (`copy_machinery`) can run it
    BEFORE any filesystem mutation, eliminating the partial-state-on-refuse
    rough edge spec 016-03 deviation §7 noted.

    Returns the parsed `existing` settings dict (empty if no settings.json
    is present). Raises `UnmanagedHooksError` if settings.json has hook
    entries but none carry the jig-managed marker and `force` is False.
    Raises `RuntimeError` if settings.json exists but is invalid JSON.
    """
    settings_path = target / ".claude" / "settings.json"
    existing = _read_settings_json(settings_path)
    if not existing:
        return existing
    existing_hooks = existing.get("hooks") or {}
    has_any_hook = any(
        (entries or []) for entries in existing_hooks.values()
    )
    has_jig_marker = any(
        _is_jig_managed(entry)
        for entries in existing_hooks.values()
        for entry in (entries or [])
    )
    if has_any_hook and not has_jig_marker and not force:
        raise UnmanagedHooksError(
            f"{settings_path} already has hooks but none carry the "
            "jig-managed marker — refusing to merge to avoid clobbering "
            "third-party hook configuration. Pass --force to append "
            "jig hooks alongside the existing entries, or remove the "
            "file and re-run."
        )
    return existing


def _copy_hooks_and_register(plugin: Path, target: Path, *,
                             force: bool = False) -> None:
    """Slice 016-02 — copy hook scripts + write/merge `.claude/settings.json`.

    - Copies every `plugin/hooks/scripts/jig-*.sh` to
      `target/.claude/hooks/scripts/`, preserving the executable bit (0o755).
    - Generates or merges `target/.claude/settings.json` with the jig
      hooks registered against project-relative paths (the set discovered
      by globbing `plugin/hooks/scripts/jig-*.sh`, not a hard-coded count).

    Refuses (`UnmanagedHooksError`) when a pre-existing settings.json has
    hook entries but none carry the jig marker, unless `force=True`. The
    safety check fires BEFORE any filesystem mutation so a refused scaffold
    leaves no partial state behind (no copied scripts, no created dirs).
    Originally introduced in slice 016-02; reordering landed as a 016-03
    follow-up after the reviewer flagged the partial-state rough edge."""
    src_scripts = plugin / "hooks" / "scripts"
    settings_path = target / ".claude" / "settings.json"

    # AC #4 (016-02) safety check — extracted to `_check_hooks_safety` so
    # callers that orchestrate multiple copy steps can run it BEFORE any
    # mutation. Inside this function, the check still runs first.
    existing = _check_hooks_safety(target, force=force)

    # Safety check passed (or settings.json doesn't exist). Now mutate.
    dst_scripts = target / ".claude" / "hooks" / "scripts"
    dst_scripts.mkdir(parents=True, exist_ok=True)
    if src_scripts.is_dir():
        for script in sorted(src_scripts.glob("jig-*.sh")):
            dst = dst_scripts / script.name
            dst.write_bytes(script.read_bytes())
            # AC #5 — executable bit set. We don't trust the umask; pin to
            # 0o755 explicitly so the scaffolded tree behaves identically
            # across umasks (e.g. 0o022 vs. 0o077).
            os.chmod(dst, 0o755)

        # Slice 026-01 — hooks/scripts/lib/ ships beside the .sh files
        # so jig-context-check.sh can import its helper after a scaffold
        # install. Copy .py files only (no __pycache__, no test_*.py —
        # the scaffolded install carries runtime modules, not tests).
        src_lib = src_scripts / "lib"
        if src_lib.is_dir():
            dst_lib = dst_scripts / "lib"
            dst_lib.mkdir(exist_ok=True)
            for py in sorted(src_lib.glob("*.py")):
                if py.name.startswith("test_"):
                    continue
                (dst_lib / py.name).write_bytes(py.read_bytes())

    jig_hooks = _build_jig_hook_entries(plugin)
    merged = _merge_settings(existing, jig_hooks)
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(settings_path, json.dumps(merged, indent=2) + "\n")


def _check_codex_hooks_safety(target: Path, *, force: bool = False) -> None:
    hooks_path = target / ".codex" / "hooks.json"
    if not hooks_path.is_file():
        return
    try:
        existing = json.loads(hooks_path.read_text())
    except json.JSONDecodeError as exc:
        raise RuntimeError(
            f"{hooks_path} exists but is not valid JSON: {exc}"
        ) from exc
    if force:
        return
    if _is_codex_hooks_jig_managed(existing):
        return
    raise UnmanagedHooksError(
        f"{hooks_path} already exists and is not jig-managed. Pass --force "
        "to replace it, or move/merge the file first."
    )


def _iter_codex_hook_commands(config: dict) -> list[str]:
    commands: list[str] = []
    for entries in (config.get("hooks") or {}).values():
        if not isinstance(entries, list):
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            for hook in entry.get("hooks") or []:
                if not isinstance(hook, dict):
                    continue
                command = hook.get("command")
                if isinstance(command, str):
                    commands.append(command)
    return commands


def _is_codex_hooks_jig_managed(config: dict) -> bool:
    """Return whether an existing `.codex/hooks.json` is safe to replace.

    Codex rejects unknown top-level fields in `.codex/hooks.json`, so scaffold
    mode cannot carry a top-level `metadata.managed_by_jig` marker. The
    compatibility-safe marker is the generated command shape: every command
    points at jig's project-local `.codex/hooks/scripts/jig-*.sh` dispatch
    path. Legacy RC files that already have the unsupported metadata marker
    still count as managed so a re-run can repair them.
    """
    if (config.get("metadata") or {}).get("managed_by_jig"):
        return True
    commands = _iter_codex_hook_commands(config)
    if not commands:
        return False
    return all(
        re.search(r"\.codex/hooks/scripts/jig-[A-Za-z0-9-]+\.sh\b", command)
        for command in commands
    )


def _build_codex_hook_entries(plugin: Path) -> dict:
    source = json.loads((plugin / "hooks" / "hooks.json").read_text())
    return _build_codex_hooks_from_source(
        source,
        command_rewriter=CodexScaffoldRenderer.rewrite_hook_command,
    )


def _copy_codex_hooks_and_register(plugin: Path, target: Path, *,
                                   force: bool = False) -> None:
    _check_codex_hooks_safety(target, force=force)
    src_scripts = plugin / "hooks" / "scripts"
    dst_scripts = target / ".codex" / "hooks" / "scripts"
    dst_scripts.mkdir(parents=True, exist_ok=True)
    if src_scripts.is_dir():
        for script in sorted(src_scripts.glob("jig-*.sh")):
            dst = dst_scripts / script.name
            atomic_write_text(
                dst,
                CodexScaffoldRenderer.rewrite_hook_script_body(script.read_text()),
            )
            os.chmod(dst, 0o755)
        src_lib = src_scripts / "lib"
        if src_lib.is_dir():
            dst_lib = dst_scripts / "lib"
            dst_lib.mkdir(exist_ok=True)
            for py in sorted(src_lib.glob("*.py")):
                if py.name.startswith("test_"):
                    continue
                atomic_write_text(
                    dst_lib / py.name,
                    CodexScaffoldRenderer.rewrite_hook_script_body(
                        py.read_text()
                    ),
                )

    source_hooks = plugin / "hooks" / "hooks.json"
    payload = {"hooks": _build_codex_hook_entries(plugin)}
    if source_hooks.is_file():
        raw_hooks = target / ".codex" / "hooks" / "hooks.json"
        raw_hooks.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(raw_hooks, json.dumps(payload, indent=2) + "\n")

    hooks_path = target / ".codex" / "hooks.json"
    hooks_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(hooks_path, json.dumps(payload, indent=2) + "\n")


def copy_codex_machinery(plugin: Path, target: Path, *,
                         force: bool = False,
                         installed_tiers: "list | None" = None) -> None:
    """Copy jig runtime machinery into target-local Codex paths."""
    _check_codex_hooks_safety(target, force=force)
    _copy_codex_templates(plugin, target)
    _copy_codex_skills(plugin, target, installed_tiers)
    _copy_codex_agents(plugin, target)
    _copy_codex_hooks_and_register(plugin, target, force=force)
    _write_gitignore_managed_blocks(target)


def install_codex_agents(plugin: Path, agents_dir: Path, *,
                         force: bool = False) -> list[Path]:
    """Install generated Codex custom-agent TOML files into `agents_dir`."""
    agents_src = plugin / "agents"
    if not agents_src.is_dir():
        raise FileNotFoundError(f"Agents source not found: {agents_src}")
    agents_dir = agents_dir.expanduser().resolve()
    payloads = [
        (
            CodexScaffoldRenderer.codex_agent_file_name(agent.name),
            CodexScaffoldRenderer.render_codex_agent_toml(agent),
        )
        for agent in sorted(agents_src.glob("*.md"))
    ]
    if not payloads:
        raise FileNotFoundError(f"No Codex agent sources found in {agents_src}")

    if agents_dir.exists() and not force:
        for name, text in payloads:
            dst = agents_dir / name
            if not dst.exists():
                continue
            existing = dst.read_text()
            if existing != text and not existing.startswith(
                CodexScaffoldRenderer.CODEX_AGENT_MANAGED_MARKER
            ):
                raise CodexAgentInstallConflictError(
                    f"{dst} exists and is not jig-managed. Pass --force to "
                    "replace it, or choose a different --codex-agents-dir."
                )

    agents_dir.mkdir(parents=True, exist_ok=True)
    installed: list[Path] = []
    for name, text in payloads:
        dst = agents_dir / name
        atomic_write_text(dst, text)
        installed.append(dst)
    return installed


def copy_machinery(plugin: Path, target: Path, *,
                   force: bool = False,
                   installed_tiers: "list | None" = None,
                   host: str = "claude",
                   docs_root: str = "docs") -> None:
    """Copy jig's runtime machinery into the target's host-local runtime.

    Public façade introduced by slice 021-01 so that `migrate.py
    copy-machinery` can reuse exactly the same logic `scaffold-init` uses
    when `--with-machinery` is in effect. Internally calls, in order:

      1. `_check_hooks_safety(target, force=force)` — pre-flight safety
         check (inbox 2026-05-15): ensures we refuse BEFORE any filesystem
         mutation when settings.json is unmanaged. Closes the partial-
         state-on-refuse gap noted in spec 016-03 deviation §7.
      2. `_copy_claude_templates(plugin, target)` — slice 095-01; the
         Claude mirror of `_copy_codex_templates`, so the copied record
         helpers' `parents[2]/templates/` fallback resolves.
      3. `_copy_skills_and_agents(plugin, target, installed_tiers)` —
         slice 016-01; tier-gated since slice 038-02.
      4. `_copy_hooks_and_register(plugin, target, force=force)` — slice
         016-02; the safety check inside this call is now redundant but
         kept so the function still works correctly when called directly.

    `installed_tiers` (slice 038-02) is forwarded to
    `_copy_skills_and_agents` to gate which skills are copied. `None`
    copies every tier — the standing "tiers unknown → copy-all" contract
    (e.g. a `migrate.py copy-machinery` run against a project with no
    `scaffold.json`). The greenfield `scaffold()` caller passes its
    `_select_tiers` result; `migrate.py copy-machinery` passes the tiers it
    resolves from / raises in the target manifest (slice 038-04).

    `host` defaults to `claude`, preserving the original `.claude/` output
    and settings merge. `host="codex"` routes through the Codex scaffold
    adapter and writes `.codex/` skills, agents, hook scripts, templates, and
    hook registration instead.

    Safety guarantees:
    - Executable bit pinned to 0o755 on copied hook scripts.
    - Marker-based merge in `.claude/settings.json` (replace-in-place by
      `metadata.managed_by_jig`, non-jig entries survive).
    - UnmanagedHooksError fires BEFORE any filesystem mutation, so a
      refused call leaves no partial state — including no copied
      skills/agents (this is the gap inbox 2026-05-15 closes).

    Slice 052-04 (ADR-0013): the security floor's `.gitignore` secret block
    is written here too, so `migrate copy-machinery` brings it to an
    existing jig project (the secret-scan hook + `permissions.deny` defaults
    already flow through `_copy_hooks_and_register` / `_merge_settings`).
    The write is ungated infra — never tier-scoped (AC2) — and idempotent,
    so the greenfield `scaffold()` caller can rely on it for the
    `--with-machinery` path and only writes the floor itself on the
    `--plugin-only` branch (where `copy_machinery` is not called)."""
    if host == "codex":
        copy_codex_machinery(
            plugin, target, force=force, installed_tiers=installed_tiers,
        )
        return
    if host == "copilot":
        raise ValueError(
            "Copilot in-repo machinery copy is not implemented yet; use plugin "
            "mode (the default) for GitHub Copilot CLI."
        )
    if host != "claude":
        raise ValueError(f"unsupported scaffold host: {host}")
    _check_hooks_safety(target, force=force)
    # Slice 095-01: templates ride the machinery copy (Codex parity), so a
    # scaffold-mode project can seed a record home / open an ADR with no
    # CLAUDE_PLUGIN_ROOT. Ungated infra — never tier-scoped: the record
    # helpers span tiers (memory-sync is Tier 0, adr-workflow Tier 1) and a
    # partial template tree would just be the same gap with a smaller blast
    # radius. Runs AFTER the safety check so a refusal still writes nothing.
    _copy_claude_templates(plugin, target)
    _copy_skills_and_agents(plugin, target, installed_tiers)
    _copy_hooks_and_register(plugin, target, force=force)
    _write_gitignore_managed_blocks(target)
    # Slice 106-01 (ADR-0051): scaffold the governance plane (CODEOWNERS + the
    # protected-path CI workflow + the governance doc). Dual-wired with the
    # plugin-only branch of `scaffold()`, mirroring the .gitignore blocks.
    _write_governance_plane(target, docs_root)
    # Spec 065-04: refresh the self-defining-vocabulary convention block into
    # the project's docs/workflow.md (the only path that reaches an EXISTING
    # project — copy-machinery does not otherwise touch docs/). Idempotent.
    _ensure_self_defining_convention_block(target, docs_root)
    # Spec 067-03: the reframe noticing-nudge practice rides the same forward-only
    # managed-block path, so it reaches existing projects on their next
    # copy-machinery run too. Idempotent.
    _ensure_reframe_practice_block(target, docs_root)


def _specs_dir_has_content(target: Path, docs_root: str = "docs") -> bool:
    """Greenfield guard for the seed reference spec (slice 048-05,
    Clarification Q1). True iff the configured specs dir already contains a
    user spec — i.e. any `*/spec.md` under it.

    The empty status board (`<docs_root>/specs/README.md`) that the generic doc
    copy emits is NOT spec content, so its presence does not block the
    seed. Only a `<spec-dir>/spec.md` counts. Erring toward "has content"
    is the safe side: a false positive merely skips the (optional) seed,
    while a false negative would overwrite a real user spec."""
    base = _scaffold_docs_base(target, docs_root)
    specs_dir = base / "specs"
    if not specs_dir.is_dir():
        return False
    for child in specs_dir.iterdir():
        if child.is_dir() and (child / "spec.md").is_file():
            return True
    return False


_GENESIS_SLUG = "adopt-jig"


def _resolve_genesis_dir(target: Path, docs_root: str = "docs"):
    """Name of the genesis spec directory the rendered pointers must link, or
    None (ADR-0067 decision 4 invariant, slice 121-01). Decided BEFORE the
    primers render. Greenfield-ness uses `_emit_seed_spec`'s predicate; an
    existing genesis uses `workflow.py retire-genesis`'s (slug + frontmatter):

      - greenfield (`_specs_dir_has_content` False) -> this run emits
        `000-adopt-jig`;
      - else `000-adopt-jig`, then the legacy `001-adopt-jig`, each
        recognised by slug + `skill: scaffold-init` frontmatter (never by
        int value) -> it;
      - else None (no genesis spec: render no pointer)."""
    if not _specs_dir_has_content(target, docs_root):
        return f"000-{_GENESIS_SLUG}"
    specs = _scaffold_docs_base(target, docs_root) / "specs"
    # Same predicate as `workflow.py retire-genesis` (slice 121-02): slug +
    # `skill: scaffold-init` frontmatter, so a user's own `000-`/`001-adopt-jig`
    # is never pointed at as the worked example.
    for n in ("000", "001"):
        spec_md = specs / f"{n}-{_GENESIS_SLUG}" / "spec.md"
        if spec_md.is_file():
            fields, _ = parse_frontmatter(spec_md.read_text(errors="replace"))
            if fields.get("skill") == "scaffold-init":
                return f"{n}-{_GENESIS_SLUG}"
    return None


def _genesis_pointer_substitutions(genesis_dir) -> dict:
    """`{{GENESIS_*}}` substitutions for the primers and adoption-readiness,
    expanding to the whole pointer line/item (or a pointer-free fallback)."""
    if genesis_dir:
        primer = (f"- [{genesis_dir}](docs/specs/{genesis_dir}/spec.md) - DONE "
                  "worked example to imitate; see "
                  "[docs/specs/README.md](docs/specs/README.md) for the "
                  "status board.")
        item = ("1. **Read the worked example** — your scaffold seeded a "
                "`DONE` reference\n   spec, "
                f"[{genesis_dir}](specs/{genesis_dir}/spec.md). Skim it to "
                "see the\n   shape of a finished slice, then check the\n"
                "   [status board](specs/README.md).")
    else:
        primer = ("- See [docs/specs/README.md](docs/specs/README.md) for the "
                  "status board.")
        item = ("1. **Read the status board** — check the\n"
                "   [status board](specs/README.md) and any `DONE` slice to "
                "see the\n   shape of a finished slice.")
    return {"GENESIS_PRIMER_LINE": primer, "GENESIS_READINESS_ITEM": item}


def _emit_seed_spec(template_root: Path, target: Path, subs: dict,
                    docs_root: str = "docs", host_rewrite=None) -> None:
    """Emit the worked-example reference spec (slice 048-05) into a
    greenfield `docs/specs/`:

      - `000-adopt-jig/spec.md` + `slice-01-bootstrap.md` (status: DONE) —
        the genesis spec (ADR-0067); no placeholder spec, so the project's
        own first spec is `001`,
      - a populated `docs/specs/README.md` status board.

    Greenfield-only (Clarification Q1): if `docs/specs/` already has spec
    content, the seed is skipped silently and never overwrites the user's
    work. The seed templates carry only the `{{PROJECT_NAME}}` substitution
    and never leak `${CLAUDE_PLUGIN_ROOT}` or source-checkout paths — they
    read correctly inside the target tree (coordinated with spec 046).

    They ARE host-flavoured, though (bug 015). Like every canonical jig
    template they are authored Claude-side and name `CLAUDE.md`; `host_rewrite`
    is the caller's host transform, and without it a Codex project's seed spec
    tells the reader to open a file only Claude projects have. Passed as
    `pre_render` — see `copy_template` for why the ordering matters."""
    if _specs_dir_has_content(target, docs_root):
        return
    seed_root = template_root / "docs" / "specs" / "seed"
    if not seed_root.is_dir():
        return
    base = _scaffold_docs_base(target, docs_root)
    specs_dst = base / "specs"
    # Slice 084-03: the seed status board carries `docs/specs/…` links; rewrite
    # them to the configured root (no-op for the default "docs").
    seed_rewrite = _make_layout_rewrite(docs_root)
    for src in sorted(seed_root.rglob("*.md.template")):
        rel = src.relative_to(seed_root)
        dst_name = rel.with_suffix("")  # strip .template, leaves .md
        # The seed's README.md.template overwrites the empty status board
        # emitted by the generic doc copy (step 2); the spec/slice files
        # land in their 000-adopt-jig subdir.
        dst = specs_dst / dst_name
        copy_template(src, dst, subs, post_render=seed_rewrite,
                      pre_render=host_rewrite)


# ---------- Slice 052-02: secret-ignore .gitignore floor (ADR-0013) ----------
# Marker-delimited block so a re-run REPLACES the block in place (idempotent,
# no duplicates) while any pre-existing user content is preserved. Kept a
# standalone function because slice 052-04 reuses it for `migrate
# copy-machinery`.
_GITIGNORE_BLOCK_BEGIN = "# >>> jig secret-ignore >>>"
_GITIGNORE_BLOCK_END = "# <<< jig secret-ignore <<<"

# Conservative high-confidence secret-file patterns (ADR-0013 part 1). These
# git-ignore the files that most often carry secrets so an accidental `git add`
# can't stage them. Not exhaustive by design — the floor, not the ceiling.
_GITIGNORE_SECRET_PATTERNS = (
    ".env",
    ".env.*",
    # Re-include the placeholder templates the floor *wants* committed: the
    # secret-scan hook tells users to "commit a placeholder in a *.example
    # file" and skips these suffixes when scanning, so `.env.*` above must
    # not ignore them. Git negations only take effect after the matching
    # ignore line, so these must follow `.env.*`.
    "!.env.example",
    "!.env.sample",
    "!.env.template",
    "!.env.dist",
    "*.pem",
    "*.key",
    "secrets/",
    "credentials/",
    # Local semantic-index activation state/telemetry (spec 080). Scoped
    # entries only: .jig/test-command and project opt-in state remain tracked.
    ".jig/semantic-index-claude-hook.json",
    ".jig/semantic-index-codex-hook.json",
    ".jig/semantic-index-events.jsonl",
    # Once-per-project servo-suggestion breadcrumb (slice 072-02) — local
    # "already suggested /servo:scaffold-init here" record; per-checkout, never
    # tracked (the explicit opt-out .jig/no-servo-hint is the tracked one).
    ".jig/servo-hint-shown",
)


def _render_gitignore_block() -> str:
    """The marker-delimited jig secret-ignore block, including a one-line
    honesty/intent comment. Trailing newline included."""
    lines = [
        _GITIGNORE_BLOCK_BEGIN,
        "# jig secret-prevention floor (ADR-0013) — git-ignore common secret",
        "# files so they can't be staged by accident. Edit above/below the",
        "# markers; this block is regenerated by jig and re-runs are idempotent.",
        *_GITIGNORE_SECRET_PATTERNS,
        _GITIGNORE_BLOCK_END,
    ]
    return "\n".join(lines) + "\n"


# ---------- Bug 028 (#107): runtime-state .gitignore block ----------
# jig's hooks/helpers write per-checkout runtime state under `.claude/` and
# `.jig/`. jig's OWN repo git-ignores these, but that knowledge never reached
# scaffolded projects (the scaffolder shipped only the secret block above), so
# every downstream project tracked jig's telemetry + per-checkout markers —
# churning every session and, for the per-checkout markers, colliding at
# merge/rebase time. A SEPARATE block from the secret floor: different rationale
# (not secrets, so a different ADR/comment), and users may opt out of one
# without the other.
_GITIGNORE_RUNTIME_BEGIN = "# >>> jig runtime state (do not track) >>>"
_GITIGNORE_RUNTIME_END = "# <<< jig runtime state <<<"

# Per-checkout / per-session runtime paths jig writes but must never track.
# Keep in sync with jig's own `.gitignore` (the `.candidates/` pattern is
# broader here on purpose: a scaffolded project may move its docs root). NOTE:
# the semantic-index and
# servo-hint runtime files already ride in `_GITIGNORE_SECRET_PATTERNS` above
# (spec 080 / slice 072-02) — do NOT duplicate them here.
_GITIGNORE_RUNTIME_PATTERNS = (
    # Hook telemetry + queues/locks, rewritten every session (local
    # observability only; read from the local checkout, never shared).
    ".claude/skill-usage.jsonl",
    ".claude/context-growth-read-events.jsonl",
    ".claude/scheduled_tasks.lock",
    # NOTE: the review-queue.json runtime file is deliberately NOT propagated.
    # It was a removed feature (spec 039 cleanup); jig keeps it in its OWN
    # `.gitignore` only as a defensive block against a stray file resurging in
    # the jig repo, and a guard test forbids any live code from referencing that
    # path literal. Scaffolded projects have no review-queue writer, so it would
    # be dead noise here. (Comment uses the bare filename to avoid the guard.)
    # Per-user local settings overlay — conventionally never shared.
    ".claude/settings.local.json",
    # Working-tree-local spec-attribution marker (slice 056-03): per-checkout,
    # must NOT travel across branches. File-scoped, NOT a blanket `.jig/` —
    # `.jig/test-command` IS tracked.
    ".jig/spec-ref",
    # Decision-capture runtime state (slice 083-07 / bug 011 option 4):
    # per-session in-flight stubs + the local suppression audit log.
    ".jig/decision-scratch/",
    ".jig/decision-suppressions.log",
    # Richer-skill candidate sidecars (bug 046): each one lists every skill
    # installed on the machine. `record-review` consumes it; a leftover one
    # must never be committed.
    "**/reviews/.candidates/",
)


def _render_gitignore_runtime_block() -> str:
    """The marker-delimited jig runtime-state block (bug 028, #107), including a
    one-line intent comment and the migration hint for already-tracked files.
    Trailing newline included."""
    lines = [
        _GITIGNORE_RUNTIME_BEGIN,
        "# jig runtime state (bug 028) — per-checkout telemetry, queues, and",
        "# spec/decision markers jig writes each session. Tracking them churns",
        "# every commit; per-checkout markers also collide at merge. Edit",
        "# above/below the markers; regenerated by jig, re-runs are idempotent.",
        "# Already tracking these? Untrack without deleting: git rm --cached <path>",
        *_GITIGNORE_RUNTIME_PATTERNS,
        _GITIGNORE_RUNTIME_END,
    ]
    return "\n".join(lines) + "\n"


def _upsert_marked_block(existing: str, begin: str, end: str, block: str) -> str:
    """Insert-or-replace a `begin`…`end` marker-delimited managed `block` in
    `existing` text, returning the new content (a pure string transform — the
    caller owns file I/O and the file-absent *create* branch, whose header
    differs per file).

    - Markers present (well-formed) → **replace** the delimited region in place
      (including the end-marker's trailing newline, if any), leaving content
      before/after untouched — so re-runs are idempotent.
    - Markers absent (or a begin without a matching end) → **append** the block,
      ensuring exactly one blank line separates prior content:
      ends with `"\\n\\n"` → add nothing; ends with `"\\n"` → add `"\\n"`;
      mid-line → add `"\\n\\n"`.

    ADR-0002 rule-of-three extraction: the identical marker-upsert mechanic was
    inline in the `.gitignore` secret block (052-02) and the
    self-defining-vocabulary block (065-04); the reframe-practice block (067-03)
    is the third caller, so the shared core lands here.
    """
    begin_at = existing.find(begin)
    if begin_at != -1:
        end_at = existing.find(end, begin_at)
        if end_at != -1:
            after = end_at + len(end)
            if after < len(existing) and existing[after] == "\n":
                after += 1
            return existing[:begin_at] + block + existing[after:]
        # Begin marker without a matching end — fall through and append a fresh,
        # well-formed block rather than corrupt the half-block.

    if existing.endswith("\n\n"):
        sep = ""
    elif existing.endswith("\n"):
        sep = "\n"
    else:
        sep = "\n\n"
    return existing + sep + block


def _write_gitignore_managed_blocks(target: Path) -> None:
    """Write or merge jig's marker-delimited managed `.gitignore` blocks into
    `target/.gitignore`: the secret-prevention floor (slice 052-02, ADR-0013)
    and the runtime-state block (bug 028, #107). One read + one atomic write;
    each block is independently upserted via `_upsert_marked_block` (replace
    in place if present, else append), so re-runs stay idempotent and any
    pre-existing user lines are preserved.

    - No existing `.gitignore` → create it with just the jig blocks (one blank
      line between them, no leading blank).
    - Existing `.gitignore` → upsert each block, preserving all other lines.

    Atomic write via `atomic_write_text`, consistent with the other scaffold
    writes."""
    gitignore = target / ".gitignore"
    managed = (
        (_GITIGNORE_BLOCK_BEGIN, _GITIGNORE_BLOCK_END, _render_gitignore_block()),
        (_GITIGNORE_RUNTIME_BEGIN, _GITIGNORE_RUNTIME_END,
         _render_gitignore_runtime_block()),
    )

    if not gitignore.exists():
        # Fresh file: concatenate the managed blocks with a single blank-line
        # separator and no leading blank (matches the pre-bug-028 write shape).
        content = "\n\n".join(block.rstrip("\n") for _, _, block in managed) + "\n"
        atomic_write_text(gitignore, content)
        return

    existing = gitignore.read_text()
    merged = existing
    for begin, end, block in managed:
        merged = _upsert_marked_block(merged, begin, end, block)
    if merged != existing:
        atomic_write_text(gitignore, merged)


def _write_governance_plane(target: Path, docs_root: str = "docs") -> None:
    """Write the scaffoldable half of the governance firewall (ADR-0051 /
    slice 106-01): `CODEOWNERS`, the `jig-governance` protected-path CI
    workflow, and the governance doc under the configured docs base.

    Dual-wired like `_write_gitignore_managed_blocks` — called on BOTH the
    with-machinery (`copy_machinery`) and plugin-only paths. Atomic writes with
    `mkdir` parents; idempotent (re-writing identical content is a no-op in
    effect) and non-clobbering of unrelated user files. The protected-glob set
    itself is `governance.PROTECTED_PATHS`, mirrored into
    `scaffold.json.protected_paths` by `_scaffold_manifest`."""
    codeowners = target / "CODEOWNERS"
    codeowners.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(codeowners, governance.render_codeowners())

    workflow = target / ".github" / "workflows" / "jig-governance.yml"
    workflow.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(workflow, governance.render_governance_workflow())

    base = _scaffold_docs_base(target, docs_root)
    doc = base / "governance.md"
    doc.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(doc, governance.render_governance_doc())


# --- Self-defining-vocabulary convention block (spec 065-04) --------------
#
# A marker-delimited managed block injected into a project's
# `docs/workflow.md`, mirroring the `.gitignore` secret-floor block above
# (ADR-0013 precedent: a managed block written by BOTH `scaffold()` and
# `copy_machinery()`). This is how the soft "self-defining vocabulary"
# authoring convention reaches a project — including an already-scaffolded
# one, on its next `copy-machinery` run (the live `docs/workflow.md` is not
# otherwise touched by copy-machinery). The block is HTML-comment delimited
# so the markers render invisibly in the doc.
_WORKFLOW_BLOCK_BEGIN = "<!-- >>> jig self-defining-vocabulary >>> -->"
_WORKFLOW_BLOCK_END = "<!-- <<< jig self-defining-vocabulary <<< -->"


def _render_self_defining_block() -> str:
    """Render the marker-delimited self-defining-vocabulary convention block
    (spec 065-04 AC1/AC4). Soft, forward-only, explicitly NOT a gate."""
    return "\n".join((
        _WORKFLOW_BLOCK_BEGIN,
        "## Self-defining vocabulary (authoring convention)",
        "",
        "**Soft, forward-only, not a gate.** When you author a spec or slice,",
        "expand each acronym on first use and link the term to the project",
        "glossary (`docs/memory/glossary.md`) or jig's lexicon, in plain words —",
        "so the *next* artifact is readable without a decoder ring. This stops",
        "the dense-jargon pile from growing; it does **not** retrofit existing",
        "specs, and **nothing lints or blocks a transition** on an undefined",
        "acronym (the barrier is lowered by convention, not enforced by a gate).",
        "",
        "On demand, `/jig:explain <term>` defines a single term and",
        "`/jig:explain <spec-or-adr-path>` walks a whole artifact through plain",
        "language — the back-catalogue escape hatch this convention complements.",
        _WORKFLOW_BLOCK_END,
        "",
    ))


def _ensure_self_defining_convention_block(target: Path,
                                           docs_root: str = "docs") -> None:
    """Create / append / replace-in-place the self-defining-vocabulary block in
    the project's `workflow.md` under the configured docs root (spec 065-04 AC3;
    layout-aware per slice 084-03). Idempotent and non-clobbering, mirroring
    `_write_gitignore_managed_blocks`:

    - No `docs/workflow.md` → create it (parents included) with a minimal
      header + the block.
    - Exists without the markers → APPEND the block (one blank-line separator),
      preserving every pre-existing line verbatim.
    - Exists WITH the markers → REPLACE the delimited region in place, leaving
      content before/after untouched (re-runs are no-ops once current).

    Called by both `scaffold()` (fresh projects) and `copy_machinery()`
    (existing projects' next copy-machinery / tier upgrade)."""
    base = _scaffold_docs_base(target, docs_root)
    workflow = base / "workflow.md"
    block = _render_self_defining_block()

    if not workflow.exists():
        workflow.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(workflow, "# Workflow\n\n" + block)
        return

    existing = workflow.read_text()
    merged = _upsert_marked_block(
        existing, _WORKFLOW_BLOCK_BEGIN, _WORKFLOW_BLOCK_END, block
    )
    if merged != existing:
        atomic_write_text(workflow, merged)


# --- Reframe-practice noticing nudge (spec 067-03) ------------------------
#
# A second marker-delimited managed block in `docs/workflow.md` (sibling of the
# self-defining block above), written by BOTH `scaffold()` and `copy_machinery()`
# so the soft "reframe before building on a new reference" practice reaches fresh
# AND already-scaffolded projects. Soft, forward-only, NOT a detector and NOT a
# gate (ADR-0024 §4 / ADR-0011 defense-in-depth). HTML-comment delimited.
_REFRAME_BLOCK_BEGIN = "<!-- >>> jig reframe-practice >>> -->"
_REFRAME_BLOCK_END = "<!-- <<< jig reframe-practice <<< -->"


def _render_reframe_practice_block() -> str:
    """Render the marker-delimited reframe noticing-nudge block (spec 067-03).
    Soft, best-effort, explicitly NOT a detector and NOT a gate."""
    return "\n".join((
        _REFRAME_BLOCK_BEGIN,
        "## Bringing in a new load-bearing reference",
        "",
        "**Soft, forward-only — a reminder, not a gate, not a detector.** When you",
        "bring a new **load-bearing reference** into the project — a design system, a",
        "vendor / API contract, a test-infrastructure choice, a compliance regime, a",
        "target platform, or a product-positioning / strategic-vision shift — run",
        "`/jig:reframe <reference>` **before building on it**.",
        "",
        "A new reference dropped into the repo otherwise enters as an inert file with",
        "no authority: the corpus keeps carrying the *old* premise and work patches at",
        "the edges. `/jig:reframe` re-baselines the corpus onto the new reference",
        "through one named operation — a keystone reframe-ADR (new reference",
        "authoritative, old premise superseded) + a re-baselining manifest — instead",
        "of edge-patching.",
        "",
        "This is **best-effort defense-in-depth, not a detector**: it reduces silent",
        "drift by making the reframe trigger a standing habit; it does **not**",
        "automatically detect that a reference moved — systematic detection is parked.",
        "jig recommends; the human acts.",
        _REFRAME_BLOCK_END,
        "",
    ))


def _ensure_reframe_practice_block(target: Path,
                                   docs_root: str = "docs") -> None:
    """Create / append / replace-in-place the reframe-practice block in the
    project's `workflow.md` under the configured docs root (spec 067-03;
    layout-aware per slice 084-03). Idempotent and non-clobbering, sharing the
    marker-upsert core with the self-defining + gitignore blocks
    (`_upsert_marked_block`, ADR-0002 rule-of-three).

    Called by both `scaffold()` (fresh projects) and `copy_machinery()`
    (existing projects' next copy-machinery / tier upgrade), mirroring
    `_ensure_self_defining_convention_block`."""
    base = _scaffold_docs_base(target, docs_root)
    workflow = base / "workflow.md"
    block = _render_reframe_practice_block()

    if not workflow.exists():
        workflow.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(workflow, "# Workflow\n\n" + block)
        return

    existing = workflow.read_text()
    merged = _upsert_marked_block(
        existing, _REFRAME_BLOCK_BEGIN, _REFRAME_BLOCK_END, block
    )
    if merged != existing:
        atomic_write_text(workflow, merged)


def _scaffold_docs_base(target: Path, docs_root: str) -> Path:
    """`<target>/<docs_root>` at scaffold time (collapsed to `<target>` for
    `"."`). A build-time mirror of `project_layout.docs_base`: the scaffold.json
    sentinel isn't on disk yet during render, so the already-validated
    `docs_root` string is threaded explicitly rather than read back (084-03)."""
    return target if docs_root == "." else target / docs_root


def _make_layout_rewrite(docs_root: str):
    """Return a text transform that rewrites `docs/<x>` artifact links to
    `<docs_root>/<x>` (collapsing to `<x>` under `"."`), or `None` for the
    default `docs` root (no-op). The negative lookbehind `(?<![\\w/])` anchors
    on a link/path boundary so `templates/docs/` or `subdocs/` are NOT
    rewritten — only standalone `docs/<x>` references (slice 084-03 AC3)."""
    if docs_root == "docs":
        return None
    repl = "" if docs_root == "." else docs_root + "/"
    pattern = re.compile(r"(?<![\w/])docs/")
    return lambda text: pattern.sub(repl, text)


def _compose_layout_rewrite(existing, docs_root: str):
    """Compose the layout rewrite with the machinery-path `existing` transform
    so the layout rewrite applies on BOTH the machinery path AND the plugin-only
    path (`existing is None`) — AC3. Default root → `existing` unchanged."""
    layout = _make_layout_rewrite(docs_root)
    if layout is None:
        return existing
    if existing is None:
        return layout
    return lambda text: layout(existing(text))


def _scaffold_manifest(
    template_root: Path,
    substitutions: dict,
    signals: Signals,
    installed_tiers: list,
    offered_tiers: list,
    *,
    hook_profile: str,
    with_machinery: bool,
    host: str,
    docs_root: str,
    overrides: "Overrides | None" = None,
) -> dict:
    """Build the canonical scaffold manifest without writing it.

    Greenfield scaffold and migrate-into-existing-layout must produce the same
    sentinel contract. Keeping assembly here prevents the adoption path from
    growing a second definition of scaffold metadata.
    """
    template = (template_root / "scaffold.json.template").read_text()
    manifest = json.loads(render(template, substitutions))
    manifest["installed_tiers"] = installed_tiers
    manifest["installed_skills"] = _enumerate_skills(installed_tiers)
    # Slice 106-01 (ADR-0051): the single source of truth for the protected-glob
    # set. A computed key (like installed_tiers), so it flows to both greenfield
    # scaffold and adoption_manifest without touching scaffold.json.template.
    manifest["protected_paths"] = list(governance.PROTECTED_PATHS)
    manifest["scaffold_signals"] = asdict(signals)
    manifest["hook_profile"] = hook_profile
    if offered_tiers:
        manifest["offered_tiers"] = offered_tiers
    if overrides is not None and overrides.runtime is not None:
        manifest["project_runtime"] = overrides.runtime
    manifest["scaffold_mode"] = "in-repo" if with_machinery else "plugin-only"
    manifest["host_renderer"] = host
    if docs_root != "docs":
        manifest["layout"] = {"docs_root": docs_root}
    return manifest


def adoption_manifest(
    target: Path,
    plugin: Path,
    *,
    docs_root: str,
    host: str,
) -> dict:
    """Build canonical plugin-only metadata for an existing jig corpus.

    This is compute-only. ``migrate.py adopt-layout`` owns corpus validation,
    dry-run behavior, and the atomic write; this function reuses scaffold's
    signal, tier, version, and manifest rules.
    """
    if host not in {"claude", "codex", "copilot"}:
        raise ValueError(f"unsupported scaffold host: {host}")
    docs_root = project_layout.validate_docs_root(docs_root)
    target = target.resolve()
    signals = detect_signals(target)
    installed_tiers, offered_tiers = _select_tiers(signals)
    substitutions = {
        "PROJECT_NAME": target.name,
        "JIG_VERSION": _read_plugin_version(plugin),
        "TIMESTAMP": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    return _scaffold_manifest(
        template_root_for_host(plugin, host),
        substitutions,
        signals,
        installed_tiers,
        offered_tiers,
        hook_profile=_hook_profile(signals),
        with_machinery=False,
        host=host,
        docs_root=docs_root,
    )


def scaffold(target: Path, plugin: Path, *, force: bool = False,
             overrides: Overrides | None = None,
             with_machinery: bool = False,
             host: str = "claude",
             docs_root: str = "docs") -> None:
    """Run the greenfield scaffold against `target`. Refuses to overwrite an
    already-scaffolded directory unless `force=True`. `overrides` carries the
    Q&A wizard answers from slice 001-05; None fields fall back to filesystem
    inference. Plugin templates live at `plugin/templates/`.

    When `with_machinery=True` (slice 016-01), also copies host-local runtime
    machinery into the target, rewriting SKILL.md path placeholders — the
    self-contained in-repo mode. The default is `False` (plugin mode: docs +
    primer only) as of slice 099-01 / ADR-0041, matching the CLI's `--in-repo`
    opt-in; it kept `True` between slices 016-03 and 099-01. The parameter
    default and the CLI default (`_build_parser`) are deliberately kept in
    step."""
    if host not in {"claude", "codex", "copilot"}:
        raise ValueError(f"unsupported scaffold host: {host}")

    # Slice 084-03: validate the configured docs root BEFORE any file write
    # (AC4 — an absolute / `..`-escaping `--docs-root` must leave no partial
    # scaffold). `validate_docs_root` returns the lexically-normalized value
    # (`"."`, `"docs"`, …) or raises LayoutError.
    docs_root = project_layout.validate_docs_root(docs_root)

    target = target.resolve()
    template_root = template_root_for_host(plugin, host)
    renderer: HostRenderer = renderer_for_host(host)(plugin, target, force=force)

    if not template_root.exists():
        raise FileNotFoundError(f"Template root not found: {template_root}")

    if (target / "scaffold.json").exists() and not force:
        raise AlreadyScaffoldedError(
            f"{target} is already scaffolded (scaffold.json present). "
            "Pass --force to overwrite."
        )

    # Slice 008-05: detect projects that look spec-driven without a
    # scaffold.json — route them to `/jig:migrate` instead of polluting
    # the tree. `scaffold.json`-check above takes precedence; this fires
    # only when scaffold.json is absent.
    #
    # Slice 032-02: skip this check when the target is a jig partial
    # state (CLAUDE.md with jig watermark + no scaffold.json) — that's a
    # crashed-mid-scaffold recovery, not a user's spec-driven project.
    # With `scaffold.json` now written LAST (the completion sentinel),
    # a crash leaves docs/* + CLAUDE.md but no scaffold.json; the next
    # run should re-attempt without `--force`.
    if not force and not _is_jig_partial_state(target):
        triggered, triggers = _looks_already_spec_driven(target)
        if triggered:
            triggers_list = "\n  - ".join(triggers)
            raise LooksAlreadySpecDrivenError(
                f"{target} looks already-spec-driven "
                f"({len(triggers)} migrate triggers detected, no "
                f"scaffold.json present):\n  - {triggers_list}\n\n"
                "Run `/jig:migrate` to adopt jig over the existing layout, "
                "or preview the plan first with:\n"
                f"    python3 ${{CLAUDE_PLUGIN_ROOT}}/skills/migrate/migrate.py "
                f"report {target}\n\n"
                "Pass --force to scaffold over the existing structure "
                "anyway (NOT recommended — overwrites docs).",
                triggers,
            )

    # Detect signals BEFORE writing any scaffold files — otherwise wizard-generated
    # docs would self-trigger detectors (e.g. *.prompt.md, copilot-instructions.md).
    signals = detect_signals(target)
    if overrides is not None:
        signals = overrides.apply_to(signals)
    installed_tiers, offered_tiers = _select_tiers(signals)
    hook_profile = _hook_profile(signals)

    project_name = target.name
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    # Slice 046-02: derive the version from the plugin manifest (single
    # source of truth) here — before the first file write below — so a
    # missing/malformed manifest fails fast and leaves no partial scaffold.
    jig_version = _read_plugin_version(plugin)
    subs = {
        "PROJECT_NAME": project_name,
        "JIG_VERSION": jig_version,
        "TIMESTAMP": timestamp,
        **renderer.phase_mode_substitutions(),
        # Slice 121-01: pointers follow the seed — resolved before the primers
        # render, with the same greenfield predicate the seed uses.
        **_genesis_pointer_substitutions(
            _resolve_genesis_dir(target, docs_root)),
    }

    # Slice 046-01: in scaffold (in-repo) mode the runtime machinery is
    # copied to `target/.claude/skills/jig-*`, so rendered docs must point
    # at THOSE paths, not `${CLAUDE_PLUGIN_ROOT}/skills/...` (the env var is
    # unset in a scaffolded project). Reuse the exact transform SKILL.md
    # bodies already get (`_rewrite_skill_md_paths`). In Claude `--plugin-only`
    # mode the machinery stays under the plugin root, so the plugin-root path
    # is correct and we pass no transform (None = leave docs verbatim). Codex
    # never has `CLAUDE_PLUGIN_ROOT`, so its docs always get Codex-native paths.
    # Bug 015: the host transform keeps its own name, because brief.md and the
    # seed spec need it applied PRE-substitution (see `copy_template`) while
    # everything else takes it composed with the layout rewrite, post-render.
    #
    # Slice 099-01 (ADR-0041 OQ3): Codex is mode-gated too. It always needs SOME
    # transform — its docs must never speak Claude — but *which* runtime root
    # they name depends on the mode, exactly as it does for Claude. Under
    # `--in-repo` the machinery is at `.codex/skills/…`; in plugin mode nothing
    # is copied, so docs name the installed plugin via `${PLUGIN_ROOT}`. Before
    # this gate the Codex rewrite was unconditional, so a Codex plugin-mode
    # project's AGENTS.md and docs/workflow.md cited a `.codex/skills/` tree the
    # scaffold never created.
    if host == "codex":
        host_rewrite = (
            CodexScaffoldRenderer.rewrite_skill_md_paths if with_machinery
            else CodexScaffoldRenderer.rewrite_doc_paths_plugin_mode
        )
    elif host == "copilot":
        host_rewrite = (
            CopilotScaffoldRenderer.rewrite_skill_md_paths if with_machinery
            else CopilotScaffoldRenderer.rewrite_doc_paths_plugin_mode
        )
    else:
        host_rewrite = _rewrite_skill_md_paths if with_machinery else None

    # Slice 084-03: layout-aware docs root. Emit the docs tree under
    # <target>/<docs_root> (collapsed to <target> for "."), and compose the
    # `docs/<x>` → `<docs_root>/<x>` link rewrite onto the machinery transform
    # so it applies on BOTH render paths. Default ("docs") is a no-op →
    # byte-identical output (AC1).
    docs_dst_base = _scaffold_docs_base(target, docs_root)
    doc_rewrite = _compose_layout_rewrite(host_rewrite, docs_root)

    # 1. Host primer from the top-level template.
    if host in ("codex", "copilot"):
        copy_template(
            template_root / "AGENTS.md.template",
            target / "AGENTS.md",
            subs,
            post_render=doc_rewrite,
        )
    else:
        copy_template(template_root / "CLAUDE.md.template", target / "CLAUDE.md",
                      subs, post_render=doc_rewrite)

    # 2. docs/ structure from templates/docs/*.md.template (recursive).
    # people.md is conditional — generated only when team is detected.
    # The seed reference spec (templates/docs/specs/seed/, slice 048-05) is
    # excluded here and emitted separately by `_emit_seed_spec` so the
    # greenfield-only guard (Clarification Q1) can gate it.
    docs_template_root = template_root / "docs"
    seed_root = docs_template_root / "specs" / "seed"
    for src in docs_template_root.rglob("*.md.template"):
        if seed_root in src.parents:
            continue
        rel = src.relative_to(docs_template_root)
        dst_name = rel.with_suffix("")  # strip .template, leaves .md
        if dst_name.name == "people.md" and not signals.is_team:
            continue
        dst = docs_dst_base / dst_name
        copy_template(src, dst, subs, post_render=doc_rewrite)

    # 2b. Slice 048-05: emit the seed reference spec (000-adopt-jig genesis
    # spec + populated status board, ADR-0067) into a greenfield
    # docs/specs/. Greenfield-only (Clarification Q1): skipped silently
    # when any spec already exists, so a migrate path / --force re-scaffold
    # never overwrites the user's work.
    _emit_seed_spec(template_root, target, subs, docs_root,
                    host_rewrite=host_rewrite)

    # 2c. Slice 050-01: an EXPLICIT `--solo` (overrides.is_team is False)
    # writes the tracked `.jig/no-people-md` opt-out marker so memory-sync's
    # team-recheck never re-nudges a deliberate solo project. Critically,
    # this fires ONLY on the explicit override — an *inferred* solo
    # (overrides absent, or is_team is None) must NOT write the marker, or a
    # solo-scaffolded project that later grows past one contributor would be
    # permanently suppressed (resolved OQ#3 — explicit-only).
    if overrides is not None and overrides.is_team is False:
        write_no_people_md_marker(target)

    # 3. Directories that should exist (even if empty for now)
    if host == "codex":
        (target / ".codex" / "hooks").mkdir(parents=True, exist_ok=True)
    elif host == "copilot":
        if with_machinery:
            (target / ".github" / "hooks").mkdir(parents=True, exist_ok=True)
    else:
        (target / ".claude" / "hooks").mkdir(parents=True, exist_ok=True)

    # 4. brief.md — human-readable summary of detection results
    # Bug 015: host-translate the TEMPLATE before rendering (see
    # `copy_template`). `_render_brief`'s own dynamic blocks are jig-authored
    # fixed strings with no host vocabulary, so nothing is lost by transforming
    # the template rather than the result.
    brief_template = (template_root / "brief.md.template").read_text()
    if host_rewrite is not None:
        brief_template = host_rewrite(brief_template)
    brief = _render_brief(brief_template, signals, installed_tiers, offered_tiers,
                          subs, docs_root)
    atomic_write_text(target / "brief.md", brief)

    # 5. Slice 016-01 + 016-02: copy skills/, agents/, hook scripts, and
    # write/merge host hook configuration when in-repo mode is selected
    # (`--in-repo`; the opt-in as of slice 099-01 / ADR-0041 — it was
    # default-on between slices 016-03 and 099-01). `force` propagates so --force also
    # overrides the unmanaged-hooks safety check (same escape hatch as
    # AlreadyScaffoldedError). Slice 021-01 lifted the two-call sequence
    # behind a public `copy_machinery()` façade so `migrate.py
    # copy-machinery` can reuse the exact same logic without depending
    # on the underscored helpers.
    #
    # Slice 032-02: machinery copy runs BEFORE scaffold.json so that an
    # UnmanagedHooksError refusal leaves no scaffold.json behind — the
    # next run treats the directory as un-scaffolded and re-attempts
    # without `--force`.
    if with_machinery:
        # Slice 038-02: gate the on-disk skill set to the same tiers the
        # manifest records (installed_skills is derived from these per
        # ADR-0007), so disk == manifest.
        #
        # Slice 052-04 + bug 028 (#107): copy_machinery now also writes the jig
        # managed .gitignore blocks (secret-ignore floor + runtime-state block),
        # so `migrate copy-machinery` brings them to already-scaffolded projects
        # too, which covers the --with-machinery path here. The --plugin-only
        # branch below writes them directly since copy_machinery isn't called.
        copy_machinery(plugin, target, force=force,
                       installed_tiers=installed_tiers, host=host,
                       docs_root=docs_root)
    else:
        # 5b. Slice 052-02 (ADR-0013) + bug 028 (#107): write/merge the jig
        # managed .gitignore blocks — the secret-ignore floor and the
        # runtime-state block — on the --plugin-only path (with-machinery gets
        # them via copy_machinery above — slice 052-04). Runs BEFORE the
        # scaffold.json completion sentinel so a crash before the manifest
        # leaves a re-runnable partial state. Idempotent + append-not-clobber,
        # so --force re-scaffold and a pre-existing user .gitignore are safe.
        _write_gitignore_managed_blocks(target)
        # 5c. Slice 099-01 (ADR-0041 OQ1): seed `permissions.deny` here too.
        # It is the ONE part of the ADR-0013 security floor that cannot be
        # served from the plugin root — it lives in the project's own
        # `.claude/settings.json`. In-repo mode gets it via `_merge_settings`
        # inside `copy_machinery`; without this branch, making plugin mode the
        # default would silently drop the destructive-command guardrail from
        # every new project. Claude-only: Codex has no `.claude/settings.json`
        # and no equivalent project-scoped permission surface.
        if host == "claude":
            _write_permissions_deny_floor(target)
        # Slice 106-01 (ADR-0051): governance plane on the plugin-only path
        # (with-machinery gets it via copy_machinery above). Host-agnostic —
        # CODEOWNERS + `.github/workflows/` are GitHub artifacts, not
        # host-runtime files.
        _write_governance_plane(target, docs_root)
        # Spec 065-04: --with-machinery gets the convention block via
        # copy_machinery above; the --plugin-only path writes it here (the
        # workflow.md template was already rendered earlier in scaffold()).
        _ensure_self_defining_convention_block(target, docs_root)
        # Spec 067-03: the reframe noticing-nudge practice, same plugin-only path.
        _ensure_reframe_practice_block(target, docs_root)

    # 6. scaffold.json install-state manifest — the COMPLETION SENTINEL
    # (slice 032-02). Written LAST so a crash before this point leaves
    # no scaffold.json; the next run treats the partial state as
    # un-scaffolded and re-attempts. scaffold.py is the single source of
    # truth for installed_tiers — the template carries a placeholder.
    manifest = _scaffold_manifest(
        template_root,
        subs,
        signals,
        installed_tiers,
        offered_tiers,
        hook_profile=hook_profile,
        with_machinery=with_machinery,
        host=host,
        docs_root=docs_root,
        overrides=overrides,
    )
    atomic_write_text(
        target / "scaffold.json",
        json.dumps(manifest, indent=2) + "\n",
    )


def _build_parser() -> argparse.ArgumentParser:
    """CLI surface for scaffold.py — used both by main() and tests."""
    p = argparse.ArgumentParser(
        prog="scaffold.py",
        description="jig scaffold-init — generate an AI-native dev workspace",
    )
    p.add_argument("target", nargs="?", help="target directory")
    p.add_argument(
        "--host", choices=("claude", "codex", "copilot"),
        default=default_host_for_scaffold_script(),
        help="host scaffold renderer to use (default: inferred from package, "
             "otherwise claude)",
    )
    p.add_argument(
        "--install-codex-agents", action="store_true",
        help="install jig's Codex custom-agent TOML files and exit",
    )
    p.add_argument(
        "--codex-agents-dir",
        default="~/.codex/agents",
        help="target directory for --install-codex-agents",
    )
    p.add_argument("--force", action="store_true",
                   help="overwrite an already-scaffolded directory")
    # Slice 099-01 (ADR-0041) flipped the default back to plugin mode,
    # reversing slice 016-03's in-repo default. The axis is one mutually
    # exclusive group over `with_machinery`:
    #   * default (no flag) → plugin mode: the repo stays lean and jig runs
    #     from the installed plugin.
    #   * --in-repo (aliases --with-machinery / --copy-machinery) → in-repo
    #     mode: copy jig's machinery into the target so the project is
    #     self-contained. The deliberate opt-in for CI, cloud agents, or
    #     teammates without jig installed.
    #   * --plugin-only → plugin mode explicitly (redundant with the default,
    #     kept for clarity and back-compat).
    machinery = p.add_mutually_exclusive_group()
    machinery.add_argument(
        "--in-repo", "--with-machinery", "--copy-machinery",
        dest="with_machinery",
        action="store_true", default=False,
        help="copy jig's machinery (skills/, agents/, hooks/, templates/, and a "
             "generated settings.json) into the target's host-local runtime so "
             "the project is self-contained and needs no installed plugin — the "
             "deliberate opt-in for CI, cloud agents, or teammates without jig. "
             "(--with-machinery / --copy-machinery are aliases.)",
    )
    machinery.add_argument(
        "--plugin-only", dest="with_machinery",
        action="store_false",
        help="explicitly select the default plugin mode: scaffold docs/, the "
             "host primer, the .gitignore secret floor, and (where the host has "
             "a project-scoped permission surface) the permissions.deny floor; "
             "leave skills/ and agents/ under the installed plugin runtime. "
             "Redundant with the default (kept for clarity and back-compat).",
    )
    p.add_argument("--runtime", default=None,
                   help="runtime/language answer from the Q&A wizard "
                        "(stored in scaffold.json.project_runtime)")
    p.add_argument(
        "--docs-root", dest="docs_root", default="docs",
        help="project-relative root for jig artifacts (default: docs). Use '.' "
             "for track-local adoption inside a larger repo — specs/decisions/"
             "memory land directly under the project dir instead of under docs/. "
             "Must be relative and stay within the project (absolute / '..' "
             "escapes are rejected).",
    )
    for flag_name, attr in [
        ("team", "is_team"),
        ("ci", "has_ci"),
        ("tests", "has_tests"),
        ("ai", "has_llm_agent_files"),
    ]:
        group = p.add_mutually_exclusive_group()
        if flag_name == "team":
            # --team / --solo (asymmetric)
            group.add_argument("--team", dest=attr, action="store_const", const=True,
                               help="force is_team=true (overrides git-author detection)")
            group.add_argument("--solo", dest=attr, action="store_const", const=False,
                               help="force is_team=false")
        elif flag_name == "ai":
            group.add_argument("--plans-ai", dest=attr, action="store_const", const=True,
                               help="force has_llm_agent_files=true (offers tier-2)")
            group.add_argument("--no-ai", dest=attr, action="store_const", const=False)
        else:
            group.add_argument(f"--has-{flag_name}", dest=attr,
                               action="store_const", const=True,
                               help=f"force has_{flag_name}=true")
            group.add_argument(f"--no-{flag_name}", dest=attr,
                               action="store_const", const=False)
    return p


def main(argv: list[str]) -> int:
    parser = _build_parser()
    try:
        ns = parser.parse_args(argv[1:])
    except SystemExit as exc:
        # argparse exits 2 on usage errors; bubble through
        return int(exc.code) if exc.code is not None else 2

    if ns.install_codex_agents:
        agents_dir = Path(ns.codex_agents_dir).expanduser()
        try:
            installed = install_codex_agents(
                plugin_root("codex"),
                agents_dir,
                force=ns.force,
            )
        except CodexAgentInstallConflictError as exc:
            sys.stderr.write(f"{exc}\n")
            return 3
        except Exception as exc:
            sys.stderr.write(f"codex agent install failed: {exc}\n")
            return 1
        print(f"installed {len(installed)} Codex agent(s) → {agents_dir}")
        return 0

    if not ns.target:
        parser.error("target is required unless --install-codex-agents is used")

    target = Path(ns.target).resolve()
    target.mkdir(parents=True, exist_ok=True)

    overrides = Overrides(
        is_team=ns.is_team,
        has_ci=ns.has_ci,
        has_tests=ns.has_tests,
        has_llm_agent_files=ns.has_llm_agent_files,
        runtime=ns.runtime,
    )

    # Slice 048-06: capture seed-eligibility BEFORE scaffold() writes the
    # seed. The worked-example seed (slice 048-05) is greenfield-only — it
    # is emitted only when docs/specs/ had no prior spec content. We sample
    # that condition now so the post-scaffold completion verification can
    # tell "seed missing because the scaffold dropped it" (a failure) apart
    # from "seed legitimately skipped because the project wasn't greenfield"
    # (not a failure).
    seed_expected = not _specs_dir_has_content(target, ns.docs_root)

    try:
        scaffold(target, plugin_root(ns.host), force=ns.force, overrides=overrides,
                 with_machinery=ns.with_machinery, host=ns.host,
                 docs_root=ns.docs_root)
    except AlreadyScaffoldedError as exc:
        sys.stderr.write(f"{exc}\n")
        return 3
    except LooksAlreadySpecDrivenError as exc:
        sys.stderr.write(f"{exc}\n")
        return 3
    except UnmanagedHooksError as exc:
        sys.stderr.write(f"{exc}\n")
        return 3
    except Exception as exc:
        sys.stderr.write(f"scaffold failed: {exc}\n")
        return 1

    print(f"scaffolded {target.name} → {target}")

    # Slice 099-01 (ADR-0041): name the scaffold mode and why, so the axis is
    # visible in the summary rather than a silent default. Emitted for both
    # hosts (before the Codex early return below).
    if ns.with_machinery:
        print(
            "mode: in-repo — jig's machinery was copied into the project, so it "
            "is self-contained and needs no installed plugin (chosen via "
            "--in-repo)."
        )
    else:
        # Printed unconditionally, so its wording must hold for EVERY
        # population — including the plugin-less shapes no detector catches.
        # It must not assert that a plugin IS installed: the scaffold cannot
        # know that, and for a plugin-less run such a claim is worse than
        # silence. This conditional wording is the residual's cheapest
        # mitigation — it needs no detection at all (ADR-0041 OQ2).
        print(
            "mode: plugin — the repo stays lean and jig runs from the jig "
            "plugin installed for your host (the default). If none is "
            "installed there, this project has jig's docs but not its "
            "runtime: install the plugin, or add the machinery with "
            "jig's `migrate.py copy-machinery <project-dir>` (re-running the "
            "scaffold needs "
            "--in-repo --force, since this directory is now scaffolded). "
            "--in-repo also suits CI, cloud agents, and teammates without jig "
            "installed."
        )
        # Slice 099-01 (ADR-0041 OQ2). Plugin mode is
        # only lean if a plugin is actually there; otherwise it is EMPTY, and
        # silently so — exit 0, and a summary claiming jig runs from the
        # installed plugin.
        #
        # Fire on POSITIVE detection of the clone-and-run shape, not on a
        # missing env var — see scaffolding_from_source_checkout for what it
        # does and does not cover.
        #
        # A set plugin-root variable suppresses the note. Well-grounded on
        # Claude; on Codex `PLUGIN_ROOT` is a generic name any unrelated export
        # could set, so a false negative is possible. Erring toward silence is
        # the wrong direction on this decision's own terms, and is tolerable
        # ONLY because the mode line above is unconditional and already names
        # the plugin-less case. If that line is ever made conditional, revisit
        # this suppression with it.
        #
        # Advisory, never fatal: it must not gate the exit code.
        plugin_driven = bool(os.environ.get(
            "CLAUDE_PLUGIN_ROOT" if ns.host == "claude" else "PLUGIN_ROOT"
        ))
        if not plugin_driven and scaffolding_from_source_checkout(
            plugin_root(ns.host)
        ):
            print(
                "note: this scaffold ran from a jig source checkout rather "
                "than an installed plugin, and no plugin host was driving it. "
                "If you do have the jig plugin installed for this host, "
                "nothing is wrong. If you don't, see the mode line above."
            )

    if ns.host in ("codex", "copilot"):
        return 0

    # Slice 048-06: run the scaffold-completion verification as the closing
    # report. Reuses verify_install.py's scaffold-mode checks (AC #2) — no
    # second definition of "a complete scaffold". A failed check makes the
    # exit status unmistakable (AC #4): we surface a non-zero exit so the
    # wizard never reports a silent partial scaffold as success.
    #
    # The verifier modules (verify_install + install_contract +
    # scaffold_contract) live under `scripts/`, which is dev-only EXCEPT for
    # the allowlisted runtime modules —
    # `install_contract.RELEASE_INCLUDE_SCRIPT_FILES` lists this verifier trio
    # and the release builder's `iter_release_files` enumerator ships them in
    # the plugin install (they were absent before, which crashed this
    # self-check on every packaged install). The import is still
    # guarded: if a future packaging regression drops them, the *scaffold has
    # already succeeded and printed* above — degrade to a one-line notice
    # rather than crashing on the closing report. A genuine verification
    # FAIL (verdict != 0) is NOT swallowed; only a missing verifier is.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    try:
        import verify_install  # noqa: E402
    except ImportError:
        print(
            "note: scaffold-completion self-check skipped "
            "(verifier not bundled in this install)"
        )
        return 0

    verdict = verify_install.run_completion_summary(
        target,
        with_machinery=ns.with_machinery,
        seed_expected=seed_expected,
        docs_root=ns.docs_root,
    )
    if verdict != 0:
        return 4
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
