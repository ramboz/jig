"""A small project in a folder of its own, and the lean plugin as a host or a person calls it."""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parent.parent
LEAN = ROOT / "v3" / "lean"
HOSTS = {  # the hooks file of each host, its name for the event, and its variable for the plugin
    "claude": ("hooks.json", "SessionStart", "CLAUDE_PLUGIN_ROOT"),  # Codex reads this file too
    "copilot": ("copilot-hooks.json", "sessionStart", "COPILOT_PLUGIN_ROOT"),
}


def environment(**more):
    """No git settings of the computer, and no plugin folder of a session around the tests."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("GIT_") and not k.endswith("PLUGIN_ROOT")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", XDG_CONFIG_HOME=os.devnull)
    return {**env, **more}


def call(command, cwd, env=None, stdin=""):
    done = subprocess.run(command, cwd=cwd, env=environment(**(env or {})), input=stdin, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return SimpleNamespace(code=done.returncode, out=done.stdout, err=done.stderr)


def hook_command(host, plugin=LEAN):
    """The one command that a host finds in its hooks file."""
    name, event, _ = HOSTS[host]
    entry, = json.loads((plugin / "hooks" / name).read_text())["hooks"][event]
    if host == "claude":
        entry, = entry["hooks"]
    return entry["bash" if host == "copilot" else "command"]


class Project:
    def __init__(self, folder):
        self.folder = folder
        folder.mkdir()
        self.git("init", "-q", "-b", "main")

    def git(self, *args):
        done = call(["git", *args], self.folder)
        assert done.code == 0, done.err

    def write(self, name, text):
        path = self.folder / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def slice(self, sid, status="ready", folder="docs"):
        """`status` None: the file has no status line."""
        spec, part = sid.split("-")
        self.write(f"{folder}/specs/{spec}-x/spec.md", "---\nstatus: ready\n---\n\n# A spec\n")
        line = "" if status is None else f"status: {status}\n"
        body = f"# {sid}: Totals\n\n## Acceptance Criteria\n\n1. It adds up.\n"
        self.write(f"{folder}/specs/{spec}-x/slice-{part}-x.md", f"---\n{line}---\n\n{body}")

    def decision(self, number, title="The log is append-only"):
        self.write(f"docs/decisions/adr-{number}-x.md",
                   f"---\nstatus: accepted\n---\n\n# ADR-{number}: {title}\n")

    def hook(self, host, plugin=LEAN, stdin=None, env=None, cwd=None):
        """What the command in the hooks file of a host does, run as the host runs it."""
        if stdin is None:
            stdin = json.dumps({"cwd": str(cwd or self.folder), "source": "startup",
                                "hook_event_name": "SessionStart"})
        env = {HOSTS[host][2]: str(plugin), **(env or {})}
        return call(["bash", "-c", hook_command(host, plugin)], cwd or self.folder, env, stdin)

    def start(self, plugin=LEAN, cwd=None):
        """The text that a session of Claude Code starts with."""
        done = self.hook("claude", plugin, cwd=cwd)
        assert (done.code, done.err) == (0, "")
        return json.loads(done.out)["hookSpecificOutput"]["additionalContext"]

    def ready_part(self, cwd=None):
        """The lines below the heading of the ready slices."""
        lines = self.start(cwd=cwd).partition("\n## Slices ready to build\n")[2].split("\n")
        return [line for line in lines if line]

    def jig(self, *args, plugin=LEAN, cwd=None):
        return call([sys.executable, str(plugin / "bin" / "jig"), *args], cwd or self.folder)


@pytest.fixture
def project(tmp_path):
    return Project(tmp_path / "project")


@pytest.fixture
def plugin(tmp_path):
    """A copy of the plugin alone, as a host installs it."""
    skip = shutil.ignore_patterns("__pycache__")
    return Path(shutil.copytree(LEAN, tmp_path / "installed", ignore=skip))


@pytest.fixture
def lean():
    return LEAN


@pytest.fixture
def version_form():
    """`3.0.0`, `3.0.0-dev` or `3.0.0-rc.1`."""
    return re.compile(r"\d+\.\d+\.\d+(-[a-z]+(\.\d+)?)?")
