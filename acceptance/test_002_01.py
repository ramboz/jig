"""Slice 002-01: the plugin is called jig, and who has jig-lean keeps it."""

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
OLD_ADDRESS = "v3/lean/.claude-plugin/marketplace.json"


def load(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def set_version(plugin, text):
    (plugin / ".plugin/plugin.json").write_text(text)


# 1.
@pytest.mark.parametrize("host", [".claude-plugin", ".codex-plugin", ".plugin"])
def test_1_the_manifests(host):
    about = load(f"v3/lean/{host}/plugin.json")
    assert about["name"] == "jig"
    assert about.get("interface", {}).get("displayName", "jig") == "jig"


# 2.
@pytest.mark.parametrize("folder", [".claude-plugin", ".agents/plugins", ".github/plugin"])
def test_2_the_marketplaces(folder):
    market = load(f"{folder}/marketplace.json")
    entry, = market["plugins"]
    assert (market["name"], entry["name"]) == ("jig", "jig")
    assert market.get("interface", {}).get("displayName", "jig") == "jig"
    source = entry["source"]
    assert (source if isinstance(source, str) else source["path"]).replace("./", "") == "v3/lean"


def test_2_claude_code_gets_the_tag_of_the_version():
    source = load(".claude-plugin/marketplace.json")["plugins"][0]["source"]
    assert source == {"source": "git-subdir", "url": "https://github.com/ramboz/jig.git", "path": "v3/lean",
                      "ref": "v" + load("v3/lean/.claude-plugin/plugin.json")["version"]}


# 3.
def test_3_the_old_address_stays():
    assert load(OLD_ADDRESS) == {
        "name": "jig-lean", "owner": {"name": "ramboz"}, "plugins": [{
            "name": "jig-lean",
            "source": {"source": "git-subdir", "url": "https://github.com/ramboz/jig.git", "path": "v3/lean", "ref": "v3.0.0-beta.17"},
            "description": "the rules, the decisions in force and the open work in every session"}]}


# 4.
def test_4_the_session_start_says_the_name(project, plugin):
    project.decision("0014")
    set_version(plugin, '{"name": "jig", "version": "9.8.7-rc.2"}')
    line, = [x for x in project.start(plugin).split("\n") if "9.8.7-rc.2" in x]
    assert line.endswith(" This is jig 9.8.7-rc.2.")


def test_4_a_version_that_cannot_be_read(project, plugin):
    project.decision("0014")
    set_version(plugin, "{}")
    assert " The version of jig could not be read.\n" in project.start(plugin)


@pytest.mark.parametrize("host", ["claude", "copilot"])
def test_4_input_that_cannot_be_read(project, host):
    project.decision("0014")
    assert "jig: the decisions could not be loaded: " in str(project.hook(host, stdin="x"))
    assert "jig-lean" not in str(project.hook(host, stdin="x"))


# 5.
def test_5_the_old_name_is_gone():
    files = [x for x in (ROOT / "v3/lean").rglob("*") if x.is_file() and "__pycache__" not in x.parts]
    assert [str(x.relative_to(ROOT)) for x in files if "jig-lean" in x.read_text(encoding="utf-8")] == [OLD_ADDRESS]
