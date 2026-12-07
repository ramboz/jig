"""Adopter launch repair: a launch-owned, immutable runtime overlay (spec 125, adopter comparison R1).

The candidate launch gave the pinned jig snapshot to the CLI with `--plugin-dir`, but jig's own routes need two things the host does not
provide: a discoverable runtime for `jig_root.py` (`$COPILOT_HOME/installed-plugins/*/jig`) and, for the adopter's literal
`python3 skills/spec-workflow/workflow.py` route, a `skills/` entry in the working directory. This module adds exactly those two
symlinks, both pointing at the frozen read-only snapshot, plus Seatbelt rules that stop the candidate from moving them, plus a
selected python the sandbox can run. It edits no pinned byte and no target file. The overlay is the same for both arms.
"""
import os
import shutil
from pathlib import Path

import isolation
import seatbelt

PLUGIN_LINK = ("installed-plugins", "_direct", "jig")


class OverlayRefusal(Exception):
    pass


def selected_python() -> Path:
    """A real python3 binary. /usr/bin/python3 and pyenv shims are scripts or xcode-select shims that cannot run in the sandbox."""
    import sys
    found = shutil.which("python3") or ""
    for raw in (os.environ.get("V3POC_PYTHON", ""), found, "/opt/homebrew/opt/python@3.14/bin/python3", sys.executable):
        if not raw:
            continue
        c = Path(os.path.realpath(raw))
        if c.is_file() and not str(c).startswith("/usr/bin") and c.read_bytes()[:2] != b"#!":
            return c
    raise OverlayRefusal("no real python3 binary found (shims cannot run in the sandbox)")


def python_bin_dir() -> str:
    return str(selected_python().parent)


def python_read_allow() -> list[Path]:
    return isolation._runtime_dirs(str(selected_python()))


def plan_overlay(*, copilot_home: Path, repo: Path, snapshot: Path) -> list[dict]:
    snapshot, repo, copilot_home = Path(snapshot), Path(repo), Path(copilot_home)
    skills = snapshot / ".github" / "skills"
    if not (skills / "spec-workflow" / "workflow.py").is_file() or not (snapshot / ".plugin" / "plugin.json").is_file():
        raise OverlayRefusal("snapshot lacks .github/skills/spec-workflow/workflow.py or .plugin/plugin.json")
    return [{"path": copilot_home.joinpath(*PLUGIN_LINK), "target": snapshot},
            {"path": repo / "skills", "target": skills}]


def apply_overlay(plan: list[dict]) -> list[dict]:
    """Refuse every collision before writing anything, then create the symlinks."""
    for e in plan:
        if os.path.lexists(e["path"]):
            raise OverlayRefusal(f"overlay path already exists: {e['path']}")
    for e in plan:
        e["path"].parent.mkdir(parents=True, exist_ok=True)
        os.symlink(e["target"], e["path"])
    return plan


def _real_parent(p: Path) -> Path:
    return Path(os.path.realpath(p.parent)) / p.name


def overlay_rules(plan: list[dict], *, repo: Path, copilot_home: Path) -> list[str]:
    """Seatbelt deny rules, emitted after the rw allows (the last matching rule wins). The symlinks live in writable roots, so the
    candidate must not be able to unlink, replace, repoint or rename them, nor swap the directories that hold them."""
    rules = []
    for e in plan:
        rules.append(f"(deny file-write* (literal {seatbelt.q(_real_parent(e['path']))}))")
    rules.append(f"(deny file-write* (subpath {seatbelt.q(_real_parent(Path(copilot_home) / 'installed-plugins'))}))")
    rules.append(f"(deny file-write-unlink (literal {seatbelt.q(os.path.realpath(repo))}))")
    rules.append(f"(deny file-write-unlink (literal {seatbelt.q(os.path.realpath(copilot_home))}))")
    return rules


def launch_extras(plan: list[dict], *, repo: Path, copilot_home: Path) -> dict:
    """What the existing driver profile needs on top: python read/exec, the overlay deny rules."""
    py = selected_python()
    return {"extra_read_allow": python_read_allow(), "extra_exec": [str(py)], "extra_path": str(py.parent),
            "extra_permits": tuple(overlay_rules(plan, repo=repo, copilot_home=copilot_home))}


def test_profile(*, workspace: Path, snapshot: Path, copilot_home: Path, repo: Path, plan: list[dict]) -> str:
    """Minimal deny-default profile for the boundary tests: the real isolation backend plus the overlay extras."""
    x = launch_extras(plan, repo=repo, copilot_home=copilot_home)
    rw = f"(allow file-read* file-write* (subpath {seatbelt.q(os.path.realpath(copilot_home))}))"
    return isolation.worker_profile(workspace=workspace, ports=[], read_allow=[*isolation.node_read_allow(), *x["extra_read_allow"]],
                                    read_only=[snapshot], exec_allow=[*isolation.SHELL_EXEC, *x["extra_exec"]],
                                    extra_rules=[rw, *x["extra_permits"]])
