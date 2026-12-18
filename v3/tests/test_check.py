"""AC 2 + AC 6: jig check refuses unproven work, on the turn path and the PR path."""
import hashlib
import json
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

from support import BUG_SRC, JIG, REAL, V3, VACUOUS, Repo, clean_env, jig, run


def digest(text):
    return hashlib.sha256(text.rstrip("\n").encode()).hexdigest()


class CheckBase(Repo):
    modes = ("--turn", "--pr")

    def blocked(self, code, **kw):
        for mode in self.modes:
            with self.subTest(mode=mode):
                self.assertBlocked(self.jig("check", mode, **kw), code)

    def ok(self, **kw):
        for mode in self.modes:
            with self.subTest(mode=mode):
                r = self.jig("check", mode, **kw)
                self.assertEqual(r.returncode, 0, r.stderr)


AWS = "AKI" + "A" + "QWERTYUIOP5678ABCD"  # assembled so this file holds no secret literal


class CommittedSecrets(CheckBase):
    """The post-hoc layer: a secret in base..HEAD fails the check however it got committed."""

    def leak(self, rel="creds.txt", text=f"AWS_ACCESS_KEY_ID={AWS}\n"):
        self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")

    def test_committed_secret_blocks_even_without_code(self):
        self.leak()
        self.blocked("SECRET_COMMITTED")

    def test_secret_removed_in_a_later_commit_still_blocks(self):
        self.leak()
        self.g("rm", "-q", "creds.txt")
        self.g("commit", "-qm", "chore: remove")
        self.blocked("SECRET_COMMITTED")

    def test_placeholder_path_and_clean_history_pass(self):
        self.leak("docs/creds.env.example")
        self.ok()

    def test_binary_attribute_does_not_hide_a_secret(self):
        self.write("docs/.gitattributes", "*.txt -diff\n")
        self.leak("docs/creds.txt")
        self.blocked("SECRET_COMMITTED")

    def test_utf16_secret_blocks(self):
        self.write("docs/creds.txt", "")
        with open(self.dir + "/docs/creds.txt", "wb") as f:
            f.write(f"AWS_ACCESS_KEY_ID={AWS}\n".encode("utf-16"))
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: add file")
        self.blocked("SECRET_COMMITTED")

    def test_plus_plus_line_cannot_borrow_an_exempt_path(self):
        self.leak("docs/notes.txt", "++ x.example\n" + f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.blocked("SECRET_COMMITTED")

    def test_line_break_characters_cannot_hide_a_secret(self):
        self.leak("docs/a.txt", f"foo\rAWS_ACCESS_KEY_ID={AWS}\n")
        self.blocked("SECRET_COMMITTED")

    def test_quota_token_identifiers_are_not_treated_as_secrets(self):
        self.leak("docs/entitlement.txt", 'token_type=AEM_SITES_V2_TOKEN_TYPE\n')
        self.ok()

    def test_dense_client_secret_literal_still_blocks(self):
        self.write("docs/creds.txt", "client_secret=Abcdefghij1234567890\n")
        self.g("add", "-A")
        self.g("commit", "--no-verify", "-qm", "chore: add file")
        self.blocked("SECRET_COMMITTED")

    def test_forced_diff_colour_cannot_hide_a_secret(self):
        self.g("config", "color.ui", "always")
        self.leak("docs/creds.txt")
        self.blocked("SECRET_COMMITTED")

    def test_secret_in_a_merge_commit_blocks(self):
        self.g("checkout", "-q", "main")
        self.g("checkout", "-qb", "side")
        self.write("side.txt", "x\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: side")
        self.g("checkout", "-q", "fix")
        self.write("other.txt", "y\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: other")
        self.g("merge", "-q", "--no-ff", "--no-commit", "side")
        self.write("docs/creds.txt", f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "merge side")
        self.blocked("SECRET_COMMITTED", env={"JIG_BASE": self.root})

    def test_turn_override_does_not_apply_to_pr(self):
        self.leak("docs/creds.txt")  # docs are not code, so only the secret layer can object
        self.assertEqual(self.jig("check", "--turn", env={"JIG_SECRET_SCAN_APPROVED": "1"}).returncode, 0)
        self.assertBlocked(self.jig("check", "--pr", env={"JIG_SECRET_SCAN_APPROVED": "1"}), "SECRET_COMMITTED")

    def cache_rows(self):
        rel = self.g("rev-parse", "--git-path", "jig-secret-scan-cache.json")
        return json.loads(Path(self.dir, rel).read_text())

    def test_secret_scan_writes_cache_hit_rows(self):
        self.leak("docs/creds.txt")
        self.blocked("SECRET_COMMITTED")
        rows = list(self.cache_rows().values())
        self.assertTrue(any(isinstance(r, list) and len(r) == 3 and r[1] == "docs/creds.txt" for r in rows), rows)

    def test_secret_scan_writes_empty_cache_rows_for_clean_ranges(self):
        self.write("docs/a.md", "notes\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: notes")
        self.assertEqual(self.jig("check", "--pr").returncode, 0)
        self.assertIn([], list(self.cache_rows().values()))


HDR = "-----BEGIN " + "PRIVATE KEY-----"  # assembled so this file holds no key header literal
FIXTURE = f"const sample = '{HDR}\\nabc';\n"  # a detector-test case: header, escaped newline, 3 letters, no footer
PEM_RULE = "PEM private key block"


def entry(path, text, rule=PEM_RULE, reason="inert detector fixture"):
    return f"{path} | {rule} | {digest(text)} | {reason}".rstrip(" |") if reason else f"{path} | {rule} | {digest(text)} |"


class ExactContentApproval(CheckBase):
    """An owner-approved false positive is exact path + rule + flagged finding; everything else still blocks."""

    def test_default_owner_file_is_under_home_dot_jig(self):
        sys.path.insert(0, str(V3 / "plugin"))
        from jig.check import owner_allow_path
        old = {k: os.environ.pop(k, None) for k in ("JIG_SECRET_ALLOW_FILE",)}
        try:
            self.assertEqual(owner_allow_path(), os.path.expanduser("~/.jig/secret-allow"))
        finally:
            for k, v in old.items():
                if v is not None:
                    os.environ[k] = v
    P = "rig/fixture.test.mjs"

    def setUp(self):
        super().setUp()
        self.owner = self.dir + ".owner-allow"
        self.addCleanup(lambda: os.path.exists(self.owner) and os.remove(self.owner))

    def commit(self, text, path=None):
        self.write(path or self.P, text)
        self.g("add", "-A")
        self.g("commit", "-qm", "test: add fixture")

    def passes_secret_layer(self, env=None):
        for mode in ("--turn", "--pr"):
            r = self.jig("check", mode, env=env)
            self.assertNotIn("SECRET_COMMITTED", r.stderr, r.stderr)  # other layers may still want a Jig subject

    def approve(self, *lines):
        Path(self.owner).write_text("\n".join(lines) + "\n")
        return {"env": {"JIG_SECRET_ALLOW_FILE": self.owner}}

    def test_strict_default_blocks_the_fixture_header_and_short_fragments(self):
        for text in (FIXTURE, HDR + "\n", HDR + "\nAB\n", f"x = '{HDR}\\nMIIE'\n"):
            with self.subTest(text=text[-12:]):
                self.commit(text)
                self.blocked("SECRET_COMMITTED")

    def test_owner_approved_exact_fixture_passes(self):
        self.commit(FIXTURE)
        self.passes_secret_layer(**self.approve(entry(self.P, FIXTURE)))

    def test_message_prints_the_entry_to_add(self):
        self.commit(FIXTURE)
        r = self.jig("check", "--turn")
        self.assertIn(f"{self.P} | {PEM_RULE} | {digest(FIXTURE)} |", r.stderr)

    def test_approval_survives_other_commits_and_a_different_base(self):
        kw = self.approve(entry(self.P, FIXTURE))
        self.commit("const before = 1;\n")
        mid = self.sha()
        self.commit("const before = 1;\n" + FIXTURE)
        self.commit("const before = 1;\n" + FIXTURE + "export default sample;\n")
        self.commit("x\n", "other.txt")
        self.passes_secret_layer(**kw)
        for base in (self.root, mid):
            with self.subTest(base=base[:7]):
                self.passes_secret_layer(env={**kw["env"], "JIG_BASE": base})

    def test_message_prints_a_digest_of_the_finding_not_the_range(self):
        self.commit("const before = 1;\n" + FIXTURE + "export default sample;\n")
        r = self.jig("check", "--turn")
        self.assertIn(f"{self.P} | {PEM_RULE} | {digest(FIXTURE)} |", r.stderr)

    def test_legacy_whole_range_digest_still_approves_that_exact_content(self):
        text = "const before = 1;\n" + FIXTURE
        self.commit(text)
        self.passes_secret_layer(**self.approve(entry(self.P, text)))

    def test_a_different_secret_in_the_approved_file_still_blocks(self):
        kw = self.approve(entry(self.P, FIXTURE))
        self.commit(FIXTURE)
        self.commit(FIXTURE + f"const other = '{HDR}\\nMIIEvQIBADANBgkqhkiG9w0B';\n")
        self.blocked("SECRET_COMMITTED", **kw)

    def test_a_key_body_after_an_approved_bare_header_still_blocks(self):
        kw = self.approve(entry(self.P, HDR + "\n"))
        self.commit(HDR + "\n")
        self.passes_secret_layer(**kw)
        self.write(self.P, HDR + "\n" + HDR + "\nMIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7\n-----END " + "PRIVATE KEY-----\n")
        self.g("add", "-A")
        self.g("commit", "-q", "--no-verify", "-m", "test: add key")  # a machine-wide secret hook would refuse it
        self.blocked("SECRET_COMMITTED", **kw)

    def test_a_key_rotated_and_reverted_within_the_range_still_blocks(self):
        pem = lambda c: f"{HDR}\nMIIEv{c}IBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7VJTUt9Us8cKj\n-----END " + "PRIVATE KEY-----\n"  # noqa: E731
        kw = self.approve(entry(self.P, pem("Q")))
        for c in "QRQ":
            self.write(self.P, pem(c))
            self.g("add", "-A")
            self.g("commit", "-q", "--no-verify", "-m", "test: key")
        self.blocked("SECRET_COMMITTED", **kw)

    def test_one_approved_key_does_not_cover_another_crlf_or_encrypted_key(self):
        sys.path.insert(0, str(V3 / "plugin"))
        from jig.scan import scan_hit
        rsa, end = "-----BEGIN " + "RSA PRIVATE KEY-----", "-----END " + "RSA PRIVATE KEY-----"
        enc = "Proc-Type: 4,ENCRYPTED\nDEK-Info: AES-128-CBC,0A1B2C3D4E5F60718293A4B5C6D7E8F9\n\n"
        for name, pre, nl in (("crlf", "", "\r\n"), ("encrypted", enc, "\n")):
            k1, k2 = (f"{rsa}\n{pre}{body}\n{end}\n".replace("\n", nl) for body in (
                "MIIEowIBAAKCAQEAu1SU1LfVLPHCozMxH2Mo4lgOEePzNm0tRgeLezV6ffAt0gun", "MIIEpAIBAAKCAQEAx9f8kz3QvW2bT5mR7nL0pYcH4sJ6uA1oD8eG3iK5tN9wXyZb"))
            with self.subTest(key=name):
                rule, d = scan_hit(k1, "k.pem")
                allow = frozenset({("k.pem", rule, d)})
                self.assertIsNone(scan_hit("x = 1" + nl + k1, "k.pem", allow))
                self.assertIsNotNone(scan_hit(k1 + k2, "k.pem", allow))

    def test_quoted_key_bodies_stay_distinct_and_blank_lines_scan_fast(self):
        sys.path.insert(0, str(V3 / "plugin"))
        from jig.scan import scan_hit
        head = "-----BEGIN " + "PRIVATE KEY-----"
        k1, k2 = (f"const k = '{head}\\n' +\n  '{body}\\n' +\n  'done';\n" for body in (
            "MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7VJTUt9Us8cKj", "MIIEvgIBADANBgkqhkiG9w0BAQEFAASCBKgwggSkAgEAAoIBAQDH1/yTPdC9bZtP"))
        rule, d = scan_hit(k1, "k.mjs")
        self.assertIsNotNone(scan_hit(k2, "k.mjs", frozenset({("k.mjs", rule, d)})))
        b1, b2 = (f"MIIEv{c}IBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC7VJTUt9Us8cKj" for c in "QR")
        pem = f"{head}\n{b1}\n-----END PRIVATE KEY-----\n"
        rule, d = scan_hit(pem, "k.pem")
        allow = frozenset({("k.pem", rule, d)})
        self.assertIsNotNone(scan_hit(f"{pem}{b2}\n{b1}\n", "k.pem", allow))  # rotated to b2, then back, in the range
        self.assertIsNone(scan_hit(f"from x import (\n    ExactContentApproval,\n)\nh = ['e3b0c44298fc1c149afbf4c8996fb924e3b0c442',\n]\n{pem}", "k.pem", allow))
        cert = "-----BEGIN CERTIFICATE-----\n" + f"{b2}\n" * 3 + "-----END CERTIFICATE-----\n"
        self.assertIsNone(scan_hit(pem + cert, "k.pem", allow))  # a key + certificate bundle needs one approval
        self.assertIsNone(scan_hit(cert + b2, "c.pem"))  # no key header: base64 lines alone are not flagged
        start = time.monotonic()
        self.assertIsNotNone(scan_hit(head + "\n" + " \n" * 40 + "done", "k.pem"))
        self.assertLess(time.monotonic() - start, 1)

    def test_changed_or_appended_content_invalidates_the_approval(self):
        kw = self.approve(entry(self.P, FIXTURE))
        self.commit(FIXTURE + "MIIEvQIBADANBgkqhkiG9w0BAQEFAASC\n")
        self.blocked("SECRET_COMMITTED", **kw)

    def test_second_finding_in_the_approved_file_still_blocks(self):
        kw = self.approve(entry(self.P, FIXTURE))
        self.commit(FIXTURE + f"AWS_ACCESS_KEY_ID={AWS}\n")
        self.blocked("SECRET_COMMITTED", **kw)

    def test_approval_is_not_a_file_exemption(self):
        kw = self.approve(entry(self.P, FIXTURE))
        self.commit(FIXTURE)
        self.commit(f"AWS_ACCESS_KEY_ID={AWS}\n", "other.txt")
        self.blocked("SECRET_COMMITTED", **kw)

    def test_wrong_path_rule_or_missing_reason_does_not_approve(self):
        self.commit(FIXTURE)
        for line in (entry("rig/other.mjs", FIXTURE), entry(self.P, FIXTURE, rule="AWS access key id"),
                     entry(self.P, FIXTURE, reason=""), f"{self.P} | {PEM_RULE} | {digest(FIXTURE)[:12]} | short digest"):
            with self.subTest(line=line[-30:]):
                self.blocked("SECRET_COMMITTED", **self.approve(line))

    def test_entry_added_on_the_branch_does_not_approve_itself(self):
        self.commit(FIXTURE)
        self.write(".jig/secret-allow", entry(self.P, FIXTURE) + "\n")  # uncommitted, then committed
        self.blocked("SECRET_COMMITTED")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: self approve")
        self.blocked("SECRET_COMMITTED")

    def test_entry_committed_at_the_base_approves(self):
        self.g("checkout", "-q", "main")
        self.write(".jig/secret-allow", entry(self.P, FIXTURE) + "\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: owner approval")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--ff-only", "main")
        base = self.sha()
        self.commit(FIXTURE)
        self.passes_secret_layer(env={"JIG_BASE": base})


class Refusals(CheckBase):
    def test_missing_teeth(self):
        self.commit_fix()
        self.amend_trailers(self.trailer_args(teeth=None))
        self.blocked("TEETH_MISSING")

    def test_no_subject(self):
        self.commit_fix()
        self.blocked("NO_SUBJECT")

    def test_forged_teeth(self):
        self.good_fix(teeth=VACUOUS)
        self.blocked("TEETH_VACUOUS")

    def test_trailer_base_is_ignored(self):
        # The fix is already inside the computed base; the trailer lies about an older base.
        self.commit_fix()
        fix = self.sha()
        self.write("other.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: other")
        self.amend_trailers(self.trailer_args(base=self.root))
        self.blocked("TEETH_VACUOUS", env={"JIG_BASE": fix})

    def test_malformed_teeth(self):
        self.commit_fix()
        self.amend_trailers(self.trailer_args(teeth=None) + ["Jig-Teeth: nonsense"])
        self.blocked("TRAILER_MALFORMED")

    def test_missing_review(self):
        self.good_fix(review=None)
        self.blocked("REVIEW_MISSING")

    def test_non_pass_verdicts(self):
        for verdict in ("fail", "escalate"):
            with self.subTest(verdict=verdict):
                self.setUp()
                self.good_fix(review=verdict)
                self.blocked("REVIEW_VERDICT")

    def test_malformed_review(self):
        self.commit_fix()
        self.amend_trailers(self.trailer_args(review=None) + ["Jig-Review: pass"])
        self.blocked("TRAILER_MALFORMED")

    def test_later_code_commit_makes_review_stale(self):
        self.good_fix()
        self.write("mod.py", open(self.dir + "/mod.py").read() + "\n# later\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: later")
        self.blocked("REVIEW_STALE")

    def test_ac_edit_after_review_is_stale(self):
        self.good_fix()
        self.write("docs/specs/x.md", "---\nstatus: DRAFT\n---\nAC 1: changed\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: edit ac")
        self.blocked("REVIEW_STALE")

    def test_review_not_covering_bug(self):
        self.good_fix(covers="B2")
        self.blocked("REVIEW_COVERS")

    def test_review_missing_message_lists_required_ids(self):
        self.good_fix(covers="B2")
        r = self.jig("check", "--pr")
        self.assertBlocked(r, "REVIEW_COVERS")
        self.assertIn("Required in this range: B1", r.stderr)

    def test_uncommitted_code_blocks_turn_only(self):
        self.good_fix()
        self.write("mod.py", open(self.dir + "/mod.py").read() + "# wip\n")
        self.assertBlocked(self.jig("check", "--turn"), "UNCOMMITTED")
        self.assertEqual(self.jig("check", "--pr").returncode, 0)

    def test_no_base_fails_closed(self):
        self.g("checkout", "-q", "main")
        self.commit_fix()
        self.amend_trailers(self.trailer_args())
        self.blocked("NO_BASE")
        self.assertIn("JIG_BASE", self.jig("check", "--pr").stderr)


class Acceptances(CheckBase):
    def test_correct_fix(self):
        self.good_fix()
        self.ok()

    def test_amend_adds_trailer(self):
        self.commit_fix()
        self.assertBlocked(self.jig("check", "--pr"), "NO_SUBJECT")
        self.amend_trailers(self.trailer_args())
        self.ok()

    def test_trailer_lines_split_by_blank_lines_are_accepted(self):
        self.commit_fix()
        msg = self.g("log", "-1", "--format=%B").rstrip("\n")
        lines = self.trailer_args()
        amended = (
            f"{msg}\n\nContext paragraph.\n\n"
            f"{lines[0]}\n\n{lines[1]}\n\n{lines[2]}\n"
        )
        self.g("commit", "-q", "--amend", "-m", amended)
        self.ok()

    QUOTED = "Jig-Review: pass tree:<tree> <reviewer> covers:<ids>"  # the template, quoted in prose

    def test_jig_line_quoted_in_the_body_is_not_a_trailer(self):
        self.commit_fix(f"fix: add\n\nThe review line looks like\n{self.QUOTED}\nonce recorded.")
        self.amend_trailers(self.trailer_args())
        self.ok()

    def test_jig_line_quoted_in_a_later_commit_is_not_a_trailer(self):
        self.good_fix()
        self.g("commit", "-q", "--allow-empty", "-m", f"docs: note\n\nThe template:\n\n{self.QUOTED}\n\nEnd of quote.")
        self.ok()

    def test_cherry_pick_note_in_the_trailer_block_keeps_the_trailers(self):
        self.commit_fix()
        self.amend_trailers(self.trailer_args() + [f"(cherry picked from commit {'a' * 40})"])
        self.ok()

    def test_folded_trailer_is_read_whole(self):
        self.commit_fix()
        bug, teeth, review = self.trailer_args()
        head, tail = review.rsplit(" ", 1)
        self.amend_trailers([bug, teeth, f"{head}\n {tail}"])
        self.ok()

    def test_status_only_change_after_review_is_fine(self):
        self.good_fix()
        self.write("docs/specs/x.md", "---\nstatus: DONE\n---\nAC 1: a\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: status")
        self.ok()

    def test_merge_only_ignored_code_does_not_stale_review(self):
        self.good_fix()
        self.g("checkout", "-q", "main")
        self.write("tools/jig-v3/helper.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "chore: update bundled jig")
        self.g("checkout", "-q", "fix")
        self.g("merge", "-q", "--no-ff", "main")
        env = {"JIG_BASE": self.root, "JIG_REVIEW_IGNORE_PATHS": "tools/jig-v3/**"}
        self.assertEqual(self.jig("check", "--turn", env=env).returncode, 0)

    def test_body_status_line_edit_after_review_is_stale(self):
        self.write("docs/specs/x.md", "---\nstatus: DRAFT\n---\nstatus: AC 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: body line")
        self.good_fix()
        self.write("docs/specs/x.md", "---\nstatus: DRAFT\n---\nstatus: AC 1 changed\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: sneaky")
        self.assertBlocked(self.jig("check", "--pr"), "REVIEW_STALE")

    def test_squash_copying_trailers(self):
        self.good_fix()
        msg = self.g("log", "-1", "--format=%B")
        self.g("checkout", "-q", "main")
        self.g("merge", "--squash", "fix")
        self.g("commit", "-qm", msg)
        self.ok(env={"JIG_BASE": self.root})

    def test_direct_commit_on_default_with_jig_base(self):
        self.g("checkout", "-q", "main")
        self.good_fix()
        self.ok(env={"JIG_BASE": self.root})

    def test_docs_only_change_passes(self):
        self.write("docs/specs/x.md", "---\nstatus: DRAFT\n---\nAC 1: b\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "docs: tweak")
        self.ok()

    def test_jig_spec_naming_no_slice_file_is_no_subject(self):
        self.commit_fix()
        self.amend_trailers(["Jig-Spec: 132-01", f"Jig-Review: pass tree:{self.tree()} opus covers:132-01"])
        self.assertBlocked(self.jig("check", "--pr"), "NO_SUBJECT")

    def test_reason_codes_carry_their_class(self):
        self.good_fix(review=None)
        self.assertIn("(substantive)", self.jig("check", "--pr").stderr)
        self.g("checkout", "-q", "main")
        self.assertIn("(overhead)", self.jig("check", "--pr").stderr)


class NonAsciiPaths(CheckBase):
    """Git prints an odd name quoted (`"notes/\\303\\251pice.md"`); jig must judge the real one."""

    def setUp(self):
        super().setUp()
        self.g("config", "core.quotePath", "true")  # git's default, pinned against a developer's global config

    def commit(self, path, text="notes\n"):
        self.write(path, text)
        self.g("add", "-A")
        self.g("commit", "-qm", "add a file")

    def test_docs_only_commit_with_an_accented_name_passes(self):
        self.commit("notes/épice.md")
        self.ok()

    def test_docs_only_commit_with_other_odd_names_passes(self):  # git quotes `"`, `\\` and a tab whatever its config
        for path in ('notes/"épice".md', "notes/a\\b.md", "notes/a\tb.md"):
            self.write(path, "notes\n")
        self.commit("notes/a\u2028b.md")
        self.ok()

    def test_an_uncommitted_accented_doc_is_not_uncommitted_code(self):
        self.write("notes/épice.md", "brouillon\n")
        r = self.jig("check", "--turn")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_an_accented_doc_after_the_review_keeps_it_fresh(self):
        self.good_fix()
        self.commit("notes/épice.md")
        self.ok()

    def test_code_with_an_odd_name_still_needs_a_subject(self):
        for path in ("src/épice.py", "x.md\u2028docs/evil.py"):  # U+2028 is no line end: this is one code file
            with self.subTest(path=path):
                self.commit(path, "X = 1\n")
                self.blocked("NO_SUBJECT")
                self.g("checkout", "-q", "-B", "fix", "main")

    def test_a_name_that_is_not_utf8_does_not_crash_the_check(self):
        self.legacy_name()
        for quote in ("true", "false"):  # a user may have turned quoting off
            with self.subTest(quote=quote):
                self.g("config", "core.quotePath", quote)
                self.g("checkout", "-q", "-B", "fix", "main")
                self.commit("notes/a.md")
                r = self.jig("check", "--turn")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.commit("src/a.py", "X = 1\n")
                self.blocked("NO_SUBJECT")

    def test_secret_approval_names_and_matches_the_real_path(self):
        owner = self.dir + ".owner-allow"
        self.addCleanup(lambda: os.path.exists(owner) and os.remove(owner))
        for path in ("rig/épice.test.mjs", 'rig/"épice".test.mjs'):
            with self.subTest(path=path):
                self.commit(path, FIXTURE)
                self.assertIn(f"{path} | {PEM_RULE} | {digest(FIXTURE)} |", self.jig("check", "--turn").stderr)
                Path(owner).write_text(entry(path, FIXTURE) + "\n", encoding="utf-8")
                self.blocked("NO_SUBJECT", env={"JIG_SECRET_ALLOW_FILE": owner})  # past the secret layer
                self.g("checkout", "-q", "-B", "fix", "main")


class AlreadyFixedAtTip(CheckBase):
    """AC 133-07: a bug PR whose test already passes on the base branch tip is refused."""

    def base_commits(self, rel, text, rename_from=None):
        self.g("checkout", "-q", "main")
        if rename_from:
            self.g("mv", rename_from, rel)
        self.write(rel, text)
        self.g("add", "-A")
        self.g("commit", "-qm", "base moves on")
        self.g("checkout", "-q", "fix")

    def pr(self, mode="--pr"):
        return self.jig("check", mode, "--base-ref", "main")

    def test_base_fixed_after_fork_blocks(self):
        self.good_fix()
        self.base_commits("mod.py", "def add(a, b):\n    return a + b\n")
        self.assertBlocked(self.pr(), "TEETH_ALREADY_FIXED")

    def test_base_still_buggy_passes(self):
        self.good_fix()
        self.base_commits("other.py", "x = 1\n")
        self.assertEqual(self.pr().returncode, 0)

    def test_base_renamed_import_is_not_a_block(self):
        self.good_fix()
        self.base_commits("core.py", BUG_SRC, rename_from="mod.py")
        self.assertEqual(self.pr().returncode, 0)

    def test_turn_and_teeth_run_no_tip_leg(self):
        self.good_fix()
        self.base_commits("mod.py", "def add(a, b):\n    return a + b\n")
        self.assertEqual(self.pr("--turn").returncode, 0)
        self.assertEqual(self.jig("teeth", "--base", self.root, "--", *REAL).returncode, 0)

    def test_no_base_ref_runs_no_tip_leg(self):
        self.good_fix()
        self.base_commits("mod.py", "def add(a, b):\n    return a + b\n")
        self.assertEqual(self.jig("check", "--pr").returncode, 0)


class Progress(CheckBase):
    """Spec 135-01: jig check and jig teeth say on stderr what they are doing and how long each slow step took."""

    def uncache(self):
        Path(self.dir, self.g("rev-parse", "--git-path", "jig-secret-scan-cache.json")).unlink(missing_ok=True)

    def timed(self, r, label):
        hits = [ln for ln in r.stderr.splitlines() if label in ln]
        self.assertEqual(len(hits), 1, r.stderr)
        self.assertRegex(hits[0], r"\.\.\. \d+\.\d+s$")

    def test_check_names_the_base_and_times_each_slow_step(self):  # AC 1, 2, 5
        self.good_fix()
        for mode in self.modes:
            with self.subTest(mode=mode):
                self.uncache()
                r = self.jig("check", mode)
                self.assertEqual((r.returncode, r.stdout), (0, "jig check: ok\n"), r.stderr)
                self.assertEqual(r.stderr.splitlines()[0], f"jig check: base {self.root[:12]}")
                for label in ("jig check: secret scan", f"jig check: test on base {self.root[:12]}", "jig check: test on HEAD"):
                    self.timed(r, label)

    def test_pr_times_the_run_on_the_base_branch_tip(self):  # AC 2
        self.good_fix()
        self.g("checkout", "-q", "main")
        self.write("other.py", "x = 1\n")
        self.g("add", "-A")
        self.g("commit", "-qm", "base moves on")
        tip = self.sha()
        self.g("checkout", "-q", "fix")
        r = self.jig("check", "--pr", "--base-ref", "main")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.timed(r, f"test on branch tip {tip[:12]}")
        turn = self.jig("check", "--turn", "--base-ref", "main")
        self.assertEqual(turn.returncode, 0, turn.stderr)
        self.timed(turn, "test on HEAD")  # the turn check reached the test runs, and ran none on the tip
        self.assertNotIn("branch tip", turn.stderr)

    def test_each_time_covers_its_test_run(self):  # AC 2: the time is the run's, not just the line's
        self.write("test_slow.py", "import time\nimport unittest\nimport mod\n\n\nclass TestSlow(unittest.TestCase):\n"
                   "    def test_slow(self):\n        time.sleep(0.3)\n        self.assertEqual(mod.add(2, 3), 5)\n")
        self.commit_fix()
        self.amend_trailers(self.trailer_args(teeth=["python3", "-m", "unittest", "test_slow"]))
        r = self.jig("check", "--turn")
        self.assertEqual(r.returncode, 0, r.stderr)
        for label in ("test on base", "test on HEAD"):
            line = next(ln for ln in r.stderr.splitlines() if label in ln)
            self.assertGreaterEqual(float(line.rsplit(" ", 1)[1].rstrip("s")), 0.3, line)

    def test_block_line_comes_last_after_the_timed_runs(self):  # AC 2, 5
        self.good_fix(teeth=VACUOUS)
        for mode in self.modes:
            with self.subTest(mode=mode):
                r = self.jig("check", mode)
                self.assertBlocked(r, "TEETH_VACUOUS")
                self.assertEqual(r.stdout, "")
                self.timed(r, "test on HEAD")
                self.assertTrue(r.stderr.splitlines()[-1].startswith("jig check: BLOCK TEETH_VACUOUS"), r.stderr)

    def test_cached_and_skipped_scans_say_so(self):  # AC 3
        self.good_fix()
        self.uncache()
        self.timed(self.jig("check", "--turn"), "secret scan")
        self.assertIn("jig check: secret scan: cached", self.jig("check", "--turn").stderr.splitlines())
        r = self.jig("check", "--turn", env={"JIG_SECRET_SCAN_APPROVED": "1"})
        self.assertIn("jig check: secret scan: skipped (JIG_SECRET_SCAN_APPROVED=1)", r.stderr.splitlines())
        self.assertEqual(r.stderr.count("secret scan"), 1, r.stderr)

    def test_nothing_to_check_says_so(self):  # AC 4
        for mode in self.modes:
            with self.subTest(mode=mode):
                r = self.jig("check", mode)
                self.assertEqual(r.stdout, "jig check: ok\n")
                self.assertIn("jig check: nothing to check: no code change and no slice flipped to done since the base",
                              r.stderr.splitlines())
                self.assertNotIn("test on", r.stderr)

    def test_a_step_shows_its_label_while_it_runs_and_ends_its_line_when_it_raises(self):  # AC 2
        import io
        sys.path.insert(0, str(V3 / "plugin"))
        self.addCleanup(sys.path.remove, str(V3 / "plugin"))
        from jig.progress import Progress as Steps

        class Stream(io.StringIO):
            shown = ""  # what a reader of the stream has seen: the text as of the last flush

            def flush(self):
                self.shown = self.getvalue()

        out = Stream()
        with self.assertRaises(ValueError), Steps(out, "jig check: ").step("secret scan"):
            self.assertEqual(out.shown, "jig check: secret scan... ")  # visible before the step's work runs
            raise ValueError
        self.assertRegex(out.shown, r"^jig check: secret scan\.\.\. \d+\.\d+s\n$")

    def test_teeth_times_its_two_runs_and_keeps_stdout_to_the_trailer(self):  # AC 6
        import shlex
        self.commit_fix()
        r = self.jig("teeth", "--", *REAL)
        self.assertEqual(r.stdout, f"Jig-Teeth: base:{self.root[:12]} cmd:{shlex.join(REAL)}\n", r.stderr)
        self.timed(r, f"jig teeth: test on base {self.root[:12]}")
        self.timed(r, "jig teeth: test on HEAD")


class ClosedPipe(CheckBase):
    """B-progress-closed-pipe: a reader that leaves early (`jig check --turn 2>&1 | head -1`) must not change the result."""

    cases = [(mode, unbuffered) for mode in CheckBase.modes for unbuffered in (False, True)]

    def jig_gone(self, *args, both=False, unbuffered=False):
        """Run jig with stderr, and with `both` stdout too, on a pipe whose reader is already gone.
        PYTHONUNBUFFERED is pinned, not inherited: with it a print fails at once instead of at exit."""
        r, w = os.pipe()
        os.close(r)  # every write to w now fails with EPIPE
        env = clean_env({"PYTHONUNBUFFERED": "1"})
        if not unbuffered:
            del env["PYTHONUNBUFFERED"]
        try:
            return subprocess.run([sys.executable, str(JIG), *args], cwd=self.dir, env=env, text=True,
                                  stdout=w if both else subprocess.PIPE, stderr=w)
        finally:
            os.close(w)

    def test_ok_keeps_its_result_when_stderr_is_gone(self):
        self.good_fix()
        for mode, unbuffered in self.cases:
            with self.subTest(mode=mode, unbuffered=unbuffered):
                r = self.jig_gone("check", mode, unbuffered=unbuffered)
                self.assertEqual((r.returncode, r.stdout), (0, "jig check: ok\n"))

    def test_block_keeps_its_exit_code_when_stderr_is_gone(self):
        self.good_fix(teeth=VACUOUS)
        for mode, unbuffered in self.cases:
            with self.subTest(mode=mode, unbuffered=unbuffered):
                self.assertEqual(self.jig_gone("check", mode, unbuffered=unbuffered).returncode, 1)

    def test_exit_code_survives_when_the_merged_stream_is_gone(self):  # the `2>&1 | head -1` shape
        self.good_fix()
        for mode, unbuffered in self.cases:
            with self.subTest(mode=mode, unbuffered=unbuffered):
                self.assertEqual(self.jig_gone("check", mode, both=True, unbuffered=unbuffered).returncode, 0)

    def test_teeth_keeps_its_result_when_its_readers_are_gone(self):
        import shlex
        self.commit_fix()
        for unbuffered in (False, True):
            with self.subTest(unbuffered=unbuffered):
                r = self.jig_gone("teeth", "--", *REAL, unbuffered=unbuffered)
                self.assertEqual((r.returncode, r.stdout), (0, f"Jig-Teeth: base:{self.root[:12]} cmd:{shlex.join(REAL)}\n"))
                self.assertEqual(self.jig_gone("teeth", "--", *REAL, both=True, unbuffered=unbuffered).returncode, 0)

    def test_a_stream_closed_from_the_start_changes_nothing(self):  # `>&-`: Python sets sys.stdout to None
        self.good_fix()
        for mode in self.modes:
            for closed, out in ((">&-", ""), ("2>&-", "jig check: ok\n")):
                with self.subTest(mode=mode, closed=closed):
                    r = subprocess.run(["sh", "-c", f'exec "$0" "$@" {closed}', sys.executable, str(JIG), "check", mode],
                                       cwd=self.dir, env=clean_env(), capture_output=True, text=True)
                    self.assertEqual((r.returncode, r.stdout), (0, out), r.stderr)

    def test_a_failed_time_write_does_not_hide_the_steps_own_error(self):
        import io
        sys.path.insert(0, str(V3 / "plugin"))
        self.addCleanup(sys.path.remove, str(V3 / "plugin"))
        from jig.progress import Progress as Steps

        class Gone(io.StringIO):
            def write(self, s):  # the label gets out; the reader leaves before the time
                if self.getvalue():
                    raise BrokenPipeError
                return super().write(s)

        with self.assertRaises(Exception) as cm, Steps(Gone()).step("test on HEAD"):
            raise ValueError("the step's own error")
        self.assertIsInstance(cm.exception, ValueError)


class CiTemplate(Repo):
    """AC 6: the workflow template's command, run as CI runs it (PR base ref, no config)."""

    def clone_as_ci(self):
        ci = self.dir + "-ci"
        run(["git", "clone", "-q", self.dir, ci], self.dir)
        run(["git", "checkout", "-q", "fix"], ci)
        self.addCleanup(lambda: run(["rm", "-rf", ci], self.dir))
        return ci

    def test_template_runs_check_pr_with_full_history(self):
        from support import V3
        text = (V3 / "ci" / "jig-check.yml").read_text()
        self.assertIn('bin/jig" check --pr', text)
        self.assertIn("fetch-depth: 0", text)
        self.assertIn("GITHUB_BASE_REF", text)
        self.assertIn("github.event.pull_request.head.sha", text)

    def test_ci_passes_good(self):
        self.good_fix()
        ci = self.clone_as_ci()
        env = {"GITHUB_BASE_REF": "main"}
        self.assertEqual(jig(ci, "check", "--pr", env=env).returncode, 0)

    def test_ci_fails_missing_review(self):
        self.good_fix(review=None)
        r = jig(self.clone_as_ci(), "check", "--pr", env={"GITHUB_BASE_REF": "main"})
        self.assertBlocked(r, "REVIEW_MISSING")

    def test_ci_fails_forged_teeth(self):
        self.good_fix(teeth=VACUOUS)
        ci = self.clone_as_ci()
        r = jig(ci, "check", "--pr", env={"GITHUB_BASE_REF": "main"})
        self.assertBlocked(r, "TEETH_VACUOUS")

    def ci_blocks(self, code, **kw):
        self.good_fix(**kw)
        r = jig(self.clone_as_ci(), "check", "--pr", env={"GITHUB_BASE_REF": "main"})
        self.assertBlocked(r, code)

    def test_ci_fails_missing_teeth(self):
        self.ci_blocks("TEETH_MISSING", teeth=None)

    def test_ci_fails_non_pass_verdict(self):
        self.ci_blocks("REVIEW_VERDICT", review="fail")

    def test_ci_fails_covers_other_bug(self):
        self.ci_blocks("REVIEW_COVERS", covers="B2")

    def test_ci_fails_stale_tree(self):
        self.ci_blocks("REVIEW_STALE", tree="0" * 40)


if __name__ == "__main__":
    unittest.main()
