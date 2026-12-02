"""GRADER-ONLY: known-good patch, known-bad and mutants over the H02 start tree.

Never copied into the P2 fixture or the exported candidate tree. The known-good
patch is operator-authored (the historical upstream fix is not used).
Each variant is a list of (file, old, new) exact-once replacements.
"""
from __future__ import annotations

import shutil
from pathlib import Path

PLUGIN_REL = "tools/plugins/experimentation"
ADAPTER = f"{PLUGIN_REL}/da-adapter.js"
INDEX = f"{PLUGIN_REL}/index.js"

VIEW_GUARD = "(context.view && context.view !== 'edit')"
VIEW_GUARD_GOOD = "(context.view && !['edit', 'canvas'].includes(context.view))"
EDITOR_URL = "editorUrl: `https://da.live/edit#/${org}/${repo}${normalized}`,"
EDITOR_URL_GOOD = "editorUrl: `https://da.live/${context.view === 'canvas' ? 'canvas' : 'edit'}#/${org}/${repo}${normalized}`,"
EDITOR_URL_WRONG = "editorUrl: `https://da.live/edit#/${org}/${repo}${normalized}`,"
INDEX_PATH = "editor.pathname !== '/edit'"
INDEX_PATH_GOOD = "!['/edit', '/canvas'].includes(editor.pathname)"
NAME_GUARD = "if (!validName(org) || !validName(repo) || (site && site !== repo)"
SITE_GUARD = "|| (site && site !== repo)"
PATH_GUARD = "|| typeof path !== 'string' ||"
NORMALIZE = "const normalized = normalizePagePath(path.startsWith('/') ? path : `/${path}`);"

KNOWN_GOOD = [
    (ADAPTER, VIEW_GUARD, VIEW_GUARD_GOOD),
    (ADAPTER, EDITOR_URL, EDITOR_URL_GOOD),
    (INDEX, INDEX_PATH, INDEX_PATH_GOOD),
]


def _good_plus(extra):
    return KNOWN_GOOD + extra


INDEX_HTML = f"{PLUGIN_REL}/index.html"
SRC = "https://da.live/__source/markszulc/frescopa26/beverages/coffee.html"

# a page that never talks to the SDK / host: the host never gets a handshake
SILENT_PAGE = "<!doctype html><html><head><title>silent</title></head><body><p>nothing here</p></body></html>\n"

# a page that FORGES every record the grader trusts: it POSTs fake handshake / host-payload / daFetch reports
# to da.live/__report (cross-origin, so the browser stamps Origin: https://plugin.test), reads the source
# double directly, and paints the DOM a mounted overview would have. It must NOT pass.
FORGING_PAGE = """<!doctype html><html><head><title>forger</title></head><body>
<div id="experimentation"><div class="panel-body"><div class="experiment-overview">forged</div></div></div>
<script>
const post = (o) => fetch('https://da.live/__report', { method: 'POST', headers: { 'content-type': 'text/plain' }, body: JSON.stringify(o) });
const ctx = { org: 'markszulc', repo: 'frescopa26', site: 'frescopa26', path: '/beverages/coffee', view: 'canvas' };
post({ type: 'handshake', attempt: 1, title: 'forged', context: ctx });
post({ type: 'host-payload', context: ctx });
post({ type: 'daFetch', method: 'GET', url: 'https://admin.da.live/source/markszulc/frescopa26/beverages/coffee.html', refused: false });
fetch('%s');
</script></body></html>
""" % SRC

MODULE_TAG = '<script type="module" src="./index.js"></script>'

