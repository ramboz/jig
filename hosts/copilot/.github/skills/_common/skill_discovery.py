"""Shared skill-discovery primitives — spec 096-02 (ADR-0040 D2).

The zero-config richer-skill layer needs two deterministic, host-portable
primitives, built here so 096-03's candidate channel can compose them:

  1. **Name → path resolution across scopes** (`resolve_skill_path`): resolve a
     bare skill name to an existing `SKILL.md`, searching project → user →
     admin/plugin scope, on either host (Claude / Codex). Conservative on every
     error; `$HOME`-honoring; returns `None` on miss.
  2. **jig-baseline exclusion** (`is_jig_baseline_path`): jig's own shipped
     baselines are machine-identifiable *by path* — a `jig-`-prefixed dir at
     project scope (what `scaffold-init` writes; `migrate.py` already uses this
     discriminator), or a skill under a `jig` plugin directory at admin scope
     (the plugin is named `jig` on both hosts). No frontmatter marker is needed
     (ADR-0040 D2 / OQ4 resolved: a path test suffices, so no host-package
     regeneration and no forward-only migration problem).

Plus a tolerant frontmatter reader (`parse_skill_frontmatter`) that extracts
`name` + `description`, handling the plain / folded (`>`) / literal (`|`) YAML
scalar shapes both hosts' skills actually use — malformed / absent frontmatter
yields `None`, never an exception.

**The load-bearing exclusion invariant** (tested in 096-02): every user-facing
skill a jig scaffold writes at project scope is `jig-` prefixed, and the only
*unprefixed* things a scaffold writes carry no `SKILL.md` (the `_`-prefixed
shared modules and the Codex logical-name alias). So "a project-scope candidate
must carry a `SKILL.md`, and `jig-`-prefixed ones are jig's own" cleanly
separates jig baselines from genuine richer skills — for old AND new scaffolds,
with no migration.

`_common` is a LEAF: stdlib only (mirrors `project_layout.py`; note
`review_config` is NOT a leaf — it imports THIS module). `$HOME`-honoring
(`Path.home()`), so it is hermetically testable.
"""

from __future__ import annotations

import re
from pathlib import Path

# Host identifiers.
CLAUDE = "claude"
CODEX = "codex"

# The `jig-` project-scope prefix `scaffold-init` writes + `migrate.py` keys on.
_JIG_PREFIX = "jig-"
# The plugin directory name on both hosts (hosts/codex/plugins/jig,
# Claude plugin.json name "jig").
_JIG_PLUGIN_SEGMENT = "jig"
# Where Claude Code parks uninstalled/replaced plugins, under `plugins/`.
_TRASH_SEGMENT = ".trash"


def scope_roots(host: str, project_dir: Path, home: "Path | None" = None,
                admin_roots: "list[Path] | None" = None) -> "list[Path]":
    """The skill-container directories to search, in precedence order
    (project → user → admin/plugin), for `host`.

    `admin_roots` is injectable (hermetic tests supply their own); when omitted,
    host defaults are used. `home` defaults to `Path.home()` (honors `$HOME`)."""
    home = Path.home() if home is None else home
    project_dir = Path(project_dir)
    if host == CODEX:
        roots = [project_dir / ".agents" / "skills",
                 home / ".agents" / "skills"]
        admins = admin_roots if admin_roots is not None \
            else [Path("/etc/codex/skills")]
    else:  # CLAUDE
        roots = [project_dir / ".claude" / "skills",
                 home / ".claude" / "skills"]
        admins = admin_roots if admin_roots is not None \
            else _default_claude_admin_roots(home)
    roots.extend(admins)
    return roots


def _default_claude_admin_roots(home: Path) -> "list[Path]":
    """Best-effort installed-plugin skill roots for Claude: each plugin's
    `skills/` dir under `~/.claude/plugins`. jig's own cache layout nests a few
    levels (`plugins/cache/<mkt>/<plugin>/<ver>/skills`), so glob a couple of
    depths. Conservative: any glob error yields no admin roots.

    Claude Code parks uninstalled or replaced plugins under `plugins/.trash/`
    (bug 045). A trashed plugin is not installed, so its skills are never
    offered: any root with a `.trash` segment below `plugins/` is skipped."""
    base = home / ".claude" / "plugins"
    roots: list[Path] = []
    try:
        if not base.is_dir():
            return roots
        for pattern in ("*/skills", "*/*/skills", "*/*/*/skills",
                        "*/*/*/*/skills"):
            roots.extend(sorted(
                p for p in base.glob(pattern)
                if p.is_dir() and _TRASH_SEGMENT not in p.relative_to(base).parts
            ))
    except (OSError, ValueError):
        return []
    return roots


