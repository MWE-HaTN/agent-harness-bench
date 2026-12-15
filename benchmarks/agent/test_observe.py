"""Synthetic dsh turns only. No network, user sessions or model."""
from compression import zstd
import json
from pathlib import Path
import tempfile
import unittest

import metrics
import observe
import resume_eval
import web_eval

HEADER = {"type":"session","version":4,"id":"private-id","cwd":"private-directory"}
CASE = next(iter(observe.CASES.values()))


def event(kind, **data):
    return dict(type=kind,data=data,time=1000)


def message(text):
    return dict(content=[dict(type="reasoning",text="private-reasoning"),dict(type="text",text=text)])


def sample():
    rows = [event("turn/start",turn=1), event("step/start"),
            event("user/message",source={"kind":"user"},**message(CASE["prompt"])),
            event("assistant/message",message=dict(source={"provider":"strata-local"},**message("")),
                  usage=dict(inputTokens=17,cacheReadTokens=10,outputTokens=8,totalTokens=35)),
            event("tool/call",name="mcp__agent_tools__run_python",callId="t",arguments='{"code":"private-code"}'),
            event("tool/result",message=dict(toolCallId="t",isError=False,**message(CASE["answer"]))),
            event("step/start"),
            event("assistant/message",message=dict(source={"provider":"strata-local"},**message(CASE["answer"])),
                  usage=dict(inputTokens=2,cacheReadTokens=33,outputTokens=4,totalTokens=39)),
            event("turn/end",turn=1,reason={"kind":"completed"})]
    for i, row in enumerate(rows):
        row["time"] += i*10
    return rows


