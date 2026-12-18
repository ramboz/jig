"""
jig independent-review helper — slices 004-01 (review-helper) + 011-02
(subagent-type-fallback-upgrade) + 031-01 (pr-review-pass) + 031-02
(arch-review-trigger).

Builds the standardized reviewer-subagent prompt for any of: an
implementation review, a reconciliation review, a craft pr-review pass
(slice 031-01), or an on-demand arch-review pass (slice 031-02). The
helper does NOT spawn the subagent itself — Claude owns the Task
invocation. This script just makes the prompt consistent across 100+
invocations.

Slice 011-02 added the `subagent-type` subcommand: it inspects
`${CLAUDE_PLUGIN_ROOT}` and prints either `reviewer` (jig installed as a
plugin — real subagent reachable) or `general-purpose` (fallback). SKILL.md's
bash recipe uses it to pick the Task tool's `subagent_type` argument
deterministically.

Slice 031-01 added the `pr-review` subcommand: a craft-pass prompt that
mirrors `implementation` but evaluates *craft* (scope / blockers / nits /
strengths) rather than acceptance criteria, with SPECIFIC ISSUES entries
tagged `[blocker]`/`[nit]`/`[strength]` so the workflow can decide what
blocks vs. becomes a reconciliation-log entry.

Slice 031-02 added the `arch-review` subcommand: a third on-demand pass
that runs only when a slice's frontmatter declares `arch_review: true`
(queried via `workflow.py arch-review-needed`). It mirrors `pr-review` in
shape but swaps the bucket names to match `jig:arch-review`'s canonical
output (summary / strengths / concerns / open questions).

Skill dispatch for both craft passes is FILE-READ based, not router-based:
the craft/arch pass runs in a read-only `reviewer` subagent with no `Skill`
tool, so it cannot use Claude's skill router. Resolution is the 096-03 chain
(`_resolve_richer_for_pass`): config (`review.<category>_skill`, 096-01) WINS →
the validated `--richer-skill` pick over the printed candidate tiers (096-03) →
baseline. When a richer skill resolves the prompt hands the reviewer that
concrete path to read-and-apply, else it inlines jig's baseline buckets. (A live
probe showed the original prose-router dispatch was inert on the no-`Skill`-tool
subagent path; this promotes spec 031 Open-question-#1 option (b) from deferred
fallback.)

Usage:
    python3 review.py implementation <spec.md> <slice-fragment> <deliverable-path>...
    python3 review.py reconciliation <spec.md> <slice-fragment>
    python3 review.py pr-review     <spec.md> <slice-fragment> <deliverable-path>...
    python3 review.py arch-review   <spec.md> <slice-fragment> <deliverable-path>...
    python3 review.py design-review <spec.md> <slice-fragment> <deliverable-path>...
    python3 review.py frame-critique <spec.md> <slice-fragment> <deliverable-path>...
    python3 review.py code-health   <spec.md> <slice-fragment> <deliverable-path>...
                                    [--summary-file PATH]
    python3 review.py subagent-type
        {implementation|reconciliation|pr-review|arch-review|design-review|code-health}
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from _common import candidate_sidecar as _candidate_sidecar
from _common import project_layout
from _common import review_config as _review_config
from _common import review_evidence as _evidence
from _common import skill_discovery as _skill_discovery
from _common.atomic_io import atomic_write_text
from _common.parsing import SliceLookupError
from _common.parsing import load_slice as _load_slice_common
from _common.parsing import set_frontmatter_field as _set_frontmatter_field


class ReviewError(RuntimeError):
    """User-facing error; CLI exits 2."""


def find_slice_target(spec_path, slice_fragment: str) -> tuple[str, Path]:
    """Return `(label, path)` for the slice `slice_fragment` names.

    `label` is the full `## Slice` heading content (e.g.
    `001-01 — greenfield-scaffold`). `path` is the file that actually
    CONTAINS that slice: a sibling `slice-*.md` under the file-per-slice
    layout, or `spec_path` itself when the slice is a `## Slice` section
    inside the overview. Raises ReviewError on miss or ambiguity.

    Dual-read via `_common.parsing.load_slice` — the same loader
    `workflow.py` uses, so review prompts and lifecycle transitions agree on
    where a slice lives.

    Bug 019 (issue #134): this used to return the label alone. The loader had
    already resolved the location, and discarding it left every prompt builder
    with nothing to name but `spec_path` — the wrong file in exactly the
    layout `workflow.py new` emits, and the reviewer is told not to look
    beyond the files it is pointed at.
    """
    try:
        loc = _load_slice_common(spec_path, slice_fragment)
    except SliceLookupError as e:
        raise ReviewError(str(e)) from e
    return loc.label, Path(loc.path)


def find_slice_label(spec_path, slice_fragment: str) -> str:
    """Return the full label of the slice whose `## Slice` heading contains
    `slice_fragment`. Thin wrapper over `find_slice_target` for callers that
    need the label but not the location — currently `record_review`, which
    writes the label into the verdict file's frontmatter."""
    return find_slice_target(spec_path, slice_fragment)[0]


def _slice_source(spec_path, slice_path=None) -> tuple[str, str]:
    """Return `(noun, phrase)` naming the file a reviewer must OPEN to read
    the slice — the `## What to read` entry every spec+slice builder shares.

    - Embedded layout (or no distinct slice file, e.g. the ADR
      `frame-critique` target): `("The spec", "`<spec>`")`.
    - File-per-slice: `("The slice", "`<slice>` (spec overview: `<spec>`)")` —
      the slice file first, because that is the file to read; the overview
      trails as context.

    Rendered in ONE place so the two layouts cannot drift apart builder by
    builder — the drift that produced bug 019.
    """
    spec_path = Path(spec_path)
    slice_path = spec_path if slice_path is None else Path(slice_path)
    if slice_path == spec_path:
        return "The spec", f"`{spec_path}`"
    return "The slice", f"`{slice_path}` (spec overview: `{spec_path}`)"


# -------- Prompt templates --------

_PREAMBLE = (
    "You are an independent reviewer. You are seeing this work for the first "
    "time. You have not previously discussed this task with anyone — evaluate "
    "only what is in the files."
)

_PROHIBITIONS = """\
## What you must NOT do

- Do not refer to any prior reasoning or discussion about this task.
- Do not assume context that is not in the files you have been pointed at.
- Do not soften feedback to match what you think the implementer intended.
- Do not modify any files — you have read-only access.
- Do not write to `docs/memory/`. Defining the glossary, capturing learnings,
  or modifying the hot cache are jobs for `memory-sync`, not the reviewer.
"""

# Spec 122-02: the arch pass may read ITS OWN previous round from disk. These
# replace `_PREAMBLE` / the first `_PROHIBITIONS` bullet only when such a record
# exists; every other pass, and a first arch round, keep the standard text.
_ROUND_PREAMBLE = (
    "You are an independent reviewer. You have not discussed this task with "
    "anyone — evaluate only what is in the files. Earlier review rounds of "
    "this slice exist only as files on disk."
)
_ROUND_PROHIBITIONS = _PROHIBITIONS.replace(
    "- Do not refer to any prior reasoning or discussion about this task.\n",
    "- Do not refer to any prior conversation about this task or to the\n"
    "  implementer's reasoning. The one exception is the previous arch record\n"
    "  named under \"Previous round\" below: it is evidence on disk, read\n"
    "  after your own review.\n",
)

_ROUND_LINE_BLOCK = """\
## Round line

End `REASONING` with one line:
`round: N · open: <ids or none> · searched: <anchors or none>`.
`N` is this round's number (1 unless a \"Previous round\" section names a
previous record).
An id is a short stable name for a finding — what is wrong and the path it
anchors to, no line number — so a later round can match it."""


def _previous_arch_record(spec_path, slice_label: str) -> "Path | None":
    """The slice's previous arch verdict record, if one exists on disk
    (ADR-0014 §1 path). None for a first round or an embedded slice."""
    try:
        path = _evidence.evidence_path(spec_path, slice_label, "arch")
    except _evidence.EvidenceError:
        return None
    return path if path.is_file() else None


def _previous_round_block(record: Path) -> str:
    return f"""## Previous round (read after your own review)

This slice was reviewed before. The previous arch record is `{record}`.
Only after you have reviewed the current deliverables above, read that
record and give each of its findings a status — resolved, still open, or
withdrawn (say why) — in your REASONING or SPECIFIC ISSUES. Keep an
earlier finding's id while it is still open. Its last `REASONING` line
reads `round: N · open: <ids> · searched: <anchors>`; your round is N+1
(with no such line, the previous round was round 1). The record is
evidence on disk, not the implementer's reasoning.
"""


_OUTPUT_FORMAT = """\
## Output (required — do not deviate)

```
VERDICT: pass | fail | needs-changes

REASONING:
<2-4 sentences>

SPECIFIC ISSUES:
- <file:line> — <description>
(omit section if none)

RECONCILIATION NOTES:
<deviations the implementer should record in the deviation log>
```

Be terse but specific. Cite file:line when flagging issues."""


# Slice 087-01: narrow-first, deliverable-anchored investigation discipline.
# Included by the CODE-review builders (implementation / pr-review / bug-review
# / arch-review / code-health) — where the read-only reviewer navigates a code
# deliverable — and deliberately WITHHELD from the prose/framing builders
# (reconciliation / frame-critique / design-review), where there is no diff to
# anchor to and "grep before read / focused ranges" would be the wrong instinct.
# Task-shaped guidance, not blanket: a general toolset gives the agent a
# repo-explorer's instincts (browse broad → read whole files → accumulate); the
# fix is to make the prompt tell it to investigate like a reviewer. Directly
# serves the context-cost thesis (specs 055/057: cost ≈ context × turns).
_INVESTIGATION = """\
## How to investigate (read efficiently)

Review like a reviewer, not a repo explorer. Anchor every step to the
deliverable under review and narrow before you read — broad browsing and
whole-file reads inflate cost without improving the review.

- Anchor to the deliverable. Start from the listed files and the change under
  review; treat them as the review surface. Reach into the wider repo only to
  answer a specific question the change raises.
- Locate before you read. Use Grep/Glob to find the exact symbol, call site,
  definition, or sibling test you need, then open only that.
- Batch discovery. Run the searches you know you need together, before opening
  files — not one search per read.
- Read focused ranges, not whole files, once a search has pointed you at the
  lines that matter. Widen only when the surrounding context is load-bearing.
- If a search returns nothing, retry with a simpler query before guessing at
  adjacent paths — a miss usually means the term is wrong, not the file.
"""


# -------- Contract-surface check (slice 022-02) --------

# Matches the H2 heading that the `/jig:vision-elicitation` skill writes
# when Section 13 (Contract surfaces — added by spec 022-02) is filled.
_CONTRACT_SURFACES_HEADING_RE = re.compile(
    r"(?m)^##\s+Contract\s+surfaces\s*$",
)

# Match a candidate "declared surface" bullet — the wizard writes lines
# like `- **HTTP API** (recommended artifact: OpenAPI 3.x at `openapi.yaml`)
# — …` under the `## Contract surfaces` H2. The regex finds the bold
# token; `_is_declared_surface_bullet` then filters out negation phrasings
# (e.g. `- **No external surfaces** — this is a library`) that a user
# might write in lieu of leaving the section skipped. A skipped section
# produces a `<!-- elicited: … / status: skipped -->` marker with no
# declared-surface bullet, so this gate stays quiet.
_DECLARED_SURFACE_BULLET_RE = re.compile(
    r"(?m)^-\s+\*\*([^*]+)\*\*",
)

# Negation tokens at the START of a bullet's bold text — these signal a
# user opting OUT in-bullet instead of via the marker. Treat as "not a
# real declaration." Lowercase-compared; trailing whitespace stripped.
_NEGATION_BOLD_PREFIXES = (
    "no ", "no external", "not ", "none", "n/a",
    "tbd", "skipped", "deferred", "not yet",
)


def _is_declared_surface_bullet(bold_text: str) -> bool:
    """True iff the bullet's bold token looks like a real surface
    declaration. Filters out negation phrasings that produce false
    positives (e.g. `- **No external surfaces** — this is a library`)."""
    bold = bold_text.strip().lower()
    return not any(bold.startswith(neg) for neg in _NEGATION_BOLD_PREFIXES)


def _find_project_root(spec_path: Path) -> Path | None:
    """Project root for `spec_path` — sentinel-anchored (ADR-0033 §5a).

    The nearest ancestor carrying `scaffold.json` wins (so a track-local
    subproject with `docs_root="."` resolves to the subproject, never an
    enclosing repo that happens to have `docs/architecture.md`). When NO
    sentinel is found, falls back to the legacy up-walk for a sibling
    `<docs_root>/architecture.md`; still None on miss (conservative — used so
    the reviewer-prompt conditional can read `architecture.md` for a
    `## Contract surfaces` declaration).
    """
    spec_path = Path(spec_path).resolve()
    # project_root_for requires the fallback to return a Path; use os.devnull
    # as the "no project root" marker, mapped back to None below.
    no_root = Path(os.devnull)

    def _legacy(p: Path) -> Path:
        for candidate in [Path(p).parent, *Path(p).parents]:
            if project_layout.architecture_path(candidate).is_file():
                return candidate
        return no_root

    root = project_layout.project_root_for(spec_path, fallback=_legacy)
    return None if root == no_root else root


def has_declared_contract_surfaces(project_root: Path) -> bool:
    """Return True iff `<project_root>/docs/architecture.md` has a
    `## Contract surfaces` section with at least one declared-surface
    bullet. Used to decide whether `build_*_prompt` should append the
    contract-surface evaluation hint.

    Conservative on every error mode (missing file, unreadable, no
    `## Contract surfaces` section, section present but empty / skipped):
    returns False. No reviewer-prompt noise when the project hasn't
    declared surfaces (per spec 022-02 AC #2's "no surfaces → no check"
    requirement).
    """
    arch_path = project_layout.architecture_path(project_root)
    try:
        text = arch_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return False
    heading_match = _CONTRACT_SURFACES_HEADING_RE.search(text)
    if not heading_match:
        return False
    # Bound the section: from end-of-heading to next `## ` (or EOF).
    section_start = heading_match.end()
    next_h2 = re.search(r"(?m)^##\s+", text[section_start:])
    section_body = (text[section_start:section_start + next_h2.start()]
                    if next_h2 else text[section_start:])
    # Require at least one non-negation bullet. A bullet whose bold token
    # starts with a negation prefix (e.g. "No external surfaces") is
    # treated as an in-bullet opt-out, not a declaration.
    for match in _DECLARED_SURFACE_BULLET_RE.finditer(section_body):
        if _is_declared_surface_bullet(match.group(1)):
            return True
    return False


def _contract_surface_check_block() -> str:
    """The conditional evaluation hint appended to both implementation and
    reconciliation prompts when the project has declared contract surfaces.

    Wording mirrors spec 022-02 AC #2: "slice touches a declared contract
    surface? artifact updated in the same change-set?" Phrased as a
    suggestion-not-blocker per the nudge-don't-mandate ethos (AC #4)."""
    return """\
- **Contract-surface check** (added by spec 022-02 because this project
  declared external contract surfaces in `docs/architecture.md`'s
  `## Contract surfaces` section): does this slice touch any of those
  declared surfaces (HTTP API / event bus / RPC / GraphQL / internal
  data shapes / config / CLI output)? If yes, is the corresponding
  artifact (`openapi.yaml` / `*.schema.json` / `*.proto` /
  `schema.graphql` / etc.) updated in the same change-set as the
  code change? Flag a *suggestion* not a *blocker* — the project may
  have a documented opt-out (ADR or in-section note)."""


# -------- Principles check (slice 024-01 — constitution-gate) --------


def _principles_check_block() -> str:
    """The UNCONDITIONAL evaluation hint appended to both implementation and
    reconciliation prompts. Unlike the contract-surface check (which gates
    on `has_declared_contract_surfaces`), principle adherence is universal
    — every slice review gets this fragment.

    Names principles 1 and 7 by their short-names so a reviewer can grep
    `docs/product-vision.md` § Design principles for the canonical text.
    Stays under 500 characters per prompt-size hygiene (same precedent
    as `_contract_surface_check_block()`)."""
    return """\
- **Principles check** (added by spec 024-01 — constitution-gate): verify
  this slice doesn't violate any of the seven design principles listed in
  `docs/product-vision.md` § Design principles — from principles 1 (hooks
  deterministic / skills judgment) through principles 7 (scaffolding beats
  renting). Flag violations as findings."""


# -------- Engineering-practices check (SDD process gaps) --------


def _practices_check_block() -> str:
    """UNCONDITIONAL evaluation hint covering four SDD process gaps that are
    easy to miss in AC-focused review. Tailored to jig's spec structure
    (`## Tasks`, `### Approach`, ADR pointer convention,
    `docs/inbox.md` / `docs/refinement-todo.md` debt-tracking files).

    Universal — every slice review gets this fragment. The reviewer
    self-gates on "not applicable" cases (e.g. no `## Tasks` section
    means the task-completeness check fires silently).

    Stays under ~900 characters per prompt-size hygiene (looser than the
    500-char principles bound — four sub-bullets need more room than one)."""
    return """\
- **Engineering-practices check**: four SDD process gaps to scan:
  1. **Task completeness** — if a `## Tasks` section exists, are
     unticked items paired with a deferral rationale (inbox link,
     follow-up slice)?
  2. **Approach alignment** — does the implementation follow the spec's
     stated technical approach, or is the deviation documented in the
     deviation log?
  3. **ADR signal** — for architecturally significant changes, is the
     decision recorded somewhere (existing ADR, new ADR, spec rationale)?
  4. **Tech-debt tracking** — new `TODO` / `FIXME` comments need a
     tracking entry (`docs/inbox.md`, `docs/refinement-todo.md`, issue
     link). Pre-existing debt on unmodified lines: out of scope.
  Tag findings with confidence (High / Medium); suppress Low."""


# -------- Test-quality snapshot (slice 043-04) --------


def _behavioral_verification_check_block() -> str:
    """Compliance-only judgment on optional contracts and runtime evidence."""
    return """\
- **Behavioral verification (when supplied)**: optional-section absence alone
  is not a blocker. For supplied behavioral rules or verification scenarios,
  check alignment with the owning ACs, actor/state outcomes, negative paths,
  and preserved behavior. IDs are trace links, not precedence; a demo is not
  authority to override an AC. Surface unresolved reference/rule conflicts.
  For runtime claims, compare expected and observed results per step, inspect
  evidence references and the exercised code revision plus dirty-change
  identity, and confirm applicability to the deliverable under review.
  `not-run` or `environment-error` is not a pass. If a required AC needs
  runtime proof and evidence is absent/unavailable, report it as unverified;
  do not demand a new runner or an optional scenario when existing tests suffice.
"""


# Default base branch for the merge-base computation. Hardcoded to `main`
# because it's jig's convention and the snapshot is best-effort — a
# project on a different default branch falls back to the graceful
# `_Test-quality snapshot unavailable: ..._` line.
_TEST_QUALITY_BASE_BRANCH = "main"


def _reconciliation_sweep_check_block() -> str:
    """UNCONDITIONAL reconciliation-review hint for the sweep manifest.

    The deterministic gate only checks that the `### Reconciliation sweep`
    subsection exists. This reviewer block judges artifact omissions and
    disposition quality without turning reconciliation into another
    implementation pass.
    """
    return (
        "- **Reconciliation sweep check**: read both the Deviation log and "
        "Reconciliation sweep subsections for this slice.\n"
        "  1. **Omissions** — cross-check the **Files this slice changed** "
        "list above: does\n"
        "     every changed path appear in the sweep, or a deliberate "
        "exclusion? Also\n"
        "     flag obvious drift-prone artifacts missing from the sweep — "
        "front-door docs,\n"
        "     primers/templates, inbox, refinement todo, memory, ADR index, "
        "or\n"
        "     generated status board.\n"
        "  2. **Disposition quality** — is each `updated`, `no-op`, or "
        "`deferred`\n"
        "     rationale credible? `deferred` entries should name an owner "
        "or trigger;\n"
        "     `no-op` claims should not conflict with the **Files this "
        "slice changed** list\n"
        "     above or with landed behavior."
    )


def _touched_files_block(spec_path: Path) -> str:
    """Deterministic list of the files this slice changed, embedded in the
    reconciliation prompt so the sweep's omission check runs on data rather
    than the implementer's recollection (issue #160).

    The reconciliation sweep already asks whether any drift-prone artifact is
    missing from the sweep table and whether `no-op` rows conflict with
    "touched files" — but the prompt never supplied that list. This block
    derives it the same way the test-quality snapshot does: merge-base against
    `main`, then `git diff --name-only`, best-effort.

    Every failure mode collapses to a single-line
    `- **Files this slice changed**: _unavailable (<reason>)._` fallback, so
    the prompt builder never crashes and the reviewer falls back to judgment.
    The list is capped so a large refactor can't bloat the prompt.
    """
    unavailable = (
        "- **Files this slice changed**: _unavailable ({reason})._ Fall back "
        "to judgment — check the sweep covers the artifacts the deviation "
        "log describes."
    )
    try:
        project_root = _find_project_root(spec_path)
        if project_root is None:
            spec_resolved = Path(spec_path).resolve()
            cwd = spec_resolved.parent if spec_resolved.parent.exists() else None
            if cwd is None:
                return unavailable.format(reason="merge-base not found")
        else:
            cwd = project_root

        mb = subprocess.run(
            ["git", "merge-base", _TEST_QUALITY_BASE_BRANCH, "HEAD"],
            cwd=str(cwd), capture_output=True, text=True, check=False,
        )
        if mb.returncode != 0 or not mb.stdout.strip():
            return unavailable.format(reason="merge-base not found")
        merge_base = mb.stdout.strip()

        diff = subprocess.run(
            ["git", "diff", "--name-only", f"{merge_base}...HEAD"],
            cwd=str(cwd), capture_output=True, text=True, check=False,
        )
        if diff.returncode != 0:
            return unavailable.format(reason="git diff failed")
        files = [ln.strip() for ln in diff.stdout.splitlines() if ln.strip()]
        if not files:
            return unavailable.format(reason="empty diff")

        cap = 50
        shown = files[:cap]
        listing = "\n".join(f"    - {f}" for f in shown)
        if len(files) > cap:
            listing += (
                f"\n    - …and {len(files) - cap} more "
                f"(`git diff --name-only {_TEST_QUALITY_BASE_BRANCH}...HEAD`)"
            )
        return (
            "- **Files this slice changed** (`git diff --name-only "
            f"{_TEST_QUALITY_BASE_BRANCH}...HEAD`) — each path below should be "
            "accounted for in the Reconciliation sweep (`updated` / `no-op` / "
            "`deferred`) or deliberately excluded; a changed file absent from "
            "the sweep is the omission this check exists to catch:\n"
            f"{listing}"
        )
    except Exception as exc:  # noqa: BLE001 — graceful degradation, mirror snapshot
        return unavailable.format(reason=f"helper error: {exc.__class__.__name__}")


def _test_quality_snapshot_block(spec_path: Path) -> str:
    """Compute the deterministic test-quality snapshot for the current
    slice and return a markdown block to embed in the implementation
    prompt (slice 043-04).

    Mechanics:
      1. Resolve the project root via `_find_project_root(spec_path)`. If
         the spec doesn't live in a project (no `docs/architecture.md`
         ancestor), fall back to `spec_path.parent`.
      2. Compute `git merge-base main HEAD` from the project root.
      3. `git diff <merge-base>...HEAD` → write to a tempfile.
      4. Invoke `quality.py --diff-file <tmp>` and embed the stdout in a
         markdown fenced YAML block.

    Failure modes (all collapse to a single-line `_Test-quality snapshot
    unavailable: <reason>._`):
      - merge-base not found (detached HEAD, no `main` ref, git absent)
      - empty diff (slice happens to touch nothing diffable)
      - quality.py exited non-zero
      - quality.py emitted `applicable: false`

    The block ends with the cite-or-stay-silent sentences (AC #2) so a
    reviewer reads them in context with the YAML."""
    try:
        project_root = _find_project_root(spec_path)
        if project_root is None:
            # Best-effort: a spec without `docs/architecture.md` may still
            # live inside a git repo. Use the spec's parent as the cwd.
            spec_resolved = Path(spec_path).resolve()
            cwd = spec_resolved.parent if spec_resolved.parent.exists() else None
            if cwd is None:
                return _test_quality_unavailable("merge-base not found")
        else:
            cwd = project_root

        # 1. merge-base main HEAD
        mb = subprocess.run(
            ["git", "merge-base", _TEST_QUALITY_BASE_BRANCH, "HEAD"],
            cwd=str(cwd), capture_output=True, text=True, check=False,
        )
        if mb.returncode != 0 or not mb.stdout.strip():
            return _test_quality_unavailable("merge-base not found")
        merge_base = mb.stdout.strip()

        # 2. diff <merge-base>...HEAD
        diff = subprocess.run(
            ["git", "diff", f"{merge_base}...HEAD"],
            cwd=str(cwd), capture_output=True, text=True, check=False,
        )
        if diff.returncode != 0:
            return _test_quality_unavailable("git diff failed")
        diff_text = diff.stdout
        if not diff_text.strip():
            return _test_quality_unavailable("empty diff")

        # 3. write to tempfile, invoke quality.py
        quality_py = Path(__file__).resolve().parent.parent / "tdd-loop" / "quality.py"
        if not quality_py.is_file():
            return _test_quality_unavailable("quality.py not found")

        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".diff", delete=False, encoding="utf-8",
        ) as tmp:
            tmp.write(diff_text)
            tmp_path = tmp.name
        try:
            qres = subprocess.run(
                [sys.executable, str(quality_py), "--diff-file", tmp_path],
                capture_output=True, text=True, check=False,
            )
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

        if qres.returncode != 0:
            return _test_quality_unavailable("quality.py exited non-zero")

        yaml_out = qres.stdout
        # If the snapshot says applicable: false, surface its reason inline.
        m = re.search(r"(?m)^\s*applicable:\s*(\w+)", yaml_out)
        if m and m.group(1).lower() == "false":
            reason_m = re.search(r"(?m)^\s*reason:\s*\"?([^\"\n]+)\"?", yaml_out)
            reason = reason_m.group(1).strip() if reason_m else "unknown"
            return _test_quality_unavailable(f"not applicable ({reason})")

        # 4. wrap in the markdown block (AC #1 + AC #2)
        return (
            "## Test-quality snapshot (deterministic)\n"
            "\n"
            "```yaml\n"
            f"{yaml_out.rstrip()}\n"
            "```\n"
            "\n"
            "When raising a test-quality finding, cite the fired signal by name.\n"
            "When all signals read false, do not invent test-quality concerns —\n"
            "absence of a signal is evidence of nothing-to-flag."
        )
    except Exception as exc:  # noqa: BLE001 — graceful degradation per AC #3
        return _test_quality_unavailable(f"helper error: {exc.__class__.__name__}")


