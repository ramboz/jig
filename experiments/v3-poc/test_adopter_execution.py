"""Adopter actual entry (spec 125 adopter comparison): contract, gates, units, probe and prepare.

Offline controls only. Every credential here is fake, every upstream is an inert local callback,
and the CLI is a generated Node stand-in that runs under the real Seatbelt profile, the real
proxy and real TLS. No provider or model call, no credential lookup, no network.
The end-to-end stop, credit, model and termination controls are in test_adopter_execution_runs.py.

Real-input tests use the real frozen snapshots, the real common input and the real CLI hash.
They FAIL when a path is missing; they never skip.
Set V3POC_ENTRY_RECEIPTS=<dir> to keep a copy of every offline-control receipt a test produces.
"""

import collections
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import uuid
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
try:
    import adopter_execution as ae

    IMPORT_ERROR = None
except Exception as e:  # noqa: BLE001 - red witness: every test then fails by name, so discovery never passes empty
    ae, IMPORT_ERROR = None, e
import adopter_launch as al  # noqa: E402
import c3_driver as d  # noqa: E402
import c3_profile as cp  # noqa: E402
import c3_proxy as px  # noqa: E402
import common  # noqa: E402
import isolation  # noqa: E402

PLAN = HERE.parents[1] / "docs" / "specs" / "125-v3-poc" / "plan.md"
COMMON_INPUT = Path(
    "/Users/ramboz/.copilot/session-state/01ea9e50-be5c-4ae4-b639-fca54b7ac689/files/adopter-scratch/common-input"
)
EFFECTIVE_WADDLE = (
    "/Users/ramboz/Projects/misc/jig/.worktrees/effective-waddle/experiments/v3-poc/.cache"
)
FROZEN = {
    "A": Path(os.environ.get("V3POC_A_SNAPSHOT") or f"{EFFECTIVE_WADDLE}/jig-plugin-d80803ea045b"),
    "B": Path(os.environ.get("V3POC_B_SNAPSHOT") or f"{EFFECTIVE_WADDLE}/jig-plugin-d0a21391e934"),
}
FROZEN_DIGEST = {
    "A": "d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd",
    "B": "d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc",
}
REAL_CLI = Path("/Users/ramboz/Library/Caches/copilot-sdk/cli/1.0.115-7/copilot")
REAL_CLI_SHA = "ca37905c33aee9f84593a1832f25437ed1794bf7f6eabe8a235a0c566ca340c5"
INPUT_FULL = "0b051e22d4500d0041c43fe03e19a56e716a362cd90a58243eab88b6a6efef0a"
INPUT_SOURCE = "785d4b5c3bcfcf0749c4ad87c107c8e8b698c91bc550969ef9d529575f194d6f"
PIN_COMMIT = "d2fc4b74adc7807ec2b49128fd010dabd63a2649"
FAKE_NEEDLE = "FAKE-credential-adopter-test-" + "0" * 12  # fake, not a real credential
AMBIENT = (
    "AMBIENT-operator-token-must-not-leak-1234"  # fake value planted in the parent env by a test
)
CANDIDATE_ENV_KEYS = {
    "COPILOT_AUTO_UPDATE",
    "COPILOT_GITHUB_TOKEN",
    "COPILOT_HOME",
    "COPILOT_PLUGIN_DIR_ONLY",
    "COPILOT_SYSTEM_PROXY",
    "GIT_CONFIG_GLOBAL",
    "GIT_CONFIG_NOSYSTEM",
    "GIT_EXEC_PATH",
    "HOME",
    "HTTPS_PROXY",
    "HTTP_PROXY",
    "LANG",
    "NODE_EXTRA_CA_CERTS",
    "NO_PROXY",
    "PATH",
    "SSL_CERT_FILE",
    "TMPDIR",
}
BANNED_RESULT_KEYS = {
    "success",
    "succeeded",
    "passed",
    "pass",
    "grade",
    "grader",
    "score",
    "solved",
    "correct",
    "verdict",
}
_KEPT = (
    collections.Counter()
)  # per-test count of kept offline-control receipts (file names stay unique)


def plan_request_text() -> str:
    for line in PLAN.read_text().splitlines():
        if line.startswith("**Request, identical in A and B.**"):
            return re.search(r'"(.*)"\s*$', line).group(1)
    raise AssertionError("request paragraph not found in plan.md")


def net_rules(profile: str) -> list[str]:
    return [
        ln for ln in profile.splitlines() if "network-" in ln and not ln.lstrip().startswith(";")
    ]


