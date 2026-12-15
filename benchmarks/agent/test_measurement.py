"""Offline tests. No dsh, model, HTTP server or sample execution required."""
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import cases
import metrics
import trial_report
import workflows

spec = importlib.util.spec_from_file_location("metered_proxy", Path(__file__).resolve().parents[2]/"harness"/"proxy.py")
proxy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(proxy)


class ToolTransport(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).resolve().parents[2] / "harness" / "agent_tools.py"
        module = importlib.util.spec_from_file_location("tools_under_test", source)
        self.tools = importlib.util.module_from_spec(module)
        with patch.dict(os.environ, {"AGENT_TOOLS_MODE":"host"}):
            module.loader.exec_module(self.tools)

    def test_contract_changes_description_only_on_host(self):
        def catalog(mode):
            with patch.dict(os.environ, {"AGENT_TOOLS_PYTHON_CONTRACT":mode}):
                items = self.tools.handle({"method":"tools/list"})["tools"]
            return {tool["name"]: tool for tool in items}
        normal, compact = catalog("standard"), catalog("compact")
        self.assertEqual(normal,catalog("unknown"))
        description = compact["run_python"].pop("description")
        self.assertLess(len(description),len(normal["run_python"].pop("description")))
        self.assertEqual(compact,normal)
        values = catalog("values")
        values["run_python"].pop("description")
        code = values["run_python"]["inputSchema"]["properties"]["code"]
        self.assertIn("workspace",code.pop("description"))
        self.assertEqual(values,normal)
        self.assertNotIn("description",catalog("compact")["run_python"]["inputSchema"]["properties"]["code"])
        with patch.object(self.tools, "MODE","vm"):
            self.assertEqual(catalog("compact"),catalog("standard"))
            self.assertEqual(catalog("values"),catalog("standard"))

    def test_snapshot_is_data_only_and_absent_from_logs(self):
        import sys
        m=self.tools
        raw = "Hà Nội\nraise RuntimeError('never run this')"
        files = {"t.csv":raw}
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"AGENT_TOOLS_PYTHON_CONTRACT":"snapshot"}), \
                patch.object(m,"TOOLS_PY",sys.executable),patch.object(m,"HOST_SAMPLES",Path(tmp)/"samples"), \
                patch.object(m,"LOG",Path(tmp)/"calls.jsonl"),patch.object(m,"CALLS",Path(tmp)/"calls"), \
                patch.object(m,"HERE",Path(tmp)):
            def call(code,**extra):
                return m.handle(dict(method="tools/call",params=dict(name="run_python",arguments=dict(code=code,**extra))))
            result=call("print(FILES['t.csv'].splitlines()[0])"+" "*6050,_turn_text=files)
            self.assertFalse(result["isError"],result)
            self.assertIn("Hà Nội",result["content"][0]["text"])
            self.assertEqual(m.LAST["text_inputs"],1)
            for p in Path(tmp).rglob("*.json*"):
                self.assertNotIn("_turn_text",p.read_text(encoding="utf8"))
                self.assertNotIn("never run this",p.read_text(encoding="utf8"))
            self.assertTrue(call("print(FILES)")["isError"])
            for invalid in ({"../t.csv":"x"},{"test.py":"x"},{"a.csv":1},{"b.txt":"x"*65537}):
                self.assertTrue(call("print(1)",_turn_text=invalid)["isError"])
            with patch.dict(os.environ,{"AGENT_TOOLS_PYTHON_CONTRACT":"compact"}):
                self.assertTrue(call("print(1)",_turn_text=files)["isError"])

    def test_streams_read_existing_text_only_and_never_open_real_files(self):
        import sys
        m=self.tools
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"AGENT_TOOLS_PYTHON_CONTRACT":"streams"}), \
                patch.object(m,"TOOLS_PY",sys.executable),patch.object(m,"HOST_SAMPLES",Path(tmp)), \
                patch.object(m,"_log_call"):
            def call(code):
                args=dict(code=code,_turn_text={"a.csv":"col\nHà Nội"})
                return m.handle(dict(method="tools/call",params=dict(name="run_python",arguments=args)))
            result = call("import csv\nwith open('a.csv',encoding='utf-8',newline='') as f:\n print(list(csv.DictReader(f))[0]['col'],f.writable())")
            self.assertFalse(result["isError"],result)
            self.assertIn("Hà Nội False",result["content"][0]["text"])
            for bad in ["open('other.csv')","open('../a.csv')","open('a.csv','w')","open('a.csv','rb')",
                        "FILES['b.csv']='changed'\nopen('b.csv')"]:
                self.assertTrue(call(bad)["isError"],bad)
            self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_line_records_through_host_paths(self):
        import sys, hashlib
        m=self.tools
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"AGENT_TOOLS_PYTHON_CONTRACT":"paths"}), \
                patch.object(m,"TOOLS_PY",sys.executable),patch.object(m,"HOST_SAMPLES",Path(tmp)), \
                patch.object(m,"_log_call"):
            def run(key):
                blob='{"n":4}\n{"n":3}\n'
                digest=hashlib.sha256((Path(tmp)/key).as_posix().encode()).hexdigest()
                args=dict(code=f"import json\nprint(sum(json.loads(r)['n'] for r in open({key!r})))",
                          _turn_text={"text":{key:blob},"aliases":{digest:key}})
                return m.handle(dict(method="tools/call",params=dict(name="run_python",arguments=args)))
            for key in ("batch-01.jsonl","notes.NDJSON","data.ts","data.js","data.ps1","data.cpp"):
                result=run(key)
                self.assertFalse(result["isError"],result)
                self.assertEqual(result["content"][0]["text"].strip(),"7")
            for key in ("../other.jsonl","sub/path.ndjson","notes.ndjson.exe","notes.jsonl:stream",
                        "../data.ts","a.js:meta","source.js.exe"):
                self.assertTrue(run(key)["isError"],key)
            self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_single_text_is_data_only_and_explicit(self):
        import hashlib,sys
        m=self.tools
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"AGENT_TOOLS_PYTHON_CONTRACT":"paths"}), \
                patch.object(m,"TOOLS_PY",sys.executable),patch.object(m,"HOST_SAMPLES",Path(tmp)), \
                patch.object(m,"_log_call"):
            def call(payload):
                args=dict(code="print(SOURCE_TEXT == FILES['x.py'],len(SOURCE_TEXT))",_turn_text=payload)
                return m.handle(dict(method="tools/call",params=dict(name="run_python",arguments=args)))
            data="raise ValueError('must stay data')\n# Độ trễ"
            payload=dict(text={"x.py":data},aliases={hashlib.sha256(b"x").hexdigest():"x.py"})
            result=call(dict(payload,single=True))
            self.assertFalse(result["isError"],result)
            self.assertIn("True "+str(len(data)),result["content"][0]["text"])
            self.assertTrue(call(payload)["isError"])
            for invalid in (False,1,None,"true"):
                self.assertTrue(call(dict(payload,single=invalid))["isError"])
            self.assertTrue(call(dict(text={"a.txt":"a","b.txt":"b"},single=True,
                                      aliases={"a"*64:"a.txt","b"*64:"b.txt"}))["isError"])
            self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_paths_only_match_previously_read_inputs(self):
        import sys, hashlib
        m=self.tools
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"AGENT_TOOLS_PYTHON_CONTRACT":"paths"}), \
                patch.object(m,"TOOLS_PY",sys.executable),patch.object(m,"HOST_SAMPLES",Path(tmp)), \
                patch.object(m,"_log_call"):
            p=Path(tmp)/"a.csv"
            p.write_text("later",encoding="utf8")
            digest=hashlib.sha256(p.as_posix().encode()).hexdigest()
            def call(path,mode="r",key=digest):
                args=dict(code=f"print(open({str(path)!r},{mode!r}).read())",
                          _turn_text={"text":{"a.csv":"earlier"},"aliases":{key:"a.csv"}})
                return m.handle(dict(method="tools/call",params=dict(name="run_python",arguments=args)))
            for name in (p,p.as_posix(),"a.csv"):
                result=call(name)
                self.assertFalse(result["isError"],result)
                self.assertIn("earlier",result["content"][0]["text"])
            for bad in (p.parent/"other"/p.name,p.parent/"other"/".."/p.name,"../a.csv"):
                self.assertTrue(call(bad)["isError"])
            self.assertTrue(call(p,"w")["isError"])
            self.assertTrue(call(p,key="invalid")["isError"])
            code="""for enc in (None,'utf-8','UTF-8-SIG','utf_8_sig'):
 for name in FILES:
  with open(name,encoding=enc) as f: print(ascii(f.read()))
for enc in ['utf16','latin1','',True]:
 try: open('0.csv',encoding=enc)
 except PermissionError: print('denied')
"""
            contents=("text","\ufefftext","\ufeff\ufefftext","a\ufeffb")
            files={f"{i}.csv":v for i,v in enumerate(contents)}
            aliases={hashlib.sha256(name.encode()).hexdigest():name for name in files}
            args=dict(code=code,_turn_text={"text":files,"aliases":aliases})
            result=m.handle(dict(method="tools/call",params=dict(name="run_python",arguments=args)))
            self.assertFalse(result["isError"],result)
            expected=[ascii(v.encode("utf8").decode(enc)) for enc in ("utf8","utf-8","UTF-8-SIG","utf_8_sig")
                      for v in contents]
            self.assertIn("\n".join(expected+["denied"]*4),result["content"][0]["text"])
            self.assertEqual(p.read_text(encoding="utf8"),"later")

    def test_permission_and_exit_code_reach_mcp_and_log_without_poisoning_next_call(self):
        m = self.tools
        call = {"method":"tools/call","params":{"name":"run_python","arguments":{"code":"print(1)"}}}
        with tempfile.TemporaryDirectory() as temp, patch.object(m,"HOST_SAMPLES",Path(temp)), \
                patch.object(m,"_log_call") as log, patch.object(m,"_policy",return_value=("allow",[])), \
                patch.object(m,"_host_run") as run:
            for value, error in [((0,"1","warning"),False), ((1,"","exception"),True),
                                 ((0,"","PermissionError: [rào chắn] denied"),True),
                                 (m.subprocess.TimeoutExpired("test",1),True),
                                 (m.ToolsMissing("missing"),True), ((0,"1",""),False)]:
                run.side_effect = [value]
                self.assertIs(m.handle(call)["isError"],error)
                self.assertIs(log.call_args.args[-1],error)
            with patch.object(m,"_policy",return_value=("deny",["policy"])):
                self.assertTrue(m.handle(call)["isError"])
                self.assertTrue(log.call_args.args[-1])
            self.assertEqual(run.call_count,6)


