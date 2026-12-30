"""The agent's commit or push is refused if it holds a secret. The values here are put together when the tests run, so that no scanner finds one in this file."""

import hashlib
import json
import subprocess

import pytest
from conftest import LEAN, call

HOSTS = {"claude": ("hooks.json", "PreToolUse", "CLAUDE_PLUGIN_ROOT"), "copilot": ("copilot-hooks.json", "preToolUse", "COPILOT_PLUGIN_ROOT")}
TOKEN = "ghp_" + "a1B2" * 9
AWS = "AKIA" + "Q3EGR7XZ2MKLW5TB"
VALUE = "k9Xw2Lq8Zt5" + "Rv1Bn7Mc3"
KEY = "\n".join(["-----BEGIN " + "PRIVATE KEY-----", "MIIEvQIBADANBgkqhkiG9w0" + "BAQEFAASC", "x" * 40 + "7Q==", "-----END " + "PRIVATE KEY-----"])
KNOWN, NAMED = "token in a known format", "secret-named assignment"


def commands(host):
    name, event, _ = HOSTS[host]
    for entry in json.loads((LEAN / "hooks" / name).read_text())["hooks"][event]:
        for hook in entry.get("hooks", [entry]):
            yield hook["bash" if host == "copilot" else "command"]


def ask(project, command, host="claude", cwd=None, stdin=None, as_text=True):
    """What the hook answers: (what it says, or None if it lets the command run in silence; whether it refuses)."""
    cwd = str(cwd or project.folder)
    given = {"command": command}
    if host == "copilot":
        data = {"toolName": "bash", "toolArgs": json.dumps(given) if as_text else given, "cwd": cwd}
    else:
        data = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": given, "cwd": cwd}
    answers = []
    for line in commands(host):
        done = call(["bash", "-c", line], project.folder, {HOSTS[host][2]: str(LEAN)}, json.dumps(data) if stdin is None else stdin)
        assert (done.code, done.err) == (0, "")
        answers += [json.loads(done.out)] if done.out else []
    if not answers:
        return None, False
    answer, = answers
    if host == "claude":
        assert list(answer) == ["hookSpecificOutput"]
        answer = answer["hookSpecificOutput"]
        assert answer.pop("hookEventName") == "PreToolUse"
    if "permissionDecision" in answer:
        assert sorted(answer) == ["permissionDecision", "permissionDecisionReason"]
        assert answer["permissionDecision"] == "deny"
        assert answer["permissionDecisionReason"].startswith("jig secret scan: ")
        return answer["permissionDecisionReason"], True
    assert answer["additionalContext"].startswith("jig secret scan: ")
    return answer["additionalContext"], False


def entry(path, rule, text):
    return f"{path} | {rule} | {hashlib.sha256(text.encode()).hexdigest()} | "


@pytest.fixture
def repo(project):
    project.git("config", "user.email", "a@example.com")
    project.git("config", "user.name", "a")
    project.write("app.py", "x = 1\n")
    project.git("add", ".")
    project.git("commit", "-qm", "start")
    return project


@pytest.fixture
def remote(repo, tmp_path):
    subprocess.run(["git", "init", "-q", "--bare", str(tmp_path / "remote")], check=True)
    repo.git("remote", "add", "origin", str(tmp_path / "remote"))
    repo.git("push", "-q", "-u", "origin", "main")
    return repo


def commit(repo, name, text, message="more"):
    repo.write(name, text)
    repo.git("add", name)
    repo.git("commit", "-qm", message)


# 1 and 2.
@pytest.mark.parametrize("host, as_text", [("claude", True), ("copilot", True), ("copilot", False)])
def test_1_and_2_a_commit_is_refused_and_the_reason_helps(repo, host, as_text):
    repo.write("config.py", f"a = 1\nb = 2\nurl('{TOKEN}')\n")
    repo.git("add", "config.py")
    said, refused = ask(repo, "git commit -m x", host, as_text=as_text)
    assert refused and "command of its own" in said
    assert "config.py:3" in said and KNOWN in said and ".jig/secret-allow" in said
    assert entry("config.py", KNOWN, TOKEN) + "why" in said
    assert TOKEN not in said


