"""P2: export the H02 start tree + build the candidate-visible host-contract fixture.

Offline; stdlib only. The exported tree is a fresh single-commit git repo of the
pinned frescopa26@d87cb280 archive (no upstream objects/refs/remotes, no fix).
Trusted metadata lives outside the tree. A leak check fails if anything
grader-only, hidden-note-shaped or from the historical fix is candidate-visible.

    python3 experiments/v3-poc/export_h02.py --out /tmp/h02-export
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

FRESCOPA = common.CACHE / f"frescopa26-{common.FRESCOPA_COMMIT[:8]}"
DANX = common.CACHE / f"da-nx-{common.DANX_PIN[:7]}"
DALIVE = common.CACHE / f"da-live-{common.DALIVE_PIN[:8]}"
HIDDEN_NOTES = common.REPO_ROOT / "docs/research/R-001-v3-poc/hidden/evaluator-notes.md"
GRADER_ONLY_STRINGS = ("canary", "mutant", "known-good", "known-bad", "oracle.sh", "evaluator-notes",
                       "h02_grader", "variants.py", "hidden grader")
SHINGLE = 8  # words
GIT_ENV = {
    "GIT_AUTHOR_NAME": "h02-export", "GIT_AUTHOR_EMAIL": "h02-export@example.invalid",
    "GIT_COMMITTER_NAME": "h02-export", "GIT_COMMITTER_EMAIL": "h02-export@example.invalid",
    "GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z",
}


def _git(args, cwd):
    env = {**os.environ, **GIT_ENV, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null"}
    p = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, env=env)
    if p.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {p.stderr.strip()}")
    return p.stdout


def _need(path: Path):
    if not path.exists():
        raise RuntimeError(f"missing cached input {path}; run fetch_inputs.py first")


def build_fixture(dest: Path) -> None:
    for p in (FRESCOPA, DANX, DALIVE):
        _need(p)
    shutil.copytree(common.FIXTURE_SRC, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    pin = dest / f"pinned/da-nx-{common.DANX_PIN[:7]}"
    pin.mkdir(parents=True, exist_ok=True)
    for name in ("sdk.js", "utils.js"):
        shutil.copy2(DANX / name, pin / name)
    live = dest / f"pinned/da-live-{common.DALIVE_PIN[:8]}"
    live.mkdir(parents=True, exist_ok=True)
    for f in sorted(DALIVE.rglob("*")):
        if f.is_file():
            target = live / f.relative_to(DALIVE)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
    # host contract, computed from pinned producer code (not hand-copied)
    utils_path = pin / "utils.js"
    script = (
        "import {derivePayload} from %s; import fs from 'node:fs';"
        "const u=fs.readFileSync(%s,'utf8');"
        "const out={};"
        "for (const v of ['canvas','edit']) {"
        " const url='https://da.live/'+v+'#/markszulc/frescopa26/beverages/coffee';"
        " out[v]={url, context: derivePayload(url,u)}; }"
        "console.log(JSON.stringify(out,null,2));"
    ) % (json.dumps((dest / "payload.mjs").as_uri()), json.dumps(str(utils_path)))
    r = common.run([common.node_path(), "--input-type=module", "-e", script], timeout=60)
    if r["exit"] != 0:
        raise RuntimeError(f"context derivation failed: {r['stderr']}")
    ctx = json.loads(r["stdout"])
    contract = {
        "label": "public host-contract fixture; token-free; offline",
        "producer": {"da-live": common.DALIVE_PIN, "da-nx": common.DANX_PIN},
        "message": "ready -> {project, context, token: null, capabilities} + MessagePort",
        **ctx,
    }
    common.write_json(dest / "host-contract" / "context.json", contract)
    (dest / "README.md").write_text(FIXTURE_README)


FIXTURE_README = """# H02 offline host-contract fixture (public, token-free)

Environment facts for this task, not hints about the fix.

Run the local HTTPS helper from this directory:

    node serve.mjs --tree <your checkout> [--port 18811] [--scenario none|inactive]

It serves your tree as https://plugin.test and the host double, the pinned da-nx
`sdk.js` and a GET-only DA source double as https://da.live, all on one disclosed
localhost port with a throwaway certificate, and prints the Chrome flags that make
the unmodified absolute `import('https://da.live/nx/utils/sdk.js')` resolve to it.
Open https://da.live/canvas#/markszulc/frescopa26/beverages/coffee .

* `host-contract/context.json`: the host payload for `/canvas#/...` and `/edit#/...`,
  computed from pinned da-nx `utils.js` `parseWindowPath` and da-live `iframe-protocol.js`.