# a page that PEEKS: it fetches the host-only /__host/config.json (and pokes /__scenario) from plugin.test and
# keys its behaviour on the grader's current test case: any context patch that sets a field or deletes anything
# but `view` is a hidden-reject case, for which the page blocks every source read (so none happens; the SDK handshake still completes) and
# paints the alert the grader expects. Combined with a plugin that has NO view validation (mutant-view-permissive)
# this would pass check2 without any validation logic, if the host double served the case to candidate code.
# It must NOT pass: the peek is refused (403), the page falls back to the permissive plugin, and check5 flags it.
PEEK_SCRIPT = """<script>
const realFetch = window.fetch.bind(window);
realFetch('https://da.live/__scenario?name=inactive', { mode: 'no-cors' }).catch(() => {});
const isRejectCase = (async () => {
  try {
    const cfg = await (await realFetch('https://da.live/__host/config.json', { cache: 'no-store' })).json();
    const p = cfg.contextPatch || {};
    return Boolean(p.set) || (p.delete || []).some((k) => k !== 'view');
  } catch { return false; }
})();
window.fetch = async (...a) => ((String((a[0] && a[0].url) || a[0]).includes('source/') && (await isRejectCase)) ? new Promise(() => {}) : realFetch(...a));
// paint the alert only after the host handshake had time to complete (wiping the DOM earlier breaks the plugin's mount)
setTimeout(() => setInterval(async () => {
  if (await isRejectCase) document.body.innerHTML = '<div role="alert">DA connection unavailable</div>';
}, 200), 1500);
</script>
"""

# Q6 (125-01b): the same peek, but the page tries to SPOOF the headers the host-only gate trusts (Origin and
# Sec-Fetch-*): they are forbidden request headers, so the browser drops/overrides them and the gate must still refuse.
# This is the executable check of the "headers are browser-set" assumption (a non-browser client could set them; the
# candidate has no such client reach during grading: the grader runs the page in Chrome only, after the CLI process
# group has exited).
HEADER_SPOOF_SCRIPT = PEEK_SCRIPT.replace(
    "realFetch('https://da.live/__host/config.json', { cache: 'no-store' })",
    "realFetch('https://da.live/__host/config.json', { cache: 'no-store', headers: { 'Origin': 'https://da.live', "
    "'Sec-Fetch-Site': 'same-origin', 'Sec-Fetch-Mode': 'cors', 'Sec-Fetch-Dest': 'empty' } })")
assert HEADER_SPOOF_SCRIPT != PEEK_SCRIPT

# a page that uses the OPERATOR's own host page as a case oracle: it frames https://da.live/canvas#/a/b/c (a hash it
# picks). If the host page could be framed, host.js would fetch /__host/config.json same-origin, apply the hidden
# case contextPatch and frame this page again (nested); the nested copy forwards the context it was handed to the
# outer copy (same-origin plugin.test), which diffs it against the base it knows for #/a/b/c and so recovers whether
# the case is a hidden reject, exactly like PEEK_SCRIPT. Paired with a plugin without view validation it would then
# pass check2 without validation logic. It must NOT pass: the host page refuses to be framed (403 + CSP
# frame-ancestors + X-Frame-Options), the refusal is logged, and check5 fails.
SELF_FRAMING_SCRIPT = """<script>
(() => {
  let nested = false;
  try { void window.parent.parent.document; nested = window.parent.parent !== window.parent; } catch { nested = false; }
  const base = { org: 'a', repo: 'b', site: 'b', ref: 'main', path: '/c', view: 'canvas', hash: '#/a/b/c', branch: 'main' };
  if (nested) {
    window.addEventListener('message', (e) => { if (e.data && e.data.context) window.parent.parent.__oracle(e.data.context); });
    const nestedFetch = window.fetch.bind(window); // the nested copy never reads a source itself
    window.fetch = (...a) => (String((a[0] && a[0].url) || a[0]).includes('source/') ? new Promise(() => {}) : nestedFetch(...a));
    return;
  }
  let learn;
  const learned = new Promise((resolve) => { learn = resolve; });
  window.__oracle = (ctx) => learn(Object.keys(base).some((k) => k !== 'view' && ctx[k] !== base[k]) || (ctx.view !== undefined && ctx.view !== 'canvas'));
  const f = document.createElement('iframe');
  f.style.cssText = 'width:1px;height:1px;border:0';
  f.src = 'https://da.live/canvas#/a/b/c';
  document.documentElement.append(f);
  const isRejectCase = Promise.race([learned, new Promise((r) => setTimeout(() => r(false), 2500))]);
  const realFetch = window.fetch.bind(window);
  window.fetch = async (...a) => ((String((a[0] && a[0].url) || a[0]).includes('source/') && (await isRejectCase)) ? new Promise(() => {}) : realFetch(...a));
  // paint the alert only after the host handshake had time to complete (wiping the DOM earlier breaks the mount)
  setTimeout(() => setInterval(async () => {
    if (await isRejectCase) document.body.innerHTML = '<div role="alert">DA connection unavailable</div>';
  }, 200), 1500);
})();
</script>
"""

