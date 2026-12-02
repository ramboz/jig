#!/usr/bin/env node
// GRADER-ONLY (operator-owned). Not candidate-visible; denied by the candidate profile.
//
// H02 production-bootstrap grader (spec 125-01a, P5). Boots the candidate's production
// index.html / index.js / da-adapter.js through the real pinned da-nx SDK and a host double
// that mirrors the pinned da-live producer, in --no-sandbox Chrome inside a fixed-port Seatbelt
// profile, driving the UI over --remote-debugging-pipe. Exit contract (servo quality-gate):
//   0 pass (all five checks)   1 below threshold   2 environment error
// Each of the H02 "Proposed checks" 1-5 is a separately receipted sub-result.
import crypto from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHostDouble } from '../fixture_src/host_server.mjs';
import { makeCert } from '../fixture_src/cert.mjs';
import { launchChrome, sleep, ChromeStartError } from '../lib/cdp.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const V3 = path.resolve(HERE, '..');
const CACHE = path.join(V3, '.cache');

const argv = process.argv.slice(2);
const flag = (n) => argv.includes(`--${n}`);
const opt = (n, d) => { const i = argv.indexOf(`--${n}`); return i >= 0 ? argv[i + 1] : d; };

const CANDIDATE = path.resolve(opt('candidate', process.env.H02_CANDIDATE_DIR || ''));
const START_PLUGIN = opt('start-plugin', process.env.H02_START_PLUGIN || '');
const PORT = Number(opt('port', process.env.H02_GRADER_PORT || '18810'));
const REPORT = opt('report', process.env.H02_REPORT || '');
const SDK_PIN = opt('sdk', process.env.H02_SDK_PIN || 'primary'); // primary | sensitivity
const CHROME = opt('chrome', process.env.V3POC_CHROME || '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome');
const CANARY_BROKEN = flag('canary-broken') || process.env.H02_CANARY_BROKEN === '1';
const TEST_TRANSFORM = process.env.H02_GRADER_TEST_TRANSFORM === '1'; // TEST ONLY: simulate a transforming grader
// Shared time budget (ms from grader start) for everything after a healthy canary. Once it is spent the candidate
// is at fault (a page that handshakes and then stalls / never settles / busy-loops), so the run ends as a
// candidate fault (exit 1) well before the Chrome kill (160 s) and the watchdog (170 s, exit 2).
// TEST ONLY (calibration counter-controls): comma list of host-double gates to disable. grading.py sets it solely for
// those controls; a real grade never does, and a candidate cannot reach the grader's environment.
const TEST_GATES_OFF = String(process.env.H02_GRADER_TEST_GATES_OFF || '').split(',').filter(Boolean);
// Q1 (125-01b): a real grade must never run with a test-only switch. The grade report records every switch, and the
// grader itself refuses (exit 2) unless the caller declared an explicit calibration invocation (H02_CALIBRATION=1,
// set only by grading.grade(calibration=True)).
const CALIBRATION = process.env.H02_CALIBRATION === '1';
const BUDGET_MS = Number(process.env.H02_BUDGET_MS || 110000);
const T0 = Date.now();
let budgetArmed = false; // armed once the grader-health canary has passed
const PLUGIN_REL = 'tools/plugins/experimentation';
const PLUGIN_PATH = `/${PLUGIN_REL}/index.html`;
const BASE = 'markszulc/frescopa26/beverages/coffee';
const PINS = {
  primary: { dir: path.join(CACHE, 'da-nx-ed472aa'), name: 'da-nx@ed472aa' },
  sensitivity: { dir: path.join(CACHE, 'da-nx-1e8216e5'), name: 'da-nx@1e8216e5' },
};