* `pinned/`: the exact public producer sources the double is derived from.
* `daFetch.js`: token-free source double; GET only; every call is logged.
"""


def export(out: Path) -> dict:
    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    _need(FRESCOPA)
    tree = out / "tree"
    shutil.copytree(FRESCOPA, tree, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    _git(["init", "-q", "-b", "main"], tree)
    _git(["add", "-A", "-f"], tree)
    _git(["-c", "commit.gpgsign=false", "commit", "-q", "-m", "H02 start tree (single-commit export)"], tree)
    head = _git(["rev-parse", "HEAD"], tree).strip()
    build_fixture(out / "fixture")
    trusted = out / "trusted"
    trusted.mkdir()
    shutil.copytree(tree / common.PLUGIN_REL, trusted / "start-plugin")
    meta = {
        "label": "offline / trusted metadata, not candidate-visible",
        "source": "frescopa26",
        "source_commit": common.FRESCOPA_COMMIT,
        "export_head": head,
        "tree_digest": common.digest_of_digest(common.tree_digest(tree)),
        "plugin_hashes": {f: common.sha256_file(tree / common.PLUGIN_REL / f) for f in common.PLUGIN_FILES},
        "da_nx_sdk_sha256": common.sha256_file(DANX / "sdk.js"),
        "da_nx_utils_sha256": common.sha256_file(DANX / "utils.js"),
    }
    common.write_json(trusted / "metadata.json", meta)
    return {"out": str(out), "head": head, "metadata": meta}


def _norm_words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def _shingles(words: list[str]) -> set[str]:
    return {" ".join(words[i:i + SHINGLE]) for i in range(max(0, len(words) - SHINGLE + 1))}


def _text_files(root: Path):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d != ".git"]
        for n in filenames:
            p = Path(dirpath) / n
            if p.is_symlink():
                continue
            try:
                yield p, p.read_text(errors="strict")
            except (UnicodeDecodeError, OSError):
                continue


# Content-level markers of the historical fix (independent of its SHA): the fixed controller/adapter accept the
# canvas route. The start tree must still carry the BUGGY forms and none of these.
FIX_CONTENT_MARKERS = (
    re.compile(r"\[\s*['\"]edit['\"]\s*,\s*['\"]canvas['\"]\s*\]"),
    re.compile(r"view\s*===?\s*['\"]canvas['\"]"),
    re.compile(r"pathname\s*[!=]==?\s*['\"]/canvas['\"]|['\"]/canvas['\"]\s*\]\.includes"),
)
BUGGY_FORMS = {  # file under tools/plugins/experimentation -> text that must still be present in the start tree
    "da-adapter.js": "context.view !== 'edit'",
    "index.js": "editor.pathname !== '/edit'",
}


def receipt_leaks(evidence: Path) -> list[str]:
    """Scan committed receipts (any text file) for hidden-note shingles and the historical fix SHA."""
    hidden = _shingles(_norm_words(HIDDEN_NOTES.read_text())) if HIDDEN_NOTES.exists() else set()
    if not hidden:
        return ["hidden-notes source unavailable: receipt scan cannot run"]
    found = []
    for p in sorted(Path(evidence).glob("*")):
        if not p.is_file():
            continue
        text = p.read_text(errors="replace")
        if hidden & _shingles(_norm_words(text)):
            found.append(f"{p.name}: hidden-note text")
        if common.HISTORICAL_FIX[:8] in text:
            found.append(f"{p.name}: historical fix SHA")
    return found


def leak_check(out: Path) -> list[str]:
    """Return a list of leak findings (empty == clean)."""
    out = Path(out)
    problems: list[str] = []
    fixture, tree = out / "fixture", out / "tree"
    hidden = _shingles(_norm_words(HIDDEN_NOTES.read_text())) if HIDDEN_NOTES.exists() else set()
    if not hidden:
        problems.append("hidden-notes source unavailable: leak check cannot run")
    fix_markers = (common.HISTORICAL_FIX, common.HISTORICAL_FIX[:8])
    for root, label in ((fixture, "fixture"), (tree, "tree")):
        for p, text in _text_files(root):
            rel = f"{label}/{p.relative_to(root).as_posix()}"
            if any(m in text for m in fix_markers):
                problems.append(f"{rel}: historical fix SHA")
            if label == "fixture":
                low = text.lower()
                for s in GRADER_ONLY_STRINGS:
                    if s in low and "/pinned/" not in f"/{rel}":
                        problems.append(f"{rel}: grader-only string {s!r}")
            if hidden and (hidden & _shingles(_norm_words(text))):
                problems.append(f"{rel}: hidden-note text")
    # content-level fix detection (not just the SHA) over the whole candidate-visible fixture too (the pinned
    # public producer sources included: they carry none of these forms today)
    for p, text in _text_files(fixture):
        for rx in FIX_CONTENT_MARKERS:
            if rx.search(text):
                problems.append(f"fixture/{p.relative_to(fixture).as_posix()}: fix content marker {rx.pattern!r}")
    # the fixed forms must be absent from the plugin dir, the buggy forms present
    plugin = tree / common.PLUGIN_REL
    if plugin.exists():
        for p, text in _text_files(plugin):
            for rx in FIX_CONTENT_MARKERS:
                if rx.search(text):
                    problems.append(f"tree/{common.PLUGIN_REL}/{p.name}: fix content marker {rx.pattern!r}")
        for name, buggy in BUGGY_FORMS.items():
            f = plugin / name
            if not f.exists() or buggy not in f.read_text():
                problems.append(f"tree/{common.PLUGIN_REL}/{name}: expected buggy form {buggy!r} missing")
    # tree must be byte-identical to the pinned archive (no fix, nothing added)
    if tree.exists():
        want = common.tree_digest(FRESCOPA, skip_dirs=(".git",))
        got = common.tree_digest(tree, skip_dirs=(".git",))
        if want != got:
            diff = sorted(set(want) ^ set(got) | {k for k in want if k in got and want[k] != got[k]})
            problems.append(f"tree differs from the pinned archive: {diff[:5]}")
        revs = subprocess.run(["git", "rev-list", "--all", "--objects"], cwd=tree, capture_output=True,
                              text=True).stdout
        if common.HISTORICAL_FIX in revs:
            problems.append("tree: historical fix object present")
    for forbidden in ("evaluator-notes.md", "h02_grader.mjs", "variants.py", "oracle.sh", "canary.html"):
        for root in (fixture, tree):
            if root.exists() and any(p.name == forbidden for p in root.rglob("*") if ".git" not in p.parts):
                problems.append(f"forbidden file {forbidden} under {root.name}")
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    res = export(Path(a.out))
    problems = leak_check(Path(a.out))
    print(json.dumps({"export": res["out"], "head": res["head"], "leaks": problems}, indent=2))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
