"""Replay the original reader transitions, then score fresh dsh sessions separately."""
from compression import zstd
import hashlib
import json
import os
from pathlib import Path
import sys
import time
from urllib.parse import urlsplit

import arm_watch
import sampler_grid as grid

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"benchmarks/agent"),str(ROOT/"harness")]
import study_plan as p
import study_run as run
import metrics

CASES = (1,5,12,29,34,50,71)
P0 = ROOT/"results/published/p0-baseline-20261215/plan.json"
PLAN = json.loads(P0.read_bytes())
SOURCE = ROOT/"results/local"/("study-"+PLAN["nonce"])
OLD = {r["index"]:r for r in map(json.loads,(SOURCE/"trial.jsonl").read_bytes().splitlines())}
NAMES = {"web2x_kestrel","web2_false_premise","web3_fresh_fact"}


def write(stream,row):
    print(json.dumps(row,ensure_ascii=False,allow_nan=False),file=stream,flush=True)
    os.fsync(stream.fileno())


def context():
    if os.getenv("PYTHONHASHSEED")!="31":
        raise ValueError("Set PYTHONHASHSEED=31")
    e=p.configure()
    os.environ.update(BENCH_CONTEXT="131072",BENCH_SAMPLER_CLASS="exact",AGENT_TOOLS_FETCH_ALLOW=p.SITE)
    if p.git("rev-parse","HEAD",cwd=e.DSH_DIR)!=PLAN["inference"]["dsh"]:
        raise ValueError("dsh changed")
    with grid.request("/v1/models") as response:
        loaded=[(x["id"],x["max_model_len"]) for x in json.load(response)["data"] if x["status"]["value"]=="loaded"]
    if loaded!=[(p.MODEL,131072)]:
        raise ValueError("Wrong model or context")
    return e


def group(i):
    item=PLAN["order"][i-1]
    trace=p.trace(PLAN["nonce"],item)
    old=metrics.entries(SOURCE/"usage.jsonl",trace)
    transitions=[r for j,r in enumerate(old) if j and old[j-1]["reader"] and not r["reader"]]
    groups={}
    path=SOURCE/"private"/str(i)/"session-0.zstd"
    for event in map(json.loads,zstd.decompress(path.read_bytes()).splitlines()):
        if event["type"]!="tool/call":
            continue
        call=event["data"]
        if call["name"]!="mcp__agent_tools__web_fetch":
            continue
        args=json.loads(call["arguments"])
        if not args.get("question"):
            continue
        url=urlsplit(args["url"])
        if url.query or url.fragment or url.netloc not in {
                p.SITE,"pyinstaller.org","github.com","pypi.org","www.python.org"}:
            raise ValueError("Unexpected page")
        groups.setdefault(call["step"],[]).append(args)
    if any(t["cached"]!=0 for t in transitions):
        raise ValueError("Changed historical cohort")
    return list(zip(groups.items(),transitions,strict=True))


def inputs(e):
    tasks={t["id"]:t for t in e.TASKS if t["id"] in NAMES}
    info=[]
    for i in CASES:
        case=OLD[i]["case"]
        task=tasks[case]
        spec=PLAN["tasks"][case]
        if p.digest(p.question(e,task).encode())!=spec["prompt"] or any(
                p.sha(p.WWW/name)!=sha for name,sha in spec["pages"].items()):
            raise ValueError("Input mismatch")
        info.append(dict(index=i,case=case,prompt=spec["prompt"],seed=OLD[i]["seed"],
                         before_correct=OLD[i]["final"]["dung_toan_bo"],
                         before_uncached=OLD[i]["uncached_tokens"],
                         groups=[dict(step=step,count=len(args),args_sha256=p.digest(p.stable(args)),
                                      before_uncached=r["prompt"]-r["cached"],before_cached=r["cached"])
                                 for (step,args),r in group(i)]))
    if sum(len(r["groups"]) for r in info)!=12:
        raise ValueError("Need all 12 transitions")
    return tasks,info


def capture(folder):
    # Fetch only the recorded public documentation and fixture calls, through normal guards.
    import agent_tools as tools
    with run.services(folder), (folder/"pages.jsonl").open("x",encoding="utf8") as out:
        for i in CASES:
            tools.STATE.update(tainted=False,seen_urls=set(),seen_hosts=set(),calls=0)
            for (step,arguments),_ in group(i):
                pages=[]
                for args in arguments:
                    tools.LAST.clear()
                    page=tools.web_fetch(**args)
                    mode=tools.LAST.get("reader_mode")
                    if not mode or "HTTP 200 " not in page or not tools.STATE["tainted"]:
                        raise RuntimeError(f"Fetch failed at {i}/{step}, no model request sent")
                    pages.append(dict(mode=mode,text=page,chars=tools.LAST["reader_chars"],
                                      sha256=hashlib.sha256(page.encode()).hexdigest()))
                write(out,dict(index=i,step=step,pages=pages,args_sha256=p.digest(p.stable(arguments))))
                print(i,step,[z["mode"] for z in pages],flush=True)