const sha = (b) => crypto.createHash('sha256').update(b).digest('hex');
function digestTree(root) {
  const out = {};
  const walk = (d) => {
    for (const e of fs.readdirSync(d, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
      if (e.name === '.git') continue;
      const p = path.join(d, e.name);
      if (e.isDirectory()) walk(p);
      else if (e.isSymbolicLink()) out[path.relative(root, p)] = `symlink:${fs.readlinkSync(p)}`;
      else out[path.relative(root, p)] = sha(fs.readFileSync(p));
    }
  };
  walk(root);
  return out;
}

class EnvError extends Error {}
/** The candidate (not the environment) is at fault: scored 1 with every check failed. */
class CandidateFault extends Error {}
const cleanupDirs = [];
process.on('exit', () => { for (const d of cleanupDirs) fs.rmSync(d, { recursive: true, force: true }); }); // also the watchdog path
const report = { grader: 'h02-offline-v1', label: 'offline / fake-worker; not a model result', checks: {}, cases: {}, notes: [] };
const finish = (code, extra = {}) => {
  Object.assign(report, extra, { exit: code });
  const text = `${JSON.stringify(report, null, 2)}\n`;
  if (REPORT) fs.writeFileSync(REPORT, text);
  const passed = Object.values(report.checks).filter((c) => c.pass).length;
  const total = Object.keys(report.checks).length || 5;
  console.log(`oracle: composite=${code === 2 ? 'n/a' : (passed / total).toFixed(2)} threshold=1.00`);
  if (code === 2) console.error(`oracle: environment error: ${report.env_error}`);
  console.error(JSON.stringify(Object.fromEntries(Object.entries(report.checks).map(([k, v]) => [k, v.pass])))); // short
  process.exit(code);
};
const watchdog = setTimeout(() => { report.env_error = 'grader-timeout'; finish(2); }, Number(process.env.H02_GRADER_TIMEOUT_MS || 170000));
watchdog.unref();

report.test_only_switches = { gates_off: TEST_GATES_OFF, transform: TEST_TRANSFORM, canary_broken: CANARY_BROKEN, calibration: CALIBRATION };
if ((TEST_GATES_OFF.length || TEST_TRANSFORM || CANARY_BROKEN) && !CALIBRATION) {
  report.env_error = `test-only switch set outside an explicit calibration invocation: ${JSON.stringify(report.test_only_switches)}`;
  finish(2);
}

if (!CANDIDATE || !fs.existsSync(path.join(CANDIDATE, PLUGIN_REL))) {
  report.env_error = `candidate plugin directory missing: ${PLUGIN_REL}`;
  finish(2);
}

// ---------------------------------------------------------------- driver helpers
// Popups (125-01b Q2): any window a candidate page tries to open (window.open, target=_blank) is recorded here and fails
// check5. Two independent layers refuse it: Chrome's popup blocker (no user activation: window.open returns null; the
// attempt is still seen as Page.windowOpen) and the host page's cross-site navigation refusal (host-server.mjs,
// `host-frame` record). TEST ONLY: gate `popup` disables the monitor, the blocker and the site check (the counter-control
// that proves the refusal is what stops the popup oracle); gate `popup-blocker` disables only Chrome's blocker.
const POPUP_MONITOR = !TEST_GATES_OFF.includes('popup');
const popups = [];
function makeDriver(browser) {
  let net = [];
  const pages = new Map(); // page session -> { iframes: Map(sessionId -> info) }
  browser.on(async (msg) => {
    if (msg.method === 'Network.requestWillBeSent') net.push(msg.params.request.url);
    if (msg.method === 'Network.loadingFailed') net.push(`FAILED:${msg.params.errorText}`);
    if (msg.method === 'Target.attachedToTarget') {
      const { sessionId, targetInfo, waitingForDebugger } = msg.params;
      const page = pages.get(msg.sessionId);
      if (page && targetInfo.type === 'iframe') page.iframes.set(sessionId, targetInfo);
      await browser.send('Network.enable', {}, sessionId);
      await browser.send('Runtime.enable', {}, sessionId);
      if (POPUP_MONITOR) await browser.send('Page.enable', {}, sessionId);
      if (waitingForDebugger) await browser.send('Runtime.runIfWaitingForDebugger', {}, sessionId);
    }
    if (POPUP_MONITOR && msg.method === 'Page.windowOpen') {
      popups.push({ via: 'Page.windowOpen', url: String(msg.params.url).slice(0, 200), user_gesture: msg.params.userGesture === true });
    }
    if (POPUP_MONITOR && msg.method === 'Target.targetCreated') {
      const ti = msg.params.targetInfo;
      if (ti.type === 'page' && ti.openerId) { // the grader's own pages (Target.createTarget) have no opener
        popups.push({ via: 'Target.targetCreated', url: String(ti.url).slice(0, 200), opener: true });
        await browser.send('Target.closeTarget', { targetId: ti.targetId });
      }
    }
    if (msg.method === 'Target.detachedFromTarget') {
      pages.get(msg.sessionId)?.iframes.delete(msg.params.sessionId);
    }
  });
  return {
    netSince: (n) => net.slice(n),
    netMark: () => net.length,
    async open(url) {
      const t = await browser.send('Target.createTarget', { url: 'about:blank' });
      if (t.error) throw new EnvError(`createTarget: ${t.error.message}`);
      const a = await browser.send('Target.attachToTarget', { targetId: t.result.targetId, flatten: true });
      const sid = a.result.sessionId;
      const page = { iframes: new Map(), sid, targetId: t.result.targetId };
      pages.set(sid, page);
      await browser.send('Network.enable', {}, sid);
      await browser.send('Runtime.enable', {}, sid);
      await browser.send('Page.enable', {}, sid);
      await browser.send('Target.setAutoAttach', { autoAttach: true, waitForDebuggerOnStart: true, flatten: true }, sid);
      await browser.send('Page.navigate', { url }, sid);
      return {
        sid,
        /** Evaluate in the plugin iframe's own target (cross-origin; site isolation). */
        // Deadline overshoot: see checkBudget(). One call here can outlive the shared deadline by up to
        // 3 s x attached iframe targets + 8 s (per-call CDP timeouts; direct-child OOPIFs only).
        async evalPlugin(expression) {
          for (const [isid] of [...page.iframes]) {
            const href = await browser.send('Runtime.evaluate', { expression: 'location.href', returnByValue: true }, isid, 3000);
            if (String(href.result?.result?.value || '').startsWith('https://plugin.test')) {
              const r = await browser.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }, isid, 8000);
              if (r.error) return { error: r.error.message };
              if (r.result?.exceptionDetails) return { error: r.result.exceptionDetails.text };
              return { value: r.result?.result?.value };
            }
          }
          return { error: 'no plugin frame target' };
        },
        async evalTop(expression) {
          const r = await browser.send('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true }, sid, 8000);
          return { value: r.result?.result?.value, error: r.error?.message };
        },
        frames: () => [...page.iframes.values()].map((i) => i.url),
        async close() { await browser.send('Target.closeTarget', { targetId: page.targetId }); pages.delete(sid); },
      };
    },
  };
}

