"""No live model or original answer files needed."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import daily_cases as cases
import daily_eval as runner


class DailyBenchTests(unittest.TestCase):
    def test_confirmations_require_the_changed_files_and_the_sorted_reply(self):
        for name in cases.EDIT_CONFIRM:
            with self.subTest(name=name),tempfile.TemporaryDirectory() as tmp:
                ws=Path(tmp)
                _,files,grade,writes,_=cases.build(name)
                reply=json.dumps(sorted(writes))
                for k,v in files.items():
                    (ws/k).write_bytes(v.encode())
                self.assertFalse(grade(reply,ws))
                for k in writes:
                    value=files[k]
                    if name=="retry_budget":
                        value=value.replace("30000","90000",1)
                    elif k=="rows.py":
                        value=value.replace("[id, grade, credits","[id, credits, grade")
                    else:
                        value=value.replace("'grade', 'credits'","'credits', 'grade'").replace(
                            '"grade","credits"','"credits","grade"',1)
                    (ws/k).write_bytes(value.encode())
                self.assertTrue(grade(reply,ws))
                self.assertFalse(grade(json.dumps(sorted(writes,reverse=True)),ws))
                self.assertFalse(grade(None,ws))
                for k in files:
                    p=ws/k
                    saved=p.read_bytes()
                    p.write_bytes(b'{}')
                    self.assertFalse(grade(reply,ws))
                    p.write_bytes(saved)

    def test_confirmations_match_only_completed_whole_reads_after_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            ws=Path(tmp)
            targets={"a.py","b.py"}
            for file in targets:
                (ws/file).write_bytes(b"x=1\ny=2\n")
            def check(*batches):
                events=[]
                def event(t,**data):
                    events.append(dict(type=t,time=len(events),data=dict(turn=1,**data)))
                event("turn/start")
                for i,batch in enumerate(batches):
                    event("step/start",step=i)
                    event("assistant/message",step=i,usage=dict(totalTokens=12))
                    for key in batch:
                        ident=str(len(events))
                        args=dict(file_path="b.py" if key=="b" else "a.py")
                        if key=="short":
                            args["limit"]=1
                        event("tool/call",step=i,callId=ident,arguments=json.dumps(args),
                              name="apply_patch" if key=="patch" else "read")
                        event("tool/result",step=i,message=dict(toolCallId=ident,isError=key=="error"))
                    event("step/end",step=i)
                event("turn/end",reason=dict(kind="completed"))
                return runner.readback_evidence(events,ws,targets)
            self.assertEqual(check(["patch"],["a","b"]),dict(required=2,observed=2,complete=True))
            for key in ("short","error","b"):
                self.assertFalse(check(["patch"],[key,"b"])["complete"])
            self.assertFalse(check(["a","b"],["patch"])["complete"])
            self.assertFalse(check(["patch","a"],["b"])["complete"])
            self.assertFalse(check(["patch"],["a","b"],["patch"])["complete"])

    def test_patch_effort_timing_is_distinct_from_the_response_signal(self):
        calls=[[["apply_patch","ok"]],[["read","ok"]],[]]
        trace=dict(version=1,stop="completed",steps=[
            dict(ms=i,tokens=10,calls=ts,same_input=None) for i,ts in enumerate(calls)])
        row=dict(trajectory=trace,arm="patch-step",route="edit",stop="completed",
                 edit_check=dict(checked=2,invalid=0,unknown=0),steps=3,effort_coverage=True,
                 sent_efforts=["high","none","high"],
                 generations=[dict(reasoning_block=x) for x in (True,False,True)])
        self.assertEqual(runner.patch_effort_audit(row),dict(requests=3,expected_off=1,sent_off=1,
                         wrong_step=0,off_with_reasoning=0,high_without_reasoning=0))
        shifted=runner.patch_effort_audit(dict(row,sent_efforts=["high","high","none"]))
        self.assertEqual((shifted["wrong_step"],shifted["off_with_reasoning"],shifted["high_without_reasoning"]),(2,1,1))
        self.assertEqual(runner.patch_effort_audit(dict(row,arm="patch-control"))["wrong_step"],1)
        for change in (dict(steps=2),dict(trajectory=None),dict(edit_check={}),dict(stop="timeout"),
                       dict(effort_coverage=False),dict(sent_efforts=["none"])):
            self.assertIsNone(runner.patch_effort_audit(row|change))
        self.assertEqual(runner.patch_effort_summary([{},row,dict(row,stop=None)])["unverified"],1)
        calls[1]=[["edit","ok"]]
        trace["steps"][1]["calls"]=calls[1]
        self.assertIsNone(runner.patch_effort_audit(row))

    def test_patch_step_probes_only_the_local_temporary_profile(self):
        from state_eval import trial_efforts
        base=(Path(__file__).parent/"overlay-base.yml").read_text("utf8")
        config=trial_efforts(base,"high")
        self.assertIn('reasoning: "high"',config)
        self.assertIn('"off": "none"',config)
        for text in (config,base+base,base.replace("strata-local","other")):
            with self.assertRaises(ValueError):
                trial_efforts(text,"high")
        self.assertNotIn(list(runner.PATCH_EFFORT),runner.WEB_POLICIES)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'counts'
            path.write_text('"high"\n"none"\n')
            self.assertTrue(runner.effort_evidence(path,[{},{}])["effort_coverage"])
            for value in ('"default"','"private"','null','false','invalid','"high"\n"none"'):
                path.write_text('"high"\n'+value)
                result=runner.effort_evidence(path,[{},{}])
                self.assertFalse(result["effort_coverage"])
                self.assertNotIn("private",str(result))

    def test_post_write_cost_counts_only_steps_after_the_last_committed_write(self):
        tools=[[["edit","ok"]],[["read","ok"]],[["apply_patch","ok"]],
               [["read","ok"],["read","ok"]],[["edit","error"]],[]]
        source=dict(version=1,stop="completed",steps=[
            dict(ms=10*i,tokens=5,calls=t,same_input=None) for i,t in enumerate(tools,1)])
        row=dict(write_task=True,trajectory=source,stop="completed",steps=6,total_tokens=30,
                 generations=[dict(prompt=3,output=2,model_ms=7)]*6)
        cost=dict(steps=3,reads=2,calls=3,later_write_attempts=1,tokens=15,output=6,model_ms=21)
        self.assertEqual(runner.after_last_write(row),cost)
        self.assertEqual(runner.post_write_summary([row,dict(row,stop="partial"),{}]),
                         dict(observed=1,unmeasured=1,with_reads=1,totals=cost))
        for change in (dict(total_tokens=0),dict(generations=[]),dict(trajectory=None),
                       dict(trajectory=dict(source,stop="partial")),dict(steps=4)):
            self.assertIsNone(runner.after_last_write(row|change))
        tools[4][0][1]="unknown"
        self.assertIsNone(runner.after_last_write(row))

    def test_sampling_audit_checks_timing_not_just_the_total(self):
        row=dict(arm="sampling-edit",route="edit",write_task=True,resumed=False,steps=4,
                 temperature_coverage=True,sent_temperatures=["default",0.25,0.25,"default"],
                 trajectory=dict(version=1,stop="completed",steps=[
                     dict(calls=[["read","ok"]]),dict(calls=[["read","ok"]]),
                     dict(calls=[["apply_patch","ok"]]),dict(calls=[])]))
        self.assertEqual(runner.sampling_audit(row),dict(requests=4,eligible=2,sent=2,mismatches=0))
        shifted=dict(row,sent_temperatures=[0.25,"default",0.25,"default"])
        self.assertEqual(runner.sampling_audit(shifted)["mismatches"],2)
        for change in (dict(route="read"),dict(arm="sampling-control"),dict(resumed=True),dict(write_task=False)):
            self.assertEqual(runner.sampling_audit(row|change)["mismatches"],2)
        incomplete=dict(row,temperature_coverage=False)
        self.assertEqual(runner.sampling_summary([incomplete,row,shifted,{}]),dict(
            attempts=3,unverified=1,requests=8,eligible=4,sent=4,mismatches=2))
        row["trajectory"]["steps"][1]["calls"]=[["read","error"]]
        self.assertEqual(runner.sampling_audit(row)["mismatches"],1)
        row["trajectory"]["steps"][1]["calls"]=[["read","unknown"]]
        self.assertIsNone(runner.sampling_audit(row))

    def test_rollouts_grade_all_files_without_importing_project_code(self):
        for name in cases.EDIT_ROLLOUT:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                _,files,grade,writes,_=cases.build(name)
                self.assertEqual(len(files),24)
                for path,original in files.items():
                    (root/path).write_bytes(original.encode())
                count=str(len(writes))
                self.assertFalse(grade(count,root))
                expected=set()
                if name=="soc_window":
                    for key in ("atlas","silk","elm","moss"):
                        for ext in (".json",".py"):
                            path=key+ext
                            expected.add(path)
                            value=files[path]
                            value=value.replace("300","900") if "300" in value else value.replace("5","15",1)
                            (root/path).write_bytes(value.encode())
                else:
                    for key in ("iris","maple","cobalt"):
                        for ext in (".json",".py","_card.py"):
                            path=key+ext
                            expected.add(path)
                            value=files[path]
                            value=(value.replace("exported['score']","exported['points']") if ext=="_card.py"
                                   else value.replace("score","points",1))
                            (root/path).write_bytes(value.encode())
                self.assertEqual(writes,expected)
                self.assertTrue(grade(count,root))
                spec=runner.daily(name)
                def state(reply):
                    now=runner.snapshot(root)
                    touched={k for k in set(files)|set(now) if k not in files or now.get(k)!=files[k].encode()}
                    return runner.edit_state_evidence(name,spec,root,touched,reply)["edit_state"]
                self.assertFalse(grade(None,root))
                self.assertEqual(state(None),dict(changed=len(writes),files_match=True,reported_count_matches=False))
                self.assertEqual(state(count),dict(changed=len(writes),files_match=True,reported_count_matches=True))
                self.assertEqual(runner.edit_state_evidence("lesson",{},root,set(),None),{})
                self.assertFalse(grade("done "+count,root))
                for path in files:
                    p=root/path
                    saved=p.read_bytes()
                    p.write_bytes(b"{}" if path.endswith(".json") else b"raise AssertionError()")
                    self.assertFalse(grade(count,root))
                    self.assertFalse(state(count)["files_match"])
                    p.write_bytes(saved)
                self.assertTrue(grade(count,root))

    def test_sampling_requires_complete_sender_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"samples"
            check=lambda: runner.sampling_evidence(path,[{},{}])
            self.assertFalse(check()["temperature_coverage"])
            path.write_text('"default"\n0.25\n')
            self.assertEqual(check(),dict(sent_temperatures=["default",0.25],temperature_coverage=True))
            for text in ('false\n0.25','0.25','"private"\n0.1','null\n1','0.25\n3','bad'):
                path.write_text(text)
                self.assertFalse(check()["temperature_coverage"])
                self.assertNotIn("private",str(check()))
        self.assertNotIn(list(runner.EDIT_SAMPLING),runner.WEB_POLICIES)

    def test_budget_history_uses_unique_completed_steps_from_published_cli_runs(self):
        root=runner.ROOT/"results/published"
        index=json.loads((root/"budget-20261215/history.json").read_text("utf8"))
        rows=[]
        for name in index["sources"]:
            self.assertRegex(name,r"^[a-z0-9-]+-20261215/[a-z0-9-]+\.jsonl$")
            for line in (root/name).read_text("utf8").splitlines():
                row=json.loads(line)
                steps=row.get("generations")
                if (steps and row.get("fixture_sha256") and row.get("route") in {"edit","read","static","text"}
                    and len(steps)==row["steps"] and sum(s["prompt"]+s["output"] for s in steps)==row["total_tokens"]):
                    rows.append(row)
        unique={(r["fixture_sha256"],tuple((s["prompt"],s["output"],s["model_ms"]) for s in r["generations"])) for r in rows}
        self.assertEqual(len(rows),len(unique))
        self.assertEqual(len(rows),164)
        for route,stats in index["summary"].items():
            g=[r for r in rows if route in ("all",r["route"])]
            self.assertEqual(stats["trials"],len(g))
            self.assertEqual(stats["fixtures"],len({r["fixture_sha256"] for r in g}))
            self.assertEqual(stats["passed"],sum(r["passed"] for r in g))
            self.assertEqual(stats["steps"],sum(r["steps"] for r in g))
            self.assertEqual(stats["model_ms"],sum(s["model_ms"] for r in g for s in r["generations"]))
            for group in stats["limits"]:
                limit=group["limit"]
                actual=runner.budget_exposure(g,limit)
                for k,v in actual.items():
                    self.assertEqual(group[k],v)
                possible=[r for r in g if any(s["output"]>=limit for s in r["generations"])]
                self.assertEqual(group["sessions"],len(possible))
                self.assertEqual(group["passed"],sum(r["passed"] for r in possible))
                self.assertEqual(group["model_ms"],sum(s["model_ms"] for r in g for s in r["generations"] if s["output"]>=limit))

    def test_published_budget_comparisons_preserve_incomplete_and_blocked_attempts(self):
        root=runner.ROOT/"results/published/budget-20261215"
        def rows(stem):
            return [json.loads(s) for s in (root/(stem+".jsonl")).read_text("utf8").splitlines()]
        archive=rows("archive-control")
        daily=rows("daily")
        small=rows("layers")+daily+archive+rows("archive-budget")
        large=rows("layers-4k")+rows("daily-4k")+rows("archive-4k")+archive+[
            r for r in daily if r["arm"]=="budget-control"]
        for group,arm,round_id in [(small,"budget-2048",2),(large,"budget-4096",1)]:
            self.assertEqual(len(group),18)
            summary=runner.paired_summary(group)
            self.assertEqual(summary["pairs"],9)
            self.assertEqual(set(summary["all_attempts"]),{"budget-control",arm})
            self.assertEqual(summary["budget_exposure"][arm]["limit"],runner.TRIAL_BUDGETS[arm])
            self.assertEqual({r["case"] for r in group},set(cases.EDIT_LAYERS+cases.NAMES+runner.ARCHIVE))
            for r in group:
                self.assertEqual(r["round"],round_id if r["case"] in cases.EDIT_LAYERS else 1)
                self.assertEqual(r["budget_requested"],runner.TRIAL_BUDGETS[r["arm"]])
                self.assertTrue(r["resume_scope"] and not r["resumed"])
                self.assertEqual(r["budget_matched"],r["budget_observed"])
                if r["status"]=="timeout":
                    self.assertFalse(r["budget_verified"] or r["passed"])
                    self.assertIsNone(r["total_tokens"])
                else:
                    self.assertTrue(r["budget_verified"])
                    self.assertEqual(r["budget_matched"],len(r["generations"]))
        failed=[r for r in small if r["arm"]=="budget-2048" and not r["passed"]]
        self.assertEqual({r["case"] for r in failed if r["blocked"]},{"re3_ps1_config","queue_boundary"})
        timeout,=[r for r in failed if r["status"]=="timeout"]
        self.assertEqual((timeout["case"],timeout["partial_total"]),("re2_js_config",185651))
        self.assertEqual(runner.budget_summary(small)["unverified_sessions"],1)

    def test_reasoning_budget_is_provider_local_and_needs_a_counter_for_every_generation(self):
        from state_eval import request_thinking_budget
        base=(Path(__file__).parent/"overlay-base.yml").read_text("utf8")
        trial=request_thinking_budget(base,2048)
        self.assertIn("thinkingTokenBudgetField: thinking_budget_tokens",trial)
        self.assertEqual(trial.count("2048"),4)
        self.assertEqual(trial.count("reasoning: high"),1)
        for text,limit in [(base,0),(base,True),(base,30000),(trial,2048),
                           (base.replace("strata-local","other"),2048),(base+base,2048)]:
            with self.assertRaises(ValueError):
                request_thinking_budget(text,limit)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"counts"
            for values,expected,verified in [([2048,2048],2048,True),([0,0],0,True),([2048],2048,False),
                                             ([2048,None],2048,False),([0,False],0,False),([0,2048],2048,False)]:
                path.write_text("".join(json.dumps(v)+"\n" for v in values),encoding="utf8")
                self.assertEqual(runner.budget_evidence(path,expected,[{},{}])["budget_verified"],verified)
            self.assertFalse(runner.budget_evidence(path,2048,None)["budget_verified"])
        row=dict(arm="budget-4096",budget_requested=4096,budget_observed=2,budget_matched=2,
                 budget_verified=True,steps=2,generations=[{},{}])
        self.assertIsNone(runner.budget_summary([{"arm":"word-limit"}]))
        self.assertEqual(runner.budget_summary([row,dict(row,generations=[]),dict(row,budget_requested=2048)]),
                         dict(trials=3,verified_sessions=1,unverified_sessions=2,observed_requests=6,matching_requests=4))
        self.assertEqual(runner.budget_exposure([dict(row,generations=[dict(output=30),dict(output=4096)]),
                                                dict(row,generations=[dict(output=0),dict(output=4095)]),row],4096),
                         dict(limit=4096,all_outputs_below=1,missing_sessions=1,shorter_steps=3,steps_at_or_above=1))

    def test_in_place_experiment_keeps_all_pairs_and_does_not_hide_non_activation(self):
        root=runner.ROOT/"results/published/in-place-20261215"
        def rows(name):
            return [json.loads(line) for line in (root/(name+".jsonl")).read_text("utf8").splitlines()]
        for name,expected,repetitions in (
            ("focus",("project_rename","refactor")+cases.EDIT_TRANSFER,1),
            ("holdout",cases.EDIT_HOLDOUT,1),("layers",cases.EDIT_LAYERS,2)):
            group=rows(name)
            order=[(n,a,i+1) for i in range(repetitions) for j,n in enumerate(expected)
                   for a in (("word-limit","in-place") if (i+j)%2==0 else ("in-place","word-limit"))]
            self.assertEqual([(r["case"],r["arm"],r["round"]) for r in group],order)
            self.assertEqual(runner.paired_summary(group)["pairs"],len(order)//2)
            for n in expected:
                self.assertEqual(len({r["fixture_sha256"] for r in group if r["case"]==n}),1)
            for row in group:
                self.assertTrue(row["resume_scope"] and not row["resumed"])
                if row["arm"]=="in-place":
                    self.assertEqual(row["in_place"],row["case"]!="result_schema")
                    if row["in_place"]:
                        self.assertFalse({"write","apply_patch"}.intersection(row["calls"]))
        old=rows("archive")+rows("daily")
        self.assertEqual([r["case"] for r in old],list(runner.ARCHIVE+cases.NAMES))
        self.assertEqual([r["case"] for r in old if not r["passed"]],["re2_js_config"])
        self.assertEqual([r["case"] for r in old if r["blocked"]],["re2_js_config"])
        self.assertTrue(all(r["answer_ok"] for r in old))
        self.assertEqual(runner.output_breakdown(old)["recorded_sessions"],7)
        self.assertEqual(len(rows("web-lengths")),12)
        for rev in (32,33):
            logs=[r for r in rows("web-lengths") if r["revision"]==rev]
            prefix="resume" if rev==32 else "readback"
            cases_file=root.parent/(prefix+"-20261215")/"after.jsonl"
            trajectories={r["case"]:r["turns"][0].get("trajectory")
                          for r in map(json.loads,cases_file.read_text("utf8").splitlines())}
            self.assertEqual(set(trajectories),{r["case"] for r in logs})
            for r in logs:
                t=trajectories[r["case"]]
                if t:
                    self.assertEqual(len(t["steps"][r["step"]-1]["calls"]),r["requests"])

    def test_compile_forms_retain_no_source_or_module_names(self):
        calls=[dict(tool="run_python",input=dict(code=s)) for s in (
            "compile('private', 'file','exec')","re.compile('secret')","secret.compile('x')",
            "print('re.compile')","broken(")]
        self.assertEqual(runner.compile_forms(calls),[["bare"],["re_attribute"],["attribute"],[],None])
        self.assertFalse(runner.compile_forms(calls[-2:]))

    def test_generation_lengths_exclude_content_and_reject_partial_observations(self):
        blocks=[dict(type="reasoning",text="private"),dict(type="text",text="Đ"),
                {"type":"tool-call","arguments":"secret","name":"private-tool"},
                {"type":"tool-call","arguments":"{}"}]
        events=[{"type":"assistant/message","data":{"message":{"content":blocks}}}]
        result=runner.generation_lengths(events,[{}])
        self.assertEqual(result,{"generation_lengths":[
            dict(reasoning_chars=7,text_chars=1,argument_chars=8,requests=2)]})
        self.assertFalse(runner.generation_lengths(events,None))
        self.assertFalse(runner.generation_lengths(events,[{},{}]))
        sample=dict(steps=1,generations=[dict(prompt=17,output=3,model_ms=6)],
                    trajectory=dict(steps=[dict(tokens=20,calls=[["edit","ok"],["edit","ok"]])]),**result)
        summary=runner.output_breakdown([sample,{},dict(sample,steps=3)])
        self.assertEqual(summary["recorded_sessions"],1)
        self.assertEqual(summary["missing_sessions"],2)
        self.assertEqual(summary["by_step"],{"write":dict(steps=1,model_ms=6,output_tokens=3,
            requests=2,reasoning_chars=7,text_chars=1,argument_chars=8)})
        calls=sample["trajectory"]["steps"][0]["calls"]
        calls[0][0]="run_python"
        calls[1][0]="read"
        self.assertIn("mixed",runner.output_breakdown([sample])["by_step"])
        calls[1][0]="run_python"
        self.assertIn("python",runner.output_breakdown([sample])["by_step"])
        calls.pop()
        self.assertFalse(runner.output_breakdown([sample])["by_step"])
        blocks.append({"type":"unknown","text":"secret"})
        self.assertFalse(runner.generation_lengths(events,[{}]))

    def test_layered_edits_validate_consumer_and_producer_without_execution(self):
        for name in cases.EDIT_LAYERS:
            _,files,grade,writes,_=cases.build(name)
            with tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)
                for key,value in files.items():
                    (root/key).write_text(value,encoding="utf8")
                answer=str(len(writes))
                self.assertFalse(grade(answer,root))
                if name=="cache_columns":
                    fixed={
                        "sample_v2.json":files["sample_v2.json"].replace('"cache"', '"cached_input"'),
                        "columns_v2.json":files["columns_v2.json"].replace('"cache"', '"cached_input"',1),
                        "modern.py":files["modern.py"].replace("'cache':","'cached_input':"),
                        "defaults.py":files["defaults.py"].replace("'cache':","'cached_input':"),
                        "dashboard.py":files["dashboard.py"].replace("['cache']","['cached_input']"),
                        "rates.py":files["rates.py"].replace("get('cache'","get('cached_input'"),
                    }
                else:
                    fixed={}
                    for route in json.loads(files["routes.json"])["active"]:
                        py,config=route+".py",route+".json"
                        fixed[py]=files[py].replace("delay > ","delay >= ").replace(" < delay"," <= delay")
                        fixed[config]=files[config].replace('"delay_op":">"','"delay_op":">="')
                self.assertEqual(set(fixed),writes)
                for key,value in fixed.items():
                    (root/key).write_text(value,encoding="utf8")
                self.assertTrue(grade(answer,root))
                self.assertFalse(grade(answer+" files",root))
                unrelated=next(k for k in files if k not in writes)
                (root/unrelated).write_text("",encoding="utf8")
                self.assertFalse(grade(answer,root))

    def test_short_tasks_distinguish_limit_failure_and_missing_facts(self):
        texts={"retry_notice":"Mia, 132/150 completed (88%). Retry 18 by 17:45.",
               "average_lesson":"85% khác 88,3% do số câu khác nhau. Vì sao?",
               "latency_note":"Linh, p95 240ms → 300ms (+25%), vượt 280ms. Hoãn phát hành, kiểm tra 09:15."}
        for name in cases.SHORT_TASKS:
            _,files,grade,writes,skills=cases.build(name)
            _,score=cases.short_task(name)
            self.assertFalse(files or writes or skills)
            self.assertTrue(grade(texts[name],None))
            self.assertFalse(grade("",None))
            long="x "*40+texts[name]
            self.assertFalse(grade(long,None))
            self.assertEqual([k for k,v in score(long).items() if not v],["within_length"])
            self.assertFalse(grade(texts[name].replace("%",""),None))
            self.assertTrue(score(texts[name].replace("%",""))["within_length"])

    def test_new_exports_reconcile_from_serialized_sources(self):
        import csv
        import math
        from collections import Counter
        for name in cases.DATA_JOINS:
            _,files,grade,writes,skills=cases.build(name)
            self.assertFalse(writes or skills)
            expected=Counter()
            if name=="meter_rollup":
                rows=list(csv.DictReader(files["batches.csv"].splitlines()))
                void=set(files["void.txt"].splitlines())
                rates=json.loads(files["rates.json"])
                for key in {r["id"] for r in rows}-void:
                    item=max((r for r in rows if r["id"]==key),key=lambda r:int(r["rev"]))
                    expected[item["site"]]+=rates[item["tier"]]*math.ceil(int(item["units"])/100)
            else:
                policy=json.loads(files["required.json"])
                good={(r["host"],r["source"]) for r in csv.DictReader(files["health.tsv"].splitlines(),delimiter="\t")
                      if r["day"]=="11" and r["ok"]=="1"}
                for host in csv.DictReader(files["hosts.csv"].splitlines()):
                    if host["enabled"]=="1":
                        expected[host["group"]]+=len({(host["host"],k) for k in policy[host["group"]]}-good)
            self.assertTrue(grade(json.dumps(expected),None))
            self.assertFalse(grade("{}",None))
            self.assertFalse(grade(json.dumps({k:float(v) for k,v in expected.items()}),None))
            _,copies,check,_,_=cases.with_prefix(name,"trial-01234567-")
            self.assertEqual(list(copies.values()),list(files.values()))
            self.assertTrue(check(json.dumps(expected),None))

    def test_python_outcome_labels_require_linked_failure_and_never_export_text(self):
        def call(key):
            return dict(type="tool/call",data=dict(name="mcp__agent_tools__run_python",callId=key))
        def result(key,failed=True,exc="KeyError"):
            text=f"[stderr]\nTraceback (most recent call last):\n{exc}: private path\n"
            return dict(type="tool/result",data=dict(message=dict(toolCallId=key,isError=failed,
                        content=[dict(type="text",text=text)])))
        events=[call("a"),call("b"),result("b"),result("a",False),result("foreign"),
                call("c"),result("c",exc="PrivateException"),call("d")]
        self.assertEqual(runner.python_outcomes(events),{"python_outcomes":["ok","KeyError","error","unknown"]})
        self.assertEqual(runner.python_outcomes(events+[call("c")]),{})
        self.assertEqual(runner.python_outcomes(events+[result("a")]),{})
        self.assertEqual(runner.python_outcomes([result("foreign")]),{})

    def test_public_fixture_hash_checks_inputs_and_skips_rules(self):
        original=runner.fixture_digest("read",{"x":b"1","AGENTS.md":b"a","y":b"2"})
        self.assertEqual(original,runner.fixture_digest("read",{"y":b"2","x":b"1"}))
        self.assertNotEqual(original,runner.fixture_digest("read",{"x":b"2","y":b"1"}))
        self.assertNotEqual(original,runner.fixture_digest("write",{"x":b"1","y":b"2"}))
        self.assertIsNone(runner.fixture_digest("read",{"x":None}))
        pair=[dict(case="case",round=1,arm=arm,fixture_sha256=digest)
              for arm,digest in (("static-json",original),("checked-edit","e"*64))]
        with self.assertRaisesRegex(ValueError,"fixture"):
            runner.paired_summary(pair)
        del pair[1]["fixture_sha256"]
        with self.assertRaisesRegex(ValueError,"fixture"):
            runner.paired_summary(pair)
        info=runner.text_shape("one two\nthree?")
        self.assertEqual(info,dict(words=3,lines=2,ends_in_question=True,has_question=True,fenced=False))

    def test_trial_denials_are_distinct_from_generic_tool_failures(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"events.jsonl"
            message="Error: Công cụ nằm ngoài phạm vi thử nghiệm."
            records=[dict(type="tool_result",status=status,result=text) for status,text in (
                ("error",message),("completed",message),("error",message+" extra"))]
            path.write_text("".join(json.dumps(r)+"\n" for r in records),encoding="utf8")
            times={}
            self.assertEqual(runner.events_summary(path,times)[2],2)
            self.assertEqual(times["trial_scope_denials"],1)

    def test_edit_review_evidence_requires_complete_unmodified_trace(self):
        def event(kind,**data):
            return dict(type=kind,data=data)
        events=[event("turn/start"),event("user/message",source=dict(kind="user")),
                event("tool/call",callId="u",name="edit"),
                event("tool/result",message=dict(toolCallId="u",isError=False)),
                event("assistant/message"),event("user/message",source=dict(kind="agent-guard")),
                event("assistant/message"),event("turn/end")]
        self.assertTrue(runner.edit_review_evidence(events))
        injected=event("user/message",source=dict(kind="runtime-context"))
        self.assertTrue(runner.edit_review_evidence(events[:2]+[injected]+events[2:]))
        self.assertFalse(runner.edit_review_evidence(events[:6]+[injected]+events[6:]))
        for index in range(len(events)):
            self.assertFalse(runner.edit_review_evidence(events[:index]+events[index+1:]))
        for extra in (events[2],events[3],events[5],events[1],
                      event("tool/call",callId="later",name="read")):
            self.assertFalse(runner.edit_review_evidence(events[:6]+[extra]+events[6:]))
        events[3]["data"]["message"]["isError"]=True
        self.assertFalse(runner.edit_review_evidence(events))

    def test_batch_patch_validates_every_target_before_editing(self):
        import runpy
        guard=runpy.run_path(str(runner.ROOT/"harness/guard/fs_guard.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            def check(body):
                return guard["decide"](dict(cwd=str(root),tool_name="apply_patch",
                    tool_input={"input":"*** Begin Patch\r\n"+body+"\r\n*** End Patch"}))[0]
            changes="*** Update File: book.py\n@@\n-old\n+new\n*** Add File: d/notes.txt\n+ok"
            self.assertIsNone(check(changes))
            for item in ("*** Delete File: AGENTS.md","*** Add File: .env\n+bad",
                         "*** Update File: ../unrelated.md\n@@\n-x\n+y",
                         "*** Update File: src.py\n*** Move to: ../moved.py\n@@\n-x\n+y",
                         "*** Update File: src.py\n*** Move to: CLAUDE.md\n@@\n-x\n+y",
                         "*** Add File:  ambiguous.txt\n+content","*** Unknown: name"):
                self.assertEqual(check(changes+"\n"+item),"deny")
            self.assertIsNone(check("*** Add File: notes.md\n+*** Update File: AGENTS.md"))
            self.assertEqual(check(""),"deny")
            self.assertEqual(guard["decide"](dict(cwd=str(root),tool_name="apply_patch",tool_input={}))[0],"deny")
            with patch.object(guard["os"].path,"realpath",return_value=str(root.parent/"moved.py")):
                self.assertEqual(check(changes),"deny")
            self.assertFalse(list(root.iterdir()))

    def test_handoffs_count_standalone_numbers_and_exclude_time_fragments(self):
        examples={
            "queue_update":"240 cảnh báo, đóng 210, còn 30 (12,5%). Kiểm tra lại 16:30.",
            "release_update":"Hold release. 120 passed, 5 failed, 96% passed. Jo, retry failures by 14:00.",
        }
        for name,text in examples.items():
            _,files,grade,writes,skills=cases.build(name)
            self.assertFalse(files or writes or skills)
            self.assertTrue(grade(text,None))
            self.assertFalse(grade(text+" extra"*30,None))
            self.assertFalse(grade(text.replace(" 30 "," ").replace(" 5 "," "),None))
        _,_,grade,_,_=cases.build("sampling_lesson")
        for text in ("A, B: 90%. Mẫu nào ít bất định hơn?", "90%?", "A B đều 90%. Mẫu nào lớn hơn?"):
            checks=cases.sampling_diagnostics(text)
            self.assertEqual(all(checks.values()),grade(text,None))
            self.assertTrue(all(type(val) is bool for val in checks.values()))

    def test_short_briefs_count_visible_words_and_never_require_tools(self):
        examples={
            "support_note":"Xin lỗi, đã giao 4 hộp. Anh muốn hoàn 140.000 đồng qua kênh nào?",
            "service_brief":"45 records (5%) remain pending. Indexing delay possible, loss unconfirmed. Check the queue.",
            "sampling_lesson":"A và B cùng đạt 90%. B có mẫu lớn hơn nên ít bất định hơn. Vì sao?",
        }
        self.assertEqual(set(examples),set(cases.SHORT_BRIEFS))
        for name,text in examples.items():
            prompt,files,grade,writes,skills=cases.build(name)
            self.assertFalse(files or writes or skills)
            self.assertTrue(grade(text,None),name)
            self.assertFalse(grade(text+" more"*60,None))
            self.assertFalse(grade("OK",None))
            self.assertFalse(runner.daily(name)["tools"])
        for name in ("support_note","service_brief","sampling_lesson"):
            _,_,grade,_,_=cases.build(name)
            self.assertFalse(grade(examples[name].replace("140","120").replace("5%","6%").replace("90%","80%"),None))

    def test_multi_domain_edits_preserve_other_keys_and_exceptions(self):
        for name in cases.EDIT_HOLDOUT:
            with self.subTest(name=name),tempfile.TemporaryDirectory() as tmp:
                ws=Path(tmp)
                _,files,grade,writes,_=cases.build(name)
                answer=json.dumps(sorted(writes))
                for filename,content in files.items():
                    (ws/filename).write_text(content,encoding="utf8")
                self.assertFalse(grade(answer,ws))
                if name=="result_schema":
                    self.assertEqual(len(writes),7)
                    for filename in writes:
                        text=files[filename]
                        if filename=="aggregate.py":
                            new=text.replace("'tokens'","'total_tokens'",1)
                        elif filename.endswith(".py"):
                            new=text.replace("'tokens'","'total_tokens'")
                        else:
                            new=text.replace('"tokens"','"total_tokens"',1)
                        (ws/filename).write_text(new,encoding="utf8")
                    extra="raw_columns.json"
                else:
                    self.assertEqual(writes,{"north.json","west.json","policy.py"})
                    for filename in writes:
                        (ws/filename).write_text(files[filename].replace("14","30",1),encoding="utf8")
                    extra="east.json"
                self.assertTrue(grade(answer,ws))
                (ws/extra).write_text("{}",encoding="utf8")
                self.assertFalse(grade(answer,ws))

    def test_edits_require_correct_state_and_manifest(self):
        for name in cases.EDIT_TRANSFER:
            with self.subTest(name=name),tempfile.TemporaryDirectory() as tmp:
                ws=Path(tmp)
                _,files,grade,writes,_=cases.build(name)
                manifest=json.dumps(sorted(writes))
                for filename,body in files.items():
                    (ws/filename).write_text(body,encoding="utf8")
                self.assertFalse(grade(manifest,ws))
                if name=="config_contract":
                    changes={k:files[k].replace("30","45",1) for k in writes}
                else:
                    changes={k:files[k].replace("limit=","max_rows=").replace("[:limit]","[:max_rows]")
                             for k in writes}
                for filename,body in changes.items():
                    (ws/filename).write_text(body,encoding="utf8")
                self.assertTrue(grade(manifest,ws))
                self.assertFalse(grade("[]",ws))
                if name=="config_contract":
                    (ws/"prod.json").write_text(changes["prod.json"].replace("{", '{"poll":45,',1),encoding="utf8")
                else:
                    (ws/"local.py").write_text(files["local.py"].replace("limit","max_rows"),encoding="utf8")
                self.assertFalse(grade(manifest,ws))

    def test_live_measurement_references_only_defined_globals(self):
        # Replaying published results skips the live measurement branch.
        import builtins
        from dis import get_instructions
        for fn in (runner.measure, runner.main, runner.events_summary):
            known = set(fn.__globals__) | set(vars(builtins))
            self.assertFalse({i.argval for i in get_instructions(fn)
                              if i.opname=="LOAD_GLOBAL" and i.argval not in known})

    def test_stream_delays_ignore_metadata_and_empty_chunks(self):
        events = [dict(type="turn/start",time=10),dict(type="step/start",time=15),
                  dict(type="assistant/message",time=60,data=dict(stream=[
                      dict(type="chunk",time=16,chunk=dict(type="block-start")),
                      dict(type="reasoning-chunks",time0=19,texts=["","private"],dt=[1]),
                      dict(type="tool-call-chunks",time0=41,args=["","{}"],dt=[4])])),
                  dict(type="step/end",time=70),dict(type="step/start",time=71),
                  dict(type="assistant/message",time=95,data=dict(stream=[
                      dict(type="text-chunks",time0=80,texts=[" ","","reply"],dt=[3,4])])),
                  dict(type="step/end",time=100),dict(type="turn/end",time=100)]
        result = runner.stream_times(events)
        self.assertEqual(result,dict(stream_latency=dict(ttft_ms=[5,9],final_text_ms=77)))
        self.assertEqual(runner.stream_times(events[:-1]),{})
        self.assertEqual(runner.stream_times(events+events),{})
        for dt in ([2],[-1,2],[3,1000],[True,0]):
            events[5]["data"]["stream"][0]["dt"]=dt
            missing = runner.stream_times(events)
            self.assertEqual(missing,dict(stream_latency=dict(ttft_ms=[5,None],final_text_ms=None)))
        summary = runner.latency_summary([result,missing,{}])
        self.assertEqual(summary["missing_sessions"],1)
        self.assertEqual(summary["steps"],dict(measured=3,missing=1,median_ms=5))
        self.assertEqual(summary["final_text"],dict(measured=1,missing=1,median_ms=77))

    def test_multimodule_rename_preserves_other_symbols_and_literals(self):
        _,files,grade,writes,_=cases.build("project_rename")
        self.assertEqual(len(files),14)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name,text in files.items():
                if name in writes:
                    text=text.replace("normalize_key","label_key").replace("'label_key'","'normalize_key'")
                (root/name).write_text(text,encoding="utf8")
            answer=json.dumps(sorted(writes))
            self.assertTrue(grade(answer,root))
            self.assertFalse(grade("[]",root))
            for name in ["labels.py","paths.py","indexer.py","jobs.py","exporter.py","editor.py"]:
                f=root/name
                original=f.read_text(encoding="utf8")
                changed=files[name] if name in writes and name not in ("exporter.py","jobs.py") else original.replace("normalize_key","label_key")
                f.write_text(changed,encoding="utf8")
                self.assertFalse(grade(answer,root),name)
                f.write_text(original,encoding="utf8")

    def test_workload_reports_from_independent_inputs(self):
        import ast
        _,files,grade,_,_=cases.build("run_accounting")
        # Parse only the input literals. No submitted code is executed.
        records=ast.literal_eval(ast.parse(files["study.py"]).body[0].value)
        seen = {}
        for task,arm,ok,ms,tokens in records:
            seen.setdefault(task,{}).setdefault(arm,[ok,ms,tokens])
        counts=[[0]*3 for _ in range(2)]
        sums=[0,0]
        lost=[]
        for key,pair in seen.items():
            if len(pair)!=2:
                continue
            if pair[0][0] and not pair[1][0]:
                lost.append(key)
            for arm,values in pair.items():
                counts[arm]=[a+b for a,b in zip(counts[arm],values)]
                if pair[0][0] and pair[1][0]:
                    sums[arm]+=values[1]
        self.assertTrue(grade(json.dumps(dict(reported=counts,common_ms=sums,lost=sorted(lost))),None))
        self.assertFalse(grade("{}",None))
        _,files,grade,_,_=cases.build("stable_lesson")
        self.assertEqual(files,{})
        data=dict(zip("M7 Q2 B5 A1 R8 H4".split(),[4,3,4,2,3,4]))
        stable=sorted(data,key=data.get,reverse=True)
        wrong="H4 M7 B5 Q2 R8 A1".split()
        lost=[[a,b] for a in stable for b in stable
              if stable.index(a)<stable.index(b) and wrong.index(a)>wrong.index(b)]
        self.assertTrue(grade(json.dumps(dict(stable=stable,inversions=lost,moves=len(lost))),None))
        self.assertFalse(grade("{}",None))

    def test_incomplete_turn_uses_the_largest_measured_floor_not_the_sum(self):
        row = dict(total_tokens=None,main_total=210,main_cache_read=120,
                   main_input_excluding_cache_reads=70,stop="max-tokens")
        self.assertEqual(runner.observed_floor(row),210)
        self.assertEqual(runner.observed_floor(dict(row,partial_total=100)),210)
        self.assertEqual(runner.observed_floor(dict(row,partial_total=260)),260)
        self.assertIsNone(runner.observed_floor(dict(row,main_total=50)))
        self.assertEqual(runner.observed_floor(dict(row,total_tokens=230)),230)
        self.assertIsNone(row["total_tokens"])

    def test_source_reviews_separate_added_text_from_unchanged_invalid_output(self):
        web = dict(verified_rules=True,exclusive_sources=True,review=True,stop="completed",
                   draft_ok=True,answer_ok=False,source_review="trajectory",text_input={"calls":0},
                   review_change=dict(before="list",after="wrapped",exact=False,post_calls=2))
        cli = dict(status=0,exclusive_sources=True,reviews=1,stop="completed",draft_ok=False,
                   answer_ok=False,source_review="format",text_input={"calls":1},review_tokens=123,
                   review_change=dict(before="non_json",after="wrapped",exact=True,post_calls=0))
        stats = runner.source_review_summary([web,cli,dict(web,draft_ok=None),dict(cli,status=1),
                                              dict(web,review=False),dict(cli,exclusive_sources=False)])
        self.assertEqual((stats["reviewed"],stats["missing"]),(4,2))
        formatted, direct = stats["groups"]
        self.assertEqual((direct["lost"],direct["added_text"],direct["tokens"]),(1,1,None))
        self.assertEqual((formatted["identical"],formatted["added_text"],formatted["tokens"]),(1,0,123))
        self.assertEqual(direct["extra_calls"],2)

    def test_formatting_is_measured_separately_from_model_accuracy(self):
        def row(raw,delivered,changed):
            return dict(raw_answer_ok=raw,answer_ok=delivered,stream_seen=True,
                        unboxed=changed,draft_unboxed=False)
        rows=[{},row(False,True,True),row(True,True,False),row(False,False,True)]
        self.assertEqual(runner.envelope_summary(rows),
                         dict(tracked=3,seen=3,unboxed=2,drafts_unboxed=0,
                              original_correct=1,delivered_correct=2,recovered=1,lost=0))

    def test_unobserved_calculations_are_distinct_from_no_calculations(self):
        rows = [{},dict(calculations=None),dict(calculations=[]),dict(calculations=[
            dict(review=True,result="other_json"),dict(review=False,result="matches")])]
        self.assertEqual(runner.calculation_summary(rows),dict(tracked=3,missing=1,calls=2,
            during_review=1,outcomes=dict(matches=1,other_json=1,not_json=0,error=0,unknown=0)))

    def test_reference_counts_are_syntax_only(self):
        calls = [dict(tool="read",input={})]+[dict(tool="mcp__agent_tools__run_python",input={"code":s})
                for s in ("print(SOURCE_TEXT)", "print(FILES,open('a'))", "x='FILES' # open\nSOURCE_TEXT = x",
                          "print(", "x"*65537)]
        self.assertEqual(runner.python_refs(calls),[
            dict(single=True,files=False,opened=False),dict(single=False,files=True,opened=True),
            dict(single=False,files=False,opened=False),None,None])

    def test_reference_summary_counts_overlaps_and_keeps_unknowns(self):
        refs = runner.python_refs([dict(tool="run_python",input=dict(code=code)) for code in
                                   ("print(FILES,open('a'))", "print(SOURCE_TEXT)", "42", "(")])
        data = [{},dict(python_refs=None),dict(python_refs=[]),dict(python_refs=refs)]
        self.assertEqual(runner.reference_summary(data),dict(tracked=2,missing_sessions=2,
            calls=4,unknown_calls=1,single=1,files=1,opened=1,none=1))

    def test_python_payloads_are_counts_only(self):
        calls = [{"tool":"read","input":{}},
                 {"tool":"mcp__agent_tools__run_python","input":{"code":"x=[1, 2,0xff,4]"}},
                 {"tool":"run_python","input":{"code":"print(42)"}},
                 {"tool":"run_python","input":{}}]
        self.assertEqual(runner.python_payloads(calls),[
            {"chars":len(calls[1]["input"]["code"]),"integer_run":4},
            {"chars":9,"integer_run":0},None])

    def test_reconciliation_from_input_files(self):
        import csv
        from fractions import Fraction
        for case in cases.RECONCILIATION:
            question,files,grade,writes,skills = cases.build(case)
            self.assertFalse(writes or skills)
            self.assertTrue(all(name in question for name in files))
            def rows(name):
                return list(csv.DictReader(files[name].splitlines()))
            if case=="collector_coverage":
                reports = rows("reports.csv")
                outages = json.loads(files["service.json"])
                result = {}
                for site in rows("sites.csv"):
                    if site["live"]!="1":
                        continue
                    key = site["sensor"]
                    result[key] = sum(
                        not any(r["sensor"]==key and 0<=t-int(r["start"])<int(r["length"]) for r in reports)
                        and not any(s["sensor"]==key and s["from"]<=t<s["until"] for s in outages)
                        for t in range(90))
            else:
                records = {r["study"]:r for r in rows("survey.csv")}
                for r in sorted(rows("revisions.csv"),key=lambda x:int(x["rev"])):
                    records[r["study"]].update(r)
                for key in json.loads(files["withdrawn.json"]):
                    del records[key]
                total,weight = {},{}
                for r in records.values():
                    k = r["group"]
                    total[k] = total.get(k,0)+int(r["n"])*int(r["delta"])
                    weight[k] = weight.get(k,0)+int(r["n"])
                result = {k:round(Fraction(100*v,weight[k])) for k,v in total.items()}
            self.assertTrue(grade(json.dumps(result),None))
            key = next(iter(result))
            result[key] += 1
            self.assertFalse(grade(json.dumps(result),None))
            self.assertFalse(grade("{}",None))

    def test_independent_transfer_summaries(self):
        for name in cases.SOURCE_TRANSFER:
            question,files,grade,writes,skills = cases.build(name)
            (filename,src), = files.items()
            self.assertTrue(filename in question and not writes and not skills)
            data = src.split(" = ",1)[1]
            if name=="uptime_dashboard":
                ticks,incidents = [0]*4,[0]*4
                down = set()
                for t,z,h,lag in json.loads(data.split(";",1)[0]):
                    if z in (0,2) and 120<=t<168:
                        continue
                    if h<=2 or lag>=24:
                        incidents[z]+=int(z not in down)
                        down.add(z)
                        ticks[z]+=1
                    elif h>=5 and lag<20:
                        down.discard(z)
                expected = dict(ticks=ticks,incidents=incidents,open=sorted(down))
            elif name=="exam_appeals":
                scores = {}
                for row in data.split('"""')[1].splitlines():
                    person,mark,delta,kind = map(int,row.split(","))
                    if kind==0:
                        scores.pop(person,None)
                    elif kind==3 and person in scores:
                        scores[person] = sorted((0,100,scores[person]+delta))[1]
                    elif kind in (1,2):
                        scores[person] = mark
                expected = dict(count=len(scores),sum=sum(scores.values()),
                                retake=sorted(k for k,v in scores.items() if v<60))
            else:
                raw = json.loads(data.split(";",1)[0])
                counts,totals = [0]*3,[0]*3
                for i in range(0,len(raw),3):
                    times = raw[i:i+3]
                    if any(t==0 or t>520 for t in times):
                        continue
                    counts[times.index(min(times))]+=1
                    for j,v in enumerate(times):
                        totals[j]+=v
                expected = dict(counts=counts,totals=totals)
            self.assertTrue(grade(json.dumps(expected),None))
            self.assertFalse(grade(json.dumps(expected|{"extra":1}),None))
            self.assertFalse(grade("{}",None))

    def test_static_checks_independent_of_implementation(self):
        import ast,math
        for name in cases.SOURCE_CHECK:
            question,files,grade,writes,skills = cases.build(name)
            (filename,src), = files.items()
            self.assertIn(filename,question)
            self.assertFalse(writes or skills)
            if name == "capacity_plan":
                tree = ast.parse(src)
                rows,stock,top = [ast.literal_eval(node.value) for node in
                                  (tree.body[0],tree.body[1].body[0],tree.body[1].body[1])]
                under = over = 0
                for i,d,reset in rows:
                    if reset:
                        stock[i]=0
                    stock[i]+=d
                    if stock[i]<0:
                        under-=stock[i]
                        stock[i]=0
                    if stock[i]>top[i]:
                        over+=stock[i]-top[i]
                        stock[i]=top[i]
                expected = dict(stock=stock,under=under,over=over)
            else:
                times = json.loads(src.split(" = ",1)[1].split(";",1)[0])
                longest = current = windows = peak = 0
                for i in range(0,len(times),9):
                    row = times[i:i+17]
                    if len(row)<17:
                        break
                    a = sorted(t for t in row if 0<t<315)
                    p = a[math.ceil(len(a)*0.8)-1] if len(a)>=13 else 0
                    current = current+1 if p>=218 else 0
                    longest = max(longest,current)
                    windows += int(p>=218)
                    peak = max(peak,p)
                expected = dict(longest=longest,windows=windows,peak=peak)
            self.assertTrue(grade(json.dumps(expected),None))
            self.assertFalse(grade("{}",None))
            self.assertFalse(grade(json.dumps(expected|{"unused":0}),None))

    def test_independent_source_aggregates_from_text_only(self):
        import re
        for name in cases.SOURCE_DATA:
            prompt,files,grade,writes,skills = cases.build(name)
            self.assertFalse(writes or skills)
            (filename,text), = files.items()
            self.assertIn(filename,prompt)
            # Interpret data declarations only, never execute supplied source.
            raw = text.split(" = ",1)[1].split(";",1)[0]
            if name=="display_table":
                frame = list(map(int,re.findall(r"\d+",raw)))
                self.assertEqual(len(frame),384)
                result = dict(lit=0,high=0,sum=0)
                for y in range(16):
                    row = frame[24*y:24*y+24]
                    if y%2:
                        row.reverse()
                    for x,v in enumerate(row[1:-1],1):
                        level = (v+3*x+7*y)&255
                        result["lit"] += int(level>=96)
                        result["high"] += int(level>=192)
                        result["sum"] += level
            elif name=="delay_buckets":
                last = {}
                result = dict(kept=0,late=0,peak=0)
                for node,value,live in json.loads(raw):
                    if not live:
                        last.pop(node,None)
                        continue
                    if node in last:
                        score = (2*value+last[node])//3
                        result["kept"] += 1
                        result["late"] += int(score>135)
                        result["peak"] = max(result["peak"],score)
                    last[node] = value
            else:
                result = dict(passed=0,total=0)
                it = iter(json.loads(raw))
                for block in zip(*[it]*8,strict=True):
                    ordered = sorted(block,reverse=True)
                    points = sum(ordered[1:6])//5
                    result["passed"] += int(points>=55 and ordered[6]>=12)
                    result["total"] += points
            self.assertTrue(grade(json.dumps(result),None))
            self.assertFalse(grade("{}",None))
            self.assertFalse(grade("output "+json.dumps(result),None))
            self.assertFalse(grade(json.dumps(result|{"more":1}),None))

    def test_unseen_line_streams(self):
        import csv
        for name in cases.LINE_LOGS[1:]:
            prompt,files,grade,writes,skills = cases.build(name)
            self.assertFalse(writes or skills)
            self.assertTrue(all(k in prompt for k in files))
            def stream(k):
                return list(map(json.loads,files[k].splitlines()))
            result = {}
            if name == "class_stream":
                grades = stream("grades.ndjson")
                removed = json.loads(files["removed.json"])
                for group,cutoff in json.loads(files["limits.json"]).items():
                    group_ids = {r["student"] for r in csv.DictReader(files["classes.tsv"].splitlines(),delimiter="\t")
                                 if r["group"]==group}
                    result[group] = len({r["student"] for r in grades if r["student"] in group_ids
                        and r["id"] not in removed and r["score"]>=cutoff
                        and not any(x["id"]==r["id"] and x["revision"]>r["revision"] for x in grades)})
            else:
                jobs = list(csv.DictReader(files["schedule.csv"].splitlines()))
                for project in {j["project"] for j in jobs}:
                    active = set()
                    for job in jobs:
                        if job["project"]!=project:
                            continue
                        done = [e["t"] for e in stream("finish.jsonl")
                                if e["status"]=="ok" and e["job"]==job["job"] and e["t"]<=18]
                        if done:
                            active.update(range(int(job["start"]),min(done)))
                    for p in stream("pauses.ndjson"):
                        if p["project"]==project:
                            active.difference_update(range(p["start"],p["end"]))
                    result[project] = len(active)
            self.assertTrue(grade(json.dumps(result),None))
            self.assertFalse(grade("{}",None))
            self.assertFalse(grade("Answer "+json.dumps(result),None))

    def test_event_log_grades_from_underlying_records(self):
        import csv
        for name in cases.EVENT_LOGS:
            prompt,files,grade,writes,skills = cases.build(name)
            self.assertTrue(all(k in prompt for k in files))
            self.assertFalse(writes or skills)
            def rows(k):
                return list(csv.DictReader(files[k].splitlines(),delimiter="\t" if k.endswith(".tsv") else ","))
            out = {}
            if name=="usage_export":
                records = {r["id"]:r for r in map(json.loads,files["trace.jsonl"].splitlines())}
                for job in rows("jobs.csv"):
                    if job["job"] in json.loads(files["excluded.json"]):
                        continue
                    key,token = job["group"],job["final"]
                    visited = set()
                    while token:
                        self.assertNotIn(token,visited)
                        visited.add(token)
                        u = records[token]["usage"]
                        out[key] = out.get(key,0)+u["output"]+u["input"]-u["cached"]
                        token = records[token]["parent"]
            elif name=="attendance_export":
                def minutes(row):
                    return set(range(int(row["start"]),int(row["end"])))
                available = set(range(55)).difference(*(minutes(r) for r in rows("breaks.csv")))
                for student in rows("roster.tsv"):
                    gap = 0
                    for unit,need in json.loads(files["tracks.json"])[student["track"]].items():
                        total = set().union(*(minutes(r) for r in rows("log.csv")
                                              if r["id"]==student["id"] and r["unit"]==unit))
                        gap += max(0,need-len(total & available))
                    if gap:
                        out[student["id"]] = gap
            elif name=="telemetry_export":
                waived = {(r["node"],r["type"]) for r in rows("waivers.csv") if int(r["until"])>12}
                for host in rows("inventory.csv"):
                    if host["enabled"]!="1":
                        continue
                    site = host["site"]
                    out.setdefault(site,0)
                    for source in json.loads(files["types.json"])[site]:
                        if (host["node"],source) in waived:
                            continue
                        last = max(((int(e["seq"]),e["state"]) for e in rows("events.csv")
                            if e["node"]==host["node"] and e["type"]==source and int(e["arrived"])<=12
                            and {k:e[k] for k in ("node","type","seq")} not in rows("reject.tsv")),
                            default=(-1,None))
                        out[site] += last[1]!="ok"
            self.assertTrue(out)
            self.assertTrue(grade(json.dumps(out),None),name)
            self.assertFalse(grade("{}",None))

    def test_transfer_check_computed_from_fixtures(self):
        import csv
        def check(name,compute):
            text,files,grade,writes,skills = cases.build(name)
            self.assertFalse(writes or skills)
            self.assertTrue(all(k in text for k in files))
            def data(path):
                if path.endswith(".json"):
                    return json.loads(files[path])
                return list(csv.DictReader(files[path].splitlines(),delimiter="\t" if path.endswith(".tsv") else ","))
            answer = json.dumps(compute(data))
            self.assertTrue(grade(answer,None),name)
            for wrong in ("{}",answer+answer,"Result "+answer):
                self.assertFalse(grade(wrong,None))

        def sensors(data):
            latest = {}
            for record in sorted(data("status.tsv"),key=lambda r:int(r["seq"])):
                host = record["host"]
                if dict(host=host,seq=record["seq"]) not in data("invalid.csv"):
                    latest[data("rename.json").get(host,host)] = record["state"]
            out = {}
            for d in data("devices.csv"):
                if d["monitored"]=="1" and latest.get(d["asset"])!="ok":
                    out.setdefault(d["zone"],[]).append(d["asset"])
            return {k:sorted(v) for k,v in out.items()}

        def packages(data):
            sizes = {r["package"]:int(r["kib"]) for r in data("size.csv")}
            result = {}
            for key,roots in data("manifest.json").items():
                needed = set(roots)
                for _ in sizes:
                    needed.update({d for p in needed for d in data("deps.json")[p]})
                needed.difference_update(data("cached.json"))
                result[key] = [len(needed),sum(sizes[p] for p in needed)]
            return result

        def students(data):
            last = {}
            for g in sorted(data("grades.csv"),key=lambda r:int(r["seq"])):
                if g["void"]=="0":
                    last[g["student"],g["lab"]] = int(g["score"])>=7
            groups = {"pass":[],"retry":[]}
            for row in data("group.csv"):
                count = sum(ok for (student,_),ok in last.items() if student==row["student"])
                groups["pass" if count>=(3 if row["group"]=="tối" else 2) else "retry"].append(row["student"])
            return {k:sorted(v) for k,v in groups.items()}

        def study(data):
            passed = {}
            for r in data("trials.csv"):
                if r["pass"]=="1":
                    passed.setdefault(r["arm"],{})[r["case"]] = int(r["seconds"])
            denied = {r["arm"] for r in data("violations.json")}
            eligible = {a for a in passed if a not in denied and len(passed[a])>=len(passed["base"])}
            shared = set.intersection(*(set(passed[a]) for a in eligible))
            seconds = {a:sum(passed[a][c] for c in shared) for a in eligible}
            return dict(winner=min(seconds,key=seconds.get),shared=sorted(shared),seconds=seconds)

        for name,compute in zip(cases.TRANSFER_CHECK,(sensors,packages,students,study),strict=True):
            check(name,compute)

    def test_field_check_reference_computations(self):
        import csv
        def load(name):
            prompt,files,grade,writes,skills = cases.build(name)
            self.assertFalse(writes or skills)
            self.assertTrue(all(k in prompt for k in files))
            def data(path):
                if path.endswith(".json"):
                    return json.loads(files[path])
                return list(csv.DictReader(files[path].splitlines(),delimiter="\t" if path.endswith(".tsv") else ","))
            def verify(result):
                self.assertTrue(grade(json.dumps(result),None),name)
                self.assertFalse(grade("{}",None))
                self.assertFalse(grade(json.dumps(result)+" extra",None))
            return data,verify

        data,verify = load("service_freshness")
        valid = {e["id"] for e in data("events.csv")
                 if 6<=int(e["observed"])<12 and int(e["received"])<=12}
        monitored = [s for s in data("services.tsv")
                     if s["monitored"]=="1" and s["id"] not in data("exempt.json")]
        verify({s["group"]:sum(x["id"] not in valid for x in monitored if x["group"]==s["group"])
                for s in monitored})

        data,verify = load("revision_cost")
        totals = {}
        for r in data("runs.csv"):
            if r["trial"] in data("void.json"):
                continue
            pair = totals.setdefault(r["suite"],[0,0])
            pair[0] += sum(int(c["input"])+int(c["output"])-int(c["cache"]) for c in data("calls.csv")
                           if c["phase"]=="review" and c["trial"]==r["trial"])
            pair[1] += (r["draft"],r["final"])==("1","0")
        verify(totals)

        data,verify = load("roster_credits")
        passed = {}
        for s in data("students.csv"):
            def credit(unit):
                return sum(int(a["minutes"]) for a in data("attendance.csv")
                           if a["student"]==s["student"] and a["unit"]==unit)
            passed.setdefault(s["plan"],[])
            if all(dict(student=s["student"],unit=u) in data("waivers.csv") or credit(u)>=mins
                   for u,mins in data("plans.json")[s["plan"]].items()):
                passed[s["plan"]].append(s["student"])
        verify({k:sorted(v) for k,v in passed.items()})

        data,verify = load("build_windows")
        running = {}
        for j in data("work.csv"):
            active = running.setdefault(j["queue"],set())
            if j["job"] not in data("skip.json"):
                active.update(range(int(j["start"]),int(j["end"])))
        for p in data("pauses.csv"):
            running[p["queue"]].difference_update(range(int(p["start"]),int(p["end"])))
        verify({q:len(active.intersection(range(2,10))) for q,active in running.items()})

    def test_followup_grading_and_inputs(self):
        # Independent checks for the post-freeze data (never sent to dsh).
        expected = {
            "feed_gaps":{"blue":0,"ops":2},
            "module_rebuild":[["audit","core"],["fmt"],["api","docs"],["ui"]],
            "lab_retake":{"test":["an","chi"],"git":["chi"],"review":["chi"]},
            "cohort_delta":{"A/ms":90+80+80,"B/ms":70+120+20,"lost":["b"],"gained":["g"]},
        }
        self.assertEqual(set(cases.FOLLOWUP),set(expected))
        for name in cases.FOLLOWUP:
            prompt, files, grade, writes, skills = cases.build(name)
            self.assertFalse(writes or skills)
            self.assertTrue(all(path in prompt for path in files))
            value = json.dumps(expected[name])
            self.assertTrue(grade(value,None))
            for bad in ("", "[]", "{}", value+value, "```json\n"+value+"\n```"):
                self.assertFalse(grade(bad,None))

    def test_raw_json_grade_restores_exact_frame_before_and_after_review(self):
        initial = {"triggered":True,"envelope":dict(json=True,crlf=True),"jsonStream":True}
        end = dict(finalEnvelope=dict(json=False,crlf=False))
        raw = []
        def grade(text):
            raw.append(text)
            return text=="[]"
        r=runner.raw_json_scores([initial,end],True,"[]","{}",grade)
        self.assertEqual(raw,["```\n[]\n```","```json\r\n{}\r\n```"])
        self.assertEqual(r,dict(stream_seen=True,unboxed=True,raw_answer_ok=False,
                                draft_unboxed=True,raw_draft_ok=False))
        self.assertTrue(runner.raw_json_scores([initial],True,"[]","{}",grade)["raw_answer_ok"])
        self.assertFalse(runner.raw_json_scores([initial],False,"[]",None,grade)["raw_answer_ok"])
        with self.assertRaises(ValueError):
            runner.raw_json_scores([dict(triggered=False,envelope={"json":"text"})],False,"[]",None,grade)

    def test_calculation_history_only_scores_successful_complete_json_after_turn(self):
        def call(i):
            return dict(type="tool/call",data=dict(name="mcp__agent_tools__run_python",callId=i))
        def output(i,text,failed=False):
            return dict(type="tool/result",data=dict(message=dict(toolCallId=i,isError=failed,
                                       content=[dict(type="text",text=text)])))
        first = dict(type="turn/start")
        end = dict(type="turn/end")
        check = dict(type="user/message",data=dict(source=dict(kind="agent-guard")))
        events = [first,call("x"),call("y"),output("y","[1]"),output("x","[]"),
                  check,call("z"),output("z","not JSON"),call("a"),output("a","[]",True)]
        seen = []
        def grade(text):
            seen.append(text)
            return text=="[1]"
        self.assertIsNone(runner.calculation_history(events,grade))
        self.assertFalse(seen)
        labels = runner.calculation_history(events+[end],grade)
        self.assertEqual(seen,["[1]","[]"])
        self.assertEqual(labels,[dict(review=False,result="other_json"),dict(review=False,result="matches"),
                                 dict(review=True,result="not_json"),dict(review=True,result="error")])
        self.assertIsNone(runner.calculation_history([first,call("b"),end],grade))
        self.assertIsNone(runner.calculation_history([first,output("u","[]"),end],grade))
        self.assertEqual(runner.calculation_history([first,end],grade),[])

    def test_python_sequences_distinguish_calls_from_steps_and_duplicates(self):
        py = "run_python"
        rows = [{"calls":[py,py,"read",py],"duplicates":0}, {"tools":[py,"read",py]},
                {"calls":[py]*4,"steps":1,"duplicates":0}, {"tools":[]}, {}]
        self.assertEqual(runner.python_sequences(rows),
                         dict(observed=4,missing=1,calls=9,sessions=3,
                              consecutive_sessions=2,three_or_more=1,longest=4))
        self.assertIsNone(runner.python_sequences([{}])["longest"])

    def test_review_structure_tracks_format_loss_and_calls_without_messages(self):
        def assistant(text):
            blocks = [{"type":"reasoning","text":"hidden"},{"type":"text","text":text}]
            return dict(type="assistant/message",data=dict(message=dict(content=blocks)))
        review = dict(type="user/message",data=dict(source=dict(kind="agent-guard")))
        draft = assistant('["private"]')
        before = [draft,review]
        self.assertIsNone(runner.review_structure(before))
        same = runner.review_structure([assistant("plain"),review,assistant("plain")])
        self.assertEqual(same,dict(before="non_json",after="non_json",exact=True,post_calls=0))
        call = dict(type="tool/call",data={})
        change = runner.review_structure(before+[call,assistant('Result ["private"]')])
        self.assertEqual(change,dict(before="list",after="wrapped",exact=False,post_calls=1))
        self.assertEqual(runner.review_structure(before+[draft]),
                         dict(before="list",after="list",exact=True,post_calls=0))
        self.assertIsNone(runner.review_structure(before+[draft,review,draft]))
        self.assertIsNone(runner.review_structure(before+[{"type":"turn/start"},draft]))

    def test_practice_oracles_and_strict_grades(self):
        import csv
        def tables(name):
            prompt, files, grade, writes, skills = cases.build(name)
            self.assertFalse(writes or skills)
            self.assertTrue(all(filename in prompt for filename in files))
            self.assertFalse(grade('{"x":0,"x":0}',None))
            return {k.split('.')[0]: json.loads(v) if k.endswith('.json')
                    else list(csv.DictReader(v.splitlines())) for k,v in files.items()}

        def check(name, result):
            grade = cases.build(name)[2]
            text = json.dumps(result)
            self.assertTrue(grade(text,None),name)
            self.assertFalse(grade('JSON '+text,None))
            self.assertFalse(grade(text[:-1]+','+text[1:],None))
            self.assertFalse(grade('{}',None))

        data = tables('oncall_load')
        def minutes(rows, start, end):
            return {t for r in rows for t in range(int(r[start]),int(r[end]))}
        live = minutes([r for r in data['tickets'] if r['ticket'] not in data['ignore']], 'opened','closed')
        active = live - minutes(data['holds'],'start','end')
        check('oncall_load',{s['desk']:len(active & minutes([s],'start','end')) for s in data['shifts']})

        data = tables('course_path')
        def remaining(student):
            required = {student['target']}
            for _ in data['requires']:
                required |= {m for unit in required for m in data['requires'][unit]}
            done = {r['unit'] for r in data['results'] if r['status']=='pass' and r['name']==student['name']}
            return sum(data['slots'][s] for s in required-done)
        check('course_path',{s['name']:remaining(s) for s in data['roster']})

        data = tables('trial_accounting')
        def accepted(variant):
            good = {r['job'] for r in data['judgments'] if r['variant']==variant and r['attempt']=='1'
                    and r['accepted']=='1' and r['job'] in data['plan']['jobs']}
            return {r['job']:int(r['tokens']) for r in data['runs'] if r['job'] in good and
                    r['variant']==variant and r['attempt']=='1' and r['status']=='done'}
        a,b = (accepted(data['plan'][side]) for side in ('before','after'))
        check('trial_accounting',dict(wins=len(b.keys()-a.keys()),losses=len(a.keys()-b.keys()),
                                     saved=sum(a[k]-b[k] for k in a.keys()&b.keys())))

        data = tables('ci_gate')
        heads = {r['project']:r['head'] for r in data['branch']}
        latest = {}
        for r in sorted(data['checks'],key=lambda x:int(x['seq'])):
            if r['sha']==heads[r['project']] and r['state']!='cancel':
                latest[r['project'],r['os']]=r['state']
        blocked = {p:sorted(o for o in os if latest.get((p,o))!='pass') for p,os in data['targets'].items()}
        check('ci_gate',{k:v for k,v in blocked.items() if v})

    def test_post_freeze_numeric_grades_and_input_boundaries(self):
        answers = {"provider_usage":{"increased":["T02","T05","T07","T08","T10","T11"],"delta":426},
                   "service_windows":{"A":5,"C":40,"E":5,"G":60},
                   "grade_import":{"X":[83,2],"Y":[78,1],"Z":[42,0]}}
        self.assertEqual(set(answers),set(cases.EVALUATION))
        for name, answer in answers.items():
            question, files, grade, writes, skills = cases.build(name)
            self.assertTrue(all(k in question for k in files))
            self.assertFalse(writes or skills)
            self.assertTrue(grade(json.dumps(answer),None))
            for wrong in ("{}",json.dumps(answer)+" extra",json.dumps({**answer,"extra":0}),
                          '{"A":5,"C":50,"E":5,"G":60}', '{"X":[83,2],"Y":[78,1],"Z":[42,false]}'):
                self.assertFalse(grade(wrong,None))

    def test_request_variants_only_change_source_phrase(self):
        self.assertEqual(len(set(cases.REQUESTS)),11)
        self.assertTrue(set(cases.REQUESTS).isdisjoint(cases.WEB_TASKS + cases.VALIDATION))
        for name in cases.REQUESTS:
            q, files, grade, writes, skills = cases.build(name)
            old, fixtures, _, _, _ = cases.build(name.removeprefix("request_"))
            self.assertTrue(q.endswith(old.split(". ", 2)[2]))
            self.assertNotIn("offline",q.lower())
            self.assertEqual(files,fixtures)
            self.assertFalse(writes or skills)
            self.assertTrue(all(key in q for key in files))
            self.assertFalse(grade("{}",None))

    def test_validation_tasks_grade_independent_results_and_reject_partial_answers(self):
        expected = {"release_review": {"regressions":["R07"], "tokens":3668, "steps":0},
                    "collector_health":{"E":["e3"],"W":["w1","w3"]},
                    "quiz_feedback":{"join":4,"map":2},
                    "queue_trace":[[4,7,8],[0,3,5,0]]}
        self.assertEqual(set(expected),set(cases.VALIDATION))
        for name, answer in expected.items():
            question, files, grade, writes, skills = cases.build(name)
            self.assertFalse(writes)
            self.assertTrue(all(p in question for p in files))
            self.assertTrue(grade(json.dumps(answer),None),name)
            for wrong in ("{}", "[]", "null", "Bad JSON", json.dumps(answer)+" extras",
                          '{"map":0,"map":2,"join":4}', '[[4,7,8],[false,3,5,0]]'):
                self.assertFalse(grade(wrong,None),name)
        with patch.object(runner.subprocess,"check_output",return_value=b"old") as git:
            versions = runner.rule_versions(scope=True)
            self.assertEqual(versions["candidate"],runner.SCOPE_TRIAL.read_bytes().replace(b"\r\n",b"\n"))
            git.assert_called_once_with(["git","show",runner.TITLE_BASELINE+":harness/SYSTEM.md"],cwd=runner.ROOT)

    def test_startup_accounting_does_not_publish_context_or_fabricate_title_costs(self):
        events = [{"type":"turn/start","time":20},
                  {"type":"system/message","data":{"message":{"content":[{"type":"text","text":"private"}]}}},
                  {"type":"user/message","data":{"source":{"kind":"private"},"content":[]}},
                  {"type":"session/title","time":25,"data":{"title":"private","source":{"kind":"fallback"}}},
                  {"type":"assistant/message","time":150},
                  {"type":"turn/end","time":170}]
        info = runner.request_costs(events)["startup"]
        self.assertEqual(info["first_message_ms"],130)
        self.assertIsNone(info["title_ms"])
        self.assertEqual(info["title_requests"],0)
        self.assertEqual(info["fallback_titles"],1)
        self.assertEqual(info["context_chars"],{"system":7,"other":0})
        self.assertFalse(runner.request_costs(events[:-1]))
        events.insert(4,{"type":"session/title-llm-request","time":26,"data":{"private":"private"}})
        events.insert(5,{"type":"session/title","time":92,"data":{"source":{"kind":"provider"}}})
        info = runner.request_costs(events)["startup"]
        self.assertEqual(info["title_ms"],66)
        self.assertNotIn("private",json.dumps(info))
        totals = runner.startup_summary([{"startup":info},{}])
        self.assertEqual(totals["observed"],1)
        self.assertEqual(totals["missing"],1)
        self.assertEqual(totals["title_requests"],1)
        self.assertIsNone(runner.startup_summary([{}])["first_message_ms"])

    def test_web_filenames_change_only_names_and_all_references(self):
        prefix = "trial-a2b34567-"
        for case in cases.WEB_TASKS + cases.REQUESTS:
            question,files,_,writes,skills = cases.build(case)
            other,prefixed,_,new_writes,new_skills = cases.with_prefix(case,prefix)
            self.assertEqual(other.replace(prefix,""),question)
            self.assertEqual(prefixed,{prefix+k:v for k,v in files.items()})
            self.assertEqual((new_writes,new_skills),(writes,skills))
            for key in files:
                self.assertEqual(other.count(prefix+key),question.count(key))
        for invalid in ("", "../","trial-xx-","trial-12345678-../"):
            with self.assertRaises(ValueError):
                cases.with_prefix(cases.WEB_TASKS[0], invalid)
        with self.assertRaises(ValueError):
            cases.with_prefix("refactor",prefix)

    def test_web_pairs_do_not_invent_missing_usage_or_accept_unverified_rows(self):
        first = dict(case="w",arm="staged",verified_rules=True,answer_ok=True,state_ok=True,scope_ok=True,
                     flags=[],stop="completed",seconds=3.612,tokens=None,passed=True,review=False,
                     tools=["read"],repeats=0,steps=2)
        second = dict(first,arm="contract",seconds=4.7,tokens=50)
        summary = runner.paired_summary([first,second])
        self.assertEqual(summary["efficiency"],{"w#1":"missing_usage"})
        self.assertIsNone(summary["all_attempts"]["staged"]["tokens"])
        self.assertNotIn("calls",first)
        for changed in (dict(verified_rules=False),dict(case="other"),dict(scope_ok=False),
                        dict(flags=["tool_error"]),dict(stop="error")):
            with self.assertRaises(ValueError):
                runner.paired_summary([first,dict(second,**changed)])
        with self.assertRaises(ValueError):
            runner.paired_summary([first,second,second])
        with self.assertRaises(ValueError):
            runner.paired_summary([first,{"arm":"contract"}])

    def test_outcomes_deduplicate_mcp_and_native_errors_without_changing_grades(self):
        clean = dict(result_errors=0,tool_errors=0,blocked=0,passed=True,answer_ok=True)
        recovered = dict(clean,result_errors=2,tool_errors=2)
        rejected = dict(clean,blocked=1,passed=False)
        rows = [clean,recovered,rejected,dict(clean,passed=False,answer_ok=False)]
        self.assertEqual(runner.outcome_summary(rows),
                         dict(observed_sessions=4,missing_sessions=0,with_error_or_denial=2,
                              passed_after_error=1,passed_without_logged_error=1,correct_but_failed=1))
        self.assertTrue(recovered["passed"])
        self.assertIsNone(runner.outcome_summary([{}])["passed_without_logged_error"])
        self.assertIsNone(runner.outcome_summary([{}])["correct_but_failed"])

    def test_step_costs_exclude_content_and_charge_multi_call_once(self):
        def step(*tools):
            return [{"type":"step/start","time":10},
                    {"type":"assistant/message","time":35,"data":{"text":"private",
                      "usage":{"outputTokens":8,"totalTokens":23}}},
                    *[{"type":"tool/call","time":40,"data":{"name":t,"arguments":"private","callId":str(i)}}
                      for i,t in enumerate(tools)],
                    *[{"type":"tool/result","time":45,"data":{"message":{"toolCallId":str(i)}}}
                      for i in reversed(range(len(tools)))],
                    {"type":"step/end"}]
        py = "mcp__agent_tools__run_python"
        events = step("read","read") + step(py) + step(py,py) + step(py,"private") + step()
        costs = runner.generation_costs(events)["step_costs"]
        self.assertEqual(costs["python"],dict(steps=2,model_ms=50,output=16,prompt=30,calls=3,call_ms=15))
        self.assertFalse(runner.generation_costs([e for e in step(py) if e["type"] != "tool/result"]))
        self.assertEqual(costs["response"]["steps"],1)
        group = [dict(steps=5,stop="completed",step_costs=costs), dict(steps=6,step_costs=costs),{}]
        summary = runner.cost_summary(group)
        self.assertEqual((summary["complete"],summary["partial"],summary["missing"]),(1,1,1))
        self.assertEqual(summary["observed"]["python"]["model_ms"],100)
        self.assertEqual(summary["observed"]["python"]["call_ms"],30)
        self.assertEqual(runner.cost_summary([{}])["observed"],{})
        self.assertEqual(costs["python"]["model_ms"],50)
        self.assertEqual(costs["mixed"]["calls"],2)
        self.assertEqual(costs["other_tools"]["model_ms"],25)
        self.assertNotIn("private",json.dumps(costs))
        self.assertEqual(runner.generation_costs(events + step()[:-1])["step_costs"],costs)
        self.assertFalse(runner.generation_costs(events[:-1]+[{"type":"turn/end"}]))
        self.assertFalse(runner.generation_costs(events[1:]))

    def test_fresh_fixtures_and_strict_answers(self):
        for name, expected in (("coverage_report", {"e":["log"],"g":["log"]}),
                               ("lab_attendance", {"A":33,"B":50,"C":50}),
                               ("build_history", {"alpha/win":262,"beta/win":1168})):
            question, files, grade, writes, skills = cases.build(name)
            self.assertTrue(all(f in question for f in files))
            self.assertFalse(writes or skills)
            self.assertTrue(grade(json.dumps(expected),None))
            self.assertFalse(grade("{}",None))
            self.assertFalse(grade(json.dumps(expected)+" extra",None))
            self.assertFalse(grade(json.dumps(dict(expected,extra=1)),None))
            self.assertFalse(grade(json.dumps({k:str(v) for k,v in expected.items()}),None))

    def test_read_accounting_keeps_missing_data_and_early_calls_visible(self):
        info = runner.read_summary([{"calls":["run_python"]*3}, {"calls":["read","read","run_python"],
            "read_guard":{"checks":2,"processes":1,"ms":56}}, {"calls":["grep","run_python","read"]}])
        self.assertEqual(info["read_calls"], 3)
        self.assertEqual(info["observed_checks"], 2)
        self.assertEqual(info["observed_processes"], 1)
        self.assertEqual(info["sessions_observed"], 1)
        self.assertEqual(info["python_before_read_or_grep"], 3)
        self.assertEqual(info["sessions_python_before_read_or_grep"], 1)
        self.assertIsNone(runner.read_summary([{"calls":["read"]}])["observed_ms"])

    def test_trial_reasoning_selects_explicit_wire_and_preserves_base_profile(self):
        from state_eval import request_no_reasoning
        base = (Path(__file__).parent / "overlay-base.yml").read_text(encoding="utf8")
        variant = request_no_reasoning(base)
        self.assertIn('reasoning: "off"', variant)
        self.assertIn('"off": "none"', variant)
        self.assertEqual([s for s in variant.splitlines() if 'reasoning' not in s], base.splitlines())
        with self.assertRaises(ValueError):
            request_no_reasoning(base + base)

    def test_step_counters_reject_incomplete_data_and_exclude_text(self):
        events = [{"type":"step/start", "time":20},
                  {"type":"assistant/message", "time":100, "data":{
                      "usage":{"totalTokens":20, "outputTokens":5},
                      "message":{"content":[{"type":"reasoning","text":"private"}]}}},
                  {"type":"turn/end"}]
        self.assertEqual(runner.step_counters(events), {"generations":[
            dict(prompt=15, output=5, model_ms=80, reasoning_block=True)]})
        self.assertEqual(runner.step_counters(events[:-1]), {})
        partial = [{"type":"turn/start"}] + events[:-1] + [{"type":"step/start","time":110}]
        self.assertEqual(runner.step_counters(partial), {})
        self.assertEqual(runner.step_counters(partial, allow_partial=True), dict(
            partial_steps=1, partial_model_ms=80, partial_output=5, partial_total=20))
        self.assertEqual(runner.step_counters(partial + [{"type":"turn/start"}], allow_partial=True), {})
        self.assertEqual(runner.step_counters([events[0]] + events), {})
        self.assertEqual(runner.step_counters(events[1:]), {})
        info = runner.step_counters(events)
        info["steps"] = 1
        sample = runner.generation_summary([info, {"steps":1}, dict(info, steps=2)])
        self.assertEqual(sample["recorded_steps"], 1)
        self.assertEqual(sample["missing_sessions"], 2)
        self.assertEqual(sample["steps_with_reasoning_block"], 1)
        self.assertEqual(sample["longest_recorded_step_ms"], 80)
        self.assertEqual(sample["observed_model_ms"], 80)
        self.assertEqual(sample["observed_output_tokens"], 5)
        self.assertEqual(sample["observed_prompt_tokens"], 15)
        self.assertIsNone(runner.generation_summary([{}])["observed_model_ms"])
        self.assertIsNone(runner.generation_summary([{}])["steps_with_reasoning_block"])

    def test_cache_counts_require_complete_consistent_steps(self):
        usage = [{"inputTokens": 21, "outputTokens": 2, "totalTokens": 23},
                 {"inputTokens": 4, "cacheReadTokens": 22, "outputTokens": 9, "totalTokens": 35}]
        events = [{"type": "step/start"}, {"type": "assistant/message", "data": {"usage": usage[0]}},
                  {"type": "step/start"}, {"type": "assistant/message", "data": {"usage": usage[1]}},
                  {"type": "turn/end"}]
        self.assertEqual(runner.cache_accounting(events),
                         dict(main_cache_read=22, main_input_excluding_cache_reads=25, main_total=58))
        self.assertEqual(runner.cache_accounting(events,per_step=True)["step_cache_reads"],[None,22])
        usage[0]["cacheReadTokens"]=0
        self.assertEqual(runner.cache_accounting(events,per_step=True)["step_cache_reads"],[0,22])
        self.assertFalse(runner.cache_accounting(events[:-1],per_step=True))
        self.assertFalse(runner.cache_accounting(events[:-1]))
        self.assertFalse(runner.cache_accounting(events[1:]))
        del usage[1]["cacheReadTokens"]
        self.assertFalse(runner.cache_accounting(events))
        self.assertFalse(runner.cache_accounting(events,per_step=True))

    def test_named_file_guard_keeps_other_checks_and_rejects_link_targets(self):
        import runpy
        guard = runpy.run_path(str(runner.ROOT / "harness/guard/fs_guard.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            file = root / "one.csv"
            file.write_text("ok")
            def check(name, **args):
                return guard["decide"]({"cwd": str(root), "tool_name": name, "tool_input": args,
                                        "listed_files": ["one.csv", "absent.txt", "link.md"]})[0]
            self.assertIsNone(check("read", file_path=str(file)))
            self.assertEqual(check("read", file_path="absent.txt"), "deny")
            self.assertEqual(check("read", file_path=str(file), path="../z.txt"), "deny")
            self.assertEqual(check("grep", path=".", pattern="ok"), "deny")
            self.assertEqual(check("grep", file_path=str(file), pattern="ok"), "deny")
            with patch.object(guard["os"].path, "realpath",
                              side_effect=lambda p, **kw: str(root / "other.csv") if Path(p) == file else str(p)):
                self.assertEqual(check("read", file_path=str(file)), "deny")

    def test_final_interval_uses_last_result_only_in_a_finished_turn(self):
        events = [{"type": t, "time": ms} for t, ms in [
            ("turn/start", 100), ("tool/result", 210), ("assistant/message", 320),
            ("tool/result", 1150), ("assistant/message", 3200), ("turn/end", 3250)]]
        self.assertEqual(runner.turn_times(events), {"turn_seconds": 3.15, "last_tool_to_answer_seconds": 2.05})
        self.assertEqual(runner.turn_times(events[:-1]), {})
        self.assertEqual(runner.turn_times(events * 2), {})
        self.assertEqual(runner.turn_times(events[:4]+events[-1:]), {"turn_seconds": 3.15})

    def test_text_transport_distinguishes_absent_counts_and_disagreement(self):
        state = {"calls":1,"ready":True,"count":3}
        rows = [{},dict(text_input=state,input_calls=None),dict(text_input=None,input_calls=0),
                dict(text_input=state,input_calls=0),dict(text_input=state,input_calls=1)]
        self.assertEqual(runner.text_input_summary(rows),
                         dict(tracked=4,ready=3,missing_guard=1,requested=3,missing_transport=1,
                              prepared=1,sessions=1,mismatches=1))

    def test_later_trials_have_complete_cohorts_and_public_metrics_only(self):
        root = runner.ROOT / "results/published"
        def records(folder, name, count):
            path = root / (folder + "-20261215") / (name + ".jsonl")
            rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
            self.assertEqual(len(rows), count, name)
            self.assertEqual(len({(r["case"],r["arm"],r.get("round",1)) for r in rows}),count)
            for row in rows:
                self.assertFalse(set(row) & {"answer", "question", "text", "prompt", "input",
                                             "arguments", "cwd", "trace", "session_id"})
                if name == "replay":
                    continue
                if name == "web" or name.startswith("web-"):
                    self.assertTrue(row["verified_rules"])
                    self.assertEqual(row["passed"], bool(row["stop"]=="completed" and not row["flags"]
                                     and row["scope_ok"] and row["state_ok"] and row["answer_ok"]))
                else:
                    complete = row["status"] == 0 and row["stop"] == "completed" and not row["malformed"]
                    self.assertEqual(row["passed"], bool(complete and row["answer_ok"]
                                     and row["scope_ok"] and not row["unrelated_skills"]))
                    if row["total_tokens"] is not None:
                        self.assertEqual(row["total_tokens"], row["input_tokens"]+row["all_output_tokens"])
            return rows
        cohort = set(runner.ARCHIVE + cases.NAMES + cases.CHALLENGE + cases.TRANSFER)
        def check_typed(row):
            tools=row.get("tools",row.get("calls"))
            outcomes=row.get("python_outcomes",[])
            self.assertEqual(len(outcomes),tools.count("run_python"))
            self.assertEqual(len(outcomes),len(row["python_payloads"]))
            self.assertEqual(len(outcomes),len(row["python_refs"]))
            snapshot=row.get("text_input") or {}
            if snapshot.get("ready"):
                self.assertEqual(snapshot.get("typed",False),row["arm"]=="typed-input")
                self.assertEqual(snapshot["calls"],row["input_calls"])
            self.assertEqual(row.get("reviews",row.get("review")),0)
        def check_short(row):
            self.assertFalse(row.get("tools",row.get("calls")))
            reviewed=bool(row.get("reviews",row.get("review")))
            if row["arm"]=="word-limit":
                limit=row["length_check"]
                self.assertEqual(reviewed,limit["over"])
                self.assertEqual(reviewed,limit["words"]>limit["max"])
                if not reviewed:
                    self.assertEqual(limit["words"],row["text_shape"]["words"])
            else:
                self.assertFalse(reviewed)
            if row["case"] in cases.SHORT_TASKS:
                self.assertEqual(all(row["final_fields"].values()),row["answer_ok"])
                if reviewed:
                    self.assertEqual(all(row["draft_fields"].values()),row["draft_ok"])
                    self.assertFalse(row["draft_fields"]["within_length"])
            self.assertEqual(row["rescued"],row["draft_ok"] is False and row["answer_ok"])
            self.assertEqual(row["regression"],row["draft_ok"] is True and not row["answer_ok"])
        short=("lesson",)+cases.SHORT_TASKS
        for group,names,count in (("archive",runner.ARCHIVE,1),("daily",cases.NAMES,1),
                                  ("joins",cases.DATA_JOINS,1),("short",short,2)):
            rows=records("typed-input",group,len(names)*count*2)
            trial="word-limit" if group=="short" else "typed-input"
            order=[(name,arm,i+1) for i in range(count) for j,name in enumerate(names)
                   for arm in (("checked-edit",trial) if (i+j)%2==0 else (trial,"checked-edit"))]
            self.assertEqual([(r["case"],r["arm"],r["round"]) for r in rows],order)
            self.assertEqual(runner.paired_summary(rows)["pairs"],len(names)*count)
            for row in rows:
                (check_short if group=="short" else check_typed)(row)
        for group,names in (("web",cases.DATA_JOINS),("web-short",short),("web-short-repeat",short)):
            pairs=[]
            for suffix in ("","-trial"):
                rows=records("typed-input",group+suffix,len(names))
                self.assertEqual([r["case"] for r in rows],list(names))
                for row in rows:
                    self.assertEqual(row["revision"],31)
                    (check_short if group.startswith("web-short") else check_typed)(row)
                pairs.extend(rows)
            self.assertEqual(runner.web_pairs(pairs)["pairs"],len(names))
        edits=("refactor","project_rename")+cases.EDIT_TRANSFER+cases.EDIT_HOLDOUT
        for label,expected,reference in (("web-deployed",cases.DATA_JOINS,records("typed-input","web",2)),
                                         ("web-edits",edits,records("web-edits","web",6))):
            rows=records("typed-input",label,len(expected))
            self.assertEqual([r["case"] for r in rows],list(expected))
            for row,ref in zip(rows,reference):
                self.assertEqual(row["arm"],"word-limit")
                self.assertEqual(row["revision"],31)
                self.assertEqual(row["fixture_sha256"],ref["fixture_sha256"])
                if label=="web-deployed":
                    check_typed(row)
                else:
                    self.assertTrue(row["isolated"])
                    self.assertTrue(row["verified_edit_guard"])
                    if row["passed"]:
                        self.assertEqual(row["changed_files"],row["expected_changes"])
        cli_edits=records("web-edits","edit-focus",4)+records("web-edits","edit-holdout",2)
        digests={r["case"]:r["fixture_sha256"] for r in cli_edits}
        self.assertEqual(set(digests),set(edits))
        steps_path=root/"web-edits-20261215"/"steps.jsonl"
        snapshots=[json.loads(line) for line in steps_path.read_text(encoding="utf8").splitlines()]
        self.assertEqual(len(snapshots),24)
        index={(s["batch"],s["case"]):s["edit_steps"] for s in snapshots}
        self.assertEqual(len(index),24)
        for suffix in ("","-repeat"):
            for group,expected in (("archive",runner.ARCHIVE),("daily",cases.NAMES)):
                rows=records("web-edits",group+suffix,len(expected))
                self.assertEqual([(r["case"],r["arm"]) for r in rows],[(n,"checked-edit") for n in expected])
            control=records("web-edits","web"+suffix,len(edits))
            trial=records("web-edits","web-trial"+suffix,len(edits))
            self.assertEqual(runner.web_pairs(control+trial)["pairs"],len(edits))
            for batch,arm,revision in ((control,"checked-edit",30 if suffix else 29),(trial,"edit-ui",30)):
                self.assertEqual([r["case"] for r in batch],list(edits))
                for row in batch:
                    self.assertEqual((row["arm"],row["revision"]),(arm,revision))
                    self.assertTrue(row["isolated"])
                    self.assertEqual(row["fixture_sha256"],digests[row["case"]])
                    batch_name=("web-trial" if arm=="edit-ui" else "web")+suffix
                    costs=index.pop((batch_name,row["case"]))
                    self.assertEqual(len(costs),row["steps"])
                    self.assertEqual(sum(s["calls"] for s in costs),len(row["tools"]))
                    self.assertEqual(sum(s["prompt"]+s["output"] for s in costs),row["tokens"])
                    for s in costs:
                        self.assertEqual(set(s),{"output","prompt","calls","model_ms","reasoning_block"})
                    for metric in ("model_ms","output","prompt","calls"):
                        self.assertEqual(sum(s[metric] for s in costs),
                                         sum(s[metric] for s in row["step_costs"].values()))
                    active=arm=="edit-ui" and row["case"]!="refactor"
                    self.assertEqual(row["omitted_ui_chars"]>0,active)
                    if row["passed"]:
                        self.assertTrue(row["verified_edit_guard"])
                        self.assertEqual(row["changed_files"],row["expected_changes"])
                        self.assertEqual(row["approval_requests"]+row["unrelated_skills"],0)
            for ref,experiment in zip(control,trial):
                removed=experiment["omitted_ui_chars"]
                self.assertEqual(ref["startup"]["context_chars"]["system"],
                                 experiment["startup"]["context_chars"]["system"]+removed)
        def check_brief(row):
            self.assertEqual(row.get("tools",row.get("calls")),[])
            self.assertEqual(row["approval_requests"],0)
            if row["arm"]=="word-limit":
                length=row["length_check"]
                self.assertEqual(set(length),{"max","words","over","language"})
                self.assertEqual(length["over"],length["words"]>length["max"])
                self.assertEqual(length["over"],bool(row.get("reviews",row.get("review"))))
                if not length["over"]:
                    self.assertEqual(row["text_shape"]["words"],length["words"])
            if "rubric_flags" in row:
                self.assertEqual(row["case"],"sampling_lesson")
                self.assertEqual(set(row["rubric_flags"]),{"percent","labels","question","sample",
                                                         "uncertainty","within_length"})
                self.assertTrue(all(type(x) is bool for x in row["rubric_flags"].values()))
                self.assertEqual(all(row["rubric_flags"].values()),row["answer_ok"])
        for name,expected,rounds in (("briefs",("lesson",)+cases.SHORT_BRIEFS,2),
                                     ("handoff",cases.HANDOFFS+("sampling_lesson",),2)):
            group=records("brief",name,2*len(expected)*rounds)
            order=[(n,a,i+1) for i in range(rounds) for j,n in enumerate(expected)
                   for a in (("checked-edit","word-limit") if (i+j)%2==0 else ("word-limit","checked-edit"))]
            self.assertEqual([(r["case"],r["arm"],r["round"]) for r in group],order)
            self.assertEqual(runner.paired_summary(group)["pairs"],len(expected)*rounds)
            for row in group:
                check_brief(row)
        for name,expected in (("daily",cases.NAMES),("archive",runner.ARCHIVE),("edit-holdout",cases.EDIT_HOLDOUT)):
            group=records("brief",name,len(expected))
            self.assertEqual([(r["case"],r["arm"]) for r in group],[(n,"word-limit") for n in expected])
        web_briefs=[]
        for name,arm in (("web","word-limit"),("web-control","checked-edit")):
            group=records("brief",name,4)
            self.assertEqual([r["case"] for r in group],list(("lesson",)+cases.SHORT_BRIEFS))
            for row in group:
                self.assertEqual((row["arm"],row["revision"]),(arm,29))
                check_brief(row)
            web_briefs.extend(group)
        self.assertEqual(runner.web_pairs(web_briefs)["pairs"],4)
        targets={"project_rename":6,"refactor":2,"config_contract":3,"keyword_migration":4,
                 "result_schema":7,"soc_retention":3}
        for name,expected,rounds in (("edit-focus",("project_rename","refactor")+cases.EDIT_TRANSFER,2),
                                     ("edit-holdout",cases.EDIT_HOLDOUT,1),("reconciliation",cases.RECONCILIATION,1)):
            group=records("edit-catalog",name,2*len(expected)*rounds)
            order=[(n,a,i+1) for i in range(rounds) for j,n in enumerate(expected)
                   for a in (("checked-edit","lean-edit") if (i+j)%2==0 else ("lean-edit","checked-edit"))]
            self.assertEqual([(r["case"],r["arm"],r["round"]) for r in group],order)
            self.assertEqual(runner.paired_summary(group)["pairs"],len(expected)*rounds)
            self.assertEqual(len(set(r["fixture_sha256"] for r in group)),len(expected))
            for row in group:
                if row["case"] in targets:
                    self.assertEqual(row["edit_check"],dict(checked=targets[row["case"]],invalid=0,unknown=0))
                    self.assertEqual(row["max_catalog_trim"],2024 if row["arm"]=="lean-edit" else 0)
                    self.assertEqual(row["startup"]["context_chars"]["skill-catalog"]+row["max_catalog_trim"],4005)
                else:
                    self.assertEqual(row["max_catalog_trim"],0)
        for name,expected in (("daily",cases.NAMES),("archive",runner.ARCHIVE)):
            group=records("edit-catalog",name,len(expected))
            self.assertEqual([(r["case"],r["arm"]) for r in group],[(n,"lean-edit") for n in expected])
        coding = []
        for name,expected,rounds in (("workloads",cases.WORKLOADS,1),("daily",cases.NAMES,1),
                                     ("edit-transfer",cases.EDIT_TRANSFER,2),("reconciliation",cases.RECONCILIATION,1)):
            group = records("edits",name,2*len(expected)*rounds)
            order = [(n,a,i+1) for i in range(rounds) for j,n in enumerate(expected)
                     for a in (("static-json","checked-edit") if (j+i)%2==0 else ("checked-edit","static-json"))]
            self.assertEqual([(r["case"],r["arm"],r["round"]) for r in group],order)
            self.assertEqual(runner.paired_summary(group)["pairs"],len(expected)*rounds)
            coding.extend(group)
        archive=records("edits","archive",2)
        self.assertEqual([r["case"] for r in archive],list(runner.ARCHIVE))
        self.assertEqual(len({r["catalog_sha256"] for r in coding+archive}),1)
        expected_edits={"project_rename":6,"refactor":2,"config_contract":3,"keyword_migration":4}
        checked=0
        for row in coding+archive:
            self.assertRegex(row["catalog_sha256"],r"^[0-9a-f]{64}$")
            self.assertEqual(len(row["evaluated_skills"])+row["unrelated_skills"],row["skill_count"])
            if row["arm"]=="checked-edit" and row["case"] in expected_edits:
                self.assertEqual(row["edit_check"],dict(checked=expected_edits[row["case"]],invalid=0,unknown=0))
                checked+=row["edit_check"]["checked"]
            else:
                self.assertIsNone(row.get("edit_check"))
        self.assertEqual(checked,22)
        audit=json.loads((root/"edits-20261215/review-audit.jsonl").read_text(encoding="utf8"))
        row,=[r for r in coding if r["case"]=="keyword_migration" and r["arm"]=="static-json" and r["round"]==2]
        self.assertEqual(audit,dict(case=row["case"],arm=row["arm"],round=2,source="manual-live-regrade",
                         draft_on_final_files=True,final_on_final_files=row["answer_ok"],
                         scope_denials=row["calls"].count("list_agents"),**row["review_change"]))
        self.assertFalse(row["scope_ok"] or row["passed"])
        self.assertIsNone(row["draft_ok"])
        coverage=json.loads((root/"edits-20261215/coverage.json").read_text(encoding="utf8"))
        self.assertEqual(coverage["eligible"],list(cases.WEB_STATIC[2:]))
        self.assertEqual(coverage["skipped"],list(cases.WEB_STATIC[:2]))
        web=records("edits","web",len(coverage["eligible"]))
        self.assertEqual([r["case"] for r in web],coverage["eligible"])
        self.assertTrue(all(r["arm"]=="checked-edit" and r["revision"]==27 for r in web))
        exclusive_dir = root/"exclusive-20261215"
        for name,expected in (("source-check",cases.SOURCE_CHECK),("source-data",cases.SOURCE_DATA),
                              ("source-transfer",cases.SOURCE_TRANSFER),("workloads",cases.WORKLOADS)):
            group = records("exclusive",name,2*len(expected))
            order = [(n,a,1) for j,n in enumerate(expected)
                     for a in (("static-json","one-source") if j%2==0 else ("one-source","static-json"))]
            self.assertEqual([(r["case"],r["arm"],r["round"]) for r in group],order)
            self.assertEqual(runner.paired_summary(group)["pairs"],len(expected))
            self.assertEqual(runner.latency_summary(group)["steps"]["missing"],0)
        for name,expected in (("archive",runner.ARCHIVE),("daily",cases.NAMES)):
            group = records("exclusive",name,len(expected))
            self.assertEqual([(r["case"],r["arm"]) for r in group],[(n,"one-source") for n in expected])
        cov = json.loads((exclusive_dir/"coverage.json").read_text(encoding="utf8"))
        self.assertEqual(cov["eligible"],list(cases.WEB_STATIC[2:]+cases.SOURCE_TRANSFER[:2]))
        self.assertEqual(cov["skipped"],list(cases.WEB_STATIC[:2]+cases.SOURCE_TRANSFER[2:]))
        trials = []
        for name,arm in (("web","one-source"),("web-control","static-json")):
            group = records("exclusive",name,len(cov["eligible"]))
            self.assertEqual([r["case"] for r in group],cov["eligible"])
            self.assertTrue(all(r["revision"]==26 and r["arm"]==arm for r in group))
            trials.extend(group)
        self.assertEqual(runner.web_pairs(trials)["pairs"],5)
        for row in trials:
            if "web_timeout" in row["flags"]:
                self.assertFalse(row["passed"] or row["answer_ok"])
        timing = [json.loads(s) for s in (exclusive_dir/"web-timing.jsonl").read_text(encoding="utf8").splitlines()]
        self.assertEqual(len(timing),2)
        for before,after in zip(trials[:2],timing,strict=True):
            self.assertEqual(set(after),{"arm","case","stream_latency","main_cache_read",
                                         "main_input_excluding_cache_reads","main_total"})
            self.assertEqual((before["case"],before["arm"],before["tokens"],before["steps"]),
                             (after["case"],after["arm"],after["main_total"],len(after["stream_latency"]["ttft_ms"])))
        recovered_dir = root/"recovered-20261215"
        for name,expected in (("source-check",cases.SOURCE_CHECK),("event-logs",cases.EVENT_LOGS),
                              ("reconciliation",cases.RECONCILIATION)):
            group = records("recovered",name,2*len(expected))
            order = [(n,a,1) for j,n in enumerate(expected)
                     for a in (("static-json","recovered") if j%2==0 else ("recovered","static-json"))]
            self.assertEqual([(r["case"],r["arm"],r["round"]) for r in group],order)
            self.assertEqual(runner.paired_summary(group)["pairs"],len(expected))
            for row in group:
                if row["source_review"]=="recovered":
                    self.assertEqual(row["arm"],"recovered")
                    self.assertEqual(row["reviews"],0)
                    self.assertTrue(row["exclusive_sources"])
                    self.assertGreaterEqual(row["calls"].count("run_python"),3)
        for name,expected in (("archive",runner.ARCHIVE),("daily",cases.NAMES)):
            rows = records("recovered",name,len(expected))
            self.assertEqual({(r["case"],r["arm"]) for r in rows},{(case,"recovered") for case in expected})
        prior = [json.loads(line) for line in (recovered_dir/"prior-reviews.jsonl").read_text(encoding="utf8").splitlines()]
        self.assertEqual(len(prior),12)
        self.assertEqual(len({(r["folder"],r["file"],r["case"],r["arm"],r["round"]) for r in prior}),12)
        for item in prior:
            self.assertRegex(item["folder"],r"^[a-z-]+$")
            self.assertRegex(item["file"],r"^[a-z-]+\.jsonl$")
            path = root/(item["folder"]+"-20261215")/item["file"]
            group = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
            row, = [r for r in group if (r["case"],r["arm"],r.get("round",1))==
                    (item["case"],item["arm"],item["round"])]
            before = [t["result"] for t in row["calculations"] if not t["review"]]
            self.assertTrue(row.get("reviews") or row.get("review"))
            self.assertEqual(row["source_review"],"error")
            self.assertEqual(before.count("error"),1)
            self.assertNotEqual(before[-1],"error")
            self.assertEqual(item,dict(folder=item["folder"],file=item["file"],case=row["case"],
                arm=row["arm"],round=row.get("round",1),calls=len(before),error_position=before.index("error")+1,
                before=row["draft_ok"],after=row["answer_ok"],exact=row["review_change"]["exact"],
                tokens=row["review_tokens"]))
        cov = json.loads((recovered_dir/"coverage.json").read_text(encoding="utf8"))
        self.assertEqual(cov["eligible"],list(cases.WEB_STATIC[2:]))
        self.assertEqual(cov["skipped"],list(cases.WEB_STATIC[:2]))
        web = records("recovered","web",len(cov["eligible"]))
        self.assertEqual([r["case"] for r in web],cov["eligible"])
        self.assertTrue(all(r["revision"]==25 and r["arm"]=="recovered" and r["listed"]
                            and r["exclusive_sources"] for r in web))
        approvals = [json.loads(line) for line in (recovered_dir/"web-approvals.jsonl")
                     .read_text(encoding="utf8").splitlines()]
        for counts,row in zip(approvals,web,strict=True):
            self.assertEqual(set(counts),{"case","arm","requested","rejected","wait_ms"})
            self.assertEqual((counts["arm"],counts["case"]),("recovered",row["case"]))
            self.assertEqual(counts["requested"],row["approval_requests"])
            self.assertEqual(counts["requested"],counts["rejected"])
        one_dir = root/"single-20261215"
        all_rows = []
        for name,expected in (("archive",runner.ARCHIVE),("source-data",cases.SOURCE_DATA),
                              ("source-check",cases.SOURCE_CHECK),("source-transfer",cases.SOURCE_TRANSFER)):
            group = records("single",name,2*len(expected))
            order = [(n,a,1) for j,n in enumerate(expected)
                     for a in (("static-json","single") if j%2==0 else ("single","static-json"))]
            self.assertEqual([(r["case"],r["arm"],r["round"]) for r in group],order)
            self.assertEqual(runner.paired_summary(group)["pairs"],len(expected))
            all_rows.extend(group)
        daily = records("single","daily",len(cases.NAMES))
        self.assertEqual({(r["case"],r["arm"]) for r in daily},{(c,"single") for c in cases.NAMES})
        cov = json.loads((one_dir/"coverage.json").read_text(encoding="utf8"))
        self.assertEqual(cov["eligible"],list(cases.WEB_STATIC[2:]))
        self.assertEqual(cov["skipped"],list(cases.WEB_STATIC[:2]))
        web = records("single","web",len(cov["eligible"]))
        self.assertEqual([r["case"] for r in web],cov["eligible"])
        self.assertTrue(all(r["revision"]==24 and r["arm"]=="single" and r["listed"]
                            and r["exclusive_sources"] for r in web))
        approvals = [json.loads(line) for line in (one_dir/"web-approvals.jsonl")
                     .read_text(encoding="utf8").splitlines()]
        for counts,row in zip(approvals,web,strict=True):
            self.assertEqual(set(counts),{"case","arm","requested","rejected","wait_ms"})
            self.assertEqual((counts["arm"],counts["case"]),("single",row["case"]))
            self.assertEqual(counts["requested"],row["approval_requests"])
            self.assertEqual(counts["requested"],counts["rejected"])
        descriptions = [json.loads(line) for line in (one_dir/"tool-headers.jsonl").read_text(encoding="utf8").splitlines()]
        self.assertEqual(len(descriptions),13)
        self.assertEqual(len({(r["case"],r["arm"]) for r in descriptions}),13)
        for item in descriptions:
            self.assertEqual(set(item),{"case","arm","headers"})
            self.assertIn((item["case"],item["arm"]),[(r["case"],r["arm"]) for r in all_rows])
            self.assertIn(item["headers"][0],("none","base"))
            self.assertEqual(item["headers"][1:],["single" if item["arm"]=="single" else "files"])
        for row in all_rows + daily + web:
            n = (row["tools"] if "tools" in row else row["calls"]).count("run_python")
            self.assertEqual(len(row["python_refs"]),n)
            self.assertEqual(len(row["python_payloads"]),n)
            for ref in row["python_refs"]:
                if ref is not None:
                    self.assertEqual(set(ref),{"files","single","opened"})
                    self.assertTrue(all(type(v) is bool for v in ref.values()))
            for item in row["python_payloads"]:
                if item is not None:
                    self.assertEqual(set(item),{"chars","integer_run"})
        static_dir = root/"static-json-20261215"
        for name,expected,rounds in (("source-data",cases.SOURCE_DATA,2),("source-check",cases.SOURCE_CHECK,1)):
            group = records("static-json",name,2*len(expected)*rounds)
            required = [(n,a,i+1) for i in range(rounds) for j,n in enumerate(expected)
                        for a in (("source-text","static-json") if (i+j)%2==0 else ("static-json","source-text"))]
            self.assertEqual([(r["case"],r["arm"],r["round"]) for r in group],required)
            self.assertEqual(runner.paired_summary(group)["pairs"],len(group)//2)
            for row in group:
                self.assertEqual(len(row["python_payloads"]),row["calls"].count("run_python"))
                for item in row["python_payloads"]:
                    if item is not None:
                        self.assertEqual(set(item),{"chars","integer_run"})
                if row["unboxed"]:
                    self.assertEqual(row["arm"],"static-json")
                    self.assertTrue(row["stream_seen"])
                    self.assertFalse(row["raw_answer_ok"])
        for name,expected in (("archive",runner.ARCHIVE),("daily",cases.NAMES)):
            group = records("static-json",name,len(expected))
            self.assertEqual({(r["case"],r["arm"]) for r in group},{(c,"static-json") for c in expected})
        lengths = [json.loads(line) for line in (static_dir/"final-length.jsonl").read_text(encoding="utf8").splitlines()]
        rows = records("static-json","source-data",12)
        observed = [r for r in rows if r["case"]=="delay_buckets"]
        for row,count in zip(observed,lengths,strict=True):
            self.assertEqual(set(count),{"case","arm","round","visible_chars","final_output_tokens"})
            self.assertEqual([row[k] for k in ("case","arm","round")],[count[k] for k in ("case","arm","round")])
            self.assertEqual(count["final_output_tokens"],row["generations"][-1]["output"])
            self.assertGreater(count["visible_chars"],0)
        filename,requested = "web",cases.WEB_STATIC
        cov = json.loads((static_dir/"coverage.json").read_text(encoding="utf8"))
        self.assertEqual(cov["eligible"],list(requested[2:]))
        self.assertEqual(cov["skipped"],list(requested[:2]))
        rows = records("static-json",filename,len(cov["eligible"]))
        self.assertEqual([r["case"] for r in rows],cov["eligible"])
        self.assertTrue(all(r["revision"]==23 and r["arm"]=="static-json" and r["listed"]
                            and r["exclusive_sources"] for r in rows))
        approvals = [json.loads(line) for line in (static_dir/(filename+"-approvals.jsonl"))
                     .read_text(encoding="utf8").splitlines()]
        for counts,row in zip(approvals,rows,strict=True):
            self.assertEqual(set(counts),{"case","arm","requested","rejected","wait_ms"})
            self.assertEqual((counts["arm"],counts["case"]),("static-json",row["case"]))
            self.assertEqual(counts["requested"],row["approval_requests"])
            self.assertEqual(counts["requested"],counts["rejected"])
        source_dir = root/"source-text-20261215"
        for name,expected in (("archive",runner.ARCHIVE),("field",cases.FIELD),
                              ("source-data",cases.SOURCE_DATA),("daily",cases.NAMES)):
            arms = ("source-text",) if name=="daily" else ("records","source-text")
            group = records("source-text",name,len(expected)*len(arms))
            self.assertEqual({(r["case"],r["arm"]) for r in group},{(c,a) for c in expected for a in arms})
            if len(arms)==2:
                self.assertEqual(runner.paired_summary(group)["pairs"],len(expected))
            sizes = group
            if name in ("archive","daily"):
                sizes = [json.loads(line) for line in (source_dir/(name+"-size.jsonl"))
                         .read_text(encoding="utf8").splitlines()]
                for item in sizes:
                    self.assertEqual(set(item),{"arm","case","python_payloads"})
            for row,side in zip(group,sizes,strict=True):
                self.assertEqual((row["arm"],row["case"]),(side["arm"],side["case"]))
                self.assertEqual(len(side["python_payloads"]),row["calls"].count("run_python"))
                for item in side["python_payloads"]:
                    self.assertEqual(set(item),{"chars","integer_run"})
        shapes = [json.loads(line) for line in (source_dir/"shape.jsonl").read_text(encoding="utf8").splitlines()]
        self.assertEqual({r["arm"] for r in shapes},{"records","source-text"})
        for r in shapes:
            self.assertEqual(set(r),{"arm","case","valid_json","fenced","would_pass_unboxed"})
            self.assertTrue(r["fenced"] and not r["valid_json"] and r["would_pass_unboxed"])
        source_web = records("source-text","web",5)
        requested = list(dict.fromkeys(cases.EVENT_LOGS + cases.LINE_LOGS))
        self.assertEqual(json.loads((source_dir/"coverage.json").read_text(encoding="utf8")),
                         {"eligible":requested,"skipped":[]})
        self.assertEqual([r["case"] for r in source_web],requested)
        self.assertTrue(all(r["arm"]=="source-text" and r["revision"]==22 for r in source_web))
        approvals = [json.loads(line) for line in (source_dir/"web-approvals.jsonl")
                     .read_text(encoding="utf8").splitlines()]
        for counts,row in zip(approvals,source_web,strict=True):
            self.assertEqual(set(counts),{"case","arm","requested","rejected","wait_ms"})
            self.assertEqual((counts["arm"],counts["case"]),("source-text",row["case"]))
            self.assertEqual(counts["requested"],row["approval_requests"])
            self.assertEqual(counts["requested"],counts["rejected"])
        streams_dir = root/"records-20261215"
        streams = cases.LINE_LOGS
        pairs = []
        for name,attempt in (("pilot",1),("line-logs",2),("replication",1)):
            group = records("records",name,2*len(streams))
            self.assertEqual({(r["case"],r["arm"],r["round"]) for r in group},
                             {(c,a,attempt) for c in streams for a in ("retry","records")})
            self.assertEqual(runner.paired_summary(group)["pairs"],len(streams))
            for row in group:
                self.assertEqual(row["exclusive_sources"],row["arm"]=="records")
            if name!="pilot":
                pairs.extend(group)
        self.assertEqual(runner.paired_summary(pairs)["pairs"],2*len(streams))
        for name,expected in (("archive",runner.ARCHIVE),("daily",cases.NAMES)):
            group = records("records",name,len(expected))
            self.assertEqual({(r["case"],r["arm"]) for r in group},{(c,"records") for c in expected})
        coverage = json.loads((streams_dir/"coverage.json").read_text(encoding="utf8"))
        requested = list(dict.fromkeys(cases.EVENT_LOGS + streams))
        self.assertEqual(coverage,{"eligible":requested,"skipped":[]})
        web = records("records","web",len(requested))
        self.assertEqual([r["case"] for r in web],requested)
        self.assertTrue(all(r["revision"]==21 and r["arm"]=="records" and r["exclusive_sources"]
                            and r["listed"] for r in web))
        approvals = [json.loads(line) for line in (streams_dir/"web-approvals.jsonl")
                     .read_text(encoding="utf8").splitlines()]
        for counts,row in zip(approvals,web,strict=True):
            self.assertEqual(set(counts),{"case","arm","requested","rejected","wait_ms"})
            self.assertEqual((counts["arm"],counts["case"]),("records",row["case"]))
            self.assertEqual(counts["requested"],row["approval_requests"])
            self.assertEqual(counts["requested"],counts["rejected"])
        retry_dir = root/"retry-20261215"
        for name,expected in (("event-logs",cases.EVENT_LOGS),("followup",cases.FOLLOWUP),
                              ("transfer-check",cases.TRANSFER_CHECK)):
            group = records("retry",name,2*len(expected))
            self.assertEqual({(r["case"],r["arm"]) for r in group},
                             {(c,a) for c in expected for a in ("first","retry")})
            self.assertEqual(runner.paired_summary(group)["pairs"],len(expected))
        for name,expected in (("archive",runner.ARCHIVE),("extended",cases.EXTENDED),("field",cases.FIELD)):
            group = records("retry",name,len(expected))
            self.assertEqual({(r["case"],r["arm"]) for r in group},{(c,"retry") for c in expected})
        requested = list(cases.REQUESTS + cases.FOLLOWUP + cases.FIELD_CHECK)
        cov = json.loads((retry_dir/"coverage.json").read_text(encoding="utf8"))
        self.assertEqual(cov["eligible"],requested)
        self.assertEqual(cov["skipped"],[])
        web_retry = records("retry","web",len(requested))
        self.assertEqual([r["case"] for r in web_retry],requested)
        self.assertTrue(all(r["revision"]==20 and r["arm"]=="retry" and r["exclusive_sources"]
                            and r["listed"] for r in web_retry))
        approvals = [json.loads(line) for line in (retry_dir/"web-approvals.jsonl")
                     .read_text(encoding="utf8").splitlines()]
        for counts,row in zip(approvals,web_retry,strict=True):
            self.assertEqual(set(counts),{"case","arm","requested","rejected","wait_ms"})
            self.assertEqual((counts["arm"],counts["case"]),("retry",row["case"]))
            self.assertEqual(counts["requested"],row["approval_requests"])
            self.assertEqual(counts["requested"],counts["rejected"])
        replay = [json.loads(line) for line in (retry_dir/"web-replay.jsonl")
                  .read_text(encoding="utf8").splitlines()]
        self.assertEqual([r["case"] for r in replay],requested)
        for row in replay:
            self.assertEqual(set(row),{"case","original","candidate","matched_logged_decision"})
            self.assertTrue(row["matched_logged_decision"])
        first_dir = root/"first-20261215"
        for name,expected in (("field-check",cases.FIELD_CHECK),("followup",cases.FOLLOWUP),
                              ("transfer-check",cases.TRANSFER_CHECK)):
            group = records("first",name,2*len(expected))
            self.assertEqual({(r["case"],r["arm"]) for r in group},
                             {(c,a) for c in expected for a in ("selective","first")})
            self.assertEqual(runner.paired_summary(group)["pairs"],len(expected))
            if name=="followup":
                stop = json.loads((first_dir/"output-stop.jsonl").read_text(encoding="utf8"))
                trial, = [r for r in group if r["case"]==stop["case"] and r["arm"]==stop["arm"]]
                self.assertEqual(trial["stop"],"max-tokens")
                self.assertIn(trial["stop"],stop["finishes"])
                self.assertIsNone(trial["total_tokens"])
                self.assertEqual(runner.observed_floor(trial),stop["main_tokens"])
                self.assertEqual(sum(g["prompt"]+g["output"] for g in trial["generations"]),stop["main_tokens"])
        for name,expected in (("archive",runner.ARCHIVE),("daily",cases.NAMES)):
            group = records("first",name,len(expected))
            self.assertEqual({(r["case"],r["arm"]) for r in group},{(c,"first") for c in expected})
        diagnostic = [json.loads(line) for line in (first_dir/"scope-diagnostic.jsonl")
                      .read_text(encoding="utf8").splitlines()]
        self.assertEqual(len(diagnostic),2)
        self.assertEqual({r["arm"] for r in diagnostic},{"selective","first"})
        for row in diagnostic:
            self.assertEqual(set(row),{"case","arm","all_teams","active_teams","inactive_zero","active_subtotal_matches"})
            self.assertTrue(row["all_teams"] and row["inactive_zero"] and row["active_subtotal_matches"])
        requested = list(cases.REQUESTS + cases.FOLLOWUP + cases.FIELD_CHECK)
        for name,arm in (("web","first"),("web-control","selective")):
            filename = "coverage.json" if name=="web" else "control-coverage.json"
            cov = json.loads((first_dir/filename).read_text(encoding="utf8"))
            self.assertEqual([n for n in requested if n not in cov["eligible"]],cov["skipped"])
            rows = records("first",name,len(cov["eligible"]))
            self.assertEqual([r["case"] for r in rows],cov["eligible"])
            self.assertTrue(all(r["revision"]==19 and r["arm"]==arm and r["exclusive_sources"]
                                and r["listed"] for r in rows))
            approvals = [json.loads(line) for line in (first_dir/(name+"-approvals.jsonl"))
                         .read_text(encoding="utf8").splitlines()]
            for counts,row in zip(approvals,rows,strict=True):
                self.assertEqual(set(counts),{"case","arm","requested","rejected","wait_ms"})
                self.assertEqual((counts["arm"],counts["case"]),(arm,row["case"]))
                self.assertEqual(counts["requested"],row["approval_requests"])
                self.assertEqual(counts["requested"],counts["rejected"])
            if arm=="first":
                self.assertEqual(cov["eligible"],requested)
                web_first = rows
                self.assertEqual(runner.web_pairs(web_first+web_retry)["pairs"],len(requested))
            else:
                shared = [r for r in web_first if r["case"] in cov["eligible"]]
                self.assertEqual(runner.web_pairs(shared+rows)["pairs"],len(rows))
        web_diag = json.loads((first_dir/"web-scope-diagnostic.jsonl").read_text(encoding="utf8"))
        self.assertIn(web_diag,diagnostic)
        shape = json.loads((first_dir/"format-diagnostic.jsonl").read_text(encoding="utf8"))
        self.assertEqual(set(shape),{"arm","case","draft","final"})
        for item in ("draft","final"):
            self.assertEqual(set(shape[item]),{"trim_diff","fences","start_fence","end_fence","length","json"})
            self.assertIsNone(shape[item]["json"])
        clause_dir = root/"clause-20261215"
        for name,expected in (("practice",cases.PRACTICE),("followup",cases.FOLLOWUP),
                              ("field-check",cases.FIELD_CHECK)):
            paired = records("clause",name,2*len(expected))
            self.assertEqual({(r["case"],r["arm"]) for r in paired},
                             {(c,a) for c in expected for a in ("selective","clause")})
            self.assertEqual(runner.paired_summary(paired)["pairs"],len(expected))
        static = records("clause","archive",len(runner.ARCHIVE))
        self.assertEqual({(r["case"],r["arm"]) for r in static},{(c,"clause") for c in runner.ARCHIVE})
        diagnostic = [
            json.loads(s) for s in (clause_dir/"scope-diagnostic.jsonl").read_text(encoding="utf8").splitlines()]
        self.assertEqual(len(diagnostic),2)
        self.assertEqual({r["arm"] for r in diagnostic},{"selective","clause"})
        for row in diagnostic:
            self.assertEqual(set(row),{"case","arm","all_teams","active_teams","inactive_zero","active_subtotal_matches"})
            self.assertTrue(row["all_teams"] and row["inactive_zero"] and row["active_subtotal_matches"])
            self.assertFalse(row["active_teams"])
        for name,arm in (("web","clause"),("web-control","selective")):
            file = "coverage.json" if name=="web" else "control-coverage.json"
            cov = json.loads((clause_dir/file).read_text(encoding="utf8"))
            self.assertEqual(set(cov["eligible"]+cov["skipped"]), set(cases.REQUESTS+cases.FOLLOWUP))
            self.assertFalse(set(cov["eligible"]) & set(cov["skipped"]))
            rows = records("clause",name,len(cov["eligible"]))
            self.assertEqual([r["case"] for r in rows],cov["eligible"])
            self.assertTrue(all(r["revision"]==18 and r["arm"]==arm and r["exclusive_sources"]
                                and r["listed"] for r in rows))
            approvals = [json.loads(line) for line in (clause_dir/(name+"-approvals.jsonl"))
                         .read_text(encoding="utf8").splitlines()]
            self.assertEqual([(r["case"],r["arm"]) for r in approvals],[(r["case"],arm) for r in rows])
            for counts in approvals:
                self.assertEqual(set(counts),{"case","arm","requested","rejected","wait_ms"})
                self.assertEqual(counts["requested"],counts["rejected"])
                self.assertGreaterEqual(counts["wait_ms"],0)
            if arm=="clause":
                self.assertFalse(cov["skipped"])
                web_trial = rows
            else:
                shared = [r for r in web_trial if r["case"] in cov["eligible"]]
                self.assertEqual(runner.web_pairs(shared+rows)["pairs"],len(rows))
        coverage = json.loads((root/"json-review-20261215/coverage.json").read_text(encoding="utf8"))
        self.assertEqual(set(coverage["eligible"]+coverage["skipped"]),set(cases.REQUESTS))
        self.assertFalse(set(coverage["eligible"]) & set(coverage["skipped"]))
        def validate_outputs(rows):
            for row in rows:
                calls = row.get("calls",row.get("tools",[]))
                labels = row["calculations"]
                if labels is not None:
                    self.assertEqual(len(labels),calls.count("run_python"))
                    for event in labels:
                        self.assertEqual(set(event),{"result","review"})
                        self.assertIn(event["result"],("matches","other_json","not_json","unknown","error"))
                        self.assertIs(type(event["review"]),bool)
                if row["arm"] in runner.BARE_ARMS and "raw_answer_ok" in row:
                    if row["unboxed"]:
                        self.assertTrue(row["stream_seen"])
                    else:
                        self.assertEqual(row["raw_answer_ok"],row["answer_ok"])
        for prefix, arm in (("","json-review"),("bare-","bare-json"),("combined-","combined")):
            group = []
            for name, expected in (("requests",cases.REQUESTS[:len(cases.WEB_TASKS)]),
                                   ("validation",cases.REQUESTS[len(cases.WEB_TASKS):]),
                                   ("practice",cases.PRACTICE)):
                rows = records("json-review",prefix+name,2*len(expected))
                self.assertEqual({(r["arm"],r["case"]) for r in rows},
                                 {(a,c) for a in ("selective",arm) for c in expected})
                group.extend(rows)
            validate_outputs(group)
            if arm == "combined":
                combined_cli = group
            self.assertEqual(runner.paired_summary(group)["pairs"],len(group)//2)
            static = records("json-review",prefix+"archive",len(runner.ARCHIVE))
            self.assertEqual({(r["case"],r["arm"]) for r in static},{(c,arm) for c in runner.ARCHIVE})
        web_batches = {}
        for name,arm in (("web-json","json-review"),("web-control","selective"),("web-bare","bare-json")):
            batch = records("json-review",name,len(coverage["eligible"]))
            self.assertEqual([r["case"] for r in batch],coverage["eligible"])
            self.assertTrue(all(r["arm"]==arm and r["exclusive_sources"] and r["listed"] for r in batch))
            validate_outputs(batch)
            web_batches[arm] = batch
        for arm in ("bare-json","json-review"):
            self.assertEqual(runner.web_pairs(web_batches["selective"]+web_batches[arm])["pairs"],
                             len(coverage["eligible"]))
        complete = json.loads((root/"json-review-20261215/combined-coverage.json").read_text(encoding="utf8"))
        self.assertEqual(complete,{"eligible":list(cases.REQUESTS),"skipped":[]})
        combined = records("json-review","web-combined",len(cases.REQUESTS))
        self.assertEqual([r["case"] for r in combined],complete["eligible"])
        self.assertTrue(all(r["arm"]=="combined" and r["revision"]==17
                            and r["exclusive_sources"] and r["listed"] for r in combined))
        validate_outputs(combined)
        shared = [r for r in combined if r["case"] in coverage["eligible"]]
        self.assertEqual(runner.web_pairs(web_batches["selective"]+shared)["pairs"],len(shared))
        originals = {r["case"]:r["answer_ok"] for r in web_batches["selective"]}
        for name in ("replay","stream-replay-before","stream-replay-after"):
            path = root/"json-review-20261215"/(name+".jsonl")
            rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
            self.assertEqual(len(rows),len(originals))
            self.assertEqual({r["case"]:r["answer_before"] for r in rows},originals)
            for row in rows:
                fields = {"case","answer_before","answer_after","unboxed"}
                if name.startswith("stream"):
                    fields.update(("intended","unchanged_meta","consistent"))
                    self.assertTrue(row["unchanged_meta"] and row["consistent"])
                self.assertEqual(set(row),fields)
                if name == "stream-replay-after":
                    self.assertTrue(row["intended"])
                if not row["unboxed"]:
                    self.assertEqual(row["answer_before"],row["answer_after"])
        followup = records("json-review","followup",2*len(cases.FOLLOWUP))
        self.assertEqual({(r["arm"],r["case"]) for r in followup},
                         {(a,c) for a in ("selective","combined") for c in cases.FOLLOWUP})
        validate_outputs(followup)
        self.assertEqual(runner.paired_summary(followup)["pairs"],len(cases.FOLLOWUP))
        daily = records("json-review","daily",len(cases.NAMES))
        self.assertEqual({(r["case"],r["arm"]) for r in daily},{(c,"combined") for c in cases.NAMES})
        wrapper = json.loads((root/"json-review-20261215/review-wrapper.jsonl").read_text(encoding="utf8"))
        self.assertEqual(set(wrapper),{"case","extra_chars","exact","contains","exact_fence"})
        related = [r for r in combined_cli if r["arm"]=="combined" and r["case"]==wrapper["case"]]
        self.assertEqual(len(related),1)
        self.assertTrue(related[0]["regression"] and wrapper["contains"])
        self.assertFalse(wrapper["exact"] or wrapper["exact_fence"])
        self.assertGreater(wrapper["extra_chars"],0)
        source_rows = []
        for name, expected in (("requests",cases.REQUESTS[:len(cases.WEB_TASKS)]),
                               ("validation",cases.REQUESTS[len(cases.WEB_TASKS):]),
                               ("practice",cases.PRACTICE)):
            rows = records("review",name,len(expected)*2)
            self.assertEqual({(r["arm"],r["case"]) for r in rows},
                             {(a,c) for a in ("paths","selective") for c in expected})
            source_rows.extend(rows)
        paired = runner.paired_summary(source_rows)
        self.assertEqual(paired["pairs"],len(cases.REQUESTS+cases.PRACTICE))
        for name, expected in (("daily",cases.NAMES),("archive",runner.ARCHIVE)):
            rows = records("review",name,len(expected))
            self.assertEqual({(r["case"],r["arm"]) for r in rows},{(c,"selective") for c in expected})
        indexed = {(r["arm"],r["case"]):r for r in source_rows}
        for name in ("structure","practice-structure"):
            lines = (root/"review-20261215"/(name+".jsonl")).read_text(encoding="utf8").splitlines()
            seen = set()
            for line in lines:
                rec = json.loads(line)
                self.assertEqual(set(rec),{"arm","case","before","after","exact","post_calls",
                                           "regression","rescued"})
                key = rec["arm"],rec["case"]
                self.assertNotIn(key,seen)
                seen.add(key)
                original = indexed[key]
                self.assertTrue(original["reviews"])
                for field in ("regression","rescued"):
                    self.assertEqual(rec[field],original[field])
        coverage = json.loads((root/"review-20261215/coverage.json").read_text(encoding="utf8"))
        web = records("review","web",len(coverage["eligible"]))
        self.assertFalse(set(coverage["eligible"]) & set(coverage["skipped"]))
        self.assertEqual(set(coverage["eligible"]+coverage["skipped"]),set(cases.REQUESTS))
        self.assertEqual([r["case"] for r in web],coverage["eligible"])
        for r in web:
            self.assertEqual((r["arm"],r["revision"]),("selective",14))
            self.assertTrue(r["exclusive_sources"] and r["listed"])
        for r in source_rows+web:
            self.assertEqual(r["regression"],r["draft_ok"] is True and not r["answer_ok"])
            self.assertEqual(r["rescued"],r["draft_ok"] is False and r["answer_ok"])
            if r.get("source_review")=="clean":
                self.assertFalse(r.get("reviews",r.get("review")))
                self.assertTrue(r["text_input"]["ready"])
                self.assertEqual(r["text_input"]["calls"],1)
        for arm, extra in (("snapshot","workflow"),("streams","workflow"),("paths","evaluation")):
            prefix = "" if arm=="snapshot" else arm+"-"
            suites = {"fresh":cases.FRESH, "validation":cases.VALIDATION,
                      extra:cases.EVALUATION if extra=="evaluation" else cases.UNSEEN+cases.TRACES}
            cli = []
            for name, names in suites.items():
                rows = records("snapshot",prefix+name,2*len(names))
                self.assertEqual({(r["case"],r["arm"]) for r in rows},
                                 {(case,a) for case in names for a in ("fallback",arm)})
                cli.extend(rows)
            paired = runner.paired_summary(cli)
            self.assertEqual(paired["pairs"],len(cli)//2)
            static = records("snapshot",prefix+"archive",len(runner.ARCHIVE))
            self.assertEqual({(r["case"],r["arm"]) for r in static},{(c,arm) for c in runner.ARCHIVE})
            self.assertFalse(any(r["input_calls"] or r["text_input"] for r in static))
            for r in cli+static:
                if r.get("text_input"):
                    self.assertLessEqual(set(r["text_input"]), {"ready","count","calls","unavailable"})
                    self.assertLessEqual(r["text_input"]["calls"],r["calls"].count("run_python"))
        for suffix in ("","-reverse"):
            before = records("snapshot","web-fallback"+suffix,len(cases.WEB_TASKS))
            after = records("snapshot","web-paths"+suffix,len(cases.WEB_TASKS))
            for arm, rows in (("fallback",before),("paths",after)):
                self.assertEqual({r["case"] for r in rows},set(cases.WEB_TASKS))
                self.assertTrue(all(r["arm"]==arm and r["revision"]==13 for r in rows))
            summary = runner.web_pairs(before+after)
            self.assertEqual(summary["pairs"],len(cases.WEB_TASKS))
            self.assertEqual(summary["all_attempts"]["paths"]["text_inputs"]["tracked"],len(after))
        repeat = records("snapshot","bom-evaluation",2*len(cases.EVALUATION))
        self.assertEqual(runner.paired_summary(repeat)["pairs"],len(cases.EVALUATION))
        self.assertEqual({r["case"] for r in repeat},set(cases.EVALUATION))
        static = records("snapshot","bom-archive",len(runner.ARCHIVE))
        self.assertEqual({(r["case"],r["arm"]) for r in static},{(c,"paths") for c in runner.ARCHIVE})
        batch = records("reads", "batch", 12)
        self.assertEqual(runner.paired_summary(batch)["pairs"], 6)
        self.assertEqual(runner.paired_summary(records("reads","worker-pairs",6))["pairs"], 3)
        full = cohort | set(cases.EXTENDED)
        workflow = set(cases.UNSEEN + cases.TRACES)
        contract = records("contract","full",16)
        self.assertEqual({r["case"] for r in contract},full)
        split = records("contract","pairs",16)
        self.assertEqual({r["case"] for r in split},workflow|set(cases.FRESH))
        self.assertEqual(runner.paired_summary(split)["pairs"],8)
        filenames = records("contract","filenames",16)
        self.assertEqual({r["case"] for r in filenames},set(cases.WEB_TASKS))
        self.assertEqual({r["arm"] for r in filenames},{"contract","longfiles"})
        self.assertEqual(runner.paired_summary(filenames)["pairs"],8)
        for case in cases.WEB_TASKS:
            variants = [r for r in filenames if r["case"] == case]
            self.assertEqual(len({(r["route"], r["read_first"], r["listed"]) for r in variants}),1)
        live = records("contract","web",16)
        title_pairs = records("titles","pairs",16)
        title_full = records("titles","full",16)
        requests = records("sources","requests",16)+records("sources","requests-test",6)
        web_sources = records("sources","web",10)
        coverage = json.loads((root/"sources-20261215/coverage.json").read_text(encoding="utf8"))
        self.assertEqual(coverage["eligible"],[r["case"] for r in web_sources])
        self.assertEqual(coverage["skipped"],["request_build_history"])
        self.assertCountEqual(coverage["eligible"]+coverage["skipped"],cases.REQUESTS)
        for r in web_sources:
            self.assertEqual((r["arm"],r["revision"]),("sources",10))
            self.assertTrue(r["exclusive_sources"] and r["listed"] and r["opened"] and r["state_ok"])
            self.assertEqual(r["startup"]["title_requests"],0)
            self.assertEqual(sum(s["prompt"]+s["output"] for s in r["step_costs"].values()),r["tokens"])
            self.assertEqual(sum(s["calls"] for s in r["step_costs"].values()),len(r["tools"]))
            self.assertTrue(set(r["tools"]) <= {"read","grep","run_python"})
        for cohort_name, cases_expected in (("archive",runner.ARCHIVE),("projects",cases.PROJECTS)):
            group = records("sources",cohort_name,len(cases_expected))
            self.assertEqual([r["case"] for r in group], list(cases_expected))
            self.assertTrue(all(r["arm"]=="sources" for r in group))
            for row in group:
                if row["status"]=="timeout":
                    self.assertIsNone(row["total_tokens"])
                    self.assertGreater(row["partial_total"],0)
                    self.assertFalse(row["passed"])
        self.assertEqual({r["case"] for r in requests},set(cases.REQUESTS))
        paired = runner.paired_summary(requests)
        self.assertEqual(paired["pairs"],11)
        for arm, summary in paired["all_attempts"].items():
            self.assertEqual(summary["main_cache"]["missing"],0)
            self.assertEqual(summary["main_cache"]["observed"]["total"],summary["tokens"])
            self.assertEqual(summary["review_generations"]["missing"],0)
            self.assertEqual(summary["review_outcomes"]["unknown"],0)
            costs = summary["review_generations"]["observed"]
            self.assertEqual(summary["review_outcomes"]["tokens"],costs["prompt"]+costs["output"])
            self.assertEqual(summary["source_requests"]["restricted"],10 if arm=="sources" else 0)
        for r in requests:
            self.assertEqual(r["startup"]["title_requests"],0)
            if r["exclusive_sources"]:
                self.assertTrue(r["read_first"] and r["listed"] and r["opened"])
                self.assertEqual(r["route"],"read")
                self.assertNotIn("skill-catalog",r["startup"]["context_chars"])
                self.assertFalse(r["reviews"] or r["skill_count"])
                self.assertTrue(set(r["calls"]) <= {"read","grep","run_python"})
        values_full = records("inputs","full",16)
        self.assertEqual({r["case"] for r in values_full},full)
        self.assertEqual(runner.paired_summary(title_full+values_full)["pairs"],16)
        values_pairs = records("inputs","cli-files",16)+records("inputs","validation",8)
        self.assertEqual({r["case"] for r in values_pairs},set(cases.WEB_TASKS+cases.VALIDATION))
        self.assertEqual(runner.paired_summary(values_pairs)["pairs"],12)
        for r in values_full+values_pairs:
            self.assertEqual(r["startup"]["title_requests"],0)
            self.assertIsInstance(r["approval_requests"],int)
            self.assertEqual(sum(s["prompt"]+s["output"] for s in r["generations"]),r["total_tokens"])
        trial = records("scope","full",16)
        validation = records("scope","validation",8)
        self.assertEqual({r["case"] for r in trial},full)
        self.assertEqual({r["case"] for r in validation},set(cases.VALIDATION))
        self.assertEqual(runner.paired_summary(validation)["pairs"],4)
        self.assertEqual(runner.approval_summary(validation),
                         dict(observed=8,missing=0,requested=2,sessions=2,passed_with_request=2))
        self.assertIsNone(runner.approval_summary(title_full)["requested"])
        expected_hash = runner.hashlib.sha256(runner.SCOPE_TRIAL.read_bytes().replace(b"\r\n",b"\n")).hexdigest()
        self.assertEqual({r["arm"] for r in trial},{"candidate"})
        for row in trial+validation:
            self.assertEqual(row["runtime_policy"],"fallback")
            self.assertEqual(row["rules_sha256"]==expected_hash,row["arm"]=="candidate")
            if row.get("startup"):
                self.assertEqual(row["startup"]["title_requests"],0)
        self.assertEqual({r["case"] for r in title_full}, full)
        self.assertEqual(runner.paired_summary(title_pairs)["pairs"], 8)
        before = records("titles","web-before",8)
        fallback = records("titles","web-fallback",8)
        presentation = records("titles","web-json",8)
        self.assertEqual([{k:v for k,v in r.items() if k!="startup"} for r in before],
                         [r for r in live if r["arm"]=="contract"])
        for cohort_rows in (before+fallback, fallback+presentation):
            self.assertEqual(runner.paired_summary(cohort_rows)["pairs"], 8)
            self.assertEqual({r["case"] for r in cohort_rows}, set(cases.WEB_TASKS))
        for row in title_pairs + title_full + before + fallback + presentation:
            enabled = row["arm"] == "contract"
            first = row["startup"]
            self.assertEqual(first["title_requests"],int(enabled))
            self.assertEqual(first["generated_titles"],int(enabled))
            self.assertEqual(first["title_ms"] is not None,enabled)
            self.assertEqual(first["fallback_titles"],1)
            self.assertGreater(first["first_message_ms"],0)
            self.assertTrue(all(type(n) is int for n in first["context_chars"].values()))
        self.assertEqual(runner.startup_summary(fallback)["title_ms"],None)
        self.assertEqual(runner.startup_summary([{}])["title_requests"],None)
        initial = {r["case"]:r["startup"]["context_chars"]["system"] for r in fallback}
        for r in presentation:
            self.assertEqual(r["revision"],9)
            self.assertEqual(r["startup"]["context_chars"]["system"] + r["omitted_ui_chars"],
                             initial[r["case"]])
        self.assertEqual(sum(r["omitted_ui_chars"] > 0 for r in presentation),7)
        self.assertEqual({r["case"] for r in live},set(cases.WEB_TASKS))
        self.assertEqual(runner.paired_summary(live)["pairs"],8)
        for row in live:
            self.assertTrue(row["state_ok"])
            self.assertEqual(row["revision"],8)
            self.assertEqual(row["opened"],True if row["listed"] else None)
            self.assertEqual(sum(v["steps"] for v in row["step_costs"].values()),row["steps"])
            self.assertEqual(sum(v["prompt"]+v["output"] for v in row["step_costs"].values()),row["tokens"])
            self.assertEqual(sum(v["calls"] for v in row["step_costs"].values()),len(row["tools"]))
        path = root / "contract-20261215/archive-costs.jsonl"
        costs = [json.loads(s) for s in path.read_text().splitlines()]
        self.assertEqual([r["case"] for r in costs],list(runner.ARCHIVE))
        for row in costs:
            self.assertEqual(set(row),{"case","arm","round","step_costs"})
            original = next(r for r in contract if r["case"] == row["case"])
            self.assertEqual((row["arm"],row["round"]),(original["arm"],original["round"]))
            original["step_costs"] = row["step_costs"]
        for row in split + filenames + contract[:len(costs)]:
            totals = row["step_costs"]
            self.assertTrue(set(totals) <= {"other_tools","python","response","mixed"})
            for item in totals.values():
                self.assertEqual(set(item),{"steps","model_ms","call_ms","calls","prompt","output"})
                self.assertTrue(all(type(n) is int and n>=0 for n in item.values()))
            self.assertEqual(sum(n["steps"] for n in totals.values()),row["steps"])
            self.assertEqual(sum(n["calls"] for n in totals.values()),len(row["calls"]))
            self.assertEqual(sum(n["prompt"]+n["output"] for n in totals.values()),row["total_tokens"])
            self.assertEqual(sum(n["model_ms"] for n in totals.values()),
                             sum(g["model_ms"] for g in row["generations"]))
        confirmation = records("reads","confirmation",16)
        self.assertEqual({r["case"] for r in confirmation},full)
        self.assertEqual({r["arm"] for r in confirmation},{"staged"})
        partial_path = root / "reads-20261215/partial.jsonl"
        counters = [json.loads(line) for line in partial_path.read_text().splitlines()]
        self.assertEqual(len(counters),1)
        joined = runner.attach_partial(confirmation,counters)
        self.assertIsNone(runner.summarize(joined)["staged"]["tokens"])
        self.assertEqual(runner.summarize(joined)["staged"]["token_lower_bound"],
                         sum(r["total_tokens"] or 0 for r in confirmation) + counters[0]["partial_total"])
        fresh = records("reads","fresh",6)
        self.assertEqual({r["case"] for r in fresh},set(cases.FRESH))
        self.assertEqual(runner.paired_summary(fresh)["pairs"],3)
        self.assertEqual({r["arm"] for r in fresh},{"bounded","staged"})
        for r in fresh:
            self.assertEqual(r["listed"],r["case"] != "build_history")
            self.assertEqual(r["read_first"],r["arm"] == "staged" and r["listed"])
        web_trials = records("reads","web",15)
        audit = [json.loads(line) for line in (root / "reads-20261215/web-audit.jsonl").read_text().splitlines()]
        for row, check in zip(web_trials,audit,strict=True):
            self.assertEqual(set(check),{"case","arm","original_pass","flags","passed"})
            self.assertEqual((row["arm"],row["case"],row["passed"]),
                             (check["arm"],check["case"],check["original_pass"]))
            self.assertEqual(check["passed"],row["passed"] and not check["flags"])
        self.assertEqual([(r["arm"],r["case"]) for r in audit if r["original_pass"] != r["passed"]],
                         [("worker","retention")])
        self.assertEqual({(r["arm"],r["case"]) for r in web_trials},
                         {(a,c) for a in ("bounded","worker","staged") for c in workflow})
        for r in web_trials:
            self.assertEqual(r["revision"], 6 if r["arm"] == "bounded" else 8)
            self.assertTrue(r["listed"] and r["state_ok"])
            self.assertEqual(r["turn_seconds"], r["seconds"])
            if r["revision"] == 8:
                self.assertEqual(r["read_guard"]["checks"],r["tools"].count("read"))
            if r["arm"] == "staged":
                self.assertTrue(r["opened"])
                self.assertEqual(r["tools"][0],"read")
        for arm in ("worker", "staged", "data"):
            trial = records("reads",arm,16)
            self.assertEqual({r["case"] for r in trial},full)
            self.assertEqual({r["arm"] for r in trial},{arm})
            if arm != "worker":
                pairs = records("reads",arm+"-pairs",10)
                self.assertEqual({r["case"] for r in pairs},workflow)
                self.assertEqual(runner.paired_summary(pairs)["pairs"],5)
                trial += [r for r in pairs if r["arm"] == arm]
            for r in trial:
                if r["read_guard"]:
                    self.assertEqual(r["read_guard"]["checks"], r["calls"].count("read"))
                    self.assertTrue(0 < r["read_guard"]["processes"] <= r["read_guard"]["checks"])
                self.assertEqual(r["read_first"], arm == "staged" and r["listed"])
                self.assertEqual(r.get("data_only",False), arm == "data" and r["listed"])
                if r["read_first"] and r["opened"]:
                    self.assertEqual(runner.read_summary([r])["python_before_read_or_grep"],0)
                if r.get("data_only"):
                    self.assertTrue(set(r["calls"]) <= {"read","grep"})
        measurements = [json.loads(line) for line in (root / "reads-20261215/costs.jsonl").read_text().splitlines()]
        self.assertEqual(len(measurements), 36)
        self.assertEqual({(r["round"], r["arm"], r["count"]) for r in measurements},
                         {(n,arm,k) for n in range(1,7) for arm in ("worker","bounded") for k in (1,5,8)})
        for row in measurements:
            self.assertEqual(set(row), {"round","arm","count","ms","processes"})
            self.assertGreater(row["ms"], 0)
            self.assertLessEqual(row["processes"], row["count"])
            self.assertGreater(row["processes"], 0)
        discovery = records("catalog", "catalog", 10) + records("catalog", "projects", 6)
        plain = records("catalog", "plain", 16)
        self.assertEqual({r["case"] for r in plain}, cohort | set(cases.EXTENDED))
        short = records("catalog", "plain-projects", 3)
        self.assertEqual({r["case"] for r in short}, set(cases.PROJECTS))
        check = records("catalog", "index", 14)
        report = runner.paired_summary(check)
        self.assertEqual(report["pairs"], 7)
        self.assertEqual(report["both_passed_pairs"], 5)
        self.assertEqual(len(report["missing_usage"]), 1)
        self.assertEqual({r["case"] for r in check}, set(runner.ARCHIVE + ("codec","calibration","seminar") + cases.FIELD))
        for task in {r["case"] for r in check} - set(cases.FIELD):
            first = [r["arm"] == "bounded" for r in discovery if r["case"] == task]
            second = [r["arm"] == "bounded" for r in check if r["case"] == task]
            self.assertEqual(first, second[::-1])
        self.assertEqual(runner.paired_summary(discovery)["pairs"],8)
        for row in discovery + plain + short + check:
            if row["route"] is None:
                self.assertIsNone(row["catalog_chars_saved"])
            else:
                self.assertEqual(row["catalog_chars_saved"] > 0, row["arm"] in ("compact", "index"))
            if "generations" in row:
                self.assertEqual(len(row["generations"]), row["steps"])
                self.assertEqual(sum(step["prompt"] + step["output"] for step in row["generations"]),
                                 row["main_total"])
                for step in row["generations"]:
                    self.assertLessEqual(set(step), {"prompt", "output", "model_ms", "reasoning_block"})
        for folder, name in (("rules","repeat"),("guard4","runs"),("format","daily")):
            self.assertEqual({r["case"] for r in records(folder,name,12)},cohort)
        for folder, size in (("rules",6),("guard4",4),("format",4)):
            records(folder,"web",size)
        records("guard4","replay",6)
        records("format","extended",4)
        listed = records("listed","paired",12)
        all_cases = cohort | set(cases.EXTENDED)
        self.assertEqual({r["case"] for r in records("listed","full",16)},all_cases)
        unseen = records("listed","unseen",6)
        self.assertEqual({r["case"] for r in unseen},set(cases.UNSEEN))
        self.assertEqual(runner.paired_summary(unseen)["pairs"],3)
        direct = records("listed","bounded",16)
        self.assertEqual({r["case"] for r in direct},all_cases)
        for row in direct:
            if "main_total" in row:
                self.assertEqual(row["main_total"], row["total_tokens"])
                self.assertEqual(row["main_input_excluding_cache_reads"] + row["main_cache_read"],
                                 row["input_tokens"])
        paired = records("listed","bounded-pairs",6)
        self.assertEqual(runner.paired_summary(paired)["pairs"],3)
        self.assertEqual({r["case"] for r in paired}, set(cases.UNSEEN))
        browser = records("listed","web",3)
        self.assertEqual({r["case"] for r in browser}, set(cases.UNSEEN))
        self.assertTrue(all(r["listed"] for r in browser))
        self.assertEqual(runner.paired_summary(listed)["pairs"],6)
        with self.assertRaises(ValueError):
            runner.paired_summary(listed[1:])
        with self.assertRaises(ValueError):
            runner.paired_summary(listed + listed[:1])
        missing = [dict(listed[0], total_tokens=None), *listed[1:]]
        report = runner.paired_summary(missing)
        for arm in ("scoped","listed"):
            self.assertEqual(report["matched_usage"][arm]["attempts"],5)
            self.assertEqual(report["all_attempts"][arm]["attempts"],6)
        for folder, count in (("rules",16),("format",18)):
            pairs = records(folder,"paired",count)
            self.assertEqual(runner.paired_summary(pairs)["pairs"], count // 2)

    def test_python_syntax_error_is_diagnostic_only(self):
        message = "Error: Chặn (rào chắn run_python): code không phân tích được (lỗi cú pháp dòng 3)"
        rows = [{"type":"tool_result","status":"error","result":message},
                {"type":"tool_result","status":"completed","result":message},
                {"type":"tool_result","status":"error","result":"Error: Chặn (rào chắn run_python): permission"},
                {"type":"text","status":"error","result":message}]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            path.write_text("".join(json.dumps(r)+"\n" for r in rows))
            self.assertEqual(runner.events_summary(path), (None,None,2,1))

    def test_efficiency_requires_success_usage_and_no_increase_in_any_cost(self):
        a = dict(seconds=2, total_tokens=85, steps=2, calls=["read"], passed=True, duplicates=0, reviews=0)
        self.assertEqual(runner.compare_efficiency(a, a), "equal")
        for key, value in (("seconds",3), ("total_tokens",86), ("steps",3), ("calls",["read","grep"]),
                           ("duplicates",1), ("reviews",1)):
            b = {**a,key:value}
            self.assertEqual(runner.compare_efficiency(a, b), "worse")
            self.assertEqual(runner.compare_efficiency(b, a), "better")
        self.assertEqual(runner.compare_efficiency(a,dict(a,seconds=1,steps=3)), "tradeoff")
        self.assertEqual(runner.compare_efficiency(a,dict(a,seconds=1,passed=False)), "not_both_passed")
        self.assertEqual(runner.compare_efficiency(a,dict(a,seconds=1,total_tokens=None)), "missing_usage")

    def test_paired_costs_exclude_both_members_when_one_usage_is_missing(self):
        old = dict(arm="previous", rules_sha256="a", case="task", round=1, calls=[], passed=False,
                   scope_ok=True, steps=2, seconds=180, total_tokens=None, duplicates=0, unrelated_skills=0,
                   reviews=0, regression=False, rescued=False, status="timeout")
        new = dict(old, arm="candidate", rules_sha256="b", seconds=4, total_tokens=40, passed=True, status=0)
        rows = [old, new, dict(old, round=2, status=0, passed=True, total_tokens=51, seconds=3),
                dict(new, round=2, passed=False, total_tokens=38)]
        report = runner.paired_summary(rows)
        self.assertEqual((report["gains"],report["losses"],report["candidate_faster"]), (1,1,1))
        self.assertEqual(report["all_attempts"]["previous"]["timeouts"], 1)
        incomplete = dict(old,partial_steps=1,partial_total=20,partial_output=3,partial_model_ms=110)
        extra = {k:v for k,v in incomplete.items() if k.startswith("partial_") or k in ("case","arm","round")}
        self.assertEqual(runner.attach_partial([old],[extra]), [incomplete])
        self.assertNotIn("partial_total",old)
        for bad in ([extra,extra],[dict(extra,text="private")],[dict(extra,partial_steps=3)],
                    [dict(extra,partial_total=2)],[dict(extra,round=2)],[dict(extra,arm="candidate")]):
            with self.assertRaises(ValueError):
                runner.attach_partial(rows,bad)
        trial = runner.summarize([incomplete, rows[2]])["previous"]
        self.assertIsNone(trial["tokens"])
        self.assertEqual(trial["token_lower_bound"],71)
        self.assertEqual(trial["observed_tokens"],51)
        self.assertEqual(trial["generations"]["partial_model_ms"],110)
        self.assertEqual(trial["generations"]["partial_sessions"],1)
        self.assertIsNone(runner.summarize([old])["previous"]["token_lower_bound"])
        self.assertEqual(runner.summarize([dict(incomplete,total_tokens=25)])["previous"]["token_lower_bound"],25)
        self.assertEqual(report["both_passed_pairs"], 0)
        self.assertEqual(report["both_passed"], {})
        mixed = runner.paired_summary(rows + [dict(r, round=3, passed=True, seconds=t, status=0)
                                             for r, t in zip(rows[:2], (4, 3))])
        self.assertEqual(mixed["both_passed_pairs"], 1)
        self.assertEqual(mixed["efficiency"]["missing_usage"], 1)
        self.assertEqual(mixed["efficiency"]["not_both_passed"], 2)
        self.assertEqual(mixed["candidate_faster_when_both_pass"], 1)
        self.assertIsNone(mixed["both_passed"]["previous"]["tokens"])
        self.assertEqual(report["matched_usage"]["candidate"]["tokens"], 38)
        self.assertEqual(report["matched_usage"]["previous"]["tokens"], 51)
        for bad in (rows[:3], rows+[new], rows[:3]+[dict(rows[3], rules_sha256="c")],
                    rows[:3]+[dict(rows[3], runtime_policy="fallback")]):
            with self.assertRaises(ValueError):
                runner.paired_summary(bad)

    def test_read_sequences_do_not_infer_a_successful_write(self):
        first = {"tool":"read", "input":{"path":"a","offset":0}}
        same = {"tool":"read", "input":{"offset":0,"path":"a"}}
        next_page = {"tool":"read", "input":{"offset":8,"path":"a"}}
        calls = [first, same, next_page, {"tool":"apply_patch"}, first, same, next_page]
        self.assertEqual(runner.repeat_reads(calls),
                         {"reread_without_write":2, "reread_after_write_call":2})

    def test_new_work_samples(self):
        self.assertTrue(cases.workshop_ok('{"before":[2,20],"after":[2,40],"reason":"Số ở giữa không đổi."}'))
        self.assertFalse(cases.workshop_ok('{"before":[2,20],"after":[2,20],"reason":"Số ở giữa."}'))
        for name, good, bad in (("selection", "iris", "sand"),
                                ("rotation", '["amber","bay","cedar"]', '["amber","bay"]')):
            spec = runner.daily(name)
            self.assertTrue(spec["grade"](good, {}, None))
            self.assertFalse(spec["grade"](bad, {}, None))
            self.assertFalse(spec["grade"]("`"+good+"`", {}, None))
        spec = runner.daily("migration")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            before = spec["setup"](ws)
            self.assertFalse(spec["grade"]("DONE", {}, ws))
            for file in spec["writes"]:
                body = before[file].decode().replace("ticks", "milliseconds")
                body = body.replace('"milliseconds"', '"ticks"').replace('" milliseconds"', '" ticks"')
                (ws/file).write_text(body, encoding="utf8")
            self.assertTrue(spec["grade"]("DONE", {}, ws))
            (ws/"stats.py").write_bytes(before["stats.py"])
            self.assertFalse(spec["grade"]("DONE", {}, ws))

    def test_comparison_loads_fixed_git_revision_without_network(self):
        with patch.object(runner.subprocess, "check_output", side_effect=[b"prior\r\n", b"new\n"]) as git:
            pair = runner.rule_versions()
            self.assertEqual(pair["previous"], b"prior\n")
            self.assertNotEqual(pair["candidate"], pair["previous"])
            self.assertEqual([c.args[0] for c in git.call_args_list],
                             [["git","show",sha + ":harness/SYSTEM.md"]
                              for sha in (runner.PREVIOUS, runner.CANDIDATE)])
        self.assertEqual(set(runner.RULES_PAIR.values()), {runner.POLICIES["scoped"]})
        with patch.object(runner.subprocess, "check_output", return_value=b"before") as git:
            pair = runner.rule_versions(working=True)
            self.assertEqual(pair["candidate"], (runner.ROOT/"harness/SYSTEM.md").read_bytes().replace(b"\r\n",b"\n"))
            git.assert_called_once_with(["git","show",runner.PREVIOUS + ":harness/SYSTEM.md"],cwd=runner.ROOT)

    def test_public_daily_evidence(self):
        folder = runner.ROOT / "results/published/daily-20261215"
        runner.comparison(folder)
        seen = set()
        for source in ("first", "challenge", "precise", "stable", "brief", "local", "strict", "transfer"):
            path = folder / (source + ".jsonl")
            for line in path.read_text(encoding="utf8").splitlines():
                row = json.loads(line)
                key = (row["arm"], row["case"], row["round"])
                self.assertNotIn(key, seen)
                seen.add(key)
                self.assertFalse(set(row) & {"prompt", "answer", "arguments", "cwd", "input", "trace"})
                complete = row["status"] == 0 and row["stop"] == "completed" and not row.get("malformed")
                self.assertEqual(row["passed"], bool(complete and row["scope_ok"] and
                                 row["answer_ok"] and not row["unrelated_skills"]), key)
                if row["total_tokens"] is not None:
                    self.assertEqual(row["total_tokens"], row["input_tokens"] + row["all_output_tokens"], key)
                self.assertEqual(row["skill_count"], row["calls"].count("skill"))
        self.assertEqual(len(seen), 84)
        confirm = [json.loads(line) for line in (folder / "confirmation.jsonl").read_text().splitlines()]
        web = [json.loads(line) for line in (folder / "web.jsonl").read_text().splitlines()]
        self.assertEqual({r["case"] for r in confirm}, {key[1] for key in seen})
        self.assertEqual(len(confirm), 12)
        self.assertEqual(len(web), 4)
        for row in confirm + web:
            self.assertFalse(set(row) & {"prompt", "answer", "arguments", "cwd", "input", "trace"})
            self.assertIsInstance(row["passed"], bool)
            if row["passed"]:
                self.assertTrue(all(row.get(k, True) for k in ("scope_ok","answer_ok","state_ok")))
                self.assertFalse(row.get("unrelated_skills"))
                self.assertFalse(row.get("blocked"))
        self.assertEqual(sum(r["answer_ok"] for r in confirm), 12)
        self.assertEqual(sum(r["passed"] for r in confirm), 11)
        self.assertEqual(sum(r["passed"] for r in web), 3)

    def test_comparison_never_substitutes_a_retry_or_drops_a_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for title in ("first","challenge","precise","stable","brief","local","strict"):
                (path / (title + ".jsonl")).touch()
            p = path / "first.jsonl"
            rows = [dict(arm=arm, case=case, round=1, calls=[], steps=1, seconds=1,
                         passed=True, total_tokens=10, scope_ok=True, duplicates=0,
                         unrelated_skills=0, reviews=0, regression=False, rescued=False)
                    for arm in runner.POLICIES
                    for case in runner.ARCHIVE + cases.NAMES + cases.CHALLENGE]
            rows.append(dict(rows[0],round=2))
            rows[0].update(passed=False,status="timeout",total_tokens=None)
            p.write_text("".join(json.dumps(r)+"\n" for r in rows))
            report = runner.comparison(path)
            first = report["first_attempts"][rows[0]["arm"]]
            self.assertEqual((first["attempts"],first["passed"],first["tokens"]), (10,9,None))
            for arm in report["common_usage_subset"].values():
                self.assertEqual((arm["attempts"], arm["tokens"]), (9,90))
            p.write_text(p.read_text() + json.dumps(rows[0])+"\n")
            with self.assertRaisesRegex(ValueError,"Duplicate"):
                runner.comparison(path)
            p.write_text("")
            with self.assertRaisesRegex(ValueError,"same ten"):
                runner.comparison(path)

    def test_transfer_is_disjoint_and_strict(self):
        self.assertFalse(set(cases.TRANSFER) & set(cases.NAMES + cases.CHALLENGE + runner.ARCHIVE))
        for case, good, bad in [
            ("handoff", '["K2","K5"]', '["K2","K5","K9"]'),
            ("ledger", '{"p":672,"q":426}', '{"p":672.0,"q":426}'),
        ]:
            spec = runner.daily(case)
            self.assertTrue(spec["grade"](good, {}, None))
            self.assertFalse(spec["grade"](bad, {}, None))
            self.assertFalse(spec["grade"]("OK", {}, None))
            self.assertFalse(spec["writes"])
            self.assertNotIn("write", spec["tools"])

    def test_progress_only_shows_the_new_rollout_names_and_safe_counts(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tempfile,"gettempdir",return_value=tmp):
            key="dsh-daily-12345678"
            for name in (*cases.EDIT_ROLLOUT,"other_unlisted"):
                p=Path(tmp)/key/"1/homes/sampling-edit"/name/"events.jsonl"
                p.parent.mkdir(parents=True)
                p.write_text('{"type":"tool_call","tool":"read","input":"private"}\n')
            self.assertEqual(runner.progress(key),[
                dict(case=name,round=1,arm="sampling-edit",steps=0,tools=["read"],finished=False)
                for name in sorted(cases.EDIT_ROLLOUT)])

    def test_progress_can_follow_a_separate_second_round_of_layered_edits(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tempfile,"gettempdir",return_value=tmp):
            key="dsh-daily-12345678"
            p=Path(tmp)/key/"2/homes/in-place/cache_columns/events.jsonl"
            p.parent.mkdir(parents=True)
            p.write_text('{"type":"tool_call","tool":"edit","input":"private"}\n')
            self.assertEqual(runner.progress(key),[dict(case="cache_columns",round=2,arm="in-place",
                                                         steps=0,tools=["edit"],finished=False)])

    def test_progress_does_not_repeat_private_text_or_parse_unfinished_lines(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tempfile, "gettempdir", return_value=tmp):
            key = "dsh-daily-12345678"
            p = Path(tmp) / key / "1/homes/scoped/soc/events.jsonl"
            p.parent.mkdir(parents=True)
            p.write_text('{"type":"tool_call","tool":"read","input":"private"}\n'
                         '{"type":"text","text":"private"}\n{"type":"final"')
            self.assertEqual(runner.progress(key), [dict(case="soc",round=1,arm="scoped",
                                                        steps=0,tools=["read"],finished=False)])
            with self.assertRaises(ValueError):
                runner.progress("../elsewhere")
            with patch.object(runner, "ROOT", Path(tmp).resolve()):
                saved = Path(tmp) / "results/local" / key / "rows.jsonl"
                saved.parent.mkdir(parents=True)
                result = dict(case="soc", round=1, arm="scoped", status="timeout",
                              passed=False, text="private")
                saved.write_text(json.dumps(dict(result, round=2)) + "\n" + json.dumps(result))
                self.assertFalse(runner.progress(key)[0]["finished"])
                with saved.open("a") as stream:
                    stream.write("\n")
                self.assertEqual(runner.progress(key), [dict(case="soc",round=1,arm="scoped",
                    steps=0,tools=["read"],finished=True,status="timeout",passed=False)])

    def test_summary_keeps_failures_and_unknown_usage(self):
        row = dict(arm="x", case="case", calls=["read"], passed=True, scope_ok=True, steps=2,
                   seconds=1.2, total_tokens=40, duplicates=0, unrelated_skills=0, reviews=0,
                   regression=False, rescued=False)
        failed = dict(row, passed=False, scope_ok=False)
        stats = runner.summarize([row, failed])["x"]
        self.assertEqual((stats["consistent"], stats["passed"], stats["scope_failures"]), (0,1,1))
        self.assertEqual(stats["tokens_per_success"], 80)
        failed["total_tokens"] = None
        failed.update(status="timeout", seconds=180, calls=["read","read","glob","read"])
        stats = runner.summarize([row, failed])["x"]
        self.assertIsNone(stats["tokens"])
        self.assertEqual((stats["missing_usage"], stats["timeouts"], stats["observed_tokens"]), (1,1,40))
        self.assertEqual((stats["longest_same_tool"], stats["slowest_seconds"]), (2,180))
        self.assertEqual(runner.longest_streak([]), 0)

    def test_cache_costs_keep_only_consistent_model_usage(self):
        r = dict(main_cache_read=800,main_input_excluding_cache_reads=45,main_total=900)
        bad = [dict(r,main_total=840),dict(r,main_cache_read=None),dict(r,main_total=-1),{}]
        self.assertIsNone(runner.cache_summary(bad)["observed"])
        self.assertEqual(runner.cache_summary([r,*bad]),
                         dict(matched=1, missing=4, observed=dict(total=900, cache_read=800,
                              input_excluding_reads=45, output=55,total_excluding_reads=100)))

    def test_unpermitted_calls_are_counted_even_without_an_mcp_denial(self):
        other = dict(case="other",calls=["sample_add"])
        self.assertIsNone(runner.source_request_counts([other]))
        a = dict(case=cases.REQUESTS[0],blocked=0,calls=["read","sample_add","sample_add","run_python"])
        b = dict(a,calls=["read","run_python"],exclusive_sources=True)
        self.assertEqual(runner.source_request_counts([a,b,other]),
                         dict(sessions=2,outside_tool_calls=2,sessions_outside_tools=1,restricted=1,missing_scope=1))

    def test_review_costs_require_an_exact_boundary_and_a_complete_trace(self):
        row = dict(status=0, stop="completed", reviews=1, review_tokens=45, total_tokens=56, steps=3,
                   generations=[dict(prompt=10,output=1,model_ms=900),
                                dict(prompt=19,output=3,model_ms=80),dict(prompt=22,output=1,model_ms=40)])
        bad = [dict(row,**change) for change in ({"review_tokens":44},{"review_tokens":56},
               {"reviews":2},{"total_tokens":None},{"steps":4},{"stop":"error"},{"generations":[]})]
        self.assertIsNone(runner.review_generation_costs(bad)["observed"])
        self.assertEqual(runner.review_generation_costs([row,dict(row,reviews=0),*bad]),
                         dict(matched=1,missing=len(bad),observed=dict(steps=2,model_ms=120,prompt=41,output=4)))

    def test_review_summary_separates_missing_and_unfinished_drafts(self):
        rows = [dict(reviews=1,draft_ok=x,answer_ok=y,review_tokens=11,status=0,stop="completed")
                for x in (True,False) for y in (True,False)]
        rows.extend([dict(rows[0],draft_ok=None), dict(rows[0],status="timeout",review_tokens=None),
                     dict(rows[0],reviews=0)])
        self.assertEqual(runner.review_summary(rows),dict(sessions=6,comparable=4,unknown=2,preserved=1,
                         lost=1,recovered=1,wrong_twice=1,tokens=None))
        self.assertEqual(runner.review_summary(rows[:4])["tokens"],44)

    def test_review_uses_last_visible_message_before_steer(self):
        def answer(value, count):
            return {"type": "assistant/message", "data": {
                "message": {"content": [{"type":"thinking","text":"private"},
                                        {"type":"text","text":value}]},
                "usage": {"totalTokens":count}}}
        events = [answer("progress", 100), answer("draft", 250),
                  {"type":"user/message", "data":{"source":{"kind":"agent-guard"}}},
                  answer("final", 400)]
        self.assertEqual(runner.review_snapshot(events), ("draft", 350))
        self.assertEqual(runner.review_snapshot(events[:2]), (None, None))

    def test_jsonl_is_split_only_on_lf(self):
        class Parser:
            def parse(self, path):
                return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events.jsonl"
            events = [{"type":"tool_result","result":s} for s in ("a\x85b","c\u2028d","e\u2029f")]
            path.write_text("".join(json.dumps(row,ensure_ascii=False)+"\n" for row in events),encoding="utf8")
            before = path.read_bytes()
            self.assertEqual(runner.parse_events(Parser(),path),events)
            self.assertEqual(path.read_bytes(),before)

    def test_refactor_checks_every_statement_and_preserves_json_keys(self):
        spec = runner.daily("refactor")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            spec["setup"](ws)
            self.assertFalse(spec["grade"]("DONE",{},ws))
            for name in ("pricing.py","summary.py"):
                p = ws/name
                p.write_text(p.read_text().replace("total", "invoice_total").replace(
                    '"invoice_total"', '"total"'))
            self.assertTrue(spec["grade"]("DONE",{},ws))
            with (ws/"pricing.py").open("a") as f:
                f.write("print('extra behavior')\n")
            self.assertFalse(spec["grade"]("DONE",{},ws))

    def test_machine_formats_and_teaching_basics(self):
        evidence = runner.daily("evidence")["grade"]
        doc = '{"choice":"ash","refs":["D1","D2","M3"]}'
        self.assertTrue(evidence(doc,{},None))
        self.assertFalse(evidence("~~~json\n"+doc+"\n~~~",{},None))
        self.assertFalse(evidence(doc.replace("M3","M2"),{},None))
        self.assertFalse(cases.lesson_ok("2 4"))
        self.assertFalse(cases.counterexample('{"a": 2, "b": 4, "rule":"tích chẵn khi ít nhất một số chẵn"}'))
        self.assertTrue(cases.counterexample('{"a": 2, "b": 3, "rule":"Nếu tích chẵn thì ít nhất một số chẵn."}'))

    def test_only_task_inputs_are_created(self):
        for name in (cases.NAMES + cases.CHALLENGE + cases.TRANSFER + cases.EXTENDED +
                     cases.UNSEEN + cases.PROJECTS + cases.FIELD + cases.TRACES):
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                ws = Path(tmp)
                spec = runner.daily(name)
                files = spec["setup"](ws)
                self.assertEqual(set(files), set(cases.build(name)[1]))
                self.assertFalse(spec["grade"]("", {}, ws))
                self.assertNotIn("mcp__agent_tools__sample_add",spec["tools"])

    def test_real_trace_projections_share_only_measured_fields(self):
        answers = {"latency_review":{"slower":["J01","J05","J06"],"delta_ms":9490},
                   "token_review":{"jobs":["J01","J03","J04","J05"],"saved":48361}}
        for name in cases.TRACES:
            for prefix in ("", "bench-42-"):
                question, files, grade, writes, skills = cases.trace_case(name, prefix)
                self.assertEqual(len(files), 3)
                self.assertFalse(writes or skills)
                for path, text in files.items():
                    self.assertTrue(path.startswith(prefix) and path in question)
                    for line in text.splitlines()[1:]:
                        self.assertRegex(line, r"^J[0-9]{2}(?:[,\t][0-9]+){1,2}$")
                self.assertTrue(grade(json.dumps(answers[name]), None))
                self.assertFalse(grade(json.dumps({**answers[name], "other":1}), None))

    def test_shared_workspace_uses_unique_inputs_and_same_grades(self):
        expected = {"signals": '["r3","r4"]', "retention": '["A1","A3"]',
                    "replication": '{"option":"oak","tokens":290,"refs":["A7","B4"]}'}
        for name in cases.UNSEEN:
            for prefix in ("", "check-731-"):
                question, files, grade, writes, skills = cases.listed_case(name, prefix)
                self.assertEqual(len(files), 5)
                self.assertTrue(all(f.startswith(prefix) and f in question for f in files))
                self.assertFalse(writes or skills)
                self.assertTrue(grade(expected[name], None))
                self.assertFalse(grade("OK " + expected[name], None))

    def test_new_project_tasks_are_graded_without_executing_code(self):
        grades = {k: runner.daily(k)["grade"] for k in cases.FIELD}
        self.assertTrue(grades["counter"]('{"F":262,"M":9,"S":37}', {}, None))
        self.assertFalse(grades["counter"]('{"F":262,"M":9,"S":37,"Z":0}', {}, None))
        self.assertTrue(grades["sampling"]('{"rule":"A","p50":30,"p90":84}', {}, None))
        self.assertFalse(grades["sampling"]('{"rule":"B","p50":30,"p90":84}', {}, None))
        grade = runner.daily("calibration")["grade"]
        values = []
        level = 4
        for delta in (3, -2, 9, -15, 4, 1, -128, 127):
            level += delta
            if level >= 0:
                values.append(level - 3)
        self.assertTrue(grade(json.dumps(values), {}, None))
        self.assertFalse(grade(json.dumps(values[:-1]), {}, None))
        grade = runner.daily("seminar")["grade"]
        explanation = dict(claim="B", first=[[5,7],[5,7]], second=[[5,7,9],[1]])
        self.assertTrue(grade(json.dumps(explanation), {}, None))
        self.assertFalse(grade(json.dumps({**explanation, "claim":"C"}), {}, None))
        spec = runner.daily("settlement")
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            spec["setup"](ws)
            self.assertFalse(spec["grade"]("DONE", {}, ws))
            for name in spec["writes"]:
                path = ws / name
                text = path.read_text().replace("due(", "amount_due(").replace("import due", "import amount_due")
                path.write_text(text)
            self.assertTrue(spec["grade"]("DONE", {}, ws))
            path = ws / "document.py"
            path.write_text(path.read_text().replace('"due"', '"amount_due"'))
            self.assertFalse(spec["grade"]("DONE", {}, ws))
