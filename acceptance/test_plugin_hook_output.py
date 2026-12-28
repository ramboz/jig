"""What the session-start hook prints for each host."""

import json
import re

import pytest

KEYS = {"claude": "hookSpecificOutput", "copilot": "additionalContext"}


def text(host, done):
    """The text for the agent, if the output has the form that the host takes, and no more."""
    assert (done.code, done.err) == (0, "")
    data = json.loads(done.out)
    assert list(data) == [KEYS[host]]
    if host == "copilot":
        return data["additionalContext"]
    assert sorted(data["hookSpecificOutput"]) == ["additionalContext", "hookEventName"]
    assert data["hookSpecificOutput"]["hookEventName"] == "SessionStart"
    return data["hookSpecificOutput"]["additionalContext"]


# 1. Claude Code and Codex, which read the same file.
def test_1_claude_code_and_codex(project):
    project.decision("0014")
    assert "\n0014 The log is append-only\n" in text("claude", project.hook("claude"))


# 2. Copilot CLI.
def test_2_copilot(project):
    project.decision("0014")
    assert "\n0014 The log is append-only\n" in text("copilot", project.hook("copilot"))


# 3. The same text.
def test_3_both_get_the_same_text(project):
    project.decision("0014")
    project.slice("003-01")
    project.git("checkout", "-qb", "hopper/003-01")
    seen = text("claude", project.hook("claude"))
    assert "## Current slice\n\n003-01 Totals" in seen
    assert seen == text("copilot", project.hook("copilot"))


# 4. The hooks file decides, not what is around it.
@pytest.mark.parametrize("host", ["claude", "copilot"])
def test_4_variables_of_the_other_host_change_nothing(project, lean, host):
    project.decision("0014")
    names = ("CLAUDE_PLUGIN_ROOT", "COPILOT_PLUGIN_ROOT", "PLUGIN_ROOT")
    both = {name: str(lean) for name in names}
    assert "0014" in text(host, project.hook(host, env=both))


# 5. When it can't be loaded, and when there is nothing to say.
@pytest.mark.parametrize("host", ["claude", "copilot"])
@pytest.mark.parametrize("stdin", ["", "x", "[]", '{"cwd": 7}'])
def test_5_input_that_cannot_be_read(project, host, stdin):
    project.decision("0014")
    seen = text(host, project.hook(host, stdin=stdin))
    assert re.match("jig(-lean)?: the decisions could not be loaded: ", seen)  # its name: slice 002-01
    assert "\n" not in seen


@pytest.mark.parametrize("host", ["claude", "copilot"])
def test_5_a_project_without_specs_and_decisions(project, host):
    done = project.hook(host)
    assert (done.code, done.out, done.err) == (0, "", "")
