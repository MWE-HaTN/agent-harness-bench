"""Shared stop signals for local studies. Sample one TTFT per fresh trial."""
import json
import math
from pathlib import Path
import statistics
import time


def check(folder,arm):
    folder=Path(folder)
    guard=folder/"watchdog.log"
    if any((folder/name).exists() for name in ("watchdog.stop","watchdog.done")):
        raise RuntimeError("Arm closed by watchdog")
    lines=guard.read_bytes().splitlines()
    if not lines or time.time()-guard.stat().st_mtime>90:
        raise RuntimeError("Missing or expired watchdog")
    last=json.loads(lines[-1])
    if last["arm"]!=arm or last["status"]!="ok":
        raise RuntimeError("Wrong watchdog arm or stop condition")
    return last


def record(folder,arm,seconds):
    folder=Path(folder)
    path=folder/"ttft.jsonl"
    history=[json.loads(x)["ttft"] for x in path.read_bytes().splitlines()] if path.exists() else []
    valid=isinstance(seconds,(float,int)) and math.isfinite(seconds) and seconds>0
    median=statistics.median(history+[seconds]) if valid else None
    stop=not valid or seconds>2*median
    with path.open("a",encoding="utf8") as stream:
        print(json.dumps(dict(arm=arm,n=len(history)+1,ttft=seconds if valid else None,
                              median=median,stop=stop)),file=stream)
    if stop:
        (folder/"watchdog.stop").write_text("ttft",encoding="ascii")
    return not stop
