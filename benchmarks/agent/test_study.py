import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import study as s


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