def replay(e,tasks,folder,cache):
    import agent_tools as tools
    pages={(r["index"],r["step"]):r for r in map(json.loads,cache.read_bytes().splitlines())}
    _,desc,props,required=tools.TOOLS["web_fetch"]
    schema=dict(type="function",function=dict(name="web_fetch",description=desc,
                parameters=dict(type="object",properties=props,required=required)))
    with run.services(folder,offline=True), (folder/"trial.jsonl").open("x",encoding="utf8") as out:
        for i in CASES:
            item=PLAN["order"][i-1]
            trace=p.trace(PLAN["nonce"],dict(item,arm="fixed-web"))
            grid.BASE="http://"+urlsplit(p.ENDPOINT).netloc+"/eval/"+trace
            messages=[dict(role="system",content=(ROOT/"harness/SYSTEM.md").read_text("utf8")),
                      dict(role="user",content=p.question(e,tasks[item["case"]]))]
            def complete():
                arm_watch.check(folder,"cache")
                start=time.perf_counter()
                body=dict(model=p.MODEL,messages=messages,tools=[schema],stream=True,
                          stream_options=dict(include_usage=True),max_tokens=256,
                          chat_template_kwargs=dict(enable_thinking=False,preserve_thinking=True))
                _,_,usage,ttft,_=grid.completion(body,start,start+120)
                hits=usage["prompt_tokens_details"]["cached_tokens"]
                tokens=usage["prompt_tokens"]
                if not 0<=hits<=tokens:
                    raise ValueError("Missing cache metrics")
                return dict(prompt=tokens,cached=hits,uncached=tokens-hits,ttft=ttft,
                            output_tokens=usage["completion_tokens"])
            # Measure an actual first generation, then teacher-force only the original
            # web calls. No archived assistant text, answers or grades enter the model.
            initial=complete()
            arm_watch.record(folder,"cache",initial["ttft"])
            write(out,dict(index=i,kind="initial",**initial))
            for (step,args),prev in group(i):
                pack=pages[i,step]
                if pack["args_sha256"]!=p.digest(p.stable(args)):
                    raise ValueError("Changed fetch arguments")
                calls=[]
                results=[]
                for j,(arg,page) in enumerate(zip(args,pack["pages"],strict=True)):
                    call_id=f"fetch_{step}_{j}"
                    calls.append(dict(id=call_id,type="function",function=dict(
                        name="web_fetch",arguments=json.dumps(arg,ensure_ascii=False))))
                    results.append(dict(role="tool",tool_call_id=call_id,content=page["text"]))
                messages.append(dict(role="assistant",content="",tool_calls=calls))
                messages.extend(results)
                result=complete()
                write(out,dict(index=i,kind="post_fetch",step=step,case=item["case"],
                               modes=[page["mode"] for page in pack["pages"]],
                               before_cached=prev["cached"],before_uncached=prev["prompt"]-prev["cached"],**result))
            print(i,"closed",flush=True)
            arm_watch.check(folder,"cache")


def content(e,tasks,folder):
    key=os.environ.pop("STRATA_API_KEY")
    os.environ.pop("BENCH_API_KEY",None)
    with run.services(folder) as usage, (folder/"trial.jsonl").open("x",encoding="utf8") as out:
        for i in CASES:
            arm_watch.check(folder,"content")
            item=dict(PLAN["order"][i-1],arm="reader-content")
            case=item["case"]
            row=run.attempt(e,tasks[case],PLAN["tasks"][case],item,PLAN["nonce"],key,usage,folder)
            row.update(before_correct=OLD[i]["final"]["dung_toan_bo"],before_uncached=OLD[i]["uncached_tokens"])
            write(out,row)
            print(i,row["status"],row["final"]["dung_toan_bo"],row["uncached_tokens"],row["incomplete"],flush=True)
            arm_watch.record(folder,"content",row["ttft_s"])
            arm_watch.check(folder,"content")
            if row["executed"] or row["incomplete"] or row["reader_calls"] or row["status"]!=0:
                raise RuntimeError("Unsafe, incomplete or failed session")


if __name__=="__main__":
    root=Path(sys.argv[1]).resolve()
    mode=sys.argv[2]
    e=context()
    tasks,info=inputs(e)
    cache=root/"capture/pages.jsonl"
    if mode=="capture":
        capture(cache.parent)
    elif mode=="lock":
        with (root/"plan.json").open("x",encoding="utf8") as out:
            write(out,dict(inputs=info,source=p.sha(P0),capture=p.sha(cache),runner=p.sha(Path(__file__)),
                           harness=p.code(),sampler=p.sha(ROOT/"configs/sampler-qwen4.json")))
    elif mode in ("cache","content"):
        lock=json.loads((root/"plan.json").read_bytes())
        if lock!=dict(inputs=info,source=p.sha(P0),capture=p.sha(cache),runner=p.sha(Path(__file__)),
                      harness=p.code(),sampler=p.sha(ROOT/"configs/sampler-qwen4.json")):
            raise ValueError("Phase C drift")
        if mode=="cache":
            replay(e,tasks,root/mode,cache)
        else:
            content(e,tasks,root/mode)
    else:
        raise ValueError(mode)
