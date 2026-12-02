"""Profile pinning for the real-CLI driver (125-01b, O2 profile requirement). Offline only: no credential, no network.

 * `disable_builtin_skills`: the CLI-bundled builtin skills are disabled with the CLI's own command
   (`copilot skill disable <name>`, run under the run's temp home) BEFORE launch; failure is fail-closed.
 * `ProfileWatch`: parses the run's JSONL stream (`session.skills_loaded`, `session.custom_agents_updated`,
   `session.managed_settings_resolved`, `instruction.update`). Any ENABLED skill or any agent whose source is not the pinned
   jig snapshot is a profile violation (the driver kills the process group, like a model-identity violation).
 * `instruction_inventory`: `copilot instruction list` / `skill list` with the pinned CLI, a temp home and the export repo as
   cwd. Inventory only; custom-instruction sources (the case repo's AGENTS.md/CLAUDE.md) are part of the case, not the profile.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path

import common

BUILTIN_SKILLS = ("customize-cloud-agent", "github-pr-media", "pr-stack")  # CLI-bundled (pinned 1.0.115-7 .../builtin/)


class ProfilePinError(Exception):
    """A pre-launch profile pin could not be established: the run must not start (fail closed)."""


def _run(cli: Path, args: list[str], env: dict, cwd: Path, timeout: float = 60) -> subprocess.CompletedProcess:
    return subprocess.run([str(cli), *args], env=env, cwd=str(cwd), capture_output=True, text=True, timeout=timeout,
                          stdin=subprocess.DEVNULL)


def offline_env(env: dict) -> dict:
    """The launch env minus anything credential-shaped, plus a dead proxy so a surprise network call cannot leave the machine."""
    e = {k: v for k, v in env.items() if k not in ("COPILOT_GITHUB_TOKEN", "GH_TOKEN", "GITHUB_TOKEN")}
    for k in ("HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY"):
        e[k] = "http://127.0.0.1:9"
    return e


def disable_builtin_skills(cli: Path, env: dict, cwd: Path, copilot_home: Path, names=BUILTIN_SKILLS) -> dict:
    """`copilot skill disable <name>` for each builtin, then `copilot skill list` must show each as `(disabled)`."""
    e = offline_env(env)
    cmds = []
    for n in names:
        try:
            r = _run(cli, ["skill", "disable", n], e, cwd)
        except (OSError, subprocess.TimeoutExpired) as ex:
            raise ProfilePinError(f"`skill disable {n}` could not run: {type(ex).__name__}") from None
        cmds.append({"cmd": f"copilot skill disable {n}", "exit": r.returncode, "stdout": common.sanitize_text(r.stdout.strip())[:200]})
        if r.returncode != 0 or f'Disabled skill "{n}"' not in r.stdout:
            raise ProfilePinError(f"`skill disable {n}` did not confirm (exit {r.returncode})")
    try:
        lst = _run(cli, ["skill", "list"], e, cwd)
    except (OSError, subprocess.TimeoutExpired) as ex:
        raise ProfilePinError(f"`skill list` could not run: {type(ex).__name__}") from None
    state = {}
    for n in names:
        m = re.search(rf"^\s*{re.escape(n)}( \(disabled\))? - ", lst.stdout, re.M)
        state[n] = "disabled" if (m and m.group(1)) else "ENABLED" if m else "missing-from-list"
    settings = Path(copilot_home) / "settings.json"
    written = settings.read_text() if settings.is_file() else ""
    rec = {"method": "copilot skill disable (CLI-supported control)", "commands": cmds, "state_after": state,
           "wrote": {"file": "<COPILOT_HOME>/settings.json", "sha256": common.sha256_bytes(written.encode()),
                     "content": json.loads(written) if written.strip().startswith("{") else written[:200]}}
    if any(v == "ENABLED" for v in state.values()):
        raise ProfilePinError(f"builtin skills still enabled after disable: {state}")
    rec["all_disabled"] = all(v == "disabled" or v == "missing-from-list" for v in state.values())
    return rec


def snapshot_agent_names(snapshot: Path) -> set[str]:
    names: set[str] = set()
    for f in sorted(Path(snapshot).rglob("*.agent.md")) + sorted(Path(snapshot).rglob("agents/*.md")):
        text = f.read_text(errors="replace")
        m = re.match(r"---\n(.*?)\n---", text, re.S)
        nm = re.search(r"^name:\s*(\S+)\s*$", m.group(1), re.M) if m else None
        names.add(nm.group(1) if nm else f.name.split(".")[0])
    return names


class ProfileWatch:
    """Feed it the candidate's stdout lines. `violations` stays empty only for a jig-snapshot-only profile."""

    def __init__(self, snapshot: Path, on_violation=None):
        self.snapshot = os.path.realpath(snapshot)
        self.agent_names = snapshot_agent_names(Path(snapshot))
        self.on_violation = on_violation
        self.violations: list[dict] = []
        self.skills: list[dict] = []
        self.agents: list[dict] = []
        self.managed_settings: dict | None = None
        self.instruction_updates: list[dict] = []
        self.skills_seen = False

    def _violate(self, v: dict) -> None:
        first = not self.violations
        self.violations.append(v)
        if first and self.on_violation:
            try:
                self.on_violation(v)
            except Exception:  # noqa: BLE001
                pass

    def _in_snapshot(self, path: str) -> bool:
        rp = os.path.realpath(path) if path else ""
        return bool(rp) and (rp == self.snapshot or rp.startswith(self.snapshot + os.sep))

    def feed(self, line: str) -> None:
        if not line.startswith("{"):
            return
        try:
            ev = json.loads(line)
        except ValueError:
            return
        t, data = ev.get("type"), ev.get("data") or {}
        if t == "session.skills_loaded":
            self.skills_seen = True
            for s in data.get("skills") or []:
                path = str(s.get("path") or "")
                row = {"name": s.get("name"), "source": s.get("source"), "enabled": bool(s.get("enabled")),
                       "path": path, "in_pinned_snapshot": self._in_snapshot(path), "sha256": None}
                try:
                    row["sha256"] = common.sha256_file(Path(path)) if path and Path(path).is_file() else None
                except OSError:
                    pass
                self.skills.append(row)
                if row["enabled"] and not (row["source"] == "plugin" and row["in_pinned_snapshot"]):
                    self._violate({"kind": "skill", "name": row["name"], "source": row["source"],
                                   "reason": "enabled skill not from the pinned jig snapshot"})
        elif t == "session.custom_agents_updated":
            for a in data.get("agents") or []:
                row = {"id": a.get("id"), "name": a.get("name"), "source": a.get("source")}
                self.agents.append(row)
                short = str(a.get("name") or "").split(":")[-1]
                if not (a.get("source") == "plugin" and short in self.agent_names):
                    self._violate({"kind": "agent", "name": a.get("name"), "source": a.get("source"),
                                   "reason": "agent not from the pinned jig snapshot"})
        elif t == "session.managed_settings_resolved":
            self.managed_settings = {k: data.get(k) for k in ("source", "serverManaged", "deviceManaged", "clientManaged", "managedKeys",
                                                              "failClosed")}
            self.managed_settings["settings"] = data.get("settings")
        elif t == "instruction.update":
            self.instruction_updates.append({"name": data.get("name"), "authority": data.get("authority"),
                                             "lifetime": data.get("lifetime")})

    def report(self, *, require_skills_event: bool = True) -> dict:
        unverified = require_skills_event and not self.skills_seen
        return {"verified": not self.violations and not unverified, "skills_loaded_event_seen": self.skills_seen,
                "violations": self.violations,
                "problem": ("no session.skills_loaded event: profile could not be verified" if unverified else None),
                "skills": self.skills, "agents": self.agents,
                "enabled_skill_count": sum(1 for s in self.skills if s["enabled"]),
                "managed_settings_resolved": self.managed_settings,
                "instruction_updates": self.instruction_updates}


def instruction_inventory(cli: Path, env: dict, repo: Path) -> dict:
    """`copilot instruction list` (+ --json) and `copilot skill list`: inventory only (no `--no-custom-instructions`)."""
    e = offline_env(env)
    out: dict = {}
    for key, args in (("instruction_list", ["instruction", "list"]), ("instruction_list_json", ["instruction", "list", "--json"]),
                      ("skill_list", ["skill", "list"])):
        r = _run(cli, args, e, repo)
        txt = common.sanitize_text(r.stdout)
        out[key] = {"exit": r.returncode, "output": txt[:3000] if key != "skill_list" else
                    [ln.split(" - ")[0].strip() for ln in txt.splitlines() if " - " in ln]}
    srcs = {}
    for m in re.finditer(r"^\s*[•*-]\s+(\S+)\s*$", out["instruction_list"]["output"], re.M):
        p = Path(repo) / m.group(1)
        if p.is_file():
            srcs[m.group(1)] = common.sha256_file(p)
    out["instruction_source_sha256"] = srcs
    out["note"] = ("instruction sources are the case repo's own files (part of the case, not the profile); inventory only, "
                   "`--no-custom-instructions` is not used")
    return out