class FormatReview(unittest.TestCase):
    def setUp(self):
        self.trace = "ab"*16
        self.spec = dict(prefix="ĐÁP ÁN", empty="RONG", missing="THIEU", count=3,
                         issue="label", error="Sai nhãn")
        self.draft = "Giải thích riêng.\nĐÁP ÁN: BAD@M142+A.csv"
        self.fixed = "ĐÁP ÁN: THIEU@M142+A.csv"
        marker = "⟦FORMAT/"+self.trace+"⟧"+json.dumps(self.spec)
        self.req = dict(model="demo", stream=True, tools=[dict(name="private_tool")],
                        messages=[dict(role="user", content="private context"),
                                  dict(role="assistant",content=self.draft),
                                  dict(role="user",content=[dict(type="text",text=marker)])])

    def test_uses_current_trace_and_last_line_only(self):
        raw = json.dumps(self.req).encode()
        self.assertIsNone(proxy.format_request(raw,"cd"*16))
        payload, draft, spec, stream = proxy.format_request(raw,self.trace)
        self.assertEqual((draft,spec,stream),(self.draft,self.spec,True))
        self.assertEqual(payload["messages"][1]["content"],self.draft.splitlines()[-1])
        self.assertNotIn("private",json.dumps(payload))
        self.assertNotIn("Giải thích",json.dumps(payload,ensure_ascii=False))
        self.assertFalse(payload["chat_template_kwargs"]["enable_thinking"])
        self.assertEqual(payload["max_tokens"],512)
        self.req["messages"].append(dict(role="assistant",content="new"))
        self.assertIsNone(proxy.format_request(json.dumps(self.req).encode(),self.trace))

    def test_failure_keeps_draft_and_evidence(self):
        def merge(text,reason="stop"):
            return proxy.merge_format(self.draft,self.spec,dict(
                message=dict(content=text), finish_reason=reason))
        self.assertEqual(merge(self.fixed),("Giải thích riêng.\n"+self.fixed,"returned"))
        for invalid in ["",self.fixed+"\nmore",self.fixed.replace("142","143"),
                        self.fixed.replace("A.csv","B.csv"),self.fixed.replace("THIEU","BAD")]:
            self.assertEqual(merge(invalid)[0],self.draft)
        self.assertEqual(merge(self.fixed,"length")[0],self.draft)

    def test_timeout_returns_draft_without_inventing_usage(self):
        client = Mock(headers={},usage=proxy.Usage(self.trace),wfile=io.BytesIO(),
                      upstream=("localhost",0),path="/v1/chat/completions")
        with patch.object(proxy.http.client,"HTTPConnection") as conn:
            conn.return_value.connect.side_effect = TimeoutError
            proxy.Proxy._format(client,dict(model="test"),self.draft,self.spec,True)
            conn.assert_called_once_with("localhost",0,timeout=12)
        self.assertEqual(client.usage.row["format_result"],"failed")
        self.assertNotIn("completion",client.usage.row)
        frames = [json.loads(line[6:]) for line in client.wfile.getvalue().splitlines()
                  if line.startswith(b"data: {")]
        self.assertEqual(frames[0]["choices"][0]["delta"]["content"],self.draft)
        self.assertEqual(frames[-1]["usage"],{})

    def test_short_stream_preserves_usage(self):
        usage = dict(prompt_tokens=99,completion_tokens=16,
                     completion_tokens_details=dict(reasoning_tokens=0))
        result = proxy.format_response("demo",self.fixed,usage,True)
        meter = proxy.Usage(self.trace)
        for start in range(0,len(result),7):
            meter.feed(result[start:start+7])
        self.assertEqual((meter.row["prompt"],meter.row["completion"],meter.row["reasoning"]),(99,16,0))

    def test_approval_requests_are_not_denials_or_proof_of_execution(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(metrics,"LOGS",Path(tmp)):
            def counts():
                return metrics.measure(dict(steps=0,usage=[],calls=[]),self.trace,None,"exit 0")
            self.assertIsNone(counts()["approval_requests"])
            log = Path(tmp)/"guard.jsonl"
            rows = [dict(eval_id=t,decision=d) for t,d in
                    [(self.trace,"ask"),("other","ask"),(self.trace,"deny"),(self.trace,"ask")]]
            log.write_text("".join(json.dumps(r)+"\n" for r in rows))
            row = counts()
            self.assertEqual((row["approval_requests"],row["blocked"]),(2,1))

    def test_repair_accounting_includes_rejected_output(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(metrics,"LOGS", Path(tmp)):
            log = Path(tmp)/"usage.jsonl"
            main = dict(eval_id=self.trace,status=200,prompt=200,completion=80,cached=60,reasoning=20)
            repair = dict(main,prompt=100,completion=16,cached=0,reasoning=0,
                          format_review=True,format_result="invalid",format_sec=0.5)
            def measured():
                log.write_text(json.dumps(main)+"\n"+json.dumps(repair))
                return metrics.measure(dict(steps=2,usage=[],calls=[]),self.trace,log,"exit 0")
            row = dict(measured(),id="case",out_tokens=96)
            self.assertEqual((row["format_calls"],row["format_output"],row["total_tokens"]),(1,16,396))
            self.assertEqual(trial_report.reconcile([row],log),2)
            row["format_output"] = 0
            with self.assertRaises(ValueError):
                trial_report.reconcile([row],log)
            repair.update(status=0,format_result="failed",prompt=None,completion=None)
            self.assertIsNone(measured()["total_tokens"])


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
