"""The plugin has one version, and says it."""

import json
import re

import pytest

NAMED = (".plugin", ".codex-plugin")  # the manifests that always name a version


def manifest(plugin, host):
    return json.loads((plugin / host / "plugin.json").read_text(encoding="utf-8"))


def set_version(plugin, version):
    for host in NAMED:
        data = {**manifest(plugin, host), "version": version}
        (plugin / host / "plugin.json").write_text(json.dumps(data))


# 1. `jig --version`.
def test_1_the_command_says_it(project, lean, version_form):
    done = project.jig("--version")
    version = manifest(lean, ".plugin")["version"]
    assert (done.code, done.out, done.err) == (0, f"jig {version}\n", "")
    assert version_form.fullmatch(version)


def test_1_outside_a_repo(project, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    assert project.jig("--version", cwd=empty).code == 0


# 2. It is read from the manifest of the plugin that runs.
def test_2_a_copy_says_its_own(project, plugin):
    set_version(plugin, "9.8.7-rc.2")
    assert project.jig("--version", plugin=plugin).out == "jig 9.8.7-rc.2\n"


# 3. The manifests agree.
def test_3_the_manifests_agree(lean):
    first, second = (manifest(lean, host)["version"] for host in NAMED)
    assert first == second
    claude = manifest(lean, ".claude-plugin").get("version")
    assert first == ("3.0.0-dev" if claude is None else claude)  # a release names it in all three


# 4. The session start.
def test_4_the_session_start_says_it(project, plugin):
    project.decision("0014")
    set_version(plugin, "9.8.7-rc.2")
    lines = project.start(plugin).split("\n")
    line, = [line for line in lines if "9.8.7-rc.2" in line]
    assert line.startswith("`jig status` and `jig lint` are run as `python3 ")
    assert re.search(r" This is jig(-lean)? 9\.8\.7-rc\.2\.$", line)  # 002-01


# 5. When it can't be read.
@pytest.mark.parametrize("content", [
    None, "not JSON", "[]", "{}", '{"version": ""}', '{"version": "  "}', '{"version": 3}'])
def test_5_a_version_that_cannot_be_read(project, plugin, content):
    path = plugin / ".plugin" / "plugin.json"
    if content is None:
        path.unlink()
    else:
        path.write_text(content)
    project.decision("0014")
    project.slice("003-01")
    done = project.jig("--version", plugin=plugin)
    assert (done.code, done.out) == (1, "")
    assert re.fullmatch(r"jig: the version could not be read[^\n]*\n", done.err)
    assert project.jig("status", plugin=plugin).out == "  003-01  ready  (003-x)\n"
    lint = project.jig("lint", plugin=plugin)
    assert (lint.code, lint.err) == (0, "")
    assert "ready, but it names no acceptance tests" in lint.out
    whole = project.start(plugin)
    assert "\n0014 The log is append-only\n" in whole
    assert re.search(r" The version of jig(-lean)? could not be read\.\n", whole)


# 6. No command.
def test_6_without_a_command_it_is_an_error(project):
    done = project.jig()
    assert (done.code, done.out) == (2, "")
    assert "usage: jig" in done.err