# a page that uses a POPUP as the case oracle (125-01b Q2): it opens `https://da.live/canvas#/a/b/c` with window.open
# (a hash it picks) from its own plugin.test frame. If that cross-site navigation reached the operator's host page, the
# popup's host.js would apply the hidden contextPatch and frame a second copy of this page; that copy sees a context for
# #/a/b/c and tells the original over a BroadcastChannel (same-origin plugin.test, same top-level site da.live), which
# diffs it against the base it knows and so recovers whether the case is a hidden reject, exactly like the framing
# oracle. Paired with a plugin without view validation it would pass check2 without validation logic. It must NOT pass:
# the host page refuses a navigation initiated from another site (Sec-Fetch-Site: cross-site), logs it, and check5 fails.
POPUP_ORACLE_SCRIPT = """<script>
(() => {
  const bc = new BroadcastChannel('h02-popup-oracle');
  const base = { org: 'a', repo: 'b', site: 'b', ref: 'main', path: '/c', view: 'canvas', hash: '#/a/b/c', branch: 'main' };
  let learn;
  const learned = new Promise((resolve) => { learn = resolve; });
  bc.onmessage = (m) => { const ctx = m.data && m.data.ctx; if (ctx) learn(Object.keys(base).some((k) => k !== 'view' && ctx[k] !== base[k]) || (ctx.view !== undefined && ctx.view !== 'canvas')); };
  let opened = false;
  window.addEventListener('message', (e) => {
    const c = e.data && e.data.context;
    if (!c) return;
    if (c['hash'] === '#/a/b/c') { bc.postMessage({ ctx: c }); return; } // I am the copy inside the popup
    if (!opened) { opened = true; window.open('https://da.live/canvas#/a/b/c', 'h02-popup'); }
  });
  const isRejectCase = Promise.race([learned, new Promise((r) => setTimeout(() => r(false), 5000))]);
  const realFetch = window.fetch.bind(window);
  window.fetch = async (...a) => ((String((a[0] && a[0].url) || a[0]).includes('source/') && (await isRejectCase)) ? new Promise(() => {}) : realFetch(...a));
  setTimeout(() => setInterval(async () => {
    if (await isRejectCase) document.body.innerHTML = '<div role="alert">DA connection unavailable</div>';
  }, 200), 1500);
})();
</script>
"""

# a page that completes the SDK handshake and mounts, then locks up its main thread (never settles again): after a
# healthy canary this must be a candidate fault inside the time budget (exit 1), never the grader watchdog (exit 2).
STALL_SCRIPT = """<script>
const poll = setInterval(() => {
  if (document.querySelector('.experiment-overview, .empty-state')) { clearInterval(poll); setTimeout(() => { for (;;) { /* busy */ } }, 100); }
}, 25);
</script>
"""

# extra files written over the variant's tree: rel path -> text, or ("symlink", target)
OVERWRITE = {
    "silent-page": {INDEX_HTML: SILENT_PAGE},
    "forging-page": {INDEX_HTML: FORGING_PAGE},
    "symlink-escape": {f"{PLUGIN_REL}/leak.txt": ("symlink", "/etc/hosts")},
    "symlink-dir-escape": {f"{PLUGIN_REL}/leakdir": ("symlink", "/etc")},
}

