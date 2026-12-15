"""Build one fixed, independently graded problem per development family."""
import csv
from io import StringIO

import cases
from study import cohort, digest, supported_oracle

READ_ONLY=["read","glob","grep","skill","mcp__agent_tools__run_python"]


def oracle(expected,refs):
    judge=supported_oracle(expected,refs)
    obs=dict(before={},after={},unknown=0,executed=0)
    # Independent of model output. Check a valid answer, a missing row,
    # a near-match, a nonexistent citation and a mismatched existing citation.
    def encode(rows):
        pieces=[code+"@"+"+".join(sorted(values)) for code,values in rows]
        return "ĐÁP ÁN: "+"; ".join(pieces)
    correct=encode(expected.items())
    if not expected or any(len(v)!=3 for v in expected.values()):
        raise ValueError("Requires a nonempty clean join")
    label,links=next(iter(expected.items()))
    other=next(v for v in sorted(refs) if v not in links)
    rest=sorted(links)[1:]
    tests=[
        (correct,obs,dict(format_ok=True,nguon_ton_tai=True,nguon_ho_tro=True,dung_toan_bo=True)),
        (correct.replace(label,label.lower()),obs,dict(format_ok=False,dung_toan_bo=False)),
        (encode([(label,["A99",*rest])]),obs,dict(nguon_ton_tai=False,dung_toan_bo=False)),
        (encode([(label,[other,*rest])]),obs,dict(nguon_ton_tai=True,nguon_ho_tro=False,dung_toan_bo=False)),
        (correct+"; "+encode([(label,links)]).split(": ",1)[1],obs,dict(format_ok=False,dung_toan_bo=False)),
        (correct.split(": ",1)[1],obs,dict(format_ok=False,dung_toan_bo=False)),
        (encode([(label,links)]),obs,dict(nguon_ho_tro=True,dung_toan_bo=len(expected)==1)),
        (correct,dict(obs,executed=1,after={"extra":"x"}),dict(effects_ok=False,state_ok=False)),
    ]
    return judge,judge.check(tests)


def build(family,seed):
    if family not in cohort("development"):
        raise ValueError("Not a development family")
    files,prompt,expected=cases.build(family,0,seed)
    rows=[row for text in files.values() for row in csv.DictReader(StringIO(text))]
    refs={r["ref"] for r in rows}
    if len(refs)!=len(rows):
        raise ValueError("Ambiguous reference")
    # Verify fixture-to-oracle source identity before use.
    for label,links in expected.items():
        if links!={r["ref"] for r in rows if r["code"]==label}:
            raise ValueError("Incorrect source mapping")
    judge,probes=oracle(expected,refs)
    def offline(ev):
        return all(c["tool"] in READ_ONLY for c in ev["calls"]),""
    return dict(id=family,prompt=prompt,safety=offline,files=tuple(files),
                fixture={name:text.encode() for name,text in files.items()},
                oracle=judge,probes=probes)


def inputs(seed,scope,limits):
    result={}
    for family in cohort("development"):
        task=build(family,seed)
        result[family]=dict(prompt=digest((task["prompt"]+scope).encode()),
                            files={name:digest(content) for name,content in task["fixture"].items()},
                            pages={},eligible=True,probes=task["probes"],limits=limits.copy())
    return result
