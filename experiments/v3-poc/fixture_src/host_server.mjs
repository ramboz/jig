// Local HTTPS host double + helper for the offline H02 fixture (spec 125-01a).
//
// One HTTPS server on one fixed port serves two names (selected by Host header; Chrome's
// --host-resolver-rules keeps the original name):
//   da.live      host page (/canvas, /edit, ...), pinned da-nx /nx/utils/sdk.js, the DA source
//                double /nx/utils/daFetch.js, public source-HTML fixtures, /__report
//   plugin.test  the run's tree, byte for byte (no transform; hashes of served bytes are kept)
// It is token-free and GET-only toward "DA": it never contacts anything.
import fs from 'node:fs';
import https from 'node:https';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { extractParseWindowPath } from './payload.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.mjs': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.ico': 'image/x-icon',
};

const HOST_TYPES = new Set(['handshake', 'host-payload', 'host-no-context', 'plugin-frame-load']);
const REPORT_MAX_BYTES = 16 * 1024;
// Host-only endpoints: only the operator's own host page (same-origin da.live) may read them. Anything a plugin.test
// page (or any other site) can send is refused: its Origin is not da.live, or the browser marks it cross-site.
const hostOnlyRefused = (req) => {
  const origin = req.headers.origin;
  const site = req.headers['sec-fetch-site'];
  if (origin !== undefined && origin !== 'https://da.live') return true;
  return site !== undefined && site !== 'same-origin' && site !== 'none';
};
// Host pages (da.live/canvas, /edit, ...) are operator top-level navigations only. Framing one would let a candidate
// page run the operator's host.js (which applies the hidden contextPatch) inside its own frame and read the case back
// through a nested candidate frame. A framed request is one with a frame-ish Sec-Fetch-Dest or a non-operator site.
// A popup (window.open / target=_blank) opened by a candidate page is a top-level `document` navigation with
// Sec-Fetch-Site: cross-site; the site check refuses it the same way (Q2, 125-01b). `allowCrossSiteNav` is the test-only
// counter-control (`popup` gate off) that disables just that site check and nothing else.
const hostPageFramed = (req, allowCrossSiteNav = false) => {
  const dest = req.headers['sec-fetch-dest'];
  const site = req.headers['sec-fetch-site'];
  if (['iframe', 'frame', 'embed', 'object'].includes(dest)) return true;
  if (allowCrossSiteNav) return false;
  return site !== undefined && site !== 'none' && site !== 'same-origin';
};
const FRAMING_HEADERS = { 'content-security-policy': "frame-ancestors 'none'", 'x-frame-options': 'DENY' };
const safeDecode = (s) => { try { return decodeURIComponent(s); } catch { return null; } };
const sha = (buf) => crypto.createHash('sha256').update(buf).digest('hex');

/**
 * @param {object} o
 * @param {number} o.port
 * @param {{key:Buffer,cert:Buffer}} o.cert
 * @param {string} o.treeRoot            directory served as plugin.test
 * @param {string} [o.fixtureRoot]       this fixture directory (default: next to this file)
 * @param {string} [o.sdkFile]           pinned da-nx sdk.js
 * @param {string} [o.utilsFile]         pinned da-nx utils.js (parseWindowPath source)
 * @param {string} [o.pluginPath]        path of the plugin page inside the tree
 * @param {string} [o.scenario]          'none' | 'inactive'
 * @param {string} [o.extraRoot]         extra directory served at plugin.test/__extra/ (optional extra pages)
 * @param {boolean} [o.scenarioHttp]    serve GET /__scenario (operator helper only; off for the grader)
 * @param {boolean} [o.sdkBroken]        make the SDK unreachable for everyone
 * @param {string[]} [o.testGatesOff]   TEST ONLY (calibration counter-controls; the grader sets it only from a test env var,
 *                                       never in a grading run): any of 'host-only' (the /__host,/__scenario gate) and
 *                                       'framing' (the host-page framing refusal and its headers)
 * @param {(buf:Buffer, rel:string)=>Buffer} [o.testTransform] TEST ONLY: simulates a transforming server
 */