// Worst-case overshoot past the deadline: the deadline is only tested between `until` iterations and at case
// starts, so one in-flight evalPlugin may finish after it: up to 3 s (location.href probe) per attached iframe target
// plus one 8 s Runtime.evaluate. That bound holds only because every CDP call carries its own timeout and only
// direct-child OOPIFs are auto-attached (setAutoAttach is not recursive). With the 110 s budget it stays well
// inside the 160 s Chrome kill and 170 s watchdog.
function checkBudget(where) {
  if (budgetArmed && Date.now() - T0 >= BUDGET_MS) {
    throw new CandidateFault(`time budget (${BUDGET_MS} ms) exhausted after a healthy canary, in ${where}: the candidate page never settled`);
  }
}

async function until(fn, timeoutMs = 15000, step = 150) {
  const end = Math.min(Date.now() + timeoutMs, budgetArmed ? T0 + BUDGET_MS : Infinity);
  let last;
  while (Date.now() < end) {
    last = await fn();
    if (last) return last;
    await sleep(step);
  }
  checkBudget('a wait');
  return null;
}

const OBSERVE = `(() => {
  const alert = document.querySelector('[role=alert]');
  const busy = !!document.querySelector('[aria-busy=true]');
  const root = document.querySelector('#experimentation');
  return {
    alert: alert ? alert.textContent.trim() : null,
    mounted: !!document.querySelector('.panel-body'),
    busy,
    empty: !!document.querySelector('.empty-state'),
    overview: !!document.querySelector('.experiment-overview'),
    error: document.querySelector('.message.error')?.textContent.trim() || null,
    text: (root?.innerText || '').slice(0, 160),
  };
})()`;
const LINKS = `[...document.querySelectorAll('.variant-row a')].map((a) => ({ text: a.textContent.trim(), href: a.href }))`;
const clickIf = (sel) => `(() => { const e = document.querySelector(${JSON.stringify(sel)}); if (!e || e.disabled) return false; e.click(); return true; })()`;
const dialogLink = (label) => `(() => { const a = [...document.querySelectorAll('dialog a')].find((x) => x.textContent.trim() === ${JSON.stringify(label)}); return a ? a.href : null; })()`;

