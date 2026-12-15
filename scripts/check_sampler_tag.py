"""Phase A. Verify tag, input and configuration evidence before accessing scores."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import sampler_cases as s
import sampler_grid as g


TAG="sampler-20261216"


def blob(path):
    return subprocess.check_output(["git","show",f"{TAG}:{path}"],cwd=g.ROOT)


def audit(folder,original):
    root=f"results/published/{TAG}"
    raw=blob(root+"/plan.json")
    plan=json.loads(raw)
    if plan!=json.loads((folder/"plan.json").read_bytes()):
        raise ValueError("Different local plan")
    if plan!=g.manifest(original,plan["model"],plan["phase"],plan["cells"]):
        raise ValueError("Cannot reconstruct frozen sampler plan")
    source=blob(root+"/trial.jsonl")
    tagged=source.splitlines()
    result=dict(tag=TAG,lines=len(tagged),plan_sha256=hashlib.sha256(raw).hexdigest(),
                trial_sha256=hashlib.sha256(source).hexdigest(),arms={},rejected=[],accepted=0)
    offset=0
    for cell in plan["cells"]:
        ledger=folder/(cell+".jsonl")
        expected=plan["configuration"][cell]["sha256"]
        rows=ledger.read_bytes().splitlines()
        if len(rows)!=len(plan["order"]):
            raise ValueError("Incomplete local ledger")
        evidence=ledger.with_suffix(".done").read_text("ascii")==g.sha(ledger)
        current=g.sha(folder/(cell+".json"))
        generated=hashlib.sha256(g.settings(original,cell)).hexdigest()
        requests=[json.loads(line) for line in (folder/(cell+".gen")).read_bytes().splitlines()]
        cursor=0
        inputs=[]
        for num,(i,task) in enumerate(s.tasks(plan["rounds"])):
            row=json.loads(tagged[offset])
            fail=[]
            if not evidence or json.loads(rows[num])!=row:
                fail.append("ledger")
            if expected!=generated or current!=expected or row["config_sha256"]!=expected:
                fail.append("config")
            if (row["cell"],row["round"],row["family"],row["category"],row["seed"])!=(
                    cell,i,task.family,task.category,plan["seed"]):
                fail.append("identity")
            if g.fixture(i,task)!=plan["order"][num]:
                fail.append("input")
            seen=requests[cursor:cursor+row["steps"]]
            cursor+=row["steps"]
            for req in seen:
                req.pop("flushed")
                g.verify_delivery(req,cell)
            if not seen or seen!=row["engine_requests"]:
                fail.append("pipe")
            inputs.append(dict(index=offset+1,source=s.digest(task.source),prompt=s.digest(task.prompt)))
            if fail:
                result["rejected"].append(dict(line=offset+1,reason=fail))
            else:
                result["accepted"]+=1
            offset+=1
        if cursor!=len(requests):
            raise ValueError("Unexpected generation records")
        result["arms"][cell]=dict(planned=expected,reconstructed=generated,retained=current,
            done_verified=evidence,ledger_sha256=g.sha(ledger),requests=cursor,inputs=inputs)
    if offset!=len(tagged):
        raise ValueError("Extra rows in tag")
    result["log_files"]={name:any((path/name).is_file() for path in
        [folder,folder.parent/"overnight-20261216",folder.parent/"overnight-20261215"])
        for name in ("watchdog.log","config-hash.log","README.md")}
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("folder",type=Path)
    p.add_argument("config",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    data=audit(args.folder,args.config)
    args.output.write_text(json.dumps(data,indent=2)+"\n",encoding="utf8",newline="\n")
    print(data["accepted"],data["rejected"],data["log_files"])
    if data["accepted"]<50:
        raise SystemExit("Phase A gate failed")
