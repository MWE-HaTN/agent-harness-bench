"""One additional arm only, using the original six fixtures and the frozen sampler runner."""
import argparse
import json
import time
import sampler_grid
from pathlib import Path
from sampler_grid import ROOT, sha, prepare, run
import sampler_cases as s


def verify(folder,config):
    frozen=ROOT/"results/published/sampler-20261216/plan.json"
    old=json.loads(frozen.read_bytes())
    plan=json.loads((folder/"plan.json").read_bytes())
    for key in ("runner","fixtures","audit","order","limits","seed","rounds","model",
                "server","kv","thinking","tool","source_config","metric","isolation"):
        if old[key]!=plan[key]:
            raise ValueError("Grid difference: "+key)
    params=dict(old["configuration"]["A0"]["sampling"],repetition_penalty=1.02,penalty_last_n=512)
    if (plan["cells"]!=["R2"] or plan["configuration"]["R2"]["sampling"]!=params
            or sha(config)!=old["source_config"]):
        raise ValueError("Wrong R2 settings")
    return plan


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("config",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("mode",choices=("lock","run"))
    args=parser.parse_args()
    frozen=ROOT/"results/published/sampler-20261216/plan.json"
    plan=json.loads(frozen.read_bytes())
    s.CELLS={"R2":(1.02,512)}
    if args.mode=="lock":
        prepare(args.config,args.folder,plan["model"],"screen",["R2"])
    verify(args.folder,args.config)
    if args.mode=="run":
        guard=args.folder/"watchdog.log"
        def guarded_completion(*values,**options):
            if ((args.folder/"watchdog.stop").exists() or time.time()-guard.stat().st_mtime>90
                    or json.loads(guard.read_bytes().splitlines()[-1])["status"]!="ok"):
                raise RuntimeError("Watchdog stop between requests")
            return original(*values,**options)
        original=sampler_grid.completion
        sampler_grid.completion=guarded_completion
        run(args.config,args.folder,"R2")
        verify(args.folder,args.config)


if __name__=="__main__":
    main()
