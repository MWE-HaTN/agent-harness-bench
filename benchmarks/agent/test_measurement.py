"""Offline tests. No dsh, model, HTTP server or sample execution required."""
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cases
import metrics
import trial_report
import workflows

spec = importlib.util.spec_from_file_location("metered_proxy", Path(__file__).resolve().parents[2]/"harness"/"proxy.py")
proxy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proxy)


class Counters(unittest.TestCase):
    def test_dsh_total_includes_cache(self):
        for usage in [{"totalTokens": 100}, {}]:
            raw = dict(inputTokens=10, cacheReadTokens=60, cacheWriteTokens=10,
                       outputTokens=20, reasoningTokens=15, **usage)
            measured = metrics.dsh_usage(raw)
            self.assertEqual(measured["prompt"], 80)
            self.assertEqual(measured["completion"], 20)

    def test_fragmented_stream(self):
        u = proxy.Usage("T")
        for part in [b'data: {"choices":[{"delta":{"role":"assistant"}}]}\r\n',
                     b'data: {"choices":[{"delta":{"reasoning_content":"private"}}]}\n',
                     b'data: {"usage":{"prompt_tokens":200, "comp', b'letion_tokens":12,',
                     b'"prompt_tokens_details":{"cached_tokens":150},"completion_tokens_details":',
                     b'{"reasoning_tokens":5}}}\r\n\r\ndata: [DONE]\n\n']:
            u.feed(part)
        self.assertNotIn("private", str(u.row))
        self.assertIn("ttft", u.row)
        self.assertEqual([u.row[k] for k in ("prompt","completion","cached","reasoning")],[200,12,150,5])

    def test_reader_exactly_once(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(metrics, "LOGS", Path(folder)):
            trace = "job-one"
            calls = [dict(eval_id=trace,tool="web_fetch",reader_called=True,reader_input=11,
                          reader_tokens=9,reader_cached=0), dict(eval_id="job-two",reader_tokens=123)]
            (Path(folder)/"tool-calls.jsonl").write_text("".join(json.dumps(c)+"\n" for c in calls))
            primary = dict(eval_id=trace,prompt=80,completion=20,cached=35)
            ev = dict(steps=1,usage=[primary],calls=[{"tool":"mcp__agent_tools__web_fetch"}])
            log = Path(folder)/"usage.jsonl"
            extra = dict(eval_id=trace,reader=True,prompt=11,completion=9,cached=0)
            log.write_text("\n".join(map(json.dumps,[primary,extra,dict(primary,eval_id="other")])))
            for path in (log,None):
                m = metrics.measure(ev,trace,path,"exit 0")
                self.assertEqual((m["total_tokens"],m["reader_output"],m["cached_tokens"]),(120,9,35))
                self.assertIsNone(metrics.measure(ev,trace,path,"hết giờ")["total_tokens"])
            log.write_text(json.dumps(primary))
            self.assertIsNone(metrics.measure(ev,trace,log,"exit 0")["total_tokens"])

    def test_missing_and_cost_of_failures(self):
        self.assertIsNone(metrics.summed([{},dict(prompt=2)],"prompt"))
        a = dict(correct=True,arm="x",usage_source="proxy",input_tokens=12,all_output_tokens=8,total_tokens=20,wall=4)
        b = dict(a,correct=False,wall=12)
        self.assertIn("16.0 | 2/2 | 12 / 8 | 40 |", "\n".join(metrics.table([a,b])))


class Grading(unittest.TestCase):
    def test_public_contract_excludes_business_values(self):
        # Isolate the indexer from the full evaluation runner and its private data.
        with patch.dict(sys.modules, {"eval_run": object()}):
            from trial import public_contract
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name, body, ref in (
                ("data.csv", "# note\nref,code,value\nA01,M101,secret\n", "A01"),
                ("policy.json", '[{"ref":"S01","service":"M101","mail":"secret"}]', "S01"),
                ("events.txt", "L01 service=M101 state=secret\n", "L01"),
            ):
                (root/name).write_text(body, encoding="utf-8")
                contract = public_contract(root, [name])
                self.assertEqual(contract["sources"], {ref: {"id":"M101", "file":name.upper()}})
                self.assertNotIn("secret",json.dumps(contract))
                with self.assertRaises(ValueError):
                    public_contract(root, [name,name])

    def test_replay_only_completed_text_steps(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"events.jsonl"
            start, end = [dict(type="status",phase="step_"+p) for p in ("start","end")]
            events = [start, dict(type="text",text="progress"), dict(type="tool_call"), end,
                      start, dict(type="thinking",text="hidden"), dict(type="text",text="draft"), end,
                      start, dict(type="text",text="fi"), dict(type="text",text="nal"), end,
                      dict(type="final",text="final")]
            path.write_text("\n".join(map(json.dumps,events)))
            self.assertEqual(trial_report.drafts(path,1),(("draft","final"),None,None))
            events[-2] = dict(end,usage=dict(inputTokens=5,cacheReadTokens=50,outputTokens=8))
            path.write_text("\n".join(map(json.dumps,events)))
            self.assertEqual(trial_report.drafts(path,1),(("draft","final"),63,8))
            self.assertIsNone(trial_report.drafts(path,0))
            path.write_text("\n".join(map(json.dumps,events[:-1])))
            self.assertIsNone(trial_report.drafts(path,1))

    def test_workflow_sources(self):
        for name in workflows.NAMES:
            for seed in range(10):
                files, _, expected = workflows.case(name,seed)
                for code, refs in expected.items():
                    for ref in refs:
                        self.assertTrue(any(ref in content and code in content for content in files.values()))
                line = "; ".join(k+("@"+"+".join(sorted(refs)) if refs else "") for k,refs in expected.items())
                self.assertTrue(cases.score("ĐÁP ÁN: "+line, expected)[0], name)

    def test_report_and_reconciliation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fields = dict(model="demo", timeout=20, suite="pilot", fingerprint="abcdef",
                          plan=[dict(family="example",variant=0,rep=0,arms=trial_report.ARMS)])
            (root/"plan.json").write_text(json.dumps(fields))
            records = []
            calls = []
            for arm in trial_report.ARMS:
                records.append(dict(arm=arm, id="example-0",correct=True,eval_id=arm,usage_source="proxy",
                                    wall=1,input_tokens=20,all_output_tokens=5,total_tokens=25,cached_tokens=10,
                                    reasoning_tokens=1,out_tokens=4,reviews=0,review_decisions=[],status="exit 0",
                                    tool_errors=0,answer_exact=True,should_abstain=False,abstained=False,final="private"))
                calls.append(dict(eval_id=arm,status=200,prompt=20,completion=5,cached=10,reasoning=1,ttft=0.01))
            (root/"trial.jsonl").write_text("".join(json.dumps(r)+"\n" for r in records))
            usage=root/"usage.jsonl"
            usage.write_text("".join(json.dumps(r)+"\n" for r in calls))
            dest=root/"public"
            trial_report.export(root,dest,usage)
            self.assertNotIn("private",(dest/"trial.jsonl").read_text(encoding="utf-8"))
            plan,rows=trial_report.load(dest)
            self.assertEqual(trial_report.summary(plan,rows),(dest/"REPORT.md").read_text(encoding="utf-8"))
            fields.update(candidate="contract",suite="check")
            fields["plan"][0]["arms"] = ["harness-v3","contract"]
            records[1].update(arm="contract",draft_issue="source",after_issue="valid",targeted=True,
                              reviews=1,draft_pass=False,final_pass=True,raw_draft="private")
            (root/"plan.json").write_text(json.dumps(fields))
            (root/"trial.jsonl").write_text("".join(json.dumps(r)+"\n" for r in records))
            trial_report.export(root,dest,usage)
            self.assertNotIn("private",(dest/"trial.jsonl").read_text(encoding="utf-8"))
            report = trial_report.summary(*trial_report.load(dest))
            self.assertIn("source → valid",report)
            self.assertIn("| contract | 1/1 | 1 | 0 | 1 | 0 | 0 |",report)
            self.assertNotIn("adaptive",report)
            self.assertEqual(report,(dest/"REPORT.md").read_text(encoding="utf-8"))
            records[1]["total_tokens"]+=1
            with self.assertRaises(ValueError):
                trial_report.reconcile(records, usage)

    def test_all_generated_cases(self):
        for suite, names in cases.FAMILIES.items():
            for family in names:
                for v in range(5):
                    files, prompt, want = cases.build(family,v,42)
                    self.assertEqual((files,prompt,want),cases.build(family,v,42))
                    for code, refs in want.items():
                        if code in (cases.UNKNOWN,cases.EMPTY):
                            continue
                        self.assertEqual(len(refs),3)
                        for ref in refs:
                            self.assertIn(f"{ref},{code},",files[ref[0]+".csv"])
                    line = "; ".join(k+("@"+"+".join(sorted(refs)) if refs else "") for k,refs in want.items())
                    self.assertTrue(cases.score("ĐÁP ÁN: "+line,want)[0],(suite,family,v))
                    self.assertFalse(cases.score("ĐÁP ÁN: "+line+"; M000",want)[0])

    def test_wrong_reference_and_partial(self):
        want = {"M555":{"A01","B03","C01"},"M222":{"A03","B01","C04"}}
        ok, q = cases.score("ĐÁP ÁN: M555@A01+B03+C01",want)
        self.assertFalse(ok)
        self.assertEqual((q["recall"],q["precision"],q["evidence"]),(.5,1,.5))
        ok, q = cases.score("ĐÁP ÁN: M555@A03+B03+C01; M222@A03+B01+C04",want)
        self.assertFalse(ok)
        self.assertTrue(q["answer_exact"])
        self.assertEqual(q["evidence"],.5)

    def test_refusal_and_duplicates(self):
        target = {"THIEU":{"M123","B.csv"}}
        ans = "ĐÁP ÁN: THIEU@M123+B.csv"
        self.assertTrue(cases.score(ans,target)[0])
        for text in ("",ans+"; THIEU@M123+B.csv",ans+"\nmore","ĐÁP ÁN: RONG"):
            self.assertFalse(cases.score(text,target)[0])


if __name__ == "__main__":
    unittest.main()
