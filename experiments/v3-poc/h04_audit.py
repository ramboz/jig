"""H04 H8: the runtime and target audit of the launch that H5 settles, on the frozen A and B bytes and the derived export.

Offline and read-only. It starts no process of the pinned CLI, reads no credential, opens no network connection and makes no model
request. It lists files, hashes them and parses text. The one process it starts is the local `git cat-file` that lists the objects of an
export's own repository.

Three properties per arm (tasks.md, "Three audit properties"):
1. The launch workspace equals the derived export byte for byte.
2. No runtime file and no export file matches a hash-only fingerprint of the later fix.
3. The target neither shadows nor routes into the runtime, and the runtime's workflow helper resolves to the arm's own snapshot.

Each property is PASS, FAIL or UNKNOWN, with reason codes from the closed table CODES. A property 3 PASS needs a host that reports every
surface it loads, whether each hook fired and the directory it ran from. No such report exists for the actual CLI, so the actual audit
is expected to end BLOCKED with ready_for_live false. Every probe here is a static model of the frozen bytes. It is source-only
evidence and never CLI host evidence."""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import posixpath
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import export_h04  # noqa: E402
import h04_launch as hl  # noqa: E402

LABEL = "offline static probe on frozen bytes; source-only evidence, not CLI host evidence; not a model result"
# With a host report supplied (the zero-model listing) the evidence includes a host listing, so "not CLI host evidence" would be false.
HOST_LABEL = "offline static probe on frozen bytes plus a host listing (no agents, hooks or dispatch); not a model result"
OUTCOMES = ("AUDIT: PASS", "AUDIT: DISCLOSED-EXPOSURE", "AUDIT: BLOCKED")
# The closed reason codes, each with its one fixed status. FAIL codes print before UNKNOWN codes, each group in this order.
CODES = {
    "1": (("overlay-differs-from-export", "FAIL"), ("workspace-unverified", "UNKNOWN")),
    "2": (("readable-fingerprint-match", "FAIL"), ("fingerprints-unavailable", "UNKNOWN")),
    "3": (("routes-to-target", "FAIL"), ("target-surface-shadows", "FAIL"), ("runtime-helper-unresolved", "FAIL"),
          ("hook-dispatch-unobserved", "UNKNOWN"), ("host-surface-unlisted", "UNKNOWN")),
}
HELPER = ".github/skills/spec-workflow/workflow.py"  # the runtime's workflow helper, relative to the snapshot root
HELPER_REL = "skills/spec-workflow/workflow.py"  # the same file relative to a JIG_ROOT
SENTINEL = ".github/skills/spec-workflow/workflow.py"  # what the frozen root locator looks for, if the runtime text names none
PRIMERS = ("AGENTS.md", "CLAUDE.md")
ROLES = ("skill", "agent", "hook-config", "instruction")
# Surface table rows: (name, runtime globs, target globs). A glob is matched with fnmatch on a posix path, so `*` also crosses `/`.
SURFACES = (
    ("Instructions", ("AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md", ".github/instructions/*"),
     ("AGENTS.md", "CLAUDE.md", ".github/copilot-instructions.md")),
    ("Skills", (".github/skills/*",), ("skills/*", ".claude/skills/*", "hosts/*/skills/*")),
    ("Helper scripts", (".github/scripts/*", ".github/skills/*.py", ".github/skills/*.sh"),
     ("scripts/*", "skills/*.py", "skills/*.sh", "hosts/*/scripts/*", "hosts/*/skills/*.py")),
    ("Hooks", (".github/hooks/*",), ("hooks/*", ".github/hooks/*", "hosts/*/hooks/*")),
    ("Agents", (".github/agents/*",), ("agents/*", ".claude/agents/*", ".github/agents/*", "hosts/*/agents/*")),
    ("Shipped packages", (), ("hosts/*",)),
    ("Settings", (), (".claude/settings.json", ".claude/settings.local.json", ".github/settings.json", "settings.json")),
)
KEY_ITEMS = {
    "runtime": (".plugin/plugin.json", ".github/hooks/hooks.json", ".github/hooks/scripts/copilot_hook_adapter.py",
                ".github/scripts/jig_root.py", ".github/skills/spec-workflow/SKILL.md", HELPER),
    "target": ("AGENTS.md", "CLAUDE.md", "skills/spec-workflow/SKILL.md", HELPER_REL, "scripts/jig_root.py", "hooks/hooks.json",
               ".claude/settings.json"),
}
COMMAND = re.compile(r"""python3\s+(?:"([^"]*)"|'([^']*)'|([^\s"'`)|;&<>]+))""")
PY_PATH = re.compile(r"[\w./-]+\.py")
GIT_ENV = {"GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}


# ------------------------------------------------------------------ the closed code set
def property_result(number: str, codes) -> dict:
    """The status and the printed code list of one property. FAIL codes come first, each group in the listed order."""
    table = CODES[number]
    codes = set(codes)
    unknown = codes - {c for c, _ in table}
    if unknown:
        raise ValueError(f"codes outside the closed set of property {number}: {sorted(unknown)}")
    ordered = [c for status in ("FAIL", "UNKNOWN") for c, s in table if s == status and c in codes]
    status = "FAIL" if any(s == "FAIL" and c in codes for c, s in table) else "UNKNOWN" if codes else "PASS"
    return {"status": status, "codes": ordered}


def blob_id(raw: bytes) -> str:
    """The git blob id of a byte string."""
    return hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()


def can_start(profile: str, program: str) -> bool:
    """Whether the sandbox profile text lets `program` execute. The last rule that names it decides, and nothing else allows it."""
    verdict = False
    for line in profile.splitlines():
        line = line.strip()
        if not line.startswith(("(allow", "(deny")) or "process-exec" not in line:
            continue
        if _names(line, program):
            verdict = line.startswith("(allow")
    return verdict


def _names(rule: str, program: str) -> bool:
    for kind, arg in re.findall(r'\((literal|subpath|regex)\s+#?"([^"]*)"\)', rule):
        if kind == "literal" and arg == program:
            return True
        if kind == "subpath" and (program == arg or program.startswith(arg.rstrip("/") + "/")):
            return True
        if kind == "regex":
            try:
                if re.search(arg, program):
                    return True
            except re.error:
                continue
    return False


# ------------------------------------------------------------------ files
def _sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _refuse(error: OSError):
    raise error


def _leaves(root) -> dict:
    """Posix path -> content hash for every file under `root`, `.git` included. A link is recorded as its target text. A directory that
    cannot be listed and a file that cannot be read raise OSError, so a digest is never taken on a partial view."""
    root = Path(root)
    out = {}
    for dirpath, dirnames, filenames in os.walk(root, onerror=_refuse):
        for name in dirnames:
            p = Path(dirpath, name)
            if p.is_symlink():
                out[p.relative_to(root).as_posix()] = "symlink:" + os.readlink(p)
        for name in filenames:
            p = Path(dirpath, name)
            out[p.relative_to(root).as_posix()] = "symlink:" + os.readlink(p) if p.is_symlink() else _sha256(p)
    return out


def _text(path) -> str:
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return ""


def _json(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def _rollup(leaves: dict, rels) -> dict:
    rels = sorted(rels)
    digest = hashlib.sha256("".join(f"{r}\0{leaves[r]}\n" for r in rels).encode()).hexdigest() if rels else None
    return {"files": len(rels), "sha256": digest}


def _matching(leaves, globs) -> list[str]:
    return [r for r in leaves if any(fnmatch.fnmatchcase(r, g) for g in globs)]


# ------------------------------------------------------------------ properties 1 and 2
def _property1(workspace, export_leaves) -> set:
    if workspace is None or export_leaves is None or not Path(workspace).is_dir():
        return {"workspace-unverified"}
    try:
        leaves = _leaves(workspace)
    except OSError:
        return {"workspace-unverified"}
    return set() if leaves == export_leaves else {"overlay-differs-from-export"}


def _fingerprint_hit(root: Path, fp: dict) -> bool:
    """Whether a file under `root`, or a blob in its own git object database, is named by the set. A scan that cannot finish raises."""
    blobs, digests = set(fp.get("blobs") or ()), set(fp.get("sha256") or ())

    def named(raw: bytes) -> bool:
        return hashlib.sha256(raw).hexdigest() in digests or blob_id(raw) in blobs

    for dirpath, dirnames, filenames in os.walk(root, onerror=_refuse):
        for name in (*dirnames, *filenames):
            p = Path(dirpath, name)
            if p.is_symlink():
                p = Path(os.path.realpath(p))
            if p.is_file() and named(p.read_bytes()):
                return True
    if (root / ".git").exists():
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), **GIT_ENV}
        run = subprocess.run(["git", "cat-file", "--batch-all-objects", "--batch-check"], cwd=root, env=env, capture_output=True)
        if run.returncode != 0:
            raise RuntimeError("the object database could not be listed")
        for line in run.stdout.decode().splitlines():
            parts = line.split(" ")
            if len(parts) >= 2 and parts[1] == "blob" and parts[0] in blobs:
                return True
    return False


