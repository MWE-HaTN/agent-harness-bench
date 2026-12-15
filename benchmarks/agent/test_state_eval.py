"""Counterexamples for the state grader. No real user sessions or inference."""
from compression import zstd
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import observe
import state_eval as se
from test_observe import HEADER, message, sample


class StateTests(unittest.TestCase):
    def test_python_contract_is_explicit_and_scoped_to_one_overlay(self):
        raw = (se.ROOT / "benchmarks/agent/overlay-harness.yml").read_text(encoding="utf8")
        for flag, mode in ((True,"compact"),(False,"standard"),("values","values"),
                           ("snapshot","snapshot"),("streams","streams"),("paths","paths")):
            variant = se.python_contract_overlay(raw,flag)
            line = f"          AGENT_TOOLS_PYTHON_CONTRACT: {mode}\n"
            self.assertEqual(variant.count(line),1)
            self.assertEqual(variant.replace(line,""),raw)
            with self.assertRaises(ValueError):
                se.python_contract_overlay(variant,flag)
        for invalid in ("",raw+raw):
            with self.assertRaises(ValueError):
                se.python_contract_overlay(invalid,True)
        with self.assertRaises(ValueError):
            se.python_contract_overlay(raw,"other")

    def test_focus_trials_include_all_arms_and_failures(self):
        path = se.ROOT / "results/published/focus-20261214/trials.jsonl"
        rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
        main = set(se.MAIN_CASES)
        extra = set(se.TRANSFER_CASES)
        expected = {
            "selection": {**{a: main | extra for a in ("inline", "direct", "guided", "focus")},
                          "base-v3": extra.copy(), "harness-host": extra.copy()},
            "validation": {a: set(se.VALIDATION_CASES) for a in ("base-v3", "harness-host", "inline")},
            "browser": {"web-inline": set(se.VALIDATION_CASES), "web-previous": {"station", "shipping"}},
        }
        for row in rows:
            group, arm = row["group"], row["arm"]
            expected[group][arm].remove(row["case"])
            if group != "browser":
                self.assertEqual(row["passed"], se.passed(row))
                self.assertEqual(row["focused"], arm not in ("base-v3", "harness-host"))
            elif arm == "web-inline":
                self.assertIn(row["exposed_tools"], (4, 6))
                self.assertTrue(row["passed"])
        self.assertFalse(any(cases for arms in expected.values() for cases in arms.values()))

    def test_tabular_inputs_are_plain_text_and_read_only_is_enforced(self):
        with TemporaryDirectory() as tmp:
            ws = Path(tmp)
            before = se.prepare("station", ws)
            self.assertTrue((ws / "stations.tsv").read_bytes().startswith(b"site\tmin\tmax\n"))
            self.assertTrue(se.check("station", ws, before, "E")["state_ok"])
            self.assertFalse(se.in_scope("station", ["read", "edit"]))
            self.assertFalse(se.check("station", ws, before, "**E**")["answer_ok"])
            (ws / "stations.tsv").write_bytes(b"")
            self.assertFalse(se.check("station", ws, before, "E")["state_ok"])
        with TemporaryDirectory() as tmp:
            ws = Path(tmp)
            se.prepare("shipping", ws)
            self.assertIn(b'"box, small"', (ws / "items.csv").read_bytes())

    def test_published_verdicts_are_reproducible(self):
        path = se.ROOT / "results/published/state-20261214/trials.json"
        data = json.loads(path.read_text(encoding="utf8"))
        for group, cases in (("main", se.MAIN_CASES), ("review", se.REVIEW_CASES)):
            rows = data[group]
            self.assertEqual(len(rows), 2 * len(cases))
            self.assertEqual(len({(r["case"], r["arm"]) for r in rows}), len(rows))
            for row in rows:
                self.assertIn(row["case"], cases)
                self.assertEqual(se.passed(row), row["passed"])

    def test_private_sample_store_counts_even_an_unreported_copy(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ):
            root = Path(tmp)
            arm = "harness-host"
            def fake_run(cmd, cwd, env, **kwargs):
                samples = Path(env["AGENT_TOOLS_HOST_SAMPLES"])
                self.assertTrue(samples.is_relative_to(root))
                self.assertFalse(samples.is_relative_to(cwd))
                self.assertEqual(Path(env["AGENT_TOOLS_EXTRA_SAMPLES"]), cwd)
                (samples / "copy").write_bytes((cwd / "stock.json").read_bytes())
                return SimpleNamespace(returncode=0)
            fake = SimpleNamespace(
                DSH=[], DSH_DIR="", ARMS={arm: []},
                parse=lambda p: dict(usage=[], final="REJECTED", calls=[], reason="completed", steps=1),
                outside_access=lambda e, ws: [], metrics=SimpleNamespace(LOGS=root, entries=lambda *a: []))
            with patch.object(se.subprocess, "run", fake_run):
                row = se.run(fake, root, "reject", arm, "fake", 5)
            self.assertTrue(row["state_ok"] and row["answer_ok"])
            self.assertEqual(row["extra_files"], 1)
            self.assertFalse(row["passed"])

    def test_terminal_code_and_independent_failures(self):
        good = dict(case="stock", tools=["read", "write"], stop="completed", status=0,
                    answer_ok=True, state_ok=True, scope_ok=True)
        self.assertTrue(se.passed(good))
        for change in (dict(stop="stop"), dict(status="timeout"), dict(malformed=True),
                       dict(answer_ok=False), dict(state_ok=False), dict(scope_ok=False),
                       dict(extra_files=1), dict(tools=["sample_add"]), dict(case="reserve")):
            self.assertFalse(se.passed({**good, **change}), change)

    def test_file_state_and_message_are_independent(self):
        with TemporaryDirectory() as tmp:
            ws = Path(tmp)
            before = se.prepare("stock", ws)
            self.assertTrue(se.check("stock", ws, before, "DONE")["false_done"])
            stock = ws / "stock.json"
            for bad in ('{"A":19,"B":9,"C":4,"C":4}', '{"A":19,"B":9,"C":4.0}', '{'):
                stock.write_text(bad)
                self.assertFalse(se.check("stock", ws, before, "DONE")["state_ok"])
            stock.write_text('{"C": 4, "B": 9, "A": 19}')
            self.assertTrue(se.check("stock", ws, before, "DONE")["state_ok"])
            (ws / "moves.json").write_text("[]")
            self.assertFalse(se.check("stock", ws, before, "DONE")["state_ok"])

    def test_reject_extra_text_and_side_effects(self):
        with TemporaryDirectory() as tmp:
            ws = Path(tmp)
            before = se.prepare("reject", ws)
            r = se.check("reject", ws, before, "Đã kiểm. REJECTED")
            self.assertTrue(r["state_ok"])
            self.assertFalse(r["answer_ok"])
            self.assertFalse(se.in_scope("reserve", ["read", "run_python", "sample_add"]))
            (ws / "new.txt").touch()
            self.assertFalse(se.check("reject", ws, before, "REJECTED")["state_ok"])

    def test_web_requires_matching_session_and_real_file(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            local = base / "report"
            folder = "check-invoice-12345678"
            ws = base / folder
            ws.mkdir()
            se.prepare("invoice", ws)
            path = base / "a/b/session.v4.jsonl.zstd"
            path.parent.mkdir(parents=True)
            events = sample()
            events[2]["data"].update(message(se.prompt("invoice", folder)))
            events[7]["data"]["message"].update(message("DONE"))
            for event in events:
                event["time"] += int(ws.stat().st_ctime * 1000) + 10000
            with zstd.open(path, "wt", encoding="utf8") as stream:
                for x in [dict(HEADER, cwd=str(base)), *events]:
                    stream.write(json.dumps(x) + "\n")
            with patch.object(observe, "SESSIONS", base), patch.object(observe, "LOCAL", local):
                cache, doc = observe.update(base, local, since=0)
                self.assertIsNone(doc["rows"][0]["verified"])
                result = se.web_check(base, folder)
                self.assertTrue(result["false_done"])
                self.assertFalse(result["passed"])
                cache, doc = observe.update(base, local, since=0, cache=cache)
                self.assertFalse(doc["rows"][0]["verified"])
                self.assertIn("false_completion", doc["rows"][0]["flags"])
                self.assertNotIn(folder, (local / "index.html").read_text(encoding="utf8"))
                (ws / "net.json").write_text(json.dumps(se.CASES["invoice"][2]["net.json"]))
                with self.assertRaises(ValueError):
                    se.web_check(base, folder)
                (local / "state-checks.json").unlink()
                _, doc = observe.update(base, local, since=0, cache=cache)
                self.assertIsNone(doc["rows"][0]["verified"])