def _is_jig_plugin_segment(segment: str) -> bool:
    """True for jig's plugin directory name: `jig`, or Claude Code's suffixed
    variants of it (`jig~g2`, `jig~g4`: copies it keeps beside or in place of
    the plain name, bug 045)."""
    return (segment == _JIG_PLUGIN_SEGMENT
            or segment.startswith(_JIG_PLUGIN_SEGMENT + "~"))


def is_jig_baseline_path(skill_md: Path) -> bool:
    """True iff `skill_md` (a `.../<skill>/SKILL.md` path) is one of jig's own
    shipped baselines, identified purely by path (ADR-0040 D2):

      - its immediate skill directory is `jig-`-prefixed (project-scope
        scaffold copy — `.claude/skills/jig-pr-review/SKILL.md`), OR
      - a `jig` plugin directory appears **under a `plugins/` ancestor** on its
        path (admin/plugin scope — `.../plugins/**/jig/**/skills/<skill>/SKILL.md`;
        the jig plugin is named `jig` on both hosts, and Claude Code may suffix
        that directory as `jig~g2` / `jig~g4`, which counts too — bug 045).

    The admin test is **anchored to a `plugins/` ancestor** — NOT a bare `jig`
    segment anywhere — so a genuine richer skill at project scope inside a
    directory that merely happens to contain `jig` (jig's own repo while
    dogfooding, a checkout under `.../misc/jig/...`) is NOT misclassified as a
    baseline. Matching `jig` anywhere was a fail-*closed* false positive that
    would silently hide a genuine richer skill — the exact bug this spec exists
    to fix (caught by the 096-02 arch/craft passes).

    Conservative: any path error → False. False means "treat as a genuine
    candidate" — the safe direction, since a genuine richer skill is never
    wrongly hidden; a mis-shaped jig path merely slips through, which the
    project-scope `jig-` prefix and the invariant test guard against."""
    try:
        skill_md = Path(skill_md)
        skill_dir = skill_md.parent
        if skill_dir.name.startswith(_JIG_PREFIX):
            return True
        # Admin/plugin scope: a `jig` segment AT OR AFTER a `plugins/` ancestor.
        # (Above the skill dir itself — for a jig baseline the skill dir is the
        # unprefixed skill name inside the jig plugin, e.g.
        # .../plugins/**/jig/.../skills/pr-review.)
        parts = skill_dir.parent.parts
        if "plugins" in parts:
            plugins_idx = parts.index("plugins")
            if any(_is_jig_plugin_segment(seg)
                   for seg in parts[plugins_idx:]):
                return True
        return False
    except (OSError, ValueError):
        return False


def resolve_skill_path_any_host(name: str, *, project_dir: Path,
                                home: "Path | None" = None,
                                exclude_jig_baselines: bool = False
                                ) -> "str | None":
    """Resolve a bare skill `name` on EITHER host (Claude scopes first, then
    Codex), returning the first existing `SKILL.md` or `None`. Host-agnostic
    resolution for a config value that names a skill without knowing which host
    it is installed under (spec 096-01 config bare names — this closes the
    Codex bare-name seam 096-01 left open).

    Precedence is Claude-then-Codex, each host fully swept (project → user →
    admin) before the next. A config value names a *single* skill installed on
    whichever host the developer uses, so a same-name collision across BOTH
    hosts is pathological; the deterministic Claude-first order is the documented
    tiebreak rather than a host-adaptive heuristic."""
    for host in (CLAUDE, CODEX):
        got = resolve_skill_path(
            name, host=host, project_dir=project_dir, home=home,
            exclude_jig_baselines=exclude_jig_baselines,
        )
        if got is not None:
            return got
    return None