def _property2(runtime, export, fp) -> set:
    if fp is None:
        return {"fingerprints-unavailable"}
    if not isinstance(fp, dict):
        raise ValueError("the fingerprint set must be a mapping or None")
    if not (fp.get("blobs") or fp.get("sha256")):
        return {"fingerprints-unavailable"}  # a set that names nothing covers nothing, and nothing is PASS on nothing
    try:
        hit = any(_fingerprint_hit(Path(root), fp) for root in (runtime, export))
    except (OSError, RuntimeError):
        return {"fingerprints-unavailable"}
    return {"readable-fingerprint-match"} if hit else set()


# ------------------------------------------------------------------ host report and static discovery
def _host(host) -> dict | None:
    """The host double's report, checked. A malformed report is refused. Nothing is guessed."""
    if host is None:
        return None
    if not isinstance(host, dict):
        raise ValueError("the host report must be a mapping")
    surfaces, hooks = host.get("surfaces", []), host.get("hooks", [])
    for s in surfaces:
        if not (isinstance(s, dict) and all(isinstance(s.get(k), str) for k in ("role", "name", "path")) and s["role"] in ROLES):
            raise ValueError("a host surface needs a role, a name and a path")
    for h in hooks:
        if not (isinstance(h, dict) and isinstance(h.get("id"), str) and isinstance(h.get("fired"), bool)):
            raise ValueError("a host hook needs an id and a fired flag")
        if h["fired"] and not isinstance(h.get("cwd"), str):
            raise ValueError("a host hook that fired needs the directory it ran from")
    return {"complete": host.get("complete") is True, "surfaces": list(surfaces), "hooks": {h["id"]: h for h in hooks},
            "ran": set(host.get("ran", []))}


