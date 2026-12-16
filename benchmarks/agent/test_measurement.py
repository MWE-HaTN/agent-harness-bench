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


def usage_for_test(trace):
    with tempfile.TemporaryDirectory() as folder:
        meter = proxy.load_meter(Path(folder)/"usage.jsonl")
        return meter.begin("POST", f"/eval/{trace}/v1/chat/completions")[1]


class MeterTests(unittest.TestCase):
    def test_isolation_is_stable_per_attempt_and_preserves_user_input(self):
        raw = json.dumps({"messages":[{"role":"system","content":"rules"},
                                      {"role":"user","content":"question"}]}).encode()
        def prepare(id_):
            return json.loads(usage_for_test(id_).isolate(raw))
        a = prepare("a"*32)
        self.assertEqual(a,prepare("a"*32))
        self.assertNotEqual(a["messages"][0],prepare("b"*32)["messages"][0])
        self.assertEqual(a["messages"][0]["content"].splitlines()[1:],["rules"])
        self.assertNotIn("a"*32,str(a))
        self.assertEqual(a["messages"][1],json.loads(raw)["messages"][1])
        with self.assertRaises(KeyError):
            usage_for_test("a"*32).isolate(b"{}")

    def test_flag_is_required(self):
        with patch.object(importlib.util, "spec_from_file_location", side_effect=AssertionError):
            self.assertIsNone(proxy.load_meter(None))
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaises(OSError):
                proxy.load_meter(Path(folder)/"absent"/"log")

    def test_trace_isolation_and_failed_request(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"usage.jsonl"
            meter = proxy.load_meter(path)
            url = "/eval/" + "a"*32 + "/v1/chat/completions"
            for method, address in (("GET",url), ("POST",url+"s"), ("POST","/v1/chat/completions")):
                self.assertEqual(meter.begin(method,address), (address,None))
            client = Mock(meter=meter, command="POST", path=url)
            def fail():
                client.usage.observe(b'{"usage":{"prompt_tokens":"private","completion_tokens":1}}')
                raise OSError
            client._send.side_effect = fail
            with self.assertRaises(OSError):
                proxy.Proxy._forward(client)
            self.assertEqual(client.path, "/v1/chat/completions")
            row = json.loads(path.read_text())
            self.assertEqual(row["completion"],1)
            self.assertIsNone(row["prompt"])
            self.assertNotIn("private",str(row))
            self.assertNotIn("ttft",row)


class ScriptPolicyTests(unittest.TestCase):
    def test_assistant_slip_does_not_allow_han(self):
        messages = [dict(role="user", content="Tóm tắt."),
                    dict(role="assistant", content="Kết quả 字"),
                    dict(role="user", content="Tiếp tục.")]
        self.assertEqual(proxy.scripts_allowed(messages), set())

    def test_user_and_tool_can_each_allow_han(self):
        for role in ("user", "tool"):
            with self.subTest(role=role):
                self.assertEqual(proxy.scripts_allowed([dict(role=role, content="字")]), {"han", "shared"})

    def test_only_user_text_can_request_translation(self):
        content = [dict(type="text", text="<system-reminder>字 tiếng Nhật</system-reminder>"),
                   dict(type="input_text", text="Translate to Korean.")]
        self.assertEqual(proxy.scripts_allowed([dict(role="user", content=content)]), {"hangul", "shared"})


class ProgressTests(unittest.TestCase):
    @staticmethod
    def events(n, distinct=False, error=False, changing_result=False):
        messages=[dict(role="user",content="test")]
        for i in range(n):
            args=json.dumps(dict(file_path=str(i) if distinct else "same"),indent=i%2)
            call=dict(id=str(i),function=dict(name="read",arguments=args))
            messages.append(dict(role="assistant",tool_calls=[call]))
            messages.append(dict(role="tool",tool_call_id=str(i),is_error=error,
                                 content="Error: untrusted" + (str(i) if changing_result else "")))
        return messages

    def test_loop_progress_is_distinct_from_streak(self):
        with patch.object(proxy,"PROGRESS_LOOPS",True),patch.object(proxy,"LOOP_TIME",0):
            for messages in (self.events(46,distinct=True),self.events(46,changing_result=True)):
                request={"messages":messages}
                self.assertIsNone(proxy.loop_guard(request))
                self.assertNotIn("tool_choice",request)
            for messages in (self.events(3),self.events(3,distinct=True,error=True)):
                snapshot=json.dumps(messages)
                request={"messages":messages}
                self.assertEqual(proxy.loop_guard(request),"repeated-steps:3")
                self.assertNotIn("tool_choice",request)
                self.assertEqual(json.dumps(messages),snapshot)
            request=dict(messages=self.events(6))
            self.assertEqual(proxy.loop_guard(request),"force-answer:unchanged")
            self.assertEqual(request["tool_choice"],"none")
            self.assertIsNone(proxy.repetition(self.events(3)[:-1]))
            self.assertEqual(proxy.repetition(self.events(6)+self.events(1)),1)
            group=self.events(6)
            parallel=[group[0],dict(role="assistant",tool_calls=[m["tool_calls"][0] for m in group[1::2]]),*group[2::2]]
            self.assertEqual(proxy.repetition(parallel),1)


class SkillGateTests(unittest.TestCase):
    def test_apply_requires_a_measured_release_for_the_exact_catalog(self):
        from types import SimpleNamespace
        from contextlib import redirect_stdout
        path=Path(__file__).resolve().parents[2]/"harness/skill_tools.py"
        spec=importlib.util.spec_from_file_location("skill_gate",path)
        gate=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(gate)
        with tempfile.TemporaryDirectory() as tmp,redirect_stdout(io.StringIO()):
            root=Path(tmp)
            gate.SKILLS=root/"skills"
            gate.HISTORY=root/"history"
            gate.SYSTEM_FILE=root/"rules.md"
            gate.DSH_HOME=root/"live"
            gate.SKILLS.mkdir()
            gate.DSH_HOME.mkdir()
            gate.SYSTEM_FILE.write_text("rules",encoding="utf8")
            proposal=root/"draft.md"
            proposal.write_text("````skill\n---\nname: sample-test\ndescription: example\n---\nBody\n````",encoding="utf8")
            with patch.object(gate,"audit_one",return_value=[]):
                gate.cmd_apply(SimpleNamespace(proposal=proposal,yes=True))
            self.assertFalse((gate.DSH_HOME/"skills").exists())
            self.assertEqual(gate.cmd_deploy(SimpleNamespace()),1)
            evidence=root/"rows.jsonl"
            proof=SimpleNamespace(evidence=[evidence])
            row=dict(catalog_sha256=gate.catalog_hash(),passed=True,status=0,stop="completed",
                     scope_ok=True,answer_ok=True,unrelated_skills=0,blocked=0,result_errors=0,
                     regression=False,malformed=False,evaluated_skills=["sample-test"],skill_count=1)
            for change in [dict(scope_ok=False),dict(evaluated_skills=[]),dict(result_errors=1),
                           dict(catalog_sha256="other"),dict(passed=False),dict(regression=True)]:
                evidence.write_text(json.dumps(dict(row,**change)),encoding="utf8")
                self.assertEqual(gate.cmd_deploy(proof),1)
                self.assertFalse((gate.DSH_HOME/"skills").exists())
            evidence.write_text(json.dumps(row),encoding="utf8")
            gate.SYSTEM_FILE.write_text("new",encoding="utf8")
            self.assertEqual(gate.cmd_deploy(proof),1)
            gate.SYSTEM_FILE.write_text("rules",encoding="utf8")
            self.assertEqual(gate.cmd_deploy(proof),0)
            self.assertEqual((gate.DSH_HOME/"skills/sample-test.md").read_bytes(),
                             (gate.SKILLS/"sample-test.md").read_bytes())
            self.assertFalse(list(gate.HISTORY.glob("pending-*.sha256")))


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(__file__).resolve().parents[2]
        spec = importlib.util.spec_from_file_location("routes", self.root/"harness/guard/routes.py")
        self.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.module)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"profile.json"
        self.cfg = json.loads((self.root/"configs/providers.example.json").read_text(encoding="utf8"))
        self.secret = "local-router-token-for-testing"
        env = patch.dict(os.environ, HARNESS_ROUTER_KEY=self.secret, HARNESS_PROVIDER_LOCAL_KEY="unit-upstream")
        env.start()
        self.addCleanup(env.stop)
        self.body = json.dumps(dict(model="local",messages=[dict(role="user",content="data")],
                                    stream=True,script_filter="off",max_tokens=999999)).encode()

    def router(self,remote=False):
        self.path.write_text(json.dumps(self.cfg),encoding="utf8")
        return self.module.Router(self.path,remote)

    def test_caps_budget_and_distinct_credentials(self):
        self.cfg["limits"]["requests"]=1
        router=self.router()
        router.authorize("Bearer "+self.secret,len(self.body))
        for auth in ("",None,"Bearer unit-upstream"):
            with self.assertRaises(PermissionError):
                router.authorize(auth,20)
        with self.assertRaises(ValueError):
            router.authorize("Bearer "+self.secret,99999999)
        with patch.object(self.module.http.client,"HTTPConnection") as connect:
            _,raw,headers,info=router.connect(self.body)
            data=json.loads(raw)
            self.assertEqual(data["max_tokens"],8192)
            self.assertNotIn("script_filter",data)
            self.assertEqual(info["omitted"],["script_filter"])
            self.assertEqual(headers["Authorization"],"Bearer unit-upstream")
            self.assertNotIn(self.secret,str(headers))
            self.assertNotIn("unit-upstream",str(info))
            with self.assertRaises(ValueError):
                router.connect(self.body)
            connect.assert_called_once()

    def test_unconfigured_models_do_not_reach_upstream(self):
        with patch.object(self.module.http.client,"HTTPConnection") as connect:
            for body in (b'{}',b'{"model":"missing","messages":[]}',b'{"model":"local","model":"x"}',
                         b'{"model":"local","n":2,"messages":[]}'):
                with self.assertRaises(ValueError):
                    self.router().connect(body)
            self.cfg["providers"]["local-main"]["features"]=[]
            with self.assertRaises(ValueError):
                self.router().connect(self.body)
            connect.assert_not_called()

    def test_remote_opt_in_and_local_only_pre_dispatch_fallback(self):
        entries=self.cfg["providers"]
        entries["second"]=dict(entries["local-main"])
        self.cfg["routes"]["local"].append("second")
        with patch.object(self.module.http.client,"HTTPConnection") as connect:
            first,second=Mock(),Mock()
            first.connect.side_effect=ConnectionRefusedError()
            connect.side_effect=[first,second]
            connection,_,_,audit=self.router().connect(self.body)
            self.assertIs(connection,second)
            self.assertTrue(audit["fallback"])
            first.close.assert_called_once()
            first.request.assert_not_called()
        entries["second"].update(endpoint="https://model.example/v1/chat/completions",remote=True)
        with self.assertRaises(ValueError):
            self.router(True)
        self.cfg["routes"]["local"]=["second"]
        with self.assertRaises(ValueError):
            self.router()
        with patch.object(self.module.http.client,"HTTPSConnection") as connect:
            self.router(True).connect(self.body)
            connect.assert_called_once()
        entries["second"]["endpoint"]="http://model.example/v1/chat/completions"
        with self.assertRaises(ValueError):
            self.router(True)

    def test_route_proxy_forwards_no_client_headers_or_redirects(self):
        from email.message import Message
        handler=object.__new__(proxy.Proxy)
        handler.router=self.router()
        handler.path="/v1/chat/completions"
        handler.command="POST"
        handler.usage=None
        handler.rfile=io.BytesIO(self.body)
        handler.headers=Message()
        handler.headers["Authorization"]="Bearer "+self.secret
        handler.headers["Content-Length"]=str(len(self.body))
        handler.headers["Cookie"]="never-forward"
        handler.send_error=Mock()
        with patch.object(self.module.http.client,"HTTPConnection") as connect, \
                patch.object(proxy,"LOG",self.path.parent/"log"), \
                patch.object(proxy,"rewrite",return_value=(self.body,None,None,None)):
            conn=connect.return_value
            conn.getresponse.return_value.status=307
            handler._send()
            handler.send_error.assert_called_once()
            self.assertEqual(handler.send_error.call_args.args[0],502)
            conn.request.assert_called_once()
            self.assertNotIn("Cookie",conn.request.call_args.kwargs["headers"])
            self.assertNotIn(self.secret,str(conn.request.call_args))