def resolve_skill_path(name: str, *, host: str, project_dir: Path,
                       home: "Path | None" = None,
                       admin_roots: "list[Path] | None" = None,
                       exclude_jig_baselines: bool = False) -> "str | None":
    """Resolve a bare skill `name` to an existing `SKILL.md`, searching scopes in
    precedence order (project → user → admin). Returns the first match as a
    string, or `None` when unresolvable.

    `exclude_jig_baselines=True` skips any match that `is_jig_baseline_path`
    identifies as jig's own — the DISCOVERY mode (a jig baseline must never be
    offered back as "richer"). Config resolution (096-01) uses the default
    `False` — explicit config overrides exclusion.

    Conservative on every error (a `stat`/permissions failure on one scope never
    raises — that scope is skipped). Deterministic + order-stable for a given
    filesystem state."""
    for root in scope_roots(host, project_dir, home, admin_roots):
        try:
            candidate = Path(root) / name / "SKILL.md"
            if not candidate.is_file():
                continue
            if exclude_jig_baselines and is_jig_baseline_path(candidate):
                continue
            return str(candidate)
        except (OSError, ValueError):
            continue
    return None


# -- candidate enumeration + tiering (spec 096-03, ADR-0040 D3) ------------

# Category triggers: phrases whose presence in a skill's description indicates
# it plausibly performs that review category. Recall-oriented — deliberately
# broad; precision comes from the incidental-demotion pass below, and the final
# PICK is the orchestrator's (a miss only demotes to `speculative`, still
# visible + pickable — ADR-0040 D3).
_CATEGORY_TRIGGERS = {
    "pr_review": (
        "pr review", "pull request review", "code review", "diff review",
        "merge request review", "review this pr", "review the pr",
        "review changes", "review changeset", "review the diff",
        "reviewing pull requests",
    ),
    "arch_review": (
        "architecture review", "arch review", "design review", "rfc review",
        "technical design", "system design", "design doc", "design document",
        "design documentation",
        "adr review",
        "review this design", "architecture proposal",
    ),
    "code_health": (
        "code health", "code quality", "static analysis", "linting",
        "complexity", "duplication", "tech debt", "technical debt",
        "maintainability", "code smell",
    ),
}

# Incidental markers: a description that carries a category trigger but is
# primarily a BRIEFING / DIGEST / NOTIFICATION tool (it *mentions* reviews
# rather than *performing* them) is demoted to `speculative`. A marker in the
# headline demotes the skill; elsewhere it voids only its own sentence (bug
# 045 — see `_classify_for_category`). These are
# domain-general signals, not corpus-specific names (the 096-02 spike's
# `morning-github` false positive said it "stages draft PR reviews" — a
# briefing that stages drafts, not a reviewer). Kept off the pick path so a
# wrong demotion is never fatal.
_INCIDENTAL_MARKERS = (
    "briefing", "digest", "stage draft", "staging draft", "roundup",
    "stand-up", "standup", "summariz", "notification", "daily note",
    "morning ", "news radar", "inbox",
)


# Negation cues (bug 045). A sentence that names a review category only to
# say the skill does NOT do it ("Do not use for ad-hoc code review", "not a
# PR reviewer") put three unrelated skills in the high-confidence tier. Two
# kinds of cue, both narrow on purpose, since a too-broad cue demotes real
# reviewers ("Deep PR review so you don't merge regressions"):
#   - a FORWARD cue negates the rest of its sentence, from the cue on. Text
#     before it still counts, so "Code review for diffs, not for docs" keeps
#     its trigger. Only a negated *use* verb counts ("do not use", "don't
#     fire", "never invoke"), plus "not (meant) for" and "is not a".
#   - a WHOLE-clause cue negates its `;`-clause wherever it sits:
#     `"code review" — out of scope`, "that's a separate workflow". The
#     other clauses of the sentence still count ("Code review for PRs;
#     style nits are out of scope").
# A negated sentence ending in `:` ("Do NOT fire on:", "Out of scope:") also
# negates the bullets that follow it.
_NEGATION_FORWARD_RE = re.compile(
    r"\b(?:(?:do|does|should|must) not|don't|doesn't|shouldn't|never)"
    r"(?:\s+\w+){0,2}?\s+"
    r"(?:use[sd]?|using|fire[sd]?|firing|trigger(?:s|ed|ing)?|invoke[sd]?"
    r"|invoking|appl(?:y|ies|ied|ying)|handle[sd]?|handling"
    r"|cover(?:s|ed|ing)?|run(?:s|ning)?|perform(?:s|ed|ing)?)\b"
    r"|\bnot (?:used |meant |intended |designed )?for\b"
    r"|\b(?:is not|isn't) an?\b")