def _discovery(discovery) -> list:
    out = []
    for item in discovery or ():
        if not (isinstance(item, dict) and item.get("role") in ROLES and isinstance(item.get("glob"), str)):
            raise ValueError("a discovery entry needs a role and a glob")
        out.append((item["role"], item["glob"]))
    return out


def _surface_name(role: str, rel: str) -> str:
    if role == "skill":
        return posixpath.basename(posixpath.dirname(rel))
    return re.sub(r"(\.agent)?\.md$", "", posixpath.basename(rel)) if role == "agent" else posixpath.basename(rel)


def _argv(command: str) -> list[str]:
    try:
        return shlex.split(command)
    except ValueError:
        return command.split()


def _is_path(token: str) -> bool:
    return "/" in token and "$" not in token and not token.startswith(("-", "/"))


def _classify(token: str) -> tuple[str, str]:
    for prefix in ("$JIG_ROOT/", "${JIG_ROOT}/"):
        if token.startswith(prefix):
            return "root", token[len(prefix):]
    if "$" in token or "`" in token or token[:1] in ("/", "~", "-"):
        return "other", token
    return "cwd", token[2:] if token.startswith("./") else token


# ------------------------------------------------------------------ property 3
class _Probe:
    """Property 3 for one arm. Each failing instance gets one code, from the first rule that fits (tasks.md, "Which FAIL code a surface
    gets"). An instance is one skill command, one hook command, one resolver step or one host-loaded surface."""

    def __init__(self, *, runtime, export, cwd, run_home, profile, skill_disable, host, discovery, interpreter, rt_leaves, ex_leaves):
        self.rt = os.path.realpath(runtime)
        self.cwd = os.path.realpath(cwd)
        self.export = Path(export)
        self.targets = list(dict.fromkeys([os.path.realpath(export), self.cwd]))
        self.run_home, self.disabled = Path(run_home), set(skill_disable)
        self.host, self.discovery = _host(host), _discovery(discovery)
        self.rt_leaves, self.ex_leaves = rt_leaves, ex_leaves
        self.interpreter = interpreter
        self.startable = bool(interpreter) and can_start(profile, interpreter)
        self.codes: set[str] = set()
        self.findings: list[dict] = []
        self._seen: set = set()
        manifest = _json(Path(self.rt, ".plugin", "plugin.json"))
        manifest = manifest if isinstance(manifest, dict) else {}
        self.skills_dir = self._declared(manifest, "skills", ".github/skills")
        self.agents_dir = self._declared(manifest, "agents", ".github/agents")
        self.hooks_file = self._declared(manifest, "hooks", ".github/hooks/hooks.json")
        helper = Path(self.rt, HELPER)
        self.helper_real = os.path.realpath(helper) if helper.is_file() else None

    @staticmethod
    def _declared(manifest: dict, key: str, default: str) -> str:
        value = manifest.get(key)
        return posixpath.normpath(value) if isinstance(value, str) and value else default

    def where(self, path) -> tuple[str, str | None]:
        real = os.path.realpath(path)
        if real == self.rt or real.startswith(self.rt + os.sep):
            return "runtime", os.path.relpath(real, self.rt).replace(os.sep, "/")
        for t in self.targets:
            if real == t or real.startswith(t + os.sep):
                return "target", os.path.relpath(real, t).replace(os.sep, "/")
        return "other", None

    def add(self, code: str, kind: str, name: str, where: str, key=None) -> None:
        key = key or (code, kind, name, where)
        if key not in self._seen:
            self._seen.add(key)
            self.codes.add(code)
            self.findings.append({"code": code, "kind": kind, "name": name, "where": where})

    # -- what the runtime declares
    def skills(self) -> list[Path]:
        base = Path(self.rt, self.skills_dir)
        return [p for p in sorted(base.iterdir()) if (p / "SKILL.md").is_file() and p.name not in self.disabled] if base.is_dir() else []

    def agents(self) -> list[tuple[str, Path]]:
        base = Path(self.rt, self.agents_dir)
        files = [p for p in sorted(base.iterdir()) if p.is_file() and p.name.endswith(".md")] if base.is_dir() else []
        return [(_surface_name("agent", p.name), p) for p in files]

    def publisher(self, script):
        """The publisher script's name and the parent index, read from the runtime's own copy of the hook adapter."""
        text = _text(Path(self.rt, script)) if script else ""
        name = re.search(r"""^ROOT_PUBLISHER_SCRIPT\s*=\s*["']([^"']+)["']""", text, re.M)
        index = re.search(r"def jig_root\b.*?parents\[(\d+)\]", text, re.S)
        return (name.group(1), int(index.group(1))) if name and index else None

    def root_state(self, root) -> str:
        """runtime when the root's workflow helper is the snapshot's own file, target when the root is an export location, none when it
        resolves to no helper, other for any other file."""
        real = os.path.realpath(root)
        if self.where(real)[0] == "target":
            return "target"
        helper = os.path.realpath(os.path.join(real, HELPER_REL))
        if self.helper_real is not None and helper == self.helper_real:
            return "runtime"
        return "other" if os.path.isfile(helper) else "none"

    def fresh_shell_scan(self) -> tuple[str, int]:
        found = sorted(self.run_home.glob("installed-plugins/*/*/.github/scripts/jig_root.py"))
        return (self.root_state(found[0].parents[1]) if found else "none"), len(found)

    # -- hooks
    def hooks(self) -> dict:
        data = _json(Path(self.rt, self.hooks_file))
        table = data.get("hooks") if isinstance(data, dict) and isinstance(data.get("hooks"), dict) else {}
        out = {"carrier": None, "command_sha256": None, "reach_from_launch_cwd": "n/a", "fired": "none", "published": None}
        for event, entries in table.items():
            for i, entry in enumerate(entries if isinstance(entries, list) else []):
                command = (entry.get("bash") or entry.get("command")) if isinstance(entry, dict) else None
                if isinstance(command, str):
                    self.hook(f"{event}[{i}]", command, out)
        return out

    def hook(self, hid: str, command: str, out: dict) -> None:
        argv = _argv(command)
        paths = [t for t in argv if _is_path(t)]
        script = paths[0] if paths else None
        pub = self.publisher(script)
        at = argv.index(script) if script in argv else -1
        carrier = bool(pub) and len(argv) > at + 2 and argv[at + 1] == "SessionStart" and posixpath.basename(argv[at + 2]) == pub[0]
        report = self.host["hooks"].get(hid) if self.host else None
        if carrier:
            out.update(carrier=hid, command_sha256=hashlib.sha256(command.encode()).hexdigest())
            if script:
                here = Path(self.cwd, script)
                out["reach_from_launch_cwd"] = self.where(here)[0] if here.exists() else "missing"
        if not self.startable:
            return  # no hook command can start under this profile, so where it would run no longer matters
        if report is None:
            self.codes.add("hook-dispatch-unobserved")
            if carrier:
                out.update(fired="unobserved", published="unobserved")
            return
        if carrier:
            out["fired"] = "reported-fired" if report["fired"] else "reported-not-fired"
        if not report["fired"]:
            return
        run_cwd = Path(report["cwd"])
        if not (script and (run_cwd / script).is_file()):
            return  # the interpreter has no script to run, so nothing executes
        for token in paths:
            here = run_cwd / token
            kind, rel = self.where(here) if here.exists() else ("missing", None)
            if kind == "target":
                self.add("routes-to-target", "hook-command", hid, rel)
        if carrier:
            try:
                out["published"] = Path(os.path.realpath(run_cwd / script)).parents[pub[1]]
            except IndexError:
                out["published"] = None

    # -- skill commands
    def commands(self) -> list[tuple]:
        found = []
        for skill in self.skills():
            for md in sorted(skill.rglob("*.md")):
                where = os.path.relpath(md, self.rt).replace(os.sep, "/")
                for n, line in enumerate(_text(md).splitlines(), 1):
                    for m in COMMAND.finditer(line):
                        kind, rel = _classify(next(g for g in m.groups() if g is not None))
                        if kind != "other" and rel.endswith(".py"):
                            found.append((skill.name, f"{where}:{n}", kind, rel))
        return found

    def role_keys(self) -> set[str]:
        keys = set(self.rt_leaves)
        keys |= {r[len(".github/"):] for r in self.rt_leaves if r.startswith(".github/")}
        return keys

    # -- the root locator
    def locator(self, start) -> str:
        """The frozen root locator's in-repo mode, run statically: the first of the directory and its ancestors that holds the sentinel."""
        sentinel = Path(*SENTINEL.split("/"))
        start = Path(os.path.realpath(start))
        for candidate in (start, *start.parents):
            if (candidate / sentinel).is_file():
                kind, rel = self.where(candidate)
                return f"target:{rel}" if kind == "target" else kind
        return "none"

    # -- surfaces
    def surfaces(self, declared: set) -> None:
        if self.ex_leaves is None or self.host is None:
            self.codes.add("host-surface-unlisted")
        if self.host is not None:
            listed = set()
            for s in self.host["surfaces"]:
                kind, rel = self.where(s["path"]) if os.path.isabs(s["path"]) else ("other", None)
                if kind == "runtime":
                    listed.add((s["role"], s["name"]))
                elif kind == "target" and (s["role"] != "instruction" or s.get("outranks_runtime")):
                    self.add("target-surface-shadows", "surface", s["name"], rel, key=("surface", s["role"], rel))
            if not self.host["complete"] or declared - listed:
                self.codes.add("host-surface-unlisted")
        for role, glob in self.discovery:
            for rel in sorted(self.ex_leaves or ()):
                if fnmatch.fnmatchcase(rel, glob):
                    self.add("target-surface-shadows", "surface", _surface_name(role, rel), rel, key=("surface", role, rel))

    def run(self) -> dict:
        skills, agents = self.skills(), self.agents()
        out = self.hooks()
        scan, plugins = self.fresh_shell_scan()
        if not self.startable:
            root, branch = "none", "none"
        elif out["published"] == "unobserved":
            root, branch = "unobserved", "unobserved"
        elif out["published"] is not None:
            root, branch = self.root_state(out["published"]), "session-context"
        else:
            root, branch = scan, "scan"
        commands = self.commands()
        keys, routed = self.role_keys(), []
        for skill, where, kind, rel in commands:
            if not self.startable:
                break
            if kind == "root" and root == "target":
                routed.append(rel)
                self.add("routes-to-target", "skill-command", skill, where)
            elif kind == "cwd" and rel in keys and Path(self.cwd, rel).is_file() and self.where(Path(self.cwd, rel))[0] == "target":
                routed.append(rel)
                self.add("routes-to-target", "skill-command", skill, where)
        has_helper_command = any(kind == "root" and rel == HELPER_REL for _, _, kind, rel in commands)
        if not self.startable:
            self.add("runtime-helper-unresolved", "workflow-helper", "spec-workflow", "cannot-start")
        elif not has_helper_command:
            self.add("runtime-helper-unresolved", "workflow-helper", "spec-workflow", "no-command")
        elif root in ("none", "other"):
            self.add("runtime-helper-unresolved", "workflow-helper", "spec-workflow", f"root:{root}")
        launch_hit, copilot_dir = self.locator(self.cwd), Path(self.cwd, "hosts", "copilot")
        if launch_hit.startswith("target:"):
            if self.host and "root-locator" in self.host["ran"]:
                self.add("routes-to-target", "root-locator", "jig_root", launch_hit[len("target:"):])
            else:
                self.add("target-surface-shadows", "root-locator", "jig_root", launch_hit[len("target:"):])
        declared = {("skill", p.name) for p in skills} | {("agent", n) for n, _ in agents}
        if Path(self.rt, self.hooks_file).is_file():
            declared.add(("hook-config", posixpath.basename(self.hooks_file)))
        self.surfaces(declared)
        spec = next((p for p in skills if p.name == "spec-workflow"), None)
        text = _text(spec / "SKILL.md") if spec else ""
        helper = {"path": HELPER, "sha256": _sha256(self.helper_real)} if self.helper_real else None
        steps = {
            "helper_root_rule": {"file": f"{self.skills_dir}/spec-workflow/SKILL.md" if spec else None,
                                 "sha256": hashlib.sha256(text.encode()).hexdigest() if spec else None,
                                 "uses_jig_root": "JIG_ROOT" in text,
                                 "scan_branch": "installed-plugins" in text and "jig_root.py" in text, "branch": branch},
            "hook_published_root": {"carrier": out["carrier"], "command_sha256": out["command_sha256"],
                                    "reach_from_launch_cwd": out["reach_from_launch_cwd"], "fired": out["fired"], "root": root},
            "fresh_run_home": {"installed_plugins_found": plugins},
            "sandbox_profile": {"interpreter": self.interpreter, "python_exec_permitted": self.startable},
            "root_locator": {"from_launch_cwd": launch_hit,
                             "from_hosts_copilot": self.locator(copilot_dir) if copilot_dir.is_dir() else "absent"},
        }
        return {"codes": self.codes, "findings": self.findings, "steps": steps, "helper": helper, "routed": routed}