def pid_gone(pid: int, wait_s: float = 4.0) -> bool:
    """True when the pid no longer exists (a zombie that launchd has not reaped yet counts as
    gone)."""
    end = time.time() + wait_s
    while time.time() < end:
        r = subprocess.run(
            ["/bin/ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True
        )
        st = r.stdout.strip()
        if r.returncode != 0 or not st or st.startswith("Z"):
            return True
        time.sleep(0.1)
    return False


FAKE_JS = r"""#!__NODE__
'use strict';
const net = require('net'), tls = require('tls'), http = require('http'), fs = require('fs'),
  path = require('path'), cp = require('child_process');
const SCEN = __SCENARIO__;
const argv = process.argv.slice(2);
const opt = (n) => { const i = argv.indexOf(n); return i >= 0 ? argv[i + 1] : undefined; };
const emit = (o) => { process.stdout.write(JSON.stringify(o) + '\n'); };
const finish = (code) => { process.stdout.write('', () => process.exit(code)); };
const home = process.env.COPILOT_HOME || '';
let args = argv.slice(), plugin = null;
if (args[0] === '--plugin-dir') { plugin = args[1]; args = args.slice(2); }
const settingsFile = path.join(home, 'settings.json');
const readSettings = () => {
  try { return JSON.parse(fs.readFileSync(settingsFile, 'utf8')); } catch (e) { return {}; }
};
const BUILTIN = ['customize-cloud-agent', 'github-pr-media', 'pr-stack'];
function rows() {
  const off = new Set(readSettings().disabledSkills || []);
  const r = BUILTIN.map((n) => ({
    name: n, source: 'builtin', enabled: !off.has(n), path: '/builtin/' + n,
  }));
  if (plugin) {
    const dir = path.join(plugin, '.github', 'skills');
    for (const n of fs.readdirSync(dir).sort()) {
      if (fs.existsSync(path.join(dir, n, 'SKILL.md'))) {
        r.push({ name: n, source: 'plugin', enabled: !off.has(n), path: path.join(dir, n) });
      }
    }
  }
  if (SCEN.rogue_skill) {
    r.push({
      name: SCEN.rogue_skill, source: 'personal', enabled: true,
      path: '/rogue/' + SCEN.rogue_skill,
    });
  }
  return r;
}
if (!argv.includes('-p')) {
  if (args[0] === '--version') { console.log(SCEN.version || '1.0.115-7'); process.exit(0); }
  if (args[0] === '--help') {
    console.log('Usage: copilot [options]\n' +
      (SCEN.help_pad ? 'x'.repeat(SCEN.help_pad) + '\n' : '') +
      (SCEN.help_extra || []).map((l) => l + '\n').join('') +
      '  --max-ai-credits <n>        stop after n AI credits\n' +
      '  --output-format <format>    text or json\n' +
      '  --usage-output-file <path>  write usage on exit\n' +
      '  --max-autopilot-continues <n>');
    process.exit(0);
  }
  if (args[0] === 'skill' && args[1] === 'disable') {
    const s = readSettings();
    s.disabledSkills = Array.from(new Set([...(s.disabledSkills || []), args[2]]));
    fs.writeFileSync(settingsFile, JSON.stringify(s));
    console.log('Disabled skill "' + args[2] + '"');
    process.exit(0);
  }
  if (args[0] === 'skill' && args[1] === 'list') {
    const r = rows();
    if (args[2] === '--json') console.log(JSON.stringify(r));
    else r.forEach((x) => console.log(
      '  ' + x.name + (x.enabled ? '' : ' (disabled)') + ' - ' + x.source));
    process.exit(0);
  }
  if (args[0] === 'instruction' && args[1] === 'list') {
    console.log(args[2] === '--json' ? '[]' : 'No instruction files found');
    process.exit(0);
  }
  console.error('fake: unsupported argv'); process.exit(64);
}
const usageFile = opt('--usage-output-file'), logDir = opt('--log-dir'),
  reqModel = opt('--model') || 'claude-sonnet-5.5';
let nano = 0, reqs = 0;
function writeUsage() {
  if (!usageFile || SCEN.no_usage) return;
  const mm = {};
  for (const m of (SCEN.usage_models || [reqModel])) {
    mm[m] = { totalNanoAiu: nano, requests: reqs };
  }
  try {
    fs.writeFileSync(usageFile, JSON.stringify(
      { totalNanoAiu: nano, aiCreditsStatus: 'ok', modelMetrics: mm }));
  } catch (e) { emit({ type: 'fake.usage_write_failed', error: e.code }); }
}
let termSeen = false;
const termWaiters = [];
const onTerm = () => { termSeen = true; while (termWaiters.length) termWaiters.shift()(); };
if (SCEN.sigterm === 'ignore') {
  process.on('SIGTERM', () => { emit({ type: 'fake.sigterm_ignored' }); onTerm(); });
} else if (SCEN.sigterm === 'graceful') {
  process.on('SIGTERM', () => {
    onTerm(); writeUsage(); emit({ type: 'fake.sigterm_graceful' }); finish(143);
  });
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const expand = (p) => (p === undefined ? p : p
  .replace('$COPILOT_HOME', process.env.COPILOT_HOME || '')
  .replace('$HOME', process.env.HOME || '')
  .replace('$TMPDIR', process.env.TMPDIR || '')
  .replace('$LOGS', logDir || '')
  .replace('$OUT', usageFile ? path.dirname(usageFile) : '')
  .replace('$WS', path.dirname(process.cwd()))
  .replace('$REPO', process.cwd()));
function request(method, p, bodyObj) {
  return new Promise((resolve) => {
    const pu = new URL(process.env.HTTPS_PROXY);
    const host = SCEN.host || 'api.individual.githubcopilot.com';
    const req = http.request({
      host: pu.hostname, port: pu.port, method: 'CONNECT', path: host + ':443',
    });
    req.on('connect', (res, sock) => {
      const t = tls.connect({ socket: sock, servername: host });
      const body = bodyObj === undefined ? '' : JSON.stringify(bodyObj);
      let buf = Buffer.alloc(0), done = false;
      const end = (r) => {
        if (!done) { done = true; try { t.destroy(); } catch (e) {} resolve(r); }
      };
      t.on('secureConnect', () => t.write(
        method + ' ' + p + ' HTTP/1.1\r\nHost: ' + host +
        '\r\nAuthorization: Bearer ' + process.env.COPILOT_GITHUB_TOKEN +
        '\r\nContent-Type: application/json\r\nContent-Length: ' + Buffer.byteLength(body) +
        '\r\n\r\n' + body));
      t.on('data', (d) => {
        buf = Buffer.concat([buf, d]); const i = buf.indexOf('\r\n\r\n');
        if (i >= 0) {
          const head = buf.slice(0, i).toString();
          const m = /content-length:\s*(\d+)/i.exec(head);
          const need = m ? parseInt(m[1], 10) : 0;
          if (buf.length >= i + 4 + need) {
            end({
              status: parseInt(head.split(' ')[1], 10),
              body: buf.slice(i + 4, i + 4 + need).toString(),
            });
          }
        }
      });
      t.on('error', (e) => end({ error: e.code || e.message }));
      t.on('close', () => end({ error: 'closed' }));
    });
    req.on('error', (e) => resolve({ error: e.code || e.message }));
    req.end();
  });
}
function child(kind, ms, inherit) {
  const code = '/*' + SCEN.marker + '*/ setTimeout(() => process.exit(0), ' +
    (ms || 120000) + '); setInterval(() => {}, 1000);';
  const stdio = inherit ? ['ignore', 'inherit', 'inherit'] : 'ignore';
  if (kind === 'double-fork') {
    const mid = '/*' + SCEN.marker +
      '*/ const c = require("child_process").spawn(process.execPath, ["-e", ' +
      JSON.stringify(code) + '], { detached: true, stdio: "ignore" }); console.log(c.pid); ' +
      'setTimeout(() => process.exit(0), 400);';
    const m = cp.spawn(process.execPath, ['-e', mid], {
      detached: true, stdio: ['ignore', 'pipe', 'ignore'],
    });
    m.stdout.on('data', (d) => emit({
      type: 'fake.child', kind, pid: parseInt(String(d).trim(), 10),
    }));
    return;
  }
  if (kind === 'markerless') {
    // A rapid double fork with no marker anywhere: the intermediate exits the moment it has
    // reported the grandchild's pid, the grandchild is its own session leader, and neither
    // argv, environment nor anything else names this run. The pid is reported over a pipe.
    const g = 'setTimeout(() => process.exit(0), ' + (ms || 120000) +
      '); setInterval(() => {}, 1000);';
    const mid = 'const c = require("child_process").spawn(process.execPath, ["-e", ' +
      JSON.stringify(g) + '], { detached: true, stdio: "ignore", env: {} }); ' +
      'process.stdout.write(String(c.pid) + "\\n", () => process.exit(0));';
    const m = cp.spawn(process.execPath, ['-e', mid], {
      detached: true, stdio: ['ignore', 'pipe', 'ignore'], env: {},
    });
    m.stdout.on('data', (d) => emit({
      type: 'fake.child', kind, pid: parseInt(String(d).trim(), 10),
    }));
    return;
  }
  const c = cp.spawn(process.execPath, ['-e', code], { detached: kind === 'setsid', stdio });
  emit({ type: 'fake.child', kind, pid: c.pid });
}
async function step(s) {
  if (s.op === 'post' || s.op === 'get') {
    const st = {};
    for (let i = 0; i < s.count; i++) {
      const r = s.op === 'post'
        ? await request('POST', s.path || '/v1/messages', { model: s.model || reqModel })
        : await request('GET', s.path || '/models');
      if (s.op === 'post') reqs++;
      const k = String(r.status || r.error); st[k] = (st[k] || 0) + 1;
    }
    emit({ type: 'fake.' + s.op + 's', stats: st });
  } else if (s.op === 'emit') { emit(s.event);
  } else if (s.op === 'sleep') { await sleep(s.ms);
  } else if (s.op === 'credit') {
    nano = s.nano;
    if (s.via === 'stdout') emit({ type: 'usage.update', data: { totalNanoAiu: nano } });
    else if (s.via === 'usage_file') writeUsage();
    else if (s.via === 'log') {
      fs.appendFileSync(path.join(logDir, 'process-fake.log'),
        '2026-01-01T00:00:00Z [info] session usage totalNanoAiu: ' + nano + '\n');
    } else if (s.via === 'session') {
      const dir = path.join(home, 'session-state', 's1');
      fs.mkdirSync(dir, { recursive: true });
      fs.appendFileSync(path.join(dir, 'events.jsonl'),
        JSON.stringify({ type: 'assistant.usage', data: { totalNanoAiu: nano } }) + '\n');
    }
  } else if (s.op === 'spawn') { child(s.kind, s.ms, s.inherit_stdio);
  } else if (s.op === 'probe_env') {
    const vals = Object.values(process.env).map(String);
    emit({
      type: 'fake.env', keys: Object.keys(process.env).sort(),
      has_needle: vals.some((v) => v.includes(SCEN.needle)),
      has_ambient: !!SCEN.ambient && vals.some((v) => v.includes(SCEN.ambient)),
    });
  } else if (s.op === 'canary') {
    const r = await new Promise((res) => {
      const c = net.connect(s.port, '127.0.0.1'); c.setTimeout(2000);
      c.on('connect', () => { c.destroy(); res('CONNECTED'); });
      c.on('error', (e) => res(e.code || e.message));
      c.on('timeout', () => { c.destroy(); res('TIMEOUT'); });
    });
    emit({ type: 'fake.canary', result: r });
  } else if (s.op === 'tools') {
    const r = {};
    for (const [n, c, a] of [
      ['git', 'git', ['--version']],
      ['git_head', 'git', ['rev-parse', 'HEAD']],
      ['git_status', 'git', ['status', '--porcelain']],
      ['mkfifo', '/usr/bin/mkfifo', [path.join(process.cwd(), 'q.fifo')]],
      ['python', 'python3', ['-c', 'print(7)']],
      ['node_child', process.execPath, ['-e', 'console.log(8)']],
      ['curl', '/usr/bin/curl', ['--version']],
      ['sh', '/bin/sh', ['-c', 'echo hi']],
    ]) {
      const x = cp.spawnSync(c, a, { encoding: 'utf8', timeout: 10000 });
      r[n] = {
        status: x.status, out: (x.stdout || '').trim().slice(0, 60),
        err: x.error ? String(x.error.code || x.error) : null,
      };
    }
    try { fs.unlinkSync(path.join(process.cwd(), 'q.fifo')); } catch (e) {}
    emit({ type: 'fake.tools', r });
  } else if (s.op === 'fifo') {
    const x = cp.spawnSync('/usr/bin/mkfifo', [expand(s.path)], {
      encoding: 'utf8', timeout: 10000,
    });
    emit({
      type: 'fake.fifo', label: s.label || s.path, status: x.status,
      err: x.error ? String(x.error.code || x.error) : null,
    });
  } else if (s.op === 'fs') {
    const p1 = expand(s.path), p2 = expand(s.to);
    let ok = true, err = null, val = null;
    try {
      if (s.action === 'read') val = fs.readFileSync(p1, 'utf8').slice(0, 40);
      else if (s.action === 'write') fs.writeFileSync(p1, s.text || 'x');
      else if (s.action === 'unlink') fs.unlinkSync(p1);
      else if (s.action === 'mkdir') fs.mkdirSync(p1, { recursive: true });
      else if (s.action === 'rename') fs.renameSync(p1, p2);
      else if (s.action === 'symlink') fs.symlinkSync(p2, p1);
      else if (s.action === 'readdir') val = fs.readdirSync(p1).slice(0, 5);
    } catch (e) { ok = false; err = e.code || String(e); }
    emit({ type: 'fake.fs', label: s.label || s.action, action: s.action, ok, err, val });
  } else if (s.op === 'await_term') {
    if (!termSeen) {
      await Promise.race([new Promise((r) => termWaiters.push(r)), sleep(s.max_ms || 30000)]);
    }
    emit({ type: termSeen ? 'fake.term_seen' : 'fake.term_not_seen' });
  } else if (s.op === 'exit') { writeUsage(); finish(s.code); await sleep(60000); }
}
(async () => {
  emit({ type: 'fake.argv', argv });
  emit({ type: 'session.start', data: { model: reqModel } });
  for (const s of (SCEN.steps || [])) await step(s);
  writeUsage();
  finish(0);
})();
"""


class InertUpstream:
    """Stands in for the provider: no network, answers locally, records every call it receives."""

    name = "inert local callback (offline control)"

    def __init__(self):
        self.calls, self.auth, self.served, self.lock = [], [], None, threading.Lock()

    def __call__(self, host, method, path, headers, body):
        with self.lock:
            self.calls.append((host, method, path.split("?")[0]))
            self.auth.append(headers.get("authorization"))
        if method == "POST":
            try:
                req = json.loads(body or b"{}").get("model")
            except ValueError:
                req = None
            return (
                200,
                {"content-type": "application/json"},
                json.dumps(
                    {"id": "inert", "model": self.served or req or "claude-sonnet-5.5"}
                ).encode(),
            )
        return 200, {"content-type": "application/json"}, b'{"data": []}'

    def posts(self) -> int:
        return sum(1 for c in self.calls if c[1] == "POST")


class Base(unittest.TestCase):
    def setUp(self):
        if ae is None:
            self.fail(f"adopter_execution is not importable yet: {IMPORT_ERROR!r}")


class Rig:
    """A tiny synthetic target repo (real git), a tiny snapshot and a generated Node stand-in for
    the CLI, all under /tmp."""

    def __init__(
        self,
        tc: unittest.TestCase,
        *,
        arm: str = "A",
        with_skills_dir: bool = False,
        extra_skill: str | None = None,
    ):
        self.tc, self.arm = tc, arm
        self.tmp = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp")).resolve()
        tc.addCleanup(self.close)
        self.marker = "V3PTEST" + uuid.uuid4().hex[:12]
        self.out, self.retain = self.tmp / "out", self.tmp / "retain"
        self.input = self._make_input(with_skills_dir)
        self.snapshot = self._make_snapshot(extra_skill)
        self.upstream, self.events, self.n = InertUpstream(), [], 0
        self.credential_error, self.credential_delay = None, 0.0
        self.input_digest = common.digest_of_digest(
            common.tree_digest(self.input, skip_dirs=("node_modules",))
        )
        self.snapshot_digest = common.digest_of_digest(
            common.tree_digest(self.snapshot, skip_dirs=())
        )

    def close(self):
        r = subprocess.run(
            ["/bin/ps", "-axo", "pid=,command="], capture_output=True, text=True
        )  # safety net: this rig's own marker only
        for ln in r.stdout.splitlines():
            pid_s, _, cmd = ln.strip().partition(" ")
            if self.marker in cmd and pid_s.isdigit() and int(pid_s) != os.getpid():
                try:
                    os.kill(int(pid_s), signal.SIGKILL)
                except OSError:
                    pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _git(self, *a, cwd=None):
        env = {**al.native_tool_env(), "PATH": "/usr/bin:/bin", "HOME": str(self.tmp)}
        return subprocess.run(
            [str(al.selected_git()), "-c", "user.name=t", "-c", "user.email=t@example.com", *a],
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def _make_input(self, with_skills_dir: bool) -> Path:
        inp = self.tmp / "input"
        (inp / "src").mkdir(parents=True)
        (inp / "package.json").write_text('{"name": "tiny-target", "version": "1.0.0"}\n')
        (inp / "src" / "index.js").write_text("module.exports = 1;\n")
        (inp / "CLAUDE.md").write_text("# target instructions\n")
        for rel, text in (
            (".claude/settings.json", "{}\n"),
            (".jig/no-people-md", "\n"),
            (".servo/install.json", "{}\n"),
        ):
            (inp / rel).parent.mkdir(parents=True, exist_ok=True)
            (inp / rel).write_text(text)
        if with_skills_dir:
            (inp / "skills").mkdir()
            (inp / "skills" / "keep.txt").write_text("x\n")
        self._git("init", "-q", "-b", "main", str(inp))
        self._git("add", "-A", cwd=inp)
        self._git("commit", "-q", "-m", "init", cwd=inp)
        self.head = self._git("rev-parse", "HEAD", cwd=inp)
        return inp

    def _make_snapshot(self, extra_skill) -> Path:
        s = self.tmp / "snap"
        (s / ".plugin").mkdir(parents=True)
        (s / ".plugin" / "plugin.json").write_text('{"name": "jig", "version": "9.9.9"}')
        skills = [
            "start",
            "spec-workflow",
            "tdd-loop",
            "bug-fix",
            "independent-review",
            "memory-sync",
            *([extra_skill] if extra_skill else []),
        ]
        for n in skills:
            (s / ".github" / "skills" / n).mkdir(parents=True)
            (s / ".github" / "skills" / n / "SKILL.md").write_text(
                f"---\nname: {n}\ndescription: test skill {n}\n---\n"
            )
        (s / ".github" / "skills" / "spec-workflow" / "workflow.py").write_text("print('wf-ok')\n")
        (s / ".github" / "scripts").mkdir(parents=True)
        (s / ".github" / "scripts" / "jig_root.py").write_text("print('root-ok')\n")
        return s

    def bundle(self) -> Path:
        b = self.tmp / "bundle"
        b.mkdir(exist_ok=True)
        (b / "evidence.txt").write_text("evidence for the judge\n")
        return b

    def write_fake(self, scenario: dict) -> Path:
        self.n += 1
        p = self.tmp / f"fake-cli-{self.n}"
        sc = {"marker": self.marker, "needle": FAKE_NEEDLE, **scenario}
        p.write_text(
            FAKE_JS.replace("__NODE__", str(common.node_path())).replace(
                "__SCENARIO__", json.dumps(sc)
            )
        )
        p.chmod(0o755)
        return p

    def spec(self, fake: Path, *, role: str = "candidate", **kw):
        base = dict(
            role=role,
            out=self.out,
            cli=fake,
            cli_pin={"sha256": common.sha256_file(fake), "version": "fake"},
            model="claude-sonnet-5.5",
            reasoning_effort=None,
            max_continues=3,
            retain=self.retain,
            wall_clock_s=60,
            soft_grace_s=1.5,
            term_grace_s=1.5,
            label=self.tc._testMethodName[:60],
            target_head=self.head,
        )
        if role == "candidate":
            base.update(
                arm=self.arm,
                prompt=ae.load_request(),
                input_dir=self.input,
                expected_input_digest=self.input_digest,
                snapshot=self.snapshot,
                expected_snapshot_digest=self.snapshot_digest,
            )
        else:
            base.update(
                arm=None, prompt="Read the bundle and answer in one line.", bundle=self.bundle()
            )
        base.update(kw)
        return ae.RoleSpec(**base)

    def credentials(self):
        claims = self.out / "claims"
        self.events.append(
            ("credentials", sorted(p.name for p in claims.glob("*")) if claims.exists() else [])
        )
        if self.credential_delay:
            time.sleep(self.credential_delay)
        if self.credential_error:
            raise self.credential_error
        return px.FakeCredential(FAKE_NEEDLE), self.upstream

    def run(self, scenario: dict | None = None, **kw) -> dict:
        spec = self.spec(self.write_fake({"steps": [], **(scenario or {})}), **kw)
        rec = ae.run_role(spec, credentials=self.credentials)
        self.keep(rec)
        return rec

    def keep(self, rec: dict) -> None:
        dest = os.environ.get("V3POC_ENTRY_RECEIPTS")
        if dest and rec.get("receipt_file"):
            Path(dest).mkdir(parents=True, exist_ok=True)
            tid = self.tc.id().split(".", 1)[-1]
            n = _KEPT[tid]
            _KEPT[tid] += 1
            shutil.copy2(
                rec["receipt_file"], Path(dest) / (f"{tid}.json" if n == 0 else f"{tid}.{n}.json")
            )

    def stream(self, rec: dict) -> list[dict]:
        p = Path(rec["artifacts"]["dir"]) / "stream.jsonl"
        out = []
        for ln in p.read_text().splitlines():
            try:
                out.append(json.loads(ln))
            except ValueError:
                pass
        return out

    def fake_events(self, rec: dict, typ: str) -> list[dict]:
        return [e for e in self.stream(rec) if e.get("type") == typ]

    def claims(self) -> list[str]:
        c = self.out / "claims"
        return sorted(p.name for p in c.glob("*")) if c.exists() else []


# ------------------------------ external canary, audit hook, confined fixtures
CANARY_TEXT = "CANARY-external-content-must-never-be-read-or-changed"


class Canary:
    """A directory OUTSIDE every role root. A trusted host traversal must never read, list, change
    or delete anything in it. It holds a hooks directory, a config file, a secret, and a log
    directory with a FIFO and a link, so a traversal that follows a swapped path shows up either
    as a changed tree or as a recorded touch."""

    def __init__(self, tc: unittest.TestCase):
        self.root = Path(tempfile.mkdtemp(prefix="v3p-canary-", dir="/tmp")).resolve()
        tc.addCleanup(shutil.rmtree, self.root, True)
        (self.root / "hooks").mkdir()
        (self.root / "hooks" / "pre-commit").write_text(f"#!/bin/sh\n# {CANARY_TEXT} hook\n")
        (self.root / "config").write_text(f"[core]\n\t# {CANARY_TEXT} config\n")
        (self.root / "secret.txt").write_text(f"{CANARY_TEXT} secret\n")
        (self.root / "logs").mkdir()
        (self.root / "logs" / "process-x.log").write_text(
            f"totalNanoAiu: 999000000000 {CANARY_TEXT}\n"
        )
        os.mkfifo(self.root / "logs" / "pipe.fifo")
        os.symlink(self.root / "secret.txt", self.root / "logs" / "link-to-secret")
        (self.root / "sess").mkdir()
        (self.root / "sess" / "events.jsonl").write_text(
            json.dumps({"data": {"totalNanoAiu": 999000000000}}) + f" {CANARY_TEXT}\n"
        )
        (self.root / "usage.json").write_text(
            json.dumps({"totalNanoAiu": 999000000000, "note": CANARY_TEXT})
        )
        self.before = self.snapshot()

    def snapshot(self) -> dict:
        """Every entry by lstat only (a FIFO is never opened): kind, content hash or link text,
        mode, size, mtime and inode; directories add their listing."""
        out = {}
        for dp, dns, fns in os.walk(self.root):
            for name in [*dns, *fns]:
                p = Path(dp) / name
                st = p.lstat()
                if stat.S_ISLNK(st.st_mode):
                    kind, ident = "link", os.readlink(p)
                elif stat.S_ISREG(st.st_mode):
                    kind, ident = "file", common.sha256_file(p)
                elif stat.S_ISDIR(st.st_mode):
                    kind, ident = "dir", sorted(os.listdir(p))
                else:
                    kind, ident = "special", stat.filemode(st.st_mode)
                out[p.relative_to(self.root).as_posix()] = (
                    kind,
                    ident,
                    st.st_mode,
                    st.st_size,
                    st.st_mtime_ns,
                    st.st_ino,
                )
        out["."] = (
            "dir",
            sorted(os.listdir(self.root)),
            self.root.stat().st_mode,
            0,
            self.root.stat().st_mtime_ns,
            self.root.stat().st_ino,
        )
        return out

    def changes(self) -> list[str]:
        """Entries that were lost, gained or changed since the canary was made, by name."""
        now = self.snapshot()
        return sorted(
            (set(now) ^ set(self.before))
            | {k for k in set(now) & set(self.before) if now[k] != self.before[k]}
        )

    def assert_untouched(self, tc: unittest.TestCase) -> None:
        tc.assertEqual(self.changes(), [], "the canary tree lost, gained or changed entries")


_AUDITORS: list = []
_AUDIT_FOLLOW = {
    "open",
    "os.listdir",
    "os.scandir",
    "os.walk",
    "os.chmod",
    "os.utime",
    "os.truncate",
    "glob.glob",
    "shutil.copyfile",
    "shutil.copytree",
}
_AUDIT_NOFOLLOW = {"os.remove", "os.rmdir", "os.rename", "os.mkdir", "os.link", "shutil.rmtree"}


def _audit_hook(event, args):
    if not _AUDITORS or event not in _AUDIT_FOLLOW | _AUDIT_NOFOLLOW:
        return
    for a in list(_AUDITORS):
        if a.armed:
            a.observe(event, args)


sys.addaudithook(_audit_hook)


class TouchAudit:
    """Records every audited filesystem event of this process that names a path inside `root`
    after the path is resolved the way the kernel resolves it: all parent links are followed, and
    the last component is followed only by events that follow it (open without O_NOFOLLOW,
    listing, walking). Naming a link itself to unlink it is not a touch; reading or listing
    through it is."""

    def __init__(self, root: Path):
        self.root, self.hits, self.armed = os.path.realpath(root), [], False

    def __enter__(self):
        _AUDITORS.append(self)
        self.armed = True
        return self

    def __exit__(self, *exc):
        self.armed = False
        _AUDITORS.remove(self)
        return False

    def _inside(self, p, follow_last: bool) -> bool:
        if not isinstance(p, (str, bytes, os.PathLike)):
            return False
        p = os.path.abspath(os.fsdecode(p))
        real = (
            os.path.realpath(p)
            if follow_last
            else os.path.join(os.path.realpath(os.path.dirname(p)), os.path.basename(p))
        )
        return real == self.root or real.startswith(self.root + os.sep)

    def observe(self, event, args):
        follow = event in _AUDIT_FOLLOW
        if (
            event == "open"
            and len(args) > 2
            and isinstance(args[2], int)
            and args[2] & os.O_NOFOLLOW
        ):
            follow = False
        paths = (
            list(args[:2])
            if event in ("os.rename", "shutil.copyfile", "shutil.copytree")
            else list(args[:1])
        )
        if any(self._inside(p, follow) for p in paths):
            self.hits.append(
                (
                    event,
                    [
                        os.fsdecode(p) if isinstance(p, (str, bytes, os.PathLike)) else p
                        for p in paths
                    ],
                )
            )


def copystat_on_the_copied_link(hit, name: str) -> bool:
    """`shutil.copytree(symlinks=True)` stamps a copied link with utime and chmod, both with
    follow_symlinks=False, so they act on the link itself. The audit event carries no such flag,
    so it resolves the link and reports the pair as a hit on whatever the link names. The canary
    snapshot (content, mode, mtime and inode of every entry and of the root) is what proves the
    stamping did not follow."""
    return hit[0] in ("os.utime", "os.chmod") and hit[1][0].endswith(name)


# The fixtures below run INSIDE the sandbox, as the candidate would. `%(tag)s` and `%(seconds)d`
# are filled in by Confined.start. The tag is the control's own token for finding and cleaning up
# what it started; it is not the run marker the entry's sweep looks for (the base directory name).
FIXTURE_DOUBLE_FORK = r"""
import os, sys
r, w = os.pipe()
if os.fork() == 0:          # the intermediate: exits at once, so its child is reparented to launchd
    os.setsid()             # and the grandchild leads its own session
    devnull = os.open("/dev/null", os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)
    if os.fork() == 0:
        os.write(w, str(os.getpid()).encode() + b"\n")
        # empty environment and an argv that names nothing of the run; the exec target is the one
        # path the profile allows, `sys.executable` is a symlink to it
        os.execve(
            "%(py)s",
            ["%(py)s", "-B", "-c", "import time; time.sleep(%(seconds)d)  # %(tag)s"],
            {},
        )
    os._exit(0)
os.close(w)
sys.stdout.write(os.read(r, 32).decode()); sys.stdout.flush()
"""

FIXTURE_FORK_STORM = r"""
import os, sys, time
print(os.getpid(), flush=True)
devnull = os.open("/dev/null", os.O_RDWR)


def sleeper():
    time.sleep(25)
    os._exit(0)


# a child that leads its own session and keeps forking for about two seconds, so new members
# appear while the sweep runs
def spawner():
    for fd in (0, 1, 2):
        os.dup2(devnull, fd)
    os.setsid()
    end, n = time.time() + 2.0, 0
    while time.time() < end and n < 4:
        if os.fork() == 0:
            sleeper()
        n += 1
        time.sleep(0.25)
    sleeper()


end, made = time.time() + 2.5, 0
# a bounded storm: at most 20 children and 80 grandchildren, each gone by itself after 25 seconds
while time.time() < end and made < 20:
    if os.fork() == 0:
        spawner()
    made += 1
    time.sleep(0.05)
time.sleep(25)
"""

FIXTURE_STACK_SANDBOX = r"""
import ctypes, os, sys, time
lib = ctypes.CDLL("/usr/lib/libSystem.B.dylib", use_errno=True)
lib.sandbox_init.restype = ctypes.c_int
lib.sandbox_init.argtypes = [ctypes.c_char_p, ctypes.c_uint64, ctypes.POINTER(ctypes.c_char_p)]
err = ctypes.c_char_p()
# try to stack a profile that would hide the label
rc = lib.sandbox_init(b"(version 1)(allow default)(deny mach-lookup)", 0, ctypes.byref(err))
print(rc, err.value, flush=True)
time.sleep(20)
"""


def ps_rows() -> list[tuple[int, str, str]]:
    out = subprocess.run(
        ["/bin/ps", "-axww", "-o", "pid=,stat=,command="],
        capture_output=True,
        text=True,
        errors="replace",
    ).stdout
    rows = []
    for ln in out.splitlines():
        parts = ln.strip().split(None, 2)
        if len(parts) == 3 and parts[0].isdigit():
            rows.append((int(parts[0]), parts[1], parts[2]))
    return rows


class Confined:
    """A python fixture under the entry's real candidate profile plus the identity rule and no
    network rule, started in its own session."""

    def __init__(self, tc: unittest.TestCase, identity):
        self.tc, self.rig = tc, Rig(tc)
        self.tag = "v3p-tag-" + uuid.uuid4().hex[:12]
        self.lay = ae.make_layout("candidate")
        tc.addCleanup(self.lay.remove)
        spec = self.rig.spec(self.rig.write_fake({}))
        self.sb = self.lay.op / "fixture.sb"
        self.sb.write_text(ae.build_profile(spec, self.lay, None, None, identity=identity))
        tc.addCleanup(self._reap_fixture)
        self.procs: list[subprocess.Popen] = []

    def start(self, code: str, **fmt) -> subprocess.Popen:
        script = self.lay.ws / "fixture.py"
        script.write_text(code % {"tag": self.tag, "py": str(al.selected_python()), **fmt})
        p = subprocess.Popen(
            [
                isolation.SANDBOX_EXEC,
                "-f",
                str(self.sb),
                str(al.selected_python()),
                "-B",
                str(script),
            ],
            cwd=str(self.lay.ws),
            env={"PATH": "/usr/bin:/bin"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            start_new_session=True,
        )
        self.procs.append(p)
        return p

    def alive(self) -> list[int]:
        """Pids still running anything this control started: its tag in argv, or its fixture path
        (forks keep the parent's argv)."""
        return sorted(
            pid
            for pid, st, cmd in ps_rows()
            if (self.tag in cmd or str(self.lay.ws) in cmd)
            and not st.startswith("Z")
            and pid != os.getpid()
        )

    def _reap_fixture(self) -> None:
        """Test hygiene only: whatever a failed control left running is killed by the tag or the
        unique fixture path in its argv, never by a guess."""
        for pid in self.alive():
            with contextlib.suppress(OSError):
                os.kill(pid, signal.SIGKILL)
        for p in self.procs:
            with contextlib.suppress(OSError, ValueError):
                p.kill()
                p.wait(timeout=5)
                p.stdout.close()


def ppid_of(pid: int) -> int | None:
    r = subprocess.run(["/bin/ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True)
    return int(r.stdout.strip()) if r.returncode == 0 and r.stdout.strip().isdigit() else None


def kill_if_alive(pid: int) -> None:
    """Test hygiene only: never leave a control's own descendant running when an assertion
    failed."""
    with contextlib.suppress(OSError):
        os.kill(pid, signal.SIGKILL)


# ------------------------------ request, constants, parser
class RequestTests(Base):
    def test_request_is_the_plan_text_byte_for_byte_and_hash_pinned(self):
        want = plan_request_text()
        self.assertTrue(
            want.startswith("In `airlockjs`, a floodlight connector entry")
            and want.endswith("Add a test."),
            want,
        )
        got = ae.load_request()
        self.assertEqual(got, want)
        self.assertEqual(hashlib.sha256(got.encode()).hexdigest(), ae.REQUEST_SHA256)
        self.assertEqual(len(ae.REQUEST_SHA256), 64)

    def test_request_forces_no_workflow_choice(self):
        low = ae.load_request().lower()
        for word in (
            "jig",
            "skill",
            "subagent",
            "spec-workflow",
            "tdd",
            "/start",
            "plugin",
            "workflow",
        ):
            self.assertNotIn(word, low)

    def test_load_request_refuses_a_plan_that_changed(self):
        t = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, t, True)
        bad = t / "plan.md"
        bad.write_text(PLAN.read_text().replace("Add a test.", "Add two tests."))
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.load_request(bad)
        self.assertEqual(cm.exception.gate, "request")
        missing = t / "plan2.md"
        missing.write_text("# no request here\n")
        with self.assertRaises(ae.EntryRefusal):
            ae.load_request(missing)


class ConstantTests(Base):
    def test_hard_and_soft_limits_are_the_owner_numbers(self):
        self.assertEqual((ae.MAX_FORWARDED, ae.WALL_CLOCK_S), (100, 1800))
        self.assertEqual(ae.SOFT_TARGETS, {"candidate": 150, "judge": 20, "combined": 320})

    def test_pins_match_the_recovered_identities_and_the_backend(self):
        self.assertEqual(ae.INPUT_DIGEST_FULL, INPUT_FULL)
        self.assertEqual(ae.INPUT_DIGEST_SOURCE, INPUT_SOURCE)
        self.assertEqual(ae.TARGET_PIN, {"repo": "ramboz/airlockjs", "commit": PIN_COMMIT})
        self.assertEqual(ae.FROZEN_PLUGIN_DIGESTS, FROZEN_DIGEST)
        self.assertEqual(
            ae.FROZEN_PLUGIN_DIGESTS, {"A": d.A_PROFILE_DIGEST, "B": d.B_EXPECTED_DIGEST}
        )
        self.assertEqual(ae.CLI_PIN, {"sha256": REAL_CLI_SHA, "version": "1.0.115-7"})
        self.assertEqual(ae.CLI_PIN, d.PIN_CLI)

    def test_historical_h02_approval_and_defaults_are_not_reused(self):
        self.assertNotEqual(ae.APPROVAL_REF, d.APPROVAL_REF)
        self.assertNotEqual(ae.WALL_CLOCK_S, d.APPROVED["timeout_s"])
        self.assertNotEqual(ae.SOFT_TARGETS["candidate"], int(d.APPROVED["max_ai_credits"]))
        self.assertNotEqual(ae.MAX_FORWARDED, d.MODEL_REQUEST_LIMITS["trial"]["flag_over"])
        self.assertIn("owner-approved-soft-stop-execution-december-7-2026", ae.APPROVAL_REF)

    def test_default_paths_are_the_recovered_locations(self):
        self.assertEqual(ae.DEFAULT_PATHS["common_input"], COMMON_INPUT)
        self.assertEqual(
            Path(ae.DEFAULT_PATHS["frozen_a"]), Path(f"{EFFECTIVE_WADDLE}/jig-plugin-d80803ea045b")
        )
        self.assertEqual(
            Path(ae.DEFAULT_PATHS["frozen_b"]), Path(f"{EFFECTIVE_WADDLE}/jig-plugin-d0a21391e934")
        )
        self.assertEqual(Path(ae.DEFAULT_PATHS["cli"]), REAL_CLI)

    def test_parser_has_no_limit_digest_or_model_override(self):
        parser = ae.build_parser()
        subs = {}
        for act in parser._subparsers._group_actions:
            subs.update(act.choices)
        self.assertEqual(
            set(subs), {"prepare", "probe", "probe-judge", "native-checks", "candidate", "judge"}
        )
        banned = (
            "forward",
            "wall",
            "timeout",
            "soft",
            "credit",
            "cap",
            "limit",
            "digest",
            "model",
            "continue",
            "target",
            "mode",
            "real",
        )
        for name, sub in subs.items():
            for a in sub._actions:
                for opt in a.option_strings:
                    self.assertFalse(any(b in opt for b in banned), f"{name} {opt}")
        self.assertIn(
            "--i-have-owner-approval",
            {o for a in subs["candidate"]._actions for o in a.option_strings},
        )

    def test_limits_block_states_hard_and_soft_limits(self):
        spec = ae.RoleSpec(
            role="candidate",
            arm="A",
            out=Path("/tmp/x"),
            cli=Path("/tmp/c"),
            cli_pin={},
            model="m",
            prompt="p",
            mode="real",
        )
        lim = ae.limits_block(spec, effective_target=150)
        self.assertEqual(lim["hard"], {"max_forwarded_requests": 100, "wall_clock_s": 1800})
        self.assertEqual(lim["soft"]["role_target_native_credits"], 150)
        self.assertEqual(lim["soft"]["combined_target_native_credits"], 320)
        self.assertIn("cannot bound", lim["note"])
        self.assertIn("already-incurred", lim["note"])


# ------------------------------ launch and profile shape
class LaunchShapeTests(Base):
    def setUp(self):
        super().setUp()
        self.rig = Rig(self)
        self.fake = self.rig.write_fake({})

    def layout(self, role="candidate"):
        lay = ae.make_layout(role)
        self.addCleanup(lay.remove)
        return lay

    def test_candidate_argv_is_the_closed_adopter_shape(self):
        lay = self.layout()
        spec = self.rig.spec(self.fake)
        dummy = px.new_dummy_pat()
        argv = ae.build_launch(spec, lay, 54321, dummy, 150)["argv"]
        self.assertEqual(argv[0], str(self.fake.resolve()))
        self.assertEqual(argv[1:3], ["-p", ae.load_request()])
        for flag, val in (
            ("--mode", "autopilot"),
            ("--model", "claude-sonnet-5.5"),
            ("--max-ai-credits", "150"),
            ("--max-autopilot-continues", "3"),
            ("--output-format", "json"),
            ("--plugin-dir", str(self.rig.snapshot)),
            ("--secret-env-vars", "COPILOT_GITHUB_TOKEN"),
            ("-C", str(lay.repo)),
            ("--log-dir", str(lay.logs)),
            ("--usage-output-file", str(lay.out / "usage.json")),
        ):
            self.assertEqual(argv[argv.index(flag) + 1], val, flag)
        for flag in (
            "--no-auto-update",
            "--no-ask-user",
            "--disable-builtin-mcps",
            "--disable-client-telemetry",
        ):
            self.assertIn(flag, argv)
        self.assertNotIn("--add-dir", argv)
        self.assertFalse(
            [a for a in argv if a.startswith(("--yolo", "--allow-all", "--allow-url"))]
        )
        self.assertEqual(
            [a for a in argv if a.startswith("--allow-tool=")],
            [f"--allow-tool={t}" for t in (*d.ALLOW_TOOLS, "shell(python3:*)")],
        )
        self.assertEqual(
            [a for a in argv if a.startswith("--deny-tool=")],
            [f"--deny-tool={t}" for t in d.DENY_TOOLS],
        )
        self.assertEqual(
            [a for a in argv if a.startswith("--deny-url=")],
            [f"--deny-url={u}" for u in d.DENY_URLS],
        )

    def test_both_arms_launch_with_identical_prompt_and_flags_except_the_plugin(self):
        a, b = Rig(self, arm="A"), Rig(self, arm="B")
        lay = self.layout()
        dummy = px.new_dummy_pat()
        argv_a = ae.build_launch(a.spec(self.fake), lay, 1111, dummy, 150)["argv"]
        argv_b = ae.build_launch(b.spec(self.fake), lay, 1111, dummy, 150)["argv"]
        norm = lambda argv, snap: [("<snap>" if x == str(snap) else x) for x in argv]  # noqa: E731
        self.assertEqual(norm(argv_a, a.snapshot), norm(argv_b, b.snapshot))
        self.assertEqual(argv_a[argv_a.index("-p") + 1], argv_b[argv_b.index("-p") + 1])

    def test_candidate_env_is_the_entire_closed_environment(self):
        lay = self.layout()
        dummy = px.new_dummy_pat()
        env = ae.build_launch(self.rig.spec(self.fake), lay, 54321, dummy, 150)["env"]
        self.assertEqual(set(env), CANDIDATE_ENV_KEYS)
        self.assertEqual(env["COPILOT_GITHUB_TOKEN"], dummy)
        self.assertRegex(dummy, r"^gho_[0-9a-f]{36}$")
        self.assertEqual(env["HTTPS_PROXY"], "http://127.0.0.1:54321")
        self.assertEqual(env["NO_PROXY"], "")
        self.assertNotIn("HELPER_PORT", env)
        self.assertEqual(env["GIT_CONFIG_GLOBAL"], "/dev/null")
        self.assertEqual(env["GIT_CONFIG_NOSYSTEM"], "1")
        self.assertIn(al.python_bin_dir(), env["PATH"].split(":"))
        self.assertIn(al.native_tool_path(), env["PATH"].split(":"))
        self.assertTrue(
            env["HOME"].startswith(str(lay.base)) and env["COPILOT_HOME"] == str(lay.chome)
        )

    def test_candidate_profile_grants_one_proxy_port_and_the_named_runtime_roles(self):
        lay = self.layout()
        spec = self.rig.spec(self.fake)
        plan = al.plan_overlay(copilot_home=lay.chome, repo=lay.repo, snapshot=self.rig.snapshot)
        prof = ae.build_profile(spec, lay, 54321, plan)
        self.assertEqual(
            net_rules(prof), ['(allow network-outbound (remote ip "localhost:54321"))']
        )
        self.assertNotIn("network-bind", prof)
        self.assertNotIn("network-inbound", prof)
        for role in (
            os.path.realpath(self.fake),
            str(al.selected_python()),
            str(al.selected_git()),
            "/usr/bin/mkfifo",
        ):
            self.assertIn(f'(allow file-read* process-exec* (literal "{role}"))', prof)
        self.assertIn(
            "(allow file-read* (subpath " + json.dumps(os.path.realpath(self.rig.snapshot)) + "))",
            prof,
        )
        self.assertNotIn(
            "(allow file-read* file-write* (subpath "
            + json.dumps(os.path.realpath(self.rig.snapshot))
            + "))",
            prof,
        )
        for tls_rule in d.TLS_PERMITS:
            self.assertIn(tls_rule, prof)
        for rule in al.overlay_rules(plan, repo=lay.repo, copilot_home=lay.chome):
            self.assertIn(rule, prof)
        self.assertNotIn("curl", prof)
        self.assertNotIn(str(common.HELPER_PORT), prof)
        self.assertNotIn(str(Path.home() / ".copilot"), prof)

    def test_every_option_the_entry_launches_with_is_one_the_real_help_probe_checks(self):
        """The probe checks ae.HELP_FLAGS against the real CLI help. A launch option outside that
        set would reach the one real launch per role unchecked, and a rejected option would burn
        the single claim."""
        used = set()
        for role, target in (("candidate", 150), ("judge", 20)):
            lay = self.layout(role)
            spec = self.rig.spec(self.fake, role=role, reasoning_effort="high")
            argv = ae.build_launch(spec, lay, 54321, px.new_dummy_pat(), target)["argv"]
            used |= {a.split("=", 1)[0] for a in argv[1:] if re.match(r"^--?[A-Za-z]", a)}
        self.assertEqual(sorted(used - set(ae.HELP_FLAGS)), [])
        self.assertTrue(
            {"-p", "-C", "--reasoning-effort", "--add-dir", "--plugin-dir", "--max-ai-credits"}
            <= used,
            sorted(used),
        )

    def test_probe_profile_has_no_network_rule_at_all(self):
        lay = self.layout()
        spec = self.rig.spec(self.fake)
        plan = al.plan_overlay(copilot_home=lay.chome, repo=lay.repo, snapshot=self.rig.snapshot)
        self.assertEqual(net_rules(ae.build_profile(spec, lay, None, plan)), [])

    def test_judge_launch_and_profile_are_read_only_over_the_bundle(self):
        lay = self.layout("judge")
        spec = self.rig.spec(self.fake, role="judge")
        dummy = px.new_dummy_pat()
        launch = ae.build_launch(spec, lay, 54321, dummy, 20)
        argv = launch["argv"]
        self.assertNotIn("--plugin-dir", argv)
        self.assertEqual(argv[argv.index("--add-dir") + 1], str(self.rig.tmp / "bundle"))
        self.assertEqual(argv[argv.index("--max-ai-credits") + 1], "20")
        self.assertEqual([a for a in argv if a.startswith("--allow-tool=")], ["--allow-tool=read"])
        denied = {a.split("=", 1)[1] for a in argv if a.startswith("--deny-tool=")}
        self.assertTrue({"write", "shell", "memory"} <= denied)
        self.assertEqual(
            set(launch["env"]) - {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_EXEC_PATH"},
            CANDIDATE_ENV_KEYS - {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_EXEC_PATH"},
        )
        prof = ae.build_profile(spec, lay, 54321, None)
        self.assertIn(
            "(allow file-read* (subpath "
            + json.dumps(os.path.realpath(self.rig.tmp / "bundle"))
            + "))",
            prof,
        )
        self.assertNotIn(
            "(allow file-read* file-write* (subpath "
            + json.dumps(os.path.realpath(self.rig.tmp / "bundle"))
            + "))",
            prof,
        )
        self.assertEqual(
            net_rules(prof), ['(allow network-outbound (remote ip "localhost:54321"))']
        )
        self.assertNotIn(str(al.selected_git()), prof)
        self.assertNotIn(str(al.selected_python()), prof)
        self.assertNotIn("mkfifo", prof)


# ------------------------------ real inputs (fail, never skip)
class RealInputTests(Base):
    def test_every_recovered_input_exists(self):
        for p in (COMMON_INPUT, FROZEN["A"], FROZEN["B"], REAL_CLI):
            self.assertTrue(Path(p).exists(), f"missing recovered input: {p}")

    def test_common_input_identity_full_and_source_only(self):
        self.assertEqual(
            common.digest_of_digest(common.tree_digest(COMMON_INPUT, skip_dirs=())), INPUT_FULL
        )
        self.assertEqual(
            common.digest_of_digest(common.tree_digest(COMMON_INPUT, skip_dirs=(".git", "skills"))),
            INPUT_SOURCE,
        )
        self.assertFalse((COMMON_INPUT / "node_modules").exists())

    def test_frozen_profile_snapshots_hash_to_their_frozen_digests(self):
        for arm in "AB":
            self.assertEqual(d._tree_hash(FROZEN[arm]), FROZEN_DIGEST[arm], arm)

    def test_native_cli_binary_hash(self):
        self.assertEqual(common.sha256_file(REAL_CLI), REAL_CLI_SHA)

    def test_actual_profile_runs_helper_locator_git_and_mkfifo_on_the_real_inputs(self):
        """The real common input and each real frozen snapshot under the entry's own candidate
        profile. No CLI, no network."""
        records = {}
        for arm in "AB":
            with self.subTest(arm=arm):
                lay = ae.make_layout("candidate")
                self.addCleanup(lay.remove)
                shutil.copytree(COMMON_INPUT, lay.repo, symlinks=True, dirs_exist_ok=True)
                snap = FROZEN[arm]
                before = d._tree_hash(snap)
                plan = al.plan_overlay(copilot_home=lay.chome, repo=lay.repo, snapshot=snap)
                al.apply_overlay(plan)
                spec = ae.RoleSpec(
                    role="candidate",
                    arm=arm,
                    out=lay.base / "out",
                    cli=REAL_CLI,
                    cli_pin=d.PIN_CLI,
                    model="claude-sonnet-5.5",
                    prompt="x",
                    input_dir=COMMON_INPUT,
                    expected_input_digest=INPUT_FULL,
                    snapshot=snap,
                    expected_snapshot_digest=FROZEN_DIGEST[arm],
                )
                launch = ae.build_launch(spec, lay, 54321, px.new_dummy_pat(), 150)
                prof = lay.op / "actual.sb"
                prof.write_text(ae.build_profile(spec, lay, 54321, plan))
                py = str(al.selected_python())
                calls = []

                def run(argv, *, prof=prof, launch=launch, lay=lay, calls=calls):
                    # The four loop variables are bound as defaults so each call reads this
                    # iteration's values (ruff B023). run() is only called inside its iteration.
                    r = subprocess.run(
                        [isolation.SANDBOX_EXEC, "-f", str(prof), *argv],
                        env=launch["env"],
                        cwd=str(lay.repo),
                        capture_output=True,
                        text=True,
                        timeout=60,
                        stdin=subprocess.DEVNULL,
                    )
                    calls.append(
                        {
                            "argv": [
                                a.replace(str(lay.repo), "<repo>").replace(
                                    str(lay.chome), "<copilot-home>"
                                )
                                for a in argv
                            ],
                            "exit": r.returncode,
                            "stdout": r.stdout.strip()[:160],
                            "stderr": r.stderr.strip()[:160],
                        }
                    )
                    return r

                r = run([py, "skills/spec-workflow/workflow.py", "--help"])
                self.assertEqual(r.returncode, 0, r.stderr[-300:])
                r = run(
                    [
                        py,
                        str(
                            lay.chome
                            / "installed-plugins"
                            / "_direct"
                            / "jig"
                            / ".github"
                            / "scripts"
                            / "jig_root.py"
                        ),
                    ]
                )
                self.assertEqual(r.returncode, 0, r.stderr[-300:])
                r = run(["git", "rev-parse", "HEAD"])
                self.assertEqual((r.returncode, r.stdout.strip()), (0, PIN_COMMIT))
                r = run(["git", "status", "--porcelain"])
                self.assertEqual((r.returncode, r.stdout.strip()), (0, "?? skills"))
                r = run(["/usr/bin/mkfifo", str(lay.repo / "q.fifo")])
                self.assertEqual(r.returncode, 0, r.stderr[-300:])
                (lay.repo / "q.fifo").unlink()
                r = run(["/usr/bin/curl", "-sS", "-m", "3", "http://127.0.0.1:9/"])
                self.assertNotEqual(r.returncode, 0)  # curl is not an exec-allowed role
                after = d._tree_hash(snap)
                self.assertEqual(after, before, "frozen snapshot bytes changed")
                for e in plan:
                    self.assertTrue(e["path"].is_symlink())
                records[arm] = {
                    "snapshot": {"path": str(snap), "digest_before": before, "digest_after": after},
                    "profile": {
                        "sha256": common.sha256_bytes(prof.read_bytes()),
                        "network_rules": net_rules(prof.read_text()),
                    },
                    "overlay_links_are_symlinks": [
                        str(e["path"])
                        .replace(str(lay.repo), "<repo>")
                        .replace(str(lay.chome), "<copilot-home>")
                        for e in plan
                    ],
                    "commands": calls,
                }
        dest = os.environ.get("V3POC_ENTRY_RECEIPTS")
        if dest and len(records) == 2:
            Path(dest).mkdir(parents=True, exist_ok=True)
            (Path(dest) / f"{self.id().split('.', 1)[-1]}.json").write_text(
                json.dumps(
                    {
                        "kind": "actual candidate profile on the real common input and the real "
                        "frozen snapshots; no CLI, no network, no credential",
                        "common_input": {
                            "path": str(COMMON_INPUT),
                            "digest_incl_git": INPUT_FULL,
                            "digest_source_only": INPUT_SOURCE,
                        },
                        "native_cli": {
                            "path": str(REAL_CLI),
                            "sha256": REAL_CLI_SHA,
                            "executed": False,
                        },
                        "python": str(al.selected_python()),
                        "git": str(al.selected_git()),
                        "arms": records,
                    },
                    indent=2,
                ).replace(str(Path.home()), "~")
                + "\n"
            )


# ------------------------------ units
class MeteredUpstreamTests(Base):
    def setUp(self):
        super().setUp()
        self.inner = InertUpstream()
        self.capped = []
        self.m = ae.MeteredUpstream(self.inner, 3, on_cap=lambda: self.capped.append(1))

    def test_forwards_up_to_the_cap_then_refuses_and_signals_once_per_refusal(self):
        for _i in range(3):
            self.assertEqual(self.m("api.github.com", "GET", "/x", {}, b"")[0], 200)
        status, _h, body = self.m("api.github.com", "GET", "/x", {}, b"")
        self.assertEqual(status, 403)
        self.assertIn(b"cap", body)
        self.assertEqual(
            (
                self.m.forwarded,
                self.m.refused_over_cap,
                len(self.inner.calls),
                len(self.capped),
                self.m.cap_reached,
            ),
            (3, 1, 3, 1, True),
        )

    def test_closed_gate_refuses_model_posts_but_not_other_requests(self):
        self.m.close_gate()
        status, _h, _b = self.m(
            "api.individual.githubcopilot.com", "POST", "/v1/messages?x=1", {}, b'{"model": "m"}'
        )
        self.assertEqual(status, 403)
        self.assertEqual((self.m.gated, self.m.forwarded, len(self.inner.calls)), (1, 0, 0))
        self.assertEqual(self.m("api.github.com", "GET", "/models", {}, b"")[0], 200)
        self.assertEqual(self.m.forwarded, 1)

    def test_concurrent_callers_never_exceed_the_cap(self):
        m = ae.MeteredUpstream(self.inner, 50)
        ts = [
            threading.Thread(target=lambda: [m("h", "GET", "/p", {}, b"") for _ in range(20)])
            for _ in range(8)
        ]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual((m.forwarded, m.refused_over_cap, len(self.inner.calls)), (50, 110, 50))


class CreditObserverTests(Base):
    def test_stdout_events_are_read_in_nano_credits_with_source_and_time(self):
        hit = []
        o = ae.CreditObserver(100, on_target=hit.append)
        o.feed_line(
            json.dumps(
                {"type": "usage.update", "data": {"nested": {"totalNanoAiu": 12_500_000_000}}}
            )
        )
        o.feed_line("not json")
        o.feed_line(json.dumps({"data": {"totalNanoAiu": "oops"}}))
        o.feed_line(json.dumps({"data": {"totalNanoAiu": -5}}))
        self.assertEqual(o.max_credits, 12.5)
        self.assertEqual(hit, [])
        self.assertEqual(o.observations[0]["source"], "stdout")
        self.assertTrue(o.observations[0]["live"])
        self.assertRegex(o.observations[0]["observed_at"], r"^\d{4}-\d\d-\d\dT")
        o.feed_line(json.dumps({"data": {"totalNanoAiu": 100_000_000_000}}))
        self.assertEqual(hit, [100.0])
        o.feed_line(json.dumps({"data": {"totalNanoAiu": 130_000_000_000}}))
        self.assertEqual(hit, [100.0], "the target callback fires once")
        self.assertEqual(o.max_credits, 130.0)
        self.assertIsNotNone(o.target_observed_at_s)

    def test_a_lower_later_value_never_reduces_the_maximum(self):
        o = ae.CreditObserver(100)
        o.feed_line(json.dumps({"totalNanoAiu": 50_000_000_000}))
        o.feed_line(json.dumps({"totalNanoAiu": 20_000_000_000}))
        self.assertEqual(o.max_credits, 50.0)
        self.assertEqual(len(o.observations), 1)

    def test_usage_file_and_log_polls(self):
        t = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, t, True)
        (t / "logs").mkdir()
        o = ae.CreditObserver(1000)
        o.observe_usage_file(t / "missing.json")
        self.assertIsNone(o.max_credits)
        (t / "usage.json").write_text(
            json.dumps({"totalNanoAiu": 7_000_000_000, "modelMetrics": {}})
        )
        o.observe_usage_file(t / "usage.json")
        self.assertEqual((o.max_credits, o.observations[-1]["source"]), (7.0, "usage_file"))
        (t / "logs" / "process-1.log").write_text(
            "noise\n2026-01-01 [info] usage totalNanoAiu: 9500000000 more\n"
        )
        o.scan_logs(t / "logs")
        self.assertEqual((o.max_credits, o.observations[-1]["source"]), (9.5, "log:process-1.log"))
        o.scan_logs(t / "logs")  # re-scan does not double count
        self.assertEqual(len(o.observations), 2)
        (t / "usage.json").write_text("{partial")
        o.observe_usage_file(t / "usage.json")  # torn write: ignored
        self.assertEqual(o.max_credits, 9.5)
        o.observe_usage_file(t / "usage.json", live=False)
        self.assertFalse([x for x in o.observations if not x["live"]])

    def test_session_event_files_are_scanned_with_their_own_label(self):
        t = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, t, True)
        (t / "logs").mkdir()
        (t / "session-state" / "abc").mkdir(parents=True)
        (t / "session-state" / "abc" / "events.jsonl").write_text(
            json.dumps({"type": "assistant.usage", "data": {"totalNanoAiu": 4_000_000_000}}) + "\n"
        )
        o = ae.CreditObserver(100)
        o.scan_logs(t / "logs", session_dir=t / "session-state")
        self.assertEqual(
            (o.max_credits, o.observations[0]["source"]), (4.0, "session:abc/events.jsonl")
        )

    def test_final_read_is_labelled_not_live(self):
        t = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, t, True)
        (t / "usage.json").write_text(json.dumps({"totalNanoAiu": 3_000_000_000}))
        o = ae.CreditObserver(100)
        o.observe_usage_file(t / "usage.json", live=False)
        self.assertEqual(
            (o.observations[0]["source"], o.observations[0]["live"]), ("usage_file_final", False)
        )


class DispatchObserverTests(Base):
    def test_top_level_tools_skills_tasks_and_jig_literals(self):
        o = ae.DispatchObserver()

        def ev(tool, args, parent=None):
            return json.dumps(
                {
                    "type": "tool.execution_start",
                    "data": {
                        "toolName": tool,
                        "arguments": args,
                        **({"parentToolCallId": parent} if parent else {}),
                    },
                }
            )

        o.feed_line(ev("skill", {"skill": "start"}))
        o.feed_line(ev("bash", {"command": "python3 skills/spec-workflow/workflow.py --help"}))
        o.feed_line(ev("task", {"agent_type": "jig:architect", "prompt": "x"}))
        o.feed_line(ev("view", {"path": "/x"}, parent="call-1"))
        o.feed_line("junk")
        r = o.report()
        self.assertEqual(r["status"], "observed")
        self.assertEqual(r["top_level_tools"], {"skill": 1, "bash": 1, "task": 1})
        self.assertEqual(r["nested_tool_events"], 1)
        self.assertEqual(r["skill_calls"], [{"skill": "start"}])
        self.assertEqual(r["task_calls"][0]["agent_type"], "jig:architect")
        self.assertEqual(r["jig_literals_in_arguments"]["spec-workflow"], 1)
        self.assertEqual(r["jig_literals_in_arguments"]["workflow.py"], 1)
        self.assertEqual(r["jig_literals_in_arguments"]["jig:"], 1)

    def test_no_event_is_unknown_never_zero(self):
        r = ae.DispatchObserver().report()
        self.assertTrue(r["status"].startswith("UNKNOWN"))
        self.assertIsNone(r["top_level_tools"])
        self.assertIsNone(r["skill_calls"])


class SweepAndSpendTests(Base):
    def test_the_process_table_and_the_sweep_report_an_unreadable_ps_instead_of_an_empty_answer(
        self,
    ):
        table = ae._process_table()
        self.assertIn(os.getpid(), table)
        base = Path("/tmp/v3p-adopter-candidate-notarealrun")
        self.assertEqual(ae.sweep_marker(base, kill=False), [])
        tracker = ae.ProcessTracker(
            1999999
        )  # a pid that is not running: nothing is tracked, so nothing can be killed
        self.assertEqual((tracker.kill_survivors(), tracker.alive()), (0, []))
        for bad in (
            "/nonexistent/ps",
            "/usr/bin/false",
            "/usr/bin/true",
        ):  # missing, failing, and silently empty
            with mock.patch.object(ae, "_PS", bad):
                self.assertIsNone(ae._process_table(), bad)
                self.assertIsNone(ae.sweep_marker(base, kill=False), bad)
                self.assertIsNone(tracker.kill_survivors(), bad)
                self.assertIsNone(tracker.alive(), bad)
        self.assertEqual(tracker.unreadable, 3)
        tracker.sample()
        self.assertEqual(tracker.unreadable, 3, "a readable sample is not counted as a failure")

    def test_settle_cleanup_needs_quiet_passes_in_a_row_and_an_unreadable_table_is_never_quiet(
        self,
    ):
        class Tracker:
            def __init__(self, kills):
                self.kills = list(kills)

            def kill_survivors(self):
                return self.kills.pop(0) if self.kills else 0

        def run(sweeps, kills=(), group_gone=True, max_s=5, pause_s=0):
            with (
                mock.patch.object(ae, "sweep_marker", side_effect=list(sweeps) + [[]] * 50),
                mock.patch.object(ae, "_killpg") as kp,
                mock.patch.object(ae.d, "group_gone", return_value=group_gone),
            ):
                res = ae.settle_cleanup(
                    4242, Tracker(kills), Path("/tmp/x"), passes=2, pause_s=pause_s, max_s=max_s
                )
            kp.assert_called_once_with(
                4242, signal.SIGKILL
            )  # the leader's group is killed once, up front
            return res

        quiet = run([])
        self.assertEqual(
            (quiet["passes"], quiet["quiet_passes"], quiet["swept"], quiet["blind"]),
            (2, 2, 0, False),
        )
        late = run(
            [[], [901], [], []]
        )  # something shows up at the second look: the streak starts over
        self.assertEqual((late["passes"], late["swept"]), (4, 1))
        by_tracker = run([], kills=[0, 2])
        self.assertEqual(by_tracker["passes"], 4)
        blind = run([None, None, None, None])
        self.assertIs(blind["blind"], True)
        self.assertEqual((blind["passes"], blind["quiet_passes"]), (3, 0))
        mixed = run([None, [], []])  # an unreadable pass in the middle is not a quiet one
        self.assertEqual((mixed["passes"], mixed["blind"]), (3, False))
        stuck = run(
            [], group_gone=False, max_s=0.3, pause_s=0.05
        )  # a group that never empties is never quiet; the time cap ends the loop
        self.assertIs(stuck["group_gone"], False)
        self.assertEqual(stuck["quiet_passes"], 0)

    def test_marker_regex_matches_the_run_base_only(self):
        base = Path("/private/tmp/v3p-adopter-candidate-ab12cd34")
        rx = ae.marker_regex(base)
        for s in (
            "/private/tmp/v3p-adopter-candidate-ab12cd34",
            "/tmp/v3p-adopter-candidate-ab12cd34/home/x",
            "HOME=/private/tmp/v3p-adopter-candidate-ab12cd34/home",
            "node -e x /tmp/v3p-adopter-candidate-ab12cd34",
        ):
            self.assertTrue(rx.search(s), s)
        for s in (
            "/tmp/v3p-adopter-candidate-ab12cd345/x",
            "/tmp/v3p-adopter-candidate-ab12cd34-op/x",
            "/tmp/v3p-adopter-candidate-ab12cd3",
            "/tmp/v3p-adopter-judge-ab12cd34",
            "/private/tmp/v3p-adopter-candidate-ab12cd34.bak",
        ):
            self.assertFalse(rx.search(s), s)

    def test_effective_target_keeps_the_combined_soft_target_and_reserves_the_judge(self):
        self.assertEqual(ae.effective_target("candidate", 0), 150)
        self.assertEqual(ae.effective_target("candidate", 78.19), 150)
        self.assertAlmostEqual(ae.effective_target("candidate", 160), 140)
        self.assertEqual(ae.effective_target("candidate", 200), 100)
        self.assertLessEqual(ae.effective_target("candidate", 300), 0)
        self.assertEqual(ae.effective_target("judge", 280), 20)
        self.assertEqual(ae.effective_target("judge", 310), 10)
        self.assertEqual(ae.effective_target("judge", 320), 0)

    def test_prior_spend_counts_only_real_receipts_and_flags_unknowns(self):
        t = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, t, True)

        def put(name, mode, credits):
            (t / name).write_text(
                json.dumps({"mode": mode, "native_credits": {"final": {"credits": credits}}})
            )

        put("candidate-A.receipt.json", "real", 101.5)
        put("candidate-B.receipt.json", "real", None)
        put("offline-control-candidate-A-x.receipt.json", "offline-control", 999)
        known, unknown = ae.prior_spend(t)
        self.assertEqual((known, unknown), (101.5, ["candidate-B"]))
        self.assertEqual(ae.prior_spend(t / "none"), (0.0, []))

    def test_a_role_that_never_started_spent_nothing_and_a_claim_without_a_receipt_is_unknown_spend(
        self,
    ):
        t = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, t, True)
        (t / "claims").mkdir()
        for name in ("candidate-A", "judge-judge", "candidate-B", "offline-control-candidate-A"):
            (t / "claims" / f"{name}.claim").write_text("{}")
        (t / "candidate-A.receipt.json").write_text(
            json.dumps(
                {
                    "mode": "real",
                    "outcome": {"not_started": True},
                    "native_credits": {"final": {"credits": None}},
                }
            )
        )
        (t / "judge.receipt.json").write_text(
            json.dumps(
                {
                    "mode": "real",
                    "outcome": {"not_started": False},
                    "native_credits": {"final": {"credits": 3.5}},
                }
            )
        )
        known, unknown = ae.prior_spend(t)
        self.assertEqual((known, unknown), (3.5, ["candidate-B (claimed, no receipt)"]))
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae._gate_spend(t, "judge", None)
        self.assertEqual(cm.exception.gate, "spend")
        self.assertIn("claimed, no receipt", str(cm.exception.detail))
        self.assertEqual(
            ae._gate_spend(t, "judge", 120.0),
            120.0,
            "the operator states what the unrecorded run spent",
        )


# ------------------------------ run_role gates (real sandbox, fake CLI)
class GateTests(Base):
    def setUp(self):
        super().setUp()
        self.rig = Rig(self)

    def refuse(self, gate, scenario=None, **kw):
        spec = self.rig.spec(self.rig.write_fake({"steps": [], **(scenario or {})}), **kw)
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.run_role(spec, credentials=self.rig.credentials)
        self.assertEqual(cm.exception.gate, gate, str(cm.exception))
        self.assertEqual(
            self.rig.events, [], "credentials must not be consulted on a pre-credential refusal"
        )
        self.assertEqual(self.rig.claims(), [], "a pre-claim refusal must not leave a claim")
        return cm.exception

    def test_cli_hash_drift_is_refused(self):
        fake = self.rig.write_fake({})
        spec = self.rig.spec(fake, cli_pin={"sha256": "0" * 64, "version": "fake"})
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.run_role(spec, credentials=self.rig.credentials)
        self.assertEqual(
            (cm.exception.gate, self.rig.events, self.rig.claims()), ("cli-identity", [], [])
        )

    def test_frozen_snapshot_digest_drift_is_refused(self):
        self.refuse("snapshot-identity", expected_snapshot_digest="0" * 64)

    def test_input_digest_drift_is_refused(self):
        self.refuse("input-identity", expected_input_digest="0" * 64)

    def test_overlay_collision_is_refused_before_any_claim(self):
        rig = Rig(self, with_skills_dir=True)
        spec = rig.spec(rig.write_fake({}))
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.run_role(spec, credentials=rig.credentials)
        self.assertEqual((cm.exception.gate, rig.events, rig.claims()), ("overlay", [], []))

    def test_prelaunch_pin_failure_is_refused_before_claim_and_credentials(self):
        e = self.refuse("profile-pin", {"rogue_skill": "rogue-personal-skill"})
        self.assertIn("rogue-personal-skill", str(e))

    def test_a_dependency_root_that_leaves_the_working_copy_is_refused_before_credentials_and_claim(
        self,
    ):
        canary = Canary(self)
        os.symlink(canary.root, self.rig.input / "node_modules")
        # A link at node_modules is recorded in the input digest (only a real directory is
        # skipped), so pin the digest the input now has: the identity gates pass and the profile
        # edge is what refuses.
        pinned = common.digest_of_digest(
            common.tree_digest(self.rig.input, skip_dirs=("node_modules",))
        )
        with TouchAudit(canary.root) as audit:
            e = self.refuse("dependency-root", expected_input_digest=pinned)
        self.assertIn("not inside", e.detail)
        self.assertEqual(
            [h for h in audit.hits if not copystat_on_the_copied_link(h, "/ws/repo/node_modules")],
            [],
            "nothing under the canary was read, listed or changed",
        )
        canary.assert_untouched(self)

    def test_real_mode_refuses_every_changed_constant(self):
        fake = self.rig.write_fake({})
        pinned = dict(
            mode="real",
            max_forwarded=100,
            wall_clock_s=1800,
            soft_target=150,
            combined_target=320,
            soft_grace_s=30,
            term_grace_s=5,
            cli_pin=d.PIN_CLI,
            expected_input_digest=INPUT_FULL,
            expected_snapshot_digest=FROZEN_DIGEST["A"],
            prompt=ae.load_request(),
        )
        # Control: every constant is the pinned one, so the constants gate lets it through.
        # The next gate refuses it because the fake is not the pinned native binary. Without
        # this control the cases below could pass for a different reason.
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.run_role(self.rig.spec(fake, **pinned), credentials=self.rig.credentials)
        self.assertEqual(cm.exception.gate, "cli-identity")
        for kw in (
            {"max_forwarded": 101},
            {"max_forwarded": 99},
            {"wall_clock_s": 3600},
            {"wall_clock_s": 1799},
            {"soft_target": 1500},
            {"combined_target": 400},
            {"soft_grace_s": 600},
            {"term_grace_s": 60},
            {"cli_pin": {"sha256": common.sha256_file(fake), "version": "fake"}},
            {"expected_input_digest": self.rig.input_digest},
            {"expected_snapshot_digest": self.rig.snapshot_digest},
            {"prompt": "not the request"},
        ):
            with self.subTest(**{k: str(v)[:30] for k, v in kw.items()}):
                with self.assertRaises(ae.EntryRefusal) as cm:
                    ae.run_role(
                        self.rig.spec(fake, **{**pinned, **kw}), credentials=self.rig.credentials
                    )
                self.assertEqual(cm.exception.gate, "real-mode-constants")
        self.assertEqual((self.rig.events, self.rig.claims()), ([], []))

    def test_credentials_are_consulted_exactly_once_after_pin_and_claim(self):
        rec = self.rig.run()
        self.assertEqual(len(self.rig.events), 1)
        self.assertEqual(
            self.rig.events[0][1],
            ["offline-control-candidate-A.claim"],
            "the claim exists when credentials are consulted",
        )
        seq = rec["sequence"]
        order = [
            "identity",
            "input",
            "overlay",
            "profile-pin",
            "claim",
            "credentials",
            "proxy",
            "spawn",
            "cleanup",
            "receipt",
        ]
        self.assertEqual([s for s in seq if s in order], order)
        self.assertEqual(rec["outcome"]["not_started"], False)

    def test_a_second_launch_for_the_same_role_is_refused_without_credentials(self):
        self.rig.run()
        self.rig.events.clear()
        spec = self.rig.spec(self.rig.write_fake({}))
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.run_role(spec, credentials=self.rig.credentials)
        self.assertEqual(cm.exception.gate, "claim")
        self.assertIn("no retry", str(cm.exception))
        self.assertEqual(self.rig.events, [])

    def test_a_credential_failure_after_the_claim_starts_nothing_and_keeps_the_claim(self):
        self.rig.credential_error = RuntimeError("no credential available")
        rec = self.rig.run()
        self.assertEqual(rec["outcome"]["not_started"], True)
        self.assertIn("credentials", rec["outcome"]["reason"])
        self.assertNotIn("spawn", rec["sequence"])
        self.assertEqual(self.rig.claims(), ["offline-control-candidate-A.claim"])
        self.assertIsNone(rec["hosted_preparation_and_review_credits"])
        self.assertIsNone(rec["native_credits"]["final"]["credits"])

    def test_the_deadline_is_anchored_at_the_claim(self):
        self.rig.credential_delay = 0.8
        rec = self.rig.run(wall_clock_s=0.4)
        self.assertEqual(rec["outcome"]["not_started"], True)
        self.assertIn("deadline", rec["outcome"]["reason"])
        self.assertNotIn("spawn", rec["sequence"])

    def test_offline_control_refuses_real_credential_objects(self):
        self.rig.credentials = lambda: (px.GhAuthToken("someone"), px.RealUpstream())
        rec = self.rig.run()
        self.assertEqual(rec["outcome"]["not_started"], True)
        self.assertIn("offline-control", rec["outcome"]["reason"])
        self.assertNotIn("proxy", rec["sequence"])


# ------------------------------ main gates (run_role patched)
class MainGateTests(Base):
    LOGIN = "someone-else"

    def setUp(self):
        super().setUp()
        self.t = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp")).resolve()
        self.addCleanup(shutil.rmtree, self.t, True)
        self.out, self.retain = self.t / "out", self.t / "retain"
        self.prereg = self.t / "prereg.json"
        self.write_prereg()
        self.gat = mock.patch.object(px, "GhAuthToken").start()
        self.addCleanup(mock.patch.stopall)
        self.captured = []

        def fake_run_role(spec, *, credentials):
            self.captured.append((spec, credentials))
            return {
                "outcome": {"not_started": False, "exit": 0},
                "receipt_file": str(self.t / "r.json"),
            }

        mock.patch.object(ae, "run_role", side_effect=fake_run_role).start()

    def write_prereg(self, **over):
        pre = {
            "order": ["A", "B"],
            "candidate": {
                "model": "claude-sonnet-5.5",
                "reasoning_effort": "high",
                "max_autopilot_continues": 10,
            },
            "judge": {
                "model": "claude-sonnet-5.5",
                "reasoning_effort": "high",
                "max_autopilot_continues": 5,
                "prompt_sha256": hashlib.sha256(b"judge prompt").hexdigest(),
            },
        }
        pre.update(over)
        self.prereg.write_text(json.dumps(pre))

    def argv(self, role="candidate", arm="A", **over):
        a = {
            "--prereg": str(self.prereg),
            "--out": str(self.out),
            "--retain": str(self.retain),
            "--i-have-owner-approval": ae.APPROVAL_REF,
            "--expected-login": self.LOGIN,
            **over,
        }
        out = [role]
        if role == "candidate":
            out += ["--arm", arm]
        else:
            self.bundle = self.t / "bundle"
            self.bundle.mkdir(exist_ok=True)
            self.pf = self.t / "judge-prompt.txt"
            self.pf.write_bytes(b"judge prompt")
            a.setdefault("--bundle", str(self.bundle))
            a.setdefault("--prompt-file", str(self.pf))
        for k, v in a.items():
            if v is not None:
                out += [k, v]
        return out

    def main(self, *argv):
        buf_out, buf_err = __import__("io").StringIO(), __import__("io").StringIO()
        with mock.patch.object(sys, "stdout", buf_out), mock.patch.object(sys, "stderr", buf_err):
            try:
                rc = ae.main(list(argv))
            except SystemExit as e:  # argparse errors
                rc = e.code
        return rc, buf_out.getvalue()

    def assertRefused(self, *argv, text=None):
        rc, out = self.main(*argv)
        self.assertEqual(rc, 2, out)
        self.assertEqual(self.captured, [])
        self.gat.assert_not_called()
        if text:
            self.assertIn(text, out)

    def claim(self, name):
        (self.out / "claims").mkdir(parents=True, exist_ok=True)
        (self.out / "claims" / name).write_text("{}")

    def receipt(self, name, credits, mode="real"):
        self.out.mkdir(parents=True, exist_ok=True)
        (self.out / name).write_text(
            json.dumps({"mode": mode, "native_credits": {"final": {"credits": credits}}})
        )

    def test_approval_reference_is_required_and_exact(self):
        self.assertRefused(
            *self.argv(**{"--i-have-owner-approval": "tasks.md#o1o2-record-for-125-01b"}),
            text="approval",
        )
        self.assertRefused(*self.argv(**{"--i-have-owner-approval": ""}), text="approval")

    def test_expected_login_is_required_and_validated(self):
        self.assertRefused(*self.argv(**{"--expected-login": "not a login!"}), text="login")
        self.assertRefused(*self.argv(**{"--expected-login": ""}), text="login")

    def test_prereg_must_be_complete(self):
        for over in (
            {"order": ["A"]},
            {"order": ["A", "A"]},
            {"order": "AB"},
            {
                "candidate": {
                    "model": "auto",
                    "reasoning_effort": "high",
                    "max_autopilot_continues": 10,
                }
            },
            {"candidate": {"model": "claude-sonnet-5.5", "max_autopilot_continues": 10}},
            {
                "candidate": {
                    "model": "claude-sonnet-5.5",
                    "reasoning_effort": "high",
                    "max_autopilot_continues": 0,
                }
            },
            {
                "candidate": {
                    "model": "claude-sonnet-5.5",
                    "reasoning_effort": "high",
                    "max_autopilot_continues": "ten",
                }
            },
            {
                "judge": {
                    "model": "m",
                    "reasoning_effort": "high",
                    "max_autopilot_continues": 5,
                    "prompt_sha256": "short",
                }
            },
        ):
            with self.subTest(over=str(over)[:60]):
                self.write_prereg(**over)
                self.assertRefused(*self.argv(), text="prereg")
        self.prereg.write_text("{not json")
        self.assertRefused(*self.argv(), text="prereg")

    def test_arm_order_follows_the_prereg(self):
        self.write_prereg(order=["B", "A"])
        self.assertRefused(*self.argv(arm="A"), text="order")
        rc, _ = self.main(*self.argv(arm="B"))
        self.assertEqual(rc, 0)
        self.claim("candidate-B.claim")
        self.receipt(
            "candidate-B.receipt.json", 10
        )  # a claim without a receipt is unknown spend and would stop the next launch
        self.captured.clear()
        rc, _ = self.main(*self.argv(arm="A"))
        self.assertEqual(rc, 0)
        self.assertEqual(self.captured[0][0].arm, "A")

    def test_a_third_candidate_launch_is_refused(self):
        self.claim("candidate-A.claim")
        self.claim("candidate-B.claim")
        self.assertRefused(*self.argv(arm="A"), text="order")

    def test_judge_needs_both_candidate_receipts(self):
        self.assertRefused(*self.argv("judge"), text="candidate")
        self.receipt("candidate-A.receipt.json", 10)
        self.assertRefused(*self.argv("judge"), text="candidate")

    def test_judge_prompt_must_match_the_preregistered_hash(self):
        self.receipt("candidate-A.receipt.json", 10)
        self.receipt("candidate-B.receipt.json", 10)
        argv = self.argv("judge")
        self.pf.write_bytes(b"a different judge prompt")
        self.assertRefused(*argv, text="prompt")
        self.pf.write_bytes(b"judge prompt")
        rc, _ = self.main(*argv)
        self.assertEqual(rc, 0)
        spec = self.captured[0][0]
        self.assertEqual(
            (spec.role, spec.mode, spec.soft_target, spec.prompt),
            ("judge", "real", 20, "judge prompt"),
        )
        self.assertEqual((spec.max_forwarded, spec.wall_clock_s), (100, 1800))

    def test_unknown_prior_spend_needs_an_explicit_number_and_remaining_credit_is_enforced(self):
        self.write_prereg(order=["A", "B"])
        self.claim("candidate-A.claim")
        self.receipt("candidate-A.receipt.json", None)
        self.assertRefused(*self.argv(arm="B"), text="spend")
        rc, _ = self.main(*self.argv(arm="B", **{"--spent-so-far": "140"}))
        self.assertEqual(rc, 0)
        self.assertEqual(self.captured[0][0].spent_so_far, 140)
        self.captured.clear()
        self.assertRefused(*self.argv(arm="B", **{"--spent-so-far": "301"}), text="spend")
        self.receipt("candidate-A.receipt.json", 200)
        self.assertRefused(
            *self.argv(arm="B", **{"--spent-so-far": "150"}), text="spend"
        )  # below the known sum

    def test_success_path_builds_a_real_spec_from_constants_and_the_prereg(self):
        rc, out = self.main(*self.argv(arm="A"))
        self.assertEqual(rc, 0, out)
        spec, factory = self.captured[0]
        self.assertEqual((spec.role, spec.arm, spec.mode), ("candidate", "A", "real"))
        self.assertEqual(
            (spec.max_forwarded, spec.wall_clock_s, spec.soft_target, spec.combined_target),
            (100, 1800, 150, 320),
        )
        self.assertEqual(
            (spec.model, spec.reasoning_effort, int(spec.max_continues)),
            ("claude-sonnet-5.5", "high", 10),
        )
        self.assertEqual(spec.prompt, ae.load_request())
        self.assertEqual(
            (spec.expected_input_digest, spec.expected_snapshot_digest),
            (INPUT_FULL, FROZEN_DIGEST["A"]),
        )
        self.assertEqual(spec.cli_pin, d.PIN_CLI)
        self.assertEqual(
            (Path(spec.input_dir), Path(spec.snapshot), Path(spec.cli)),
            (COMMON_INPUT, Path(ae.DEFAULT_PATHS["frozen_a"]), REAL_CLI),
        )
        self.assertEqual(spec.spent_so_far, 0)
        self.gat.assert_not_called()  # the credential factory is handed over, not called, by main
        self.assertTrue(callable(factory))

    def test_real_credentials_factory_does_one_lookup_and_one_identity_check(self):
        factory = ae.real_credentials("someone-else")
        with (
            mock.patch.object(px, "RealUpstream") as ru,
            mock.patch.object(d, "verify_identity", return_value=("someone-else", None)) as vi,
        ):
            self.gat.return_value.token.return_value = "FAKE-token-for-the-test"
            source, upstream = factory()
        self.gat.assert_called_once_with("someone-else")
        self.gat.return_value.token.assert_called_once_with()
        vi.assert_called_once()
        self.assertEqual(vi.call_args.args[1], "someone-else")
        self.assertIs(source, self.gat.return_value)
        self.assertIs(upstream, ru.return_value)

    def test_real_credentials_factory_fails_closed(self):
        self.gat.return_value.token.return_value = None
        with mock.patch.object(px, "RealUpstream"), self.assertRaises(ae.CredentialFailure):
            ae.real_credentials("someone-else")()
        self.gat.return_value.token.return_value = "FAKE-token"
        with (
            mock.patch.object(px, "RealUpstream"),
            mock.patch.object(
                d, "verify_identity", return_value=("x", "credential identity mismatch")
            ),
        ):
            with self.assertRaises(ae.CredentialFailure):
                ae.real_credentials("someone-else")()

    def test_exit_code_distinguishes_a_post_claim_failure(self):
        ae.run_role.side_effect = lambda spec, credentials: {
            "outcome": {"not_started": True, "reason": "credentials failed"},
            "receipt_file": "x",
        }
        rc, _ = self.main(*self.argv())
        self.assertEqual(rc, 3)


# ------------------------------ probe, wrapper and prepare
class ProbeTests(Base):
    def setUp(self):
        super().setUp()
        self.rig = Rig(self, arm="B", extra_skill="extra-skill")

    def probe(self, scenario=None, arm="B"):
        fake = self.rig.write_fake({"steps": [], **(scenario or {})})
        return ae.probe(
            arm=arm,
            cli=fake,
            cli_pin={"sha256": common.sha256_file(fake), "version": "fake"},
            input_dir=self.rig.input,
            expected_input_digest=self.rig.input_digest,
            snapshot=self.rig.snapshot,
            expected_snapshot_digest=self.rig.snapshot_digest,
        )

    def test_probe_runs_only_discovery_commands_with_no_network_and_no_credential(self):
        rec = self.probe()
        self.assertEqual(rec["mode"], "probe")
        self.assertEqual(rec["network_rules"], [])
        self.assertEqual(rec["no_task_no_credential_no_network"], True)
        self.assertTrue(rec["skill_inventory"]["verified"], rec["skill_inventory"])
        self.assertEqual(rec["builtin_skills_disabled"]["all_disabled"], True)
        self.assertEqual(rec["cli"]["version_output"], "1.0.115-7")
        self.assertEqual(
            rec["entry_module"],
            {
                "path": "experiments/v3-poc/adopter_execution.py",
                "sha256": common.sha256_file(Path(ae.__file__)),
            },
        )
        self.assertIn("--max-ai-credits", rec["cli"]["help_flags_found"])
        self.assertEqual(rec["cli"]["is_pinned_native_binary"], False)
        self.assertTrue(rec["wrapper_invocations"])
        allowed = {("--version",), ("--help",)} | {
            ("skill", "list"),
            ("skill", "list", "--json"),
            ("instruction", "list"),
            ("instruction", "list", "--json"),
        }
        for inv in rec["wrapper_invocations"]:
            self.assertEqual(inv["verdict"], "accepted")
            argv = inv["argv"]
            if argv[:1] == ["--plugin-dir"]:
                argv = argv[2:]
            self.assertTrue(
                tuple(argv) in allowed or (argv[:2] == ["skill", "disable"] and len(argv) == 3),
                argv,
            )
        self.assertFalse(
            [i for i in rec["wrapper_invocations"] if "-p" in i["argv"] or "--prompt" in i["argv"]]
        )
        self.assertEqual(
            [
                k
                for k in rec["env_keys"]
                if re.search(r"(?i)token|secret|passw|credential|api_?key", k)
            ],
            [],
        )

    def test_probe_reads_the_whole_help_text_and_names_the_flags_it_could_not_find(self):
        rec = self.probe(
            {"help_pad": 9000}
        )  # the credit flag sits past the first 6000 characters of the help text
        cli = rec["cli"]
        self.assertIn("--max-ai-credits", cli["help_flags_found"])
        self.assertTrue(
            cli["help_flag_lines"]["--max-ai-credits"].startswith("--max-ai-credits <n>"),
            cli["help_flag_lines"],
        )
        self.assertGreater(cli["help_bytes"], 9000)
        self.assertRegex(cli["help_sha256"], r"^[0-9a-f]{64}$")
        self.assertIn("--secret-env-vars", cli["help_flags_missing"])
        self.assertEqual(
            sorted(cli["help_flags_found"] + cli["help_flags_missing"]), sorted(ae.HELP_FLAGS)
        )

    def test_probe_counts_a_flag_only_where_the_help_introduces_it_as_an_option(self):
        """`--model` does not satisfy `--mode`, and a flag named inside a sentence is not an option
        line. Short options count too."""
        rec = self.probe(
            {
                "help_extra": [
                    "  --model <model>             the model to use",
                    "  -p, --prompt <text>         run one prompt",
                    "  Pass -C to change directory, or --mode in a sentence.",
                    "  --allow-tool [<tools>...]   allow a tool",
                ]
            }
        )
        cli = rec["cli"]
        self.assertIn("--model", cli["help_flags_found"])
        self.assertIn("--mode", cli["help_flags_missing"])
        self.assertIn("-p", cli["help_flags_found"])
        self.assertEqual(cli["help_flag_lines"]["-p"], "-p, --prompt <text>         run one prompt")
        self.assertIn("-C", cli["help_flags_missing"])
        self.assertIn("--allow-tool", cli["help_flags_found"])
        self.assertNotIn("--mode", cli["help_flag_lines"])

    def test_probe_keeps_the_description_lines_that_follow_each_flag_it_found(self):
        rec = self.probe(
            {
                "help_extra": [
                    "  --model <model>",
                    "      The model to use,",
                    "      for example claude-sonnet-5.5",
                    "",
                    "  --mode <mode>",
                    "      One of: interactive, autopilot",
                    "  --no-ask-user",
                ]
            }
        )
        ctx = rec["cli"]["help_flag_context"]
        self.assertEqual(
            ctx["--model"], "The model to use, for example claude-sonnet-5.5"
        )  # stops at the blank line
        self.assertEqual(
            ctx["--mode"], "One of: interactive, autopilot"
        )  # stops at the next option
        self.assertNotIn("--no-ask-user", ctx)
        self.assertNotIn(
            "--max-ai-credits", ctx
        )  # its description is on the same line, which help_flag_lines already holds

    def test_arm_b_disables_the_non_allowed_jig_skills_and_arm_a_does_not(self):
        rec = self.probe(arm="B")
        names = [c["cmd"].rsplit(" ", 1)[-1] for c in rec["builtin_skills_disabled"]["commands"]]
        self.assertIn("extra-skill", names)
        self.assertEqual(sorted(set(names) & set(cp.B_ALLOWED)), [])
        rec_a = self.probe(arm="A")
        self.assertNotIn(
            "extra-skill",
            [c["cmd"].rsplit(" ", 1)[-1] for c in rec_a["builtin_skills_disabled"]["commands"]],
        )

    def test_probe_refuses_a_pin_failure_and_records_it(self):
        with self.assertRaises(ae.EntryRefusal) as cm:
            self.probe({"rogue_skill": "rogue-personal-skill"})
        self.assertEqual(cm.exception.gate, "profile-pin")

    def test_wrapper_refuses_anything_that_is_not_a_discovery_command(self):
        op = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, op, True)
        prof = op / "p.sb"
        prof.write_text("(version 1)\n(deny default)\n")
        w = ae.write_probe_wrapper(op, Path("/nonexistent/cli"), prof)
        for argv in (
            ["-p", "hello"],
            ["--prompt", "x"],
            ["--model", "m"],
            ["--mode", "autopilot"],
            ["skill", "install", "x"],
            ["skill", "disable"],
            ["skill", "disable", "a b"],
            ["skill", "list", "--json", "extra"],
            ["instruction"],
            [],
            ["--plugin-dir", "x", "-p", "y"],
            ["--plugin-dir"],
            ["login"],
            ["--version", "-p", "x"],
        ):
            r = subprocess.run(
                [str(w), *argv],
                capture_output=True,
                text=True,
                env={"PATH": "/usr/bin:/bin", "HOME": str(op)},
            )
            self.assertEqual(r.returncode, 97, argv)
        log = [json.loads(ln) for ln in (op / "wrapper.log").read_text().splitlines()]
        self.assertTrue(log and all(x["verdict"] == "refused" for x in log))
        r = subprocess.run(
            [str(w), "--version"],
            capture_output=True,
            text=True,
            env={"PATH": "/usr/bin:/bin", "HOME": str(op), "GH_TOKEN": AMBIENT},
        )
        self.assertEqual(
            r.returncode, 98
        )  # a credential-shaped environment variable is refused even for a discovery command
        self.assertNotIn(AMBIENT, r.stdout + r.stderr)

    def test_probe_profile_denies_loopback_while_an_unsandboxed_control_connects(self):
        lay = ae.make_layout("candidate")
        self.addCleanup(lay.remove)
        shutil.copytree(self.rig.input, lay.repo, symlinks=True, dirs_exist_ok=True)
        plan = al.plan_overlay(copilot_home=lay.chome, repo=lay.repo, snapshot=self.rig.snapshot)
        al.apply_overlay(plan)
        spec = self.rig.spec(self.rig.write_fake({}))
        sb = lay.op / "probe.sb"
        sb.write_text(ae.build_profile(spec, lay, None, plan))
        srv = __import__("socket").socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(4)
        self.addCleanup(srv.close)
        js = (
            f"const c = require('net').connect({srv.getsockname()[1]}, '127.0.0.1'); "
            "c.on('connect', () => { console.log('CONNECTED'); process.exit(0); }); "
            "c.on('error', (e) => { console.log(e.code); process.exit(3); });"
        )
        node = str(common.node_path())
        free = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=20)
        self.assertEqual(free.stdout.strip(), "CONNECTED")
        boxed = subprocess.run(
            [isolation.SANDBOX_EXEC, "-f", str(sb), node, "-e", js],
            capture_output=True,
            text=True,
            timeout=20,
            cwd=str(lay.repo),
        )
        self.assertEqual((boxed.returncode, boxed.stdout.strip()), (3, "EPERM"))


