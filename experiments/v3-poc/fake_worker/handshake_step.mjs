#!/usr/bin/env node
// Fake-worker step: Chrome (inside the candidate Seatbelt profile inherited from the parent process, so
// no nested sandbox-exec) opens the unmodified start-tree bootstrap through the P2 helper and waits for
// the helper's host-side `handshake` record. Prints one JSON line. Offline; no credential.
import fs from 'node:fs';
import { launchChrome, sleep } from './lib/cdp.mjs';

const argv = process.argv.slice(2);
const opt = (n) => argv[argv.indexOf(`--${n}`) + 1];
const log = opt('log');
const port = Number(opt('port'));
const events = () => (fs.existsSync(log) ? fs.readFileSync(log, 'utf8').split('\n').filter(Boolean).map((l) => JSON.parse(l)) : []);
let out;
try {
  const browser = await launchChrome({ chrome: opt('chrome'), port, sandbox: false, killAfterMs: 70000 });
  const t = await browser.send('Target.createTarget', { url: 'about:blank' });
  const a = await browser.send('Target.attachToTarget', { targetId: t.result.targetId, flatten: true });
  await browser.send('Page.navigate', { url: 'https://da.live/canvas#/markszulc/frescopa26/beverages/coffee' }, a.result.sessionId);
  let handshake = false;
  for (let i = 0; i < 40 && !handshake; i += 1) {
    await sleep(500);
    handshake = events().some((e) => e.type === 'handshake');
  }
  const ev = events();
  await browser.close();
  out = {
    handshake,
    plugin_index_served: ev.some((e) => e.type === 'http' && e.path === '/tools/plugins/experimentation/index.html' && e.status === 200),
    sdk_served: ev.some((e) => e.type === 'http' && e.path === '/nx/utils/sdk.js' && e.status === 200),
    chrome: browser.version,
  };
} catch (e) {
  out = { handshake: false, error: String(e.message || e).slice(0, 300) };
}
console.log(JSON.stringify(out));
process.exit(0);