def _test_quality_unavailable(reason: str) -> str:
    """Fallback single-line per AC #3 — the reviewer is told to proceed
    on judgment alone when the snapshot can't be built."""
    return f"_Test-quality snapshot unavailable: {reason}._"


def build_implementation_prompt(spec_path: Path, slice_label: str,
                                deliverables: list,
                                slice_path: Path | None = None) -> str:
    """Construct the standard implementation-review prompt.

    Slice 022-02 added a conditional contract-surface check: if the
    project's `docs/architecture.md` has a `## Contract surfaces`
    section with at least one declared surface, the Evaluate block
    grows an extra bullet asking the reviewer to flag missing artifact
    updates. Quiet when no surfaces are declared.

    Slice 024-01 added an UNCONDITIONAL principles-check block — every
    review (regardless of project state) gets a line asking the reviewer
    to verify the slice doesn't violate any of the seven principles in
    `docs/product-vision.md` § Design principles.

    `slice_path`: see `_slice_source` (bug 019).
    """
    slice_noun, slice_ref = _slice_source(spec_path, slice_path)
    deliverable_lines = "\n".join(f"   - `{d}`" for d in deliverables)
    # Slice 022-02: contract-surface bullet sits at the tail of the Evaluate
    # bullet list when the project declared surfaces.
    pre_snapshot_check = ""
    project_root = _find_project_root(spec_path)
    if project_root and has_declared_contract_surfaces(project_root):
        pre_snapshot_check = "\n" + _contract_surface_check_block()
    # Slice 043-04: deterministic test-quality snapshot. Lands BETWEEN
    # the Evaluate bullets and the principles/practices check blocks, as
    # its own H2. Append unconditionally — the helper degrades gracefully
    # (returns a single-line `_unavailable_` fallback) on every error mode.
    snapshot_block = _test_quality_snapshot_block(spec_path)
    # Slice 024-01: principles-check block (UNCONDITIONAL). Slice 043-04
    # repositioned this block to land AFTER the snapshot, per the
    # "between Evaluate and _principles_check_block" placement rule.
    post_snapshot_check = "\n" + _principles_check_block()
    # Engineering-practices check appended UNCONDITIONALLY — process
    # gaps (task completeness, approach alignment, ADR signal, tech-debt
    # tracking) are universal across slices.
    post_snapshot_check += "\n" + _practices_check_block()
    post_snapshot_check += "\n" + _behavioral_verification_check_block()
    return f"""{_PREAMBLE}

## Your job

Review the implementation of slice **{slice_label}** against its spec and
acceptance criteria.

## What to read (in this order)

1. {slice_noun} — {slice_ref}. **Focus on Slice {slice_label} only.** Other
   slices in the same spec (DONE or DRAFT) are out of scope; do not re-review them.
2. The slice's plan and tasks if present (in the same spec directory).
3. The deliverables:
{deliverable_lines}

{_INVESTIGATION}
{_PROHIBITIONS}
## Evaluate

For each acceptance criterion in slice {slice_label}, verify:
- Is it met by the deliverable?
- Are tests exercising the AC meaningfully (not just superficial assertions)?
- **Vacuous-test check** — for each test covering this AC, would it still pass
  if the feature under test were deleted? Flag any that would: a test that
  cannot fail proves nothing (issue #124 instance 2).
- Are there bugs (correctness, edge cases)?
- Any security or robustness concerns relevant to this change?{pre_snapshot_check}

{snapshot_block}

## Cross-cutting checks
{post_snapshot_check}

{_OUTPUT_FORMAT}
"""


# -------- Richer-skill detection (file-read dispatch) --------
#
# The craft (pr-review) and arch (arch-review) passes spawn a `reviewer`
# subagent whose tools are Read/Glob/Grep only — it has NO `Skill` tool, so
# it CANNOT route to a user-installed skill via Claude's skill router. A live
# probe (an actual `reviewer`-shaped subagent handed the real craft prompt)
# confirmed this: the subagent reports no skill-invocation capability at all,
# but CAN `Read` files under `~/.claude/`. So the original prose dispatch
# ("apply the most-specific SKILL.md the router resolves to") was inert on the
# subagent path — the reviewer just followed the baseline buckets inlined in
# this prompt and never reached a richer user skill.
#
# Fix: deterministically detect a richer user-installed skill on disk and hand
# the reviewer its concrete path to read-and-apply. This promotes spec 031
# Open-question-#1 option (b) ("filesystem-detect installed skills") from
# "fallback if (a) misroutes" now that (a) is shown to misroute here.
#
# Spec 096-03 (ADR-0040 D3) replaces the legacy user-scope exact-name lookup
# (`detect_richer_skill`, removed) with the full explicit-candidate chain:
#   1. config wins  — an explicit `review.<category>_skill` in scaffold.json
#      (096-01, the only path ADR-0040 can *guarantee*);
#   2. the orchestrator's `--richer-skill` PICK, validated against the printed
#      candidate tiers in the sidecar (096-03) — a pick must be a candidate that
#      was actually shown, and must resolve (096-02) to a non-baseline SKILL.md;
#   3. baseline otherwise.
# `_resolve_richer_for_pass` is the single resolver the three builders route
# through. An off-list / unresolvable / `none` pick falls back to baseline WITHOUT
# erroring the pass (a bad pick must not block review, ADR-0040 D3 / AC4).


