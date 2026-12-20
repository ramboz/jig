"""Slice 134-03: the cost report, against small hand-written Copilot event logs."""

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

from support import V3, run

COST = V3 / "tools" / "cost.py"


class Log:
    """One session's events.jsonl, written the way Copilot CLI 1.0.12x writes it."""

    def __init__(self, home, sid, repo="acme/shop", cwd="/w/shop", branch="main", day="2026-12-01"):
        self.path = Path(home, "session-state", sid, "events.jsonl")
        self.path.parent.mkdir(parents=True)
        self.sid, self.day, self.n, self.total = sid, day, 0, 0
        ctx = {"cwd": cwd, "branch": branch}
        if repo:
            ctx["repository"] = repo
        self.ev("session.start", {"sessionId": sid, "context": ctx})

    def raw(self, line):
        with self.path.open("a") as fh:
            fh.write(line + "\n")

    def ev(self, kind, data, agent=None):
        self.n += 1
        r = {
            "type": kind,
            "data": data,
            "id": f"{self.sid}-{self.n}",
            "timestamp": f"{self.day}T10:{self.n // 60:02d}:{self.n % 60:02d}.000Z",
        }
        if agent:
            r["agentId"] = agent
        self.raw(json.dumps(r))

    def ask(self, text, source=None):
        self.ev("user.message", {"content": text, **({"source": source} if source else {})})

    def call(self, credits, *tools, agent=None, usage_id=None, model="claude-sonnet-5.5"):
        """One model call, in Copilot's order: its price, then one message per tool request."""
        uid = usage_id or f"{self.sid}-u{self.n}"
        self.total += credits
        usage = {
            "accounting": {"sourceSessionId": self.sid, "usageId": uid},
            "model": model,
            "copilotUsage": {"totalNanoAiu": int(credits * 1e9)},
        }
        self.ev("session.usage_record", {"usage": usage}, agent)
        for name, args in tools or [(None, None)]:
            reqs = [{"name": name, "arguments": args}] if name else []
            self.ev("assistant.message", {"apiCallId": uid, "toolRequests": reqs}, agent)

    def name(self, text, by_owner=True):
        (self.path.parent / "workspace.yaml").write_text(
            f"id: {self.sid}\nname: {text}\nuser_named: {str(by_owner).lower()}\n"
        )

    def checkpoint(self, total, day=None):
        self.day = day or self.day
        self.ev("session.usage_checkpoint", {"totalNanoAiu": int(total * 1e9)})

    def spawn(self, agent, name, desc=""):
        self.ev(
            "subagent.started",
            {"agentName": name, "agentDisplayName": "x", "agentDescription": desc},
            agent,
        )

    def end(self, total=None):
        self.ev(
            "session.shutdown",
            {"totalNanoAiu": int((self.total if total is None else total) * 1e9)},
        )


class ClaudeLog:
    """One Claude Code transcript and its subagents, written the way Claude Code 2.1 writes them."""

    def __init__(self, home, sid, cwd="/w/shop"):
        self.path = Path(home, "projects", "-w-shop", f"{sid}.jsonl")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.sid, self.cwd, self.n = sid, cwd, 0

    def raw(self, entry, path=None):
        entry = {"cwd": self.cwd, "sessionId": self.sid, **entry}
        self.n += 1
        entry.setdefault("timestamp", f"2026-12-01T10:{self.n // 60:02d}:{self.n % 60:02d}.000Z")
        with (path or self.path).open("a") as fh:
            fh.write(json.dumps(entry, separators=(",", ":")) + "\n")

    def ask(self, text, origin="human", meta=False, **extra):
        message = {"role": "user", "content": text}
        entry = {"type": "user", "turnOrigin": origin, "isMeta": meta, "message": message}
        self.raw({**entry, **extra})

    def call(self, out, *tools, read=0, model="claude-sonnet-5-5", mid=None, agent=None, blocks=1):
        usage = {"input_tokens": 0, "output_tokens": out, "cache_read_input_tokens": read}
        ids = [f"t{self.n}-{i}" for i in range(len(tools))]
        content = [
            {"type": "tool_use", "id": i, "name": n, "input": a} for i, (n, a) in zip(ids, tools)
        ] or [{"type": "text", "text": "ok"}]
        mid = mid or f"m-{self.sid}-{self.n}"
        path = self.path.with_suffix("") / "subagents" / f"agent-{agent}.jsonl" if agent else None
        for block in [content] if blocks == 1 else [[b] for b in content]:
            message = {"id": mid, "model": model, "usage": usage, "content": block}
            self.raw({"type": "assistant", "requestId": f"r-{mid}", "message": message}, path)
        return ids

    def spawn(self, agent, kind, desc, tool_id):
        folder = self.path.with_suffix("") / "subagents"
        folder.mkdir(parents=True, exist_ok=True)
        meta = {"agentType": kind, "description": desc, "toolUseId": tool_id, "spawnDepth": 1}
        (folder / f"agent-{agent}.meta.json").write_text(json.dumps(meta))

    def same_process(self, start):
        text = self.path.read_text()
        self.path.write_text(
            text.replace('"type":"cost-state"', f'"type":"cost-state","startTime":{start}')
        )

    def total(self, **models):
        """The host's running cost: model=(dollars, output tokens[, cache-read tokens])."""
        usage = {
            m.replace("_", "-"): {
                "costUSD": d,
                "outputTokens": out[0],
                "cacheReadInputTokens": out[1] if len(out) > 1 else 0,
            }
            for m, (d, *out) in models.items()
        }
        dollars = sum(v[0] for v in models.values())
        self.raw({"type": "cost-state", "totalCostUSD": dollars, "modelUsage": usage})


