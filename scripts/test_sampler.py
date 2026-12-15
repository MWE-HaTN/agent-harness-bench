import unittest
import sampler_cases as s


class SamplerChecks(unittest.TestCase):
    def test_six_families_only(self):
        cases=list(s.tasks(10))
        self.assertEqual(sum(s.validate(t) for _,t in cases),120)
        self.assertEqual(len({t.family for _,t in cases}),6)
        self.assertEqual(len({s.digest(t.prompt) for _,t in cases}),20)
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
        self.assertEqual(list(s.CELLS),["A0","R1","R2","R3"])
        data={name:dict(exact=8,invalid=False,repeat_rate=.1,tokens=400) for name in s.CELLS}
        data["R1"].update(exact=7,repeat_rate=0)
        data["R2"]["tokens"]=390
        self.assertEqual(s.rank(data,data["A0"]),["R2","R3","A0"])
        data["A0"]["repeat_rate"]=0
        self.assertEqual(s.rank(data,data["A0"])[0],"A0")
        self.assertEqual(s.sampling("A0")["penalty_last_n"],4096)