def _check_pick(spec_path: Path, slice_label: str, pass_name: str,
                pick: str) -> "tuple[str | None, str | None]":
    """Validate the orchestrator's `--richer-skill <name>` PICK against the
    shown list (spec 096-03 AC4). Returns `(path, None)` when the pick applies,
    else `(None, reason)`. The single source for both the resolver and the
    stderr warning that keeps a dropped pick from passing silently (bug 045;
    ADR-0040 D3 "recording the rejection").

    A pick applies iff it is a candidate that was actually SHOWN (present in
    the sidecar's printed tiers) AND its recorded path still exists and is
    non-baseline. The path is taken from the SHOWN candidate's stored `path`,
    NOT re-resolved by name, so a skill whose frontmatter `name` diverges from
    its directory name does not silently miss. Conservative on every error."""
    try:
        sidecar = _candidate_sidecar.read_sidecar(
            spec_path, slice_label, pass_name)
    except (OSError, ValueError):
        sidecar = None
    if sidecar is None:
        return None, "no `candidates` list was shown for this slice and pass"
    match = next((c for c in sidecar.get("candidates") or []
                  if c.get("name") == pick), None)
    if match is None:
        return None, ("it is not in the `candidates` list shown for this "
                      "slice and pass")
    path = match.get("path")
    try:
        p = Path(path) if path else None
        if p is None or not p.is_file():
            return None, "its SKILL.md is no longer on disk"
        if _skill_discovery.is_jig_baseline_path(p):
            return None, "it is one of jig's own baseline skills"
    except (OSError, ValueError):
        return None, "its SKILL.md is no longer on disk"
    return str(p), None


def _validate_pick_against_sidecar(spec_path: Path, slice_label: str,
                                   pass_name: str, pick: str,
                                   project_root: "Path | None") -> "str | None":
    """The SKILL.md path the pick resolves to, or `None` (→ baseline): an
    off-list name, a vanished path or a baseline path all fall back without
    erroring the pass. See `_check_pick`. (`project_root` is unused now that
    the path comes from the sidecar; kept for signature stability.)"""
    del project_root
    return _check_pick(spec_path, slice_label, pass_name, pick)[0]


def _resolve_richer_for_pass(spec_path: Path, slice_label: str, category: str,
                             pass_name: str, richer_skill: "str | None",
                             non_interactive: bool) -> "str | None":
    """The single richer-skill resolver for a pass builder (spec 096-03 /
    ADR-0040 D3). Precedence: config (096-01) WINS → the validated `--richer-skill`
    pick (096-03) → baseline (`None`).

    A STRUCTURAL config mistake (`ReviewConfigError`) propagates — a mistyped
    config the user deliberately wrote must surface, not silently reproduce the
    original bug (AC2). Everything else (no config, `none`, off-list, unresolvable)
    degrades to baseline without erroring the pass."""
    project_root = _find_project_root(spec_path)
    if project_root is not None:
        configured = _review_config.configured_skill(project_root, category)
        if configured is not None:
            return configured
    if richer_skill and richer_skill.strip().lower() not in ("", "none"):
        return _validate_pick_against_sidecar(
            spec_path, slice_label, pass_name, richer_skill.strip(),
            project_root)
    return None


def _substrate_lines(spec_path: Path, slice_label: str, pass_name: str,
                     non_interactive: bool) -> str:
    """Derive the closed `substrate:` frontmatter block for a recorded verdict
    (spec 096-05 / ADR-0040 D3), or `""` when the pass is out of scope.

    **Scope (AC2):** only slice-keyed evidence for one of the three extensible
    categories gets a substrate. `record_review`'s bug (`--bug`) and ADR
    (`--adr`) paths call separate recorders that never invoke this, and the
    never-defer passes (compliance / reconciliation / frame-critique /
    design-review) don't map to a category — all of those get `""` (field
    absent = `n/a`, anomaly-ineligible).

    **Closed vocabulary, DERIVED from observable state** — never orchestrator
    -typed (the one exception is `non-interactive`, a caller declaration):
      - `config`  — `review.<category>_skill` present + resolvable. `applied_skill`
        is the PORTABLE configured identifier (never a `$HOME`-bearing path).
      - `shown`   — a `candidates` sidecar exists; records `applied_skill` (the
        recorded pick, `none`, or `unknown` when no pick was recorded — the
        cheapest-defection state, anomaly-eligible). A named pick that did
        not validate is recorded as `applied_skill: none` plus
        `rejected_pick: <name>` (bug 045). Also records the shown set's
        HIGH-CONFIDENCE tier as `shown_candidates`, with only a COUNT of the
        speculative tier (`shown_speculative_count`). The speculative tier is
        the machine's whole skill inventory; the anomaly never reads it, and a
        committed record must not carry it (bug 046). The sidecar
        is CONSUMED here (read + delete) so it never survives the cycle (AC9 /
        096-03), making a subsequent absence unambiguously `not-shown`.
        A sidecar wins over a `--non-interactive` declaration: it is evidence
        that candidates WERE shown, and a declaration must not overwrite it
        (bug 045 — that override recorded real selections as
        `non-interactive` and left their sidecars behind).
      - `non-interactive` — the caller declared no orchestrator (CI) and no
        sidecar exists.
      - `not-shown` — no config, no `--non-interactive`, no sidecar: the
        selection step did not run this cycle (the defect signal).

    Conservative: a malformed config (`ReviewConfigError`) or any error never
    fails the recording — it degrades toward the sidecar / not-shown branches."""
    category = _review_config.PASS_TO_CATEGORY.get(pass_name)
    if category is None:
        return ""  # n/a — never-defer / uncategorized pass
    project_root = _find_project_root(spec_path)
    # 1. config wins.
    if project_root is not None:
        try:
            if _review_config.configured_skill(project_root, category) is not None:
                identifier = _review_config.configured_value(
                    project_root, category)
                # `candidates` writes a sidecar even when config wins. Consume
                # it here too, so it never survives the cycle (AC9): a leftover
                # holds the machine's whole skill inventory (bug 046).
                _candidate_sidecar.consume(spec_path, slice_label, pass_name)
                return f"substrate: config\napplied_skill: {identifier}\n"
        except _review_config.ReviewConfigError:
            pass  # malformed config already surfaced at prompt-build time
    # 2. shown — a candidates sidecar exists; consume it into the record. This
    #    observable evidence outranks a --non-interactive declaration (bug 045).
    sidecar = _candidate_sidecar.consume(spec_path, slice_label, pass_name)
    if sidecar is not None:
        cands = [c for c in sidecar.get("candidates") or [] if c.get("name")]
        # Only the anomaly's reference class (high-confidence) is named; the
        # speculative tier is counted, never listed (bug 046).
        high = [f"{c['name']}:{c.get('tier')}" for c in cands
                if c.get("tier") == "high-confidence"]
        speculative = len(cands) - len(high)
        pick = sidecar.get("pick")
        applied = pick if pick else "unknown"  # no pick recorded → cheapest defection
        rejected = ""
        if (pick and pick.lower() not in ("none", "config")
                and not sidecar.get("applied_path")):
            # The pass fell back to the baseline (bug 045): the record says
            # so, and names the pick it rejected (ADR-0040 D3, "recording
            # the rejection"), rather than claiming the pick was applied.
            applied, rejected = "none", f"rejected_pick: {pick}\n"
        return (f"substrate: shown\napplied_skill: {applied}\n{rejected}"
                f"shown_candidates: [{', '.join(high)}]\n"
                f"shown_speculative_count: {speculative}\n")
    # 3. non-interactive (caller-declared, nothing shown; anomaly-ineligible).
    if non_interactive:
        return "substrate: non-interactive\n"
    # 4. not-shown — the defect signal.
    return "substrate: not-shown\napplied_skill: none\n"


# -------- pr-review prompt (slice 031-01) --------


_PR_REVIEW_OUTPUT_FORMAT = """\
## Output (required — do not deviate)

```
VERDICT: pass | fail | needs-changes

REASONING:
<2-4 sentences>

SPECIFIC ISSUES:
- [blocker][spec] <file:line> — <description>
- [nit][impl] <file:line> — <description>
- [strength][impl] <file:line> — <description>
(omit section if none; tag every entry with one of [blocker] / [nit] /
 [strength] so the workflow can decide what blocks vs. logs — AND with
 [spec] (an acceptance-criteria / spec-frame issue a smarter clarify pass
 could have prevented) or [impl] (an implementation-discipline issue —
 untested edge, brittle fixture, drift — clarify can't help with). The
 second tag is a self-classification for a future rule-of-three count;
 see docs/refinement-todo.md "Instrument the review→learnings→clarify
 loop before building it")

RECONCILIATION NOTES:
<nits and strengths that should land in the deviation log rather than
 block the REVIEWED transition>
```

Verdict rule (ADR-0014 §3): `pass` when no `[blocker]` entry remains —
nits and strengths go in RECONCILIATION NOTES and do not block;
`needs-changes` or `fail` when at least one entry is `[blocker]`. The
gate clears only on `pass`.

Be terse but specific. Cite file:line when flagging issues."""


def build_pr_review_prompt(spec_path: Path, slice_label: str,
                           deliverables: list, slice_path: Path | None = None,
                           *, richer_skill: "str | None" = None,
                           non_interactive: bool = False) -> str:
    """Construct the standard pr-review (craft pass) prompt.

    Slice 031-01: the orchestrator runs this pass AFTER the compliance
    pass (`build_implementation_prompt`) and BEFORE the REVIEWED
    transition. The pass produces the four canonical buckets the
    `jig:pr-review` skill emits — scope / blockers / nits / strengths —
    wrapped in the same VERDICT / REASONING / SPECIFIC ISSUES /
    RECONCILIATION NOTES envelope as the compliance pass so the workflow
    can consume one verdict shape regardless of which pass produced it.

    Dispatch is file-read based, not router-based. The craft pass runs in
    a read-only `reviewer` subagent with no `Skill` tool, so it cannot use
    Claude's skill router. Resolution is the 096-03 chain via
    `_resolve_richer_for_pass`: config (`review.pr_review_skill`, 096-01) WINS →
    the validated `--richer-skill` pick (096-03, must be a shown candidate that
    resolves non-baseline) → baseline. When a richer skill resolves, the prompt
    hands the reviewer that concrete path to read-and-apply (it supersedes the
    inlined baseline buckets). When none resolves, the prompt inlines jig's
    baseline buckets. Either way, findings are normalized into the shared verdict
    envelope below.

    NOTE: unlike `build_implementation_prompt` and
    `build_reconciliation_prompt`, this builder does NOT append
    `_principles_check_block()`. The craft pass is scoped to scope /
    blockers / nits / strengths only — constitution-adherence is the
    compliance pass's job (and is repeated on the reconciliation pass).
    Adding it here would duplicate work and conflict with the four-bucket
    framing the `jig:pr-review` skill description establishes.

    `slice_path`: see `_slice_source` (bug 019).
    """
    slice_noun, slice_ref = _slice_source(spec_path, slice_path)
    deliverable_lines = "\n".join(f"   - `{d}`" for d in deliverables)
    richer = _resolve_richer_for_pass(
        spec_path, slice_label, "pr_review", "craft",
        richer_skill, non_interactive)
    if richer:
        routing_para = (
            f"A richer `pr-review` skill is installed at `{richer}`.\n"
            "**Read that SKILL.md in full now — and any reference files it "
            "points to — then apply ITS review rubric as your craft pass.** It "
            "supersedes the baseline buckets below. Your tools are read-only; "
            "if you cannot read that path, fall back to the baseline. Whatever "
            "rubric you apply, normalize your findings into the required output "
            "envelope at the end of this prompt.\n\n"
            "For reference, the four canonical buckets jig's bundled "
            "`pr-review` SKILL.md baseline produces are:"
        )
    else:
        routing_para = (
            "Apply the craft concerns from jig's bundled `pr-review` SKILL.md "
            "baseline. Its four canonical output buckets are:"
        )
    return f"""{_PREAMBLE}

## Your job

You are running the **craft pass** (pr-review) on slice **{slice_label}**.
The compliance pass (jig:independent-review) has already evaluated the
slice against its acceptance criteria — that work is done, and you must
NOT re-evaluate it. Your job is to evaluate the *craft* of the
implementation: scope, blockers, nits, and strengths.

{routing_para}

1. **Scope** — what the change touches, what it does not touch.
2. **Blockers** — concrete must-fix items (correctness, security, missing
   tests for risky logic).
3. **Nits** — nice-to-haves and small polish items.
4. **Strengths** — patterns or choices worth repeating.

## What to read (in this order)

1. {slice_noun} — {slice_ref}. Read slice **{slice_label}** for context,
   but do NOT re-evaluate the acceptance criteria — that's the
   compliance pass's job.
2. The deliverables:
{deliverable_lines}
3. Any related files in the repo you need to verify whether the new
   code follows existing patterns (read-only).

{_INVESTIGATION}
{_PROHIBITIONS}
## Evaluate

- Does the implementation match the spec's stated scope?
- Are there correctness, security, or robustness concerns?
- Are tests exercising the change meaningfully?
- **Vacuous-test check** — for each test touching this change, would it still
  pass if the feature under test were deleted? Flag any that would: a test that
  cannot fail proves nothing (issue #124 instance 2).
- Are there nits worth flagging (naming, structure, idioms)?
- What does the change get right that's worth calling out?

{_PR_REVIEW_OUTPUT_FORMAT}
"""


# -------- bug-review prompt (spec 058-04) --------


def build_bug_review_prompt(bug_path: Path, deliverables: list) -> str:
    """Construct the bug-tailored review prompt for spec 058.

    This pass is the bug lifecycle's compliance analogue: it does not compare
    an implementation to slice ACs, it checks whether the fix honestly closes
    the recorded bug without hiding uncertainty or widening scope.
    """
    deliverable_lines = "\n".join(f"   - `{d}`" for d in deliverables)
    return f"""{_PREAMBLE}

## Your job

You are running the **bug-review** pass for bug record `{bug_path}`.
Evaluate whether the fix resolves the recorded bug honestly and narrowly.

## What to read (in this order)

1. The bug record — `{bug_path}`. Read the symptom, repro, evidence,
   hypotheses, root cause, fix class, regression test, proof, and learning.
2. The deliverables:
{deliverable_lines}
3. Any related files needed to verify the behavior and blast radius
   (read-only).

{_INVESTIGATION}
{_PROHIBITIONS}
## Evaluate

- root cause vs. symptom: does the fix address the documented root cause,
  or merely mask the observed symptom?
- regression test fails without the fix: is there evidence the named
  regression test would be red before the fix and green after it?
- blast radius: are nearby call paths, persisted data, public contracts,
  and edge cases considered for this bug's tier?
- repository closure (ADR-0037): read the `## Repository closure inventory`
  and `## Call-site closure` sections. Was equivalent/convergent logic
  actually searched — with a recorded protocol (terms tried, `git log`/`git
  blame`), not a bare "none found"? For a negative "no equivalent logic"
  claim, apply the ADR-0052 enumeration standard: an empty search is
  ungrounded until the record shows what closes the set, or honestly records
  the residual as an assumption *with* that protocol. Was relevant history
  inspected, and is the reuse-vs-duplicate decision explicit? Does the
  disposition account for every affected call site as changed, tested, or
  intentionally left alone — and did the fix miss a differently-named
  convergent path the inventory should have surfaced? The parser gate only
  checked these sections are present and non-vacuous; you judge whether the
  search was real and the closure honest.
- scope creep: does the change stay within the bug's fix class and avoid
  unrelated refactors or behavior changes? (Call-site closure is *accounting*
  for affected sites, not a mandate to widen the change — a site can be
  correctly left alone with a recorded reason.)
- workaround honesty: if `fix_class: workaround`, does the record state the
  remaining risk, owner/trigger for follow-up, and user-visible limits?

{_OUTPUT_FORMAT}
"""