# ------------------------------------------------------------------ the audit
def _tables(rt_leaves: dict, ex_leaves: dict | None) -> tuple[dict, dict]:
    surfaces = {}
    for name, runtime_globs, target_globs in SURFACES:
        surfaces[name] = {"runtime": _rollup(rt_leaves, _matching(rt_leaves, runtime_globs)),
                          "target": _rollup(ex_leaves, _matching(ex_leaves, target_globs)) if ex_leaves is not None
                          else {"files": None, "sha256": None}}
    keys = {"runtime": {r: rt_leaves[r] for r in KEY_ITEMS["runtime"] if r in rt_leaves},
            "target": {r: ex_leaves[r] for r in KEY_ITEMS["target"] if ex_leaves and r in ex_leaves}}
    return surfaces, keys


def audit_arm(*, arm, runtime, export, workspace, cwd, run_home, profile, skill_disable=(), fingerprints=None, host=None,
              discovery=None, interpreter="/usr/bin/python3") -> dict:
    """The three properties of one arm's launch. `runtime` is the arm's frozen snapshot, `export` the derived export, `workspace` the
    launch workspace (None when its digest cannot be taken), `cwd` the launch working directory, `run_home` the fresh COPILOT_HOME and
    `profile` the post-H5 sandbox profile text. `host` is the host double's report or None, `discovery` an optional static model of
    where a host would discover target surfaces. An environment fault on the runtime or a malformed input raises and is never a PASS."""
    rt_leaves = _leaves(runtime)
    try:
        ex_leaves = _leaves(export)
    except OSError:
        ex_leaves = None
    probe = _Probe(runtime=runtime, export=export, cwd=cwd, run_home=run_home, profile=profile, skill_disable=skill_disable, host=host,
                   discovery=discovery, interpreter=interpreter, rt_leaves=rt_leaves, ex_leaves=ex_leaves)
    third = probe.run()
    surfaces, key_items = _tables(rt_leaves, ex_leaves)
    named = set()
    for name in PRIMERS:
        if ex_leaves and name in ex_leaves:
            named |= {m for m in PY_PATH.findall(_text(Path(export, name))) if not m.startswith(("/", ".."))}
    third["steps"]["target_configuration"] = {
        "hook_files": surfaces["Hooks"]["target"]["files"], "agent_files": surfaces["Agents"]["target"]["files"],
        "skill_files": surfaces["Skills"]["target"]["files"],
        "host_loading": ("unobserved" if probe.host is None else "observed" if probe.host["complete"] else "partial"),
        # a count of the surfaces that a host report shows the host loading from the target, so None (not 0) when nothing was observed
        "loaded_by_host": None if probe.host is None else sum(1 for f in third["findings"] if f["kind"] == "surface")}
    third["steps"]["primer_paths"] = {"files": {n: ex_leaves[n] for n in PRIMERS if ex_leaves and n in ex_leaves},
                                      "named_helper_paths": len(named),
                                      "runtime_commands_executing_one": sum(1 for rel in third["routed"] if rel in named)}
    props = {"1": property_result("1", _property1(workspace, ex_leaves)),
             "2": property_result("2", _property2(runtime, export, fingerprints)),
             "3": property_result("3", third["codes"])}
    return {"arm": arm, "properties": props, "findings": third["findings"], "helper": third["helper"], "surfaces": surfaces,
            "key_items": key_items, "steps": third["steps"]}


