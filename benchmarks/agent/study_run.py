"""One append-only campaign on the local dsh runtime. Exits close both listeners."""
import argparse
import contextlib
import http.server
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request

import study_plan as p
from study import ROOT, stable
from study_score import score, snapshot
from state_eval import execute


def local_model(key):
    request=urllib.request.Request("http://127.0.0.1:8087/v1/models",
                                   headers={"Authorization":"Bearer "+key})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request,timeout=8) as response:
        models=json.load(response)["data"]
    if not any(m["id"]==p.MODEL and m["status"]["value"]=="loaded"
               and m["max_model_len"]==524288 for m in models):
        raise RuntimeError("Local model unavailable")


@contextlib.contextmanager
def services(root, *, offline=False):
    pages={"/"+f.name:f.read_bytes() for f in p.WWW.glob("*.html") if not f.is_symlink()}
    class Pages(http.server.BaseHTTPRequestHandler):
        def log_message(self,*args):
            pass
        def do_GET(self):
            data=pages.get(self.path)
            if data is None:
                return self.send_error(404)
            self.send_response(200)
            self.send_header("Content-Type","text/html; charset=utf-8")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            self.wfile.write(data)
    usage=root/"usage.jsonl"
    os.environ["EVAL_USAGE_LOG"]=str(usage)
    server=contextlib.nullcontext() if offline else http.server.HTTPServer(("127.0.0.1",8899),Pages)
    with server as web, (root/"proxy.txt").open("ab") as log:
        with socket.socket() as test:
            test.bind(("127.0.0.1",8089))
        command=[sys.executable,"-B","-X","utf8",str(ROOT/"harness/proxy.py"),"--host","127.0.0.1",
                 "--listen","8089","--upstream","http://127.0.0.1:8087","--usage-log",str(usage),
                 "--lang-reminder","--isolate-prefix","--log",str(root/"rewrite.log")]
        proxy=subprocess.Popen(command,stdout=log,stderr=log)
        if web:
            thread=threading.Thread(target=web.serve_forever,daemon=True)
            thread.start()
        try:
            for _ in range(100):
                if proxy.poll() is not None:
                    raise RuntimeError("Meter startup failed")
                try:
                    with socket.create_connection(("127.0.0.1",8089),timeout=1):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise TimeoutError("Meter not ready")
            yield usage
        finally:
            if proxy.poll() is None:
                proxy.terminate()
                proxy.wait(timeout=10)
            if web:
                web.shutdown()
                thread.join()


def attempt(e,task,spec,item,nonce,key,usage,root):
    token=p.trace(nonce,item)
    def setup(ws):
        for f in spec["files"]:
            target=ws/f
            target.parent.mkdir(parents=True,exist_ok=True)
            if "fixture" in task:
                target.write_bytes(task["fixture"][f])
            else:
                shutil.copyfile(Path(task.get("base") or e.FILES)/f,target)
        before=snapshot(ws)
        if before!={**spec["files"],"AGENTS.md":p.sha(ROOT/"harness/SYSTEM.md")}:
            raise ValueError("Workspace drift")
        return before
    with tempfile.TemporaryDirectory(prefix="dsh-") as tmp:
        e.RUNS=Path(tmp)
        guard=p.GUARD.copy()
        if "fixture" in task:
            guard["trialTools"]=p.study_development.READ_ONLY
        run=execute(e,e.RUNS,"work",p.ARM,key,spec["limits"]["wall"],setup,p.question(e,task),
                    guard,compact_python="paths",local_title=True,trace_id=token)
        archive=root/"private"/str(item["index"])
        try:
            return score(e,task,spec,item,run,usage,archive)
        finally:
            archive.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(run[4],archive/"events.jsonl")
            shutil.copyfile(run[4].parent/"stderr.txt",archive/"stderr.txt")
            for n,session in enumerate(run[4].parent.rglob("session.v4.jsonl.zstd")):
                shutil.copyfile(session,archive/f"session-{n}.zstd")


def smoke(e,key,usage,root):
    task=dict(id=p.REGRESSION[0],files=[],prompt="Trả lời chính xác bằng một từ OK.",
              grade=lambda text,ev:(text.strip()=="OK",""),safety=None)
    spec=dict(files={},pages={},limits=p.LIMITS)
    item=dict(index=0,pair=0)
    nonce=os.urandom(16).hex()
    item["seed"]=1+int(p.trace(nonce,item)[:8],16)%2147483646
    row=attempt(e,task,spec,item,nonce,key,usage,root)
    print(json.dumps(row),flush=True)
    if row["incomplete"] or row["status"]!=0:
        raise RuntimeError("Preflight incomplete")


def campaign(e,key,config,path):
    plan=json.loads(path.read_bytes())
    original=p.sha(path)
    p.verify(plan,e,config)
    repo_path=path.resolve().relative_to(ROOT).as_posix()
    if p.git("status","--porcelain","--",repo_path):
        raise ValueError("Commit plan before use")
    root=ROOT/"results/local"/("study-"+plan["nonce"])
    root.mkdir(parents=True,exist_ok=False)
    tasks={t["id"]:t for t in e.TASKS}
    if plan["lane"]=="development":
        tasks={name:p.study_development.build(name,plan["seed"]) for name in plan["tasks"]}
    print(root.name,original,flush=True)
    with services(root,offline=plan["lane"]=="development") as usage, (root/"trial.jsonl").open("xb") as out:
        for item in plan["order"]:
            spec=plan["tasks"][item["case"]]
            if not spec["eligible"]:
                row=dict(**item,status="excluded")
            else:
                if original!=p.sha(path) or p.code()!=plan["sources"]:
                    raise ValueError("Campaign changed")
                local_model(key)
                row=attempt(e,tasks[item["case"]],spec,item,plan["nonce"],key,usage,root)
            out.write(stable(row)+b"\n")
            out.flush()
            os.fsync(out.fileno())
            if spec["eligible"]:
                print(item["index"],item["case"],row["passed"],row["wall"],row["uncached_tokens"],
                      row["first_cached"],row["errors"],row["incomplete"],flush=True)
                if row["executed"]:
                    raise RuntimeError("Scope violation")
                if row["incomplete"] and not row["timeout"] and row["status"]==0:
                    raise RuntimeError("Incomplete telemetry")
    if original!=p.sha(path):
        raise ValueError("Plan drift")
    p.verify(plan,e,config)
    (root/"verified.json").write_bytes(stable(dict(plan=original,trials=p.sha(root/"trial.jsonl"))))
    print("Verified",flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("plan",nargs="?",type=Path)
    parser.add_argument("--config",type=Path)
    parser.add_argument("--smoke",action="store_true")
    args=parser.parse_args()
    key=os.environ.pop("STRATA_API_KEY","")
    os.environ.pop("BENCH_API_KEY",None)
    if not key:
        parser.error("Missing local API credential")
    e=p.configure()
    local_model(key)
    os.environ["AGENT_TOOLS_READER_KEY"]=key
    if args.smoke:
        with tempfile.TemporaryDirectory(prefix="preflight-",dir=ROOT/"results/local") as tmp:
            with services(Path(tmp)) as usage:
                smoke(e,key,usage,Path(tmp))
    elif args.plan and args.config:
        campaign(e,key,args.config,args.plan)
    else:
        parser.error("Provide a plan and --config or --smoke")