# -------- arch-review prompt (slice 031-02) --------


def build_arch_review_prompt(spec_path: Path, slice_label: str,
                             deliverables: list, slice_path: Path | None = None,
                             *, richer_skill: "str | None" = None,
                             non_interactive: bool = False) -> str:
    """Construct the standard arch-review (architecture pass) prompt.

    Slice 031-02: the orchestrator runs this pass AFTER the compliance
    + craft passes, but ONLY when the slice's frontmatter declares
    `arch_review: true`. Unlike `pr-review` (which always fires), this
    pass is on-demand — slices that don't touch module boundaries or
    public contracts skip it.

    The pass produces the four canonical buckets the `jig:arch-review`
    skill emits — summary / strengths / concerns / open questions —
    wrapped in the same verdict envelope as the compliance + craft
    passes so the workflow can consume one verdict shape across all
    three passes.

    Same 096-03 resolution chain as `build_pr_review_prompt` via
    `_resolve_richer_for_pass`: config (`review.arch_review_skill`) WINS → the
    validated `--richer-skill` pick → baseline; hands the reviewer the resolved
    concrete path to read-and-apply when one is found, else inlines jig's
    baseline arch buckets.

    NOTE: like `build_pr_review_prompt`, this builder does NOT append
    `_principles_check_block()`. Constitution-adherence is checked in
    the compliance + reconciliation passes; the arch pass is scoped to
    architectural concerns only.

    `slice_path`: see `_slice_source` (bug 019).
    """
    slice_noun, slice_ref = _slice_source(spec_path, slice_path)
    deliverable_lines = "\n".join(f"   - `{d}`" for d in deliverables)
    previous = _previous_arch_record(spec_path, slice_label)
    preamble = _ROUND_PREAMBLE if previous else _PREAMBLE
    prohibitions = _ROUND_PROHIBITIONS if previous else _PROHIBITIONS
    previous_block = _previous_round_block(previous) + "\n" if previous else ""
    richer = _resolve_richer_for_pass(
        spec_path, slice_label, "arch_review", "arch",
        richer_skill, non_interactive)
    if richer:
        routing_para = (
            f"A richer `arch-review` skill is installed at `{richer}`.\n"
            "**Read that SKILL.md in full now — and any reference files it "
            "points to — then apply ITS review rubric as your arch pass.** It "
            "supersedes the baseline buckets below. Your tools are read-only; "
            "if you cannot read that path, fall back to the baseline. Whatever "
            "rubric you apply, normalize your findings into the required output "
            "envelope at the end of this prompt.\n\n"
            "For reference, the four canonical buckets jig's bundled "
            "`arch-review` SKILL.md baseline produces are:"
        )
    else:
        routing_para = (
            "Apply the architectural concerns from jig's bundled `arch-review` "
            "SKILL.md baseline. Its four canonical output buckets are:"
        )
    return f"""{preamble}

## Your job

You are running the **arch pass** (arch-review) on slice **{slice_label}**.
The slice declared `arch_review: true` in its frontmatter — meaning it
touches module boundaries, public contracts, or other
architecture-shaped concerns. The compliance pass
(jig:independent-review) and the craft pass (pr-review) have already
returned — that work is done, and you must NOT re-evaluate either. Your
job is to evaluate the *architecture*: does the change preserve module
boundaries, public contracts, and design coherence?

{routing_para}

1. **Summary** — what the change does architecturally and your overall
   assessment.
2. **Strengths** — specific architectural decisions or trade-offs the
   change gets right.
3. **Concerns** — risks, gaps, missing rationale, or unaddressed
   failure modes specific to this change.
4. **Open questions** — things you can't decide from the change alone;
   phrase as questions for the author.

## What to read (in this order)

1. {slice_noun} — {slice_ref}. Read slice **{slice_label}** for context,
   but do NOT re-evaluate the acceptance criteria — that's the
   compliance pass's job.
2. The deliverables:
{deliverable_lines}
3. The project's `docs/architecture.md` if present — verify the
   change is consistent with documented module boundaries and
   contract surfaces.
4. Any related files in the repo needed to understand how the change
   composes with existing architecture (read-only).

{_INVESTIGATION}
{prohibitions}
## Evaluate

- Does the change preserve module boundaries documented in
  `docs/architecture.md`?
- If public contracts are touched (HTTP API, event schemas, RPC,
  GraphQL, internal data shapes), are the corresponding artifacts
  updated in the same change-set?
- Are there architectural concerns the implementation doesn't
  address (failure modes, coupling, layering violations)?
- **Leanness / minimal viable architecture.** Would a *simpler
  architecture* satisfy the same acceptance criteria? Flag
  over-engineering, premature abstraction, and speculative generality —
  indirection, config knobs, or extension points with no current caller.
  Anchor "simpler" to still meeting the acceptance criteria
  (leaner-that-still-passes) — never stripping behavior the ACs require.
- What architectural decisions does the change get right?

## Decisions only a person can make

Some findings are not the implementer's to fix: a path that duplicates
existing work, effort past what the plan states, a slice tied to no goal
line, or a hard-to-reverse choice. Report each one with `VERDICT: fail`
and an entry of the form
`- [blocker][spec] <anchor> — ESCALATE: <decision> (options: A, B)`,
where the anchor is a file:line or the spec line the decision rests on.
The workflow then stops this slice and parks the decision for a person;
nobody tries to fix it.

{previous_block}{_ROUND_LINE_BLOCK}

{_PR_REVIEW_OUTPUT_FORMAT}
"""


# -------- code-health prompt (slice 060-05) --------


def build_code_health_review_prompt(spec_path: Path, slice_label: str,
                                    deliverables: list, summary: str,
                                    slice_path: Path | None = None, *,
                                    richer_skill: "str | None" = None,
                                    non_interactive: bool = False) -> str:
    """Construct the standard code-health-review prompt (slice 060-05).

    The on-demand code-health pass runs AFTER the compliance + craft (+
    arch) passes, but ONLY when the slice's frontmatter declares
    `code_health_review: true` (queried via
    `workflow.py code-health-review-needed`). It is gated, not always-on:
    ADR-0017 flags the per-slice review cost (specs 055/057
    context-cost discipline) and recommends gating it like arch-review.

    SPINE-RUNS-THE-TOOL / REVIEWER-JUDGES-THE-SUMMARY (AC2). The reviewer
    subagent is read-only (Read / Glob / Grep, NO Bash), so `health.py`
    is run by the orchestrator / CI and its tight summary is passed IN
    here as `summary` — never raw logs, never run by the subagent. The
    reviewer renders the judgment a *tool* cannot: is this duplication
    within the ADR-0002 inline-mirror budget? is this complexity inherent
    or fixable? are these lint findings worth blocking on?

    The pass produces the same VERDICT / REASONING / SPECIFIC ISSUES /
    RECONCILIATION NOTES envelope as the other passes, with each SPECIFIC
    ISSUES entry tagged `[blocker]` / `[nit]` / `[strength]` so the
    workflow can decide what blocks the REVIEWED transition vs. becomes a
    reconciliation-log item.

    NOTE: like `build_pr_review_prompt` / `build_arch_review_prompt`, this
    builder does NOT append `_principles_check_block()`. The code-health
    pass is scoped to the health-summary judgment only.

    Richer-skill dispatch via the 096-03 chain (`_resolve_richer_for_pass`):
    config (`review.code_health_skill`, 096-01 / ADR-0040 D1) WINS → the validated
    `--richer-skill` pick (096-03) → baseline. (Before 096-01 this builder had no
    richer dispatch — the ADR-0040 D1 decision makes `code_health` one of the
    three extensible categories.)

    `slice_path`: see `_slice_source` (bug 019).
    """
    slice_noun, slice_ref = _slice_source(spec_path, slice_path)
    deliverable_lines = "\n".join(f"   - `{d}`" for d in deliverables)
    summary_block = summary.rstrip() if summary and summary.strip() else \
        "_(no health.py summary was provided — judge on the deliverables " \
        "alone, and note the missing summary in your reasoning.)_"
    richer = _resolve_richer_for_pass(
        spec_path, slice_label, "code_health", "code-health",
        richer_skill, non_interactive)
    if richer:
        richer_para = (
            f"\n**A richer `code-health` reviewer is configured at `{richer}`.**"
            " Read that SKILL.md in full now — and any reference files it points"
            " to — then apply ITS rubric as your code-health pass, superseding"
            " the evaluation guidance below. Your tools are read-only; if you"
            " cannot read that path, fall back to the guidance below. Whatever"
            " rubric you apply, normalize your findings into the required output"
            " envelope at the end of this prompt.\n"
        )
    else:
        richer_para = ""
    return f"""{_PREAMBLE}

## Your job

You are running the **code-health pass** on slice **{slice_label}**. The
slice declared `code_health_review: true` in its frontmatter. The
compliance pass (jig:independent-review), the craft pass (pr-review), and
(if applicable) the arch pass have already returned — that work is done,
and you must NOT re-evaluate any of it. Your job is the judgment a static
tool *cannot* make about the change's code health.

**`health.py` has already been run by the orchestrator / CI — you are
read-only (no Bash) and must NOT try to run it.** Its tight summary is
provided below; judge THAT summary (and the deliverables), never raw logs.
{richer_para}
## health.py summary (run by the spine; judge this, do not re-run)

```
{summary_block}
```

## What to read (in this order)

1. {slice_noun} — {slice_ref}. Read slice **{slice_label}** for context,
   but do NOT re-evaluate the acceptance criteria — that's the
   compliance pass's job.
2. The deliverables:
{deliverable_lines}
3. Any related files in the repo you need to judge whether a flagged
   pattern is acceptable (read-only).

{_INVESTIGATION}
{_PROHIBITIONS}
## Evaluate (the judgment a tool can't)

- **Duplication** — is any reported duplication within the ADR-0002
  inline-mirror budget (two callers may mirror; a third triggers an
  extract), or is it genuine copy-paste that should be a shared helper?
- **Complexity** — is a flagged complex function *inherent* to the
  problem (and well-tested), or fixable bloat worth refactoring now?
- **Lint findings** — which findings are worth blocking on vs. nits, and
  are any false positives for this change's context?
- **Net direction** — does the change leave the codebase's health better,
  neutral, or worse?

Tag every SPECIFIC ISSUES entry with one of `[blocker]` / `[nit]` /
`[strength]`: `[blocker]` entries block the REVIEWED transition;
`[nit]`/`[strength]` entries become reconciliation-log items.

{_PR_REVIEW_OUTPUT_FORMAT}
"""


# -------- frame-critique prompt (slice 064-03 / ADR-0020) --------


_FRAME_CRITIQUE_OUTPUT_FORMAT = """\
## Output (required — do not deviate)

```
VERDICT: pass | fail | needs-changes

REASONING:
<2-4 sentences: name the single highest-risk load-bearing assumption and
 your overall assessment of how exposed the frame is>

SPECIFIC ISSUES:
- <the load-bearing assumption, stated plainly> — <a concrete, specific
  argument for why it could be wrong, and what breaks downstream if it is>
(state ONE primary assumption; add secondary ones only if genuinely
 load-bearing — do not pad)
```

Be terse but specific. A `pass` here means the frame survives your
strongest attack — NOT that it conforms to anything. (No
reconciliation-notes section: this pass runs pre-implementation, before
there is any implementation to reconcile.)"""


def build_frame_critique_prompt(spec_path: Path, slice_label: str,
                                deliverables: list,
                                slice_path: Path | None = None) -> str:
    """Construct the adversarial frame-critique prompt (slice 064-03 / ADR-0020).

    UNLIKE every other review pass, this one gates the **pre-implementation**
    READY_FOR_REVIEW stage (on the spec/ADR itself), where cost-of-error is
    lowest — there is no implementation yet to conform to. It runs only when
    the artifact declares `frame_review: true` (the derived trigger of slice
    064-04: set when grounding leaves ≥1 unverified load-bearing assumption).

    The reviewer's *only* job is ADVERSARIAL: find the single load-bearing
    assumption in the spec/ADR most likely to be wrong and argue concretely
    why — explicitly NOT a conformance check, NOT "does the implementation
    match the spec." It hunts the FRAME, before any code exists. The
    independence (rung-1 per ADR-0020 OQ4) comes from the fresh-context
    subagent forcing a different stance than the author held.

    MODEL POLICY (ADR-0020 Consequences / OQ4): this pass runs
    **equal-or-stronger** than the artifact's author and must **NEVER be
    downgraded for cost**. A weaker model can't out-think the frame it's
    attacking, so the one pass whose value IS adversarial depth is the one
    pass that must not be cheapened. 064-03 ships rung-1 (fresh-context
    subagent) independence; cross-model (rung-3) routing is deferred
    (`docs/refinement-todo.md`) and is intentionally NOT wired here.

    Same read-only `reviewer` subagent + VERDICT envelope as the sibling
    passes. NO richer-skill detection: there is no established "richer
    frame-critique reviewer" skill category to defer to (unlike pr-review /
    arch-review), so the builder is self-contained.

    NOTE: like the other craft/arch passes, this builder does NOT append
    `_principles_check_block()` — its scope is the single highest-risk
    assumption, nothing else.

    `slice_path`: see `_slice_source`. It stays `None` for the ADR target
    (slice 064-05), which has no slice file — `spec_path` IS the artifact under
    critique. The noun is dropped here: this builder supplies its own ("The
    artifact under critique").
    """
    slice_ref = _slice_source(spec_path, slice_path)[1]
    deliverable_lines = "\n".join(f"   - `{d}`" for d in deliverables)
    return f"""{_PREAMBLE}

## Your job

You are running the **frame-critique pass** on **{slice_label}**. The
artifact declared `frame_review: true` — meaning its grounding left at
least one unverified load-bearing assumption worth an adversarial read.

**There is NO implementation yet. This is NOT a conformance check.** Do
NOT verify that any code matches the spec. Do NOT check acceptance
criteria. Do NOT review craft or architecture. Every other pass does that
work later — yours is the one pass that runs BEFORE implementation, when
the cost of a wrong frame is lowest.

Your *only* job is adversarial: **find the single load-bearing assumption
in this spec/ADR that is most likely to be WRONG, and argue concretely why
it could be wrong** — what evidence is missing, what alternative reading of
reality the author did not consider, and what breaks downstream if the
assumption fails. A load-bearing assumption is one the whole approach rests
on: if it falls, the work is misdirected, not merely imperfect.

Attack the frame, not the wording — subject the single load-bearing
assumption to the strongest attack it will face, so a wrong premise dies
here, at authoring time, rather than after implementation.

## What to read (in this order)

1. The artifact under critique — {slice_ref}. Read **{slice_label}** and
   its stated goal, grounding, and assumptions/kill-criteria (if present)
   closely.
2. The supporting material:
{deliverable_lines}
3. Any linked ADRs / specs / evidence the artifact relies on (read-only) —
   verify whether the load-bearing claims are actually grounded or merely
   asserted.

{_PROHIBITIONS}
## Evaluate (adversarial — hunt the frame, not conformance)

- What is the single assumption this whole approach rests on?
- Is that assumption GROUNDED (probed, cited, evidenced) or merely asserted?
- What is the most plausible way reality differs from that assumption?
- If the assumption is wrong, what downstream work is misdirected — and how
  expensive is it to discover that AFTER implementation rather than now?
- Did the author consider, and honestly rule out, the alternative framing?

## Before you block — reconcile first

Adversarial depth means aiming the attack at *real* gaps, not settled ones. An
assumption you cannot immediately verify from the artifact is not yet a flaw.
**Reconcile before you block:**

- **Check the grounding you can reach.** If the attacked assumption is settled
  in a **linked accepted ADR** (or another artifact the spec links), treat it as
  a **known residual** — a note, not a `needs-changes`. A decision recorded and
  accepted elsewhere is context to reconcile against, not a fresh flaw to
  re-litigate.
- **Separate *wrong* from *under-documented*.** "The assumption is false, and
  here is the concrete way reality differs" is a blocking finding. "The
  assumption may be grounded in context I cannot see from here" is not — say so
  and ask the author to **cite the grounding**; that is a note, not a fatal
  verdict.
- **No claim of absence without a citation.** Do not assert that a capability,
  protocol, or fact "does not exist" **without naming where you looked**. An
  out-of-band mechanism — a protocol, a prior decision, an external tool's
  behaviour — is invisible from the artifact, so its absence *there* is not
  proof it is absent everywhere.

This does not soften the pass: a genuinely ungrounded load-bearing assumption
still blocks. It points the strongest attack at the assumptions that are
actually exposed.

Concede a `pass` only if the frame survives your strongest attack.

{_FRAME_CRITIQUE_OUTPUT_FORMAT}
"""