# 3.
@pytest.mark.parametrize("host", list(HOSTS))
def test_3_a_push_is_refused_also_if_a_later_commit_removes_it(remote, host):
    commit(remote, "config.py", f"url('{TOKEN}')\n")
    commit(remote, "config.py", "url()\n")
    said, refused = ask(remote, "git push", host)
    assert refused and "config.py:1" in said and TOKEN not in said


def test_3_a_commit_message(remote):
    commit(remote, "a.py", "a = 1\n", f"use {TOKEN}")
    said, refused = ask(remote, "git push origin main")
    assert refused and "commit message" in said


def test_3_which_branches(remote):
    remote.git("checkout", "-qb", "other")
    commit(remote, "config.py", f"url('{TOKEN}')\n")
    remote.git("checkout", "-q", "main")
    assert ask(remote, "git push") == (None, False)
    assert ask(remote, "git push origin main") == (None, False)
    assert ask(remote, "git push origin other")[1]
    assert ask(remote, "git push -u origin other:other")[1]
    assert ask(remote, "git push --all")[1]
    assert ask(remote, "git push --mirror")[1]
    remote.git("checkout", "-q", "other")
    assert ask(remote, "git push origin")[1]
    assert ask(remote, "git push origin HEAD")[1]
    for silent in ("origin main", "--delete origin other", "-d origin other", "origin :other", "--dry-run", "-n origin other"):
        assert ask(remote, f"git push {silent}") == (None, False), silent


def test_3_what_is_on_a_remote_is_not_looked_at_again(remote):
    commit(remote, "config.py", f"url('{TOKEN}')\n")
    remote.git("push", "-q")
    commit(remote, "a.py", "a = 1\n")
    assert ask(remote, "git push") == (None, False)


def test_3_the_first_push_of_a_project(repo):
    commit(repo, "config.py", f"url('{TOKEN}')\n")
    assert ask(repo, "git push -u origin main")[1]


# 4.
def test_4_what_the_commit_would_hold(repo):
    repo.write("app.py", f"url('{TOKEN}')\n")
    repo.write(".env", f"API_KEY={VALUE}\n")
    repo.write("new.py", "a = 1\n")
    repo.git("add", "new.py")
    for clean in ("git commit -m x", "git add new.py && git commit -m x", "git commit -m x new.py"):
        assert ask(repo, clean) == (None, False), clean
    for bad in ("git commit -am x", "git commit -a -m x", "git commit -m x app.py", "git add app.py && git commit -m x", "git add .env; git commit -m x"):
        assert ask(repo, bad)[1], bad
    said, _ = ask(repo, "git add -A && git commit -m x")
    assert "app.py:1" in said and ".env:1" in said


def test_4_an_ignored_file_is_not_added(repo):
    repo.write(".gitignore", ".env\n")
    repo.write(".env", f"API_KEY={VALUE}\n")
    assert ask(repo, "git add . && git commit -m x") == (None, False)


def test_4_the_first_commit_of_a_project(project):
    project.write("a.py", "a = 1\n")
    project.git("add", "a.py")
    project.write("a.py", f"url('{TOKEN}')\n")
    assert ask(project, "git commit -m x") == (None, False)
    assert ask(project, "git commit -am x")[1]


# 5.
def test_5_an_old_secret_in_a_changed_file(repo):
    commit(repo, "config.py", f"url('{TOKEN}')\n")
    repo.write("config.py", f"a = 1\nurl('{TOKEN}')\n")
    assert ask(repo, "git commit -am x") == (None, False)
    assert ask(repo, "git add . && git commit -m x") == (None, False)


def test_5_a_merge(repo):
    repo.git("checkout", "-qb", "other")
    commit(repo, "a.py", "a = 1\n")
    repo.git("checkout", "-q", "main")
    commit(repo, "config.py", f"url('{TOKEN}')\n")
    repo.git("checkout", "-q", "other")
    repo.git("merge", "-q", "--no-ff", "--no-commit", "main")
    assert ask(repo, "git commit --no-edit") == (None, False)
    repo.write("a.py", f"url('{AWS}')\n")
    repo.git("add", "a.py")
    said, refused = ask(repo, "git commit --no-edit")
    assert refused and "a.py:1" in said and "config.py" not in said


# 6.
@pytest.mark.parametrize("command", [
    "git -C {folder} commit -m x", "cd {folder} && git commit -m x", "cd {folder}; git commit -m x", "cd {folder}\ngit commit -m x"])
