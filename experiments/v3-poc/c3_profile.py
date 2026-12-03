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


B_ALLOWED = ("start", "spec-workflow", "tdd-loop", "bug-fix", "independent-review", "memory-sync")  # profile B's enabled jig skills


def _bare(name, plugin_name: str | None) -> str:
    """`jig:start` and `start` are the same skill; only `jig:` and the manifest's own plugin name are accepted as prefixes."""
    name = str(name or "")
    for pre in {"jig:", f"{plugin_name}:" if plugin_name else "jig:"}:
        if name.startswith(pre):
            return name[len(pre):]
    return name


def _missing_allowed(enabled_names, allowed, plugin_name) -> list[str]:
    have = {_bare(n, plugin_name) for n in enabled_names}
    return sorted(set(allowed) - have)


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


def disable_builtin_skills(cli: Path, env: dict, cwd: Path, copilot_home: Path, names=BUILTIN_SKILLS, *, plugin_dir: Path | None = None,
                           strict: bool = False) -> dict:
    """`copilot skill disable <name>` for each builtin, then `copilot skill list` must show each as `(disabled)`.
    Profile B (plugin_dir set, strict): the names are plugin skills, so every command carries `--plugin-dir` and every name must be
    listed as `(disabled)`; a name missing from the list is a failure, not a tolerated gap."""
    pre = ["--plugin-dir", str(plugin_dir)] if plugin_dir else []
    ch = Path(copilot_home).resolve()
    if env.get("COPILOT_HOME") is None or Path(env["COPILOT_HOME"]).resolve() != ch:
        raise ProfilePinError("COPILOT_HOME in the launch env is not the run's copilot-home")
    if not ch.parent.name.startswith("v3p-") or ch.name != "copilot-home":
        raise ProfilePinError("copilot-home is not inside a run base")
    e = offline_env(env)
    cmds = []
    for n in names:
        try:
            r = _run(cli, [*pre, "skill", "disable", n], e, cwd)
        except (OSError, subprocess.TimeoutExpired) as ex:
            raise ProfilePinError(f"`skill disable {n}` could not run: {type(ex).__name__}") from None
        cmds.append({"cmd": f"copilot skill disable {n}", "exit": r.returncode, "stdout": common.sanitize_text(r.stdout.strip())[:200]})
        if r.returncode != 0 or f'Disabled skill "{n}"' not in r.stdout:
            raise ProfilePinError(f"`skill disable {n}` did not confirm (exit {r.returncode})")
    try:
        lst = _run(cli, [*pre, "skill", "list"], e, cwd)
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
    if strict and any(v != "disabled" for v in state.values()):
        raise ProfilePinError(f"skills not confirmed disabled: {sorted(k for k, v in state.items() if v != 'disabled')}")
    rec["all_disabled"] = all(v == "disabled" or v == "missing-from-list" for v in state.values())
    return rec


def skill_inventory(cli: Path, env: dict, cwd: Path, snapshot: Path, *, allowed=None) -> dict:
    """Pre-launch, run-home-scoped `copilot --plugin-dir <snapshot> skill list --json` (same env/home/cwd as the run, dead proxy, no
    credential). Independent of the stream's `session.skills_loaded` event (absent in the third smoke). Never raises: any problem
    yields verified=False with a reason."""
    rec: dict = {"method": "copilot --plugin-dir <snapshot> skill list --json (pre-launch, run home, case repo cwd)", "verified": False,
                 "skills": [], "violations": [], "problem": None}
    try:
        r = _run(cli, ["--plugin-dir", str(snapshot), "skill", "list", "--json"], offline_env(env), cwd)
        if r.returncode != 0:
            rec["problem"] = f"skill list exit {r.returncode}"
            return rec
        rows = json.loads(r.stdout)
        if not isinstance(rows, list):
            rec["problem"] = "skill list --json is not a list"
            return rec
        snap = os.path.realpath(snapshot)
        pname = snapshot_plugin_name(Path(snapshot))
        for x in rows:
            if not isinstance(x, dict) or not isinstance(x.get("name"), str):
                rec["problem"] = "skill list entry malformed"
                return rec
            path = str(x.get("path") or "")
            rp = os.path.realpath(path) if path else ""
            inside = bool(rp) and (rp == snap or rp.startswith(snap + os.sep))
            row = {"name": x["name"], "source": x.get("source"), "enabled": x.get("enabled", True) is not False, "path": path,
                   "in_pinned_snapshot": inside, "sha256": None}
            for f in (Path(path) / "SKILL.md", Path(path)):
                try:
                    if f.is_file():
                        row["sha256"] = common.sha256_file(f)
                        break
                except OSError:
                    pass
            rec["skills"].append(row)
            if row["enabled"] and not (inside and row["source"] == "plugin"):  # parity with the stream check
                rec["violations"].append({"name": row["name"], "source": row["source"], "path": path,
                                          "reason": "enabled skill not a plugin skill under the pinned jig snapshot"})
            elif allowed is not None and row["enabled"] and _bare(row["name"], pname) not in allowed:
                rec["violations"].append({"name": row["name"], "source": row["source"], "path": path,
                                          "reason": "enabled skill outside the profile's allowed set"})
        if not any(k["enabled"] and k["in_pinned_snapshot"] and k["source"] == "plugin" for k in rec["skills"]):
            rec["problem"] = "no enabled skill from the pinned snapshot was listed (cannot verify)"
            return rec
        if allowed is not None:
            gone = _missing_allowed([k["name"] for k in rec["skills"] if k["enabled"] and k["in_pinned_snapshot"]], allowed, pname)
            if gone:
                rec["problem"] = f"allowed skill(s) not enabled: {gone}"
                return rec
        rec["verified"] = not rec["violations"]
    except Exception as e:  # noqa: BLE001 - fail closed
        rec["problem"] = f"skill inventory failed: {type(e).__name__}"
    return rec


