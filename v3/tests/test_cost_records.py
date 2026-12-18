"""Spec 141-01: `cost.py --records`, against gauge's synthetic pegboard fixtures."""
import json
import re
import shutil
import sys
import tempfile
import unittest
from collections import defaultdict
from pathlib import Path

from support import V3, run

COST = V3 / "tools" / "cost.py"
FIX = V3 / "tests" / "fixtures" / "pegboard"
SCHEMA = json.loads((FIX / "spend-record-v1.schema.json").read_text())
TYPES = {"string": str, "number": (int, float), "object": dict, "null": type(None)}


def problems(rec: dict) -> list[str]:
    """The schema's rules, checked by hand: required, const, enum, type, pattern, minimum, allOf."""
    out = [f"missing {k}" for k in SCHEMA["required"] if k not in rec]
    for k, rule in SCHEMA["properties"].items():
        if k not in rec:
            continue
        v = rec[k]
        if "const" in rule and v != rule["const"]:
            out.append(f"{k}: {v!r} is not {rule['const']!r}")
        if "enum" in rule and v not in rule["enum"]:
            out.append(f"{k}: {v!r} not in {rule['enum']}")
        types = rule.get("type")
        if types and not isinstance(v, tuple(TYPES[t] for t in ([types] if isinstance(types, str) else types))):
            out.append(f"{k}: {v!r} is not {types}")
        if "pattern" in rule and isinstance(v, str) and not re.search(rule["pattern"], v):
            out.append(f"{k}: {v!r} does not match {rule['pattern']}")
        if "minimum" in rule and isinstance(v, (int, float)) and v < rule["minimum"]:
            out.append(f"{k}: {v} < {rule['minimum']}")
    if rec.get("activity") is None and rec.get("activity_source") != "none":
        out.append("activity is null but activity_source is not none")
    if rec.get("spec") is None and rec.get("slice") is None and rec.get("item_source") != "none":
        out.append("spec and slice are null but item_source is not none")
    return out


class Records(unittest.TestCase):
    def cost(self, *args, home=FIX):
        env = {"COPILOT_HOME": str(home / "copilot"), "CLAUDE_CONFIG_DIR": str(home / "claude"),
               "CODEX_HOME": str(home / "codex"), "HOME": str(home)}
        return run(["python3", str(COST), *args], str(V3), env)

    def records(self, *args, kind="spend"):
        """The lines of one `--records` run; only spend records unless kind is None."""
        r = self.cost("--records", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        lines = [json.loads(line) for line in r.stdout.splitlines()]
        return [x for x in lines if kind is None or x["kind"] == kind]

    def test_every_record_is_valid(self):  # AC 2, 3
        recs = self.records()
        self.assertTrue(recs)
        for rec in recs:
            self.assertEqual(problems(rec), [], rec)
        try:
            import jsonschema
        except ImportError:
            return
        for rec in recs:
            jsonschema.validate(rec, SCHEMA)

    def test_totals_match_the_report(self):  # AC 1, 5
        recs = self.records()
        sums = defaultdict(float)
        for rec in recs:
            sums[(rec["host"], rec["unit"])] += rec["amount"]
        self.assertEqual({k: round(v, 6) for k, v in sums.items()},
                         {("claude", "usd"): 1.5, ("copilot", "credits"): 5.0, ("codex", "tokens"): 9000.0})
        report = json.loads(self.cost("--json").stdout)
        self.assertEqual({h["host"]: h["total"] for h in report["hosts"]},
                         {"claude": 1.5, "copilot": 5.0, "codex": 9000.0})
        self.assertNotIn("c-live-0003", {r["session"] for r in recs})  # no cost recorded: no record

    def test_attribution(self):  # AC 2, 3, 4
        recs = self.records()
        by = defaultdict(list)
        for rec in recs:
            by[rec["session"]].append(rec)
        self.assertEqual(set(by), {"c-run-0001", "c-att-0002", "p-rev-0004", "x-0005"})
        run_ = by["c-run-0001"]
        self.assertTrue(all(r["slice"] == "007-02" and r["spec"] == "007" and r["item_source"] == "tag" for r in run_))
        self.assertTrue(all(r["branch"] == "hopper/007-02" and r["cwd"] == "/w/shop" for r in run_))
        self.assertEqual({r["tags"].get("item") for r in run_}, {"007-02"})
        self.assertIn("implement", {r["activity"] for r in run_})
        rev = [r for r in by["c-att-0002"] if r["agent"] == "jig:reviewer"]
        self.assertEqual([(r["activity"], r["activity_source"]) for r in rev], [("review", "subagent")])
        self.assertEqual({r["agent"] for r in by["c-att-0002"]} - {"jig:reviewer"}, {None})  # the main agent
        cop = by["p-rev-0004"]
        self.assertEqual({(r["project"], r["unit"], r["activity"]) for r in cop}, {("acme/shop", "credits", "review")})
        (cx,) = by["x-0005"]
        self.assertEqual((cx["project"], cx["unit"], cx["spec"], cx["slice"], cx["item_source"]),
                         ("acme/shop", "tokens", None, None, "none"))
        for rec in recs:
            self.assertNotIn("(none)", json.dumps(rec))
            self.assertIn("task", rec)
            self.assertIn("ticket", rec)

    def test_selection_flags(self):  # AC 1
        self.assertEqual({r["host"] for r in self.records("--host", "copilot")}, {"copilot"})
        self.assertEqual({r["session"] for r in self.records("--ticket", "007-02")}, {"c-run-0001"})
        self.assertEqual(self.records("--since", "2026-12-03"), [r for r in self.records() if r["host"] == "codex"])

    def test_nothing_selected_and_no_logs(self):  # AC 6
        r = self.cost("--records", "--project", "nope")
        self.assertEqual((r.returncode, r.stdout), (0, ""))
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self.cost("--records", home=Path(d)).returncode, 1)

    def test_other_outputs_unchanged(self):  # AC 6
        with tempfile.TemporaryDirectory() as d:
            shutil.copytree(FIX, Path(d, "f"))
            text = self.cost("--by", "session,agent", home=Path(d, "f")).stdout
        self.assertIn("c-run-00 / main session", text)
        self.assertNotIn('"v": 1', text)

    def test_readme_documents_the_fields(self):  # AC 7
        readme = (V3 / "README.md").read_text()
        section = readme[readme.index("### Per-record JSON"):]
        for field in (*SCHEMA["required"], "tags", "cwd", "branch", "ticket", "ticket_source", "task", "priced"):
            self.assertIn(f"`{field}`", section, field)


