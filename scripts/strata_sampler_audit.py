"""Local, opt-in Strata launcher. Record only GEN sampler fields after a successful pipe flush."""
import json
import os
from pathlib import Path
import re
import sys
import time

KEYS={"temperature","top_p","top_k","min_p","seed","penalty_repeat","penalty_last_n",
      "penalty_freq","penalty_present"}


def fields(line):
    if not line.startswith("GEN "):
        return None
    items=line.split(" ",24)
    if not items[1].isdigit():
        raise ValueError("Malformed generation header")
    row={"n_predict":int(items[1])}
    for pair in items[2:]:
        k,sep,v=pair.partition("=")
        if not sep:
            break
        if k in KEYS:
            if not re.fullmatch(r"-?[0-9]+(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?",v):
                raise ValueError("Invalid numeric sampler field")
            row[k]=float(v) if "." in v or "e" in v.lower() else int(v)
    if "penalty_repeat" in row:
        row["repetition_penalty"]=row["penalty_repeat"]
    return row


class LoggedPipe:
    def __init__(self,pipe,log):
        self.pipe=pipe
        self.log=log
        self.pending=[]

    def __getattr__(self,name):
        return getattr(self.pipe,name)

    def write(self,line):
        record=fields(line)
        count=self.pipe.write(line)
        if record is not None and count==len(line):
            self.pending.append(record)
        return count

    def flush(self):
        self.pipe.flush()
        for row in self.pending:
            print(json.dumps(dict(row,flushed=time.time()),allow_nan=False),file=self.log,flush=True)
        self.pending.clear()


def main():
    root=Path.cwd()
    if not (root/"serve/server.py").is_file():
        raise ValueError("Start in the Strata terminal directory")
    sys.path.insert(0,str(root))
    from serve import server
    log=Path(os.environ["SAMPLER_GEN_LOG"])
    real=server.popen
    with log.open("x",encoding="utf8") as stream:
        def launch(what,args,*extra,**kw):
            proc=real(what,args,*extra,**kw)
            if what=="the Strata engine" and "--serve" in args:
                proc.stdin=LoggedPipe(proc.stdin,stream)
            return proc
        server.popen=launch
        return server.main()


if __name__=="__main__":
    sys.exit(main())