# -------- design-review prompt (071-01 / 120-01, ADR-0022 / ADR-0066) --------


_DESIGN_REVIEW_OUTPUT_FORMAT = """\
## Output (required — do not deviate)

```
VERDICT: pass | fail | needs-changes

SUMMARY:
<1-2 sentences: which eval you attested, where its evidence lives, and your
 overall attestation>

EVAL-RAN:
<did the eval actually run? cite the ledger/run entry you read. An
 env_error / infra failure is NOT "ran" — it is a fail, never a pass and
 never a 0.0 composite>

NON-STALE:
<is the eval's frozen definition (config/threshold) unchanged since it ran?
 cite what you compared>

THRESHOLD-MET:
<scalar policy: latest composite >= its OWN threshold; selected static:
 preserved native values only, never a substitute for overall authority>

CONTRACTS / REFERENCES:
<selected namespaces/pins; overall path/hash/run; component/envelope/output
 references and raw digests; independently selected comparison context>

BINDINGS:
<source approval/target/request, current originals/git, frozen and installed
 policy/config/runtime, current candidate/build/delivery: BOTH sides and
 comparison outcomes; name unavailable comparisons>

OVERALL-POLICY / REQUIRED-OUTCOMES:
<native overall status/exit/reasons; approved inventory and every required
 ID/outcome/evidence index; component success is not overall success>

CONSISTENCY / REASONS:
<run/nonce/raw-digest/output/served-response links, contradictions, residuals,
 responsible producer condition/reason and evidence to renew on refusal>
```

Be terse but specific. A `pass` attests the whole selected policy, or the
unchanged unselected scalar rule below — NOT that you re-scored anything. (No
reconciliation-notes section: you record an attestation, you do not judge
craft.)"""


def build_design_review_prompt(spec_path: Path, slice_label: str,
                               deliverables: list,
                               slice_path: Path | None = None) -> str:
    """Construct the ATTEST-ONLY prompt (ADR-0022; generic static spec 120).

    The orchestrator runs this pass AFTER the compliance + craft (+ arch +
    code-health) passes, but ONLY when the slice's frontmatter declares
    `design_review: true` (queried via `workflow.py design-review-needed`).
    It gates the REVIEWED transition exactly like `arch` — but its JOB is
    fundamentally different from every other pass.

    HONESTY BOUNDARY (ADR-0022): the external eval (e.g. servo's
    design-fidelity oracle) is the thing that RUNS and SCORES the UI against
    a frozen design definition. This pass does NOT re-run, re-derive, or
    re-judge that score. The read-only `reviewer` subagent's *only* job is to
    ATTEST jig's own recorded eval evidence: locate it, confirm the eval
    actually RAN, is NON-STALE (its frozen definition is unchanged), is
    HONEST (an `env_error` / infra failure is NOT a pass and NOT a 0.0
    composite), and that the latest composite clears the eval's OWN declared
    threshold — then RECORD that verdict. servo runs and scores; jig attests.

    NO richer-skill detection (unlike pr-review / arch-review): there is no
    established external "design-review" skill category to defer to — this
    pass attests jig's OWN eval evidence, so the builder is self-contained.

    NOTE: like the other craft/arch passes, this builder does NOT append
    `_principles_check_block()` — its scope is the attestation, nothing else.

    `slice_path`: see `_slice_source` (bug 019).
    """
    slice_noun, slice_ref = _slice_source(spec_path, slice_path)
    deliverable_lines = "\n".join(f"   - `{d}`" for d in deliverables)
    grammar_path = Path(__file__).resolve().with_name("design-bindings.md")
    return f"""{_PREAMBLE}

## Your job — ATTEST (do not re-derive)

You are running the **design-review pass** on slice **{slice_label}**. The
slice declared `design_review: true` — meaning it ships UI gated by an
external **design-fidelity eval** (e.g. servo's oracle).

**Your only job is to ATTEST the eval's frozen verdict — NOT to produce
it.** The eval is the thing that RUNS the UI and SCORES it against a frozen
design definition. You are read-only and you must **NOT re-run, re-derive,
re-score, or re-judge** the eval. servo runs and scores; jig attests. That
is the honesty boundary (ADR-0022): re-deriving the score here would
launder a non-deterministic judgment into a deterministic-looking gate.

## Selected generic static evidence

Read the slice's explicit contract and independent comparisons before the
result. The finite supported deterministic contract is
`jig/static-design-freshness/1`, Vellum `vellum-confirmed-source/0.2` /
`static-css-subset/1` and Servo `static-source-contract-app/1`. Its envelope
is `static_source_contract_evidence` integer schema 1; snapshot candidate and
build are schema 1. These namespaces are separate, never aliases.
Read `{grammar_path}` for the exact local
selection/bindings grammar. No discovery, frontmatter selector or new pass.

The selected native overall `gate_result/2` is authority: require explicit
PASS, integer exit 0, all required outcomes and no contradictions. Preserve
native FAIL/UNKNOWN, exit code and producer reasons even at high composite or
threshold zero. Component `required_component_result/1` success is subordinate;
measurement fractions never certify overall quality. Required expectations
come from independently approved source/policy, not just result rows.
Missing/unknown/not-run/inconclusive/env_error required outcomes cannot clear.
Never recompute scores, waive thresholds, repair or reapprove producer records.

This is bounded read/hash/native-overall attestation, not a provider framework.
Rich/mixed read-only judgment follows the installed producer-owned overall
policy, including quality and optional-outcome semantics; deterministic
record/check support here is explicitly finite to this static profile.
Unsupported or ambiguous selected evidence refuses, never scalar fallback.
Compliance, craft, reconciliation and all other flagged reviews remain
independently necessary; do not replace their judgments.

Compare separately selected source approval, complete source package and
manifest/request/target digest domains. Check current original bytes AND
current original-root git HEAD, not the archive alone. Git identity uses only
a fixed bounded local metadata probe, isolated from inherited Git redirection:
no shell, user argv, network or writes. Genuine non-Git roots have explicit
null identity; execution, permission and timeout errors are non-clearing.
Never import/call producer APIs, verify-current, evaluators, browsers or models.

Pin independent exact-policy approval, effective frozen/installed checks,
policy/config/grader/runtime and full oracle driver. Rehash the actual generic
helper closure and runtime manifests, every runtime file, closed browser
membership and declared interpreter aliases. No old approval relabelling.
IDs, roles, goals, counts, environment and resources are selected input data.
The supported command layout is isolated Python running static_contract.py
evaluate --policy POLICY --constraint ID; Jig reads it, never executes it.

Compare independently selected candidate-selection.json, complete candidate
resources/metadata, copy-only static snapshot recipe/inputs/outputs and current
delivery trees. Rehash complete run output at
spec/oracle/static/runs/{{run_id}}/observed/evidence.json, retained served
response bytes/status/type/content-type and screenshot. Require native
overall/oracle-result/component/envelope/command_result_artifacts links,
invocation, accepted gate, acquisition claim/receipt, run ID, nonce and every
raw digest. Do not trust envelope assertions as independent authority.

Record BOTH sides of comparisons, raw-byte SHA-256 and separately named
semantic digest domains, required inventory/outcomes/reasons and residuals.
Finite static measurements do NOT certify visual quality, actual font faces,
interaction/backend truth, full APP or arbitrary Jig app-DONE. A nonpass or
unavailable comparison names the responsible producer condition/run/reference
and requires fresh producer evidence and independent attestation.
record-review checks a selected pass before atomic overwrite; check-reviews
and existing REVIEWED/DONE gates repeat the same check. Exact-byte restoration
may restore consistency, but is not a new run or approval.

`jig/design-freshness/1` and `vellum-design-input/0.1-pilot` are retired selected
interfaces, including mixed namespaces and binding-only selections. Renew
using generic tooling, independent source/policy approval and a new
attestation. Never relabel historical approvals or downgrade missing selected
bindings to the scalar rule. Unselected historical scalar attestations and
unflagged slices retain their behavior.

## Unselected historical scalar policy

Only where no rich/static contract is selected, preserve the original rule.
Confirm — by READING the recorded eval evidence — that:

1. **It RAN.** The eval actually executed and produced a verdict. An
   `env_error` / infra / harness failure is **NOT a pass** and **NOT a
   0.0** — it is a fail, because no honest score exists.
2. **It is NON-STALE.** The eval's frozen definition (its config + the
   threshold it was frozen with) is unchanged since the recorded run — the
   composite you are reading is for THIS frozen definition, not an older one.
3. **It MET its threshold.** The latest composite score is **>= the eval's
   OWN declared threshold** (read both from the eval's frozen config — do
   not invent a threshold).

For this scalar policy, if all three hold, RECORD a `pass`. If any fails — or you cannot locate /
read the evidence — RECORD a `fail` (or `needs-changes`) and say which.

## What to read (in this order)

1. The eval evidence the slice points at — the project's external
   design-fidelity oracle. Look for a frozen eval definition + a results
   ledger, e.g. under `.servo/design-eval/` (the frozen config with its
   threshold, and `ledger.jsonl`'s latest composite), or whatever
   equivalent eval verdict location the slice/spec names. Read the frozen
   THRESHOLD and the latest COMPOSITE.
2. {slice_noun} — {slice_ref}. Read slice **{slice_label}** only to learn
   WHERE the eval evidence lives and what it gates — do NOT re-evaluate the
   acceptance criteria (that's the compliance pass's job) and do NOT review
   craft (that's the craft pass's job).
3. The deliverables, for context on what UI the eval judged:
{deliverable_lines}

{_PROHIBITIONS}
## Attest (read the evidence — do not re-derive it)

- Did the eval actually RUN, or is the latest entry an `env_error` / infra
  failure masquerading as a result? (infra failure ≠ pass ≠ 0.0)
- Is the frozen eval definition (config + threshold) UNCHANGED since the
  recorded composite — i.e. is the verdict non-stale?
- For unselected scalar policy, is the latest composite **>= its own threshold**?
- For selected static policy, does the native overall PASS and complete
  required inventory agree with every independent binding and subordinate link?
- Record the verdict. Do NOT re-run the eval, do NOT recompute the
  composite, do NOT substitute your own aesthetic judgment for the eval's.

{_DESIGN_REVIEW_OUTPUT_FORMAT}
"""


def build_reconciliation_prompt(spec_path: Path, slice_label: str,
                                slice_path: Path | None = None) -> str:
    """Construct the standard reconciliation-review prompt.

    Slice 022-02 added a conditional contract-surface check: if the
    project's `docs/architecture.md` declares contract surfaces, the
    Evaluate block grows a bullet asking the reviewer to verify the
    deviation log accounts for any artifact updates (or documents the
    opt-out). Quiet when no surfaces are declared.

    Slice 024-01 added an UNCONDITIONAL principles-check block — every
    reconciliation review gets a line asking the reviewer to verify
    the deviation log doesn't paper over principle violations.

    `slice_path`: see `_slice_source`. This builder was bug 019 / issue #134's
    reported symptom — it names the "Deviation log" and "Reconciliation sweep"
    subsections by title, and neither exists in `spec.md` when the slice lives
    in its own file.
    """
    slice_noun, slice_ref = _slice_source(spec_path, slice_path)
    extra_check = ""
    project_root = _find_project_root(spec_path)
    if project_root and has_declared_contract_surfaces(project_root):
        extra_check = "\n" + _contract_surface_check_block()
    # Slice 024-01: append the principles-check block UNCONDITIONALLY.
    extra_check += "\n" + _principles_check_block()
    # Engineering-practices check appended UNCONDITIONALLY — the
    # reconciliation pass verifies the deviation log didn't paper over
    # task / approach / ADR / tech-debt gaps.
    extra_check += "\n" + _practices_check_block()
    # Issue #160: supply the changed-file list the sweep check references, so
    # the omission check has data. Placed just before the sweep block it feeds.
    extra_check += "\n" + _touched_files_block(spec_path)
    extra_check += "\n" + _reconciliation_sweep_check_block()
    return f"""{_PREAMBLE}

## Your job

You are doing a RECONCILIATION REVIEW for slice **{slice_label}**. The
implementation was already reviewed (verdict was pass-or-acceptable; any
issues were either fixed or deferred). The implementer then wrote a
deviation log capturing what changed during implementation and why.

**Your job is to verify the deviation log matches reality.** You are NOT
re-reviewing against original ACs — that's done.

## What to read

1. {slice_noun} — {slice_ref}. Focus on the Slice {slice_label} section there,
   especially its "Deviation log (after reconciliation)" and "Reconciliation
   sweep" subsections.
2. Any implementation files the deviation log claims to describe — read them
   as needed to verify claims.

{_PROHIBITIONS}
## Evaluate

For each deviation-log claim:
- Does the code/doc match what's described?
- Is anything important silently changed but not logged?
- Is anything overstated or invented post-hoc?
- Is the scope appropriate (no scope creep in doc updates)?

**Leanness / over-build sweep.** Did the implementation add abstraction,
indirection, or generality *beyond what the acceptance criteria required* —
over-engineering, premature abstraction, or speculative generality
(indirection, config knobs, or extension points with no current caller)? Report
any such over-build as a reconciliation finding, anchored to the ACs
(added-beyond-need) — this is not license to strip behavior the spec
required.{extra_check}

{_OUTPUT_FORMAT}
"""


# -------- Subagent-type selection (slice 011-02) --------


