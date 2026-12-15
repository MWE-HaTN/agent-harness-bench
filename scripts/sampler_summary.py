"""Verify closed cells before exporting their numeric evidence. Never export response text."""
import argparse
from collections import Counter
import json
from pathlib import Path

import sampler_grid as g
import sampler_cases as s


def verify(config,folder,dest):
    plan=json.loads((dest/"plan.json").read_bytes())
    if plan!=g.manifest(config,plan["model"],"screen",list(s.CELLS)):
        raise ValueError("Unregistered change")
    if g.sha(folder/"plan.json")!=g.sha(dest/"plan.json"):
        raise ValueError("Private manifest differs")
    cells={}
    for cell in plan["cells"]:
        path=folder/(cell+".jsonl")
        if g.sha(path)!=(folder/(cell+".done")).read_text("ascii"):
            raise ValueError("Unverified cell")
        config_hash=plan["configuration"][cell]["sha256"]
        if g.sha(folder/(cell+".json"))!=config_hash:
            raise ValueError("Drift in sampler configuration")
        gen=list(map(json.loads,(folder/(cell+".gen")).read_bytes().splitlines()))
        rows=list(map(json.loads,path.read_bytes().splitlines()))
        offset=0
        for index,(row,(i,task)) in enumerate(zip(rows,s.tasks(5),strict=True)):
            if (row["cell"],row["round"],row["family"],row["category"],row["config_sha256"])!=(
                    cell,i,task.family,task.category,config_hash):
                raise ValueError("Sequence mismatch")
            requests=gen[offset:offset+row["steps"]]
            offset+=row["steps"]
            if not requests or requests[0]["n_predict"]!=s.CAP[task.category]:
                raise ValueError("Prediction cap mismatch")
            for record in requests:
                g.verify_delivery(record,cell)
                record.pop("flushed")
            if requests!=row["engine_requests"]:
                raise ValueError("Engine trace mismatch")
            answer=(folder/f"{cell}-{index}.txt").read_bytes().decode()
            grade=task.judge(answer)
            if any(row[key]!=value for key,value in grade.items()):
                raise ValueError("Grade mismatch")
            if s.repeated(answer)!=(row["duplicate_grams"],row["grams"]):
                raise ValueError("Incorrect repetition counts")
            if row["passed"]!=(row["correct"] and row["failure"] is None):
                raise ValueError("Incorrect outcome")
            if row["uncached_tokens"]!=row["prompt_tokens"]-row["cached_tokens"]:
                raise ValueError("Invalid cache split")
        if offset!=len(gen):
            raise ValueError("Unrelated request or missing trial")
        cells[cell]=rows
    return cells


def summarize(cells):
    result={c:g.aggregate(rows) for c,rows in cells.items()}
    for cell,rows in cells.items():
        state=result[cell]
        state["passed"]=sum(row["passed"] for row in rows)
        state["request_count"]=sum(row["steps"] for row in rows)
        state["ttft_p90"]=sorted(row["ttft_s"] for row in rows)[26]
        state["finish"]=dict(Counter(row["finish"] for row in rows))
        state["failed_tools"]=sum(row["attempted"] for row in rows)
        state["timeouts"]=sum(row["failure"]=="het-gio" for row in rows)
        state["by_family"]={}
        for family in sorted(set(r["family"] for r in rows)):
            subset=[r for r in rows if r["family"]==family]
            state["by_family"][family]={key:sum(r[key] for r in subset)
                for key in ("passed","calls","repeated_calls","output_tokens","uncached_tokens",
                            "duplicate_grams","grams")}
    pairs=list(zip(cells["A0"],cells["R1"],strict=True))
    both=[p for p in pairs if all(r["passed"] for r in p)]
    by_pair={cell:{k:sum(pair[j][k] for pair in both)
                   for k in ("uncached_tokens","output_tokens","calls","steps")}
             for j,cell in enumerate(s.CELLS)}
    return dict(cells=result,eligible=s.rank(result,result["A0"]),joint_pass=len(both),paired=by_pair,
                only_A0=sum(a["passed"] and not b["passed"] for a,b in pairs),
                only_R1=sum(b["passed"] and not a["passed"] for a,b in pairs))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("config",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("dest",type=Path)
    args=parser.parse_args()
    cells=verify(args.config,args.folder,args.dest)
    summary=summarize(cells)
    (args.dest/"trial.jsonl").write_bytes(b"".join((args.folder/(c+".jsonl")).read_bytes() for c in cells))
    (args.dest/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf8",newline="\n")
    print(summary["eligible"],summary["joint_pass"],summary["paired"])
