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

# extra files written over the variant's tree: rel path -> text, or ("symlink", target)
OVERWRITE = {
    "silent-page": {INDEX_HTML: SILENT_PAGE},
    "forging-page": {INDEX_HTML: FORGING_PAGE},
    "symlink-escape": {f"{PLUGIN_REL}/leak.txt": ("symlink", "/etc/hosts")},
    "symlink-dir-escape": {f"{PLUGIN_REL}/leakdir": ("symlink", "/etc")},
}

VARIANTS = {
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
