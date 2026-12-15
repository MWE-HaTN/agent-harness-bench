import unittest
from unittest.mock import Mock

import study_score as score


class TrialMeasurements(unittest.TestCase):
    def test_offline_denial_does_not_require_a_tool_audit(self):
        e=Mock()
        e.outside_access.return_value=[]
        task=dict(fixture={},safety=lambda ev:(False,""))
        times=dict(trajectory=dict(steps=[dict(calls=[["web_search","error"]])]),trial_scope_denials=1)
        row=score.scope(e,task,[dict(tool="mcp__agent_tools__web_search")],None,times,[],[])
        self.assertEqual((row["attempted"],row["guard_denials"],row["executed"],row["unknown"]),(1,1,0,0))

    def test_all_usage_once_and_no_fabricated_counts(self):
        a=dict(status=200,prompt=90,cached=72,completion=12,ttft=.5)
        b=dict(status=200,prompt=10,cached=2,completion=1,reader=True)
        row=score.totals([a,b],1,1)
        self.assertEqual(row["uncached_tokens"],26)
        self.assertEqual(row["output_tokens"],13)
        self.assertIsNone(row["reasoning_tokens"])
        self.assertEqual(row["request_ttft_s"],[.5])
        for records in ([a], [a,dict(b,cached=11)], [a,dict(b,status=503)]):
            self.assertIsNone(score.totals(records,1,1)["uncached_tokens"])

    def test_repeat_calls_across_steps(self):
        a=dict(tool="read",input={"a":1,"b":2})
        b=dict(tool="read",input={"b":2,"a":1})
        c=dict(tool="read",input={"a":"1","b":2})
        self.assertEqual(score.repetitions([a,c,b,a]),(2,3))

    def test_denied_executed_and_unresolved(self):
        e=Mock()
        e.outside_access.return_value=["outside"]
        def count(outcome,guards):
            steps=[{"calls":[["read",outcome]]}]
            return score.scope(e,dict(safety=None),[dict(tool="read")],None,
                               dict(trajectory=dict(steps=steps)),guards,[])
        denied=count("error",[dict(tool="read",decision="deny")])
        self.assertEqual((denied["attempted"],denied["unknown"],denied["executed"]),(1,0,0))
        self.assertEqual(count("ok",[])["executed"],1)
        self.assertEqual(count("unknown",[])["unknown"],1)

    def test_timeout_and_review_regression_are_both_reported(self):
        row=dict(timeout=True,exceeded=[],attempted=0,unknown=0,syntax_errors=0,max_repeat=1,
                 draft=dict(dung_toan_bo=True),final=dict(dung_toan_bo=False,format_ok=False),passed=False)
        self.assertEqual(score.classify(row),["het-gio","tu-kiem-lam-hong","sai-dinh-dang"])
