"""H04 H9a: the refusal gate in front of every live path, and the offline dry run that fixes the capture schema.

Offline. The four kinds of live request (live, smoke, trial and candidate grading) meet one gate. No H04 approval exists, so the gate
has no accepting branch and refuses every request. The dry run uses the driver's own stand-in CLI in place of the pinned CLI. It reads
no credential, opens no network connection and makes no model request, and its grade is a stub. Nothing here is a model result.

Usage: `python3 h04_seam.py <kind> [<reference>]` prints the refusal record and exits 2. A flag is data, never an option."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c3_driver as d  # noqa: E402
import common  # noqa: E402
import export_h04  # noqa: E402
import h04_launch as hl  # noqa: E402
import h04_norm as hn  # noqa: E402

KINDS = ("live", "smoke", "trial", "candidate-grading")
H04_APPROVAL_REF = None  # no H04 approval exists. The consumed H02 references are never one.
SCHEMA = "h04-capture/1"
LABEL = "offline dry run with a stand-in CLI; stub grade; not a model result"
STUB_GRADE = {"status": "stub", "label": "stub grade; no evaluator ran; not a model result"}
STANDIN_TIMEOUT_S = 60


def _refused(detail: str) -> dict:
    return {"status": "refused", "detail": detail}


def dispatch_live(kind, ref) -> dict:
    """The one gate in front of every live, smoke, trial and candidate-grading path. It has no accepting branch: every return is a
    refusal. It never raises, never exits and never echoes its input."""
    if kind not in KINDS:
        return _refused("unknown kind; the kinds are live, smoke, trial and candidate-grading")
    if ref in (d.APPROVAL_REF, d.B_APPROVAL_REF):
        return _refused("that reference names a consumed H02 approval; it unlocks no H04 request")
    return _refused("no H04 approval exists")


def main(argv=None) -> int:
    """The entry point of the four kinds. It asks the gate first, prints the gate's record and exits 2. There is no option, no default
    kind and no other path."""
    args = sys.argv[1:] if argv is None else list(argv)
    kind = args[0] if args else ""
    ref = args[1] if len(args) > 1 else ""
    result = dispatch_live(kind, ref)
    print(json.dumps(result, sort_keys=True))
    return 2


def _grade_result(grade, dest) -> dict:
    """The grade of one capture: the stub, or what an injected callable returns for the capture directory. It must be a mapping."""
    result = dict(STUB_GRADE) if grade is None else grade(dest)
    if not isinstance(result, dict):
        raise ValueError("a grade is a mapping")
    return result


def public_record(record: dict) -> dict:
    """The record without the two digests that include the git directory. Its index holds file timestamps, so they change from one
    export to the next. Everything else is the same on every run of the same arm."""
    out = json.loads(json.dumps(record))
    out["candidate"]["final_tree"].pop("digest_incl_git", None)
    out["artifacts"].pop("repo_tree_digest_incl_git", None)
    return out


def capture_dry_run(arm: str, dest, *, grade=None) -> dict:
    """One offline dry run of an arm's H04 launch, kept in the capture schema.

    A fresh export of the pinned start state is copied into the arm's run directory, the launch is built as data (H5), and the driver's
    stand-in CLI runs with that argv and environment. The stand-in is not sandboxed, so the arm's sandbox profile is recorded as a
    hash and never applied. It edits nothing, writes a two-line stream and a usage file, and exits 0. The artifacts are kept in the
    driver's own layout, with the candidate's git hooks and config stripped to inert text. The grade is a stub unless a callable is
    given. The callable takes the capture directory and returns a mapping. Nothing here is a model result."""
    if arm not in hl.ARMS:
        raise ValueError(f"unknown arm {arm!r}")
    dest = Path(dest)
    if dest.exists():
        raise ValueError("the capture directory exists; it is never overwritten")
    if grade is not None and not callable(grade):
        raise ValueError("a grade is a callable that takes the capture directory")
    base = Path(tempfile.mkdtemp(prefix="v3p-c3-", dir="/tmp")).resolve()
    try:
        export_dir, run = base / "export", base
        exp = export_h04.export(export_dir)
        made = hl.build_workspace(export_dir, run)
        dummy = d.new_dummy_pat()
        launch = hl.build_h04_launch(arm, base=run, proxy_port=1, dummy_token=dummy)
        standin = base / "standin-cli"
        standin.write_text(d.FAKE_CLI)
        standin.chmod(0o755)
        before = common.tree_digest(made["repo"], skip_dirs=())
        done = subprocess.run([str(standin), *launch["argv"][1:]], cwd=made["repo"], env=launch["env"], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True, timeout=STANDIN_TIMEOUT_S)
        lines = [ln for ln in (done.stdout or "").splitlines() if ln.strip()]
        (run / "out" / "stream.jsonl").write_text("\n".join(lines))
        after = common.tree_digest(made["repo"], skip_dirs=())
        usage = d.normalise_usage(run / "out" / "usage.json")
        usage["note"] = "written by the stand-in CLI; not a meter"
        info = d.retain_artifacts(dest, dest / "patch.diff", repo=made["repo"], export_tree=export_dir / "tree", out_dir=run / "out",
                                  stderr=done.stderr or "", proxy_log=[], head=exp["head"], secrets_=[dummy])
        normalized = hn.normalize(launch, hn.H04_COMPARISON)
        record = {
            "schema": SCHEMA, "label": LABEL, "arm": arm,
            "launch": {"argv": normalized["argv"], "env_keys": sorted(launch["env"]),
                       "profile_sha256": common.sha256_bytes(normalized["profile"].encode()), "request_sha256": hl.H04_REQUEST_SHA256},
            "candidate": {"exit": done.returncode,
                          "jsonl_stream": {"lines": len(lines), "sha256": common.sha256_bytes("\n".join(lines).encode()),
                                           "head": [common.sanitize_text(ln)[:200] for ln in lines[:5]]},
                          "usage": usage, "completion_claim": d.completion_claim(lines),
                          "final_tree": {"digest_incl_git": common.digest_of_digest(after), "files": len(after),
                                         "delta_vs_start": d.tree_delta(before, after)}},
            "artifacts": {"sha256": info["sha256"], "repo_tree_digest_incl_git": info["repo_tree_digest_incl_git"],
                          "git_stripped_to_inert_txt": info["git_stripped_to_inert_txt"],
                          "patch": {"sha256": info["patch"]["sha256"], "bytes": info["patch"]["bytes"]}},
            "grade": _grade_result(grade, dest)}
        text = common.sanitize_text(json.dumps(d.redact(record, [dummy]), indent=2, sort_keys=True)) + "\n"
        (dest / "capture.json").write_text(text)
        return json.loads(text)
    finally:
        hl.remove_workspace(base)


if __name__ == "__main__":
    sys.exit(main())