def snapshot_agent_names(snapshot: Path) -> set[str]:
    names: set[str] = set()
    for f in sorted(Path(snapshot).rglob("*.agent.md")) + sorted(Path(snapshot).rglob("agents/*.md")):
        text = f.read_text(errors="replace")
        m = re.match(r"---\n(.*?)\n---", text, re.S)
        nm = re.search(r"^name:\s*(\S+)\s*$", m.group(1), re.M) if m else None
        names.add(nm.group(1) if nm else f.name.split(".")[0])
    return names


def snapshot_plugin_name(snapshot: Path) -> str | None:
    """The jig plugin's own name from the snapshot manifest (`.plugin/plugin.json` or `plugin.json`), else None."""
    for rel in (".plugin/plugin.json", "plugin.json", ".github/plugin/plugin.json"):
        f = Path(snapshot) / rel
        if f.is_file():
            try:
                n = json.loads(f.read_text()).get("name")
            except (ValueError, OSError, AttributeError):
                continue
            if isinstance(n, str) and n:
                return n
    return None


class ProfileWatch:
    """Feed it the candidate's stdout lines. `violations` stays empty only for a jig-snapshot-only profile."""

    def __init__(self, snapshot: Path, on_violation=None, allowed=None):
        self.allowed = tuple(allowed) if allowed is not None else None
        self.snapshot = os.path.realpath(snapshot)
        self.agent_names = snapshot_agent_names(Path(snapshot))
        self.plugin_name = snapshot_plugin_name(Path(snapshot))
        self.on_violation = on_violation
        self.violations: list[dict] = []
        self.skills: list[dict] = []
        self.agents: list[dict] = []
        self.managed_settings: dict | None = None
        self.instruction_updates: list[dict] = []
        self.skills_seen = False
        self.unparsed: list[str] = []  # reasons the stream could not be fully checked (fail closed)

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

    def _unverified(self, why: str) -> None:
        first = not self.unparsed
        self.unparsed.append(why)
        if first and self.on_violation:
            try:
                self.on_violation({"kind": "unverifiable", "name": why, "source": None,
                                   "reason": "profile event could not be checked: fail closed"})
            except Exception:  # noqa: BLE001
                pass

    def feed(self, line: str) -> None:
        """Never raises: any parse/shape problem marks the profile unverified (and fires the early kill)."""
        try:
            self._feed(line)
        except Exception as e:  # noqa: BLE001
            self._unverified(f"feed-exception:{type(e).__name__}")

    def _feed(self, line: str) -> None:
        if not line.startswith("{"):
            return
        try:
            ev = json.loads(line)
        except ValueError:
            self._unverified("malformed-json-line")
            return
        if not isinstance(ev, dict):
            self._unverified("event-not-object")
            return
        t, data = ev.get("type"), ev.get("data")
        if t not in ("session.skills_loaded", "session.custom_agents_updated", "session.managed_settings_resolved", "instruction.update"):
            return
        if not isinstance(data, dict):
            self._unverified(f"{t}:data-not-object")
            return
        if t == "session.skills_loaded":
            self.skills_seen = True
            items = data.get("skills")
            if not isinstance(items, list):
                self._unverified("skills_loaded:skills-not-list")
                items = []
            for s in items:
                if not isinstance(s, dict):
                    self._unverified("skills_loaded:entry-not-object")
                    continue  # later entries are still checked
                path = str(s.get("path") or "")
                row = {"name": s.get("name"), "source": s.get("source"), "enabled": s.get("enabled", True) is not False,
                       "path": path, "in_pinned_snapshot": self._in_snapshot(path), "sha256": None}  # missing `enabled` = enabled
                try:
                    row["sha256"] = common.sha256_file(Path(path)) if path and Path(path).is_file() else None
                except OSError:
                    pass
                self.skills.append(row)
                if row["enabled"] and not (row["source"] == "plugin" and row["in_pinned_snapshot"]):
                    self._violate({"kind": "skill", "name": row["name"], "source": row["source"],
                                   "reason": "enabled skill not from the pinned jig snapshot"})
                elif self.allowed is not None and row["enabled"] and _bare(row["name"], self.plugin_name) not in self.allowed:
                    self._violate({"kind": "skill", "name": row["name"], "source": row["source"],
                                   "reason": "enabled skill outside the profile's allowed set"})
        elif t == "session.custom_agents_updated":
            items = data.get("agents")
            if not isinstance(items, list):
                self._unverified("custom_agents_updated:agents-not-list")
                items = []
            for a in items:
                if not isinstance(a, dict):
                    self._unverified("custom_agents_updated:entry-not-object")
                    continue
                apath = str(a.get("path") or a.get("sourcePath") or a.get("filePath") or "")
                row = {"id": a.get("id"), "name": a.get("name"), "source": a.get("source"), "path": apath or None,
                       "in_pinned_snapshot": self._in_snapshot(apath) if apath else None}
                self.agents.append(row)
                full = str(a.get("name") or "")
                ns, sep, short = full.rpartition(":")
                # source must be plugin and the bare name a snapshot agent; a `ns:` prefix must equal the snapshot manifest's plugin
                # name (real stream: `jig:architect`); an event carrying a path must have it inside the snapshot. An agent with
                # neither a namespace nor a path is matched by name+source only (the event offers nothing more to check).
                ns_ok = (not sep) or (self.plugin_name is not None and ns == self.plugin_name)
                if not (a.get("source") == "plugin" and short in self.agent_names and ns_ok) or (apath and not row["in_pinned_snapshot"]):
                    self._violate({"kind": "agent", "name": a.get("name"), "source": a.get("source"),
                                   "reason": "agent not from the pinned jig snapshot"})
        elif t == "session.managed_settings_resolved":
            self.managed_settings = {k: data.get(k) for k in ("source", "serverManaged", "deviceManaged", "clientManaged", "managedKeys",
                                                              "failClosed")}
            self.managed_settings["settings"] = data.get("settings")
        elif t == "instruction.update":
            self.instruction_updates.append({"name": data.get("name"), "authority": data.get("authority"),
                                             "lifetime": data.get("lifetime")})

    def report(self, *, require_skills_event: bool = True, static_skill_inventory_verified: bool = False) -> dict:
        """The skills verdict needs the stream's skills_loaded event OR a verified pre-launch inventory (never neither); a violation
        from either source, or any unparsed event, still invalidates."""
        unverified = require_skills_event and not self.skills_seen and not static_skill_inventory_verified
        gone = (_missing_allowed([s["name"] for s in self.skills if s["enabled"]], self.allowed, self.plugin_name)
                if self.allowed is not None and self.skills_seen else [])
        return {"verified": not self.violations and not unverified and not self.unparsed and not gone, "unparsed": self.unparsed, "skills_loaded_event_seen": self.skills_seen,
                "violations": self.violations,
                "skills_verified_via": ("stream event" if self.skills_seen else "pre-launch inventory" if static_skill_inventory_verified else None),
                "problem": (f"allowed skill(s) not enabled: {gone}" if gone else "no session.skills_loaded event and no verified pre-launch skill inventory: profile could not be verified" if unverified
                                                    else "profile events could not be fully checked" if self.unparsed else None),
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