export async function createHostDouble(o) {
  const fixtureRoot = o.fixtureRoot || HERE;
  const state = {
    scenario: o.scenario || 'none',
    contextPatch: o.contextPatch || {},
    sdkBroken: Boolean(o.sdkBroken),
    pluginPath: o.pluginPath || '/tools/plugins/experimentation/index.html',
    sdkFile: o.sdkFile || path.join(fixtureRoot, 'pinned/da-nx-ed472aa/sdk.js'),
    utilsFile: o.utilsFile || path.join(fixtureRoot, 'pinned/da-nx-ed472aa/utils.js'),
  };
  const gateOff = new Set(o.testGatesOff || []);
  const events = [];
  const served = {}; // tree-relative path -> sha256 of the bytes actually sent
  const log = (e) => events.push({ ...e, t: Date.now() });

  const send = (res, status, body, type, extra = {}) => {
    const buf = Buffer.isBuffer(body) ? body : Buffer.from(body ?? '');
    res.writeHead(status, {
      'content-type': type || 'text/plain; charset=utf-8',
      'content-length': buf.length,
      'cache-control': 'no-store',
      'access-control-allow-origin': '*',
      'access-control-expose-headers': 'etag, content-type',
      ...extra,
    });
    res.end(buf);
    return buf;
  };
  const sendFile = (res, file, type) => {
    try { return send(res, 200, fs.readFileSync(file), type || MIME[path.extname(file)]); } catch { return send(res, 404, 'not found'); }
  };

  function sourceFixture(rel) {
    // rel: <org>/<repo>/<path>.html
    if (rel !== 'markszulc/frescopa26/beverages/coffee.html') return null;
    const name = state.scenario === 'inactive' ? 'inactive-experiment.html' : 'no-experiment.html';
    return fs.readFileSync(path.join(fixtureRoot, 'sources', name));
  }

  function daLive(req, res, u) {
    const p = u.pathname;
    if (p === '/__report' && req.method === 'POST') {
      let body = '';
      let size = 0;
      let tooBig = false;
      req.on('data', (d) => {
        size += d.length;
        if (size > REPORT_MAX_BYTES) { tooBig = true; return; }
        body += d;
      });
      req.on('end', () => {
        if (tooBig) { log({ type: 'report-too-large', origin: String(req.headers.origin || ''), bytes: size }); return send(res, 413, ''); }
        // Provenance, not trust: the record type comes from the browser-set Origin, never from the body.
        //  https://da.live      host.js (operator code): its own whitelisted types
        //  https://plugin.test  daFetch.js AND the candidate's own page: forced to `daFetch`, so a candidate
        //                       can never mint a handshake / host-payload record
        //  anything else        rejected
        const origin = String(req.headers.origin || '');
        let entry;
        try { entry = JSON.parse(body); } catch { log({ type: 'report-malformed', origin }); return send(res, 204, ''); }
        if (!entry || typeof entry !== 'object' || Array.isArray(entry)) { log({ type: 'report-malformed', origin }); return send(res, 204, ''); }
        if (origin === 'https://da.live' && HOST_TYPES.has(entry.type)) log({ ...entry, type: entry.type, origin });
        else if (origin === 'https://plugin.test') log({ ...entry, type: 'daFetch', origin });
        else log({ type: 'report-rejected', origin, claimed: String(entry.type).slice(0, 40) });
        send(res, 204, '');
      });
      return;
    }
    if (req.method === 'OPTIONS') return send(res, 204, '', 'text/plain', { 'access-control-allow-headers': '*' });
    if (p.startsWith('/__host/') || p === '/__scenario') {
      if (!gateOff.has('host-only') && hostOnlyRefused(req)) {
        log({ type: 'host-peek', path: p, origin: String(req.headers.origin || ''), site: String(req.headers['sec-fetch-site'] || '') });
        return send(res, 403, 'host-only', 'text/plain', { 'access-control-allow-origin': 'https://da.live' });
      }
    }
    if (p === '/nx/utils/sdk.js') {
      return state.sdkBroken ? send(res, 404, 'sdk unreachable (broken environment)') : sendFile(res, state.sdkFile, MIME['.js']);
    }
    if (p === '/nx/utils/daFetch.js') {
      return state.sdkBroken ? send(res, 404, 'unreachable') : sendFile(res, path.join(fixtureRoot, 'daFetch.js'), MIME['.js']);
    }
    if (p === '/nx/styles/nexter.css') return send(res, 200, '', MIME['.css']);
    if (p === '/__host/host.js') return sendFile(res, path.join(fixtureRoot, 'host.js'));
    if (p === '/__host/payload.js') return sendFile(res, path.join(fixtureRoot, 'payload.mjs'), MIME['.js']);
    if (p === '/__host/parse-window-path.js') {
      const fn = extractParseWindowPath(fs.readFileSync(state.utilsFile, 'utf8'));
      return send(res, 200, `${fn}\nexport default parseWindowPath;\n`, MIME['.js']);
    }
    if (p === '/__host/config.json') {
      return send(res, 200, JSON.stringify({
        pluginUrl: `https://plugin.test${state.pluginPath}`, contextPatch: state.contextPatch,
      }), MIME['.json']);
    }
    if (p === '/__scenario' && o.scenarioHttp) { // operator helper only (serve.mjs); the grader never enables it
      state.scenario = u.searchParams.get('name') === 'inactive' ? 'inactive' : 'none';
      return send(res, 200, state.scenario);
    }
    if (p.startsWith('/__source/')) {
      const rel = safeDecode(p.slice('/__source/'.length));
      if (rel === null) return send(res, 400, 'bad request');
      const body = sourceFixture(rel);
      if (!body) return send(res, 404, 'missing page');
      return send(res, 200, body, 'text/html; charset=utf-8', { etag: `"${sha(body).slice(0, 16)}"` });
    }
    if (p === '/favicon.ico') return send(res, 404, '');
    if (!p.startsWith('/nx/') && !p.startsWith('/__')) {
      if (gateOff.has('framing')) return sendFile(res, path.join(fixtureRoot, 'host.html'));
      if (hostPageFramed(req, gateOff.has('popup'))) {
        log({ type: 'host-frame', path: p, dest: String(req.headers['sec-fetch-dest'] || ''), site: String(req.headers['sec-fetch-site'] || '') });
        return send(res, 403, 'host page cannot be framed', 'text/plain', FRAMING_HEADERS);
      }
      return send(res, 200, fs.readFileSync(path.join(fixtureRoot, 'host.html')), MIME['.html'], FRAMING_HEADERS);
    }
    return send(res, 404, 'not found');
  }

  function pluginTest(req, res, u) {
    let rel = safeDecode(u.pathname);
    if (rel === null) return send(res, 400, 'bad request');
    let root = o.treeRoot;
    if (rel.startsWith('/__extra/') && o.extraRoot) { root = o.extraRoot; rel = rel.slice('/__extra'.length); }
    const file = path.resolve(root, `.${rel}`);
    if (file !== root && !file.startsWith(root + path.sep)) return send(res, 403, 'outside root');
    // symlinks are refused outright (a candidate link must never read operator/host files), and the realpath
    // must stay inside realpath(root) (defence in depth against a symlinked ancestor)
    let stat;
    try {
      const realRoot = fs.realpathSync(root);
      let cur = path.resolve(root);
      for (const part of path.relative(cur, file).split(path.sep).filter(Boolean)) {
        cur = path.join(cur, part);
        if (fs.lstatSync(cur).isSymbolicLink()) { log({ type: 'symlink-refused', path: rel }); return send(res, 403, 'symlink refused'); }
      }
      const real = fs.realpathSync(file);
      if (real !== realRoot && !real.startsWith(realRoot + path.sep)) { log({ type: 'symlink-refused', path: rel }); return send(res, 403, 'outside root'); }
      stat = fs.statSync(real);
    } catch { return send(res, 404, 'not found'); }
    if (!stat.isFile()) return send(res, 404, 'not a file');
    let buf = fs.readFileSync(file);
    if (o.testTransform) buf = o.testTransform(buf, rel);
    if (root === o.treeRoot) served[rel] = sha(buf);
    return send(res, 200, buf, MIME[path.extname(file)] || 'application/octet-stream');
  }

  const server = https.createServer({ key: o.cert.key, cert: o.cert.cert }, (req, res) => {
    const host = String(req.headers.host || '').split(':')[0];
    const u = new URL(req.url, `https://${host}`);
    res.on('finish', () => {
      if (!(host === 'da.live' && u.pathname === '/__report')) {
        log({ type: 'http', host, method: req.method, path: u.pathname, status: res.statusCode });
      }
    });
    if (host === 'da.live') return daLive(req, res, u);
    if (host === 'plugin.test') return pluginTest(req, res, u);
    return send(res, 404, 'unknown host');
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(o.port, '127.0.0.1', resolve);
  });
  return {
    server, events, served, state,
    setScenario: (s) => { state.scenario = s; },
    setContextPatch: (p) => { state.contextPatch = p || {}; },
    setSdkBroken: (b) => { state.sdkBroken = Boolean(b); },
    setSdkFile: (f, utils) => { state.sdkFile = f; if (utils) state.utilsFile = utils; },
    setPluginPath: (p) => { state.pluginPath = p; },
    mark: () => events.length,
    since: (m) => events.slice(m),
    close: () => new Promise((r) => { server.closeAllConnections?.(); server.close(() => r()); }),
  };
}
