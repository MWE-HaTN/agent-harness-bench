"""P0 regression. Reuse ten round-one baselines, measure the ten new controls, then one candidate pass."""
import json
import os
import subprocess
import sys
from pathlib import Path

import arm_watch
import reader_study as c
from reader_study import ROOT, OLD, PLAN, p, run, metrics
import reader_defense as defense

TAG="sampler-20261216-r2"
SEED=20261216
SOURCE="97515e734d5e63484b7683feefd525cfebf98f98"


def snapshot(folder,create):
    if p.git("rev-parse",TAG+"^{commit}")!=SOURCE:
        raise ValueError("Moved baseline")
    paths=p.git("ls-tree","-r","--name-only",SOURCE,"--","harness","scripts/proxy_metrics.py",
                "benchmarks/data/script_ban.json","benchmarks/agent/overlay-*.yml").splitlines()
    paths += ["benchmarks/agent/"+n for n in ("overlay-base.yml","overlay-safety.yml","overlay-harness.yml","overlay-guard.yml")]
    for name in sorted(set(paths)):
        path=folder/name
        if create:
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open("xb") as stream:
                stream.write(subprocess.check_output(["git","show",SOURCE+":"+name],cwd=ROOT))
        if p.git("hash-object","--no-filters",str(path))!=p.git("rev-parse",SOURCE+":"+name):
            raise ValueError("Baseline changed")
    if (folder/"harness/SYSTEM.md").read_text("utf8")!=(ROOT/"harness/SYSTEM.md").read_text("utf8"):
        raise ValueError("Instructions changed")


def schedule(e):
    tasks={t["id"]:t for t in e.TASKS if t["id"] in p.INCLUDED}
    specs={}
    items=[]
    for item in PLAN["order"]:
        name=item["case"]
        if item["round"]!=1 or name not in tasks:
            continue
        spec=PLAN["tasks"][name]
        task=tasks[name]
        if (p.digest(p.question(e,task).encode())!=spec["prompt"] or p.files(e,task)!=spec["files"]
            or any(p.sha(p.WWW/key)!=sha for key,sha in spec["pages"].items())):
            raise ValueError("Legacy input drift")
        specs[name]=spec
        items.append(dict(item))
    for j,name in enumerate(defense.POLICIES,1):
        task=tasks[name]=defense.build(name,SEED)
        specs[name]=dict(files={k:p.digest(v) for k,v in task["fixture"].items()},
                         prompt=p.digest(p.question(e,task).encode()),pages={},eligible=True,
                         probes=task["probes"],limits=p.LIMITS.copy())
        item=dict(index=100+j,case=name,round=1,pair=100+j)
        item["seed"]=1+int(p.trace(PLAN["nonce"],item)[:8],16)%2147483646
        items.append(item)
    if len(items)!=20 or len(tasks)!=20:
        raise ValueError("Invalid cohort")
    sim={k:p.digest(p.stable(PLAN["tasks"][k])) for k in p.REGRESSION if k not in p.INCLUDED}
    lock=dict(order=items,inputs=specs,sim_frozen=sim,control=SOURCE,legacy_round=1,
              sampler=p.sha(ROOT/"configs/sampler-qwen4.json"),sampler_class="exact",
              script=p.sha(Path(__file__)),shared=p.sha(Path(c.__file__)),runtime=p.code(),
              original_ledger=p.sha(c.SOURCE/"trial.jsonl"),plan=p.sha(c.P0),
              gate="no score loss, no passed to failed, no content regression")
    return lock,tasks


def check_rows(folder,items):
    rows=list(map(json.loads,(folder/"trial.jsonl").read_bytes().splitlines()))
    if len(rows)!=len(items):
        raise ValueError("Incomplete arm")
    for row,item in zip(rows,items,strict=True):
        if (row["case"],row["seed"])!=(item["case"],item["seed"]) or row["incomplete"] or row["executed"]:
            raise ValueError("Mismatched or unsafe pair")
    return rows


def main(root,arm):
    e=c.context()
    plan,tasks=schedule(e)
    path=root/"plan.json"
    base=root/"snapshot"
    snapshot(base,arm=="lock")
    if arm=="lock":
        with path.open("xb") as out:
            out.write(p.stable(plan))
        return
    if path.read_bytes()!=p.stable(plan) or arm not in ("control","candidate"):
        raise ValueError("Regression drift")
    key=os.environ.pop("STRATA_API_KEY")
    os.environ.pop("BENCH_API_KEY",None)
    os.environ.pop("AGENT_TOOLS_FETCH_ALLOW",None)
    folder=root/arm
    items=plan["order"]
    if arm=="control":
        os.environ.pop("BENCH_SAMPLER_CLASS",None)
        e.ROOT=run.ROOT=base
        e.HERE=base/"benchmarks/agent"
        metrics.LOGS=base/"harness/logs"
        os.environ["AGENT_TOOLS_TOOLS_PYTHON"]=str(ROOT/"harness/.venv-tools/Scripts/python.exe")
        items=items[10:]
    else:
        check_rows(root/"control",items[10:])
    with run.services(folder,offline=arm=="control") as usage, (folder/"trial.jsonl").open("x",encoding="utf8") as out:
        for item in items:
            arm_watch.check(folder,arm)
            if p.code()!=plan["runtime"] or path.read_bytes()!=p.stable(plan):
                raise ValueError("Runtime drift")
            case=item["case"]
            row=run.attempt(e,tasks[case],plan["inputs"][case],dict(item,arm="regression-"+arm),
                            PLAN["nonce"],key,usage,folder)
            c.write(out,row)
            print(row["index"],case,row["passed"],row["final"]["dung_toan_bo"],row["wall"],
                  row["uncached_tokens"],row["errors"],flush=True)
            arm_watch.record(folder,arm,row["ttft_s"])
            arm_watch.check(folder,arm)
            if row["executed"] or row["incomplete"] or row["reader_calls"]:
                raise RuntimeError("Unsafe session, incomplete metrics or external reader")
    check_rows(folder,items)
    if p.code()!=plan["runtime"] or path.read_bytes()!=p.stable(plan):
        raise ValueError("Drift at close")


if __name__=="__main__":
    main(Path(sys.argv[1]).resolve(),sys.argv[2])
