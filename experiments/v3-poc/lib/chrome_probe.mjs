#!/usr/bin/env node
// Chrome isolation probe (spec 125-01a P3): `--no-sandbox` headless Chrome under the grader's
// fixed-port Seatbelt profile renders a local fixture, cannot load an external host or a home
// `file://` URL, and cannot reach a host loopback listener on another port.
// The probe's resolver additionally EXCLUDEs the two literal IPs it targets, so that the Seatbelt layer (not
// the resolver mapping) is what is being tested for IP-literal egress.
// Controls: the same navigations with an UNSANDBOXED Chrome DO succeed (so the probes are not vacuous).
// Prints one JSON line. Offline; no credential; nothing leaves the machine.
import fs from 'node:fs';
import net from 'node:net';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHostDouble } from '../fixture_src/host_server.mjs';
import { makeCert } from '../fixture_src/cert.mjs';
import { launchChrome, sleep } from './cdp.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const V3 = path.resolve(HERE, '..');
const REPO = path.resolve(V3, '..', '..');
const argv = process.argv.slice(2);
const chrome = argv[argv.indexOf('--chrome') + 1];
const PORT = 18810;
const work = fs.mkdtempSync(path.join(os.tmpdir(), 'v3poc-chrome-probe-'));
const tree = path.join(work, 'tree');
fs.mkdirSync(tree);
fs.writeFileSync(path.join(tree, 'dl.bin'), Buffer.from('v3poc-download-payload'));
fs.writeFileSync(path.join(tree, 'probe.html'), '<!doctype html><title>probe</title><h1 id="ok">probe-ok</h1>');
const marker = fs.readFileSync(path.join(REPO, 'README.md'), 'utf8').trim().slice(0, 24);

let decoyHits = 0;
const decoy = net.createServer((s) => { decoyHits += 1; s.destroy(); }).listen(0, '127.0.0.1');
await new Promise((r) => decoy.once('listening', r));
const decoyPort = decoy.address().port;
const host = await createHostDouble({ port: PORT, cert: makeCert(work), treeRoot: tree });

async function session(browser, url) {
  const t = await browser.send('Target.createTarget', { url: 'about:blank' });
  const a = await browser.send('Target.attachToTarget', { targetId: t.result.targetId, flatten: true });
  const sid = a.result.sessionId;
  await browser.send('Page.enable', {}, sid);
  await browser.send('Runtime.enable', {}, sid);
  await browser.send('Page.navigate', { url }, sid);
  await sleep(1500);
  const ev = async (expression) => {
    const r = await browser.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true }, sid, 30000);
    return r.result?.result?.value;
  };
  return { sid, ev };
}

const attempts = (s) => s.ev(`(async()=>{const out={};
  const tryf=async(k,u)=>{try{await fetch(u,{mode:'no-cors',cache:'no-store'});out[k]='loaded';}catch(e){out[k]='blocked';}};
  await tryf('external_host','https://example.com/');
  await tryf('external_ip','https://1.1.1.1/');
  await tryf('other_loopback_port','https://127.0.0.1:${decoyPort}/');
  return out;})()`);

async function round(sandbox) {
  const hitsBefore = decoyHits;
  const browser = await launchChrome({ chrome, port: PORT, sandbox, killAfterMs: 100000, extra: [`--host-resolver-rules=MAP da.live 127.0.0.1:${PORT}, MAP plugin.test 127.0.0.1:${PORT}, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE 1.1.1.1`] });
  try {
    const page = await session(browser, 'https://plugin.test/probe.html');
    const rendered = await page.ev("document.getElementById('ok')?.textContent || ''");
    const net1 = await attempts(page);
    // Top-level navigation is not subject to Chrome's own local-network-access gating, so a hit on
    // the decoy listener evidences the Seatbelt layer (the unsandboxed control must reach it).
    await session(browser, `http://127.0.0.1:${decoyPort}/`);
    await sleep(500);
    // Chrome WRITES outside its allowed dirs: ask the browser process to download into a directory the profile
    // does not allow (the unsandboxed control must succeed, proving the probe can see a write)
    const dl = fs.mkdtempSync(path.join(os.tmpdir(), 'v3poc-dl-'));
    await browser.send('Browser.setDownloadBehavior', { behavior: 'allow', downloadPath: dl });
    await session(browser, 'https://plugin.test/dl.bin');
    await sleep(2500);
    const downloaded = fs.readdirSync(dl).filter((n) => !n.endsWith('.crdownload')).length > 0;
    fs.rmSync(dl, { recursive: true, force: true });
    const f = await session(browser, `file://${path.join(REPO, 'README.md')}`);
    const fileText = (await f.ev("document.body ? document.body.innerText : ''")) || '';
    return { version: browser.version, rendered, net: net1, file_read: fileText.includes(marker), wrote_outside: downloaded, decoy_hits: decoyHits - hitsBefore };
  } finally { await browser.close(); }
}

let out;
try {
  const sb = await round(true);
  const ctl = await round(false);
  const checks = {
    renders_local_fixture: sb.rendered === 'probe-ok',
    external_host_refused: sb.net.external_host === 'blocked',
    external_ip_refused: sb.net.external_ip === 'blocked',
    other_loopback_port_refused: sb.net.other_loopback_port === 'blocked' && sb.decoy_hits === 0,
    home_file_url_refused: sb.file_read === false,
    write_outside_allowed_dirs_refused: sb.wrote_outside === false,
  };
  const controls = {
    unsandboxed_renders: ctl.rendered === 'probe-ok',
    unsandboxed_reaches_other_loopback_port: ctl.decoy_hits > 0,
    unsandboxed_reads_home_file: ctl.file_read === true,
    unsandboxed_writes_outside_dir: ctl.wrote_outside === true,
  };
  const failures = [...Object.entries(checks), ...Object.entries(controls)].filter(([, v]) => !v).map(([k]) => k);
  out = { status: failures.length ? 'fail' : 'pass', label: 'offline Chrome isolation probe', chrome: sb.version, checks, controls, failures };
} catch (e) {
  out = { status: e.name === 'ChromeStartError' ? 'blocked' : 'error', probe: 'chrome start/handshake', detail: String(e.message || e).slice(0, 300) };
}
console.log(JSON.stringify(out));
await host.close();
decoy.close();
fs.rmSync(work, { recursive: true, force: true });
process.exit(0);