def test_6_from_another_folder(repo, tmp_path, command):
    repo.write("config.py", f"url('{TOKEN}')\n")
    repo.git("add", "config.py")
    assert ask(repo, command.format(folder=repo.folder), cwd=tmp_path)[1]


@pytest.mark.parametrize("command", ["GIT_EDITOR=true git commit -m x", "make test && git commit -m x && git push", "git status; git commit -m 'a; b'"])
def test_6_among_other_things(repo, command):
    repo.write("config.py", f"url('{TOKEN}')\n")
    repo.git("add", "config.py")
    assert ask(repo, command)[1]


@pytest.mark.parametrize("command", [
    "git commit -m x 2>&1 | tail -3", "git commit -m x || true", "git commit -m \"$(cat <<'EOF'\nit's done; git push\nEOF\n)\"", "git commit -F - <<'EOF'\nit's done\nEOF"])
def test_6_as_agents_write_it(repo, command):
    assert ask(repo, command) == (None, False)
    repo.write("config.py", f"url('{TOKEN}')\n")
    repo.git("add", "config.py")
    assert ask(repo, command)[1]


def test_6_in_a_subfolder(repo):
    repo.write("src/config.py", f"url('{TOKEN}')\n")
    said, refused = ask(repo, "git add . && git commit -m x", cwd=repo.folder / "src")
    assert refused and "src/config.py:1" in said
    repo.write(".jig/secret-allow", entry("src/config.py", KNOWN, TOKEN) + "a made-up one\n")
    assert ask(repo, "git add . && git commit -m x", cwd=repo.folder / "src") == (None, False)


# 7.
@pytest.mark.parametrize("host", list(HOSTS))
def test_7_silent_when_clean(remote, host):
    remote.write("a.py", "a = 1\n")
    remote.git("add", "a.py")
    assert ask(remote, "git commit -m x", host) == (None, False)
    remote.git("commit", "-qm", "x")
    assert ask(remote, "git push", host) == (None, False)


@pytest.mark.parametrize("command", ["git status", "git diff --cached", "ls", "", 'grep "git push" README.md', "echo 'git commit'", "git log --grep push", "git stash push",
                                     "cat > a.md <<'EOF'\ngit commit -m x\nEOF"])
def test_7_silent_for_other_commands(repo, command):
    repo.write("config.py", f"url('{TOKEN}')\n")
    repo.git("add", "config.py")
    assert ask(repo, command) == (None, False)


def test_7_silent_for_another_tool(repo):
    data = {"hook_event_name": "PreToolUse", "tool_name": "Read", "tool_input": {"file_path": "git commit"}, "cwd": str(repo.folder)}
    assert ask(repo, "", stdin=json.dumps(data)) == (None, False)


# 8.
SECRETS = [
    (KNOWN, TOKEN, f"  call('{TOKEN}')"),
    (KNOWN, "github_pat_" + "a1B2c3" * 8, "see " + "github_pat_" + "a1B2c3" * 8),
    (KNOWN, "sk-" + "ant-api03-" + VALUE * 2, "k = '" + "sk-" + "ant-api03-" + VALUE * 2 + "'"),
    ("AWS access key id", AWS, f"id: {AWS}"),
    ("PEM private key block", KEY, KEY),
    (NAMED, f'API_KEY = "{VALUE}"', f'  API_KEY = "{VALUE}"  '),
    (NAMED, f"db_password: {VALUE}", f"db_password: {VALUE}"),
    (NAMED, f"API_KEY={TOKEN}", f"API_KEY={TOKEN}"),
]


@pytest.mark.parametrize("rule, digested, text", SECRETS, ids=[f"{i} {x[0]}" for i, x in enumerate(SECRETS)])
def test_8_secrets(repo, rule, digested, text):
    repo.write("a.txt", f"first\n{text}\n")
    repo.git("add", "a.txt")
    said, refused = ask(repo, "git commit -m x")
    assert refused and "a.txt:2" in said and entry("a.txt", rule, digested) in said
    assert digested not in said and VALUE not in said


