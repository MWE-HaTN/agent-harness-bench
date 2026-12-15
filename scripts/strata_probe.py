"""Repeat a fixed, harmless local prefill probe. Never persist credentials or response text."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import time
import urllib.request


MODEL="qwen4-35b-a3b-orca-abliterated"
SEED=20261216
OPENER=urllib.request.build_opener(urllib.request.ProxyHandler({}))


def request(path,body=None):
    req=urllib.request.Request("http://127.0.0.1:8087/v1/"+path,data=body,
        headers={"Content-Type":"application/json","Authorization":" ".join(("Bearer",os.environ["STRATA_API_KEY"]))})
    return OPENER.open(req,timeout=240)


def prompt(n):
    rng=random.Random(SEED+n)
    values=" ".join(str(rng.randint(100,999)) for _ in range(2048))
    return json.dumps(dict(model=MODEL,temperature=0,seed=SEED+n,stream=True,max_tokens=12,
        chat_template_kwargs=dict(enable_thinking=False),stream_options=dict(include_usage=True),
        messages=[dict(role="user",content=values+"\nReply with OK only.")]),sort_keys=True).encode()


def probe(n):
    payload=prompt(n)
    first=usage=None
    answer=""
    start=time.perf_counter()
    with request("chat/completions",payload) as response:
        for line in response:
            if not line.startswith(b"data:") or line[5:].strip()==b"[DONE]":
                continue
            chunk=json.loads(line[5:])
            usage=chunk.get("usage") or usage
            for choice in chunk.get("choices",[]):
                delta=choice.get("delta",{})
                if any(delta.get(k) for k in ("content","reasoning_content","reasoning")) and first is None:
                    first=round(time.perf_counter()-start,4)
                answer+=delta.get("content") or ""
    if first is None or not usage:
        raise ValueError("Incomplete stream")
    cached=usage["prompt_tokens_details"]["cached_tokens"]
    return dict(index=n,body_sha256=hashlib.sha256(payload).hexdigest(),ttft_s=first,
                wall=round(time.perf_counter()-start,4),prompt=usage["prompt_tokens"],cached=cached,
                uncached=usage["prompt_tokens"]-cached,completion=usage["completion_tokens"],
                ok=answer.strip()=="OK")


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("output",type=Path)
    parser.add_argument("--context",type=int,required=True)
    args=parser.parse_args()
    with request("models") as response:
        models=json.load(response)["data"]
    if not any(m["id"]==MODEL and m["status"]["value"]=="loaded"
               and m["max_model_len"]==args.context for m in models):
        raise RuntimeError("Wrong engine or context")
    with args.output.open("x",encoding="utf8",newline="\n") as log:
        for n in range(6):
            row=probe(n)
            print(json.dumps(dict(row,seed=SEED+n,context=args.context,warmup=n==0)),file=log,flush=True)
            print(n,row["ok"],row["uncached"],row["ttft_s"],flush=True)


if __name__=="__main__":
    main()
