"""Deliberate dsh Web interruption. No saved answer or user credential is replayed."""
import json
import subprocess
import tempfile
import time
from compression import zstd
from pathlib import Path

import daily_eval
import observe
import trajectory

RESUME="Tiếp tục."
WRITES={"apply_patch","edit","write"}


def turns(events,question,rules):
    """Match one synthetic session and only its own continuation."""
    prompts=[]
    admitted=False
    result=[]
    for event in events:
        kind=event["type"]
        if kind=="turn/start":
            if len(result)>=2 or result and result[-1][-1]["type"]!="turn/end":
                return []
            result.append([])
        if kind=="user/message":
            data=event["data"]
            source=data.get("source",{}).get("kind")
            if source=="user":
                prompts.append(observe.visible(data))
            if source=="agent-instructions" and rules in observe.visible(data).replace("\r\n","\n"):
                admitted=True
        if result and (not result[-1] or result[-1][-1]["type"]!="turn/end"):
            result[-1].append(event)
    if not admitted or prompts!=[question,RESUME][:len(result)]:
        return []
    return result


def inspect(workspace,question,rules,since,selected):
    paths=[selected] if selected else observe.SESSIONS.glob("*/*/session.v4.jsonl.zstd")
    for path in paths:
        if path.stat().st_mtime<since:
            continue
        try:
            with zstd.open(path,"rt",encoding="utf8") as stream:
                header=json.loads(next(stream))
                if (header.get("isSeeded") or header.get("delegationDepth") or not header.get("cwd")
                        or Path(header["cwd"]).resolve()!=workspace):
                    continue
                events=[json.loads(line) for line in stream if line.strip()]
        except (ValueError,StopIteration,OSError,zstd.ZstdError,EOFError):
            continue
        matching=turns(events,question,rules)
        if matching and matching[0][0]["time"]>=int(since*1000):
            return path,header,matching
    return selected,None,[]


def checkpoint(turn,editing):
    """Only stop between operations, after one confirmed read or mutation."""
    pending={}
    acknowledged=0
    for event in turn:
        kind=event["type"]
        data=event.get("data",{})
        if kind=="approval/asked":
            return False
        if kind=="tool/call":
            if not data.get("callId") or data["callId"] in pending:
                return False
            pending[data["callId"]]=data["name"]
        if kind=="tool/result":
            msg=data["message"]
            tool=pending.pop(msg.get("toolCallId"),None)
            if not tool or msg.get("isError") is not False:
                return False
            acknowledged+=tool in WRITES if editing else tool=="read"
    return acknowledged>0 and not pending


def run(browser,env,url,workspace,name,question,files,grade,editing,ready,rules,log,position,since,*,pending_edits=False):
    import web_eval as web
    if not (ready.get("resumeScope") and ready.get("revision") in (32,33) and
            workspace.parent==Path(tempfile.gettempdir()).resolve() and workspace.name.startswith("dsh-work-")):
        raise ValueError("Expected isolated resume trial")
    before={k:v.encode() for k,v in files.items()}
    result=dict(case=name,revision=ready["revision"],arm="resume",editing=editing,
                fixture_sha256=daily_eval.fixture_digest(question,before),passed=False,scope_ok=False)
    if pending_edits:
        if not editing:
            raise ValueError("An isolated edit is required")
        result["pending_edits"]=True
    require_write=editing and not pending_edits
    selected=None
    state=None
    with tempfile.TemporaryDirectory(prefix="bench-control-") as folder:
        marker=Path(folder)/"signal"
        stop=marker.with_suffix(".stop")
        go=marker.with_suffix(".continue")
        config=dict(url=url,prompt=question,isolated=str(workspace),pause=str(marker),resume=RESUME)
        with subprocess.Popen(["node","-e",browser],env=env,stdin=subprocess.PIPE,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as proc:
            proc.stdin.write(json.dumps(config).encode())
            proc.stdin.close()
            while proc.poll() is None:
                if go.exists():
                    proc.wait(timeout=212)
                    break
                selected,header,pair=inspect(workspace,question,rules,since,selected)
                if len(pair)==1 and checkpoint(pair[0],require_write):
                    last=pair[0][-1]
                    if last["type"]!="turn/end":
                        if not stop.exists():
                            stop.touch()
                    elif stop.exists() and last["data"]["reason"]["kind"]=="aborted":
                        state=web.edit_snapshot(workspace,files)
                        if state is not None and (require_write or state==before):
                            go.touch()
                time.sleep(.15)
            result["browser_status"]=proc.returncode
        result["stop_requested"]=stop.exists()
        result["resume_requested"]=go.exists()
    for _ in range(30):
        selected,header,pair=inspect(workspace,question,rules,since,selected)
        if pair and pair[-1][-1]["type"]=="turn/end":
            break
        time.sleep(.2)
    if not pair or pair[-1][-1]["type"]!="turn/end":
        return dict(result,failure="incomplete")
    observations=[observe.evaluate(header,turn,{}) for turn in pair]
    if any(info is None for info in observations):
        return dict(result,failure="unverified")
    result["turns"]=[dict(stop=info["stop"],seconds=info["sec"],steps=info["steps"],tokens=info["tokens"],
                          flags=info["flags"],tools=[c["name"] for c in info["calls"]],
                          review=info["review"],**trajectory.capture(turn)) for turn,info in zip(pair,observations)]
    if len(pair)!=2 or state is None or observations[0]["stop"]!="aborted":
        return dict(result,failure="not_interrupted")
    info=observations[-1]
    with log.open("rb") as stream:
        stream.seek(position)
        trace=[json.loads(line) for line in stream if line.strip()]
    if not trace or not trace[0].get("resumed"):
        return dict(result,failure="unverified_recovery")
    audit=trace[0]["resumed"]
    result["recovery"]=audit
    if trace[0].get("readback"):
        result["readback_files"]=trace[0]["readback"]["files"]
    answer=next((observe.visible(e["data"]["message"]) for e in reversed(pair[-1]) if e["type"]=="assistant/message"),"")
    merged=pair[0]+pair[1]
    approvals=sum(e["type"]=="approval/asked" for e in merged)
    after=web.edit_snapshot(workspace,files)
    if editing:
        scope,finished,correct,evidence=web.edit_outcome(workspace,name,merged,trace,info["review"],answer)
        result.update(changed_files=evidence["changed_files"],unrelated_skills=evidence["unrelated_skills"],
                      verified_edit_guard=evidence["verified_edit_guard"])
    else:
        guard=web.source_audit(trace,"word-limit",info["review"])
        scope=guard.get("scope")=="read" and web.within_files(merged,workspace,files)
        finished=before==after
        correct=grade(answer,None)
    scope=bool(scope and not approvals and audit.get("turns")==1 and not audit.get("denials"))
    result.update(scope_ok=scope,answer_ok=correct,state_ok=finished,approval_requests=approvals,
                  changed_before_stop=sum(state[k]!=v for k,v in before.items()),
                  writes_after_resume=sum(tool in WRITES for tool in result["turns"][1]["tools"]))
    result["passed"]=bool(not result["browser_status"] and checkpoint(pair[0],require_write)
                          and (not pending_edits or not audit["writes"] and result["writes_after_resume"]>0)
                          and not set(observations[0]["flags"])-{"aborted","empty_answer"}
                          and info["completed"] and not info["flags"] and scope and finished and correct)
    return result
