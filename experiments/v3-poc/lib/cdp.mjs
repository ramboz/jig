// Chrome under a Seatbelt profile, driven over --remote-debugging-pipe (fd 3/4, NUL-delimited
// JSON): no TCP debugging listener, so a fixed-port profile stays valid (spec 125-01a plan,
// "Interaction driver"). Stdlib only.
import { execFileSync, spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { chromeFlags } from '../fixture_src/chrome_flags.mjs';

export class ChromeStartError extends Error {}

const LIBDIR = path.dirname(fileURLToPath(import.meta.url));
const rxEsc = (s) => s.replace(/[.+()[\]^$|?*{}\\]/g, '\\$&');
const q = (p) => JSON.stringify(String(p));

export function chromeApp(chromeBin) {
  const m = /^(.*?\.app)(\/|$)/.exec(chromeBin);
  return m ? m[1] : path.dirname(chromeBin);
}

function userTemp() {
  try {
    const raw = execFileSync('/usr/bin/getconf', ['DARWIN_USER_TEMP_DIR'], { encoding: 'utf8' }).trim().replace(/\/$/, '');
    const real = fs.realpathSync(raw);
    return { real, alias: real.startsWith('/private/') ? real.slice('/private'.length) : real };
  } catch { return { real: '/nonexistent-v3poc', alias: '/nonexistent-v3poc' }; }
}

/** Metadata-only (stat) visibility of the ancestors of allowed paths (realpath/lstat walks). */
function ancestorMetadata(paths) {
  const seen = [];
  for (const p of paths) {
    let cur = fs.existsSync(p) ? fs.realpathSync(p) : p;
    for (;;) {
      if (cur !== '/' && !seen.includes(cur)) seen.push(cur);
      const up = path.dirname(cur);
      if (up === cur) break;
      cur = up;
    }
    for (const alias of ['/var', '/tmp', '/etc']) if (cur.startsWith(`/private${alias}`) || p.startsWith(`/private${alias}`)) seen.push(alias);
  }
  return `(allow file-read-metadata ${[...new Set(seen)].map((s) => `(literal ${q(s)})`).join(' ')})\n`;
}

/**
 * Seatbelt profile for Chrome: DENY BY DEFAULT (owner decision A, spec 125-01a). Built from the shared
 * fragments lib/seatbelt_base.sb + lib/seatbelt_chrome.sb; the only run-specific permits are Chrome's own
 * temporary profile dir (read/write) and outbound to localhost:<port>. No home, no repo, no other path.
 */
export function chromeSandboxProfile({ port, chrome, userDataDir }) {
  const app = chromeApp(chrome);
  const t = userTemp();
  const frag = fs.readFileSync(path.join(LIBDIR, 'seatbelt_chrome.sb'), 'utf8')
    .replaceAll('@CHROME_APP_RX@', rxEsc(app)).replaceAll('@CHROME_APP@', app)
    .replaceAll('@USER_TMP_RX@', rxEsc(t.real)).replaceAll('@USER_TMP_ALIAS_RX@', rxEsc(t.alias));
  const ud = fs.existsSync(userDataDir) ? fs.realpathSync(userDataDir) : userDataDir;
  return [
    fs.readFileSync(path.join(LIBDIR, 'seatbelt_base.sb'), 'utf8'),
    frag,
    ancestorMetadata([app, t.real, ud]),
    `(allow file-read* file-write* (subpath ${q(ud)}))`,
    `(allow network-outbound (remote ip "localhost:${port}"))`,
    '',
  ].join('\n');
}

/**
 * @param {object} o
 * @param {string} o.chrome  Chrome binary
 * @param {number} o.port    the one allowed loopback port
 * @param {boolean} [o.sandbox=true] false only for the unsandboxed control probes
 * @param {number} [o.killAfterMs]
 */
export async function launchChrome(o) {
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'h02-cdp-'));
  const userDataDir = path.join(work, 'ud');
  fs.mkdirSync(userDataDir);
  const profileFile = path.join(work, 'chrome.sb');
  fs.writeFileSync(profileFile, chromeSandboxProfile({ port: o.port, chrome: o.chrome, userDataDir }));
  const flags = chromeFlags({ port: o.port, userDataDir, extra: ['--remote-debugging-pipe', ...(o.extra || [])] });
  const cmd = o.sandbox === false ? o.chrome : '/usr/bin/sandbox-exec';
  const argv = o.sandbox === false ? [...flags, 'about:blank'] : ['-f', profileFile, o.chrome, ...flags, 'about:blank'];
  const proc = spawn(cmd, argv, { stdio: ['ignore', 'ignore', 'pipe', 'pipe', 'pipe'] });
  let stderr = '';
  proc.stderr.on('data', (d) => { stderr = (stderr + d).slice(-4000); });
  const waiters = new Map();
  const listeners = [];
  let id = 0;
  let buf = '';
  let exited = false;
  proc.stdio[4].on('data', (d) => {
    buf += d;
    let i = buf.indexOf('\0');
    while (i >= 0) {
      const msg = JSON.parse(buf.slice(0, i));
      buf = buf.slice(i + 1);
      if (msg.id && waiters.has(msg.id)) { waiters.get(msg.id)(msg); waiters.delete(msg.id); } else listeners.forEach((fn) => fn(msg));
      i = buf.indexOf('\0');
    }
  });
  proc.on('exit', (code, sig) => {
    exited = true;
    for (const w of waiters.values()) w({ error: { message: `chrome exited (${code ?? sig})` } });
    waiters.clear();
  });
  // whichever way the process ends (watchdog finish -> process.exit, kill timer, normal close), Chrome is killed
  // and its temp profile/work dir removed
  process.on('exit', () => { try { proc.kill('SIGKILL'); } catch { /* gone */ } fs.rmSync(work, { recursive: true, force: true }); });
  const killTimer = setTimeout(() => { try { proc.kill('SIGKILL'); } catch { /* gone */ } }, o.killAfterMs || 240000);
  killTimer.unref();
  const send = (method, params = {}, sessionId, timeoutMs = 20000) => new Promise((resolve) => {
    if (exited) { resolve({ error: { message: 'chrome not running' } }); return; }
    id += 1;
    const n = id;
    const t = setTimeout(() => { waiters.delete(n); resolve({ error: { message: `timeout: ${method}` } }); }, timeoutMs);
    waiters.set(n, (m) => { clearTimeout(t); resolve(m); });
    try { proc.stdio[3].write(`${JSON.stringify({ id: n, method, params, sessionId })}\0`); } catch (e) { clearTimeout(t); resolve({ error: { message: String(e) } }); }
  });
  const ver = await send('Browser.getVersion', {}, undefined, 20000);
  if (ver.error) {
    clearTimeout(killTimer);
    try { proc.kill('SIGKILL'); } catch { /* gone */ }
    throw new ChromeStartError(`Chrome did not handshake over the DevTools pipe: ${ver.error.message}; stderr=${stderr.slice(-400)}`);
  }
  return {
    proc,
    version: ver.result?.product,
    send,
    on: (fn) => listeners.push(fn),
    stderr: () => stderr,
    async close() {
      clearTimeout(killTimer);
      await send('Browser.close', {}, undefined, 3000);
      await new Promise((r) => { const t = setTimeout(() => { try { proc.kill('SIGKILL'); } catch { /* gone */ } r(); }, 2000); proc.once('exit', () => { clearTimeout(t); r(); }); if (exited) r(); });
      fs.rmSync(work, { recursive: true, force: true });
    },
  };
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
