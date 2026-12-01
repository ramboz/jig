// Chrome under a Seatbelt profile, driven over --remote-debugging-pipe (fd 3/4, NUL-delimited
// JSON): no TCP debugging listener, so a fixed-port profile stays valid (spec 125-01a plan,
// "Interaction driver"). Stdlib only.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { chromeFlags } from '../fixture_src/chrome_flags.mjs';

export class ChromeStartError extends Error {}

/** Seatbelt profile for Chrome: home denied, outbound only to localhost:<port>. */
export function chromeSandboxProfile({ port, denyPaths = [], home = os.homedir() }) {
  const q = (p) => JSON.stringify(p);
  const lines = [
    '(version 1)',
    '(allow default)',
    `(deny file-read* (subpath ${q(home)}))`,
    `(deny file-write* (subpath ${q(home)}))`,
    ...denyPaths.flatMap((p) => [`(deny file-read* (subpath ${q(p)}))`, `(deny file-write* (subpath ${q(p)}))`]),
    // Metadata-only (stat) access to the Crashpad path chain; without it headless Chrome exits silently.
    `(allow file-read-metadata (literal ${q(home)}) (literal ${q(`${home}/Library`)}) (literal ${q(`${home}/Library/Application Support`)}) (literal ${q(`${home}/Library/Application Support/Google`)}) (literal ${q(`${home}/Library/Application Support/Google/Chrome`)}) (subpath ${q(`${home}/Library/Application Support/Google/Chrome/Crashpad`)}))`,
    '(deny network-outbound)',
    `(allow network-outbound (remote ip "localhost:${port}"))`,
  ];
  return `${lines.join('\n')}\n`;
}

/**
 * @param {object} o
 * @param {string} o.chrome  Chrome binary
 * @param {number} o.port    the one allowed loopback port
 * @param {string[]} [o.denyPaths] extra paths Chrome must not read (hidden grader/run material)
 * @param {boolean} [o.sandbox=true] false only for the unsandboxed control probes
 * @param {number} [o.killAfterMs]
 */
export async function launchChrome(o) {
  const work = fs.mkdtempSync(path.join(os.tmpdir(), 'h02-cdp-'));
  const userDataDir = path.join(work, 'ud');
  const profileFile = path.join(work, 'chrome.sb');
  fs.writeFileSync(profileFile, chromeSandboxProfile({ port: o.port, denyPaths: o.denyPaths || [] }));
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
