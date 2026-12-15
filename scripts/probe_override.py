"""Compare simultaneous requests on one loaded engine. Never log model text."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
from threading import Barrier
import sys
import time

import arm_watch
import sampler_grid as grid


def main(folder):
    pipe=folder/"override.gen"
    if pipe.stat().st_size:
        raise ValueError("Expected empty GEN log")
    with grid.request("/v1/models") as reply:
        model,=[m["id"] for m in json.load(reply)["data"] if m["status"]["value"]=="loaded"]
    common=dict(model=model,stream=True,stream_options=dict(include_usage=True),
                messages=[dict(role="user",content="Repeat the word blue eight times.")],
                chat_template_kwargs=dict(enable_thinking=False,preserve_thinking=True),
                temperature=.6,top_p=.95,top_k=20,min_p=0,seed=20261216,max_tokens=12,
                penalty_last_n=4096,presence_penalty=0,frequency_penalty=0)
    barrier=Barrier(2,timeout=5)

    def send(value):
        arm_watch.check(folder,"override")
        body=dict(common,repetition_penalty=value)
        barrier.wait()
        start=time.perf_counter()
        _,_,usage,first,_=grid.completion(body,start,start+90)
        return dict(requested=value,start=start,end=time.perf_counter(),ttft=first,
                    output_tokens=usage["completion_tokens"])

    with ThreadPoolExecutor(max_workers=2) as pool:
        rows=list(pool.map(send,[1.,1.08]))
    for row in sorted(rows,key=lambda r:r["end"]):
        arm_watch.record(folder,"override",row["ttft"])
    gen=[json.loads(x) for x in pipe.read_bytes().splitlines()]
    result=dict(model=model,requests=rows,engine_input=gen,
                overlapping=max(r["start"] for r in rows)<min(r["end"] for r in rows))
    with (folder/"probe.json").open("x",encoding="utf8") as stream:
        json.dump(result,stream,indent=2)
    print(json.dumps(result))
    arm_watch.check(folder,"override")
    if not result["overlapping"] or len(gen)!=2:
        raise ValueError("Inconclusive concurrent probe")


if __name__=="__main__":
    main(Path(sys.argv[1]))