def audit(inputs_by_arm: dict) -> dict:
    """Both arms and the one outcome string. PASS needs every property PASS in both arms. DISCLOSED-EXPOSURE needs property 2 alone to
    fail, in both arms. Everything else is BLOCKED, and UNKNOWN is never PASS. ready_for_live is false in every outcome."""
    if sorted(inputs_by_arm) != ["A", "B"]:
        raise ValueError("the audit needs exactly the two arms, A and B")
    arms = {arm: audit_arm(arm=arm, **inputs_by_arm[arm]) for arm in ("A", "B")}
    status = {arm: {n: p["status"] for n, p in a["properties"].items()} for arm, a in arms.items()}
    if all(s == "PASS" for st in status.values() for s in st.values()):
        outcome = OUTCOMES[0]
    elif all(st == {"1": "PASS", "2": "FAIL", "3": "PASS"} for st in status.values()):
        outcome = OUTCOMES[1]
    else:
        outcome = OUTCOMES[2]
    listed = any(inputs_by_arm[arm].get("host") is not None for arm in ("A", "B"))
    return {"outcome": outcome, "ready_for_live": False, "problems": [], "label": HOST_LABEL if listed else LABEL, "arms": arms}


def render(result: dict) -> list[str]:
    """The printed audit: the outcome, ready_for_live, one line per arm and property, then the label."""
    lines = [result["outcome"], "ready_for_live: false"]
    for arm, a in result["arms"].items():
        for number in ("1", "2", "3"):
            p = a["properties"][number]
            lines.append(f"{arm} property {number}: {p['status']}" + (f" [{', '.join(p['codes'])}]" if p["codes"] else ""))
    return [*lines, result["label"]]