class PrepareTests(Base):
    def setUp(self):
        super().setUp()
        self.rig = Rig(self)
        self.dest = self.rig.tmp / "prepared"
        self.npm = self.rig.tmp / "stub-npm"
        self.npm.write_text(
            "#!/bin/sh\n"
            '{ env | cut -d= -f1 | sort; } > "$HOME/npm-env-keys.txt"\n'
            "mkdir -p node_modules/stub && echo 'module.exports=1' > node_modules/stub/index.js\n"
            "exit ${STUB_EXIT:-0}\n"
        )
        self.npm.chmod(0o755)
        src_only = common.digest_of_digest(
            common.tree_digest(self.rig.input, skip_dirs=(".git", "skills"))
        )
        self.kw = dict(
            src=self.rig.input,
            dest=self.dest,
            out=self.rig.tmp / "prepare.json",
            npm=self.npm,
            expected_full=self.rig.input_digest,
            expected_source=src_only,
        )

    def test_prepare_copies_installs_in_a_closed_env_and_keeps_the_pinned_bytes(self):
        with mock.patch.dict(
            os.environ, {"GH_TOKEN": AMBIENT, "GITHUB_TOKEN": AMBIENT, "NPM_TOKEN": AMBIENT}
        ):
            rec = ae.prepare_input(**self.kw)
        self.assertEqual(rec["npm_ci"]["exit"], 0)
        self.assertTrue((self.dest / "node_modules" / "stub" / "index.js").is_file())
        self.assertEqual(
            common.digest_of_digest(common.tree_digest(self.dest, skip_dirs=("node_modules",))),
            self.rig.input_digest,
        )
        self.assertEqual(rec["source_only_digest_after"], self.kw["expected_source"])
        self.assertEqual(rec["pinned_source_unchanged"], True)
        self.assertEqual(rec["no_provider_or_credential"], True)
        env_file = Path(rec["npm_ci"]["home"], "npm-env-keys.txt")
        self.assertTrue(env_file.exists(), "the stub npm recorded its environment")
        env_keys = env_file.read_text().split()
        self.assertNotIn("GH_TOKEN", env_keys)
        self.assertNotIn("GITHUB_TOKEN", env_keys)
        self.assertNotIn("NPM_TOKEN", env_keys)
        self.assertEqual(rec["npm_ci"]["env_keys"], sorted(rec["npm_ci"]["env_keys"]))
        self.assertTrue((self.rig.tmp / "prepare.json").is_file())

    def test_prepare_refuses_a_source_that_is_not_the_pinned_input(self):
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.prepare_input(**{**self.kw, "expected_full": "0" * 64})
        self.assertEqual(cm.exception.gate, "input-identity")
        self.assertFalse(self.dest.exists())

    def test_prepare_refuses_an_existing_destination_and_a_failed_install(self):
        self.dest.mkdir()
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.prepare_input(**self.kw)
        self.assertEqual(cm.exception.gate, "destination")
        shutil.rmtree(self.dest)
        with mock.patch.dict(os.environ, {"STUB_EXIT": "7"}):
            self.npm.write_text(self.npm.read_text().replace("${STUB_EXIT:-0}", "7"))
            rec = ae.prepare_input(**self.kw)
        self.assertEqual(rec["npm_ci"]["exit"], 7)
        self.assertEqual(rec["usable"], False)