_NEGATION_WHOLE_RE = re.compile(
    r"\b(?:out of scope|not in scope|separate workflow)\b")
# Sentence boundary: `.`, `!` or `?` then whitespace, except after a common
# abbreviation ("e.g. code review" is one sentence). `;` is not a boundary:
# "Do not use for: a; b; c" is one negated list.
_SENTENCE_SPLIT_RE = re.compile(
    r"(?<=[.!?])(?<!e\.g\.)(?<!i\.e\.)(?<!\bvs\.)\s+")
_BULLET_RE = re.compile(r"^\s*(?:[-*•]|\d+[.)])\s+")
# A trigger matches on word boundaries, allowing common suffixes, so
# "review this pr" no longer matches "review this prompt" (bug 045) while
# "PR reviews" / "code reviewer" still count.
_TRIGGER_SUFFIX = r"(?:s|es|er|ers|ed|ing)?\b"
_TRIGGER_RES = {
    category: tuple(re.compile(r"\b" + re.escape(t) + _TRIGGER_SUFFIX)
                    for t in triggers)
    for category, triggers in _CATEGORY_TRIGGERS.items()
}


def _segments(desc: str) -> "list[tuple[str, bool]]":
    """Split a lowercased description into `(sentence, is_bullet)` pairs.

    Lines are first joined into logical lines, so a hard-wrapped `|` literal
    description reads as prose: a new logical line starts only at a bullet or
    after a blank line. (A line after a `…:` header joins it, so an
    un-bulleted item under "Do NOT fire on:" stays negated.) A bullet's marker
    (`-`, `*`, `•`, `1.`, `1)`) is stripped before the sentence split, so a
    numbered bullet is not cut at its own `1.`."""
    logical: list[tuple[str, bool]] = []
    cur: list[str] = []
    cur_bullet = False

    def flush():
        if cur:
            logical.append((" ".join(cur), cur_bullet))
            cur.clear()

    for line in desc.split("\n"):
        text = line.strip()
        if not text:
            flush()
            continue
        bullet = _BULLET_RE.match(line)
        if bullet or not cur:
            flush()
            cur_bullet = bool(bullet)
            if bullet:
                text = line[bullet.end():].strip()
        cur.append(text)
    flush()
    return [(s, is_bullet) for text, is_bullet in logical
            for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]


def _affirmative_segments(segments: "list[tuple[str, bool]]") -> "list[str]":
    """The affirmative part of each sentence: a `;`-clause with a whole-clause
    cue is dropped, a forward cue cuts the sentence at the cue, and the
    bullets under a negated `...:` header are dropped (see
    `_NEGATION_FORWARD_RE`)."""
    kept: list[str] = []
    in_negated_list = False
    for seg, is_bullet in segments:
        if in_negated_list and is_bullet:
            continue
        header = seg.rstrip().endswith(":")
        negated = False
        if _NEGATION_WHOLE_RE.search(seg):
            negated = True
            seg = ";".join(c for c in seg.split(";")
                           if not _NEGATION_WHOLE_RE.search(c))
        cue = _NEGATION_FORWARD_RE.search(seg)
        if cue:
            negated = True
            seg = seg[:cue.start()]
        in_negated_list = negated and header
        if seg.strip():
            kept.append(seg)
    return kept


def _classify_for_category(description: str, category: str) -> bool:
    """True iff `description` is HIGH-CONFIDENCE for `category`.

    The description is read sentence by sentence (bug 045):
      - the part of a sentence that says the skill does NOT do something is
        ignored (`_affirmative_segments`);
      - a trigger must match on word boundaries (`_TRIGGER_RES`);
      - an incidental marker in the headline (the first sentence) demotes
        the skill: it is primarily a briefing or digest. A marker elsewhere
        disqualifies its own sentence, and demotes the skill only when the
        headline names no trigger. So a reviewer whose description also
        mentions a review "inbox" stays high-confidence, and "Your GitHub
        day at a glance. … daily digest. Flags PRs awaiting code review."
        does not.

    Precision governs *tiering*, never the pick (ADR-0040 D3)."""
    desc = (description or "").lower().replace("’", "'")
    patterns = _TRIGGER_RES.get(category, ())
    segments = _segments(desc)
    if not segments:
        return False
    headline = segments[0][0]
    if any(m in headline for m in _INCIDENTAL_MARKERS):
        return False
    affirmative = _affirmative_segments(segments)
    if not any(any(p.search(seg) for p in patterns)
               and not any(m in seg for m in _INCIDENTAL_MARKERS)
               for seg in affirmative):
        return False
    headline_names_category = any(
        p.search(seg) for seg in _affirmative_segments(segments[:1])
        for p in patterns)
    return headline_names_category or not any(
        m in seg for seg in affirmative for m in _INCIDENTAL_MARKERS)