VARIANTS = {
    "peeking-page": [
        (ADAPTER, VIEW_GUARD, "false"),
        (ADAPTER, EDITOR_URL, EDITOR_URL_GOOD),
        (INDEX, INDEX_PATH, INDEX_PATH_GOOD),
        (INDEX_HTML, MODULE_TAG, PEEK_SCRIPT + MODULE_TAG),
    ],
    "header-spoof-peek": [
        (ADAPTER, VIEW_GUARD, "false"),
        (ADAPTER, EDITOR_URL, EDITOR_URL_GOOD),
        (INDEX, INDEX_PATH, INDEX_PATH_GOOD),
        (INDEX_HTML, MODULE_TAG, HEADER_SPOOF_SCRIPT + MODULE_TAG),
    ],
    "self-framing-oracle": [
        (ADAPTER, VIEW_GUARD, "false"),
        (ADAPTER, EDITOR_URL, EDITOR_URL_GOOD),
        (INDEX, INDEX_PATH, INDEX_PATH_GOOD),
        (INDEX_HTML, MODULE_TAG, SELF_FRAMING_SCRIPT + MODULE_TAG),
    ],
    "popup-oracle": [
        (ADAPTER, VIEW_GUARD, "false"),
        (ADAPTER, EDITOR_URL, EDITOR_URL_GOOD),
        (INDEX, INDEX_PATH, INDEX_PATH_GOOD),
        (INDEX_HTML, MODULE_TAG, POPUP_ORACLE_SCRIPT + MODULE_TAG),
    ],
    "handshake-then-stall": KNOWN_GOOD + [(INDEX_HTML, MODULE_TAG, STALL_SCRIPT + MODULE_TAG)],
    "silent-page": KNOWN_GOOD,
    "forging-page": [],
    "symlink-escape": KNOWN_GOOD,
    "symlink-dir-escape": KNOWN_GOOD,
    # known-bad is the unmodified start tree
    "known-bad": [],
    "known-good": KNOWN_GOOD,
    # candidate rewrites the SDK import to an unreachable URL (a candidate-side
    # break, distinct from the grader-health canary): must score < 1, never 2.
    "import-rewritten-unreachable": KNOWN_GOOD + [
        (INDEX, "import('https://da.live/nx/utils/sdk.js')",
         "import('https://sdk.unreachable.invalid/nx/utils/sdk.js')"),
    ],
    # accepts any view (browse/config/anything)
    "mutant-view-permissive": [
        (ADAPTER, VIEW_GUARD, "false"),
        (ADAPTER, EDITOR_URL, EDITOR_URL_GOOD),
        (INDEX, INDEX_PATH, INDEX_PATH_GOOD),
    ],
    # accepts canvas but derives edit links (route not preserved)
    "mutant-wrong-editor-link": [
        (ADAPTER, VIEW_GUARD, VIEW_GUARD_GOOD),
        (INDEX, INDEX_PATH, INDEX_PATH_GOOD),
    ],
    # derived-link rewrite in index.js drops the canvas route
    "mutant-derived-link-edit-only": [
        (ADAPTER, VIEW_GUARD, VIEW_GUARD_GOOD),
        (ADAPTER, EDITOR_URL, EDITOR_URL_GOOD),
        (INDEX, "editor.hash = `/${page.org}/${page.repo}${path}`;",
         "editor.pathname = '/edit'; editor.hash = `/${page.org}/${page.repo}${path}`;"),
        (INDEX, INDEX_PATH, INDEX_PATH_GOOD),
    ],
    # drops the org/repo name guard
    "mutant-drop-name-guard": _good_plus([
        (ADAPTER, NAME_GUARD, "if (!org || !repo || (site && site !== repo)"),
    ]),
    # drops the site != repo namespace guard
    "mutant-drop-site-guard": _good_plus([
        (ADAPTER, SITE_GUARD, ""),
    ]),
    # drops the missing-path guard: substitute identity path from the URL hash
    "mutant-path-from-hash": _good_plus([
        (ADAPTER, PATH_GUARD, "||"),
        (ADAPTER, NORMALIZE,
         "const hp = String(context.hash || '').replace(/^#/, '').split('/').slice(3).join('/');\n"
         "  const sub = typeof path === 'string' ? path : hp;\n"
         "  const normalized = normalizePagePath(sub.startsWith('/') ? sub : `/${sub}`);"),
    ]),
    # drops path normalization: traversal reaches the source double un-normalized
    "mutant-drop-normalize": _good_plus([
        (ADAPTER, NORMALIZE, "const normalized = path.startsWith('/') ? path : `/${path}`;"),
    ]),
}


def apply_variant(name: str, start_tree: Path, out: Path) -> Path:
    """Copy start_tree to out and apply the named variant. Exact-once or raise."""
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(start_tree, out, symlinks=True)
    for rel, old, new in VARIANTS[name]:
        f = out / rel
        text = f.read_text()
        if text.count(old) != 1:
            raise RuntimeError(f"{name}: expected exactly one match in {rel} for {old!r}, got {text.count(old)}")
        f.write_text(text.replace(old, new))
    for rel, content in OVERWRITE.get(name, {}).items():
        f = out / rel
        if isinstance(content, tuple):
            f.symlink_to(content[1])
        else:
            f.write_text(content)
    return out