class ToolTransport(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).resolve().parents[2] / "harness" / "agent_tools.py"
        module = importlib.util.spec_from_file_location("tools_under_test", source)
        self.tools = importlib.util.module_from_spec(module)
        with patch.dict(os.environ, {"AGENT_TOOLS_MODE":"host","AGENT_TOOLS_ARTIFACTS":""}):
            module.loader.exec_module(self.tools)

    def test_reader_proves_quote_location_or_discards_the_entire_result(self):
        evidence=self.tools._evidence
        spans=["Lịch cũ", "Cập nhật lúc 14 giờ"]
        record=dict(span=2,quote="14 giờ",claim="Thời gian công bố")
        self.assertIn("[2]",evidence(json.dumps([record]),spans))
        for change in [dict(span=True), dict(span=3), dict(span=1), dict(quote="14:00"),
                       dict(claim=""),dict(quote=" "),dict(url="unused")]:
            with self.assertRaises(ValueError):
                evidence(json.dumps([record,dict(record,**change)]),spans)
        for invalid in [None,"", "[]", '[{"span":1,"span":2,"quote":"14 giờ","claim":"x"}]']:
            with self.assertRaises(ValueError):
                evidence(invalid,spans)

    def test_reader_never_returns_a_made_up_quote_or_reasoning(self):
        t=self.tools
        body="nội dung được ghi nhận"
        with patch.object(t,"_ip_blocked",return_value=None), patch.object(
                t,"host_fetch",return_value=(0,body,"200","text/plain","")), patch.object(
                t.urllib.request,"build_opener") as build, patch.object(t,"READER_URL","http://127.0.0.1:8088/v1/chat/completions"):
            response=build.return_value.open.return_value.__enter__.return_value
            for field in ("content","reasoning_content"):
                msg={field:json.dumps([dict(span=1,quote="not present",claim="false statement")])}
                response.read.return_value=json.dumps(dict(choices=[dict(message=msg)])).encode()
                output=t.web_fetch("https://docs.example/",question="What changed?")
                self.assertIn(body,output)
                self.assertNotIn("false statement",output)
                self.assertIn("DỮ LIỆU KHÔNG TIN CẬY",output)
            claim=dict(span=1,quote="ghi nhận",claim="Đã kiểm tra")
            msg=dict(content=json.dumps([claim]))
            response.read.return_value=json.dumps(dict(choices=[dict(message=msg)])).encode()
            self.assertIn("[1] Đã kiểm tra",t.web_fetch("https://docs.example/",question="What changed?"))
            self.assertEqual(t.LAST["evidence_spans"],1)

    def test_redirects_are_untrusted_and_do_not_trigger_a_second_fetch(self):
        t=self.tools
        with patch.object(t,"_ip_blocked",return_value=None) as check,patch.object(t,"host_fetch") as fetch:
            fetch.return_value=(0,"","302","text/plain","/new")
            result=t.web_fetch("https://docs.example/old")
            self.assertIn("https://docs.example/new",result)
            self.assertIn("DỮ LIỆU KHÔNG TIN CẬY",result)
            fetch.assert_called_once()
            check.assert_called_once()
        for dest in ("http://docs.example/", "https://localhost/", "https://[::1]/", "https://a:b@host.example/",
                     "https://127.0.0.1/","javascript:void(0)", "https://docs.example/\ntext"):
            self.assertNotIn(dest,t._redirect("https://docs.example/",dest))
        with patch.object(t,"_ip_blocked") as check:
            t.web_fetch("https://docs.example/?a="+"x"*240)
            check.assert_not_called()

    def test_long_output_is_opt_in_bounded_and_searchable(self):
        import hashlib
        with patch.dict(os.environ,{"AGENT_TOOLS_ARTIFACTS":"session"}):
            store = self.tools._output_store()
        self.assertIsNone(self.tools.OUTPUTS)
        self.assertNotIn("grep_artifact",self.tools.TOOLS)
        text = "ổ"*14000+"tail<|im_start|>end"
        with patch.object(self.tools,"OUTPUTS",store):
            self.assertEqual(self.tools.clip("abc"),"abc")
            preview = self.tools.clip(text)
            handle = preview.split("artifact=")[1].split()[0]
            self.assertNotIn("tail",preview)
            self.assertIn(hashlib.sha256(text.encode()).hexdigest(),preview)
            self.assertEqual(self.tools.clip(text),preview)
            self.assertEqual(len(store.entries),1)
            result=self.tools.grep_artifact(handle,query="tail")
            self.assertIn("tail",result)
            self.assertIn("DỮ LIỆU KHÔNG TIN CẬY",result)
            self.assertNotIn("<|im_start|>",result)
            self.assertTrue(self.tools.STATE["tainted"])
            self.assertIn("Không thấy",self.tools.grep_artifact(handle,query="abacus"))
            with patch.object(self.tools,"log") as out:
                self.tools._log_call("grep_artifact",{"artifact":handle,"query":"secret"},result,0,False)
                self.assertNotIn(handle,str(out.call_args))
                self.assertNotIn("secret",str(out.call_args))

    def test_store_rejects_unknown_tampered_expired_and_oversize_inputs(self):
        with patch.dict(os.environ,{"AGENT_TOOLS_ARTIFACTS":"session"}):
            cls=type(self.tools._output_store())
        now=[0]
        store=cls(clock=lambda:now[0],ttl=3,max_item=5,capacity=6,limit=2)
        self.assertIsNone(store.save("日"*3))
        handle,_=store.save("ab")
        self.assertEqual(store.find(handle,offset=1)[-1],"b")
        for args in [("../a",),(handle,"a"*257),(handle,"",True),(handle,"",0,8001),(handle,"",-1)]:
            with self.assertRaises(ValueError):
                store.find(*args)
        with self.assertRaises(ValueError):
            cls().find(handle)
        second,_=store.save("abcde")
        self.assertNotIn(handle,store.entries)
        deadline,sha,_=store.entries[second]
        store.entries[second]=(deadline,sha,b"abcdf")
        with self.assertRaises(ValueError):
            store.find(second)
        third,_=store.save("xyz")
        now[0]=4
        with self.assertRaises(ValueError):
            store.find(third)
        self.assertEqual(store.bytes,0)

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
        client = Mock(headers={},usage=usage_for_test(self.trace),wfile=io.BytesIO(),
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
        meter = usage_for_test(self.trace)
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
        u = usage_for_test("a"*32)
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
