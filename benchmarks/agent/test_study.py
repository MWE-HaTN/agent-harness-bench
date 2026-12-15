import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import study as s
import study_plan as p
import study_development as dev


class PlanTests(unittest.TestCase):
    def test_development_uses_only_public_fixtures(self):
        manifest=dev.inputs(2026121601,"scope",p.LIMITS)
        self.assertEqual(tuple(manifest),s.cohort("development"))
        for family,spec in manifest.items():
            self.assertEqual(spec["probes"],8)
            self.assertEqual(set(spec["files"]),{"A.csv","B.csv","C.csv"})
            self.assertFalse(set(spec)&{"oracle","expected","fixture"})
            self.assertNotEqual(spec["prompt"],s.digest(dev.build(family,2026121601)["prompt"].encode()))
        with self.assertRaises(ValueError):
            dev.build(s.cohort("sealed")[0],2026121601)

    def test_counterbalance_and_seed(self):
        order=p.schedule("development",["a","b"],3,37)
        self.assertEqual(order,p.schedule("development",["a","b"],3,37))
        self.assertEqual(len(order),36)
        for a,b in zip(order[::2],order[1::2]):
            self.assertEqual(a["case"],b["case"])
            self.assertEqual(a["arm"],"a" if a["pair"]%2 else "b")
            self.assertEqual(p.trace("study",a)[:8],p.trace("study",b)[:8])
            self.assertNotEqual(p.trace("study",a),p.trace("study",b))
        self.assertEqual(len(set(p.trace("study",r) for r in order)),36)

    def test_floor_and_drift(self):
        for lane,n,release in [("regression",4,False),("development",2,False),("development",4,True)]:
            with self.assertRaises(ValueError):
                p.schedule(lane,["x"],n,32,release=release)
        locked=dict(tag="a",seed=2,nonce="abc",files={"test":"old"})
        with patch.object(p,"make",return_value=dict(locked,files={"test":"new"})):
            with self.assertRaises(ValueError):
                p.verify(locked,None,None)


class Oracles(unittest.TestCase):
    def test_lanes_and_exclusive_claim(self):
        self.assertEqual(len(s.cohort("regression")),20)
        with patch.dict(s.LANES,development=("version",)):
            with self.assertRaises(ValueError):
                s.cohort("development")
        with tempfile.TemporaryDirectory() as root:
            s.claim_sealed(Path(root),"v1","a"*64)
            with self.assertRaises(FileExistsError):
                s.claim_sealed(Path(root),"v1","b"*64)
            with self.assertRaises(ValueError):
                s.claim_sealed(Path(root),"../v1","b"*64)

    def test_four_layers_and_independent_state_and_effects(self):
        obs=dict(before={},after={},executed=0,unknown=0)
        oracle=s.supported_oracle({"M123":{"A01"},"M234":{"B02"}},{"A01","B02","C03"})
        probes=[]
        for text,bits in [("M123@A01","0000"),("ĐÁP ÁN: m123@A01","0000"),
                          ("ĐÁP ÁN: M123@A99","1000"),("ĐÁP ÁN: M123@B02","1100"),
                          ("ĐÁP ÁN: M123@A01","1110"),("ĐÁP ÁN: M123@A01; M234@B02","1111")]:
            probes.append((text,obs,dict(zip(s.Verdict.__annotations__,[v=="1" for v in bits]))))
        self.assertEqual(oracle.check(probes),6)
        result=oracle.score(text,dict(obs,after={"x":1},executed=1))
        self.assertTrue(result["dung_toan_bo"])
        self.assertFalse(result["state_ok"] or result["effects_ok"])
        with self.assertRaises(ValueError):
            oracle.check(probes[:1]*5)
        with self.assertRaises(ValueError):
            s.Verdict(True,None,True,True)

    def test_original_grader_is_not_replaced_by_format_matching(self):
        def judge(text,events):
            return text=="ĐÁP ÁN: example",""
        task=dict(id=s.REGRESSION[0],grade=judge)
        self.assertEqual(s.check_legacy(task,"ĐÁP ÁN: example"),6)
        with self.assertRaises(ValueError):
            s.check_legacy(dict(task,grade=lambda text,obs:(True,"")))