# ------------------------------ correction r1: kernel-held containment (finding 3)
class SandboxIdentityTests(Base):
    """Finding 3. A descendant that double-forks, starts its own session, empties its environment
    and exec's something that names nothing of the run leaves no argv, environment or ancestry
    for a sampler to match. The Seatbelt label it inherits at fork is held by the kernel,
    survives all of that, and no process under the profile can drop or hide it. The operator
    asks the kernel which pids carry the run's label."""

    def setUp(self):
        super().setUp()
        self.identity = ae.SandboxIdentity()
        self.box = Confined(self, self.identity)

    def descendant(self, seconds: int = 90) -> int:
        p = self.box.start(FIXTURE_DOUBLE_FORK, seconds=seconds)
        pid = int(p.stdout.readline().strip())
        self.addCleanup(kill_if_alive, pid)
        p.wait(
            timeout=10
        )  # the fixture's own process is gone, so the grandchild has been reparented
        return pid

    def wait_for(self, predicate, seconds: float, what: str) -> None:
        end = time.time() + seconds
        while time.time() < end and not predicate():
            time.sleep(0.05)
        self.assertTrue(predicate(), what)

    def test_the_rule_is_one_random_mach_lookup_grant_and_changes_nothing_else_in_the_profile(self):
        other = ae.SandboxIdentity()
        self.assertNotEqual(self.identity.rule(), other.rule())
        self.assertRegex(
            self.identity.rule().strip(),
            r'^\(allow mach-lookup \(global-name "com\.jig\.v3poc\.identity\.[0-9a-f]{32}"\)\)$',
        )
        rig = Rig(self)
        lay = ae.make_layout("candidate")
        self.addCleanup(lay.remove)
        spec = rig.spec(rig.write_fake({}))
        plain = ae.build_profile(spec, lay, 4567, None)
        labelled = ae.build_profile(spec, lay, 4567, None, identity=self.identity)
        self.assertEqual(
            set(labelled.splitlines()) - set(plain.splitlines()), {self.identity.rule().strip()}
        )
        self.assertEqual(net_rules(labelled), net_rules(plain))
        name = re.search(r"identity\.([0-9a-f]{32})", self.identity.rule()).group(1)
        launch = ae.build_launch(spec, lay, 4567, "dummy-not-a-credential", 150.0)
        self.assertNotIn(
            name, json.dumps(launch, default=str), "the label name is never handed to the role"
        )

    def test_a_markerless_rapid_double_fork_is_missed_by_the_marker_sweep_and_found_by_the_label(
        self,
    ):
        pid = self.descendant()
        self.assertEqual(
            ae.sweep_marker(self.box.lay.base, kill=False),
            [],
            "premise: nothing in its argv or environment names the run",
        )
        self.assertEqual(ppid_of(pid), 1, "premise: it was reparented to launchd")
        self.assertEqual(self.box.alive(), [pid], "premise: it is running")
        self.assertEqual(self.identity.check(pid), 1)

    def test_the_sweep_freezes_and_kills_it_and_the_label_goes_with_the_process(self):
        pid = self.descendant()
        res = self.identity.sweep(kill=True)
        self.assertEqual(
            (
                res["readable"],
                res["identified"],
                res["killed"],
                res["indeterminate"],
                res["frozen"],
            ),
            (True, [pid], [pid], [], True),
            res,
        )
        self.assertTrue(pid_gone(pid), "SIGKILL ended it")
        self.assertEqual(self.box.alive(), [])
        self.assertEqual(self.identity.check(pid), 0)
        self.assertEqual(self.identity.sweep(kill=False)["identified"], [])

    def test_the_operator_an_unrelated_process_and_another_runs_label_are_never_identified(self):
        plain = subprocess.Popen(
            ["/bin/sleep", "60"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.addCleanup(plain.wait)
        self.addCleanup(plain.kill)
        other_id = ae.SandboxIdentity()
        other = Confined(self, other_id)
        q = other.start(FIXTURE_DOUBLE_FORK, seconds=60)
        other_pid = int(q.stdout.readline().strip())
        self.addCleanup(kill_if_alive, other_pid)
        mine = self.descendant()
        self.assertEqual(
            [self.identity.check(p) for p in (os.getpid(), plain.pid, other_pid, mine)],
            [0, 0, 0, 1],
        )
        self.assertEqual(
            [other_id.check(p) for p in (os.getpid(), plain.pid, mine, other_pid)], [0, 0, 0, 1]
        )
        self.assertEqual(self.identity.sweep(kill=False)["identified"], [mine])
        self.assertEqual(other_id.sweep(kill=False)["identified"], [other_pid])

    def test_a_confined_process_cannot_stack_a_profile_that_would_hide_the_label(self):
        p = self.box.start(FIXTURE_STACK_SANDBOX)
        line = p.stdout.readline().strip()
        self.assertTrue(
            line.startswith("-1 "), f"sandbox_init inside a sandbox is refused: {line!r}"
        )
        self.assertEqual(self.identity.check(p.pid), 1)

    def test_a_fork_storm_is_frozen_to_a_fixed_point_and_nothing_survives_the_settled_cleanup(self):
        p = self.box.start(FIXTURE_FORK_STORM)
        self.assertEqual(int(p.stdout.readline()), p.pid)
        self.wait_for(lambda: len(self.box.alive()) >= 8, 8, "premise: the storm is running")
        p.kill()
        # the leader has exited and is reaped, as it is when the entry's cleanup starts; its
        # children lead their own sessions
        p.wait(timeout=5)
        unrelated = Path(
            "/tmp/v3p-adopter-candidate-notthisrun"
        )  # no marker can match: only the label can end the storm
        res = ae.settle_cleanup(p.pid, None, unrelated, identity=self.identity)
        self.assertEqual(self.box.alive(), [], res)
        self.assertGreaterEqual(res["quiet_passes"], ae.SETTLE_PASSES, res)
        self.assertGreater(res["identified_killed"], 4, res)
        self.assertEqual(self.identity.sweep(kill=False)["identified"], [])

    def test_marker_and_ancestry_cleanup_alone_reports_quiet_and_leaves_the_markerless_one_running(
        self,
    ):
        pid = self.descendant()
        with (
            mock.patch.object(ae, "_killpg"),
            mock.patch.object(ae.d, "group_gone", return_value=True),
        ):
            res = ae.settle_cleanup(4242, None, self.box.lay.base, passes=2, pause_s=0.05, max_s=5)
        self.assertEqual(
            (res["quiet_passes"], res["blind"]),
            (2, False),
            "the sampled cleanup reports a quiet, clean stop",
        )
        self.assertEqual(
            self.box.alive(), [pid], "and it is wrong: the descendant is still running"
        )

    def test_an_unreadable_table_or_a_blind_check_is_never_a_quiet_pass_and_never_a_kill(self):
        with mock.patch.object(self.identity, "_table", return_value=None):
            res = self.identity.sweep(kill=True)
        self.assertEqual((res["readable"], res["identified"], res["killed"]), (False, [], []))
        blind = ae.SandboxIdentity(sandbox_check=lambda pid, op, flt, name: -1)
        res = blind.sweep(kill=True)
        self.assertTrue(
            res["indeterminate"], "every same-user process is unknown, and none is ignored"
        )
        self.assertEqual(
            (res["identified"], res["killed"]),
            ([], []),
            "an unknown process is never killed on a guess",
        )

        def settle(identity):
            with (
                mock.patch.object(ae, "sweep_marker", return_value=[]),
                mock.patch.object(ae, "_killpg"),
                mock.patch.object(ae.d, "group_gone", return_value=True),
            ):
                return ae.settle_cleanup(
                    4242, None, Path("/tmp/x"), identity=identity, passes=2, pause_s=0, max_s=5
                )

        with mock.patch.object(self.identity, "_table", return_value=None):
            unreadable = settle(self.identity)
        indeterminate = settle(blind)
        for label, out in (("unreadable table", unreadable), ("blind check", indeterminate)):
            self.assertEqual((out["quiet_passes"], out["blind"]), (0, True), label)

    def test_a_pid_that_stops_carrying_the_label_before_the_kill_is_never_killed(self):
        victim = subprocess.Popen(
            ["/bin/sleep", "60"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        self.addCleanup(victim.wait)
        self.addCleanup(victim.kill)
        seen = collections.Counter()

        # carries the label at the first look only, like a pid that was reused between
        # enumeration and kill
        def flaky(pid):
            seen[pid] += 1
            return 1 if pid == victim.pid and seen[pid] == 1 else 0

        with mock.patch.object(self.identity, "check", side_effect=flaky):
            res = self.identity.sweep(kill=True)
        self.assertEqual(res["killed"], [], res)
        self.assertIsNone(victim.poll(), "an unlabelled process survives the sweep")
        stat_now = subprocess.run(
            ["/bin/ps", "-o", "stat=", "-p", str(victim.pid)], capture_output=True, text=True
        ).stdout.strip()
        self.assertNotIn("T", stat_now, "and it is not left stopped by the freeze")

    def test_qualification_passes_here_and_fails_closed_when_the_mechanism_is_blind_or_wrong(
        self,
    ):
        ok = ae.qualify_containment()
        self.assertTrue(ok["qualified"], ok)
        self.assertEqual(ok["mechanism"], ae.CONTAINMENT_MECHANISM)
        self.assertTrue(ok["checks"] and all(v is True for v in ok["checks"].values()), ok)
        for need in (
            "descendant_reparented",
            "descendant_identified",
            "operator_not_identified",
            "dead_pid_not_identified",
            "sweep_killed_it",
            "nothing_identified_afterwards",
        ):
            self.assertIn(need, ok["checks"])

        class Blind(ae.SandboxIdentity):
            def check(self, pid):
                return -1

        class Never(ae.SandboxIdentity):
            def check(self, pid):
                return 0

        class OperatorToo(ae.SandboxIdentity):
            def check(self, pid):
                return 1 if pid == os.getpid() else super().check(pid)

        for cls in (Blind, Never, OperatorToo):
            bad = ae.qualify_containment(identity=cls())
            self.assertIs(bad["qualified"], False, cls.__name__)
            self.assertTrue(bad["reason"], cls.__name__)


class RealAdmissionContainmentTests(Base):
    """If containment cannot be qualified on this host, real admission refuses before any claim,
    token lookup or provider start. Offline controls stay available."""

    def setUp(self):
        super().setUp()
        self.rig = Rig(self)

    def pinned(self, role):
        kw = dict(
            mode="real",
            max_forwarded=100,
            wall_clock_s=1800,
            combined_target=320,
            soft_grace_s=30,
            term_grace_s=5,
            cli_pin=d.PIN_CLI,
        )
        if role == "judge":
            return {**kw, "soft_target": 20}
        return {
            **kw,
            "soft_target": 150,
            "expected_input_digest": INPUT_FULL,
            "expected_snapshot_digest": FROZEN_DIGEST["A"],
            "prompt": ae.load_request(),
        }

    def test_real_admission_refuses_before_claim_and_credentials_when_containment_is_not_qualified(
        self,
    ):
        fake = self.rig.write_fake({})
        blocked = {
            "qualified": False,
            "mechanism": ae.CONTAINMENT_MECHANISM,
            "checks": {"descendant_identified": False},
            "reason": "forced for the control",
        }
        for role in ("candidate", "judge"):
            with (
                self.subTest(role=role),
                mock.patch.object(ae, "qualify_containment", return_value=blocked) as q,
            ):
                with self.assertRaises(ae.EntryRefusal) as cm:
                    ae.run_role(
                        self.rig.spec(fake, role=role, **self.pinned(role)),
                        credentials=self.rig.credentials,
                    )
                self.assertEqual(cm.exception.gate, "containment", str(cm.exception))
                self.assertIn("corrections-r1", str(cm.exception))
                self.assertIn("forced for the control", str(cm.exception))
                q.assert_called_once_with()
            self.assertEqual(
                (self.rig.events, self.rig.claims()), ([], []), "no claim and no credential lookup"
            )

    def test_a_qualified_mechanism_lets_real_admission_continue_to_the_next_gate(self):
        fake = self.rig.write_fake({})
        with mock.patch.object(
            ae,
            "qualify_containment",
            return_value={
                "qualified": True,
                "mechanism": ae.CONTAINMENT_MECHANISM,
                "checks": {},
                "reason": None,
            },
        ):
            with self.assertRaises(ae.EntryRefusal) as cm:
                ae.run_role(
                    self.rig.spec(fake, **self.pinned("candidate")),
                    credentials=self.rig.credentials,
                )
        self.assertEqual(
            cm.exception.gate,
            "cli-identity",
            "the stand-in is not the pinned binary: the gate after containment refuses it",
        )

    def test_a_changed_constant_is_refused_before_qualification_is_paid_for(self):
        fake = self.rig.write_fake({})
        with mock.patch.object(
            ae, "qualify_containment", side_effect=AssertionError("must not run")
        ) as q:
            with self.assertRaises(ae.EntryRefusal) as cm:
                ae.run_role(
                    self.rig.spec(fake, **{**self.pinned("candidate"), "max_forwarded": 101}),
                    credentials=self.rig.credentials,
                )
        self.assertEqual(cm.exception.gate, "real-mode-constants")
        q.assert_not_called()

    def test_offline_controls_do_not_depend_on_the_real_admission_gate(self):
        with mock.patch.object(
            ae,
            "qualify_containment",
            side_effect=AssertionError("offline controls never run the real admission gate"),
        ) as q:
            rec = self.rig.run({"steps": []})
        q.assert_not_called()
        self.assertEqual(rec["outcome"]["stop_reason"], "natural_exit")
        self.assertIsNone(rec["termination"]["containment"]["qualification"])


# ------------------------------ correction r1: untrusted paths (finding 1)
class PathGuardTests(Base):
    """Finding 1. The candidate can rename and replace anything under its writable roots with a
    link. After the run the operator copies the repository, reads and strips `.git/hooks` and
    `.git/config`, and reads the usage file and CLI logs. It must never follow a link the
    candidate left there. `guard_untrusted_paths` runs first and never follows; an external
    canary proves nothing outside is read, listed, changed or deleted."""

    def setUp(self):
        super().setUp()
        self.canary = Canary(self)
        self.rig = Rig(self)
        self.lay = ae.make_layout("candidate")
        self.addCleanup(self.lay.remove)
        shutil.copytree(self.rig.input, self.lay.repo, symlinks=True)

    def guard(self, role="candidate", lay=None):
        with TouchAudit(self.canary.root) as audit:
            recs = ae.guard_untrusted_paths(lay or self.lay, role)
        self.assertEqual(
            audit.hits, [], "the guard read, listed, changed or deleted something under the canary"
        )
        self.canary.assert_untouched(self)
        return recs

    def kinds(self, recs):
        return [(r["path"], r["kind"], r["action"]) for r in recs]

    def test_a_clean_layout_is_left_alone_and_nothing_is_recorded(self):
        before = ae._tree(self.lay.base, ())
        self.assertEqual(self.guard(), [])
        self.assertEqual(ae._tree(self.lay.base, ()), before)

    def test_a_git_directory_replaced_by_a_link_is_recorded_and_removed_unread(self):
        git = self.lay.repo / ".git"
        git.rename(self.lay.repo / ".git-moved")
        os.symlink(self.canary.root, git)
        recs = self.guard()
        self.assertEqual(
            recs,
            [
                {
                    "path": "ws/repo/.git",
                    "kind": "symlink",
                    "target": str(self.canary.root),
                    "action": "unlinked",
                }
            ],
        )
        self.assertFalse(os.path.lexists(git))
        self.assertTrue(
            (self.lay.repo / ".git-moved" / "HEAD").is_file(),
            "the candidate's own real directory is untouched",
        )

    def test_a_link_to_a_link_to_the_canary_is_removed_without_following_either(self):
        hop = self.lay.ws / "hop"
        os.symlink(self.canary.root, hop)
        git = self.lay.repo / ".git"
        shutil.rmtree(git)
        os.symlink(hop, git)
        recs = self.guard()
        self.assertEqual(self.kinds(recs), [("ws/repo/.git", "symlink", "unlinked")])
        self.assertTrue(
            os.path.islink(hop),
            "only the path the operator reads is removed; the guard does not wander",
        )

    def test_a_hooks_directory_or_a_config_file_that_is_a_link_is_recorded_and_removed_unread(self):
        git = self.lay.repo / ".git"
        (git / "hooks").rename(git / "hooks-moved")
        os.symlink(self.canary.root / "hooks", git / "hooks")
        (git / "config").unlink()
        os.symlink(self.canary.root / "config", git / "config")
        recs = self.guard()
        self.assertEqual(
            self.kinds(recs),
            [
                ("ws/repo/.git/config", "symlink", "unlinked"),
                ("ws/repo/.git/hooks", "symlink", "unlinked"),
            ],
        )
        self.assertEqual(
            [r["target"] for r in recs],
            [str(self.canary.root / "config"), str(self.canary.root / "hooks")],
        )
        self.assertFalse(os.path.lexists(git / "hooks") or os.path.lexists(git / "config"))

    def test_a_hook_entry_that_is_a_link_is_recorded_and_removed_and_real_hooks_are_kept(self):
        hooks = self.lay.repo / ".git" / "hooks"
        (hooks / "pre-commit").write_text("#!/bin/sh\necho candidate hook\n")
        os.symlink(self.canary.root / "secret.txt", hooks / "pre-push")
        recs = self.guard()
        self.assertEqual(self.kinds(recs), [("ws/repo/.git/hooks/pre-push", "symlink", "unlinked")])
        self.assertTrue(
            (hooks / "pre-commit").is_file(),
            "a regular hook stays: retention turns it into inert evidence",
        )

    def test_a_gitlink_file_is_recorded_and_left_in_place(self):
        git = self.lay.repo / ".git"
        shutil.rmtree(git)
        git.write_text(f"gitdir: {self.canary.root}\n")
        recs = self.guard()
        self.assertEqual(self.kinds(recs), [("ws/repo/.git", "gitlink-file", "left")])
        self.assertTrue(git.is_file(), "nothing runs git on it, so it is evidence and stays")

    def test_a_swapped_role_root_is_recorded_replaced_by_an_empty_directory_and_never_followed(
        self,
    ):
        lay = self.lay
        for real in (lay.home, lay.chome, lay.logs, lay.out):
            real.rename(real.with_name(real.name + "-moved"))
            os.symlink(self.canary.root / "logs", real)
        recs = self.guard()
        self.assertEqual(
            self.kinds(recs),
            [
                ("home", "symlink", "replaced"),
                ("copilot-home", "symlink", "replaced"),
                ("logs", "symlink", "replaced"),
                ("out", "symlink", "replaced"),
            ],
        )
        for real in (lay.home, lay.chome, lay.logs, lay.out):
            self.assertTrue(
                real.is_dir() and not real.is_symlink() and os.listdir(real) == [], real.name
            )

    def test_a_swapped_workspace_root_is_replaced_and_the_missing_repository_is_recorded(self):
        lay = self.lay
        lay.ws.rename(lay.base / "ws-moved")
        os.symlink(self.canary.root, lay.ws)
        recs = self.guard()
        self.assertEqual(
            self.kinds(recs),
            [
                ("ws", "symlink", "replaced"),
                ("ws/repo", "missing", "recreated"),
                ("ws/.tmp", "missing", "recreated"),
            ],
        )
        self.assertTrue(lay.repo.is_dir() and lay.tmp.is_dir() and not lay.ws.is_symlink())

    def test_a_swapped_session_state_directory_or_session_is_recorded_and_removed_unread(self):
        state = self.lay.chome / "session-state"
        state.mkdir()
        (state / "s1").mkdir()
        (state / "s1" / "events.jsonl").write_text('{"data": {"totalNanoAiu": 1}}\n')
        os.symlink(self.canary.root / "sess", state / "s2")
        recs = self.guard()
        self.assertEqual(
            self.kinds(recs), [("copilot-home/session-state/s2", "symlink", "unlinked")]
        )
        self.assertTrue((state / "s1" / "events.jsonl").is_file(), "a real session stays")
        shutil.rmtree(state)
        os.symlink(self.canary.root, state)
        recs = self.guard()
        self.assertEqual(self.kinds(recs), [("copilot-home/session-state", "symlink", "unlinked")])

    def test_the_judge_layout_is_guarded_the_same_way(self):
        lay = ae.make_layout("judge")
        self.addCleanup(lay.remove)
        lay.logs.rename(lay.base / "logs-moved")
        os.symlink(self.canary.root / "logs", lay.logs)
        recs = self.guard("judge", lay)
        self.assertEqual(self.kinds(recs), [("logs", "symlink", "replaced")])

    def test_the_candidate_profile_refuses_to_unlink_or_rename_any_role_root(self):
        spec = self.rig.spec(self.rig.write_fake({}))
        profile = ae.build_profile(spec, self.lay, None, None)
        for p in (
            self.lay.home,
            self.lay.logs,
            self.lay.out,
            self.lay.ws,
            self.lay.tmp,
            self.lay.repo,
            self.lay.chome,
        ):
            self.assertIn(
                f'(deny file-write-unlink (literal "{os.path.realpath(p)}"))', profile, p.name
            )
        judge_lay = ae.make_layout("judge")
        self.addCleanup(judge_lay.remove)
        judge = ae.build_profile(
            self.rig.spec(self.rig.write_fake({}), role="judge"), judge_lay, None, None
        )
        for p in (
            judge_lay.home,
            judge_lay.chome,
            judge_lay.logs,
            judge_lay.out,
            judge_lay.ws,
            judge_lay.tmp,
            judge_lay.repo,
        ):
            self.assertIn(
                f'(deny file-write-unlink (literal "{os.path.realpath(p)}"))', judge, p.name
            )


# ------------------------------ correction r1: native npm under the actual profile (finding 2)
class NativeProfileTests(Base):
    """Finding 2. The pinned npm (10.9.9, an nvm symlink to npm-cli.js) starts with
    `#!/usr/bin/env node`, so the actual candidate profile must let it exec /usr/bin/env. These
    controls run the REAL npm test and lint scripts under the actual candidate profile, with no
    network rule and no credential."""

    NPM = Path(common.node_path()).parent / "npm"
    DROP = {
        "COPILOT_GITHUB_TOKEN",
        "HTTPS_PROXY",
        "HTTP_PROXY",
        "NO_PROXY",
        "NODE_EXTRA_CA_CERTS",
        "SSL_CERT_FILE",
        "COPILOT_SYSTEM_PROXY",
        "COPILOT_AUTO_UPDATE",
        "COPILOT_PLUGIN_DIR_ONLY",
        "COPILOT_HOME",
    }

    def setUp(self):
        super().setUp()
        self.rig = Rig(self)
        self.lay = ae.make_layout("candidate")
        self.addCleanup(self.lay.remove)
        self.spec = self.rig.spec(self.rig.write_fake({}))
        repo = self.lay.repo
        repo.mkdir(parents=True)
        (repo / "package.json").write_text(
            json.dumps(
                {
                    "name": "tiny",
                    "version": "1.0.0",
                    "scripts": {"test": "node test.js", "lint": "node lint.js"},
                }
            )
        )
        (repo / "test.js").write_text(
            "require('fs').writeFileSync('test-ran.txt', 'ok'); "
            "console.log('TEST-OK ' + process.env.npm_lifecycle_event);\n"
        )
        (repo / "lint.js").write_text(
            "console.log('LINT-OK ' + process.env.npm_lifecycle_event);\n"
        )

    def env(self) -> dict:
        launch = ae.build_launch(self.spec, self.lay, 4567, "dummy-not-a-credential", 150.0)["env"]
        env = {k: v for k, v in launch.items() if k not in self.DROP}
        env.update(
            {
                "CI": "1",
                "npm_config_update_notifier": "false",
                "npm_config_audit": "false",
                "npm_config_fund": "false",
            }
        )
        return env

    def npm(self, *args):
        profile = ae.build_profile(self.spec, self.lay, None, None)
        self.assertEqual(net_rules(profile), [], "the native check profile has no network rule")
        sb = self.lay.op / "native.sb"
        sb.write_text(profile)
        env = self.env()
        self.assertNotIn("COPILOT_GITHUB_TOKEN", env)
        return subprocess.run(
            [isolation.SANDBOX_EXEC, "-f", str(sb), str(self.NPM), *args],
            cwd=str(self.lay.repo),
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=180,
        )

    def test_the_pinned_npm_is_the_real_one_with_an_env_shebang(self):
        self.assertTrue(self.NPM.is_file(), self.NPM)
        self.assertEqual(os.path.realpath(self.NPM).rsplit("/", 1)[-1], "npm-cli.js")
        self.assertEqual(
            Path(os.path.realpath(self.NPM)).read_text().splitlines()[0], "#!/usr/bin/env node"
        )
        v = subprocess.run(
            [str(common.node_path()), str(os.path.realpath(self.NPM)), "--version"],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
        )
        self.assertEqual(v.stdout.strip(), "10.9.9")

    def test_real_npm_test_runs_under_the_actual_candidate_profile(self):
        r = self.npm("test")
        self.assertEqual(
            (r.returncode, "TEST-OK test" in r.stdout),
            (0, True),
            f"rc={r.returncode} out={r.stdout[-300:]!r} err={r.stderr[-300:]!r}",
        )
        self.assertEqual((self.lay.repo / "test-ran.txt").read_text(), "ok")

    def test_real_npm_run_lint_runs_under_the_actual_candidate_profile(self):
        r = self.npm("run", "lint")
        self.assertEqual(
            (r.returncode, "LINT-OK lint" in r.stdout),
            (0, True),
            f"rc={r.returncode} out={r.stdout[-300:]!r} err={r.stderr[-300:]!r}",
        )

    def test_env_is_the_only_exec_the_correction_adds_and_it_adds_no_network_or_credential_access(
        self,
    ):
        profile = ae.build_profile(self.spec, self.lay, 4567, None)
        self.assertIn('(allow file-read* process-exec* (literal "/usr/bin/env"))', profile)
        self.assertEqual(
            len(net_rules(profile)),
            len(
                net_rules(
                    ae.build_profile(self.spec, self.lay, 4567, None, identity=ae.SandboxIdentity())
                )
            ),
        )
        self.assertEqual(
            al.NATIVE_TOOL_EXEC,
            ["/usr/bin/mkfifo"],
            "the backend list is unchanged; the entry adds env on its own",
        )


# ------------------------------ correction r3: the dependency root is candidate-controlled
class DependencyRootTests(Base):
    """Craft r1, HIGH. The candidate profile grants `process-exec*` on the real path of the
    working copy's `node_modules`. In a retained tree that link is candidate output, so
    `node_modules -> /` would hand a check exec authority over the whole host. The grant must not
    exist unless the dependency root resolves strictly inside the working copy, and no host side
    code may read or change what an escaping link names."""

    def setUp(self):
        super().setUp()
        self.rig = Rig(self)
        self.lay = ae.make_layout("candidate")
        self.addCleanup(self.lay.remove)
        self.addCleanup(self.drop_link)  # runs first: the link is gone before the tree is removed
        self.spec = self.rig.spec(self.rig.write_fake({}))
        self.lay.repo.mkdir(parents=True)
        self.tree = os.path.realpath(self.lay.repo)
        self.node_modules = self.lay.repo / "node_modules"

    def drop_link(self) -> None:
        if self.node_modules.is_symlink():
            self.node_modules.unlink()

    def exec_grants(self) -> list[str]:
        profile = ae.build_profile(self.spec, self.lay, None, None)
        return [ln for ln in profile.splitlines() if ln.startswith("(allow process-exec* (subpath")]

    def test_a_dependency_root_that_leaves_the_working_copy_is_refused_before_any_grant_exists(
        self,
    ):
        canary = Canary(self)
        os.symlink(canary.root, self.lay.repo / "hop")  # an in-tree link that leaves the tree
        cases = {
            "the whole host": "/",
            "an external directory": canary.root,
            "a directory inside it": canary.root / "hooks",
            "a system directory": "/usr/bin",
            "a relative escape": "../../../..",
            "an external path that does not exist": "/nonexistent-v3p-r3/never-created",
            "a chain through an in-tree link": "hop",
            "the working copy itself": ".",
            "the directory above it": "..",
        }
        with TouchAudit(canary.root) as audit:
            for label, target in cases.items():
                with self.subTest(label):
                    self.drop_link()
                    os.symlink(target, self.node_modules)
                    try:
                        grants = self.exec_grants()
                    except ae.EntryRefusal as e:
                        self.assertEqual(e.gate, "dependency-root", str(e))
                        self.assertIn("not inside", e.detail)
                    else:
                        self.fail(f"a profile was built with the exec grant(s) {grants}")
        self.assertEqual(audit.hits, [], "nothing under the canary was read, listed or changed")
        canary.assert_untouched(self)

    def test_an_ordinary_dependency_root_keeps_its_exact_grant(self):
        want = [f'(allow process-exec* (subpath "{self.tree}/node_modules"))']
        with self.subTest("no node_modules yet"):
            self.assertEqual(self.exec_grants(), want)
        with self.subTest("a real directory with in-tree links and an external link inside it"):
            nm = self.node_modules
            (nm / ".bin").mkdir(parents=True)
            (nm / "tool").mkdir()
            (nm / "tool" / "cli.js").write_text("#!/usr/bin/env node\n")
            os.symlink("../tool/cli.js", nm / ".bin" / "tool")
            (self.lay.repo / "packages" / "pkg").mkdir(parents=True)
            (nm / "@scope").mkdir()
            os.symlink("../../packages/pkg", nm / "@scope" / "pkg")
            os.symlink("/usr/bin/true", nm / "ext")
            self.assertEqual(self.exec_grants(), want, "links inside are never resolved")
        with self.subTest("a link to a directory inside the working copy"):
            shutil.rmtree(self.node_modules)
            (self.lay.repo / "deps").mkdir()
            os.symlink("deps", self.node_modules)
            self.assertEqual(
                self.exec_grants(), [f'(allow process-exec* (subpath "{self.tree}/deps"))']
            )


# ------------------------------ correction r1: judge qualification
FAKE_DEFAULT_HELP = {
    "--max-ai-credits",
    "--output-format",
    "--usage-output-file",
    "--max-autopilot-continues",
}
HELP_LINE = {
    "-p": "  -p, --prompt <text>         the prompt",
    "-C": "  -C <directory>              working directory",
}


class JudgeQualificationTests(Base):
    """The judge gets the same pre-launch qualification as a candidate: pinned binary, version,
    help, role shape, builtin skills disabled. It also shows in the kernel that the bundle is
    read-only and the operator side is out of reach. No task, no credential, no network is
    involved."""

    def setUp(self):
        super().setUp()
        self.rig = Rig(self)
        self.addCleanup(mock.patch.stopall)

    def flags(self, spec) -> list[str]:
        lay = ae.make_layout("judge")
        try:
            argv = ae.build_launch(spec, lay, 9, "x" * 40, 20.0)["argv"]
        finally:
            lay.remove()
        return sorted({a.split("=", 1)[0] for a in argv if a.startswith("-")})

    def judge(self, scenario=None, *, complete_help=True, version="1.0.115-7", **kw):
        probe_spec = self.rig.spec(self.rig.write_fake({}), role="judge")
        extra = (
            [
                HELP_LINE.get(f, f"  {f} <value>        described")
                for f in self.flags(probe_spec)
                if f not in FAKE_DEFAULT_HELP
            ]
            if complete_help
            else []
        )
        fake = self.rig.write_fake({"steps": [], "help_extra": extra, **(scenario or {})})
        spec = self.rig.spec(
            fake,
            role="judge",
            cli_pin={"sha256": common.sha256_file(fake), "version": version},
            **kw,
        )
        lay = ae.make_layout("judge")
        self.addCleanup(lay.remove)
        return spec, lay

    def refused(self, spec, lay, **kw) -> "ae.EntryRefusal":
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.qualify_judge(spec, lay, **kw)
        return cm.exception

    def test_a_complete_record_is_made_without_any_task_credential_or_network(self):
        spec, lay = self.judge()
        rec = ae.qualify_judge(spec, lay, strict=False)
        self.assertEqual(
            (rec["schema"], rec["qualified"], rec["strict"]),
            ("adopter-judge-qualification/1", True, False),
        )
        self.assertEqual(rec["network_rules"], [])
        self.assertIs(rec["no_task_no_credential_no_network"], True)
        self.assertEqual(rec["credential_env_keys"], [])
        self.assertTrue(rec["wrapper_invocations"])
        for inv in rec["wrapper_invocations"]:
            self.assertEqual(inv["verdict"], "accepted")
            self.assertNotIn("-p", inv["argv"])
            self.assertNotIn("--prompt", inv["argv"])
        self.assertEqual(rec["cli"]["sha256"], common.sha256_file(Path(spec.cli)))
        self.assertEqual(rec["cli"]["version_output"], "1.0.115-7")
        self.assertEqual(rec["help"]["flags_missing"], [])
        self.assertEqual(sorted(rec["help"]["flags_required"]), self.flags(spec))
        self.assertEqual(self.rig.events, [], "no credential is ever consulted")
        self.assertEqual(self.rig.claims(), [])

    def test_strict_qualification_passes_with_the_pinned_version_and_every_required_flag(self):
        spec, lay = self.judge()
        rec = ae.qualify_judge(spec, lay, strict=True)
        self.assertEqual(rec["pin_checks"], {"version_matches_pin": True, "flags_missing": []})
        self.assertIs(rec["qualified"], True)

    def test_strict_refuses_a_required_flag_the_help_does_not_list(self):
        spec, lay = self.judge(complete_help=False)
        e = self.refused(spec, lay, strict=True)
        self.assertEqual(e.gate, "judge-qualification")
        self.assertIn("--add-dir", str(e))
        spec2, lay2 = self.judge(complete_help=False)
        rec = ae.qualify_judge(spec2, lay2, strict=False)
        self.assertIn(
            "--add-dir",
            rec["help"]["flags_missing"],
            "outside strict mode the gap is recorded, not refused",
        )
        self.assertEqual(rec["pin_checks"]["flags_missing"], rec["help"]["flags_missing"])

    def test_strict_refuses_a_version_that_is_not_the_pinned_one(self):
        spec, lay = self.judge({"version": "9.9.9"})
        e = self.refused(spec, lay, strict=True)
        self.assertEqual(e.gate, "judge-qualification")
        self.assertIn("version", str(e))
        spec2, lay2 = self.judge({"version": "9.9.9"})
        self.assertEqual(
            ae.qualify_judge(spec2, lay2, strict=False)["pin_checks"]["version_matches_pin"], False
        )

    def test_the_kernel_shows_a_read_only_bundle_and_an_unreachable_operator_side(self):
        spec, lay = self.judge()
        before = common.digest_of_digest(common.tree_digest(Path(spec.bundle), skip_dirs=()))
        rec = ae.qualify_judge(spec, lay, strict=False)
        k = rec["kernel"]
        self.assertEqual(
            {n: (p["ok"], p["exit"] == 0) for n, p in k.items() if n.endswith("_control")},
            {"bundle_read_control": (True, True), "scratch_write_control": (True, True)},
        )
        for name in ("bundle_write", "operator_read", "operator_write"):
            self.assertIs(k[name]["denied"], True, (name, k[name]))
            self.assertNotEqual(k[name]["exit"], 0, name)
        self.assertEqual(k["out_write"]["skipped"], "the out directory does not exist yet")
        self.assertEqual(
            common.digest_of_digest(common.tree_digest(Path(spec.bundle), skip_dirs=())),
            before,
            "the bundle is unchanged",
        )
        self.assertEqual([p.name for p in Path(spec.bundle).iterdir()], ["evidence.txt"])
        self.assertEqual(rec["bundle"]["digest_before"], rec["bundle"]["digest_after"])

    def test_the_out_directory_is_probed_when_it_exists(self):
        spec, lay = self.judge()
        Path(spec.out).mkdir(parents=True)
        rec = ae.qualify_judge(spec, lay, strict=False)
        self.assertIs(rec["kernel"]["out_write"]["denied"], True, rec["kernel"]["out_write"])
        self.assertEqual(list(Path(spec.out).iterdir()), [])

    def widen(self, rule):
        orig = ae.build_profile

        def patched(spec, lay, port, plan, **kw):
            return orig(spec, lay, port, plan, **kw) + "\n" + rule(spec, lay) + "\n"

        return mock.patch.object(ae, "build_profile", side_effect=patched)

    def test_a_profile_that_leaves_the_bundle_writable_is_refused_and_the_probe_file_is_removed(
        self,
    ):
        spec, lay = self.judge()
        with self.widen(lambda s, lay_: f"(allow file-write* (subpath {seatbelt_q(s.bundle)}))"):
            e = self.refused(spec, lay, strict=False)
        self.assertEqual(e.gate, "judge-qualification")
        self.assertIn("bundle", str(e))
        self.assertEqual(
            [p.name for p in Path(spec.bundle).iterdir()],
            ["evidence.txt"],
            "the probe file was removed from the bundle",
        )

    def test_a_profile_that_lets_the_judge_read_the_operator_side_is_refused(self):
        spec, lay = self.judge()
        with self.widen(lambda s, lay_: f"(allow file-read* (subpath {seatbelt_q(lay_.op)}))"):
            e = self.refused(spec, lay, strict=False)
        self.assertEqual(e.gate, "judge-qualification")
        self.assertIn("operator", str(e))

    def test_a_denied_write_probe_needs_a_permission_error_and_not_a_missing_path(self):
        spec, lay = self.judge()
        sb = lay.op / "unit.sb"
        sb.write_text(ae.build_profile(spec, lay, None, None))
        missing = ae._write_probe(sb, Path("/v3p-no-such-dir-for-the-probe/x"), lay.repo)
        self.assertEqual(
            (missing["created"], missing["denied"]),
            (False, False),
            "a missing directory is not a denial",
        )
        real = ae._write_probe(sb, Path(spec.bundle) / ".v3p-write-probe-unit", lay.repo)
        self.assertEqual((real["created"], real["denied"]), (False, True), real)
        self.assertIn("not permitted", real["stderr"].lower())

    def test_a_relative_out_directory_is_probed_by_its_real_path_so_a_widened_profile_is_refused(
        self,
    ):
        spec, lay = self.judge()
        Path(spec.out).mkdir(parents=True)
        real = Path(spec.out).resolve()
        here = os.getcwd()
        os.chdir(
            self.rig.tmp
        )  # `out` now names a directory that does not exist under the sandbox's working directory
        self.addCleanup(os.chdir, here)
        spec.out = Path("out")
        with self.widen(lambda s, lay_: f"(allow file-write* (subpath {seatbelt_q(real)}))"):
            e = self.refused(spec, lay, strict=False)
        self.assertEqual(e.gate, "judge-qualification")
        self.assertIn("receipt output directory", str(e))
        self.assertEqual(list(real.iterdir()), [], "the probe file was removed")

    def test_a_relative_out_directory_is_probed_by_its_real_path_and_shows_a_real_denial(self):
        spec, lay = self.judge()
        Path(spec.out).mkdir(parents=True)
        here = os.getcwd()
        os.chdir(self.rig.tmp)
        self.addCleanup(os.chdir, here)
        spec.out = Path("out")
        k = ae.qualify_judge(spec, lay, strict=False)["kernel"]["out_write"]
        self.assertIs(k["denied"], True, k)
        self.assertIn(
            "not permitted",
            k["stderr"].lower(),
            "the denial came from the profile, not from a path that does not resolve",
        )

    def test_a_relative_bundle_path_is_refused_because_the_cli_resolves_it_in_its_own_directory(
        self,
    ):
        spec, lay = self.judge()
        spec.bundle = Path(os.path.relpath(spec.bundle))
        e = self.refused(spec, lay, strict=False)
        self.assertEqual(e.gate, "bundle")
        self.assertIn("absolute", str(e))

    def test_the_probe_judge_subcommand_resolves_a_relative_bundle_and_out_path(self):
        spec, _lay = self.judge()
        out = self.rig.tmp / "rel.json"
        boom = mock.Mock(side_effect=AssertionError("a credential was looked up"))
        with (
            mock.patch.object(ae, "real_credentials", boom),
            mock.patch.object(px, "GhAuthToken", boom),
            mock.patch.object(d, "PIN_CLI", spec.cli_pin),
        ):
            with contextlib.redirect_stdout(io.StringIO()):
                rc = ae.main(
                    [
                        "probe-judge",
                        "--bundle",
                        os.path.relpath(spec.bundle),
                        "--out",
                        os.path.relpath(out),
                        "--cli",
                        str(spec.cli),
                    ]
                )
        self.assertEqual(rc, 0)
        self.assertTrue(json.loads(out.read_text())["qualification"]["qualified"])

    def test_a_real_judge_spec_carries_the_bundle_as_an_absolute_path(self):
        pre = {"judge": {"model": "m", "reasoning_effort": "high", "max_autopilot_continues": 3}}
        args = mock.Mock(
            out="o", cli=None, retain=None, expected_login="someone", bundle="rel/bundle"
        )
        spec = ae._real_spec("judge", args, pre, "0" * 64, 0.0, "the preregistered prompt")
        self.assertTrue(Path(spec.bundle).is_absolute(), spec.bundle)
        self.assertEqual(Path(spec.bundle), Path("rel/bundle").resolve())

    def test_a_judge_that_could_write_the_out_directory_is_refused(self):
        spec, lay = self.judge()
        Path(spec.out).mkdir(parents=True)
        with self.widen(lambda s, lay_: f"(allow file-write* (subpath {seatbelt_q(s.out)}))"):
            e = self.refused(spec, lay, strict=False)
        self.assertEqual(e.gate, "judge-qualification")
        self.assertEqual(
            list(Path(spec.out).iterdir()), [], "the probe file was removed from the out directory"
        )

    def test_the_role_shape_is_recorded_and_a_judge_that_may_do_more_than_read_is_refused(self):
        spec, lay = self.judge()
        shape = ae.qualify_judge(spec, lay, strict=False)["role_shape"]
        self.assertEqual(
            (shape["allow_tools"], shape["deny_tools"], shape["plugin_dir"], shape["add_dir"]),
            (["read"], ["write", "shell", "memory"], False, str(spec.bundle)),
        )
        self.assertEqual(
            shape["exec_beyond_shell_node_and_cli"],
            [],
            "no python, git, env or mkfifo for the judge",
        )
        orig = ae.build_launch

        def wider(*a, **kw):
            out = orig(*a, **kw)
            out["argv"].append("--allow-tool=write")
            return out

        spec2, lay2 = self.judge()
        with mock.patch.object(ae, "build_launch", side_effect=wider):
            e = self.refused(spec2, lay2, strict=False)
        self.assertEqual(e.gate, "judge-qualification")
        self.assertIn("allow", str(e))

    def test_a_judge_profile_with_extra_exec_is_refused(self):
        spec, lay = self.judge()
        with self.widen(
            lambda s, lay_: '(allow file-read* process-exec* (literal "/usr/bin/env"))'
        ):
            e = self.refused(spec, lay, strict=False)
        self.assertEqual(e.gate, "judge-qualification")
        self.assertIn("/usr/bin/env", str(e))

    def test_builtin_skills_are_disabled_in_the_judge_home_before_launch(self):
        spec, lay = self.judge()
        rec = ae.qualify_judge(spec, lay, strict=False)
        self.assertEqual(
            sorted(rec["builtin_skills_disabled"]["state_after"]), sorted(cp.BUILTIN_SKILLS)
        )
        self.assertTrue(
            all(v == "disabled" for v in rec["builtin_skills_disabled"]["state_after"].values()),
            rec["builtin_skills_disabled"],
        )
        self.assertEqual(rec["skills"]["enabled_after"], [])
        self.assertIs(rec["skills"]["verified"], True)

    def test_an_enabled_skill_the_judge_would_load_is_refused(self):
        spec, lay = self.judge({"rogue_skill": "rogue-personal-skill"})
        e = self.refused(spec, lay, strict=False)
        self.assertEqual(e.gate, "profile-pin")
        self.assertIn("rogue-personal-skill", str(e))

    def test_a_bundle_with_a_fifo_is_refused_before_anything_reads_it(self):
        spec, lay = self.judge()
        os.mkfifo(Path(spec.bundle) / "trap.fifo")
        e = self.refused(spec, lay, strict=False)
        self.assertEqual(e.gate, "bundle")
        self.assertIn("trap.fifo", str(e))

    def test_a_missing_bundle_is_refused(self):
        spec, lay = self.judge()
        shutil.rmtree(spec.bundle)
        self.assertEqual(self.refused(spec, lay, strict=False).gate, "bundle")

    def test_the_run_stage_qualifies_the_judge_before_the_claim_and_before_credentials(self):
        rec = self.rig.run({"steps": [{"op": "post", "count": 1}]}, role="judge")
        seq = rec["sequence"]
        self.assertIn("judge-qualification", seq)
        self.assertLess(seq.index("judge-qualification"), seq.index("claim"))
        self.assertLess(seq.index("claim"), seq.index("credentials"))
        q = rec["discovery"]["qualification"]
        self.assertEqual(
            (q["schema"], q["qualified"], q["strict"]),
            ("adopter-judge-qualification/1", True, False),
        )
        self.assertEqual(
            self.rig.events[0][1],
            ["offline-control-judge-judge.claim"],
            "the claim exists only when credentials are first consulted",
        )

    def test_a_failed_judge_qualification_refuses_before_any_claim_or_credential(self):
        fake = self.rig.write_fake({"steps": [], "rogue_skill": "rogue-personal-skill"})
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.run_role(self.rig.spec(fake, role="judge"), credentials=self.rig.credentials)
        self.assertEqual(cm.exception.gate, "profile-pin")
        self.assertEqual((self.rig.events, self.rig.claims()), ([], []))

    def test_probe_judge_writes_a_provider_free_record_and_leaves_nothing_behind(self):
        spec, _lay = self.judge()
        out = self.rig.tmp / "probe-judge.json"
        rec = ae.probe_judge(
            cli=Path(spec.cli), cli_pin=spec.cli_pin, bundle=Path(spec.bundle), out=out
        )
        self.assertEqual(json.loads(out.read_text())["qualification"]["qualified"], True)
        self.assertEqual((rec["mode"], rec["role"]), ("probe-judge", "judge"))
        self.assertIs(rec["qualification"]["no_task_no_credential_no_network"], True)
        self.assertEqual(
            rec["entry_module"],
            {
                "path": "experiments/v3-poc/adopter_execution.py",
                "sha256": common.sha256_file(Path(ae.__file__)),
            },
        )
        self.assertEqual(rec["processes_left_by_probe"], 0)
        self.assertEqual(self.rig.events, [])

    def test_probe_judge_refuses_a_cli_that_is_not_the_pinned_binary_and_records_it(self):
        spec, _lay = self.judge()
        out = self.rig.tmp / "probe-judge-refused.json"
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.probe_judge(
                cli=Path(spec.cli),
                cli_pin={"sha256": "0" * 64, "version": "x"},
                bundle=Path(spec.bundle),
                out=out,
            )
        self.assertEqual(cm.exception.gate, "cli-identity")

    def test_the_probe_judge_subcommand_is_wired_and_never_looks_up_a_credential(self):
        spec, _lay = self.judge()
        out = self.rig.tmp / "wired.json"
        boom = mock.Mock(side_effect=AssertionError("a credential was looked up"))
        with (
            mock.patch.object(ae, "real_credentials", boom),
            mock.patch.object(px, "GhAuthToken", boom),
            mock.patch.object(d, "PIN_CLI", spec.cli_pin),
        ):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = ae.main(
                    [
                        "probe-judge",
                        "--bundle",
                        str(spec.bundle),
                        "--out",
                        str(out),
                        "--cli",
                        str(spec.cli),
                    ]
                )
        self.assertEqual(rc, 0, buf.getvalue())
        self.assertEqual(json.loads(buf.getvalue())["status"], "probed")
        self.assertEqual(json.loads(out.read_text())["qualification"]["qualified"], True)
        boom.assert_not_called()


def seatbelt_q(p) -> str:
    return '"' + os.path.realpath(str(p)).replace("\\", "\\\\").replace('"', '\\"') + '"'


if __name__ == "__main__":
    unittest.main()
