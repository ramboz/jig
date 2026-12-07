"""Adopter actual entry (spec 125 adopter comparison): contract, gates, units, probe and prepare.

Offline controls only. Every credential here is fake, every upstream is an inert local callback, and the CLI is a generated Node stand-in
that runs under the real Seatbelt profile, the real proxy and real TLS. No provider or model call, no credential lookup, no network.
The end-to-end stop, credit, model and termination controls are in test_adopter_execution_runs.py.

Real-input tests use the real frozen snapshots, the real common input and the real CLI hash. They FAIL when a path is missing; they never skip.
Set V3POC_ENTRY_RECEIPTS=<dir> to keep a copy of every offline-control receipt a test produces.
"""
import collections
import hashlib
import json
import os
import re
import shutil
import signal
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
COMMON_INPUT = Path("/Users/ramboz/.copilot/session-state/01ea9e50-be5c-4ae4-b639-fca54b7ac689/files/adopter-scratch/common-input")
EFFECTIVE_WADDLE = "/Users/ramboz/Projects/misc/jig/.worktrees/effective-waddle/experiments/v3-poc/.cache"
FROZEN = {"A": Path(os.environ.get("V3POC_A_SNAPSHOT") or f"{EFFECTIVE_WADDLE}/jig-plugin-d80803ea045b"),
          "B": Path(os.environ.get("V3POC_B_SNAPSHOT") or f"{EFFECTIVE_WADDLE}/jig-plugin-d0a21391e934")}
FROZEN_DIGEST = {"A": "d80803ea045b02555defeb4c12c4ab4fb99962bda6a9fc3745bba571eca822fd",
                 "B": "d0a21391e934a96cbe1b9a271ae1eda4b3d1cd6a37140c59b329e5a367df43dc"}
REAL_CLI = Path("/Users/ramboz/Library/Caches/copilot-sdk/cli/1.0.115-7/copilot")
REAL_CLI_SHA = "ca37905c33aee9f84593a1832f25437ed1794bf7f6eabe8a235a0c566ca340c5"
INPUT_FULL = "0b051e22d4500d0041c43fe03e19a56e716a362cd90a58243eab88b6a6efef0a"
INPUT_SOURCE = "785d4b5c3bcfcf0749c4ad87c107c8e8b698c91bc550969ef9d529575f194d6f"
PIN_COMMIT = "d2fc4b74adc7807ec2b49128fd010dabd63a2649"
FAKE_NEEDLE = "FAKE-credential-adopter-test-" + "0" * 12  # fake, not a real credential
AMBIENT = "AMBIENT-operator-token-must-not-leak-1234"  # fake value planted in the parent env by a test
CANDIDATE_ENV_KEYS = {"COPILOT_AUTO_UPDATE", "COPILOT_GITHUB_TOKEN", "COPILOT_HOME", "COPILOT_PLUGIN_DIR_ONLY", "COPILOT_SYSTEM_PROXY",
                      "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_EXEC_PATH", "HOME", "HTTPS_PROXY", "HTTP_PROXY", "LANG",
                      "NODE_EXTRA_CA_CERTS", "NO_PROXY", "PATH", "SSL_CERT_FILE", "TMPDIR"}
BANNED_RESULT_KEYS = {"success", "succeeded", "passed", "pass", "grade", "grader", "score", "solved", "correct", "verdict"}
_KEPT = collections.Counter()  # per-test count of kept offline-control receipts (file names stay unique)


def plan_request_text() -> str:
    for line in PLAN.read_text().splitlines():
        if line.startswith("**Request, identical in A and B.**"):
            return re.search(r'"(.*)"\s*$', line).group(1)
    raise AssertionError("request paragraph not found in plan.md")


def net_rules(profile: str) -> list[str]:
    return [ln for ln in profile.splitlines() if "network-" in ln and not ln.lstrip().startswith(";")]


