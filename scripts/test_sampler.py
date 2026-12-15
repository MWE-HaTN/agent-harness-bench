import unittest
from unittest.mock import patch
import json
import tempfile
from pathlib import Path
import sampler_cases as s
import sampler_grid as grid
import strata_sampler_audit as audit
import io


class SamplerChecks(unittest.TestCase):
    def test_flushed_gen_only(self):
        log=io.StringIO()
        pipe=audit.LoggedPipe(io.StringIO(),log)
        request="GEN 1024 temperature=0.6 top_k=20 top_p=0.95 seed=20261216"
        penalty=" penalty_repeat=1.08 penalty_last_n=4096"
        pipe.write(request+penalty+" 123,456,789\n")
        self.assertFalse(log.getvalue())
        pipe.flush()
        self.assertNotIn("123,456",log.getvalue())
        row=json.loads(log.getvalue())
        grid.verify_delivery(row,"A0")
        with self.assertRaisesRegex(ValueError,"secondary"):
            grid.verify_delivery(dict(row,penalty_present=1.5),"A0")
        for cell in s.CELLS:
            self.assertEqual(s.sampling(cell)["presence_penalty"],0)
            self.assertEqual(s.sampling(cell)["frequency_penalty"],0)
        self.assertEqual(row["repetition_penalty"],1.08)
        grid.verify_delivery(audit.fields(request+" 123,456\n"),"R1")
        with self.assertRaises(ValueError):
            grid.verify_delivery(row,"R1")

    def test_meter_and_offline_duplicate_tool_calls(self):
        task=s.build("hash",0)
        call=dict(id="x",function=dict(name="read_lines",arguments='{"start":1,"count":1}'))
        same=dict(id="y",function=dict(name="read_lines",arguments='{"count":1,"start":1}'))
        usage=dict(prompt_tokens=40,prompt_tokens_details=dict(cached_tokens=21),completion_tokens=7)
        replies=[("",[call,same],usage,.2,"tool_calls"),(task.source,[],usage,.3,"stop")]
        with patch.object(grid,"completion",side_effect=replies) as meter:
            row,_=grid.trial("test","screen","R1",1,task)
        self.assertEqual((row["calls"],row["repeated_calls"],row["uncached_tokens"]),(2,1,38))
        self.assertEqual(meter.call_args.args[0]["max_tokens"],s.CAP["copy"]-7)
        self.assertEqual(row["ttft_s"],.2)
        self.assertTrue(row["passed"])
        self.assertIsNone(grid.read_tool(dict(function=dict(name="other",arguments="{}")),task)[1])

    def test_manifest_and_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            config=Path(tmp)/"local.json"
            config.write_text(json.dumps({"args":[item for pair in grid.FIXED.items() for item in pair]}))
            folder=Path(tmp)/"study"
            grid.prepare(config,folder,"demo","screen",list(s.CELLS))
            plan=json.loads((folder/"plan.json").read_bytes())
            self.assertEqual(len(plan["order"]),30)
            self.assertEqual(grid.sha(folder/"R1.json"),plan["configuration"]["R1"]["sha256"])
            with self.assertRaisesRegex(ValueError,"Previous cell"):
                grid.run(config,folder,"R1")
            with self.assertRaises(ValueError):
                grid.manifest(config,"demo","confirm",["R1","R1"])
            with self.assertRaises(ValueError):
                grid.validate_config({"args":["--parallel","2"]})

    def test_budget_and_pooled_repetition(self):
        rows=[]
        for i,t in list(s.tasks(1))[::3]:
            usage=dict(prompt_tokens=50,prompt_tokens_details=dict(cached_tokens=10),completion_tokens=12)
            text=t.source if t.category=="copy" else "a b c d a b c d" if i==1 else "2"
            with patch.object(grid,"completion",return_value=(text,[],usage,.1,"stop")):
                rows.append(grid.trial("test","screen","A0",i,t)[0])
        result=grid.aggregate(rows)
        self.assertEqual((result["repeat_rate"],result["exact"],result["tokens"]),(.2,1.,24))
        with patch.object(grid,"completion",side_effect=TimeoutError):
            row,_=grid.trial("test","confirm","A0",1,t)
        self.assertEqual(row["failure"],"het-gio")
        self.assertFalse(row["passed"])

    def test_six_families_only(self):
        cases=list(s.tasks(5))
        self.assertEqual(sum(s.validate(t) for _,t in cases),180)
        self.assertEqual(len({t.family for _,t in cases}),6)
        self.assertEqual(len({s.digest(t.prompt) for _,t in cases}),6)
        for _,t in cases:
            if t.family=="config":
                self.assertEqual(len(t.source.splitlines()),40)
                self.assertEqual(t.source.count("enabled="),10)
            elif t.family=="hash":
                self.assertRegex(t.source,r"^[a-f0-9]{64}$")
            elif t.family=="base64":
                self.assertEqual(len(t.source),200)

    def test_character_similarity_never_repairs_output(self):
        self.assertEqual(s.edit_distance("abc","axybc"),2)
        self.assertFalse(s.exact("abc","abc\n")["match"])
        self.assertEqual(s.exact("abc","abc\n")["matched"],3)
        self.assertEqual(s.clean_count([" AA","aa"," - ","NuLl","aA"]),2)
        self.assertEqual(s.repeated("a b c d a b c d"),(1,5))

    def test_control_first_then_repeats_tokens_simplicity(self):
        self.assertEqual(list(s.CELLS),["A0","R1"])
        data={name:dict(exact=8,invalid=False,repeat_rate=.1,tokens=400) for name in s.CELLS}
        data["R1"].update(exact=7,repeat_rate=0)
        self.assertEqual(s.rank(data,data["A0"]),["A0"])
        data["R1"].update(exact=8,repeat_rate=.1)
        self.assertEqual(s.rank(data,data["A0"]),["R1","A0"])
        data["A0"]["repeat_rate"]=0
        self.assertEqual(s.rank(data,data["A0"])[0],"A0")
        self.assertEqual(s.sampling("A0")["penalty_last_n"],4096)
