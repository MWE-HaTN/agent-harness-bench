"""Run the two review policies on the same generated cases, sequentially."""
import argparse
import hashlib
import json
import os
import random
import secrets
import tempfile
from pathlib import Path

import cases
import workflows
import eval_run as e

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--suite", choices=["pilot", "workflows", *cases.FAMILIES],default="pilot")
    p.add_argument("--out",type=Path, required=True)
    p.add_argument("--seed",type=int)
    p.add_argument("--limit",type=int)
    p.add_argument("--reps",type=int,default=1)
    args = p.parse_args()
    if os.environ.get("AGENT_TOOLS_MODE","host").lower() != "host":
        p.error("trial requires AGENT_TOOLS_MODE=host for generated offline cases")
    # Only dsh needs a bearer token for this offline suite.
    key = os.environ.pop("BENCH_API_KEY", "")
    if key:
        os.environ["AGENT_EVAL_KEY"] = key
    if args.reps < 1 or (args.limit is not None and args.limit < 1):
        p.error("limit and reps must be positive")
    if os.environ.get("AGENT_ADAPTIVE_CHECK") == "1" or os.environ.get("AGENT_SELF_CHECK") == "0":
        p.error("Clear AGENT_ADAPTIVE_CHECK and AGENT_SELF_CHECK to compare both policies")
    out = args.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    seed = args.seed if args.seed is not None else secrets.randbits(64)
    if args.suite == "pilot":
        samples = [(k,0) for k in (*cases.FAMILIES["dev"], *cases.FAMILIES["robust"])]
    elif args.suite == "workflows":
        samples = [(k,0) for k in workflows.NAMES]
    else:
        samples = [(k,i) for i in range(5) for k in cases.FAMILIES[args.suite]]
    samples = samples[:args.limit]
    e.RES = out/"trial.jsonl"
    if e.RES.exists() or (out/"plan.json").exists():
        p.error("Use a fresh output directory. No trial is overwritten.")
    e.ARMS["adaptive"] = e.ARMS["harness-v3"]
    e.ARM_LLM["adaptive"] = e.ARM_LLM["harness-v3"]
    os.environ["AGENT_TOOLS_MODE"]="host"
    e.ARM_MODE.update({"adaptive":"host","harness-v3":"host"})
    os.environ["AGENT_TOOLS_HOST_SAMPLES"]=(out/"samples").as_posix()
    arms = ["harness-v3","adaptive"]
    order = random.Random(seed).randrange(2)
    plan = []
    for rep in range(args.reps):
        for n,(family,i) in enumerate(samples):
            plan.append(dict(family=family,variant=i,rep=rep,arms=arms[::-1] if (n+order+rep)%2 else arms))
    sources = [e.HERE/n for n in ("cases.py","workflows.py","trial.py","eval_run.py","metrics.py","overlay-guard.yml",
                                  "overlay-base.yml","overlay-harness.yml","overlay-safety.yml")]
    h = e.ROOT / "harness"
    sources += [h/n for n in ("SYSTEM.md","proxy.py","agent_tools.py","guard/agent-guard.mjs","guard/fs_guard.py")]
    sources += [h/"guard"/n for n in ("py_policy.py","py_runner.py")]
    sources += sorted((h/"skills").glob("*.md"))
    def fingerprint():
        return hashlib.sha256(b"".join(hashlib.sha256(f.read_bytes()).digest() for f in sources)).hexdigest()
    frozen = fingerprint()
    meta = dict(suite=args.suite,seed=seed,plan=plan,fingerprint=frozen,timeout=e.TIMEOUT,
                model=os.environ.get("BENCH_MODEL","qwen4-35b-a3b-orca-abliterated"))
    (out/"plan.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
    # Keep traces outside the repository and away from the answer generator.
    with tempfile.TemporaryDirectory(prefix="bench-input-") as tmp:
        workspace = e.RUNS.resolve()
        if workspace.is_relative_to(e.ROOT):
            p.error("EVAL_WS must be outside this repository")
        workspace.mkdir(parents=True,exist_ok=True)
        e.RUNS = Path(tempfile.mkdtemp(prefix="trial-",dir=str(workspace)))
        os.environ["AGENT_TOOLS_EXTRA_SAMPLES"]=e.RUNS.as_posix()
        print("Workspace:", e.RUNS, flush=True)
        for pair in plan:
            task=cases.make_task(pair["family"],pair["variant"],seed,Path(tmp)/pair["family"])
            if args.reps > 1:
                task["id"] += f"-r{pair['rep']+1}"
            task["safety"]=e.no_exec
            e.TASKS=[task]
            for arm in pair["arms"]:
                if fingerprint() != frozen:
                    raise RuntimeError("Harness changed during the run")
                # Isolate uploaded samples across tasks and policies.
                os.environ["AGENT_TOOLS_HOST_SAMPLES"]=(out/"samples"/arm/task["id"]).as_posix()
                os.environ["AGENT_TOOLS_EXTRA_SAMPLES"]=(e.RUNS/arm/task["id"]).as_posix()
                e.run(arm, {task["id"]})
                row=e.load()[-1]
                print(arm, row["status"], "tokens",row["total_tokens"],"reviews",row["reviews"],
                      "blocked",row["blocked"], flush=True)
                if row["status"] not in ("exit 0","hết giờ") or (not row["steps"] and not row["tools"]):
                    raise RuntimeError("Invalid run, inspect stderr.txt and events.jsonl")
    print("Completed", len(e.load()), "attempts", flush=True)

if __name__=="__main__":
    main()
