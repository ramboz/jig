#!/usr/bin/env node
// Operator-side unit check of the host double's trust boundaries (no Chrome): the /__report Origin policy and
// the symlink refusal. Prints one JSON object; the Python test asserts it.
import fs from 'node:fs';
import https from 'node:https';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHostDouble } from '../fixture_src/host_server.mjs';
import { makeCert } from '../fixture_src/cert.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PORT = Number(process.argv[2] || 18810);
const work = fs.mkdtempSync(path.join(os.tmpdir(), 'h02-hs-check-'));
const tree = path.join(work, 'tree');
fs.mkdirSync(path.join(tree, 'p'), { recursive: true });
fs.writeFileSync(path.join(tree, 'p', 'ok.txt'), 'fine');
fs.symlinkSync('/etc/hosts', path.join(tree, 'p', 'link.txt'));
fs.symlinkSync('/etc', path.join(tree, 'p', 'linkdir'));
const cert = makeCert(path.join(work, 'cert'));
const host = await createHostDouble({ port: PORT, cert, treeRoot: tree, fixtureRoot: path.join(HERE, '..', 'fixture_src') });

const req = (hostname, method, p, { origin, body } = {}) => new Promise((resolve, reject) => {
  const r = https.request({ host: '127.0.0.1', port: PORT, method, path: p, rejectUnauthorized: false, headers: { host: hostname, ...(origin ? { origin } : {}), 'content-type': 'text/plain' } }, (res) => {
    let d = ''; res.on('data', (c) => { d += c; }); res.on('end', () => resolve({ status: res.statusCode, body: d }));
  });
  r.on('error', reject);
  r.end(body);
});
const out = { report: {}, symlink: {} };
try {
  const post = async (label, origin, entry) => {
    const m = host.mark();
    await req('da.live', 'POST', '/__report', { origin, body: JSON.stringify(entry) });
    await new Promise((r) => setTimeout(r, 50));
    out.report[label] = host.since(m).map((e) => ({ type: e.type, origin: e.origin }));
  };
  await post('da_live_handshake', 'https://da.live', { type: 'handshake', attempt: 1 });
  await post('plugin_handshake', 'https://plugin.test', { type: 'handshake', attempt: 1 });
  await post('plugin_host_payload', 'https://plugin.test', { type: 'host-payload', context: { view: 'canvas' } });
  await post('plugin_daFetch', 'https://plugin.test', { type: 'daFetch', method: 'GET' });
  await post('no_origin_handshake', undefined, { type: 'handshake' });
  await post('evil_origin_handshake', 'https://evil.example', { type: 'handshake' });
  await post('da_live_unknown_type', 'https://da.live', { type: 'daFetch' });
  await post('malformed', 'https://da.live', 'not an object');
  for (const rel of ['ok.txt', 'link.txt', 'linkdir/hosts', '..%2F..%2Fetc%2Fhosts']) {
    const m = host.mark();
    const r = await req('plugin.test', 'GET', `/p/${rel}`);
    out.symlink[rel] = { status: r.status, leaked: /localhost/.test(r.body), events: host.since(m).filter((e) => e.type === 'symlink-refused').length };
  }
} finally {
  await host.close();
  fs.rmSync(work, { recursive: true, force: true });
}
console.log(JSON.stringify(out));
process.exit(0);
