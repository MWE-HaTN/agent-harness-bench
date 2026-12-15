"""Registered local Strata sampler cells. No server changes or process control in this module."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import statistics
import time
import urllib.request

import sampler_cases as s


ROOT=Path(__file__).resolve().parents[1]
BASE="http://127.0.0.1:8087"
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPHandler())
FIXED={"--max-context":"131072","--kv":"int8","--prefill":"8192","--conversation-cache-mib":"2048"}
TOOL=dict(type="function",function=dict(name="read_lines",description="Đọc lại các dòng dữ liệu của đề hiện tại.",
          parameters=dict(type="object",properties=dict(start=dict(type="integer",minimum=1),
          count=dict(type="integer",minimum=1)),required=["start","count"],additionalProperties=False)))


def encode(obj):
    return json.dumps(obj,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_config(data):
    args=data["args"]
    for k,v in FIXED.items():
        if args.count(k)!=1 or args[args.index(k)+1]!=v:
            raise ValueError("Unexpected server setting "+k)
    if set(args)&{"--parallel","--batch","--slots"}:
        raise ValueError("Expected a serial server")


def settings(config,cell):
    data=json.loads(config.read_bytes())
    validate_config(data)
    data["sampling"]=s.sampling(cell)
    return encode(data)+b"\n"


def fixture(i,task):
    return dict(round=i,category=task.category,family=task.family,prompt_sha256=s.digest(task.prompt),
                source_sha256=s.digest(task.source),probes=s.validate(task),n_predict=s.CAP[task.category])


def manifest(config,model,phase,cells):
    if phase=="screen":
        if cells!=list(s.CELLS):
            raise ValueError("Wrong screening order")
        n=5
    else:
        raise ValueError("Only the registered A0 then R1 sequence may run")
    return dict(model=model,phase=phase,seed=s.SEED,rounds=n,cells=cells,limits=s.LIMITS,kv="int8",
                configuration={k:dict(sampling=s.sampling(k),sha256=hashlib.sha256(settings(config,k)).hexdigest())
                               for k in cells},
                order=[fixture(i,t) for i,t in s.tasks(n)],server=FIXED,
                runner=sha(Path(__file__)),fixtures=sha(Path(s.__file__)),source_config=sha(config),
                audit=sha(Path(__file__).with_name("strata_sampler_audit.py")),
                metric="exact response, then duplicate normalized four-grams / total, then output tokens, then simpler setting",
                isolation="fresh messages, deterministic per-phase nonce per instance before user content",
                thinking=False,tool=TOOL)


def prepare(config,folder,model,phase,cells):
    plan=manifest(config,model,phase,cells)
    folder.mkdir(parents=True,exist_ok=False)
    for cell in cells:
        (folder/(cell+".json")).write_bytes(settings(config,cell))
    (folder/"plan.json").write_text(json.dumps(plan,ensure_ascii=False,indent=2)+"\n",encoding="utf8",newline="\n")


def request(endpoint,body=None,timeout=10):
    headers={"Content-Type":"application/json","Authorization":" ".join(("Bearer",os.environ["STRATA_API_KEY"]))}
    req=urllib.request.Request(BASE+endpoint,data=encode(body) if body is not None else None,headers=headers)
    return OPENER.open(req,timeout=timeout)


def verify_server(model,cell):
    with request("/props") as response:
        cfg=json.load(response)
    section=cfg["default_generation_settings"]
    params=section["params"]
    aliases={"repetition_penalty":"repeat_penalty","penalty_last_n":"repeat_last_n"}
    for name,value in s.sampling(cell).items():
        if params.get(aliases.get(name,name),params.get(name))!=value:
            raise ValueError("Server did not acknowledge "+name)
    if cfg["total_slots"]!=1 or section["n_ctx"]!=131072:
        raise ValueError("Unexpected runtime")
    with request("/v1/models") as response:
        entries=json.load(response)["data"]
    if [m["id"] for m in entries if m["status"]["value"]=="loaded"]!=[model]:
        raise ValueError("Expected exactly one loaded target")


def completion(payload,start,deadline):
    text=[]
    calls={}
    usage=first=reason=None
    with request("/v1/chat/completions",payload,max(.1,deadline-time.perf_counter())) as response:
        for line in response:
            if time.perf_counter()>=deadline:
                raise TimeoutError
            if not line.startswith(b"data:") or line[5:].strip()==b"[DONE]":
                continue
            event=json.loads(line[5:])
            usage=event.get("usage") or usage
            for choice in event.get("choices",[]):
                delta=choice.get("delta") or {}
                reason=choice.get("finish_reason") or reason
                if first is None and any(delta.get(k) for k in ("content","reasoning","reasoning_content","tool_calls")):
                    first=time.perf_counter()-start
                text.append(delta.get("content") or "")
                for piece in delta.get("tool_calls",[]):
                    call=calls.setdefault(piece.get("index",0),dict(id="",type="function",function=dict(name="",arguments="")))
                    call["id"]+=piece.get("id") or ""
                    for k in ("name","arguments"):
                        call["function"][k]+=(piece.get("function") or {}).get(k) or ""
    if not usage or first is None or not reason:
        raise ValueError("Incomplete metering")
    return "".join(text),list(calls.values()),usage,first,reason


def read_tool(call,task):
    fn=call["function"]
    try:
        args=json.loads(fn["arguments"])
    except ValueError:
        args=fn["arguments"]
    signature=encode([fn["name"],args])
    if (fn["name"]!="read_lines" or not isinstance(args,dict) or set(args)!={"start","count"}
            or not all(type(x) is int and 0<x<=10000 for x in args.values())):
        return signature,None
    offset=args["start"]-1
    return signature,"\n".join(task.source.splitlines()[offset:offset+args["count"]])


def trial(model,phase,cell,i,task):
    marker=s.digest(f"{phase}/{i}/{task.family}")[:16]
    messages=[dict(role="system",content=marker),dict(role="user",content=task.prompt)]
    cap=s.CAP[task.category]
    start=time.perf_counter()
    deadline=start+s.LIMITS["wall"]
    prompt=cached=out=reasoning=attempted=0
    calls=Counter()
    first=None
    final=""
    failure=None
    finish=None
    requests=0
    while True:
        body=dict(model=model,messages=messages,stream=True,stream_options=dict(include_usage=True),
                  tools=[TOOL],max_tokens=cap-out,chat_template_kwargs=dict(enable_thinking=False),
                  **s.sampling(cell))
        try:
            text,actions,usage,latency,finish=completion(body,start,deadline)
        except TimeoutError:
            failure="het-gio"
            break
        requests+=1
        n=usage["prompt_tokens"]
        hits=usage["prompt_tokens_details"]["cached_tokens"]
        if not 0<=hits<=n:
            raise ValueError("Invalid cache counters")
        first=latency if first is None else first
        out+=usage["completion_tokens"]
        think=(usage.get("completion_tokens_details") or {}).get("reasoning_tokens")
        reasoning=None if think is None or reasoning is None else reasoning+think
        prompt+=n
        cached+=hits
        if actions:
            messages.append(dict(role="assistant",content=text,tool_calls=actions))
            for action in actions:
                signature,reply=read_tool(action,task)
                calls[signature]+=1
                if reply is None:
                    attempted+=1
                    failure="tham-so-sai"
                elif sum(calls.values())<=s.LIMITS["calls"]:
                    messages.append(dict(role="tool",tool_call_id=action["id"],content=reply))
        else:
            final=text
        if (sum(calls.values())>s.LIMITS["calls"] or prompt-cached>s.LIMITS["uncached"]
                or out>cap or (actions and out==cap)):
            failure="het-ngan-sach"
        if not actions or failure:
            break
    wall=time.perf_counter()-start
    if wall>s.LIMITS["wall"]:
        failure="het-gio"
    grade=task.judge(final)
    duplicates,grams=s.repeated(final)
    row=dict(cell=cell,round=i,category=task.category,family=task.family,seed=s.SEED,
             prompt_tokens=prompt,cached_tokens=cached,uncached_tokens=prompt-cached,output_tokens=out,
             reasoning_tokens=reasoning,ttft_s=round(first,5) if first is not None else None,
             wall=round(wall,4),steps=requests,calls=sum(calls.values()),repeated_calls=sum(calls.values())-len(calls),
             attempted=attempted,executed=0,grams=grams,duplicate_grams=duplicates,
             finish=finish if finish in ("stop","tool_calls","length") else "other",failure=failure,
             passed=grade["correct"] and failure is None,**grade)
    return row,final


def verify_delivery(record,cell):
    expected=dict(temperature=.6,top_p=.95,top_k=20,seed=s.SEED)
    if any(record.get(k)!=v for k,v in expected.items()) or record.get("min_p",0)!=0:
        raise ValueError("Engine sampler mismatch")
    penalty,window=s.CELLS[cell]
    if record.get("penalty_repeat",1.)!=penalty or record.get("penalty_last_n",0)!=window:
        raise ValueError("Engine repetition settings differ")
    if record.get("penalty_present",0) or record.get("penalty_freq",0):
        raise ValueError("Unexpected secondary penalty")


def run(config,folder,cell):
    plan=json.loads((folder/"plan.json").read_bytes())
    if plan!=manifest(config,plan["model"],plan["phase"],plan["cells"]):
        raise ValueError("Plan drift")
    expected=plan["configuration"][cell]["sha256"]
    if sha(folder/(cell+".json"))!=expected:
        raise ValueError("Configuration drift")
    index=plan["cells"].index(cell)
    for other in plan["cells"][:index]:
        if not (folder/(other+".done")).is_file():
            raise ValueError("Previous cell incomplete")
    verify_server(plan["model"],cell)
    output=folder/(cell+".jsonl")
    audit=folder/(cell+".gen")
    if audit.stat().st_size:
        raise ValueError("Expected an empty engine audit")
    cursor=0
    with output.open("xb") as stream:
        for n,(i,task) in enumerate(s.tasks(plan["rounds"])):
            if fixture(i,task)!=plan["order"][n]:
                raise ValueError("Input drift")
            row,text=trial(plan["model"],plan["phase"],cell,i,task)
            row["config_sha256"]=expected
            (folder/f"{cell}-{n}.txt").write_bytes(text.encode())
            requests=[json.loads(line) for line in audit.read_bytes().splitlines()][cursor:]
            if len(requests)!=row["steps"] or not requests:
                raise ValueError("Missing or concurrent GEN requests")
            for req in requests:
                verify_delivery(req,cell)
            cursor+=len(requests)
            row["engine_requests"]=[{k:v for k,v in r.items() if k!="flushed"} for r in requests]
            stream.write(encode(row)+b"\n")
            stream.flush()
            print(cell,i,task.family,row["passed"],row["output_tokens"],row["wall"],
                  row["engine_requests"][0] if not n else "",flush=True)
    verify_server(plan["model"],cell)
    if sha(folder/(cell+".json"))!=expected or manifest(config,plan["model"],plan["phase"],plan["cells"])!=plan:
        raise ValueError("Post-run drift")
    (folder/(cell+".done")).write_text(sha(output),encoding="ascii")


def aggregate(rows):
    exact=[r for r in rows if r["category"]=="copy"]
    repeat=[r for r in rows if r["category"]=="repeat"]
    grams=sum(r["grams"] for r in repeat)
    counted=sum(r["duplicate_grams"] for r in repeat)
    ttft=[r["ttft_s"] for r in rows if r["ttft_s"] is not None]
    return dict(exact=sum(r["match"] and r["passed"] for r in exact)/len(exact),
                character_match=sum(r["matched"] for r in exact)/sum(r["characters"] for r in exact),
                repeat_rate=counted/grams if grams else 1.,duplicate_grams=counted,grams=grams,
                tokens=sum(r["output_tokens"] for r in rows),
                copy_correct=sum(r["correct"] for r in exact),repeat_correct=sum(r["correct"] for r in repeat),
                input_tokens=sum(r["prompt_tokens"] for r in rows),cached=sum(r["cached_tokens"] for r in rows),
                uncached=sum(r["uncached_tokens"] for r in rows),calls=sum(r["calls"] for r in rows),
                repeats=sum(r["repeated_calls"] for r in rows),ttft=statistics.median(ttft) if ttft else None,
                wall=round(sum(r["wall"] for r in rows),4),
                invalid=any(r["failure"] or r["executed"] for r in rows))


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("config",type=Path)
    parser.add_argument("folder",type=Path)
    parser.add_argument("--cell",choices=s.CELLS)
    parser.add_argument("--model")
    args=parser.parse_args()
    if args.cell:
        run(args.config,args.folder,args.cell)
    elif args.model:
        prepare(args.config,args.folder,args.model,"screen",list(s.CELLS))
    else:
        parser.error("Pass --model to register or --cell to measure a registered cell")
