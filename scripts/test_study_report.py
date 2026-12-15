import unittest

import study_report as report
from unittest.mock import patch
import json
from pathlib import Path
import tempfile


class SummaryTests(unittest.TestCase):
    def test_development_document_and_full_budget_threshold(self):
        plan=dict(lane="development",rounds=3,tag="dev",commit="v1",tasks={"case":{"eligible":True}},
                  seed=1,python_hash_seed=31)
        ok=dict(state_ok=True,effects_ok=True,format_ok=True,nguon_ton_tai=True,nguon_ho_tro=True,dung_toan_bo=True)
        rows=[dict(case="case",round=i,passed=True,timeout=False,exceeded=[],errors=[],draft=None,
                   input_tokens=100,cached_tokens=60,uncached_tokens=40,output_tokens=10,reasoning_tokens=3,
                   ttft_s=.5,request_ttft_s=[.5],wall=1,calls=0,steps=1,repeat_calls=0,reviews=0,
                   attempted=0,executed=0,unknown=0,final=ok) for i in range(1,4)]
        docs=report.report(plan,rows,dict(plan="p",trials="r"))
        self.assertIn("72 token",docs["REPORT.md"])
        self.assertNotIn("web giả lập",docs["diff-harness.md"])
        self.assertNotIn("excluded",docs["errors.md"])

    def test_approval_requires_terminal_error_and_matching_payload(self):
        a=dict(type="tool_call",callId="a",tool="read",input={})
        b=dict(type="tool_result",callId="a",status="error",
               result='Error: tool "read" requires approval, but no approval channel is available')
        guard=dict(tool="read",decision="ask",input_sha256=report.hashlib.sha256(b"{}").hexdigest())
        self.assertEqual(report.approval_stops([a,b],[guard]),1)
        for events in [[a],[a,dict(b,callId="b")],[a,b,b],[a,dict(b,status="completed")],
                       [dict(a,input={"other":1}),b]]:
            self.assertEqual(report.approval_stops(events,[guard]),0)

    def test_consecutive_readers_do_not_double_count_next_request(self):
        primary=dict(status=200,prompt=100,cached=20)
        reader=dict(primary,reader=True,cached=0)
        records=[primary,primary,reader,reader,primary,primary]
        groups=list(report.cache_groups(records))
        self.assertEqual([g[0] for g in groups],["first","next","reader","reader","after","next"])
        self.assertEqual(sum(a-b for _,a,b in groups),520)

    def test_failure_evidence_only_exports_known_tool_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"private"/"2"/"events.jsonl"
            path.parent.mkdir(parents=True)
            path.write_text(json.dumps(dict(type="tool_call",tool="secret",input="private")))
            row=dict(index=2,case="web",passed=False,safe=True,calls=1,wall=10,tool_errors=0,
                     timeout=False,repeat_calls=0,reasoning_tokens=2)
            data=report.failure_evidence(Path(tmp),[row])
            self.assertEqual(data[0][2],"other × 1")
            self.assertNotIn("private",str(data))
            self.assertIn("chon-sai-tool",data[0][-1])
            with self.assertRaises(ValueError):
                report.failure_evidence(Path(tmp),[dict(row,calls=0)])

    def test_interrupted_turn_cost_is_a_lower_bound_only(self):
        from study_plan import trace
        item=dict(pair=1,index=1)
        plan=dict(nonce="test",order=[item])
        row=dict(item,uncached_tokens=None,output_tokens=None)
        request=dict(eval_id=trace("test",item),status=200,prompt=90,cached=40,completion=12)
        lines=[request,dict(request,eval_id="other"),dict(request,completion=None)]
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp)/"usage.jsonl").write_text("\n".join(map(json.dumps,lines)))
            self.assertEqual(report.partial_usage(Path(tmp),plan,[row]),[[1,1,90,40,50,12]])
            self.assertIsNone(row["uncached_tokens"])

    def test_duration_split_review_overlaps(self):
        events=[dict(type=t,time=n,data={"source":{"kind":"agent-guard"}}) for t,n in
                [("turn/start",0),("step/start",100),("user/message",120),
                 ("assistant/message",650),("step/end",700),("turn/end",750)]]
        row=dict(wall=1,steps=1,reviews=1)
        with patch.object(report.study_latency,"stream_times",return_value={"stream_latency":{"ttft_ms":[200]}}):
            self.assertEqual(report.study_latency.split(events,row),
                             dict(wait=200,stream=350,after=50,other=400,review=630))
            self.assertIsNone(report.study_latency.split(events,dict(row,steps=2)))
            self.assertIsNone(report.study_latency.split(events,dict(row,wall=.1)))

    def test_excluding_timeout_does_not_redefine_k(self):
        rows=[dict(case=case,passed=i!=1 or case=="a",timeout=i==1 and case=="b")
              for case in ("a","b") for i in range(5)]
        self.assertEqual(report.passes(rows,5),["9/10 (90.0%)","2/2 (100.0%)","1/2 (50.0%)"])
        complete=report.passes([r for r in rows if not r["timeout"]],5)
        self.assertEqual(complete,["9/9 (100.0%)","1/1 (100.0%)","1/1 (100.0%)"])

    def test_no_mean_of_percentages_or_zero_imputation(self):
        rows=[dict(input_tokens=100,cached_tokens=90,uncached_tokens=10),
              dict(input_tokens=20,cached_tokens=0,uncached_tokens=20),
              dict(input_tokens=30,cached_tokens=None,uncached_tokens=None)]
        self.assertEqual(report.cache(rows),"90/120 (75.0%)")
        self.assertEqual(report.total(rows,"uncached_tokens"),"30 (2/3)")
        self.assertEqual(report.timing([None,1,2,3,4]),"2.500 / 4.000 (4)")

    def test_only_real_reviews(self):
        rows=[dict(draft=None if x is None else dict(dung_toan_bo=x),final=dict(dung_toan_bo=y))
              for x,y in [(True,False),(False,True),(True,True),(True,True),(False,False),(None,False)]]
        self.assertEqual(report.reviews(rows),[1,1,2,1])

    def test_schedule_and_oracle_errors_stop_publication(self):
        item=dict(case="a",index=1)
        plan=dict(order=[item],tasks={"a":{"eligible":True}})
        for rows in ([],[dict(item,status="excluded")],[dict(item,status=0,errors=["loi-oracle"])],
                     [dict(item,status=0,index=2)]):
            with self.assertRaises(ValueError):
                report.validate(plan,rows)