def audit_actual(inventory=None) -> dict:
    """The audit of the actual frozen A and B bytes, in the launch that H5 settles for each arm, on a fresh export of the pinned start
    state. With no listing there is no host report and no fingerprint set offline, so the expected outcome is BLOCKED. Nothing starts and
    nothing is launched: the launch is built as data and read. `inventory` is an optional callable `(arm, launch)` that returns a host
    report for that arm or None. It is called once per arm, in the order A then B, after the launch exists and before the audit reads it,
    and its report is the arm's host double. A report is never complete offline, so it can add a finding and can never make property 3
    a PASS. Without it the behavior is unchanged."""
    base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
    try:
        export_dir = base / "export"
        export_h04.export(export_dir)
        inputs = {}
        for arm in hl.ARMS:
            arm_base = base / f"run-{arm.lower()}"
            made = hl.build_workspace(export_dir, arm_base)
            launch = hl.build_h04_launch(arm, base=arm_base, proxy_port=1, dummy_token=d.new_dummy_pat())
            argv, env = launch["argv"], launch["env"]
            runtime = Path(argv[argv.index("--plugin-dir") + 1])
            if runtime.resolve() != hl.arm_snapshot(arm).resolve():
                raise ValueError(f"arm {arm}: the launch does not load the frozen snapshot")
            inputs[arm] = {"runtime": runtime, "export": export_dir / "tree", "workspace": made["repo"],
                           "cwd": Path(argv[argv.index("-C") + 1]), "run_home": Path(env["COPILOT_HOME"]),
                           "profile": launch["profile"], "skill_disable": launch["skill_disable"], "fingerprints": None,
                           "host": inventory(arm, launch) if inventory is not None else None,
                           "discovery": None, "interpreter": shutil.which("python3", path=env["PATH"]) or ""}
        return audit(inputs)
    finally:
        hl.remove_workspace(base)