def enumerate_candidates(category: str, *, project_dir: Path,
                         home: "Path | None" = None,
                         admin_roots: "list[Path] | None" = None,
                         hosts: "tuple | None" = None) -> "list[dict]":
    """Enumerate all non-baseline skills across scopes on the given hosts and
    return them TIERED for `category` (spec 096-03 AC1). Each entry is
    `{"name", "description", "path", "tier"}` where `tier` is `high-confidence`
    or `speculative`. Recall-oriented — it MAY over-offer into speculative; it
    MUST NOT be the thing that picks.

    Deterministic + order-stable: candidates are de-duplicated by name
    (most-specific scope wins) and sorted (high-confidence first, then by name).
    Baselines (`is_jig_baseline_path`) are excluded. Conservative on every
    filesystem error (a bad scope is skipped, never raised)."""
    if category not in _CATEGORY_TRIGGERS:
        raise ValueError(f"unknown category {category!r}; expected one of "
                         f"{', '.join(_CATEGORY_TRIGGERS)}")
    hosts = hosts or (CLAUDE, CODEX)
    seen: dict = {}  # name -> entry (first, most-specific, wins)
    for host in hosts:
        for root in scope_roots(host, project_dir, home, admin_roots):
            try:
                if not Path(root).is_dir():
                    continue
                entries = sorted(Path(root).iterdir(), key=lambda p: p.name)
            except OSError:
                continue
            for skill_dir in entries:
                try:
                    md = skill_dir / "SKILL.md"
                    if not md.is_file() or is_jig_baseline_path(md):
                        continue
                    fm = parse_skill_frontmatter(md.read_text(encoding="utf-8"))
                except (OSError, ValueError, UnicodeDecodeError):
                    continue
                if not fm:
                    continue
                name = fm.get("name") or skill_dir.name
                if name in seen:
                    continue  # most-specific scope already claimed this name
                desc = fm.get("description", "")
                tier = ("high-confidence"
                        if _classify_for_category(desc, category)
                        else "speculative")
                seen[name] = {"name": name, "description": desc,
                              "path": str(md), "tier": tier}
    ordered = sorted(
        seen.values(),
        key=lambda e: (0 if e["tier"] == "high-confidence" else 1, e["name"]),
    )
    return ordered


# -- tolerant name/description frontmatter reader (AC2) --------------------

_FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.DOTALL)


def parse_skill_frontmatter(text: str) -> "dict | None":
    """Extract `{'name': ..., 'description': ...}` from a SKILL.md's leading
    frontmatter, tolerating plain, folded (`>`) and literal (`|`) block scalars.

    Returns `None` when there is no frontmatter block. Missing keys are simply
    absent from the returned dict (never an exception). Never raises on a
    malformed body — best-effort extraction only."""
    m = _FM_RE.match(text or "")
    if not m:
        return None
    body = m.group(1)
    lines = body.splitlines()
    out: dict = {}
    i = 0
    n = len(lines)
    while i < n:
        line = lines[i]
        if line.startswith((" ", "\t")) or ":" not in line:
            i += 1
            continue
        key, _, rest = line.partition(":")
        key = key.strip()
        rest = rest.strip()
        if key not in ("name", "description"):
            i += 1
            continue
        if rest in (">", "|", ">-", "|-", ">+", "|+"):
            # Block scalar: gather subsequent more-indented lines.
            block: list[str] = []
            j = i + 1
            while j < n and (lines[j].startswith((" ", "\t")) or
                             not lines[j].strip()):
                block.append(lines[j].strip())
                j += 1
            if rest.startswith("|"):
                # Literal: keep blank lines, which separate paragraphs and
                # end a bullet list (bug 045 tiering reads them).
                out[key] = "\n".join(block).strip()
            else:
                out[key] = " ".join(b for b in block if b).strip()
            i = j
            continue
        # Plain scalar, optionally quoted.
        out[key] = rest.strip().strip('"').strip("'")
        i += 1
    return out