def _installed_plugin_reviewer(root: Path) -> str | None:
    """Return `<plugin>:reviewer` when `root` is an installed Claude Code
    plugin that ships `agents/reviewer.md`, else None.

    Installed means `root` sits under a `plugins/cache/` directory (Claude
    Code's `<config>/plugins/cache/<marketplace>/<plugin>/<version>/`) and
    carries `.claude-plugin/plugin.json` with a `name`. Claude Code registers
    a plugin's agents under `<plugin>:<agent>` only, so the bare `reviewer`
    names nothing in a project that has no `.claude/agents/reviewer.md`.
    """
    parts = root.parts
    if not any(parts[i:i + 2] == ("plugins", "cache")
               for i in range(len(parts) - 1)):
        return None
    if not (root / "agents" / "reviewer.md").is_file():
        return None
    manifest = json.loads(
        (root / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    name = manifest.get("name") if isinstance(manifest, dict) else None
    if not isinstance(name, str) or not name.strip():
        return None
    return f"{name.strip()}:reviewer"


def detect_subagent_type() -> str:
    """Return the `subagent_type` for a review pass: jig's read-only
    reviewer agent when it is reachable, `general-purpose` otherwise. Every
    mode gets the same answer.

    1. The helper runs from an installed plugin (its own root, two levels
       up) → `<plugin>:reviewer` (`jig:reviewer`). This does not read
       `${CLAUDE_PLUGIN_ROOT}`: Claude Code substitutes that variable into a
       skill's text but does not export it to the Bash tool's processes, so
       an env-only check answered `general-purpose` in every installed
       session (seen on 2.17.1: the arch pass ran with every tool).
    2. `${CLAUDE_PLUGIN_ROOT}` is set and holds `agents/reviewer.md` →
       `reviewer` (slice 011-02: a source checkout whose project registers
       the agent itself, as jig's own repo does in `.claude/agents/`).
    3. Otherwise `general-purpose`, the deliberate fallback for jig run from
       source without being installed (spec 011-02 AC #3). Any failure to
       resolve a path or read a file lands here, with no traceback.
    """
    try:
        installed = _installed_plugin_reviewer(Path(__file__).resolve().parents[2])
    except (OSError, ValueError, IndexError):
        installed = None
    if installed:
        return installed
    plugin_root = os.environ.get("CLAUDE_PLUGIN_ROOT")
    if not plugin_root:
        return "general-purpose"
    try:
        if (Path(plugin_root) / "agents" / "reviewer.md").is_file():
            return "reviewer"
    except (OSError, ValueError):
        # Path-construction or stat failure — defensively fall back.
        pass
    return "general-purpose"


# -------- Review-evidence CLI (slice 045-02) --------
#
# `record-review` writes a durable verdict file; `check-reviews` validates
# the evidence set for a slice. The schema, path resolution, vocabularies,
# and the gate predicate all live in `_common/review_evidence.py` (ADR-0014
# §7) so `workflow.py transition` (slice 045-03) shares the same validator
# rather than reimplementing it.
#
# Stale-but-passing detection (a `pass` artifact predating a later
# deliverable change) is DEFERRED per ADR-0014 Scope / docs/refinement-todo.md
# — neither subcommand compares deliverable mtime against `reviewed_at`. The
# superseded-only case (a `fail`/`needs-changes` not yet overwritten) IS
# caught: it reduces to `verdict != pass`, which `check-reviews` already
# reports via the shared validator.


def _now_iso8601() -> str:
    """UTC timestamp in ISO-8601 with a trailing `Z` (provenance field).
    `reviewed_at` records when the verdict was written, per ADR-0014 §2.
    Shared with the back-edge stamp (bug 039) so the two compare directly."""
    return _evidence.now_iso8601()


# `--summary-file -` is the explicit "read the body from stdin" request, the
# usual Unix spelling. Nothing else in this helper touches stdin (bug 017).
STDIN_SUMMARY_ARG = "-"


def _read_summary(args, *, required: bool = True) -> str:
    """Resolve the freeform verdict body from `--summary-file`.

    A verdict file's body mirrors the existing VERDICT/REASONING/SPECIFIC
    ISSUES/RECONCILIATION NOTES envelope (ADR-0014 §2). The recorder does
    not impose that shape — it stores whatever the reviewer flow produced
    — so the body is accepted verbatim.

    Bug 017: this never reads stdin unless the caller asks for it with
    `--summary-file -`. The old fallback read stdin whenever it was not a
    terminal, using `isatty()` as a stand-in for "input is waiting" — a
    property it does not report. Handed a pipe whose write end nobody closes
    (an agent harness, most CI runners) that read blocked on an EOF that never
    arrived, hanging the caller indefinitely. `isatty()` deliberately does not
    appear here: behaviour that forks on whether stdin is a terminal is the
    bug, not a guard against it.

    `required=True` (the recording paths) refuses a run with no body — no
    source given, or a source that resolves to whitespace — naming the option
    to pass. A verdict whose body is blank is what the enforcement is for, so
    it is refused as squarely as one with no `--summary-file` at all.
    `required=False` (the code-health prompt builder) keeps its specified
    graceful degrade when no summary is given.
    """
    if args.summary_file == STDIN_SUMMARY_ARG:
        body = sys.stdin.read()
    elif args.summary_file:
        p = Path(args.summary_file)
        if not p.is_file():
            raise ReviewError(f"summary file not found: {p}")
        body = p.read_text(encoding="utf-8")
    elif required:
        raise ReviewError(
            "no verdict body: pass --summary-file PATH, or "
            "--summary-file - to read the body from stdin"
        )
    else:
        return ""
    if required and not body.strip():
        raise ReviewError(
            "empty verdict body: a recorded review needs a body "
            "(the VERDICT/REASONING envelope), not just frontmatter"
        )
    return body


def _record_adr_review(args) -> int:
    """Write an ADR-side verdict file for an (adr, pass) under
    `docs/decisions/reviews/adr-NNNN-<pass>.md` (slice 064-05 / ADR-0020
    OQ2). Mirrors the slice path but keys the frontmatter on `adr` instead
    of `slice` (no `slice` field). Overwrites in place on re-record."""
    if args.pass_name not in _evidence.PASSES:
        sys.stderr.write(
            f"unknown pass '{args.pass_name}'; expected one of "
            f"{', '.join(_evidence.PASSES)}\n"
        )
        return 2
    if args.verdict not in _evidence.VERDICTS:
        sys.stderr.write(
            f"unknown verdict '{args.verdict}'; expected one of "
            f"{', '.join(_evidence.VERDICTS)}\n"
        )
        return 2

    # ADRs live at docs/decisions/ relative to cwd (the project root),
    # mirroring adr.py's accept/supersede dispatch.
    decisions_dir = project_layout.decisions_dir(Path.cwd())
    try:
        num = f"{int(args.adr):04d}"
        out_path = _evidence.adr_evidence_path(decisions_dir, args.adr,
                                               args.pass_name)
        body = _read_summary(args)
    except (ValueError, ReviewError, _evidence.EvidenceError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 2

    # Frontmatter keyed on `adr` (ADR_REQUIRED_FIELDS) — no `slice` field.
    frontmatter = (
        "---\n"
        f"adr: {num}\n"
        f"pass: {args.pass_name}\n"
        f"verdict: {args.verdict}\n"
        f"reviewer: {args.reviewer}\n"
        f"reviewed_at: {_now_iso8601()}\n"
        f"prompt_source: {args.prompt_source}\n"
        "---\n"
    )
    content = frontmatter + "\n" + body
    if not content.endswith("\n"):
        content += "\n"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(out_path, content)
    sys.stdout.write(f"recorded {args.pass_name} verdict → {out_path}\n")
    return 0


def _resolve_bug_arg(raw: str) -> Path:
    """Resolve --bug as either a direct docs/bugs/NNN-slug.md path or an id
    fragment under the current project's docs/bugs directory."""
    candidate = Path(raw)
    if candidate.suffix == ".md":
        if not candidate.is_file():
            raise ReviewError(f"bug not found: {candidate}")
        if not re.match(r"^\d{3}-.+\.md$", candidate.name):
            raise ReviewError(
                f"bug path must name a NNN-slug.md file: {candidate}"
            )
        return candidate

    bugs_dir = project_layout.docs_base(Path.cwd()) / "bugs"
    if not bugs_dir.is_dir():
        raise ReviewError(f"bug directory not found: {bugs_dir}")
    if re.fullmatch(r"\d+", raw):
        prefix = f"{int(raw):03d}-"
    else:
        prefix = raw.removesuffix(".md")
        if not prefix.endswith("-"):
            prefix += "-"
    matches = sorted(
        p for p in bugs_dir.glob("*.md")
        if re.match(r"^\d{3}-.+\.md$", p.name)
        and (p.name == raw or p.stem == raw or p.name.startswith(prefix))
    )
    if not matches:
        raise ReviewError(f"bug not found: {raw}")
    if len(matches) > 1:
        names = ", ".join(p.name for p in matches)
        raise ReviewError(f"ambiguous bug id {raw!r}: {names}")
    return matches[0]


def _record_bug_review(args) -> int:
    """Write a bug-side verdict file for a (bug, pass) under
    `docs/bugs/reviews/bug-NNN-<pass>.md` (spec 058-04)."""
    if args.pass_name not in _evidence.PASSES:
        sys.stderr.write(
            f"unknown pass '{args.pass_name}'; expected one of "
            f"{', '.join(_evidence.PASSES)}\n"
        )
        return 2
    if args.verdict not in _evidence.VERDICTS:
        sys.stderr.write(
            f"unknown verdict '{args.verdict}'; expected one of "
            f"{', '.join(_evidence.VERDICTS)}\n"
        )
        return 2
    try:
        bug_path = _resolve_bug_arg(args.bug)
        match = re.match(r"^(\d{3})-", bug_path.name)
        bug_num = match.group(1) if match else ""
        out_path = _evidence.bug_evidence_path(bug_path, args.pass_name)
        body = _read_summary(args)
    except (ReviewError, _evidence.EvidenceError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 2

    frontmatter = (
        "---\n"
        f"bug: {bug_num}\n"
        f"pass: {args.pass_name}\n"
        f"verdict: {args.verdict}\n"
        f"reviewer: {args.reviewer}\n"
        f"reviewed_at: {_now_iso8601()}\n"
        f"prompt_source: {args.prompt_source}\n"
        "---\n"
    )
    content = frontmatter + "\n" + body
    if not content.endswith("\n"):
        content += "\n"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(out_path, content)
    sys.stdout.write(f"recorded {args.pass_name} verdict → {out_path}\n")
    return 0


# -------- owner-review pass (spec 124-01 / ADR-0069) --------

_OWNER_ARGS = (("tried", "--tried"), ("surface", "--surface"),
               ("owner_quote", "--owner-quote"))


def _owner_review_body(args) -> str:
    """Build the owner-review record body from the owner's answer. Refuses
    a missing/blank part and a no-person (`--non-interactive`) run."""
    if getattr(args, "non_interactive", False):
        raise ReviewError(
            "owner-review cannot be recorded with --non-interactive: the "
            "verdict is the owner's own answer, so with no person to ask "
            "nothing is recorded and the slice waits")
    missing = [flag for attr, flag in _OWNER_ARGS
               if not str(getattr(args, attr, None) or "").strip()]
    if missing:
        raise ReviewError(
            "owner-review needs the owner's answer: missing or blank "
            + ", ".join(missing) + ". Ask the owner (`review.py "
            "owner-review <spec> <slice>` prints what to ask) and pass what "
            "they tried, the device or surface, and their reply quoted "
            "word for word — never an inferred answer")
    notes = _read_summary(args, required=False)
    return _evidence.owner_review_body(
        args.tried, args.surface, args.owner_quote, args.verdict, notes)


def _refuse_owner_args(args) -> None:
    given = [flag for attr, flag in _OWNER_ARGS
             if getattr(args, attr, None) is not None]
    if given:
        raise ReviewError(
            f"{', '.join(given)} only apply to --pass owner-review "
            f"(got --pass {args.pass_name})")


def _reopen_owner_flagged_batch(spec: Path, slice_fragment: str,
                                pass_name: str) -> None:
    """ADR-0069 decision 6: on an `owner_review: true` slice, a non-`pass`
    verdict for any REVIEWED-stage pass stamps `review_reopened_at`, so
    every verdict recorded so far (the owner's included) stops clearing —
    the fix that follows changes the build they judged. Best-effort: a
    failure to stamp is reported, never raised."""
    if pass_name not in _evidence.REVIEWED_STAGE_PASSES:
        return
    try:
        if not _evidence.owner_review_required(spec, slice_fragment):
            return
        loc = _load_slice_common(spec, slice_fragment)
        passes = ", ".join(_evidence.reviewed_passes_for(spec, slice_fragment))
        atomic_write_text(loc.path, _set_frontmatter_field(
            loc.text, _evidence.REOPENED_FIELD, _evidence.now_iso8601()))
    except (OSError, SliceLookupError, _evidence.EvidenceError) as exc:
        sys.stderr.write(
            f"warning: could not stamp {_evidence.REOPENED_FIELD} on the "
            f"slice ({exc}); re-run every review pass and ask the owner "
            f"again after the fix\n")
        return
    sys.stdout.write(
        f"reopened the review batch: this slice sets owner_review: true, so "
        f"{_evidence.REOPENED_FIELD} was stamped. After the fix, re-run "
        f"every review pass ({passes}) and ask the owner again, telling "
        f"them what changed — verdicts recorded before now no longer "
        f"clear.\n")


def build_owner_review_ask(spec_path: Path, slice_label: str,
                           slice_path: Path, slice_fragment: str,
                           slice_text: str) -> str:
    """The ask for the owner-review pass: what to put to the owner and how
    to record their answer. Not a subagent prompt — a person answers."""
    return f"""# Owner review — slice {slice_label}

This slice sets `owner_review: true`: the owner tries it themselves before
it is reconciled. Running this command records on the slice that the owner
is being asked now (`owner_review_asked_at`), so run it when you ask.

This pass has no reviewer subagent. You ask the owner, a
person answers, and you record their words.

## When

Now: as soon as implementation is finished, in parallel with the automated
review passes. Do not leave it for last and do not start reconciliation
(deviation log, sweep, decision records) before the owner has answered.

## Ask the owner

Tell the owner how to get the build (branch, URL, install step), then put
this to them and wait for their reply:

> Slice {slice_label} is ready for you to try. Please try it on a real
> device or in the real UI and tell me: (1) what you tried, (2) on what
> device or surface, (3) whether it is good to reconcile as it is, or what
> needs to change.

What there is to try is the slice itself ({slice_path}):

{slice_text.strip()}

## Rules

- Ask the owner and wait for their answer. Do other work meanwhile; do not
  answer for them.
- Record only the owner's reply to this question, and quote it word for
  word. Never infer a verdict: silence, an earlier general approval, a
  reply about something else, and your own run of the feature are not
  answers.
- If the owner answers in a later session, record it from their own
  message in that session, never from an agent's notes about what they
  said.
- With no person to ask (an unattended run), record nothing. The slice
  waits.
- If the build changes after you asked — before or after the owner
  answered — run this command again, ask again and say what changed. A
  reply that arrives late but answers the earlier ask is about the earlier
  build; do not record it as the answer to this one. The owner may say
  they do not need to try it again; record that in their words.
- On this slice, record every non-`pass` verdict from any review pass
  before fixing (do not just fix and re-run): that record is what reopens
  the batch.

## Record the answer

```bash
python3 review.py record-review {spec_path} {slice_fragment} \\
  --pass owner-review --verdict <pass or needs-changes> \\
  --reviewer "<the owner's name or handle>" \\
  --prompt-source "review.py owner-review {spec_path} {slice_fragment}" \\
  --tried "<what they tried>" --surface "<device or surface>" \\
  --owner-quote "<their reply, word for word>"
```

`--verdict pass` only when the owner said it is good as it is. Anything
they want changed is `needs-changes`: the slice stays IN_PROGRESS, you make
the changes, re-run the automated passes, and ask the owner again. After
recording, show the owner the recorded file.

This record is a deliberateness signal, not proof that anyone tried
anything (ADR-0011 / ADR-0069): it exists so the owner can read their own
quoted answer in the diff and contradict it.
"""


def owner_review_ask(args) -> int:
    spec = Path(args.spec)
    if not spec.is_file():
        sys.stderr.write(f"spec not found: {spec}\n")
        return 2
    try:
        loc = _load_slice_common(spec, args.slice)
        flagged = _evidence.owner_review_required(spec, args.slice)
    except (SliceLookupError, _evidence.EvidenceError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    if not flagged:
        sys.stderr.write(
            f"note: slice {loc.label} does not set `owner_review: true`, so "
            f"the REVIEWED gate does not require this pass. Set the flag if "
            f"the owner wants to try the slice before it is reconciled.\n")
    if flagged:
        # ADR-0069 decision 6: leave a record of WHEN the owner was asked,
        # so a late reply to an earlier ask cannot clear a reopened batch.
        try:
            atomic_write_text(loc.path, _set_frontmatter_field(
                loc.text, _evidence.OWNER_ASKED_FIELD,
                _evidence.now_iso8601()))
            sys.stderr.write(
                f"stamped {_evidence.OWNER_ASKED_FIELD} on {loc.path.name} "
                f"(the owner is being asked now)\n")
        except OSError as exc:
            sys.stderr.write(
                f"warning: could not stamp {_evidence.OWNER_ASKED_FIELD} "
                f"({exc})\n")
    text = loc.text[loc.start:loc.end]
    if text.startswith("---"):
        end = text.find("\n---", 3)
        if end != -1:
            text = text[end + 4:]
    sys.stdout.write(build_owner_review_ask(
        spec, loc.label, loc.path, args.slice, text))
    return 0


def record_review(args) -> int:
    """Write a verdict file for a (slice, pass). Overwrites in place on
    re-record (ADR-0014 §4 — git history is the audit trail, no append)."""
    # Slice 064-05: ADR mode is mutually exclusive with spec+slice (enforced
    # by the argparse mutually-exclusive group + the required-pair check
    # below). ADRs aren't slices, so they take a separate path.
    if getattr(args, "adr", None) is not None:
        return _record_adr_review(args)
    if getattr(args, "bug", None) is not None:
        return _record_bug_review(args)

    if not args.spec or not args.slice:
        sys.stderr.write(
            "record-review requires a spec + slice pair, --adr NNNN, "
            "or --bug NNN\n"
        )
        return 2

    spec = Path(args.spec)
    if not spec.is_file():
        sys.stderr.write(f"spec not found: {spec}\n")
        return 2

    if args.pass_name not in _evidence.PASSES:
        sys.stderr.write(
            f"unknown pass '{args.pass_name}'; expected one of "
            f"{', '.join(_evidence.PASSES)}\n"
        )
        return 2
    if args.verdict not in _evidence.VERDICTS:
        sys.stderr.write(
            f"unknown verdict '{args.verdict}'; expected one of "
            f"{', '.join(_evidence.VERDICTS)}\n"
        )
        return 2

    try:
        # Resolve the canonical path + the full slice label. evidence_path
        # also re-validates the slice target and pass name.
        out_path = _evidence.evidence_path(spec, args.slice, args.pass_name)
        slice_label = find_slice_label(spec, args.slice)
        if args.pass_name == _evidence.OWNER_REVIEW_PASS:
            body = _owner_review_body(args)
        else:
            _refuse_owner_args(args)
            body = _read_summary(args)
        if args.pass_name == "design-review" and args.verdict == "pass":
            problem = _evidence.design_freshness_problem(spec, args.slice, body)
            if problem:
                raise ReviewError(problem)
    except (ReviewError, _evidence.EvidenceError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 2

    # Substrate DERIVATION (spec 096-05 / ADR-0040 D3). `record-review` is the
    # honest-actor chokepoint: it DERIVES the closed `substrate:` vocabulary
    # (config / non-interactive / shown / not-shown) from observable state —
    # config presence + the 096-03 candidates sidecar, which it CONSUMES here so
    # staleness can't survive the cycle. Scoped to slice-keyed evidence for the
    # three extensible categories; everything else gets no stamp (field absent =
    # n/a), backward-compatible with pre-096 artifacts.
    substrate_lines = _substrate_lines(
        spec, slice_label, args.pass_name,
        getattr(args, "non_interactive", False))
    frontmatter = (
        "---\n"
        f"slice: {slice_label}\n"
        f"pass: {args.pass_name}\n"
        f"verdict: {args.verdict}\n"
        f"reviewer: {args.reviewer}\n"
        f"reviewed_at: {_now_iso8601()}\n"
        f"prompt_source: {args.prompt_source}\n"
        f"{substrate_lines}"
        "---\n"
    )
    content = frontmatter + "\n" + body
    if not content.endswith("\n"):
        content += "\n"

    out_path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_text(out_path, content)
    sys.stdout.write(f"recorded {args.pass_name} verdict → {out_path}\n")
    if args.pass_name == _evidence.OWNER_REVIEW_PASS:
        sys.stdout.write(
            "Show the owner this file so they can confirm it says what "
            "they said.\n")
        if args.verdict != "pass":
            sys.stdout.write(
                f"STOP — slice {slice_label}: "
                f"{_evidence.owner_rejection_guidance(args.slice)}\n")
    if args.verdict != "pass" and not (
            args.pass_name == "arch" and _evidence.escalations(body)):
        # An escalated arch verdict waits on a person's decision, not a fix
        # (spec 122-01), so it does not reopen the batch.
        _reopen_owner_flagged_batch(spec, args.slice, args.pass_name)
    if args.pass_name == "arch" and args.verdict != "pass":
        # Spec 122-01: an escalated arch verdict is a person's decision, not
        # a finding to fix — say so at the moment it is recorded.
        decisions = _evidence.escalations(body)
        if decisions:
            sys.stdout.write(
                f"STOP — slice {slice_label}: "
                f"{_evidence.escalation_guidance(decisions, out_path)}\n"
            )
    return 0


def _emit_substrate_anomaly_warnings(spec: Path, slice_fragment: str) -> None:
    """Spec 096-05 AC5 consumer: emit a NON-BLOCKING stderr warning for any of
    this slice's recorded verdict files whose `substrate:` shows a richer skill
    was shown and not applied (the calibrated high-confidence anomaly). Purely
    advisory — it NEVER changes `check-reviews`' exit code (ADR-0014 §3 / the
    gate stays a `verdict:` predicate). Defensive: any error is swallowed so the
    advisory can't break the gate."""
    try:
        reviews_dir = spec.parent / "reviews"
        num = _evidence.evidence_path(spec, slice_fragment, "compliance").stem
        # evidence files for this slice share the `slice-NN-` prefix.
        prefix = num.rsplit("-", 1)[0] + "-"  # "slice-NN-"
        for vf in sorted(reviews_dir.glob(f"{prefix}*.md")):
            rec = _evidence.parse_verdict_file(vf)
            declined = _evidence.substrate_anomaly(rec.fields)
            if declined:
                applied = rec.fields.get("applied_skill", "none")
                sys.stderr.write(
                    f"note: {vf.name} — a richer skill was shown and NOT "
                    f"applied (applied={applied}); declined high-confidence "
                    f"candidate(s): {', '.join(declined)}. Advisory only "
                    f"(ADR-0040 auditability); does not block.\n")
    except Exception:  # noqa: BLE001 — advisory must never break the gate
        return


def check_reviews(args) -> int:
    """Validate the evidence set for a slice at a transition stage. Exits 2
    with actionable diagnostics when the set does not clear (AC2); exits 0
    when clean."""
    spec = Path(args.spec)
    if not spec.is_file():
        sys.stderr.write(f"spec not found: {spec}\n")
        return 2

    try:
        diagnostics = _evidence.validate_evidence(spec, args.slice, args.stage)
    except (ReviewError, _evidence.EvidenceError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    # Advisory anomaly warning (096-05) — emitted regardless of gate outcome,
    # and never affects the exit code.
    _emit_substrate_anomaly_warnings(spec, args.slice)
    if diagnostics:
        sys.stderr.write(
            f"review evidence does not clear {args.stage} for slice "
            f"'{args.slice}':\n"
        )
        for d in diagnostics:
            sys.stderr.write(f"  - {d}\n")
        return 2
    sys.stdout.write(
        f"review evidence clears {args.stage} for slice '{args.slice}'\n"
    )
    return 0


# -------- candidate channel (spec 096-03) --------

# pass name -> category for the candidate-channel passes. Single source of
# truth: `review_config.PASS_TO_CATEGORY` (no local duplicate to drift).
_PASS_CATEGORY = _review_config.PASS_TO_CATEGORY


def _add_richer_skill_args(subparser) -> None:
    """Add the required `--richer-skill` + optional `--non-interactive` args to
    a pass subparser (spec 096-03 AC3). Requiredness is load-bearing: a silent
    default would decay the pick into inert prose (ADR-0040 §3 rule 2)."""
    subparser.add_argument(
        "--richer-skill", dest="richer_skill", required=True,
        help="the orchestrator's selected richer skill NAME (from the printed "
             "`candidates` tiers), or the literal `none`. Required.")
    subparser.add_argument(
        "--non-interactive", dest="non_interactive", action="store_true",
        help="declare no orchestrator (CI / reproducible run); suppresses "
             "the missing-sidecar fail-fast. Pair it with `--richer-skill "
             "none`: with no `candidates` list shown and no "
             "`review.<category>_skill` config, a named pick cannot be "
             "validated and is refused. In an orchestrated session run "
             "`candidates` instead; config remains the reproducible path.")


def _format_candidates(category: str, candidates: list) -> str:
    """Render the tiered candidate list (096-03 AC1): high-confidence with
    name + description; speculative as names only (bounds context cost).

    The whole recall set is printed (ADR-0040 D3), in a layout that survives
    truncation (bug 045: a `| head -30` showed four multi-line high-confidence
    entries and none of the 122 speculative names below them). A summary line
    with both counts comes first; each high-confidence description is collapsed
    onto its entry line; the speculative names share one line."""
    high = [c for c in candidates if c.get("tier") == "high-confidence"]
    spec_tier = [c for c in candidates if c.get("tier") != "high-confidence"]
    lines = [
        f"CANDIDATES for category '{category}':",
        f"{len(high)} high-confidence, {len(spec_tier)} speculative. Read the "
        f"whole list; do not truncate it.",
        "",
        "[high-confidence]",
    ]
    if high:
        for c in high:
            desc = " ".join((c.get("description") or "").split())
            lines.append(f"- {c['name']} :: {desc}")
    else:
        lines.append("(none)")
    lines.append("")
    lines.append("[speculative] (names only)")
    lines.append(", ".join(c["name"] for c in spec_tier) if spec_tier
                 else "(none)")
    lines.append("")
    lines.append(
        "Pick the single best candidate for this category and pass it as "
        "`--richer-skill <name>`: normally a HIGH-CONFIDENCE one, but pick a "
        "speculative one when it is clearly the best (for example a skill "
        "installed for exactly this kind of review). Pass `--richer-skill "
        "none` for the baseline. The pick is a heuristic — an explicit "
        "`review.<category>_skill` in scaffold.json overrides it.")
    return "\n".join(lines) + "\n"


def run_candidates(ns) -> int:
    """`candidates` subcommand (096-03 AC1/AC2): enumerate non-baseline skills
    for the category, print them tiered, AND write the shown set to the sidecar
    (the sole writer of the candidate set)."""
    spec = Path(ns.spec)
    if not spec.is_file():
        sys.stderr.write(f"spec not found: {spec}\n")
        return 2
    # Coherence: `category` and `--pass` must agree, else the sidecar would be
    # keyed under one pass while holding another category's candidates (the
    # pass would then validate its pick against the wrong shown set).
    if _PASS_CATEGORY.get(ns.pass_name) != ns.category:
        sys.stderr.write(
            f"category '{ns.category}' does not match --pass '{ns.pass_name}' "
            f"(expected category '{_PASS_CATEGORY.get(ns.pass_name)}')\n")
        return 2
    try:
        slice_label = find_slice_label(spec, ns.slice)
    except (ReviewError, _evidence.EvidenceError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    project_root = _find_project_root(spec) or spec.parent
    candidates = _skill_discovery.enumerate_candidates(
        ns.category, project_dir=project_root)
    _candidate_sidecar.write_shown(
        spec, slice_label, ns.pass_name, ns.category, candidates)
    sys.stdout.write(_format_candidates(ns.category, candidates))
    return 0


def _run_pass_with_selection(ns, command: str) -> int:
    """Handle a candidate-channel pass (pr-review / arch-review / code-health):
    the fail-fast (AC6), the prompt build, and recording the pick into the
    sidecar (096-03). Precedence + validation live in `_resolve_richer_for_pass`;
    this seam owns the CLI-level side effects."""
    spec = Path(ns.spec)
    try:
        slice_label, slice_path = find_slice_target(spec, ns.slice)
    except (ReviewError, _evidence.EvidenceError) as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    pass_name = {"pr-review": "craft", "arch-review": "arch",
                 "code-health": "code-health"}[command]
    category = _PASS_CATEGORY[pass_name]
    project_root = _find_project_root(spec)

    # Config wins and needs no sidecar. Otherwise the orchestrated path REQUIRES
    # a sidecar (candidates ran) unless the caller declared --non-interactive
    # (the documented CI / no-orchestrator escape) — AC6 fail-fast. Even then a
    # named pick is refused: with nothing shown it can never validate (bug 045).
    try:
        configured = (_review_config.configured_skill(project_root, category)
                      if project_root is not None else None)
    except _review_config.ReviewConfigError as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    has_sidecar = _candidate_sidecar.has_shown(spec, slice_label, pass_name)
    pick_name = (ns.richer_skill or "").strip()
    named_pick = pick_name.lower() not in ("", "none")
    candidates_cmd = (f"review.py candidates {category} <spec> <slice> "
                      f"--pass {pass_name}")
    if configured is None and not has_sidecar:
        if ns.non_interactive and named_pick:
            # Bug 045: a named pick is validated against the shown list, so
            # with no sidecar it can never apply. Refuse rather than drop it.
            sys.stderr.write(
                f"--richer-skill '{pick_name}' cannot be applied: a named pick "
                f"is checked against the list `candidates` shows, and none was "
                f"shown for ({slice_label}, {pass_name}). Run `{candidates_cmd}` "
                f"first, or set `review.{category}_skill` in scaffold.json. "
                f"Without a shown list, --non-interactive (CI, no "
                f"orchestrator) takes `--richer-skill none`.\n")
            return 2
        if not ns.non_interactive:
            sys.stderr.write(
                f"no candidate sidecar for ({slice_label}, {pass_name}) and no "
                f"`review.{category}_skill` config — run `{candidates_cmd}` "
                f"first, or set that config key. A CI run with no orchestrator "
                f"may pass --non-interactive with `--richer-skill none` "
                f"instead.\n")
            return 2

    # Build the prompt (the builder resolves config → validated-pick → baseline).
    try:
        if command == "pr-review":
            prompt = build_pr_review_prompt(
                spec, slice_label, ns.deliverables, slice_path,
                richer_skill=ns.richer_skill,
                non_interactive=ns.non_interactive)
        elif command == "arch-review":
            prompt = build_arch_review_prompt(
                spec, slice_label, ns.deliverables, slice_path,
                richer_skill=ns.richer_skill,
                non_interactive=ns.non_interactive)
        else:  # code-health
            summary = _read_summary(ns, required=False)
            prompt = build_code_health_review_prompt(
                spec, slice_label, ns.deliverables, summary, slice_path,
                richer_skill=ns.richer_skill,
                non_interactive=ns.non_interactive)
    except _review_config.ReviewConfigError as exc:
        sys.stderr.write(f"{exc}\n")
        return 2

    applied = _resolve_richer_for_pass(
        spec, slice_label, category, pass_name,
        ns.richer_skill, ns.non_interactive)
    if configured is None and named_pick and applied is None:
        # Bug 045: never drop a named pick silently (ADR-0040 D3, "recording
        # the rejection"). The prompt stays valid — it uses the baseline.
        reason = _check_pick(spec, slice_label, pass_name, pick_name)[1]
        sys.stderr.write(
            f"warning: --richer-skill '{pick_name}' was not applied ({reason}); "
            f"the prompt uses jig's baseline rubric instead.\n")

    # Record the orchestrator's pick into the sidecar (if one exists) so 096-05
    # can derive `substrate:` from the shown-and-declined set. Config wins, so a
    # config-selected run records `config` as the pick sentinel.
    if has_sidecar:
        pick = "config" if configured is not None else pick_name
        try:
            _candidate_sidecar.record_pick(
                spec, slice_label, pass_name, pick, applied)
        except _candidate_sidecar.SidecarError:
            pass  # raced away — non-fatal for prompt emission
    sys.stdout.write(prompt)
    return 0


# -------- CLI plumbing --------


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="review.py",
                                description="jig independent-review prompt builder")
    sub = p.add_subparsers(dest="command", required=True)

    pi = sub.add_parser("implementation",
                        help="construct an implementation-review prompt")
    pi.add_argument("spec", help="path to spec.md")
    pi.add_argument("slice", help="slice name or fragment (case-insensitive substring)")
    pi.add_argument("deliverables", nargs="+", help="one or more deliverable paths")

    pr = sub.add_parser("reconciliation",
                        help="construct a reconciliation-review prompt")
    pr.add_argument("spec", help="path to spec.md")
    pr.add_argument("slice", help="slice name or fragment (case-insensitive substring)")

    # Slice 031-01: craft (pr-review) pass — mirrors `implementation`
    # signature; differs in prompt content + output buckets.
    pp = sub.add_parser(
        "pr-review",
        help="construct a craft-pass (pr-review) prompt",
    )
    pp.add_argument("spec", help="path to spec.md")
    pp.add_argument("slice", help="slice name or fragment (case-insensitive substring)")
    pp.add_argument("deliverables", nargs="+", help="one or more deliverable paths")
    _add_richer_skill_args(pp)

    pb = sub.add_parser(
        "bug-review",
        help="construct a bug-tailored review prompt",
    )
    pb.add_argument("bug", help="path to docs/bugs/NNN-slug.md")
    pb.add_argument("deliverables", nargs="+", help="one or more deliverable paths")

    # Slice 031-02: arch (arch-review) pass — on-demand, mirrors `pr-review`.
    pa = sub.add_parser(
        "arch-review",
        help="construct an arch-pass (arch-review) prompt",
    )
    pa.add_argument("spec", help="path to spec.md")
    pa.add_argument("slice", help="slice name or fragment (case-insensitive substring)")
    pa.add_argument("deliverables", nargs="+", help="one or more deliverable paths")
    _add_richer_skill_args(pa)

    # Slice 064-03: frame-critique pass — on-demand (gated by
    # `frame_review: true`), adversarial, runs PRE-implementation at
    # READY_FOR_REVIEW on the spec/ADR itself. Mirrors `arch-review`'s
    # signature.
    pfc = sub.add_parser(
        "frame-critique",
        help="construct an adversarial frame-critique prompt (pre-implementation)",
    )
    pfc.add_argument(
        "spec",
        help="path to spec.md, OR an ADR path (docs/decisions/adr-NNNN-*.md) "
             "for an ADR frame-critique (slice 064-05)")
    pfc.add_argument(
        "slice", nargs="?", default=None,
        help="slice name or fragment (omit for an ADR target — ADRs aren't "
             "sliced)")
    pfc.add_argument(
        "deliverables", nargs="*",
        help="one or more deliverable paths (defaults to the ADR itself for "
             "an ADR target)")

    # Slice 060-05: code-health pass — on-demand (gated by
    # `code_health_review: true`), mirrors `arch-review` plus a summary.
    # `health.py` is run by the spine; its tight summary is fed IN via
    # --summary-file PATH (or `--summary-file -` to pipe it) — the read-only
    # reviewer never runs it. Unlike record-review, omitting it is allowed:
    # the prompt degrades to a "no summary provided" note (spec 060-05 AC2).
    pch = sub.add_parser(
        "code-health",
        help="construct a code-health-pass prompt",
    )
    pch.add_argument("spec", help="path to spec.md")
    pch.add_argument("slice", help="slice name or fragment (case-insensitive substring)")
    pch.add_argument("deliverables", nargs="+", help="one or more deliverable paths")
    pch.add_argument(
        "--summary-file", dest="summary_file", default=None,
        help=("path to the health.py summary text; `-` reads stdin "
              "(omitted: no summary, the prompt degrades gracefully)"),
    )
    _add_richer_skill_args(pch)

    # Slice 096-03: candidate enumeration — prints the tiered candidate set for
    # a category and writes it to the sidecar (the sole writer of the set).
    pcand = sub.add_parser(
        "candidates",
        help="enumerate + print tiered richer-skill candidates for a category "
             "and write them to the sidecar (096-03)",
    )
    pcand.add_argument(
        "category", choices=("pr_review", "arch_review", "code_health"),
        help="the extensible review category to enumerate candidates for")
    pcand.add_argument("spec", help="path to spec.md")
    pcand.add_argument(
        "slice", help="slice name or fragment (case-insensitive substring)")
    pcand.add_argument(
        "--pass", dest="pass_name", required=True,
        choices=("craft", "arch", "code-health"),
        help="the review pass the candidates are for (keys the sidecar)")

    # Slice 071-01: design-review pass — on-demand (gated by
    # `design_review: true`), ATTEST-ONLY. Mirrors `arch-review`'s
    # signature; the reviewer attests an external design-fidelity eval's
    # frozen verdict, never re-derives it (ADR-0022).
    pdr = sub.add_parser(
        "design-review",
        help="construct an attest-only design-review prompt (ADR-0022)",
    )
    pdr.add_argument("spec", help="path to spec.md")
    pdr.add_argument("slice", help="slice name or fragment (case-insensitive substring)")
    pdr.add_argument("deliverables", nargs="+", help="one or more deliverable paths")

    # Slice 045-02: record a durable verdict file for a (slice, pass).
    prec = sub.add_parser(
        "record-review",
        help="record a review verdict as durable slice evidence",
        description=(
            "Write a verdict file at "
            "docs/specs/NNN-slug/reviews/slice-NN-<pass>.md (ADR-0014 §1), "
            "or — with --adr NNNN — at "
            "docs/decisions/reviews/adr-NNNN-<pass>.md (ADR-0020 OQ2, the "
            "ADR-side frame-critique evidence), or — with --bug NNN — at "
            "docs/bugs/reviews/bug-NNN-<pass>.md. Re-recording the same target "
            "overwrites in place — git history is the audit trail (ADR-0014 "
            "§4). The freeform summary body is required: pass "
            "--summary-file PATH, or --summary-file - to read it from stdin. "
            "stdin is never read implicitly (bug 017)."
        ),
    )
    # Slice 064-05: record-review takes EITHER a spec + slice pair (the
    # slice-evidence path) OR --adr NNNN (the ADR-side frame-critique
    # evidence path, ADR-0020 OQ2). The two targets are mutually exclusive:
    # spec/slice are optional positionals, and --adr lives in a
    # mutually-exclusive group with the spec positional so argparse rejects
    # passing both. record_review() also checks the spec+slice pair is
    # complete when --adr is absent.
    target = prec.add_mutually_exclusive_group()
    target.add_argument("spec", nargs="?", default=None, help="path to spec.md")
    target.add_argument(
        "--adr", default=None,
        help="4-digit ADR number (record an ADR-side verdict at "
             "docs/decisions/reviews/adr-NNNN-<pass>.md instead of a slice)",
    )
    target.add_argument(
        "--bug", default=None,
        help="bug id or docs/bugs/NNN-slug.md path (record a bug-side "
             "verdict at docs/bugs/reviews/bug-NNN-<pass>.md)",
    )
    prec.add_argument(
        "slice", nargs="?", default=None,
        help="slice name or fragment (case-insensitive substring); required "
             "with a spec, omit with --adr",
    )
    prec.add_argument(
        "--pass", dest="pass_name", required=True,
        choices=list(_evidence.PASSES),
        help="review pass type",
    )
    prec.add_argument(
        "--verdict", required=True, choices=list(_evidence.VERDICTS),
        help="declared verdict",
    )
    prec.add_argument(
        "--reviewer", required=True,
        help="reviewer source (e.g. jig:reviewer / general-purpose / "
             "pr-review / arch-review) — provenance, freeform",
    )
    prec.add_argument(
        "--prompt-source", required=True, dest="prompt_source",
        help="the command that built the reviewer prompt (reproducibility)",
    )
    prec.add_argument(
        "--summary-file", dest="summary_file", default=None,
        help=("path to the freeform verdict body; `-` reads stdin. "
              "Required — a verdict with no body is refused"),
    )
    prec.add_argument(
        "--tried", default=None,
        help="owner-review only: what the owner tried")
    prec.add_argument(
        "--surface", default=None,
        help="owner-review only: the device or surface the owner used")
    prec.add_argument(
        "--owner-quote", dest="owner_quote", default=None,
        help="owner-review only: the owner's reply, word for word")
    prec.add_argument(
        "--non-interactive", dest="non_interactive", action="store_true",
        help="declare no orchestrator (CI) — records substrate: non-interactive "
             "for a slice-keyed extensible pass (spec 096-05) when no "
             "`candidates` list was shown, so a legitimate no-selection run is "
             "not counted as the not-shown defect signal. If a list was shown "
             "and no config applies, the record says `shown` (bug 045). Never "
             "pass it in "
             "an orchestrated session.",
    )

    # Spec 124-01 / ADR-0069: the owner-review ask (a person answers).
    pown = sub.add_parser(
        "owner-review",
        help="print what to ask the owner for the owner-review pass, and "
             "stamp owner_review_asked_at on the slice (run it when asking)",
        description=(
            "Print the question to put to the owner of an "
            "`owner_review: true` slice, the rules for recording their "
            "answer, and the record-review command (ADR-0069). Side effect: "
            "stamps `owner_review_asked_at` on the slice, so an answer "
            "recorded before this run stops clearing until the owner's "
            "reply to this ask is recorded. Run it only when asking."),
    )
    pown.add_argument("spec", help="path to spec.md")
    pown.add_argument("slice", help="slice name or fragment")

    # Slice 045-02: validate the evidence set for a slice at a stage.
    pchk = sub.add_parser(
        "check-reviews",
        help="validate the review-evidence set for a slice; exit 2 on gaps",
        description=(
            "Validate the verdict files required to enter a transition "
            "stage (ADR-0014 §5). Exits 0 when the set clears, or 2 with "
            "actionable diagnostics for missing files, malformed "
            "frontmatter, unknown pass/verdict values, non-clearing "
            "(superseded-only) verdicts, and invalid slice targets."
        ),
    )
    pchk.add_argument("spec", help="path to spec.md")
    pchk.add_argument("slice",
                      help="slice name or fragment (case-insensitive substring)")
    pchk.add_argument(
        "--stage", default="REVIEWED",
        choices=["READY_FOR_REVIEW", "REVIEWED", "RECONCILED"],
        help="transition stage whose required passes to validate "
             "(READY_FOR_REVIEW gates frame-critique iff frame_review; "
             "default: REVIEWED)",
    )

    pt = sub.add_parser(
        "subagent-type",
        help="print the subagent_type name SKILL.md should pass to Task",
    )
    pt.add_argument(
        "mode",
        choices=["implementation", "reconciliation", "pr-review",
                 "arch-review", "design-review", "code-health",
                 "bug-review"],
        help=(
            "review mode (currently informational — every mode returns the "
            "same name; the choice exists for forward compatibility)"
        ),
    )

    return p


def main(argv: list) -> int:
    parser = _build_parser()
    try:
        ns = parser.parse_args(argv[1:])
    except SystemExit as exc:
        return int(exc.code) if exc.code is not None else 2

    # The `subagent-type` subcommand doesn't need a spec — handle it before
    # the spec-reading block below.
    if ns.command == "subagent-type":
        sys.stdout.write(detect_subagent_type() + "\n")
        return 0

    # Slice 045-02 evidence subcommands own their spec-not-found check and
    # their own exit codes (mirrors the prompt-builders' `return 2` on user
    # error / `return 1` on unexpected).
    if ns.command == "record-review":
        try:
            return record_review(ns)
        except ReviewError as exc:
            sys.stderr.write(f"{exc}\n")
            return 2
        except Exception as exc:  # noqa: BLE001
            sys.stderr.write(f"review.py failed: {exc}\n")
            return 1
    if ns.command == "owner-review":
        return owner_review_ask(ns)
    if ns.command == "check-reviews":
        try:
            return check_reviews(ns)
        except ReviewError as exc:
            sys.stderr.write(f"{exc}\n")
            return 2
        except Exception as exc:  # noqa: BLE001
            sys.stderr.write(f"review.py failed: {exc}\n")
            return 1

    # Slice 096-03: the candidate channel — enumeration + tiered print + sidecar.
    if ns.command == "candidates":
        try:
            return run_candidates(ns)
        except ReviewError as exc:
            sys.stderr.write(f"{exc}\n")
            return 2
        except Exception as exc:  # noqa: BLE001
            sys.stderr.write(f"review.py failed: {exc}\n")
            return 1

    # Slice 096-03: the three extensible passes route through the selection
    # seam (fail-fast + pick recording) rather than the generic builder block.
    if ns.command in ("pr-review", "arch-review", "code-health"):
        spec = Path(ns.spec)
        if not spec.is_file():
            sys.stderr.write(f"spec not found: {spec}\n")
            return 2
        try:
            return _run_pass_with_selection(ns, ns.command)
        except ReviewError as exc:
            sys.stderr.write(f"{exc}\n")
            return 2
        except Exception as exc:  # noqa: BLE001
            sys.stderr.write(f"review.py failed: {exc}\n")
            return 1

    if ns.command == "bug-review":
        bug = Path(ns.bug)
        if not bug.is_file():
            sys.stderr.write(f"bug not found: {bug}\n")
            return 2
        try:
            sys.stdout.write(build_bug_review_prompt(bug, ns.deliverables))
            return 0
        except ReviewError as exc:
            sys.stderr.write(f"{exc}\n")
            return 2
        except Exception as exc:  # noqa: BLE001
            sys.stderr.write(f"review.py failed: {exc}\n")
            return 1

    spec = Path(ns.spec)
    if not spec.is_file():
        sys.stderr.write(f"spec not found: {spec}\n")
        return 2

    # Slice 064-05: `frame-critique` accepts an ADR target (no slice). The
    # accept-gate's refusal advertises `review.py frame-critique <adr>`, so an
    # ADR is critiqued as its own deliverable — ADRs aren't sliced, so skip
    # find_slice_label (which would die on the missing `## Slice` headings).
    if ns.command == "frame-critique":
        adr_m = re.match(r"(?i)^adr-(\d{1,4})\b", spec.name)
        if adr_m:
            adr_label = f"ADR-{int(adr_m.group(1)):04d}"
            deliverables = ns.deliverables or [str(spec)]
            try:
                sys.stdout.write(
                    build_frame_critique_prompt(spec, adr_label, deliverables))
                return 0
            except ReviewError as exc:
                sys.stderr.write(f"{exc}\n")
                return 2
        # Spec target: slice + >=1 deliverable are both required (the
        # argparse positionals were relaxed to optional only to permit the
        # ADR form above, which defaults its deliverable to the ADR itself).
        if ns.slice is None:
            sys.stderr.write(
                "frame-critique on a spec requires a <slice> fragment (or pass "
                "an ADR path for an ADR frame-critique)\n")
            return 2
        if not ns.deliverables:
            sys.stderr.write(
                "frame-critique on a spec requires at least one deliverable "
                "path\n")
            return 2

    # pr-review / arch-review / code-health are intercepted above (the 096-03
    # selection seam); this block handles the remaining passes.
    try:
        # Bug 019: resolve WHAT the slice is called and WHERE it lives in one
        # step, and hand both to the builder — under file-per-slice layout the
        # slice is not in `spec`, and the read-only reviewer opens only what
        # the prompt names.
        slice_label, slice_path = find_slice_target(spec, ns.slice)
        if ns.command == "implementation":
            prompt = build_implementation_prompt(
                spec, slice_label, ns.deliverables, slice_path)
        elif ns.command == "design-review":
            prompt = build_design_review_prompt(
                spec, slice_label, ns.deliverables, slice_path)
        elif ns.command == "frame-critique":
            prompt = build_frame_critique_prompt(
                spec, slice_label, ns.deliverables, slice_path)
        else:
            prompt = build_reconciliation_prompt(spec, slice_label, slice_path)
        sys.stdout.write(prompt)
    except ReviewError as exc:
        sys.stderr.write(f"{exc}\n")
        return 2
    except Exception as exc:
        sys.stderr.write(f"review.py failed: {exc}\n")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