def load_cost():
    import importlib.util
    spec = importlib.util.spec_from_file_location("cost_under_test", COST)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod  # its dataclasses look their module up
    spec.loader.exec_module(mod)
    return mod


class RecordMapping(unittest.TestCase):  # AC 3, 4: cases the fixtures do not hold
    def setUp(self):
        self.c = load_cost()
        self.row = {"host": "copilot", "project": "acme/shop", "sid": "s1", "cwd": "/w", "branch": "main",
                    "task": "implement", "source": "guess", "ticket": "007-01", "evidence": "request",
                    "agent": "main session", "skill": self.c.NONE, "model": "m", "tags": {}, "cost": 1.0,
                    "when": "2026-12-01T10:00:00Z"}

    def rec(self, **kw):
        out = self.c.record({**self.row, **kw})
        self.assertEqual(problems(out), [], out)
        return out

    def test_a_ticket_that_is_not_a_spec_has_no_item_source(self):
        r = self.rec(ticket="SITES-1234", evidence="request")
        self.assertEqual((r["spec"], r["slice"], r["item_source"], r["ticket"], r["ticket_source"]),
                         (None, None, "none", "SITES-1234", "request"))
        r = self.rec(ticket="007", evidence="commit")
        self.assertEqual((r["spec"], r["slice"], r["item_source"]), ("007", None, "trailer"))

    def test_no_task_has_no_activity_source(self):
        r = self.rec(task=None, source="guess")
        self.assertEqual((r["activity"], r["activity_source"]), (None, "none"))

    def test_words_map_to_the_schema(self):
        for task, source, want in (("debug", "guess", ("fix", "guess")), ("coordinate", "agent", ("dispatch", "subagent")),
                                   ("ship", "tag", ("other", "tag")), ("compaction", "host", ("other", "none")),
                                   ("whatever", "skill", ("other", "skill"))):
            with self.subTest(task=task):
                r = self.rec(task=task, source=source)
                self.assertEqual((r["activity"], r["activity_source"], r["task"]), (*want, task))

    def test_a_remainder_is_unattributed(self):
        n = self.c.NOT_ITEMISED
        r = self.rec(task=n, source=n, ticket=n, evidence=n, agent=n, skill=n, model=n, remainder=True)
        self.assertEqual({k: r[k] for k in ("activity", "activity_source", "spec", "item_source", "agent", "priced")},
                         {"activity": None, "activity_source": "none", "spec": None, "item_source": "none",
                          "agent": None, "priced": "remainder"})

    def test_a_folder_is_not_a_project(self):
        for name in ("shop", "(no repository)", "a/b/c"):
            self.assertIsNone(self.rec(project=name)["project"])
        self.assertEqual(self.rec(tags={"run": "a1b2"})["run_id"], "a1b2")


class Unpriced(unittest.TestCase):  # 141-02
    cost, records = Records.cost, Records.records

    def test_one_line_per_unpriced_session(self):  # AC 1, 2, 5
        recs = self.records(kind=None)
        unpriced = [r for r in recs if r["kind"] == "unpriced"]
        self.assertEqual(unpriced, [{"v": 1, "kind": "unpriced", "host": "claude", "session": "c-live-0003",
                                     "at": unpriced[0]["at"], "cwd": "/w/shop", "branch": unpriced[0]["branch"],
                                     "project": None}])
        self.assertRegex(unpriced[0]["at"], r"^2026-12-\d\dT")
        spend = [r for r in recs if r["kind"] == "spend"]
        self.assertEqual(len(spend) + 1, len(recs))
        self.assertEqual(round(sum(r["amount"] for r in spend if r["host"] == "claude"), 6), 1.5)

    def test_spend_records_say_spend_and_still_validate(self):  # AC 3
        for rec in (r for r in self.records(kind=None) if r["kind"] == "spend"):
            self.assertEqual(problems(rec), [], rec)

    def test_selection(self):  # AC 4
        def live(*args):
            return {r["session"] for r in self.records(*args, kind="unpriced")}
        self.assertEqual(live("--host", "claude"), {"c-live-0003"})
        self.assertEqual(live("--project", "shop"), {"c-live-0003"})  # the raw project, as for spend records
        for args in (("--host", "copilot"), ("--ticket", "007-02"), ("--project", "acme/shop"), ("--since", "2026-12-30")):
            with self.subTest(args=args):
                self.assertEqual(live(*args), set())

    def test_documented(self):  # AC 6
        section = (V3 / "README.md").read_text().split("### Per-record JSON")[1]
        self.assertIn('"kind": "unpriced"', section)
        self.assertIn("`kind`", section)