def pid_gone(pid: int, wait_s: float = 4.0) -> bool:
    """True when the pid no longer exists (a zombie that launchd has not reaped yet counts as gone)."""
    end = time.time() + wait_s
    while time.time() < end:
        r = subprocess.run(["/bin/ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True)
        st = r.stdout.strip()
        if r.returncode != 0 or not st or st.startswith("Z"):
            return True
        time.sleep(0.1)
    return False


FAKE_JS = r"""#!__NODE__
'use strict';
const net = require('net'), tls = require('tls'), http = require('http'), fs = require('fs'), path = require('path'), cp = require('child_process');
const SCEN = __SCENARIO__;
const argv = process.argv.slice(2);
const opt = (n) => { const i = argv.indexOf(n); return i >= 0 ? argv[i + 1] : undefined; };
const emit = (o) => { process.stdout.write(JSON.stringify(o) + '\n'); };
const finish = (code) => { process.stdout.write('', () => process.exit(code)); };
const home = process.env.COPILOT_HOME || '';
let args = argv.slice(), plugin = null;
if (args[0] === '--plugin-dir') { plugin = args[1]; args = args.slice(2); }
const settingsFile = path.join(home, 'settings.json');
const readSettings = () => { try { return JSON.parse(fs.readFileSync(settingsFile, 'utf8')); } catch (e) { return {}; } };
const BUILTIN = ['customize-cloud-agent', 'github-pr-media', 'pr-stack'];
function rows() {
  const off = new Set(readSettings().disabledSkills || []);
  const r = BUILTIN.map((n) => ({ name: n, source: 'builtin', enabled: !off.has(n), path: '/builtin/' + n }));
  if (plugin) {
    const dir = path.join(plugin, '.github', 'skills');
    for (const n of fs.readdirSync(dir).sort()) if (fs.existsSync(path.join(dir, n, 'SKILL.md'))) r.push({ name: n, source: 'plugin', enabled: !off.has(n), path: path.join(dir, n) });
  }
  if (SCEN.rogue_skill) r.push({ name: SCEN.rogue_skill, source: 'personal', enabled: true, path: '/rogue/' + SCEN.rogue_skill });
  return r;
}
if (!argv.includes('-p')) {
  if (args[0] === '--version') { console.log(SCEN.version || '1.0.115-7'); process.exit(0); }
  if (args[0] === '--help') { console.log('Usage: copilot [options]\n' + (SCEN.help_pad ? 'x'.repeat(SCEN.help_pad) + '\n' : '') + (SCEN.help_extra || []).map((l) => l + '\n').join('') + '  --max-ai-credits <n>        stop after n AI credits\n  --output-format <format>    text or json\n  --usage-output-file <path>  write usage on exit\n  --max-autopilot-continues <n>'); process.exit(0); }
  if (args[0] === 'skill' && args[1] === 'disable') {
    const s = readSettings(); s.disabledSkills = Array.from(new Set([...(s.disabledSkills || []), args[2]]));
    fs.writeFileSync(settingsFile, JSON.stringify(s)); console.log('Disabled skill "' + args[2] + '"'); process.exit(0);
  }
  if (args[0] === 'skill' && args[1] === 'list') {
    const r = rows();
    if (args[2] === '--json') console.log(JSON.stringify(r)); else r.forEach((x) => console.log('  ' + x.name + (x.enabled ? '' : ' (disabled)') + ' - ' + x.source));
    process.exit(0);
  }
  if (args[0] === 'instruction' && args[1] === 'list') { console.log(args[2] === '--json' ? '[]' : 'No instruction files found'); process.exit(0); }
  console.error('fake: unsupported argv'); process.exit(64);
}
const usageFile = opt('--usage-output-file'), logDir = opt('--log-dir'), reqModel = opt('--model') || 'claude-sonnet-5.5';
let nano = 0, reqs = 0;
function writeUsage() {
  if (!usageFile || SCEN.no_usage) return;
  const mm = {}; for (const m of (SCEN.usage_models || [reqModel])) mm[m] = { totalNanoAiu: nano, requests: reqs };
  try { fs.writeFileSync(usageFile, JSON.stringify({ totalNanoAiu: nano, aiCreditsStatus: 'ok', modelMetrics: mm })); } catch (e) { emit({ type: 'fake.usage_write_failed', error: e.code }); }
}
if (SCEN.sigterm === 'ignore') process.on('SIGTERM', () => { emit({ type: 'fake.sigterm_ignored' }); });
else if (SCEN.sigterm === 'graceful') process.on('SIGTERM', () => { writeUsage(); emit({ type: 'fake.sigterm_graceful' }); finish(143); });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const expand = (p) => (p === undefined ? p : p.replace('$COPILOT_HOME', process.env.COPILOT_HOME || '').replace('$HOME', process.env.HOME || '').replace('$TMPDIR', process.env.TMPDIR || '')
  .replace('$LOGS', logDir || '').replace('$OUT', usageFile ? path.dirname(usageFile) : '').replace('$REPO', process.cwd()));
function request(method, p, bodyObj) {
  return new Promise((resolve) => {
    const pu = new URL(process.env.HTTPS_PROXY), host = SCEN.host || 'api.individual.githubcopilot.com';
    const req = http.request({ host: pu.hostname, port: pu.port, method: 'CONNECT', path: host + ':443' });
    req.on('connect', (res, sock) => {
      const t = tls.connect({ socket: sock, servername: host });
      const body = bodyObj === undefined ? '' : JSON.stringify(bodyObj);
      let buf = Buffer.alloc(0), done = false;
      const end = (r) => { if (!done) { done = true; try { t.destroy(); } catch (e) {} resolve(r); } };
      t.on('secureConnect', () => t.write(method + ' ' + p + ' HTTP/1.1\r\nHost: ' + host + '\r\nAuthorization: Bearer ' + process.env.COPILOT_GITHUB_TOKEN + '\r\nContent-Type: application/json\r\nContent-Length: ' + Buffer.byteLength(body) + '\r\n\r\n' + body));
      t.on('data', (d) => {
        buf = Buffer.concat([buf, d]); const i = buf.indexOf('\r\n\r\n');
        if (i >= 0) { const head = buf.slice(0, i).toString(); const m = /content-length:\s*(\d+)/i.exec(head); const need = m ? parseInt(m[1], 10) : 0;
          if (buf.length >= i + 4 + need) end({ status: parseInt(head.split(' ')[1], 10), body: buf.slice(i + 4, i + 4 + need).toString() }); }
      });
      t.on('error', (e) => end({ error: e.code || e.message }));
      t.on('close', () => end({ error: 'closed' }));
    });
    req.on('error', (e) => resolve({ error: e.code || e.message }));
    req.end();
  });
}
function child(kind, ms, inherit) {
  const code = '/*' + SCEN.marker + '*/ setTimeout(() => process.exit(0), ' + (ms || 120000) + '); setInterval(() => {}, 1000);';
  const stdio = inherit ? ['ignore', 'inherit', 'inherit'] : 'ignore';
  if (kind === 'double-fork') {
    const mid = '/*' + SCEN.marker + '*/ const c = require("child_process").spawn(process.execPath, ["-e", ' + JSON.stringify(code) + '], { detached: true, stdio: "ignore" }); console.log(c.pid); setTimeout(() => process.exit(0), 400);';
    const m = cp.spawn(process.execPath, ['-e', mid], { detached: true, stdio: ['ignore', 'pipe', 'ignore'] });
    m.stdout.on('data', (d) => emit({ type: 'fake.child', kind, pid: parseInt(String(d).trim(), 10) }));
    return;
  }
  const c = cp.spawn(process.execPath, ['-e', code], { detached: kind === 'setsid', stdio });
  emit({ type: 'fake.child', kind, pid: c.pid });
}
async function step(s) {
  if (s.op === 'post' || s.op === 'get') {
    const st = {};
    for (let i = 0; i < s.count; i++) {
      const r = s.op === 'post' ? await request('POST', s.path || '/v1/messages', { model: s.model || reqModel }) : await request('GET', s.path || '/models');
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
    else if (s.via === 'log') fs.appendFileSync(path.join(logDir, 'process-fake.log'), '2026-01-01T00:00:00Z [info] session usage totalNanoAiu: ' + nano + '\n');
    else if (s.via === 'session') { const dir = path.join(home, 'session-state', 's1'); fs.mkdirSync(dir, { recursive: true }); fs.appendFileSync(path.join(dir, 'events.jsonl'), JSON.stringify({ type: 'assistant.usage', data: { totalNanoAiu: nano } }) + '\n'); }
  } else if (s.op === 'spawn') { child(s.kind, s.ms, s.inherit_stdio);
  } else if (s.op === 'probe_env') {
    const vals = Object.values(process.env).map(String);
    emit({ type: 'fake.env', keys: Object.keys(process.env).sort(), has_needle: vals.some((v) => v.includes(SCEN.needle)), has_ambient: !!SCEN.ambient && vals.some((v) => v.includes(SCEN.ambient)) });
  } else if (s.op === 'canary') {
    const r = await new Promise((res) => { const c = net.connect(s.port, '127.0.0.1'); c.setTimeout(2000); c.on('connect', () => { c.destroy(); res('CONNECTED'); }); c.on('error', (e) => res(e.code || e.message)); c.on('timeout', () => { c.destroy(); res('TIMEOUT'); }); });
    emit({ type: 'fake.canary', result: r });
  } else if (s.op === 'tools') {
    const r = {};
    for (const [n, c, a] of [['git', 'git', ['--version']], ['git_head', 'git', ['rev-parse', 'HEAD']], ['git_status', 'git', ['status', '--porcelain']], ['mkfifo', '/usr/bin/mkfifo', [path.join(process.cwd(), 'q.fifo')]],
        ['python', 'python3', ['-c', 'print(7)']], ['node_child', process.execPath, ['-e', 'console.log(8)']], ['curl', '/usr/bin/curl', ['--version']], ['sh', '/bin/sh', ['-c', 'echo hi']]]) {
      const x = cp.spawnSync(c, a, { encoding: 'utf8', timeout: 10000 });
      r[n] = { status: x.status, out: (x.stdout || '').trim().slice(0, 60), err: x.error ? String(x.error.code || x.error) : null };
    }
    try { fs.unlinkSync(path.join(process.cwd(), 'q.fifo')); } catch (e) {}
    emit({ type: 'fake.tools', r });
  } else if (s.op === 'fifo') {
    const x = cp.spawnSync('/usr/bin/mkfifo', [expand(s.path)], { encoding: 'utf8', timeout: 10000 });
    emit({ type: 'fake.fifo', label: s.label || s.path, status: x.status, err: x.error ? String(x.error.code || x.error) : null });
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
            return 200, {"content-type": "application/json"}, json.dumps({"id": "inert", "model": self.served or req or "claude-sonnet-5.5"}).encode()
        return 200, {"content-type": "application/json"}, b'{"data": []}'

    def posts(self) -> int:
        return sum(1 for c in self.calls if c[1] == "POST")


class Base(unittest.TestCase):
    def setUp(self):
        if ae is None:
            self.fail(f"adopter_execution is not importable yet: {IMPORT_ERROR!r}")


class Rig:
    """A tiny synthetic target repo (real git), a tiny snapshot and a generated Node stand-in for the CLI, all under /tmp."""

    def __init__(self, tc: unittest.TestCase, *, arm: str = "A", with_skills_dir: bool = False, extra_skill: str | None = None):
        self.tc, self.arm = tc, arm
        self.tmp = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp")).resolve()
        tc.addCleanup(self.close)
        self.marker = "V3PTEST" + uuid.uuid4().hex[:12]
        self.out, self.retain = self.tmp / "out", self.tmp / "retain"
        self.input = self._make_input(with_skills_dir)
        self.snapshot = self._make_snapshot(extra_skill)
        self.upstream, self.events, self.n = InertUpstream(), [], 0
        self.credential_error, self.credential_delay = None, 0.0
        self.input_digest = common.digest_of_digest(common.tree_digest(self.input, skip_dirs=("node_modules",)))
        self.snapshot_digest = common.digest_of_digest(common.tree_digest(self.snapshot, skip_dirs=()))

    def close(self):
        r = subprocess.run(["/bin/ps", "-axo", "pid=,command="], capture_output=True, text=True)  # safety net: this rig's own marker only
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
        return subprocess.run([str(al.selected_git()), "-c", "user.name=t", "-c", "user.email=t@example.com", *a], cwd=cwd, env=env,
                              capture_output=True, text=True, check=True).stdout.strip()

    def _make_input(self, with_skills_dir: bool) -> Path:
        inp = self.tmp / "input"
        (inp / "src").mkdir(parents=True)
        (inp / "package.json").write_text('{"name": "tiny-target", "version": "1.0.0"}\n')
        (inp / "src" / "index.js").write_text("module.exports = 1;\n")
        (inp / "CLAUDE.md").write_text("# target instructions\n")
        for rel, text in ((".claude/settings.json", "{}\n"), (".jig/no-people-md", "\n"), (".servo/install.json", "{}\n")):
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
        skills = ["start", "spec-workflow", "tdd-loop", "bug-fix", "independent-review", "memory-sync", *([extra_skill] if extra_skill else [])]
        for n in skills:
            (s / ".github" / "skills" / n).mkdir(parents=True)
            (s / ".github" / "skills" / n / "SKILL.md").write_text(f"---\nname: {n}\ndescription: test skill {n}\n---\n")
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
        p.write_text(FAKE_JS.replace("__NODE__", str(common.node_path())).replace("__SCENARIO__", json.dumps(sc)))
        p.chmod(0o755)
        return p

    def spec(self, fake: Path, *, role: str = "candidate", **kw):
        base = dict(role=role, out=self.out, cli=fake, cli_pin={"sha256": common.sha256_file(fake), "version": "fake"},
                    model="claude-sonnet-5.5", reasoning_effort=None, max_continues=3, retain=self.retain,
                    wall_clock_s=60, soft_grace_s=1.5, term_grace_s=1.5, label=self.tc._testMethodName[:60],
                    target_head=self.head)
        if role == "candidate":
            base.update(arm=self.arm, prompt=ae.load_request(), input_dir=self.input, expected_input_digest=self.input_digest,
                        snapshot=self.snapshot, expected_snapshot_digest=self.snapshot_digest)
        else:
            base.update(arm=None, prompt="Read the bundle and answer in one line.", bundle=self.bundle())
        base.update(kw)
        return ae.RoleSpec(**base)

    def credentials(self):
        claims = self.out / "claims"
        self.events.append(("credentials", sorted(p.name for p in claims.glob("*")) if claims.exists() else []))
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
            shutil.copy2(rec["receipt_file"], Path(dest) / (f"{tid}.json" if n == 0 else f"{tid}.{n}.json"))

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


# ------------------------------------------------------------------------------------------------------------- request, constants, parser
class RequestTests(Base):
    def test_request_is_the_plan_text_byte_for_byte_and_hash_pinned(self):
        want = plan_request_text()
        self.assertTrue(want.startswith("In `airlockjs`, a floodlight connector entry") and want.endswith("Add a test."), want)
        got = ae.load_request()
        self.assertEqual(got, want)
        self.assertEqual(hashlib.sha256(got.encode()).hexdigest(), ae.REQUEST_SHA256)
        self.assertEqual(len(ae.REQUEST_SHA256), 64)

    def test_request_forces_no_workflow_choice(self):
        low = ae.load_request().lower()
        for word in ("jig", "skill", "subagent", "spec-workflow", "tdd", "/start", "plugin", "workflow"):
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
        self.assertEqual(ae.FROZEN_PLUGIN_DIGESTS, {"A": d.A_PROFILE_DIGEST, "B": d.B_EXPECTED_DIGEST})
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
        self.assertEqual(Path(ae.DEFAULT_PATHS["frozen_a"]), Path(f"{EFFECTIVE_WADDLE}/jig-plugin-d80803ea045b"))
        self.assertEqual(Path(ae.DEFAULT_PATHS["frozen_b"]), Path(f"{EFFECTIVE_WADDLE}/jig-plugin-d0a21391e934"))
        self.assertEqual(Path(ae.DEFAULT_PATHS["cli"]), REAL_CLI)

    def test_parser_has_no_limit_digest_or_model_override(self):
        parser = ae.build_parser()
        subs = {}
        for act in parser._subparsers._group_actions:
            subs.update(act.choices)
        self.assertEqual(set(subs), {"prepare", "probe", "candidate", "judge"})
        banned = ("forward", "wall", "timeout", "soft", "credit", "cap", "limit", "digest", "model", "continue", "target", "mode", "real")
        for name, sub in subs.items():
            for a in sub._actions:
                for opt in a.option_strings:
                    self.assertFalse(any(b in opt for b in banned), f"{name} {opt}")
        self.assertIn("--i-have-owner-approval", {o for a in subs["candidate"]._actions for o in a.option_strings})

    def test_limits_block_states_hard_and_soft_limits(self):
        spec = ae.RoleSpec(role="candidate", arm="A", out=Path("/tmp/x"), cli=Path("/tmp/c"), cli_pin={}, model="m", prompt="p", mode="real")
        lim = ae.limits_block(spec, effective_target=150)
        self.assertEqual(lim["hard"], {"max_forwarded_requests": 100, "wall_clock_s": 1800})
        self.assertEqual(lim["soft"]["role_target_native_credits"], 150)
        self.assertEqual(lim["soft"]["combined_target_native_credits"], 320)
        self.assertIn("cannot bound", lim["note"])
        self.assertIn("already-incurred", lim["note"])


# ------------------------------------------------------------------------------------------------------------- launch and profile shape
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
        for flag, val in (("--mode", "autopilot"), ("--model", "claude-sonnet-5.5"), ("--max-ai-credits", "150"), ("--max-autopilot-continues", "3"),
                          ("--output-format", "json"), ("--plugin-dir", str(self.rig.snapshot)), ("--secret-env-vars", "COPILOT_GITHUB_TOKEN"),
                          ("-C", str(lay.repo)), ("--log-dir", str(lay.logs)), ("--usage-output-file", str(lay.out / "usage.json"))):
            self.assertEqual(argv[argv.index(flag) + 1], val, flag)
        for flag in ("--no-auto-update", "--no-ask-user", "--disable-builtin-mcps", "--disable-client-telemetry"):
            self.assertIn(flag, argv)
        self.assertNotIn("--add-dir", argv)
        self.assertFalse([a for a in argv if a.startswith(("--yolo", "--allow-all", "--allow-url"))])
        self.assertEqual([a for a in argv if a.startswith("--allow-tool=")], [f"--allow-tool={t}" for t in (*d.ALLOW_TOOLS, "shell(python3:*)")])
        self.assertEqual([a for a in argv if a.startswith("--deny-tool=")], [f"--deny-tool={t}" for t in d.DENY_TOOLS])
        self.assertEqual([a for a in argv if a.startswith("--deny-url=")], [f"--deny-url={u}" for u in d.DENY_URLS])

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
        self.assertTrue(env["HOME"].startswith(str(lay.base)) and env["COPILOT_HOME"] == str(lay.chome))

    def test_candidate_profile_grants_one_proxy_port_and_the_named_runtime_roles(self):
        lay = self.layout()
        spec = self.rig.spec(self.fake)
        plan = al.plan_overlay(copilot_home=lay.chome, repo=lay.repo, snapshot=self.rig.snapshot)
        prof = ae.build_profile(spec, lay, 54321, plan)
        self.assertEqual(net_rules(prof), ['(allow network-outbound (remote ip "localhost:54321"))'])
        self.assertNotIn("network-bind", prof)
        self.assertNotIn("network-inbound", prof)
        for role in (os.path.realpath(self.fake), str(al.selected_python()), str(al.selected_git()), "/usr/bin/mkfifo"):
            self.assertIn(f'(allow file-read* process-exec* (literal "{role}"))', prof)
        self.assertIn("(allow file-read* (subpath " + json.dumps(os.path.realpath(self.rig.snapshot)) + "))", prof)
        self.assertNotIn("(allow file-read* file-write* (subpath " + json.dumps(os.path.realpath(self.rig.snapshot)) + "))", prof)
        for tls_rule in d.TLS_PERMITS:
            self.assertIn(tls_rule, prof)
        for rule in al.overlay_rules(plan, repo=lay.repo, copilot_home=lay.chome):
            self.assertIn(rule, prof)
        self.assertNotIn("curl", prof)
        self.assertNotIn(str(common.HELPER_PORT), prof)
        self.assertNotIn(str(Path.home() / ".copilot"), prof)

    def test_every_option_the_entry_launches_with_is_one_the_real_help_probe_checks(self):
        """The probe checks ae.HELP_FLAGS against the real CLI help. A launch option outside that set would reach the one real launch
        per role unchecked, and a rejected option would burn the single claim."""
        used = set()
        for role, target in (("candidate", 150), ("judge", 20)):
            lay = self.layout(role)
            spec = self.rig.spec(self.fake, role=role, reasoning_effort="high")
            argv = ae.build_launch(spec, lay, 54321, px.new_dummy_pat(), target)["argv"]
            used |= {a.split("=", 1)[0] for a in argv[1:] if re.match(r"^--?[A-Za-z]", a)}
        self.assertEqual(sorted(used - set(ae.HELP_FLAGS)), [])
        self.assertTrue({"-p", "-C", "--reasoning-effort", "--add-dir", "--plugin-dir", "--max-ai-credits"} <= used, sorted(used))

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
        self.assertEqual(set(launch["env"]) - {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_EXEC_PATH"}, CANDIDATE_ENV_KEYS - {"GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM", "GIT_EXEC_PATH"})
        prof = ae.build_profile(spec, lay, 54321, None)
        self.assertIn("(allow file-read* (subpath " + json.dumps(os.path.realpath(self.rig.tmp / "bundle")) + "))", prof)
        self.assertNotIn("(allow file-read* file-write* (subpath " + json.dumps(os.path.realpath(self.rig.tmp / "bundle")) + "))", prof)
        self.assertEqual(net_rules(prof), ['(allow network-outbound (remote ip "localhost:54321"))'])
        self.assertNotIn(str(al.selected_git()), prof)
        self.assertNotIn(str(al.selected_python()), prof)
        self.assertNotIn("mkfifo", prof)


# ------------------------------------------------------------------------------------------------------------- real inputs (fail, never skip)
class RealInputTests(Base):
    def test_every_recovered_input_exists(self):
        for p in (COMMON_INPUT, FROZEN["A"], FROZEN["B"], REAL_CLI):
            self.assertTrue(Path(p).exists(), f"missing recovered input: {p}")

    def test_common_input_identity_full_and_source_only(self):
        self.assertEqual(common.digest_of_digest(common.tree_digest(COMMON_INPUT, skip_dirs=())), INPUT_FULL)
        self.assertEqual(common.digest_of_digest(common.tree_digest(COMMON_INPUT, skip_dirs=(".git", "skills"))), INPUT_SOURCE)
        self.assertFalse((COMMON_INPUT / "node_modules").exists())

    def test_frozen_profile_snapshots_hash_to_their_frozen_digests(self):
        for arm in "AB":
            self.assertEqual(d._tree_hash(FROZEN[arm]), FROZEN_DIGEST[arm], arm)

    def test_native_cli_binary_hash(self):
        self.assertEqual(common.sha256_file(REAL_CLI), REAL_CLI_SHA)

    def test_actual_profile_runs_helper_locator_git_and_mkfifo_on_the_real_inputs(self):
        """The real common input and each real frozen snapshot under the entry's own candidate profile. No CLI, no network."""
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
                spec = ae.RoleSpec(role="candidate", arm=arm, out=lay.base / "out", cli=REAL_CLI, cli_pin=d.PIN_CLI, model="claude-sonnet-5.5",
                                   prompt="x", input_dir=COMMON_INPUT, expected_input_digest=INPUT_FULL, snapshot=snap,
                                   expected_snapshot_digest=FROZEN_DIGEST[arm])
                launch = ae.build_launch(spec, lay, 54321, px.new_dummy_pat(), 150)
                prof = lay.op / "actual.sb"
                prof.write_text(ae.build_profile(spec, lay, 54321, plan))
                py = str(al.selected_python())
                calls = []

                def run(argv):
                    r = subprocess.run([isolation.SANDBOX_EXEC, "-f", str(prof), *argv], env=launch["env"], cwd=str(lay.repo), capture_output=True,
                                       text=True, timeout=60, stdin=subprocess.DEVNULL)
                    calls.append({"argv": [a.replace(str(lay.repo), "<repo>").replace(str(lay.chome), "<copilot-home>") for a in argv],
                                  "exit": r.returncode, "stdout": r.stdout.strip()[:160], "stderr": r.stderr.strip()[:160]})
                    return r
                r = run([py, "skills/spec-workflow/workflow.py", "--help"])
                self.assertEqual(r.returncode, 0, r.stderr[-300:])
                r = run([py, str(lay.chome / "installed-plugins" / "_direct" / "jig" / ".github" / "scripts" / "jig_root.py")])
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
                records[arm] = {"snapshot": {"path": str(snap), "digest_before": before, "digest_after": after},
                                "profile": {"sha256": common.sha256_bytes(prof.read_bytes()), "network_rules": net_rules(prof.read_text())},
                                "overlay_links_are_symlinks": [str(e["path"]).replace(str(lay.repo), "<repo>").replace(str(lay.chome), "<copilot-home>")
                                                                for e in plan],
                                "commands": calls}
        dest = os.environ.get("V3POC_ENTRY_RECEIPTS")
        if dest and len(records) == 2:
            Path(dest).mkdir(parents=True, exist_ok=True)
            (Path(dest) / f"{self.id().split('.', 1)[-1]}.json").write_text(json.dumps({
                "kind": "actual candidate profile on the real common input and the real frozen snapshots; no CLI, no network, no credential",
                "common_input": {"path": str(COMMON_INPUT), "digest_incl_git": INPUT_FULL, "digest_source_only": INPUT_SOURCE},
                "native_cli": {"path": str(REAL_CLI), "sha256": REAL_CLI_SHA, "executed": False},
                "python": str(al.selected_python()), "git": str(al.selected_git()),
                "arms": records}, indent=2).replace(str(Path.home()), "~") + "\n")


# ------------------------------------------------------------------------------------------------------------- units
class MeteredUpstreamTests(Base):
    def setUp(self):
        super().setUp()
        self.inner = InertUpstream()
        self.capped = []
        self.m = ae.MeteredUpstream(self.inner, 3, on_cap=lambda: self.capped.append(1))

    def test_forwards_up_to_the_cap_then_refuses_and_signals_once_per_refusal(self):
        for i in range(3):
            self.assertEqual(self.m("api.github.com", "GET", "/x", {}, b"")[0], 200)
        status, _h, body = self.m("api.github.com", "GET", "/x", {}, b"")
        self.assertEqual(status, 403)
        self.assertIn(b"cap", body)
        self.assertEqual((self.m.forwarded, self.m.refused_over_cap, len(self.inner.calls), len(self.capped), self.m.cap_reached), (3, 1, 3, 1, True))

    def test_closed_gate_refuses_model_posts_but_not_other_requests(self):
        self.m.close_gate()
        status, _h, _b = self.m("api.individual.githubcopilot.com", "POST", "/v1/messages?x=1", {}, b'{"model": "m"}')
        self.assertEqual(status, 403)
        self.assertEqual((self.m.gated, self.m.forwarded, len(self.inner.calls)), (1, 0, 0))
        self.assertEqual(self.m("api.github.com", "GET", "/models", {}, b"")[0], 200)
        self.assertEqual(self.m.forwarded, 1)

    def test_concurrent_callers_never_exceed_the_cap(self):
        m = ae.MeteredUpstream(self.inner, 50)
        ts = [threading.Thread(target=lambda: [m("h", "GET", "/p", {}, b"") for _ in range(20)]) for _ in range(8)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        self.assertEqual((m.forwarded, m.refused_over_cap, len(self.inner.calls)), (50, 110, 50))


class CreditObserverTests(Base):
    def test_stdout_events_are_read_in_nano_credits_with_source_and_time(self):
        hit = []
        o = ae.CreditObserver(100, on_target=hit.append)
        o.feed_line(json.dumps({"type": "usage.update", "data": {"nested": {"totalNanoAiu": 12_500_000_000}}}))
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
        (t / "usage.json").write_text(json.dumps({"totalNanoAiu": 7_000_000_000, "modelMetrics": {}}))
        o.observe_usage_file(t / "usage.json")
        self.assertEqual((o.max_credits, o.observations[-1]["source"]), (7.0, "usage_file"))
        (t / "logs" / "process-1.log").write_text("noise\n2026-01-01 [info] usage totalNanoAiu: 9500000000 more\n")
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
        (t / "session-state" / "abc" / "events.jsonl").write_text(json.dumps({"type": "assistant.usage", "data": {"totalNanoAiu": 4_000_000_000}}) + "\n")
        o = ae.CreditObserver(100)
        o.scan_logs(t / "logs", session_dir=t / "session-state")
        self.assertEqual((o.max_credits, o.observations[0]["source"]), (4.0, "session:abc/events.jsonl"))

    def test_final_read_is_labelled_not_live(self):
        t = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, t, True)
        (t / "usage.json").write_text(json.dumps({"totalNanoAiu": 3_000_000_000}))
        o = ae.CreditObserver(100)
        o.observe_usage_file(t / "usage.json", live=False)
        self.assertEqual((o.observations[0]["source"], o.observations[0]["live"]), ("usage_file_final", False))


class DispatchObserverTests(Base):
    def test_top_level_tools_skills_tasks_and_jig_literals(self):
        o = ae.DispatchObserver()
        ev = lambda tool, args, parent=None: json.dumps({"type": "tool.execution_start", "data": {"toolName": tool, "arguments": args, **({"parentToolCallId": parent} if parent else {})}})  # noqa: E731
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
    def test_the_process_table_and_the_sweep_report_an_unreadable_ps_instead_of_an_empty_answer(self):
        table = ae._process_table()
        self.assertIn(os.getpid(), table)
        base = Path("/tmp/v3p-adopter-candidate-notarealrun")
        self.assertEqual(ae.sweep_marker(base, kill=False), [])
        tracker = ae.ProcessTracker(1999999)  # a pid that is not running: nothing is tracked, so nothing can be killed
        self.assertEqual((tracker.kill_survivors(), tracker.alive()), (0, []))
        for bad in ("/nonexistent/ps", "/usr/bin/false", "/usr/bin/true"):  # missing, failing, and silently empty
            with mock.patch.object(ae, "_PS", bad):
                self.assertIsNone(ae._process_table(), bad)
                self.assertIsNone(ae.sweep_marker(base, kill=False), bad)
                self.assertIsNone(tracker.kill_survivors(), bad)
                self.assertIsNone(tracker.alive(), bad)
        self.assertEqual(tracker.unreadable, 3)
        tracker.sample()
        self.assertEqual(tracker.unreadable, 3, "a readable sample is not counted as a failure")

    def test_settle_cleanup_needs_quiet_passes_in_a_row_and_never_counts_an_unreadable_table_as_quiet(self):
        class Tracker:
            def __init__(self, kills):
                self.kills = list(kills)

            def kill_survivors(self):
                return self.kills.pop(0) if self.kills else 0

        def run(sweeps, kills=(), group_gone=True, max_s=5, pause_s=0):
            with mock.patch.object(ae, "sweep_marker", side_effect=list(sweeps) + [[]] * 50), mock.patch.object(ae, "_killpg") as kp, \
                    mock.patch.object(ae.d, "group_gone", return_value=group_gone):
                res = ae.settle_cleanup(4242, Tracker(kills), Path("/tmp/x"), passes=2, pause_s=pause_s, max_s=max_s)
            kp.assert_called_once_with(4242, signal.SIGKILL)  # the leader's group is killed once, up front
            return res
        quiet = run([])
        self.assertEqual((quiet["passes"], quiet["quiet_passes"], quiet["swept"], quiet["blind"]), (2, 2, 0, False))
        late = run([[], [901], [], []])  # something shows up at the second look: the streak starts over
        self.assertEqual((late["passes"], late["swept"]), (4, 1))
        by_tracker = run([], kills=[0, 2])
        self.assertEqual(by_tracker["passes"], 4)
        blind = run([None, None, None, None])
        self.assertIs(blind["blind"], True)
        self.assertEqual((blind["passes"], blind["quiet_passes"]), (3, 0))
        mixed = run([None, [], []])  # an unreadable pass in the middle is not a quiet one
        self.assertEqual((mixed["passes"], mixed["blind"]), (3, False))
        stuck = run([], group_gone=False, max_s=0.3, pause_s=0.05)  # a group that never empties is never quiet; the time cap ends the loop
        self.assertIs(stuck["group_gone"], False)
        self.assertEqual(stuck["quiet_passes"], 0)

    def test_marker_regex_matches_the_run_base_only(self):
        base = Path("/private/tmp/v3p-adopter-candidate-ab12cd34")
        rx = ae.marker_regex(base)
        for s in ("/private/tmp/v3p-adopter-candidate-ab12cd34", "/tmp/v3p-adopter-candidate-ab12cd34/home/x", "HOME=/private/tmp/v3p-adopter-candidate-ab12cd34/home",
                  "node -e x /tmp/v3p-adopter-candidate-ab12cd34"):
            self.assertTrue(rx.search(s), s)
        for s in ("/tmp/v3p-adopter-candidate-ab12cd345/x", "/tmp/v3p-adopter-candidate-ab12cd34-op/x", "/tmp/v3p-adopter-candidate-ab12cd3",
                  "/tmp/v3p-adopter-judge-ab12cd34", "/private/tmp/v3p-adopter-candidate-ab12cd34.bak"):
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
            (t / name).write_text(json.dumps({"mode": mode, "native_credits": {"final": {"credits": credits}}}))
        put("candidate-A.receipt.json", "real", 101.5)
        put("candidate-B.receipt.json", "real", None)
        put("offline-control-candidate-A-x.receipt.json", "offline-control", 999)
        known, unknown = ae.prior_spend(t)
        self.assertEqual((known, unknown), (101.5, ["candidate-B"]))
        self.assertEqual(ae.prior_spend(t / "none"), (0.0, []))

    def test_a_role_that_never_started_spent_nothing_and_a_claim_without_a_receipt_is_unknown_spend(self):
        t = Path(tempfile.mkdtemp(prefix="v3p-aetest-", dir="/tmp"))
        self.addCleanup(shutil.rmtree, t, True)
        (t / "claims").mkdir()
        for name in ("candidate-A", "judge-judge", "candidate-B", "offline-control-candidate-A"):
            (t / "claims" / f"{name}.claim").write_text("{}")
        (t / "candidate-A.receipt.json").write_text(json.dumps({"mode": "real", "outcome": {"not_started": True}, "native_credits": {"final": {"credits": None}}}))
        (t / "judge.receipt.json").write_text(json.dumps({"mode": "real", "outcome": {"not_started": False}, "native_credits": {"final": {"credits": 3.5}}}))
        known, unknown = ae.prior_spend(t)
        self.assertEqual((known, unknown), (3.5, ["candidate-B (claimed, no receipt)"]))
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae._gate_spend(t, "judge", None)
        self.assertEqual(cm.exception.gate, "spend")
        self.assertIn("claimed, no receipt", str(cm.exception.detail))
        self.assertEqual(ae._gate_spend(t, "judge", 120.0), 120.0, "the operator states what the unrecorded run spent")


# ------------------------------------------------------------------------------------------------------------- run_role gates (real sandbox, fake CLI)
class GateTests(Base):
    def setUp(self):
        super().setUp()
        self.rig = Rig(self)

    def refuse(self, gate, scenario=None, **kw):
        spec = self.rig.spec(self.rig.write_fake({"steps": [], **(scenario or {})}), **kw)
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.run_role(spec, credentials=self.rig.credentials)
        self.assertEqual(cm.exception.gate, gate, str(cm.exception))
        self.assertEqual(self.rig.events, [], "credentials must not be consulted on a pre-credential refusal")
        self.assertEqual(self.rig.claims(), [], "a pre-claim refusal must not leave a claim")
        return cm.exception

    def test_cli_hash_drift_is_refused(self):
        fake = self.rig.write_fake({})
        spec = self.rig.spec(fake, cli_pin={"sha256": "0" * 64, "version": "fake"})
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.run_role(spec, credentials=self.rig.credentials)
        self.assertEqual((cm.exception.gate, self.rig.events, self.rig.claims()), ("cli-identity", [], []))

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

    def test_real_mode_refuses_every_changed_constant(self):
        fake = self.rig.write_fake({})
        pinned = dict(mode="real", max_forwarded=100, wall_clock_s=1800, soft_target=150, combined_target=320, soft_grace_s=30, term_grace_s=5,
                      cli_pin=d.PIN_CLI, expected_input_digest=INPUT_FULL, expected_snapshot_digest=FROZEN_DIGEST["A"], prompt=ae.load_request())
        # Control: every constant is the pinned one, so the constants gate lets it through. The next gate refuses it because the fake is not
        # the pinned native binary. Without this control the cases below could pass for a different reason.
        with self.assertRaises(ae.EntryRefusal) as cm:
            ae.run_role(self.rig.spec(fake, **pinned), credentials=self.rig.credentials)
        self.assertEqual(cm.exception.gate, "cli-identity")
        for kw in ({"max_forwarded": 101}, {"max_forwarded": 99}, {"wall_clock_s": 3600}, {"wall_clock_s": 1799}, {"soft_target": 1500},
                   {"combined_target": 400}, {"soft_grace_s": 600}, {"term_grace_s": 60},
                   {"cli_pin": {"sha256": common.sha256_file(fake), "version": "fake"}}, {"expected_input_digest": self.rig.input_digest},
                   {"expected_snapshot_digest": self.rig.snapshot_digest}, {"prompt": "not the request"}):
            with self.subTest(**{k: str(v)[:30] for k, v in kw.items()}):
                with self.assertRaises(ae.EntryRefusal) as cm:
                    ae.run_role(self.rig.spec(fake, **{**pinned, **kw}), credentials=self.rig.credentials)
                self.assertEqual(cm.exception.gate, "real-mode-constants")
        self.assertEqual((self.rig.events, self.rig.claims()), ([], []))

    def test_credentials_are_consulted_exactly_once_after_pin_and_claim(self):
        rec = self.rig.run()
        self.assertEqual(len(self.rig.events), 1)
        self.assertEqual(self.rig.events[0][1], ["offline-control-candidate-A.claim"], "the claim exists when credentials are consulted")
        seq = rec["sequence"]
        order = ["identity", "input", "overlay", "profile-pin", "claim", "credentials", "proxy", "spawn", "cleanup", "receipt"]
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


# ------------------------------------------------------------------------------------------------------------- main gates (run_role patched)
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
            return {"outcome": {"not_started": False, "exit": 0}, "receipt_file": str(self.t / "r.json")}
        mock.patch.object(ae, "run_role", side_effect=fake_run_role).start()

    def write_prereg(self, **over):
        pre = {"order": ["A", "B"], "candidate": {"model": "claude-sonnet-5.5", "reasoning_effort": "high", "max_autopilot_continues": 10},
               "judge": {"model": "claude-sonnet-5.5", "reasoning_effort": "high", "max_autopilot_continues": 5, "prompt_sha256": hashlib.sha256(b"judge prompt").hexdigest()}}
        pre.update(over)
        self.prereg.write_text(json.dumps(pre))

    def argv(self, role="candidate", arm="A", **over):
        a = {"--prereg": str(self.prereg), "--out": str(self.out), "--retain": str(self.retain), "--i-have-owner-approval": ae.APPROVAL_REF,
             "--expected-login": self.LOGIN, **over}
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
        (self.out / name).write_text(json.dumps({"mode": mode, "native_credits": {"final": {"credits": credits}}}))

    def test_approval_reference_is_required_and_exact(self):
        self.assertRefused(*self.argv(**{"--i-have-owner-approval": "tasks.md#o1o2-record-for-125-01b"}), text="approval")
        self.assertRefused(*self.argv(**{"--i-have-owner-approval": ""}), text="approval")

    def test_expected_login_is_required_and_validated(self):
        self.assertRefused(*self.argv(**{"--expected-login": "not a login!"}), text="login")
        self.assertRefused(*self.argv(**{"--expected-login": ""}), text="login")

    def test_prereg_must_be_complete(self):
        for over in ({"order": ["A"]}, {"order": ["A", "A"]}, {"order": "AB"}, {"candidate": {"model": "auto", "reasoning_effort": "high", "max_autopilot_continues": 10}},
                     {"candidate": {"model": "claude-sonnet-5.5", "max_autopilot_continues": 10}},
                     {"candidate": {"model": "claude-sonnet-5.5", "reasoning_effort": "high", "max_autopilot_continues": 0}},
                     {"candidate": {"model": "claude-sonnet-5.5", "reasoning_effort": "high", "max_autopilot_continues": "ten"}},
                     {"judge": {"model": "m", "reasoning_effort": "high", "max_autopilot_continues": 5, "prompt_sha256": "short"}}):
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
        self.receipt("candidate-B.receipt.json", 10)  # a claim without a receipt is unknown spend and would stop the next launch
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
        self.assertEqual((spec.role, spec.mode, spec.soft_target, spec.prompt), ("judge", "real", 20, "judge prompt"))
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
        self.assertRefused(*self.argv(arm="B", **{"--spent-so-far": "150"}), text="spend")  # below the known sum

    def test_success_path_builds_a_real_spec_from_constants_and_the_prereg(self):
        rc, out = self.main(*self.argv(arm="A"))
        self.assertEqual(rc, 0, out)
        spec, factory = self.captured[0]
        self.assertEqual((spec.role, spec.arm, spec.mode), ("candidate", "A", "real"))
        self.assertEqual((spec.max_forwarded, spec.wall_clock_s, spec.soft_target, spec.combined_target), (100, 1800, 150, 320))
        self.assertEqual((spec.model, spec.reasoning_effort, int(spec.max_continues)), ("claude-sonnet-5.5", "high", 10))
        self.assertEqual(spec.prompt, ae.load_request())
        self.assertEqual((spec.expected_input_digest, spec.expected_snapshot_digest), (INPUT_FULL, FROZEN_DIGEST["A"]))
        self.assertEqual(spec.cli_pin, d.PIN_CLI)
        self.assertEqual((Path(spec.input_dir), Path(spec.snapshot), Path(spec.cli)), (COMMON_INPUT, Path(ae.DEFAULT_PATHS["frozen_a"]), REAL_CLI))
        self.assertEqual(spec.spent_so_far, 0)
        self.gat.assert_not_called()  # the credential factory is handed over, not called, by main
        self.assertTrue(callable(factory))

    def test_real_credentials_factory_does_one_lookup_and_one_identity_check(self):
        factory = ae.real_credentials("someone-else")
        with mock.patch.object(px, "RealUpstream") as ru, mock.patch.object(d, "verify_identity", return_value=("someone-else", None)) as vi:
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
        with mock.patch.object(px, "RealUpstream"), mock.patch.object(d, "verify_identity", return_value=("x", "credential identity mismatch")):
            with self.assertRaises(ae.CredentialFailure):
                ae.real_credentials("someone-else")()

    def test_exit_code_distinguishes_a_post_claim_failure(self):
        ae.run_role.side_effect = lambda spec, credentials: {"outcome": {"not_started": True, "reason": "credentials failed"}, "receipt_file": "x"}
        rc, _ = self.main(*self.argv())
        self.assertEqual(rc, 3)


# ------------------------------------------------------------------------------------------------------------- probe, wrapper and prepare
class ProbeTests(Base):
    def setUp(self):
        super().setUp()
        self.rig = Rig(self, arm="B", extra_skill="extra-skill")

    def probe(self, scenario=None, arm="B"):
        fake = self.rig.write_fake({"steps": [], **(scenario or {})})
        return ae.probe(arm=arm, cli=fake, cli_pin={"sha256": common.sha256_file(fake), "version": "fake"}, input_dir=self.rig.input,
                        expected_input_digest=self.rig.input_digest, snapshot=self.rig.snapshot, expected_snapshot_digest=self.rig.snapshot_digest)

    def test_probe_runs_only_discovery_commands_with_no_network_and_no_credential(self):
        rec = self.probe()
        self.assertEqual(rec["mode"], "probe")
        self.assertEqual(rec["network_rules"], [])
        self.assertEqual(rec["no_task_no_credential_no_network"], True)
        self.assertTrue(rec["skill_inventory"]["verified"], rec["skill_inventory"])
        self.assertEqual(rec["builtin_skills_disabled"]["all_disabled"], True)
        self.assertEqual(rec["cli"]["version_output"], "1.0.115-7")
        self.assertEqual(rec["entry_module"], {"path": "experiments/v3-poc/adopter_execution.py", "sha256": common.sha256_file(Path(ae.__file__))})
        self.assertIn("--max-ai-credits", rec["cli"]["help_flags_found"])
        self.assertEqual(rec["cli"]["is_pinned_native_binary"], False)
        self.assertTrue(rec["wrapper_invocations"])
        allowed = ({("--version",), ("--help",)} | {("skill", "list"), ("skill", "list", "--json"), ("instruction", "list"), ("instruction", "list", "--json")})
        for inv in rec["wrapper_invocations"]:
            self.assertEqual(inv["verdict"], "accepted")
            argv = inv["argv"]
            if argv[:1] == ["--plugin-dir"]:
                argv = argv[2:]
            self.assertTrue(tuple(argv) in allowed or (argv[:2] == ["skill", "disable"] and len(argv) == 3), argv)
        self.assertFalse([i for i in rec["wrapper_invocations"] if "-p" in i["argv"] or "--prompt" in i["argv"]])
        self.assertEqual([k for k in rec["env_keys"] if re.search(r"(?i)token|secret|passw|credential|api_?key", k)], [])

    def test_probe_reads_the_whole_help_text_and_names_the_flags_it_could_not_find(self):
        rec = self.probe({"help_pad": 9000})  # the credit flag sits past the first 6000 characters of the help text
        cli = rec["cli"]
        self.assertIn("--max-ai-credits", cli["help_flags_found"])
        self.assertTrue(cli["help_flag_lines"]["--max-ai-credits"].startswith("--max-ai-credits <n>"), cli["help_flag_lines"])
        self.assertGreater(cli["help_bytes"], 9000)
        self.assertRegex(cli["help_sha256"], r"^[0-9a-f]{64}$")
        self.assertIn("--secret-env-vars", cli["help_flags_missing"])
        self.assertEqual(sorted(cli["help_flags_found"] + cli["help_flags_missing"]), sorted(ae.HELP_FLAGS))

    def test_probe_counts_a_flag_only_where_the_help_introduces_it_as_an_option(self):
        """`--model` does not satisfy `--mode`, and a flag named inside a sentence is not an option line. Short options count too."""
        rec = self.probe({"help_extra": ["  --model <model>             the model to use",
                                         "  -p, --prompt <text>         run one prompt",
                                         "  Pass -C to change directory, or --mode in a sentence.",
                                         "  --allow-tool [<tools>...]   allow a tool"]})
        cli = rec["cli"]
        self.assertIn("--model", cli["help_flags_found"])
        self.assertIn("--mode", cli["help_flags_missing"])
        self.assertIn("-p", cli["help_flags_found"])
        self.assertEqual(cli["help_flag_lines"]["-p"], "-p, --prompt <text>         run one prompt")
        self.assertIn("-C", cli["help_flags_missing"])
        self.assertIn("--allow-tool", cli["help_flags_found"])
        self.assertNotIn("--mode", cli["help_flag_lines"])

    def test_probe_keeps_the_description_lines_that_follow_each_flag_it_found(self):
        rec = self.probe({"help_extra": ["  --model <model>", "      The model to use,", "      for example claude-sonnet-5.5", "",
                                         "  --mode <mode>", "      One of: interactive, autopilot", "  --no-ask-user"]})
        ctx = rec["cli"]["help_flag_context"]
        self.assertEqual(ctx["--model"], "The model to use, for example claude-sonnet-5.5")  # stops at the blank line
        self.assertEqual(ctx["--mode"], "One of: interactive, autopilot")  # stops at the next option
        self.assertNotIn("--no-ask-user", ctx)
        self.assertNotIn("--max-ai-credits", ctx)  # its description is on the same line, which help_flag_lines already holds

    def test_arm_b_disables_the_non_allowed_jig_skills_and_arm_a_does_not(self):
        rec = self.probe(arm="B")
        names = [c["cmd"].rsplit(" ", 1)[-1] for c in rec["builtin_skills_disabled"]["commands"]]
        self.assertIn("extra-skill", names)
        self.assertEqual(sorted(set(names) & set(cp.B_ALLOWED)), [])
        rec_a = self.probe(arm="A")
        self.assertNotIn("extra-skill", [c["cmd"].rsplit(" ", 1)[-1] for c in rec_a["builtin_skills_disabled"]["commands"]])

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
        for argv in (["-p", "hello"], ["--prompt", "x"], ["--model", "m"], ["--mode", "autopilot"], ["skill", "install", "x"], ["skill", "disable"],
                     ["skill", "disable", "a b"], ["skill", "list", "--json", "extra"], ["instruction"], [], ["--plugin-dir", "x", "-p", "y"],
                     ["--plugin-dir"], ["login"], ["--version", "-p", "x"]):
            r = subprocess.run([str(w), *argv], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "HOME": str(op)})
            self.assertEqual(r.returncode, 97, argv)
        log = [json.loads(ln) for ln in (op / "wrapper.log").read_text().splitlines()]
        self.assertTrue(log and all(x["verdict"] == "refused" for x in log))
        r = subprocess.run([str(w), "--version"], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin", "HOME": str(op), "GH_TOKEN": AMBIENT})
        self.assertEqual(r.returncode, 98)  # a credential-shaped environment variable is refused even for a discovery command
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
        js = f"const c = require('net').connect({srv.getsockname()[1]}, '127.0.0.1'); c.on('connect', () => {{ console.log('CONNECTED'); process.exit(0); }}); c.on('error', (e) => {{ console.log(e.code); process.exit(3); }});"
        node = str(common.node_path())
        free = subprocess.run([node, "-e", js], capture_output=True, text=True, timeout=20)
        self.assertEqual(free.stdout.strip(), "CONNECTED")
        boxed = subprocess.run([isolation.SANDBOX_EXEC, "-f", str(sb), node, "-e", js], capture_output=True, text=True, timeout=20, cwd=str(lay.repo))
        self.assertEqual((boxed.returncode, boxed.stdout.strip()), (3, "EPERM"))


class PrepareTests(Base):
    def setUp(self):
        super().setUp()
        self.rig = Rig(self)
        self.dest = self.rig.tmp / "prepared"
        self.npm = self.rig.tmp / "stub-npm"
        self.npm.write_text("#!/bin/sh\n{ env | cut -d= -f1 | sort; } > \"$HOME/npm-env-keys.txt\"\nmkdir -p node_modules/stub && echo 'module.exports=1' > node_modules/stub/index.js\nexit ${STUB_EXIT:-0}\n")
        self.npm.chmod(0o755)
        src_only = common.digest_of_digest(common.tree_digest(self.rig.input, skip_dirs=(".git", "skills")))
        self.kw = dict(src=self.rig.input, dest=self.dest, out=self.rig.tmp / "prepare.json", npm=self.npm,
                       expected_full=self.rig.input_digest, expected_source=src_only)

    def test_prepare_copies_installs_in_a_closed_env_and_keeps_the_pinned_bytes(self):
        with mock.patch.dict(os.environ, {"GH_TOKEN": AMBIENT, "GITHUB_TOKEN": AMBIENT, "NPM_TOKEN": AMBIENT}):
            rec = ae.prepare_input(**self.kw)
        self.assertEqual(rec["npm_ci"]["exit"], 0)
        self.assertTrue((self.dest / "node_modules" / "stub" / "index.js").is_file())
        self.assertEqual(common.digest_of_digest(common.tree_digest(self.dest, skip_dirs=("node_modules",))), self.rig.input_digest)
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


if __name__ == "__main__":
    unittest.main()