@pytest.mark.parametrize("text", [
    "API_KEY = 'your-api-key-goes-in-here-1234'", "password = changeme1234567890abcd", "token: xxxxxxxxxxxxxxxxxxxxxxxx", "token = <token>",
    'API_KEY = os.environ["API_KEY"]', "token = getToken()", "password = 'hunter2'", "secret = OAuth2TokenProviderFactory",
    "sha256 = '" + "9f86d081884c7d65" * 4 + "'", "if '-----BEGIN " + "PRIVATE KEY-----' in text:", "ghp_" + "x" * 36,
    "password = dummyA1b2C3d4E5f6G7h8I9", "token = test-A1b2C3d4E5f6G7h8I9", "session_token_url = https://x.org/a1b2c3d4e5f6a7b8c9d0e1",
    "sk-loading-indicator-wrapper-large", "task-Runner2-with-long-name-abc"])
def test_8_no_secrets(repo, text):
    repo.write("a.py", f"{text}\n")
    repo.git("add", "a.py")
    assert ask(repo, "git commit -m x") == (None, False)


def test_8_files_with_examples(repo):
    repo.write(".env.example", f"API_KEY={VALUE}\n")
    repo.git("add", ".env.example")
    assert ask(repo, "git commit -m x") == (None, False)
    repo.write(".env.example", f"API_KEY={TOKEN}\n")
    repo.git("add", ".env.example")
    said, refused = ask(repo, "git commit -m x")
    assert refused and entry(".env.example", KNOWN, TOKEN) in said


# 9.
def test_9_exceptions(remote):
    remote.write("a.py", f"url('{TOKEN}')\n")
    remote.git("add", "a.py")
    line = entry("a.py", KNOWN, TOKEN)
    for text in (line, "# " + line + "a made-up one", entry("b.py", KNOWN, TOKEN) + "a made-up one"):
        remote.write(".jig/secret-allow", text + "\n")
        assert ask(remote, "git commit -m x")[1], text
    remote.write(".jig/secret-allow", f"# ours\n\n{line}a made-up one\n")
    assert ask(remote, "git commit -m x") == (None, False)
    remote.git("commit", "-qm", "x")
    assert ask(remote, "git push") == (None, False)


# 10.
@pytest.mark.parametrize("host", list(HOSTS))
def test_10_git_gives_an_error(project, host):
    project.write("broken/.git", "gitdir: /nowhere\n")
    said, refused = ask(project, "git commit -m x", host, cwd=project.folder / "broken")
    assert not refused and "not scanned" in said


@pytest.mark.parametrize("command", ['cd "$(git rev-parse --show-toplevel)" && git commit -m x', 'git -C "$DIR" push'])
def test_10_a_folder_that_only_a_shell_knows(repo, command):
    said, refused = ask(repo, command)
    assert not refused and "not scanned" in said


@pytest.mark.parametrize("stdin", ["", "x", "[]"])
def test_10_input_that_cannot_be_read(project, stdin):
    said, refused = ask(project, "", stdin=stdin)
    assert not refused and "not scanned" in said


def test_10_no_project(project, tmp_path):
    (tmp_path / "empty").mkdir()
    assert ask(project, "git commit -m x", cwd=tmp_path / "empty") == (None, False)


# 11.
def test_11_settings_of_the_user(repo):
    for name, value in (("diff.noprefix", "true"), ("color.diff", "always"), ("color.ui", "always"), ("diff.external", "true"), ("diff.mnemonicPrefix", "true")):
        repo.git("config", name, value)
    repo.write("config.py", f"url('{TOKEN}')\n")
    repo.git("add", "config.py")
    said, refused = ask(repo, "git commit -m x")
    assert refused and entry("config.py", KNOWN, TOKEN) in said
    repo.git("commit", "-qm", "x")
    said, refused = ask(repo, "git push")
    assert refused and entry("config.py", KNOWN, TOKEN) in said


# 12.
def test_12_the_plugin_stays_small(lean):
    files = [f for f in lean.rglob("*") if f.is_file() and not f.is_symlink() and "__pycache__" not in f.parts]
    assert sum(len(f.read_bytes().splitlines()) for f in files) <= 1020


def test_12_a_large_commit(repo):
    repo.write("a.py", "".join(f"value_{i} = {i}\n" for i in range(10_000)) + f"url('{TOKEN}')\n")
    repo.git("add", "a.py")
    said, refused = ask(repo, "git commit -m x")
    assert refused and "a.py:10001" in said
