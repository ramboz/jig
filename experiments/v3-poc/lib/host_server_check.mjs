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

const req = (hostname, method, p, { origin, body, headers = {} } = {}) => new Promise((resolve, reject) => {
  const r = https.request({ host: '127.0.0.1', port: PORT, method, path: p, rejectUnauthorized: false, headers: { host: hostname, ...(origin ? { origin } : {}), 'content-type': 'text/plain', ...headers } }, (res) => {
    let d = ''; res.on('data', (c) => { d += c; }); res.on('end', () => resolve({ status: res.statusCode, body: d }));
  });
  r.on('error', reject);
  r.end(body);
});
const rawReq = (hostname, p, headers) => new Promise((resolve, reject) => {
  const r = https.request({ host: '127.0.0.1', port: PORT, method: 'GET', path: p, rejectUnauthorized: false, headers: { host: hostname, ...headers } }, (res) => {
    let d = ''; res.on('data', (c) => { d += c; }); res.on('end', () => resolve({ status: res.statusCode, body: d, headers: res.headers }));
  });
  r.on('error', reject);
  r.end();
});
const out = { report: {}, symlink: {}, peek: {}, framing: {}, robust: {} };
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
  // host-only endpoints: /__host/* and /__scenario are never served to candidate-originated requests
  host.setContextPatch({ set: { view: 'browse' } });
  const peek = async (label, hostname, p, opts) => {
    const m = host.mark();
    const r = await req(hostname, 'GET', p, opts);
    await new Promise((x) => setTimeout(x, 30));
    out.peek[label] = { status: r.status, leaked: /browse/.test(r.body), events: host.since(m).filter((e) => e.type === 'host-peek').length };
  };
  await peek('host_same_origin', 'da.live', '/__host/config.json', { headers: { 'sec-fetch-site': 'same-origin' } });
  await peek('operator_no_headers', 'da.live', '/__host/config.json');
  await peek('plugin_cors_origin', 'da.live', '/__host/config.json', { origin: 'https://plugin.test', headers: { 'sec-fetch-site': 'cross-site' } });
  await peek('plugin_no_cors', 'da.live', '/__host/config.json', { headers: { 'sec-fetch-site': 'cross-site' } });
  await peek('plugin_scenario', 'da.live', '/__scenario?name=inactive', { headers: { 'sec-fetch-site': 'cross-site' } });
  await peek('plugin_scenario_no_headers', 'da.live', '/__scenario?name=inactive');
  out.peek.scenario_after = host.state.scenario;
  // host pages: an operator top-level navigation is served (with anti-framing headers); anything framed is refused + logged
  const page = async (label, p, headers) => {
    const m = host.mark();
    const r = await rawReq('da.live', p, headers);
    await new Promise((x) => setTimeout(x, 30));
    out.framing[label] = { status: r.status, csp: r.headers['content-security-policy'] || '', xfo: r.headers['x-frame-options'] || '',
      served_page: /<script/.test(r.body), events: host.since(m).filter((e) => e.type === 'host-frame').length };
  };
  await page('top_level_nav', '/canvas', { 'sec-fetch-dest': 'document', 'sec-fetch-site': 'none' });
  await page('no_fetch_metadata', '/canvas', {});
  await page('iframe_cross_site', '/canvas', { 'sec-fetch-dest': 'iframe', 'sec-fetch-site': 'cross-site' });
  await page('iframe_no_site', '/canvas', { 'sec-fetch-dest': 'iframe' });
  await page('document_cross_site', '/canvas', { 'sec-fetch-dest': 'document', 'sec-fetch-site': 'cross-site' });
  await page('document_same_site', '/edit', { 'sec-fetch-dest': 'document', 'sec-fetch-site': 'same-site' });
  // robustness: a malformed percent-escape is a 400, never a crash; /__report is size-capped; `t` is server-owned
  for (const [label, hostname, p] of [['source_bad_escape', 'da.live', '/__source/%E0%A4%A'], ['plugin_bad_escape', 'plugin.test', '/%E0%A4%A']]) {
    out.robust[label] = (await req(hostname, 'GET', p)).status;
  }
  let m = host.mark();
  out.robust.big_report_status = (await req('da.live', 'POST', '/__report', { origin: 'https://da.live', body: JSON.stringify({ type: 'handshake', pad: 'x'.repeat(200000) }) })).status;
  out.robust.big_report = host.since(m).map((e) => e.type);
  m = host.mark();
  await req('da.live', 'POST', '/__report', { origin: 'https://da.live', body: JSON.stringify({ type: 'handshake', t: 1 }) });
  await new Promise((x) => setTimeout(x, 30));
  out.robust.t_override = host.since(m).map((e) => e.t);
  out.robust.alive = (await req('da.live', 'GET', '/favicon.ico')).status;
} finally {
  await host.close();
  fs.rmSync(work, { recursive: true, force: true });
}
console.log(JSON.stringify(out));
process.exit(0);