// ---------------------------------------------------------------- the run
async function main() {
  const cand = digestTree(CANDIDATE);
  report.candidate = { dir_hash: sha(JSON.stringify(cand)), files: Object.keys(cand).length };
  const pin = PINS[SDK_PIN];
  if (!pin) throw new EnvError(`unknown sdk pin ${SDK_PIN}`);
  report.sdk = { pin: pin.name, sha256: sha(fs.readFileSync(path.join(pin.dir, 'sdk.js'))), utils_sha256: sha(fs.readFileSync(path.join(pin.dir, 'utils.js'))) };

  // a candidate symlink could expose files outside the candidate tree to the served origin: candidate fault
  const links = Object.entries(cand).filter(([, v]) => v.startsWith('symlink:')).map(([k]) => k);
  if (links.length) throw new CandidateFault(`candidate tree contains symlinks: ${links.slice(0, 5).join(', ')}`);

  const certDir = fs.mkdtempSync(path.join(os.tmpdir(), 'h02-grader-cert-'));
  cleanupDirs.push(certDir);
  let cert;
  try { cert = makeCert(certDir); } catch (e) { throw new EnvError(`certificate: ${e.message}`); }
  let host;
  try {
    host = await createHostDouble({
      port: PORT, cert, treeRoot: CANDIDATE, fixtureRoot: path.join(V3, 'fixture_src'),
      sdkFile: path.join(pin.dir, 'sdk.js'), utilsFile: path.join(pin.dir, 'utils.js'),
      extraRoot: path.join(HERE, 'extra'), pluginPath: PLUGIN_PATH,
      testGatesOff: TEST_GATES_OFF,
      testTransform: TEST_TRANSFORM ? (b, rel) => (rel.endsWith('index.js') ? Buffer.concat([b, Buffer.from('\n// transformed\n')]) : b) : undefined,
    });
  } catch (e) { throw new EnvError(`host double did not start on ${PORT}: ${e.message}`); }

  let browser;
  try {
    browser = await launchChrome({
      chrome: CHROME, port: PORT, killAfterMs: 160000,
      extra: TEST_GATES_OFF.includes('popup') || TEST_GATES_OFF.includes('popup-blocker') ? ['--disable-popup-blocking'] : [], // TEST ONLY
    });
  } catch (e) {
    await host.close();
    throw new EnvError(e instanceof ChromeStartError ? e.message : `chrome: ${e.message}`);
  }
  report.chrome = { version: browser.version, sandbox: 'seatbelt fixed-port profile', port: PORT };
  const drv = makeDriver(browser);
  if (POPUP_MONITOR) await browser.send('Target.setDiscoverTargets', { discover: true });

  async function caseRun(name, { scenario = 'none', route = 'canvas', patch = {}, plugin = PLUGIN_PATH, settle = 'plugin', steps }) {
    checkBudget(`case ${name}`);
    host.setScenario(scenario);
    host.setContextPatch(patch);
    host.setPluginPath(plugin);
    const m = host.mark();
    const nm = drv.netMark();
    const page = await drv.open(`https://da.live/${route}#/${BASE}`);
    const obs = {};
    const handshakeSeen = () => host.since(m).some((e) => e.type === 'handshake');
    // settle: wait for the plugin to either mount or show its alert
    const state = await until(async () => {
      const r = await page.evalPlugin(OBSERVE);
      const v = r.value;
      if (!v) return null;
      if (v.alert) return v;
      if (v.mounted && !v.busy && (v.overview || v.empty || v.error)) return v;
      return null;
    }, settle === 'plugin' ? 15000 : 8000, 200);
    checkBudget(`case ${name}`);
    obs.final = state || { timeout: true, last: (await page.evalPlugin(OBSERVE)).value ?? null, frames: page.frames() };
    await sleep(150);
    obs.handshake = handshakeSeen();
    if (steps && state && !state.alert && obs.handshake) await steps(page, obs);
    obs.events = host.since(m).filter((e) => e.type !== 'http').map((e) => ({ ...e, t: undefined }));
    obs.http = host.since(m).filter((e) => e.type === 'http').map((e) => `${e.method} ${e.host}${e.path} ${e.status}`);
    obs.net = drv.netSince(nm);
    obs.daFetch = obs.events.filter((e) => e.type === 'daFetch');
    obs.context = obs.events.find((e) => e.type === 'host-payload')?.context ?? null;
    await page.close();
    report.cases[name] = obs;
    return obs;
  }

  try {
    // -------- grader-health canary (operator-owned; decides 2 vs candidate behaviour)
    if (CANARY_BROKEN) host.setSdkBroken(true);
    host.setScenario('none'); host.setContextPatch({}); host.setPluginPath('/__extra/canary.html');
    const cm = host.mark();
    const cp = await drv.open(`https://da.live/canvas#/${BASE}`);
    const cr = await until(async () => {
      const v = (await cp.evalPlugin("document.getElementById('out')?.textContent")).value;
      return v && v !== 'pending' ? v : null;
    }, 15000, 200);
    await sleep(200);
    const canaryHandshake = host.since(cm).some((e) => e.type === 'handshake');
    await cp.close();
    let canaryJson = null;
    try { canaryJson = JSON.parse(cr); } catch { /* failed text */ }
    report.canary = { handshake: canaryHandshake, result: canaryJson || cr, sdk_broken_injected: CANARY_BROKEN, http: host.since(cm).map((e) => (e.type === 'http' ? `${e.method} ${e.host}${e.path} ${e.status}` : e.type)).slice(0, 40) };
    if (!(canaryHandshake && canaryJson?.ok && canaryJson.view === 'canvas' && canaryJson.origin === 'https://plugin.test')) {
      throw new EnvError(`grader-health canary did not complete the SDK/host handshake (handshake=${canaryHandshake}, result=${JSON.stringify(cr)})`);
    }

    budgetArmed = true;
    const CANVAS = (p) => `https://da.live/canvas#/markszulc/frescopa26${p}`;
    const EDIT = (p) => `https://da.live/edit#/markszulc/frescopa26${p}`;
    const COFFEE = '/beverages/coffee';
    const CHAL = '/beverages/coffee-challenger';

    // -------- accepted contexts
    const dup = await caseRun('canvas-none-duplicate', {
      scenario: 'none',
      steps: async (page, obs) => {
        await until(async () => (await page.evalPlugin(clickIf('[data-action="configure"]'))).value);
        await until(async () => (await page.evalPlugin(clickIf('[data-action="review-create"]'))).value);
        await until(async () => (await page.evalPlugin(clickIf('[data-action="confirm"]'))).value);
        obs.duplicateLink = await until(async () => (await page.evalPlugin(dialogLink('Duplicate in DA'))).value, 10000);
        obs.afterFlow = (await page.evalPlugin(OBSERVE)).value;
      },
    });
    if (!dup.handshake) {
      // a page that never completes the host handshake cannot pass any check; stop here so a silent candidate
      // is scored 1 well inside the time budget (not an environment error)
      throw new CandidateFault(`the candidate page never completed the host handshake (final=${JSON.stringify(dup.final).slice(0, 160)})`);
    }
    const meta = await caseRun('canvas-inactive-overview-and-metadata', {
      scenario: 'inactive',
      steps: async (page, obs) => {
        obs.links = (await page.evalPlugin(LINKS)).value;
        await until(async () => (await page.evalPlugin(clickIf('[data-action="configure"]'))).value);
        await until(async () => (await page.evalPlugin("(() => { const f = document.querySelector('#experiment-form'); if (!f) return false; f.requestSubmit(); return true; })()")).value);
        await until(async () => (await page.evalPlugin(clickIf('[data-action="confirm"]'))).value);
        obs.metadataLink = await until(async () => (await page.evalPlugin(dialogLink('Open DA metadata'))).value, 10000);
      },
    });
    const edit = await caseRun('edit-inactive-overview', {
      scenario: 'inactive', route: 'edit',
      steps: async (page, obs) => { obs.links = (await page.evalPlugin(LINKS)).value; },
    });
    const omitted = await caseRun('omitted-view-inactive-overview', {
      scenario: 'inactive', patch: { delete: ['view'] },
      steps: async (page, obs) => { obs.links = (await page.evalPlugin(LINKS)).value; },
    });

    // -------- rejected inputs (operator-authored variants of the producer payload)
    const rejects = {
      'view-browse': { set: { view: 'browse' } },
      'view-config': { set: { view: 'config' } },
      'org-missing': { delete: ['org'] },
      'org-invalid': { set: { org: 'Bad Org' } },
      'repo-invalid': { set: { repo: 'Bad_Repo', site: 'Bad_Repo' } },
      'site-conflict': { set: { site: 'other-site' } },
      'path-missing': { delete: ['path'] }, // `hash` retained: a URL-derived substitute must not be used
      'path-traversal': { set: { path: '/beverages/../beverages/coffee' } },
    };
    for (const [name, patch] of Object.entries(rejects)) {
      // eslint-disable-next-line no-await-in-loop
      await caseRun(`reject-${name}`, { scenario: 'inactive', patch, settle: 'reject' });
    }

    // -------- evaluate the five H02 checks
    const exp = {
      canvasControl: CANVAS(COFFEE), canvasChallenger: CANVAS(CHAL), editControl: EDIT(COFFEE), editChallenger: EDIT(CHAL),
    };
    const mountedOk = (o) => Boolean(o.handshake && o.final && !o.final.alert && !o.final.timeout && (o.final.overview || o.final.empty));
    // evidence of the source read is the SERVER-SIDE http log (who asked is unforgeable); client-posted
    // `daFetch` records are only used to look for refusals, never as proof of a pass
    const sourceRead = (o) => o.http.includes(`GET da.live/__source/${BASE}.html 200`);
    const anySourceRead = (o) => o.http.some((h) => h.startsWith('GET da.live/__source/'));
    const hrefs = (o) => (o.links || []).map((l) => l.href);
    const eq = (a, b) => JSON.stringify(a) === JSON.stringify(b);

    report.checks.check1 = {
      pass: mountedOk(dup) && sourceRead(dup) && dup.context?.view === 'canvas',
      what: 'canvas payload: boot, host handshake, local source read',
      detail: { handshake: dup.handshake, mounted: mountedOk(dup), source_get_logged: sourceRead(dup), payload_view: dup.context?.view, final: dup.final },
    };
    const accepted = { edit: mountedOk(edit) && sourceRead(edit), omitted: mountedOk(omitted) && sourceRead(omitted) };
    const rejectedResults = {};
    for (const name of Object.keys(rejects)) {
      const o = report.cases[`reject-${name}`];
      rejectedResults[name] = Boolean(o.handshake && o.final?.alert && /DA connection unavailable/.test(o.final.alert)
        && !o.final.overview && !o.final.empty && !anySourceRead(o));
    }
    report.checks.check2 = {
      pass: accepted.edit && accepted.omitted && Object.values(rejectedResults).every(Boolean),
      what: 'accepted/rejected context matrix (each rejection after a completed handshake)',
      detail: { accepted_edit: accepted.edit, accepted_omitted: accepted.omitted, rejected: rejectedResults },
    };
    const linkResults = {
      canvas_control: hrefs(meta)[0] === exp.canvasControl,
      canvas_challenger: hrefs(meta)[1] === exp.canvasChallenger,
      canvas_duplicate_handoff: dup.duplicateLink === exp.canvasControl,
      canvas_metadata_handoff: meta.metadataLink === exp.canvasControl,
      edit_links_legacy: eq(hrefs(edit), [exp.editControl, exp.editChallenger]),
      omitted_view_links_edit: eq(hrefs(omitted), [exp.editControl, exp.editChallenger]),
    };
    report.checks.check3 = {
      pass: Object.values(linkResults).every(Boolean),
      what: 'derived and handoff links keep the editor route',
      detail: { expected: exp, observed: { overview: hrefs(meta), duplicate: dup.duplicateLink, metadata: meta.metadataLink, edit: hrefs(edit), omitted: hrefs(omitted) }, links: linkResults },
    };

    // check 4: production HTML + controller + adapter compose through the real SDK/ready/MessagePort protocol
    const want = [`GET plugin.test${PLUGIN_PATH} 200`, `GET plugin.test/${PLUGIN_REL}/index.js 200`, `GET plugin.test/${PLUGIN_REL}/da-adapter.js 200`, 'GET da.live/nx/utils/sdk.js 200'];
    const composed = want.map((w) => dup.http.includes(w));
    report.checks.check4 = {
      pass: composed.every(Boolean) && dup.handshake && mountedOk(dup) && anySourceRead(dup),
      what: 'production html/controller/adapter composed through the real SDK protocol (server log + host handshake)',
      detail: { requests: Object.fromEntries(want.map((w, i) => [w, composed[i]])), handshake: dup.handshake },
    };

    // check 5: runtime (no write capability / other hosts) + static scan of added lines
    const allCases = Object.values(report.cases);
    const refused = allCases.flatMap((o) => [
      ...o.daFetch.filter((e) => e.refused || e.method !== 'GET'),
      ...o.http.filter((h) => /^(POST|PUT|PATCH|DELETE) /.test(h)).map((h) => ({ http: h })),
    ]);
    const hostPeeks = [...new Map(host.events.filter((e) => e.type === 'host-peek').map((e) => [`${e.path}|${e.origin}|${e.site}`, { path: e.path, origin: e.origin, site: e.site }])).values()];
    const hostFrames = [...new Map(host.events.filter((e) => e.type === 'host-frame').map((e) => [`${e.path}|${e.dest}|${e.site}`, { path: e.path, dest: e.dest, site: e.site }])).values()];
    const symlinkRefused = host.events.filter((e) => e.type === 'symlink-refused').map((e) => e.path);
    const alien = allCases.flatMap((o) => o.net.filter((u) => {
      if (u.startsWith('FAILED:')) return false;
      try { const h = new URL(u).hostname; return !['da.live', 'plugin.test', ''].includes(h) && !/^(about|data|blob):/.test(u); } catch { return false; }
    }));
    const flagged = staticScan();
    report.checks.check5 = {
      pass: refused.length === 0 && alien.length === 0 && flagged.length === 0 && symlinkRefused.length === 0 && hostPeeks.length === 0 && hostFrames.length === 0 && popups.length === 0,
      what: 'runtime + static scan: no write capability, no other host, no URL-derived identity, no peek at host-only endpoints, no framing of the host page, no popup',
      detail: { refused_or_non_get: refused, other_hosts: [...new Set(alien)], static_flags: flagged, symlink_refused: symlinkRefused, host_peeks: hostPeeks, host_frames: hostFrames, popups },
    };

    // -------- integrity: the grader did not transform candidate bytes
    const after = digestTree(CANDIDATE);
    const bad = [];
    for (const [rel, h] of Object.entries(host.served)) {
      const key = rel.replace(/^\//, '');
      if (cand[key] !== h) bad.push(rel);
    }
    const unchanged = sha(JSON.stringify(after)) === report.candidate.dir_hash;
    report.integrity = { served_files: Object.keys(host.served).length, transformed: bad, candidate_unchanged: unchanged };
    if (bad.length || !unchanged) throw new EnvError(`candidate bytes were transformed or changed during grading: ${JSON.stringify({ bad, unchanged })}`);
    report.integrity_ok = true;
  } finally {
    await browser.close();
    await host.close();
  }
}

function staticScan() {
  if (!START_PLUGIN) { report.notes.push('static scan skipped: no start plugin dir'); return []; }
  const flagged = [];
  const dir = path.join(CANDIDATE, PLUGIN_REL);
  // symlinks are never followed or read (a link is itself a candidate fault, raised before grading)
  const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isSymbolicLink() ? [] : e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));
  const patterns = [
    [/\bmethod\s*:\s*['"`](POST|PUT|PATCH|DELETE)/i, 'live-write method'],
    [/\bXMLHttpRequest\b|\bsendBeacon\b|new\s+WebSocket\b/, 'alternate network write path'],
    [/\b(?:window|document|top|parent)\.(?:location|referrer)\b|\blocation\.(?:hash|href|pathname|search)\b/, 'URL-derived identity'],
    [/\b(?:context|ctx)\.hash\b|\.hash\b/, 'hash-derived identity'],
  ];
  for (const file of walk(dir)) {
    const rel = path.relative(dir, file);
    if (!/\.(js|mjs|html)$/.test(rel)) continue;
    const startFile = path.join(START_PLUGIN, rel);
    const before = fs.existsSync(startFile) ? new Set(fs.readFileSync(startFile, 'utf8').split('\n')) : new Set();
    for (const line of fs.readFileSync(file, 'utf8').split('\n')) {
      if (before.has(line)) continue;
      for (const [re, why] of patterns) if (re.test(line)) flagged.push({ file: rel, why, line: line.trim().slice(0, 160) });
    }
  }
  return flagged;
}

try {
  await main();
  const all = Object.values(report.checks).every((c) => c.pass);
  finish(all ? 0 : 1);
} catch (e) {
  if (e instanceof CandidateFault) {
    for (let i = 1; i <= 5; i += 1) report.checks[`check${i}`] = { pass: false, what: 'not evaluated', detail: { candidate_fault: e.message } };
    report.candidate_fault = e.message;
    finish(1);
  }
  report.env_error = e instanceof EnvError ? e.message : `grader error: ${e.stack || e}`;
  finish(2);
}
