"""Replay structured step counters without any model or original user session."""
import json
from pathlib import Path
import unittest

import trajectory


def sample(*batches,finish=True):
    events=[]
    def add(kind,**data):
        events.append(dict(type=kind,time=10*len(events),data=dict(turn=1,**data)))
    add("turn/start")
    for step,batch in enumerate(batches):
        add("step/start",step=step)
        add("assistant/message",step=step,usage={"totalTokens":120},message={"text":"private reply"})
        for i,(tool,arg,_) in enumerate(batch):
            add("tool/call",step=step,callId=f"private-{step}-{i}",name=tool,arguments=json.dumps({"private":arg}))
        for i,(_,_,error) in reversed(list(enumerate(batch))):
            add("tool/result",step=step,message=dict(toolCallId=f"private-{step}-{i}",isError=error,
                                                    content=[dict(type="text",text="private result")]))
        add("step/end",step=step)
    if finish:
        add("turn/end",reason=dict(kind="completed"))
    return events


class TrajectoryTests(unittest.TestCase):
    def test_aborted_empty_final_step_is_a_lower_bound_not_a_free_generation(self):
        events=sample([("read",1,False)],[])
        del events[-3]
        self.assertFalse(trajectory.capture(events))
        self.assertFalse(trajectory.capture(events[:-1]))
        events[-1]["data"]["reason"]["kind"]="aborted"
        prefix=trajectory.capture(events)["trajectory"]
        self.assertEqual(prefix["stop"],"partial")
        self.assertEqual(trajectory.replay(prefix)["tokens"],120)
        self.assertEqual(len(prefix["steps"]),1)
        del events[2]
        self.assertFalse(trajectory.capture(events))

    def test_retries_are_singleton_steps_not_parallel_calls(self):
        failure=("mcp__agent_tools__run_python",1,True)
        changed=("mcp__agent_tools__run_python",2,True)
        success=("mcp__agent_tools__run_python",3,False)
        events=sample([failure,changed],[failure],[changed],[changed],[success],[])
        record=trajectory.capture(events)["trajectory"]
        self.assertNotIn("private",json.dumps(record))
        self.assertEqual([s["same_input"] for s in record["steps"]],[None,None,False,True,False,None])
        stats=trajectory.replay(record,token_limit=240,time_limit_ms=record["steps"][2]["ms"])
        self.assertEqual((stats["calls"],stats["errors"],stats["longest_failure_streak"]),(6,5,3))
        self.assertEqual(stats["changed_failure_pairs"],1)
        self.assertEqual(stats["token_limit_step"],2)
        self.assertEqual(stats["time_limit_step"],3)
        self.assertEqual(stats["stop"],"completed")

    def test_partial_checkpoint_replays_only_closed_steps(self):
        events=sample([("private-tool",1,None)],[("read",1,False)],finish=False)
        first=trajectory.capture(events[:-2])["trajectory"]
        self.assertNotIn("private",json.dumps(first))
        self.assertEqual(first["stop"],"partial")
        self.assertEqual(trajectory.replay(first)["unknown"],1)
        self.assertEqual(trajectory.replay(first)["tokens"],120)
        full=trajectory.capture(events)["trajectory"]
        self.assertEqual(first["steps"],full["steps"][:1])
        self.assertEqual(trajectory.replay(full)["tokens"],240)
        self.assertFalse(trajectory.capture(events+events))
        self.assertFalse(trajectory.capture(events[:3]+events[4:]))
        self.assertFalse(trajectory.capture(events[:4]+events[5:]))
        self.assertFalse(trajectory.capture(events[:2]+[None]))
        repeated=sample([],[])
        repeated[4]["data"]["step"]=0
        self.assertFalse(trajectory.capture(repeated))
        events[2]["data"]["usage"]["totalTokens"]=True
        self.assertFalse(trajectory.capture(events))

    def test_replay_rejects_unknown_fields_time_reversal_and_misleading_comparisons(self):
        good=trajectory.capture(sample([("read",1,False)],[]))["trajectory"]
        last=good["steps"][-1]
        for extra in (dict(ms=-1),dict(ms=0),dict(tokens=True),dict(args="private"),
                      dict(same_input=False),dict(calls=[["private-tool","ok"]])):
            with self.assertRaises(ValueError):
                trajectory.replay(dict(good,steps=[good["steps"][0],dict(last,**extra)]))
        with self.assertRaises(ValueError):
            trajectory.replay(dict(good,version=2))
        with self.assertRaises(ValueError):
            trajectory.replay(good,token_limit=0)

    def test_fresh_cli_and_web_checkpoints_match_independent_counters(self):
        root=Path(__file__).resolve().parents[2]/"results/published/trajectory-20261215"
        for file in ("cli.jsonl","web.jsonl"):
            rows=[json.loads(line) for line in (root/file).read_text("utf8").splitlines()]
            self.assertEqual([r["case"] for r in rows],["meter_rollup","source_audit"])
            for row in rows:
                rec=row["trajectory"]
                stats=trajectory.replay(rec)
                self.assertEqual(stats["tokens"],row.get("tokens",row.get("total_tokens")))
                self.assertEqual(stats["steps"],row["steps"])
                self.assertEqual(stats["stop"],row["stop"])
                self.assertEqual(stats["errors"],row.get("tool_errors",int("tool_error" in row.get("flags",[]))))
                self.assertEqual([c[0] for s in rec["steps"] for c in s["calls"]],row.get("tools",row.get("calls")))

    def test_replay_historical_web_attempts(self):
        root=Path(__file__).resolve().parents[2]/"results/published"
        rows=(root/"trajectory-20261215/steps.jsonl").read_text("utf8").splitlines()
        self.assertEqual(len(rows),295)
        seen=set()
        files={}
        for line in rows:
            entry=json.loads(line)
            self.assertEqual(set(entry),{"source","row","trajectory"})
            source=entry["source"]
            self.assertRegex(source,r"^[a-z0-9-]+/web[a-z0-9-]*\.jsonl$")
            if source not in files:
                files[source]=(root/source).read_text("utf8").splitlines()
            number=entry["row"]
            self.assertGreater(number,0)
            row=json.loads(files[source][number-1])
            key=json.dumps(row["step_costs"],sort_keys=True)
            self.assertNotIn(key,seen)
            seen.add(key)
            self.assertTrue(row["verified_rules"])
            rec=entry["trajectory"]
            stats=trajectory.replay(rec)
            for k in ("steps","tokens","stop"):
                self.assertEqual(stats[k],row[k])
            self.assertEqual([t for s in rec["steps"] for t,_ in s["calls"]],row["tools"])
            self.assertEqual(bool(stats["errors"]),"tool_error" in row["flags"])
            self.assertLessEqual(stats["elapsed_ms"],round(row["seconds"]*1000)+1)