class CodexLog:
    """One Codex thread, written the way Codex 0.116 to 0.174 write it."""

    def __init__(
        self, home, sid, cwd="/w/shop", role=None, parent=None, url=None, minute=0, forked_from=None
    ):
        self.path = Path(
            home, "sessions", "2026", "12", "01", f"rollout-2026-12-01T10-00-00-{sid}.jsonl"
        )
        self.path.parent.mkdir(parents=True, exist_ok=True)
        spawn = {"agent_role": role, "parent_thread_id": parent}
        source = {"subagent": {"thread_spawn": spawn}} if role or parent else "cli"
        source = {"subagent": {"other": "guardian"}} if role == "guardian" else source
        self.n, self.minute = 0, minute
        meta = {"id": sid, "cwd": cwd, "source": source, "git": {"repository_url": url}}
        self.raw(
            "session_meta", {**meta, **({"forked_from_id": forked_from} if forked_from else {})}
        )
        self.raw("turn_context", {"cwd": cwd, "model": "gpt-5.5"})

    def raw(self, kind, payload):
        self.n += 1
        entry = {
            "timestamp": f"2026-12-01T11:{self.minute:02d}:{self.n:02d}.000Z",
            "type": kind,
            "payload": payload,
        }
        with self.path.open("a") as fh:
            fh.write(json.dumps(entry) + "\n")

    def ask(self, text):
        self.n += 1
        item = {
            "type": "UserMessage",
            "id": f"u{self.n}",
            "content": [{"type": "text", "text": text}],
        }
        self.raw("event_msg", {"type": "item_completed", "item": item})

    def run(self, cmd, call_id=None):
        call = {
            "type": "function_call",
            "name": "exec_command",
            "arguments": json.dumps({"cmd": cmd}),
        }
        self.raw("response_item", {**call, "call_id": call_id or f"c-{self.path.stem}-{self.n}"})

    def script(self, js):
        self.raw("response_item", {"type": "custom_tool_call", "name": "exec", "input": js})

    def count(self, total, last):
        info = {
            "total_token_usage": {"total_tokens": total},
            "last_token_usage": {"total_tokens": last},
        }
        self.raw("event_msg", {"type": "token_count", "info": info})


def bash(cmd):
    return ("bash", {"command": cmd})


VIEW = ("view", {"path": "/w/shop/a.py"})
EDIT = ("edit", {"path": "/w/shop/a.py", "new_str": "x"})


class Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.home = self._tmp.name

    def log(self, sid="s1", **kw):
        return Log(self.home, sid, **kw)

    def cost(self, *args):
        homes = {"COPILOT_HOME": self.home, "CLAUDE_CONFIG_DIR": self.home, "CODEX_HOME": self.home}
        return run([sys.executable, str(COST), *args], self.home, homes)

    def report(self, *args):
        r = self.cost("--json", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return {h["host"]: h for h in json.loads(r.stdout)["hosts"]}

    def by(self, dim, *args):
        r = self.cost("--by", dim, "--json", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return {" / ".join(x["key"]): x["cost"] for x in json.loads(r.stdout)["hosts"][0]["rows"]}


class Cost(Base):
    # totals

    def test_total_matches_the_host_and_the_default_view_has_four_tables(self):
        s = self.log()
        s.ask("do it")
        s.call(3, EDIT)
        s.call(1.5)
        s.end()
        r = self.cost()
        self.assertEqual(r.returncode, 0, r.stderr)
        head = r.stdout.splitlines()[0]
        self.assertIn("4.5 credits", head)
        self.assertIn("1 session", head)
        self.assertIn("2026-12-01", head)
        for title in ("By project", "By task", "By ticket", "By agent", "Ticket evidence"):
            self.assertIn(title, r.stdout)

    def test_a_call_copied_into_a_second_session_counts_once(self):
        for sid in ("s1", "s2"):
            s = self.log(sid)
            s.call(5, usage_id="same")
            s.end()
            # the copied record keeps the id of the session it was first billed to
            s.path.write_text(
                s.path.read_text().replace('"sourceSessionId": "s2"', '"sourceSessionId": "s1"')
            )
        self.assertEqual(self.by("project"), {"acme/shop": 5})

    def test_compaction_is_priced(self):
        s = self.log()
        s.ev(
            "session.compaction_complete",
            {
                "compactionTokensUsed": {
                    "model": "m",
                    "copilotUsage": {"totalNanoAiu": 2_000_000_000},
                }
            },
        )
        self.assertEqual(self.by("task"), {"compaction": 2})

    def test_spend_the_host_did_not_itemise_is_shown(self):
        s = self.log()
        s.ask("SITES-1234")
        s.call(3, EDIT)
        s.end(total=10)
        self.assertEqual(self.by("task"), {"implement": 3, "(not itemised)": 7})
        self.assertEqual(self.by("ticket"), {"SITES-1234": 3, "(not itemised)": 7})
        self.assertEqual(self.by("project"), {"acme/shop": 10})

    def test_unitemised_spend_is_dated_when_the_host_first_counted_it(self):
        s = self.log(day="2026-10-07")
        s.checkpoint(100)
        s.checkpoint(130, day="2026-10-20")
        s.day = "2026-11-05"
        s.call(5, EDIT)
        s.end(total=135)
        self.assertEqual(self.by("month"), {"2026-10": 130, "2026-11": 5})
        self.assertEqual(
            self.by("task", "--since", "2026-10-15"), {"(not itemised)": 30, "implement": 5}
        )

    def test_a_price_logged_late_is_not_unitemised_spend(self):
        s = self.log()
        s.checkpoint(8)
        s.call(8, EDIT)
        s.checkpoint(8)
        self.assertEqual(self.by("task"), {"implement": 8})

    def test_a_price_logged_after_the_last_checkpoint_counts_once(self):
        s = self.log()
        s.checkpoint(8)
        s.call(8, EDIT)
        self.assertEqual(self.by("task"), {"implement": 8})

    def test_a_session_deleted_during_the_run_is_skipped(self):
        self.log("s1").call(2, EDIT)
        sys.path.insert(0, str(COST.parent))
        self.addCleanup(sys.path.remove, str(COST.parent))
        import cost

        logs = [Path(self.home, "session-state", s, "events.jsonl") for s in ("gone", "s1")]
        found = cost.load([(cost.Copilot, p) for p in logs])
        self.assertEqual([c.cost for s in found for c in s.calls], [2])

    def test_a_copied_compaction_counts_once(self):
        for sid in ("s1", "s2"):
            s = self.log(sid)
            usage = {"model": "m", "copilotUsage": {"totalNanoAiu": 2_000_000_000}}
            s.raw(
                json.dumps(
                    {
                        "type": "session.compaction_complete",
                        "id": "same",
                        "timestamp": "2026-12-01T10:00:00Z",
                        "data": {"compactionTokensUsed": usage},
                    }
                )
            )
        self.assertEqual(self.by("task"), {"compaction": 2})

    # project

    def test_project_is_the_repository_else_the_folder(self):
        self.log("s1").call(1)
        self.log("s2", repo=None, cwd="/w/notes").call(2)
        self.log("s3", repo=None, cwd=f"{self.home}/chats/2026-12-01/fuzzy-otter").call(4)
        self.log("s4", repo=None, cwd="/private/tmp/try").call(8)
        self.log("s5", repo=None, cwd="/w/bench/.claude/worktrees/gone-1").call(16)
        self.assertEqual(
            self.by("project"),
            {"bench": 16, "(no repository)": 12, "notes": 2, "acme/shop": 1},
        )

    # task

    def test_task_comes_from_what_the_call_did(self):
        s = self.log()
        s.ask("go")
        s.call(1, EDIT)
        s.call(2, ("edit", {"path": "/w/shop/docs/specs/001-a/spec.md"}))
        s.call(4, bash("python3 -m pytest -q"))
        s.call(8, bash("git add -A && git commit -qm x && git push"))
        s.call(16, ("send_session_message", {"message": "go on"}))
        self.assertEqual(self.by("task"), {"implement": 5, "spec": 2, "ship": 8, "coordinate": 16})

    def test_each_price_goes_with_its_own_tools(self):
        s = self.log()
        s.call(1, EDIT)
        s.call(10, bash("git push"))
        s.call(100, EDIT)
        s.call(1000, ("send_session_message", {"message": "x"}))
        self.assertEqual(self.by("task"), {"implement": 101, "ship": 10, "coordinate": 1000})

    def test_one_call_with_several_messages_uses_all_its_tools(self):
        s = self.log()
        s.call(1, VIEW, EDIT, VIEW)
        self.assertEqual(self.by("task"), {"implement": 1})

    def test_patch_paths_decide_between_code_and_docs(self):
        s = self.log()
        s.call(1, ("apply_patch", "*** Begin Patch\n*** Update File: docs/a.md\n+x\n"))
        s.call(
            2,
            (
                "apply_patch",
                "*** Begin Patch\n*** Update File: docs/a.md\n*** Add File: b.py\n+x\n",
            ),
        )
        self.assertEqual(self.by("task"), {"docs": 1, "implement": 2})

    def test_reading_takes_the_task_of_the_next_acting_call_in_the_same_request(self):
        s = self.log()
        s.ask("fix it")
        s.call(1, VIEW)
        s.call(2, EDIT)
        s.call(4)  # the closing answer
        s.ask("how does it work?")
        s.call(8, VIEW)
        self.assertEqual(self.by("task"), {"implement": 7, "research": 8})

    def test_an_autopilot_nudge_is_not_a_new_request(self):
        s = self.log()
        s.ask("fix it")
        s.call(1, VIEW)
        s.ask("continue", source="autopilot")
        s.call(2, EDIT)
        self.assertEqual(self.by("task"), {"implement": 3})

    def test_subagent_role_then_description_then_actions(self):
        s = self.log()
        s.spawn("a1", "jig:reviewer")
        s.call(1, EDIT, agent="a1")
        s.spawn("a2", "general-purpose", "Verify the fix")
        s.call(2, VIEW, agent="a2")
        s.spawn("a3", "general-purpose", "Slice 4")
        s.call(4, VIEW, agent="a3")
        s.call(8, EDIT, agent="a3")
        self.assertEqual(self.by("task"), {"review": 3, "implement": 12})
        self.assertEqual(self.by("agent"), {"jig:reviewer": 1, "general-purpose": 14})

    def test_notes_and_data_are_not_the_product(self):
        s = self.log()
        s.ask("look into it")
        s.call(1, bash("cat > /tmp/probe.py <<E\nE"))
        s.call(2, ("create", {"path": "/Users/me/.copilot/session-state/x/files/receipt.md"}))
        s.call(4, bash("python3 -c \"open('out.json', 'w').write('')\""))
        s.ask("now write it up")
        s.call(8, bash("cat >> docs/notes.md <<E\nE"))
        s.ask("and the code")
        s.call(16, bash("sed -i '' s/a/b/ src/app.ts"))
        self.assertEqual(self.by("task"), {"research": 7, "docs": 8, "implement": 16})

    def test_a_request_worded_as_a_review_is_one_but_acting_on_review_comments_is_not(self):
        s = self.log()
        s.ask("Re-review PR #12 with the latest fixes")
        s.call(1, VIEW)
        s.call(2, ("task", {"description": "craft pass"}))
        s.ask("Address the review comments on #12")
        s.call(4, VIEW)
        s.call(8, EDIT)
        self.assertEqual(self.by("task"), {"review": 3, "implement": 12})

    def test_reading_after_a_child_session_reports_is_coordination(self):
        s = self.log()
        s.ask('Session "api work" finished processing.')
        s.call(1, VIEW)
        self.assertEqual(self.by("task"), {"coordinate": 1})

    def test_a_review_skill_makes_the_request_a_review(self):
        s = self.log()
        s.ask("review the PR")
        s.ev("skill.invoked", {"name": "pr-review"})
        s.call(1, VIEW)
        s.call(2, bash("cat > /tmp/notes.py <<E\nE"))
        s.call(4, bash("gh pr review 7 --approve"))
        s.ask("now fix it")
        s.call(8, EDIT)
        self.assertEqual(self.by("task"), {"review": 7, "implement": 8})

    def test_a_review_skill_does_not_claim_the_work_before_it(self):
        s = self.log()
        s.ask("write the spec and have it checked")
        s.call(1, ("create", {"path": "/w/shop/docs/a.md"}))
        s.ev("skill.invoked", {"name": "independent-review"})
        s.call(2, VIEW)
        self.assertEqual(self.by("task"), {"docs": 1, "review": 2})

    def test_a_skill_ends_with_the_request_that_loaded_it(self):
        s = self.log()
        s.ask("build it")
        s.ev("skill.invoked", {"name": "build"})
        s.call(1, EDIT)
        s.ask("what is the weather?")
        s.call(2)
        self.assertEqual(self.by("skill"), {"build": 1, "(none)": 2})

    def test_skill_is_the_last_one_the_same_agent_loaded(self):
        s = self.log()
        s.call(1)
        s.ev("skill.invoked", {"name": "build"})
        s.spawn("a1", "code-review")
        s.call(2, agent="a1")
        s.call(4, EDIT)
        s.ev("skill.invoked_ref", {"name": "review"})
        s.call(8)
        self.assertEqual(self.by("skill"), {"(none)": 3, "build": 4, "review": 8})

    def test_the_task_table_says_it_is_rough(self):
        self.log().call(1, EDIT)
        self.assertIn("rough guess", self.cost().stdout)
        self.assertIn("rough guess", self.cost("--by", "project,task").stdout)
        self.assertNotIn("rough guess", self.cost("--by", "project").stdout)

    # ticket

    def test_commit_trailer_covers_the_work_that_led_up_to_it(self):
        s = self.log()
        s.ask("build the next two slices of SITES-9999")
        s.call(1, EDIT)
        s.call(2, bash("git commit -qm 'feat\n\nJig-Spec: 007-01'"))
        s.call(4, EDIT)
        s.call(8, bash("git commit -qm 'feat\n\nJig-Spec: 007-02'"))
        s.call(16)
        self.assertEqual(self.by("ticket"), {"007-01 @ acme/shop": 3, "007-02 @ acme/shop": 28})
        self.assertEqual(self.by("spec"), {"spec 007 @ acme/shop": 31})

    def test_a_commit_message_naming_one_item_counts_but_a_list_does_not(self):
        s = self.log()
        s.ask("SITES-9999")
        s.call(1, EDIT)
        s.call(2, bash("git add -A && git commit -qm 'feat(007-01): add limit' && git push"))
        s.ask("SITES-9999 again")
        s.call(4, bash("git commit -qm 'docs: close 007-01, 007-02'"))
        self.assertEqual(self.by("ticket"), {"007-01 @ acme/shop": 3, "SITES-9999": 4})

    def test_a_trailer_listing_two_slices_names_neither(self):
        s = self.log()
        s.ask("SITES-9999")
        s.call(1, bash("git commit -qm 'feat\n\nJig-Spec: 007-01, 007-02'"))
        self.assertEqual(self.by("ticket"), {"SITES-9999": 1})

    def test_commit_messages_are_read_as_typed(self):
        s = self.log("s1")
        s.call(1, bash("git commit -qF - <<'E'\nSITES-1234\nE"))
        t = self.log("s2")
        t.call(2, bash("git -C /w/shop commit -qm 'fix DS-42'"))
        self.assertEqual(self.by("ticket"), {"SITES-1234": 1, "DS-42": 2})

    def test_a_commit_inside_test_text_or_after_the_commit_names_nothing(self):  # gauge build logs
        s = self.log()
        s.ask("SITES-9999")
        for cmd in ("cat > tests/test_t.py <<'E'\nrun(\"git commit -qm 'x\\n\\nJig-Spec: 999-01'\")\nE",
                    "python3 -c \"run('git commit -qm feat-999-01')\"",
                    "git commit -qm 'feat: tidy' && cat > gen.sh <<'E'\njig tag item=007-02\nJig-Spec: 007-02\nE"):
            s.call(1, bash(cmd))
        self.assertEqual(self.by("ticket"), {"SITES-9999": 3})

    def test_a_commit_message_from_a_here_document_counts(self):
        s = self.log()
        s.call(1, bash("git commit -qm \"$(cat <<'E'\nfeat\n\nJig-Spec: 007-01\nE\n)\" && git push"))
        s.call(2, bash('git -C "/w/shop" commit -qm "feat\n\nJig-Spec: 007-02"'))
        s.call(4, bash('git commit -q \\\n  -m "feat\n\nJig-Spec: 007-03"'))
        self.assertEqual(self.by("ticket"), {"007-01 @ acme/shop": 1, "007-02 @ acme/shop": 2, "007-03 @ acme/shop": 4})

    def test_files_touched_after_the_last_commit_start_the_next_item(self):
        s = self.log()
        s.call(1, bash("git commit -qm 'feat: 007-01'"))
        s.call(2)
        self.assertEqual(self.by("ticket"), {"007-01 @ acme/shop": 3})
        s.call(4, VIEW, ("view", {"path": "docs/specs/007-x/slice-02-y.md"}))
        self.assertEqual(self.by("ticket"), {"007-01 @ acme/shop": 1, "007-02 @ acme/shop": 6})

    def test_a_long_session_follows_the_file_in_hand(self):
        s = self.log()
        for n in (1, 2):
            for _ in range(40):
                s.call(1, ("edit", {"path": f"docs/specs/007-x/slice-0{n}-y.md"}))
        got = self.by("ticket")
        self.assertEqual(sum(got.values()), 80)
        self.assertGreaterEqual(got["007-02 @ acme/shop"], 20)

    def test_file_worked_on_beats_the_ids_in_the_request(self):
        s = self.log()
        s.ask("continue after 007-01")
        s.call(1, ("edit", {"path": "/w/shop/docs/specs/007-x/slice-02-y.md"}))
        s.ask("look at docs")
        s.call(2, ("edit", {"path": "/w/shop/docs/bugs/012-crash/bug.md"}))
        s.call(4, ("edit", {"path": "/w/shop/docs/bugs/012-crash/bug.md"}))
        self.assertEqual(self.by("ticket"), {"007-02 @ acme/shop": 1, "bug 012 @ acme/shop": 6})

    def test_request_ids_carry_until_the_next_request_that_names_one(self):
        s = self.log()
        s.ask("take SITES-1234, then SITES-5678")
        s.call(1, EDIT)
        s.ask("looks good, go on")
        s.call(2, EDIT)
        s.ask("now DS-42")
        s.call(4, EDIT)
        self.assertEqual(self.by("ticket"), {"SITES-1234": 3, "DS-42": 4})

    def test_pull_request_is_the_last_resort_and_none_is_none(self):
        s = self.log("s1")
        s.ask("review https://github.com/acme/shop/pull/77")
        s.call(1)
        t = self.log("s2")
        t.ask(
            "hello, ISO-8601, ADR-0055, MCP-32603, line 120-35, lines 130-35 "
            "and 2026-12-09 are not tickets"
        )
        t.call(2)
        self.assertEqual(self.by("ticket"), {"PR 77 @ acme/shop": 1, "(none)": 2})

    def test_a_subagent_named_for_a_ticket_is_charged_to_it(self):
        s = self.log()
        s.ask("run 007-01")
        s.spawn("a1", "code-review", "Review slice 007-03")
        s.call(1, VIEW, agent="a1")
        s.call(2, EDIT)
        self.assertEqual(self.by("ticket"), {"007-03 @ acme/shop": 1, "007-01 @ acme/shop": 2})
        evidence = self.report()["copilot"]["ticket_evidence"]
        self.assertEqual(evidence, {"request": 2, "subagent description": 1})
        s.call(4, bash("git commit -qm 'feat: 007-01'"))
        self.assertEqual(self.by("ticket"), {"007-03 @ acme/shop": 1, "007-01 @ acme/shop": 6})

    def test_the_same_slice_number_in_two_projects_stays_apart(self):
        for sid, repo in (("s1", "acme/shop"), ("s2", "acme/api")):
            s = self.log(sid, repo=repo)
            s.ask("build 007-01")
            s.call(1, EDIT)
        self.assertEqual(self.by("ticket"), {"007-01 @ acme/shop": 1, "007-01 @ acme/api": 1})
        self.assertEqual(self.by("project,ticket", "--project", "api"), {"acme/api / 007-01": 1})

    def test_evidence_shares_are_reported(self):
        s = self.log()
        s.ask("SITES-1234")
        s.call(3, EDIT)
        self.log("s2").call(1)
        self.assertEqual(self.report()["copilot"]["ticket_evidence"], {"request": 3, "none": 1})

    # shaping the output

    def test_nesting_filters_and_top(self):
        s = self.log("s1", day="2026-11-01")
        s.ask("SITES-1234")
        s.call(1, EDIT)
        t = self.log("s2", repo="acme/api", day="2026-12-01")
        t.ask("DS-42")
        t.call(2, EDIT)
        t.call(4, bash("git push"))
        self.assertEqual(
            self.by("project,task"),
            {"acme/shop / implement": 1, "acme/api / implement": 2, "acme/api / ship": 4},
        )
        self.assertEqual(self.by("task", "--project", "api"), {"implement": 2, "ship": 4})
        self.assertEqual(self.by("task", "--ticket", "SITES-1234"), {"implement": 1})
        self.assertEqual(self.by("month", "--since", "2026-11-15"), {"2026-12": 6})
        self.assertEqual(self.by("project", "--top", "1"), {"acme/api": 6, "(1 more)": 1})

    def test_bad_dimension_is_refused(self):
        r = self.cost("--by", "colour")
        self.assertEqual(r.returncode, 2)
        self.assertIn("project", r.stderr)

    # robustness

    def test_broken_lines_are_skipped(self):
        s = self.log()
        s.raw('{"type": "session.usage_record", "data": ')
        s.raw('{"type": "session.usage_record", "data": {"usage": null}}')
        s.raw('["session.usage_record"]')
        s.raw('{"type": "session.usage_record", "data": {"usage": "x"}}')
        s.raw('{"type": "session.start", "data": {"context": "x"}}')
        s.call(2, EDIT)
        self.assertEqual(self.by("project"), {"acme/shop": 2})

    def test_no_logs_and_no_prices_say_so(self):
        r = self.cost()
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertIn("no session logs", r.stderr)
        self.log().ask("hi")
        r = self.cost()
        self.assertEqual((r.returncode, r.stdout), (1, ""))
        self.assertIn("no costs", r.stderr)

    def test_only_names_given_on_purpose_are_shown_never_request_text(self):
        for sid, name, by_owner in (
            ("aaaaaaaa-1", "cost report ideas", True),
            ("bbbbbbbb-1", "make the checkout faster", False),
            ("cccccccc-1", "please fix the login", True),
            ("dddddddd-1", "|-", True),
        ):
            s = self.log(sid)
            s.name(name, by_owner)
            s.ask("please fix the login")
            s.call(1, EDIT)
        self.assertEqual(
            set(self.by("session")),
            {"cost report ideas (aaaaaaaa)", "bbbbbbbb", "cccccccc", "dddddddd"},
        )

    def test_writes_nothing_and_prints_no_request_text(self):
        s = self.log()
        s.ask("SITES-1234 the secret plan")
        s.call(1, EDIT)
        before = sorted((str(p), p.stat().st_mtime_ns) for p in Path(self.home).rglob("*"))
        out = self.cost().stdout + self.cost("--json").stdout + self.cost("--by", "session").stdout
        self.assertNotIn("secret plan", out)
        self.assertEqual(
            before, sorted((str(p), p.stat().st_mtime_ns) for p in Path(self.home).rglob("*"))
        )


class Tagging(Base):
    def test_a_tag_names_task_and_ticket_until_the_next_request(self):
        s = self.log()
        s.ask("go")
        s.call(1, VIEW)
        s.call(2, bash("python3 /p/jig/bin/jig tag task=architecture item=SITES-9"))
        s.call(4, EDIT)
        s.ask("next")
        s.call(8, EDIT)
        self.assertEqual(self.by("task"), {"architecture": 7, "implement": 8})
        self.assertEqual(self.by("ticket"), {"(none)": 9, "SITES-9": 6})
        host = self.report()["copilot"]
        self.assertEqual(host["task_source"], {"guess": 9, "tag": 6})
        self.assertEqual(host["ticket_evidence"], {"none": 9, "tag": 6})

    def test_only_a_command_that_runs_jig_tag_is_a_tag(self):
        s = self.log()
        for cmd in (
            'echo "jig tag task=review"',
            "git commit -qm 'docs: jig tag task=review'",
            "cat > x.md <<E\nRun <jig> tag task=review first\nE",
            "python3 - <<E\njig tag task=review\nE",
            'run("jig tag task=review")',
            'echo "done; jig tag task=review"',
            'git commit -qm "fix: x\n\njig tag task=review"',
            'python3 -c "\njig tag task=review"',
            "jig tag taSk=review",
            "jig tag task=$KIND",
        ):
            s.call(1, bash(cmd))
        s.ask("next")
        s.call(2, bash("cd /w/shop && : jig tag task=ship"))
        s.ask("next")
        s.call(4, bash("$HOME/x/jig tag task=ship; ls"))
        s.ask("next")
        s.call(8, bash("python3 - <<'E'\nprint(1)\nE\npython3 /p/bin/jig tag task=ship"))
        self.assertEqual(self.report()["copilot"]["task_source"], {"guess": 10, "tag": 14})

    def test_a_tag_through_a_shell_variable_counts(self):  # gauge build logs: `J=/path/jig; $J tag ...`
        s = self.log()
        for cmd in ("J=/p/jig/bin/jig; $J tag task=ship item=018-02", 'J="/p/bin/jig"\n"$J" tag task=ship',
                    "JIG=/p/jig && ${JIG} tag task=ship"):
            s.ask("next")
            s.call(1, bash(cmd))
        for cmd in ("X=/bin/echo; $X tag task=ship", "$J tag task=ship", "J=/p/jig; echo \"$J tag task=ship\"",
                    "J=/p/jig; $J tagx task=ship", 'echo " J=/p/jig ok"; $J tag task=ship'):
            s.ask("next")
            s.call(2, bash(cmd))
        self.assertEqual(self.report()["copilot"]["task_source"], {"guess": 10, "tag": 3})
        self.assertEqual(self.by("ticket")["018-02 @ acme/shop"], 1)

    def test_a_subagent_keeps_the_item_but_its_type_names_the_task(self):
        s = self.log()
        s.call(1, bash("jig tag task=implement item=134-04"))
        s.spawn("a1", "jig:reviewer")
        s.call(2, VIEW, agent="a1")
        self.assertEqual(
            self.by("task,ticket"),
            {"implement / 134-04 @ acme/shop": 1, "review / 134-04 @ acme/shop": 2},
        )
        self.assertEqual(self.report()["copilot"]["task_source"], {"agent": 2, "tag": 1})

    def test_several_tags_in_one_command_all_count_and_a_spec_number_is_a_spec(self):
        s = self.log()
        s.call(1, bash("jig tag task=ship; jig tag item=134"))
        self.assertEqual(self.by("task,spec"), {"ship / spec 134 @ acme/shop": 1})

    def test_a_tag_outranks_a_subagent_description_and_a_type_outranks_a_skill(self):
        s = self.log()
        s.call(1, bash("jig tag item=134-04"))
        s.spawn("a1", "implementer", "Review slice 007-03")
        s.ev("skill.invoked", {"name": "independent-review"}, "a1")
        s.call(2, VIEW, agent="a1")
        self.assertEqual(
            self.by("agent,task,ticket"),
            {
                "implementer / implement / 134-04 @ acme/shop": 2,
                "main session / research / 134-04 @ acme/shop": 1,
            },
        )

    def test_agent_type_then_skill_then_a_guess(self):
        s = self.log()
        s.spawn("a1", "implementer")
        s.call(1, VIEW, agent="a1")
        s.ask("write the spec")
        s.ev("skill.invoked", {"name": "spec-workflow"})
        s.call(2, EDIT)
        s.ask("look around")
        s.call(4, VIEW)
        self.assertEqual(self.by("task"), {"implement": 1, "spec": 2, "research": 4})
        self.assertEqual(
            self.report()["copilot"]["task_source"], {"guess": 4, "skill": 2, "agent": 1}
        )

    def test_names_map_to_kinds(self):
        sys.path.insert(0, str(COST.parent))
        self.addCleanup(sys.path.remove, str(COST.parent))
        import cost

        kinds = {
            "jig:reviewer": "review",
            "rubber-duck": "review",
            "bug-fix": "debug",
            "fix": "debug",
            "Explore": "research",
            "anthropic-skills:deep-research": "research",
            "Plan": "architecture",
            "decide": "architecture",
            "spec-workflow": "spec",
            "jig:implementer": "implement",
            "tdd-loop": "implement",
            "slice-land": "ship",
            "memory-sync": "docs",
            "om-orchestrator": "coordinate",
            "general-purpose": None,
            "chrome-devtools": None,
        }
        self.assertEqual({k: cost.category(k) for k in kinds}, kinds)

    def test_writing_a_decision_record_is_architecture_and_a_spec_is_spec(self):
        s = self.log()
        s.call(1, ("create", {"path": "/w/shop/docs/decisions/adr-0001-x.md"}))
        s.ask("next")
        s.call(2, ("create", {"path": "/w/shop/docs/specs/001-a/slice-01-x.md"}))
        s.ask("next")
        s.call(4, ("create", {"path": "/w/shop/README.md"}))
        self.assertEqual(self.by("task"), {"architecture": 1, "spec": 2, "docs": 4})

    def test_any_tag_key_can_be_a_dimension(self):
        s = self.log()
        s.call(1, bash("jig tag phase=red"))
        s.ask("next")
        s.call(2)
        self.assertEqual(self.by("tag.phase"), {"red": 1, "(none)": 2})
        self.assertNotEqual(self.cost("--by", "tag.Phase").returncode, 0)


class Hosts(Base):
    def claude(self, sid="c1", **kw):
        return ClaudeLog(self.home, sid, **kw)

    def test_claude_code_dollars_are_split_by_tokens_and_its_side_calls_are_not_itemised(self):
        c = self.claude()
        c.ask("go")
        c.call(100, ("Edit", {"file_path": "/w/shop/a.py"}), blocks=2)
        c.call(300)
        c.total(claude_sonnet_5_5=(5.0, 500), claude_haiku_5_5=(0.5, 9))
        host = self.report()["claude"]
        self.assertEqual((host["unit"], host["total"], host["sessions"]), ("USD", 5.5, 1))
        self.assertEqual(self.by("task"), {"implement": 4.0, "(not itemised)": 1.5})
        self.assertIn("Claude Code: $5.50 USD", self.cost().stdout)

    def test_claude_code_subagent_type_and_the_parents_item(self):
        c = self.claude()
        c.ask("build it")
        _, spawn = c.call(
            10,
            ("Bash", {"command": "python3 /p/bin/jig tag task=implement item=134-04"}),
            ("Agent", {"subagent_type": "jig:reviewer"}),
        )
        c.spawn("a1", "jig:reviewer", "Review the slice", spawn)
        c.call(20, ("Read", {"file_path": "/w/shop/a.py"}), agent="a1")
        c.total(claude_sonnet_5_5=(3.0, 30))
        self.assertEqual(
            self.by("task,agent"), {"review / jig:reviewer": 2.0, "implement / main session": 1.0}
        )
        self.assertEqual(self.by("ticket"), {"134-04 @ shop": 3.0})

    def test_claude_code_requests_skip_host_notes_and_slash_commands_load_skills(self):
        c = self.claude()
        c.ask("<command-name>/jig:spec</command-name><command-args>for 134</command-args>")
        c.ask("Base directory for this skill: /p/skills/spec", origin=None, meta=True)
        c.ask("<task-notification>done</task-notification>", origin="task_notification")
        c.ask("Another session wrote", origin="peer", meta=True)
        c.call(10)
        c.ask("thanks, now SITES-71")
        c.call(10)
        c.total(claude_sonnet_5_5=(2.0, 20))
        self.assertEqual(self.by("skill,task"), {"jig:spec / spec": 1.0, "(none) / research": 1.0})
        self.assertEqual(self.by("ticket"), {"(none)": 1.0, "SITES-71": 1.0})

    def test_claude_code_sessions_in_one_process_share_its_running_total(self):
        a = self.claude("c1")
        a.call(10)
        a.total(claude_sonnet_5_5=(1.0, 10))
        b = self.claude("c2")  # after /clear: the process total carries on
        b.call(30)
        b.total(claude_sonnet_5_5=(4.0, 40))
        for log in (a, b):
            log.same_process(7)
        self.assertEqual(self.by("session", "--host", "claude"), {"c2": 3.0, "c1": 1.0})

    def test_claude_code_prices_are_fitted_from_its_own_cost_records(self):
        # output costs $10 a million tokens and a cache read $0.10: not the 5 : 0.1 fallback
        mixes = ((1000, 0), (0, 100000), (500, 50000), (2000, 100000))
        for n, (out, read) in enumerate(mixes):
            self.claude(f"f{n}").total(claude_x=(out * 1e-5 + read * 1e-7, out, read))
        c = self.claude("c1")
        c.call(100, ("Edit", {"file_path": "/w/shop/a.py"}), model="claude-x")
        c.ask("next")
        c.call(0, read=100000, model="claude-x")
        c.total(claude_x=(0.011, 100, 100000))
        tasks = {k: round(v, 6) for k, v in self.by("task", "--host", "claude").items()}
        self.assertEqual(tasks, {"(not itemised)": 0.06, "research": 0.01, "implement": 0.001})

    def test_claude_code_subagent_work_belongs_to_the_request_that_started_it(self):
        c = self.claude()
        c.ask("look at SITES-11")
        _, spawn = c.call(10, ("Read", {"file_path": "/w/a"}), ("Agent", {"description": "x"}))
        c.spawn("a1", "general-purpose", "look around", spawn)
        c.ask("now SITES-22")
        c.call(10)
        c.call(20, agent="a1")
        c.total(claude_sonnet_5_5=(4.0, 40))
        self.assertEqual(self.by("ticket"), {"SITES-11": 3.0, "SITES-22": 1.0})

    def test_a_claude_code_request_may_follow_the_hosts_reminders(self):
        c = self.claude()
        c.ask("build it")
        c.call(10, ("Bash", {"command": "jig tag task=implement item=134-04"}))
        c.ask("<system-reminder>\nnote\n</system-reminder>\nnow look at SITES-77")
        c.call(10)
        c.total(claude_sonnet_5_5=(2.0, 20))
        self.assertEqual(
            self.by("task,ticket"),
            {"implement / 134-04 @ shop": 1.0, "research / SITES-77": 1.0},
        )

    def test_a_claude_code_compaction_summary_is_not_a_request(self):
        c = self.claude()
        c.ask("build it")
        c.call(10, ("Bash", {"command": "jig tag task=implement item=134-04"}))
        c.ask("This session is being continued. Earlier: 099-01.", isCompactSummary=True)
        c.call(10)
        c.total(claude_sonnet_5_5=(2.0, 20))
        self.assertEqual(self.by("task,ticket"), {"implement / 134-04 @ shop": 2.0})

    def test_a_built_in_slash_command_is_not_a_skill(self):
        c = self.claude()
        c.ask("<command-name>/model</command-name><command-args>opus</command-args>")
        c.call(10)
        c.call(10, ("Skill", {"skill": "jig:slice-land"}))
        c.ask("Base directory for this skill: /p/skills/slice-land", origin=None, meta=True)
        c.call(10)
        c.ask("[Request interrupted by user]")
        c.call(10)
        c.total(claude_sonnet_5_5=(4.0, 40))
        # the call that loads the skill came before it; the interruption is not a new request
        self.assertEqual(self.by("skill"), {"jig:slice-land": 2.0, "(none)": 2.0})

    def test_claude_code_running_totals_ignore_file_order_and_since(self):
        a = self.claude("c1")
        a.call(10)
        a.total(claude_sonnet_5_5=(1.0, 10))
        b = self.claude("c2")
        b.call(30)
        b.total(claude_sonnet_5_5=(4.0, 40))
        for log, mtime in ((a, 1790000000), (b, 1780000000)):  # c1 looks newer than c2
            log.same_process(7)
            os.utime(log.path, (mtime, mtime))
        self.assertEqual(self.by("session", "--since", "2026-11-01"), {"c2": 3.0, "c1": 1.0})
        a.path.write_text(a.path.read_text().replace("2026-12-01T", "2026-10-01T"))
        self.assertEqual(self.by("session", "--since", "2026-11-01"), {"c2": 3.0})

    def test_runs_that_only_share_a_start_time_keep_their_own_totals(self):
        a = self.claude("c1")
        a.call(10)
        a.total(claude_sonnet_5_5=(1.0, 10))
        b = self.claude("c2")
        b.call(20)
        b.total(claude_sonnet_5_5=(0.5, 20))  # its first total holds none of c1's
        b.call(20)
        b.total(claude_sonnet_5_5=(2.0, 40))
        for log in (a, b):
            log.same_process(7)
        self.assertEqual(self.by("session"), {"c2": 2.0, "c1": 1.0})

    def test_a_claude_code_residue_under_a_cent_is_still_counted(self):
        c = self.claude()
        c.call(1000)
        c.total(claude_sonnet_5_5=(1.004, 1000), claude_x=(0.002, 0))
        self.assertAlmostEqual(self.report()["claude"]["total"], 1.006)

    def test_claude_code_copies_count_once_and_a_session_without_cost_is_named(self):
        a = self.claude("c1")
        a.call(10, mid="same")
        a.total(claude_sonnet_5_5=(1.0, 10))
        b = self.claude("c2")  # the same process carries on and copies the earlier call
        b.call(10, mid="same")
        b.call(10)
        b.total(claude_sonnet_5_5=(2.0, 20))
        for log in (a, b):
            log.same_process(7)
        self.claude("c3").call(10)
        host = self.report()["claude"]
        self.assertEqual((host["total"], host["unpriced_sessions"]), (2.0, 1))
        self.assertIn("1 sessions with no recorded cost", self.cost().stdout)

    def test_codex_tokens_once_per_count_and_a_subagent_role(self):
        x = CodexLog(self.home, "019f-main")
        x.ask("look into it")
        x.run("jig tag task=research item=SITES-3")
        x.count(100, 100)
        x.count(100, 100)  # sent twice
        x.run("ls")
        x.count(150, 50)
        CodexLog(self.home, "019f-kid", role="explorer").count(7, 7)
        host = self.report()["codex"]
        self.assertEqual(
            (host["unit"], host["total"], host["task_source"]),
            ("tokens", 157, {"tag": 150, "agent": 7}),
        )
        self.assertEqual(self.by("agent", "--host", "codex"), {"main session": 150, "explorer": 7})

    def test_codex_scripts_child_threads_and_its_own_threads(self):
        x = CodexLog(self.home, "p1", url="git@github.com:acme/shop.git")
        x.ask("go")
        x.script('await tools.exec_command({cmd:"jig tag task=implement item=SITES-41"});')
        x.count(10, 10)
        kid = CodexLog(self.home, "k1", role="explorer", parent="p1", minute=5)
        kid.count(20, 20)
        guard = CodexLog(self.home, "g1", role="guardian", minute=6)
        guard.ask("may it run this for SITES-99? Review it.")  # its prompt, not a request
        guard.count(4, 4)
        self.assertEqual(
            self.by("agent,task,ticket", "--host", "codex"),
            {
                "explorer / research / SITES-41": 20,
                "main session / implement / SITES-41": 10,
                "guardian / review / (none)": 4,
            },
        )
        self.assertEqual(self.by("project", "--host", "codex"), {"shop": 24, "acme/shop": 10})

    def test_a_codex_tag_lasts_until_the_owners_next_request(self):
        x = CodexLog(self.home, "p1")
        x.ask("build SITES-41")
        x.run("jig tag task=implement item=SITES-41")
        x.count(10, 10)
        x.ask("<environment_context>cwd</environment_context>")  # the host's, not a request
        x.count(20, 20)
        x.ask("now SITES-52")
        x.count(40, 40)
        CodexLog(self.home, "k1", role="explorer", parent="p1", minute=5).count(80, 80)
        self.assertEqual(
            self.by("agent,task,ticket", "--host", "codex"),
            {
                "explorer / research / SITES-52": 80,
                "main session / research / SITES-52": 40,
                "main session / implement / SITES-41": 30,
            },
        )

    def test_an_older_codex_fork_skips_the_history_it_copied(self):
        def history(log):
            log.ask("build SITES-41")
            log.run("jig tag task=implement item=SITES-41 phase=two", call_id="c1")
            log.count(100, 100)
            log.run("ls", call_id="c2")
            log.count(250, 150)

        history(CodexLog(self.home, "p1"))
        fork = CodexLog(self.home, "f1", forked_from="p1", minute=5)
        history(fork)  # Codex 0.116 to 0.144 open a fork with a copy of the parent's history
        fork.count(270, 20)
        os.utime(fork.path, (1780000000, 1780000000))  # the fork's file looks older
        self.assertEqual(self.report()["codex"]["total"], 270)
        self.assertEqual(
            self.by("agent,task,ticket", "--host", "codex"),
            {"main session / implement / SITES-41": 250, "main session / research / SITES-41": 20},
        )
        self.assertEqual(self.by("tag.phase", "--host", "codex"), {"two": 270})

    def test_a_tag_a_forked_conversation_inherits_lasts_until_its_owner_asks(self):
        x = CodexLog(self.home, "p1")
        x.ask("build it")
        x.run("jig tag task=implement item=SITES-41")
        x.count(10, 10)
        fork = CodexLog(self.home, "f1", forked_from="p1", minute=5)
        fork.count(20, 20)
        fork.ask("now SITES-52")
        fork.count(40, 40)
        CodexLog(self.home, "k1", role="explorer", parent="f1", minute=6).count(80, 80)
        self.assertEqual(
            self.by("agent,ticket", "--host", "codex"),
            {
                "explorer / SITES-52": 80,
                "main session / SITES-52": 40,
                "main session / SITES-41": 30,
            },
        )

    def test_a_codex_grandchild_works_on_its_grandparents_request(self):
        x = CodexLog(self.home, "p1")
        x.ask("fix SITES-61")
        x.count(10, 10)
        CodexLog(self.home, "k1", role="worker", parent="p1", minute=5).count(20, 20)
        grandchild = CodexLog(self.home, "g1", role="explorer", parent="k1", minute=6)
        grandchild.count(40, 40)
        os.utime(grandchild.path, (1780000000, 1780000000))  # read before its parent
        self.assertEqual(self.by("ticket", "--host", "codex"), {"SITES-61": 70})

    def test_codex_forks_grandchildren_and_app_chats(self):
        x = CodexLog(self.home, "p1")
        x.ask("go")
        x.run("jig tag task=implement item=SITES-41 phase=two")
        x.count(10, 10)
        fork = CodexLog(self.home, "f1", role="worker", parent="p1", minute=5)
        fork.raw("session_meta", {"id": "p1", "cwd": "/w/shop", "source": "cli"})  # a copy
        fork.count(20, 20)
        CodexLog(self.home, "k1", role="explorer", parent="p1", minute=5).count(30, 30)
        CodexLog(self.home, "g1", role="explorer", parent="f1", minute=6).count(40, 40)
        chat = CodexLog(self.home, "c1", cwd="/Users/me/Documents/Codex/2026-07-12/a-request")
        chat.count(5, 5)
        self.assertEqual(
            self.by("agent,ticket", "--host", "codex"),
            {
                "explorer / SITES-41": 70,
                "worker / SITES-41": 20,
                "main session / SITES-41": 10,
                "main session / (none)": 5,
            },
        )
        self.assertEqual(self.by("tag.phase", "--host", "codex"), {"two": 100, "(none)": 5})
        self.assertEqual(self.by("project", "--host", "codex"), {"shop": 100, "(no repository)": 5})

    def test_each_host_is_reported_apart_in_its_own_unit(self):
        self.log().call(2, EDIT)
        c = self.claude()
        c.call(10)
        c.total(claude_sonnet_5_5=(1.0, 10))
        CodexLog(self.home, "019f-main").count(9, 9)
        self.assertEqual(
            {k: v["unit"] for k, v in self.report().items()},
            {"copilot": "credits", "claude": "USD", "codex": "tokens"},
        )
        self.assertEqual(list(self.report("--host", "codex")), ["codex"])
        out = self.cost().stdout
        for head in ("Copilot CLI: 2.0 credits", "Claude Code: $1.00 USD", "Codex: 9 tokens"):
            self.assertIn(head, out)

    def test_project_is_the_repository_a_worktree_came_from_even_once_it_is_gone(self):
        sys.path.insert(0, str(COST.parent))
        self.addCleanup(sys.path.remove, str(COST.parent))
        import cost

        repo = Path(self.home, "shop")
        (repo / ".git").mkdir(parents=True)
        (repo / ".git" / "config").write_text(
            '[remote "origin"]\n\turl = git@github.com:acme/shop.git\n'
        )
        self.assertEqual(cost.repo_name(repo / ".claude" / "worktrees" / "gone-1"), "acme/shop")
        self.assertEqual(cost.project_of("/w/shop/.claude/worktrees/gone-1"), "shop")
        self.assertEqual(cost.project_of("/w/shop/.worktrees/x/bench"), "shop")
        self.assertEqual(cost.project_of("/Users/me/.codex/worktrees/e9/cwv"), "cwv")
        self.assertEqual(cost.project_of("/private/tmp/scratch/run"), "")
        self.assertEqual(cost.project_of("/Users/me/.claude/scratch-workspaces/scratch-1"), "")


if __name__ == "__main__":
    unittest.main()