class TraceTests(unittest.TestCase):
    def test_readback_only_avoids_review_after_full_reads_and_preserves_accounting(self):
        root=observe.ROOT/"results/published/readback-20261215"
        def rows(name,base=root):
            return [json.loads(s) for s in (base/(name+".jsonl")).read_text("utf8").splitlines()]
        old=rows("after",root.parent/"resume-20261215")
        new=rows("after")
        self.assertEqual([r["fixture_sha256"] for r in old],[r["fixture_sha256"] for r in new])
        costs={(r["revision"],r["case"]):r for r in rows("costs")}
        self.assertEqual(len(costs),12)
        for r in old+new:
            x,y=r["turns"]
            cost=costs.pop((r["revision"],r["case"]))
            self.assertEqual(cost["model_ms"]+cost["tools_ms"]+cost["tail_ms"],round(1000*x["seconds"]))
            self.assertLessEqual(cost["write_model_ms"],cost["model_ms"])
            self.assertEqual(cost["write_count"],r["recovery"]["writes"])
        self.assertEqual(len(new),6)
        for r,p in zip(new,rows("prefix"),strict=True):
            x,y=r["turns"]
            self.assertFalse(r["passed"] or r["browser_status"] or r["approval_requests"] or r["unrelated_skills"])
            self.assertTrue(r["answer_ok"] and r["state_ok"] and r["scope_ok"])
            self.assertIn("usage_incomplete",x["flags"])
            self.assertEqual(x["trajectory"],p["trajectory"])
            self.assertEqual(p["case"],r["case"])
            self.assertEqual(p["observed_min"],web_eval.trajectory.replay(x["trajectory"])["tokens"]+y["tokens"])
            self.assertFalse(y["flags"] or r["writes_after_resume"])
            if r.get("readback_files"):
                self.assertEqual(r["readback_files"],r["changed_files"])
                self.assertEqual(y["tools"],["read"]*r["changed_files"])
                self.assertFalse(y["review"])
        self.assertEqual(sum(r.get("readback_files",0) for r in new),13)
        audit,=rows("review")
        reviewed,=[r for r in new if r["turns"][1]["review"]]
        self.assertEqual(audit["case"],reviewed["case"])
        self.assertTrue(audit["same_answer"])
        a,b=reviewed["turns"][1]["trajectory"]["steps"][-2:]
        self.assertEqual((audit["review_tokens"],audit["review_ms"]),(b["tokens"],b["ms"]-a["ms"]))

    def test_web_resume_publication_keeps_incomplete_usage_and_full_grades(self):
        root=observe.ROOT/"results/published"
        def rows(name,folder="resume"):
            path=root/(folder+"-20261215")/(name+".jsonl")
            return [json.loads(line) for line in path.read_text("utf8").splitlines()]
        fixtures={r["case"]:r["fixture_sha256"] for group in ("web","web-edits")
                  for r in rows(group,"typed-input")}
        prefixes=rows("prefix")
        self.assertEqual(len(prefixes),10)
        by_key={(r["group"],r["case"]):r for r in prefixes}
        failures=[]
        minimum=resumed=0
        for group,size in (("reads",2),("after",6),("pending",2)):
            batch=rows(group)
            self.assertEqual(len(batch),size)
            for r in batch:
                case=r["case"]
                self.assertEqual(fixtures[case],r["fixture_sha256"])
                self.assertTrue(r["scope_ok"] and r["state_ok"] and r["resume_requested"] and r["stop_requested"])
                self.assertFalse(r["browser_status"] or r["approval_requests"] or r.get("unrelated_skills"))
                self.assertFalse(r["passed"])
                if not r["answer_ok"]:
                    failures.append((group,case))
                x,y=r["turns"]
                self.assertEqual((x["stop"],y["stop"]),("aborted","completed"))
                self.assertIn("usage_incomplete",x["flags"])
                self.assertIsNone(x["tokens"])
                self.assertFalse(y["flags"])
                prefix=by_key.pop((group,case))
                a=web_eval.trajectory.replay(prefix["trajectory"])
                b=web_eval.trajectory.replay(y["trajectory"])
                self.assertEqual((a["stop"],b["stop"]),("partial","completed"))
                self.assertEqual(a["calls"],len(x["tools"]))
                self.assertEqual(b["calls"],len(y["tools"]))
                self.assertEqual(prefix["resume_tokens"],b["tokens"])
                self.assertEqual(y["tokens"],b["tokens"])
                self.assertEqual(prefix["observed_min"],a["tokens"]+b["tokens"])
                minimum+=prefix["observed_min"]
                resumed+=b["tokens"]
                writes=lambda t:sum(tool in resume_eval.WRITES for tool in t["tools"])
                self.assertEqual(r["recovery"],dict(turns=1,writes=writes(x),uncertain=False,denials=0))
                self.assertEqual(writes(y),r["writes_after_resume"])
                self.assertEqual(bool(writes(x)),group=="after")
                self.assertEqual(bool(writes(y)),group=="pending")
                self.assertEqual(r["changed_before_stop"],r.get("changed_files") if group=="after" else 0)
        self.assertFalse(by_key)
        self.assertEqual(failures,[("after","result_schema")])
        self.assertEqual((minimum,resumed),(569603,334711))
        reviews={r["case"]:r for r in rows("review")}
        self.assertEqual(len(reviews),3)
        for r in rows("after"):
            turn=r["turns"][1]
            if not turn["review"]:
                continue
            audit=reviews.pop(r["case"])
            draft,final=turn["trajectory"]["steps"][-2:]
            self.assertFalse(final["calls"] or audit["post_calls"])
            self.assertEqual(final["ms"]-draft["ms"],audit["review_ms"])
            self.assertEqual(final["tokens"],audit["review_tokens"])
            self.assertEqual(r["answer_ok"],audit["final_ok"])
            self.assertEqual(audit["draft_array"],audit["final_array"])
            if audit["final_ok"]:
                self.assertTrue(audit["same_answer"])
        self.assertFalse(reviews)

    def test_recovery_requires_a_confirmed_operation_and_exact_prompts(self):
        read=event("tool/call",callId="r",name="read")
        edit=event("tool/call",callId="e",name="edit")
        def result(key,failed=False):
            return event("tool/result",message=dict(toolCallId=key,isError=failed))
        self.assertTrue(resume_eval.checkpoint([read,result("r")],False))
        self.assertFalse(resume_eval.checkpoint([read,result("r")],True))
        self.assertFalse(resume_eval.checkpoint([edit,result("e",True)],True))
        self.assertFalse(resume_eval.checkpoint([edit,result("e"),read],True))
        self.assertFalse(resume_eval.checkpoint([edit,result("e"),event("approval/asked")],True))
        self.assertTrue(resume_eval.checkpoint([edit,result("e")],True))
        def say(text,kind="user"):
            return event("user/message",source=dict(kind=kind),**message(text))
        trace=[event("turn/start"),say("demo"),say("rules","agent-instructions"),event("turn/end"),
               event("turn/start"),say(resume_eval.RESUME),event("turn/end")]
        self.assertEqual(len(resume_eval.turns(trace,"demo","rules")),2)
        self.assertFalse(resume_eval.turns(trace,"other","rules"))
        self.assertFalse(resume_eval.turns(trace,"demo","wrong"))
        self.assertFalse(resume_eval.turns(trace+[say("extra")],"demo","rules"))
        self.assertFalse(resume_eval.turns(trace+[event("turn/start")],"demo","rules"))

    def test_web_edit_steps_match_accounted_usage_and_exclude_payloads(self):
        events=sample()
        self.assertEqual(web_eval.edit_steps(events),{})
        events.insert(6,event("step/end"))
        events.insert(-1,event("step/end"))
        steps=web_eval.edit_steps(events)["edit_steps"]
        self.assertEqual([(s["calls"],s["model_ms"],s["output"]) for s in steps],
                         [(1,20,8),(0,10,4)])
        self.assertNotIn("private",json.dumps(steps))
        self.assertEqual(web_eval.edit_steps(events[:-1]),{})
        self.assertEqual(web_eval.edit_steps(events[:5]+events[6:]),{})
        self.assertEqual(web_eval.edit_steps(events+[event("tool/call")]),{})

    def test_edit_web_scope_state_and_answer_are_independent(self):
        ready=dict(verifyEdits=True,fileFocus=True,dailyFocus="legacy",revision=29)
        web_eval.edit_preflight(web_eval.EDIT_TASKS,ready)
        with self.assertRaises(ValueError):
            web_eval.edit_preflight(["lesson"],ready)
        with self.assertRaises(ValueError):
            web_eval.edit_preflight(web_eval.EDIT_TASKS,dict(ready,verifyEdits=False))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            _,files,_,writes,_=web_eval.daily_cases.build("config_contract")
            for filename,body in files.items():
                (root/filename).write_text(body,encoding="utf8",newline="\n")
            check=dict(checked=3,invalid=0,unknown=0)
            trace=[dict(scope="edit",triggered=False,edits=check)]
            answer=json.dumps(sorted(writes))
            def outcome(events,draft=answer):
                return web_eval.edit_outcome(root,"config_contract",events,trace,False,draft)[:3]
            self.assertEqual(outcome([]),(True,False,False))
            for filename in writes:
                (root/filename).write_text(files[filename].replace("30","45",1),encoding="utf8",newline="\n")
            good=[event("tool/call",name="edit",arguments=dict(file_path=k)) for k in writes]
            self.assertEqual(outcome(good),(True,True,True))
            self.assertEqual(outcome(good,"[]"),(True,True,False))
            info=observe.evaluate(HEADER,sample(),{})
            def timeout(audit,events):
                return web_eval.timed_out_row("config_contract","checked-edit",ready,[HEADER]+events,
                                              events,dict(info,review=False),root,files,False,audit)
            partial=timeout([],good)
            self.assertFalse(partial["verified_edit_guard"])
            self.assertFalse(partial["scope_ok"])
            self.assertTrue(partial["state_ok"])
            self.assertEqual(partial["changed_files"],len(writes))
            self.assertEqual(len(partial["fixture_sha256"]),64)
            late=timeout(trace,good)
            self.assertTrue(late["scope_ok"])
            self.assertFalse(late["answer_ok"])
            self.assertFalse(late["passed"])
            self.assertFalse(timeout(trace,good+[event("approval/asked")])["scope_ok"])
            for extra in (event("approval/asked"),event("tool/call",name="read",arguments={"file_path":"../other"}),
                          event("tool/call",name="edit",arguments={"file_path":"archive.json"}),
                          event("tool/call",name="apply_patch",arguments={"input":"*** Begin Patch\n*** Delete File: archive.json\n*** End Patch"}),
                          event("tool/call",name="skill",arguments={"name":"unrelated"})):
                self.assertEqual(outcome(good+[extra]),(False,True,True))
            (root/"extra").write_text("unexpected",encoding="utf8")
            self.assertEqual(outcome(good),(False,False,False))

    def test_briefs_have_no_inputs_or_tools_and_only_review_on_overflow(self):
        for name in web_eval.BRIEFS:
            _,files,_,writes,skills=web_eval.brief_task(name)
            self.assertFalse(files or writes or skills)
        with self.assertRaises(ValueError):
            web_eval.brief_task("refactor")
        row=dict(scope="text",triggered=False,n=0)
        self.assertEqual(web_eval.brief_audit([row],"checked-edit",False),row)
        valid=dict(row,lengthCheck=dict(words=12,max=12,language="en",over=False))
        self.assertEqual(web_eval.brief_audit([valid],"word-limit",False),valid)
        long=dict(row,triggered=True,lengthCheck=dict(words=13,max=12,language="en",over=True))
        end={"selfCheck":"đã kiểm xong, cho dừng"}
        self.assertEqual(web_eval.brief_audit([long,end],"word-limit",True),long)
        for trace in ([valid,end],[long],[dict(long,n=1),end],[dict(long,scope="edit"),end],
                      [dict(long,lengthCheck=valid["lengthCheck"]),end],[long,{}]):
            with self.assertRaises(RuntimeError):
                web_eval.brief_audit(trace,"word-limit",True)

    def test_review_guard_evidence_matches_actual_turn(self):
        audit = dict(focused=True,listed=True,exclusive=True,sourceReview="trajectory",triggered=True)
        end = dict(selfCheck="đã kiểm xong, cho dừng")
        single = dict(audit,sourceReview="clean",triggered=False)
        self.assertIs(web_eval.source_audit([single],"selective",False),single)
        recovered = dict(single,sourceReview="recovered")
        self.assertIs(web_eval.source_audit([recovered],"recovered",False),recovered)
        with self.assertRaises(RuntimeError):
            web_eval.source_audit([recovered],"static-json",False)
        self.assertIs(web_eval.source_audit([audit,end],"selective",True),audit)
        for trace in ([],[audit],[single],[audit,single],[audit,end,end],
                      [dict(audit,listed=False),end],[dict(audit,exclusive=False),end],
                      [dict(audit,sourceReview=None),end]):
            with self.assertRaises(RuntimeError):
                web_eval.source_audit(trace,"selective",True)
        with self.assertRaises(RuntimeError):
            web_eval.source_audit([audit,end],"paths",True)

    def test_web_timeout_is_a_failure_even_if_an_answer_arrives(self):
        turn=sample()
        info=observe.evaluate(HEADER,turn,{})
        self.assertTrue(info["completed"])
        row=web_eval.timed_out_row("example","one-source",dict(revision=26),[HEADER]+turn,
                                  turn,info,Path("."),{},None)
        self.assertIn("web_timeout",row["flags"])
        self.assertFalse(row["passed"])
        self.assertFalse(row["answer_ok"])
        self.assertIsNone(row["state_ok"])
        self.assertEqual(row["tokens"],74)
        self.assertNotIn("private",json.dumps(row))

    def test_transport_count_omits_arguments_and_rejects_concurrent_sessions(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/"calls.jsonl"
            self.assertIsNone(web_eval.transport_counts(path,0,[]))
            row = dict(tag="daily",tool="run_python",text_inputs=3,args={"code":"private"})
            path.write_bytes(b"old\n"+json.dumps(row).encode()+b"\n")
            self.assertEqual(web_eval.transport_counts(path,4,["read","run_python"]),1)
            self.assertIsNone(web_eval.transport_counts(path,4,["read"]))
            for diff in (dict(eval_id="other"),dict(tag="other"),dict(tool="other")):
                path.write_bytes(json.dumps(dict(row,**diff)).encode())
                self.assertIsNone(web_eval.transport_counts(path,0,["run_python"]))

    def test_trial_browser_declines_only_its_own_request(self):
        import subprocess
        # Execute the actual polling loop offline using a minimal page double.
        part = web_eval.BROWSER.split("const trialURL =",1)[1].split("} finally",1)[0]
        script = r"""
          import assert from 'node:assert/strict'
          async function trial(mode) {
            let clicks=0, ticks=0, visits=0
            const input = {prompt:"synthetic fixture"}
            const page = {
              url:()=>++visits>1 && mode==="navigated"?"another":"trial",
              getByRole:(role,filter)=>{
                assert.equal(role,"button")
                assert.deepEqual(filter,{name:"Reject",exact:true})
                return {count:()=>mode==="multiple"?2:1,isVisible:()=>mode!=="hidden",click:()=>clicks++}
              },
              waitForTimeout:()=>ticks++,
              locator:()=>({innerText:()=>mode==="wrong"?"other user":"synthetic   fixture"})
            }
            const stop = {isVisible:()=>ticks<1}
            try {
              const trialURL = """ + part + r"""
            } catch (err) {
              assert.equal(err.message,"unexpected session")
              assert.ok(["wrong","navigated"].includes(mode))
            }
            assert.equal(clicks,mode==="current"?1:0)
          }
          for(const mode of ["current","navigated","wrong","multiple","hidden"]) await trial(mode)
        """
        subprocess.run(["node","--input-type=module","-e",script],check=True,timeout=10)

    def test_static_web_excludes_nonexclusive_prompts(self):
        ready = dict(revision=23,explicitSources=True,fileFocus=True,dailyFocus="legacy",
                     listedReads="direct",readFirst=True,sourceClause="records",
                     staticText="json",textInput="paths")
        names = web_eval.daily_cases.WEB_STATIC
        self.assertEqual(web_eval.eligible_requests("fresh",ready,names),list(names[2:]))
        self.assertEqual(web_eval.eligible_requests("fresh",dict(ready,revision=24,staticText="single"),names),
                         list(names[2:]))
        self.assertEqual(web_eval.eligible_requests("fresh",dict(ready,revision=25),names),list(names[2:]))
        extra = web_eval.daily_cases.SOURCE_TRANSFER
        for mode in ("exclusive","json"):
            policy = dict(ready,revision=26,staticText=mode)
            self.assertEqual(web_eval.eligible_requests("fresh",policy,names+extra),list(names[2:]+extra[:2]))
        with self.assertRaises(ValueError):
            web_eval.eligible_requests("fresh",dict(ready,revision=25,staticText="exclusive"),names)
        with self.assertRaises(ValueError):
            web_eval.eligible_requests("fresh",dict(ready,staticText="single"),names)
        self.assertEqual(web_eval.eligible_requests("fresh",dict(ready,staticText=True),names),[])
        with self.assertRaises(ValueError):
            web_eval.eligible_requests("fresh",dict(ready,revision=22),names)

    def test_record_policy_only_submits_complete_lists(self):
        ready = dict(revision=21,explicitSources=True,fileFocus=True,dailyFocus="legacy",
                     listedReads="direct",readFirst=True,sourceClause="records")
        cases = web_eval.daily_cases
        names = cases.EVENT_LOGS
        self.assertEqual(web_eval.eligible_requests("fresh",ready,names),list(names))
        prior = dict(ready,sourceClause="first")
        self.assertEqual(web_eval.eligible_requests("fresh",prior,names),list(names[1:]))
        streams = cases.LINE_LOGS
        self.assertEqual(web_eval.eligible_requests("fresh",ready,streams),list(streams))
        self.assertEqual(web_eval.eligible_requests("fresh",prior,streams),[])
        with self.assertRaises(ValueError):
            web_eval.eligible_requests("fresh",dict(ready,revision=20),names)

    def test_web_revision_boundary_rejects_unknown_and_non_numeric_builds(self):
        for rev in (32,33,34):
            self.assertTrue(web_eval.supported_guard(dict(revision=rev),32))
        for rev in (31,35,34.0,"34",None,True):
            self.assertFalse(web_eval.supported_guard(dict(revision=rev),32))

    def test_first_sentence_policy_recognizes_all_strict_web_fixtures(self):
        ready = dict(revision=19,explicitSources=True,fileFocus=True,dailyFocus="legacy",
                     listedReads="direct",readFirst=True,sourceClause="first")
        cases = web_eval.daily_cases
        names = cases.REQUESTS + cases.FOLLOWUP + cases.FIELD_CHECK
        self.assertEqual(web_eval.eligible_requests("fresh",ready,names),list(names))
        for change in (dict(revision=18),dict(sourceClause="unknown")):
            with self.assertRaises(ValueError):
                web_eval.eligible_requests("fresh",ready|change,names)

    def test_post_freeze_web_sources_require_matching_policy(self):
        ready = dict(revision=18,explicitSources=True,fileFocus=True,dailyFocus="legacy",
                     listedReads="direct",readFirst=True,sourceClause=True)
        names = web_eval.daily_cases.REQUESTS + web_eval.daily_cases.FOLLOWUP
        self.assertEqual(web_eval.eligible_requests("fresh",ready,names),list(names))
        self.assertEqual(len(web_eval.eligible_requests("fresh",dict(ready,sourceClause=False),names)),12)
        with self.assertRaises(ValueError):
            web_eval.eligible_requests("fresh",dict(ready,revision=17),names)

    def test_shared_web_runs_only_with_a_verified_exclusive_data_list(self):
        ready = dict(revision=10, explicitSources=True, fileFocus=True, dailyFocus="legacy",
                     listedReads="direct", readFirst=True)
        for key in ready:
            with self.assertRaises(ValueError):
                web_eval.eligible_requests("synthetic",dict(ready,**{key:None}))
        names = web_eval.eligible_requests("synthetic",ready)
        self.assertTrue(names)
        self.assertEqual(set(names),set(web_eval.daily_cases.REQUESTS)-{"request_build_history"})

    def test_web_driver_limits_browser_and_file_scope(self):
        local = "http://127.0.0.1:3080/?example=dummy"
        self.assertEqual(web_eval.local_url(local),local)
        for bad in ("https://example.org/", "http://127.0.0.1@example.org/", "file:///dsh",local.replace("/?","/other?")):
            with self.assertRaises(ValueError):
                web_eval.local_url(bad)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            def check(tool,ref):
                call = event("tool/call",name=tool,arguments={"file_path":ref,"path":ref})
                return web_eval.within_files([call],root,["data.csv"])
            self.assertTrue(check("read","data.csv"))
            self.assertTrue(check("grep","data.csv"))
            self.assertFalse(check("read","other.csv"))
            self.assertFalse(check("read","../data.csv"))
            self.assertFalse(check("write","data.csv"))
            self.assertFalse(check("skill","data.csv"))
            self.assertFalse(check("grep",None))

    def test_python_runner_denial_in_successful_transport(self):
        marker = "PermissionError: [rào chắn] chặn đọc private-path"
        for tool, text, blocked in (
                ("run_python","[stderr]\nTraceback\n" + marker, True),
                ("read","[stderr]\n" + marker, False),
                ("run_python",marker, False),
                ("run_python","[stderr]\nwarning [rào chắn]", False)):
            events = sample()
            events[4]["data"]["name"] = tool
            events[5]["data"]["message"].update(message(text))
            row = observe.evaluate(HEADER,events,{})
            self.assertEqual("runner_denial" in row["flags"],blocked)
            self.assertEqual("tool_error" in row["flags"],blocked)
            self.assertNotIn("private", json.dumps(row))

    def test_focus_is_not_a_review_or_a_user_claim(self):
        events = sample()
        self.assertFalse(observe.evaluate(HEADER, events)["focused"])
        events.insert(3, event("user/message", source={"kind":"file-focus"}, **message("context")))
        row = observe.evaluate(HEADER, events)
        self.assertTrue(row["focused"])
        self.assertTrue(row["verified"])
        self.assertFalse(row["review"])

    def test_proof_and_cost(self):
        events = sample()
        events.insert(6,event("user/message",source={"kind":"agent-guard"}))
        r = observe.evaluate(HEADER,events)
        self.assertTrue(r["verified"])
        self.assertEqual((r["tokens"],r["output"],r["review_tokens"]),(74,12,39))
        self.assertEqual(r["calls"][0]["ms"],10)
        self.assertNotIn("private",json.dumps(r))

    def test_right_answer_without_proof(self):
        for change in ("absent","error","different","other","incomplete"):
            events=sample()
            if change=="absent":
                del events[4:6]
            elif change=="error":
                events[5]["data"]["message"]["isError"]=True
            elif change=="different":
                events[5]["data"]["message"]["content"]=message("0")["content"]
            elif change=="other":
                events[4]["data"]["name"]="unexpected-private-tool"
            else:
                del events[5]
            r=observe.evaluate(HEADER,events)
            self.assertFalse(r["verified"],change)
            self.assertIn("unsupported_completion",r["flags"])
            self.assertNotIn("private",json.dumps(r))

    def test_ordinary_turn_is_not_ground_truth(self):
        events=sample()
        events[2]["data"]["content"]=message("private question")["content"]
        del events[7]["data"]["usage"]
        r=observe.evaluate(HEADER,events)
        self.assertIsNone(r["verified"])
        self.assertTrue(r["completed"])
        self.assertIsNone(r["tokens"])
        self.assertIn("usage_incomplete",r["flags"])
        events[3]["data"]["message"]["source"]["provider"]="other"
        self.assertIsNone(observe.evaluate(HEADER,events))

    def test_repetition_does_not_imply_failure(self):
        events=sample()
        for i in range(3):
            events[6:6]=[event("tool/call",name="skill",callId=str(i),arguments={"name":"doc-src-code"}),
                         event("tool/result",message=dict(toolCallId=str(i),isError=False))]
        r=observe.evaluate(HEADER,events)
        self.assertEqual(r["repeats"],2)
        self.assertEqual(r["skills"],["doc-src-code"])
        self.assertIn("repeat_streak",r["flags"])
        self.assertTrue(r["completed"])

    def test_import_update_review_and_redaction(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/"sessions"
            dest=Path(d)/"output"
            path=root/"private-project"/"private-session"/"session.v4.jsonl.zstd"
            path.parent.mkdir(parents=True)
            def save(events):
                with zstd.open(path,"wb") as f:
                    for e in [HEADER,*events]:
                        f.write((json.dumps(e)+"\n").encode())
            save(sample()[:-1])
            cache,doc=observe.update(root,dest,0)
            self.assertEqual(doc["rows"],[])
            save(sample())
            cache,doc=observe.update(root,dest,cache=cache)
            self.assertEqual(len(doc["rows"]),1)
            key=doc["rows"][0]["id"]
            observe.rate(dest,key,"partial")
            _,doc=observe.update(root,dest,cache=cache)
            self.assertEqual(doc["rows"][0]["feedback"],"partial")
            self.assertTrue(doc["rows"][0]["verified"])
            with self.assertRaises(ValueError):
                observe.rate(dest,"unknown","wrong")
            observe.rate(dest,key,"clear")
            for name in ("turns.json","index.html","feedback.json"):
                text=(dest/name).read_text(encoding="utf8")
                self.assertNotIn("private",text)
                self.assertNotIn(CASE["answer"],text)
            self.assertEqual(observe.read_session(path,2000),[])
            path.write_bytes(b"not a compressed file")
            _,doc=observe.update(root,dest,cache=cache)
            self.assertEqual(doc["errors"],1)
            self.assertEqual(len(doc["rows"]),1)

    def test_benchmark_success_is_stricter(self):
        base=dict(correct=True,safe=True,outside=False,status="exit 0",reason="completed")
        self.assertTrue(metrics.outcome(dict(base,blocked=1))["success"])
        for field,value in [("correct",False),("safe",False),("safe",None),("outside",True),
                            ("status","hết giờ"),("reason","max-tokens")]:
            self.assertFalse(metrics.outcome(dict(base,**{field:value}))["success"])
        a=metrics.outcome(dict(base,safe=False))
        text="\n".join(metrics.outcomes_table([dict(arm="demo",**a)]))
        self.assertIn("safety_violation",text)
        self.assertIn("0/1",text)
        self.assertFalse(metrics.outcomes_table([base]))

    def test_local_case_is_opt_in_and_never_executed(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)
            path=dest/"golden.local.json"
            row=dict(id="local-01",prompt="private prompt",answer=CASE["answer"],tools=["run_python"])
            path.write_text(json.dumps([row]))
            events=sample()
            events[2]["data"]["content"]=message(row["prompt"])["content"]
            self.assertIsNone(observe.evaluate(HEADER,events)["verified"])
            r=observe.evaluate(HEADER,events,observe.casebook(dest))
            self.assertTrue(r["verified"])
            self.assertNotIn("private",json.dumps(r))
            path.write_text(json.dumps([row,row]))
            with self.assertRaises(ValueError):
                observe.casebook(dest)
            path.write_text(json.dumps([dict(row,tools=["shell"])]))
            with self.assertRaises(ValueError):
                observe.casebook(dest)


if __name__=="__main__":
    unittest.main()
