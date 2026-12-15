"""Content-free dsh step records and offline replay. Never invoke a model or a tool."""
import argparse
import json
from pathlib import Path

TOOLS = frozenset(("read glob grep list write edit apply_patch skill web_fetch web_search "
                   "run_python sample_add sample_list sample_triage pyi_extract yara_test other").split())
STOPS = ("completed","error","blocked","max-tokens","aborted","other","partial")


def capture(events):
    """One turn only. Keep fully metered, completed steps, including before cancellation."""
    try:
        return _capture(events)
    except (AttributeError,TypeError,ValueError,RecursionError,OverflowError):
        # Invalid telemetry must not change the grade or prevent a failure being logged.
        return {}


def _capture(events):
    started=turn=step=usage=None
    stop=None
    empty_step=False
    pending={}
    seen=set()
    step_ids=set()
    steps=[]
    previous=None
    for event in events:
        kind=event.get("type")
        if kind not in ("turn/start","turn/end","step/start","step/end","assistant/message","tool/call","tool/result"):
            continue
        data=event.get("data") or {}
        stamp=event.get("time")
        if not isinstance(data,dict) or type(stamp)!=int or stop is not None:
            return {}
        if kind=="turn/start":
            turn=data.get("turn")
            if started is not None or type(turn)!=int:
                return {}
            started=last=stamp
            continue
        if started is None or type(data.get("turn"))!=int or data.get("turn")!=turn or stamp<last:
            return {}
        last=stamp
        if kind=="turn/end":
            reason=(data.get("reason") or {}).get("kind")
            if empty_step:
                if reason!="aborted":
                    return {}
                # A stopped stream can close without emitting any token counter.
                # Keep the completed prefix without inventing zero-cost work.
                stop="partial"
                continue
            if step is not None and reason=="completed":
                return {}
            stop=reason if reason in STOPS[:-1] else "other"
            continue
        if kind=="step/start":
            if empty_step or step is not None or type(data.get("step"))!=int or data["step"] in step_ids:
                return {}
            step=data["step"]
            step_ids.add(step)
            calls=[]
            usage=None
            continue
        if step is None or type(data.get("step"))!=int or data.get("step")!=step:
            return {}
        if kind=="assistant/message":
            counted=data.get("usage") or {}
            if usage is not None or not isinstance(counted,dict):
                return {}
            usage=counted.get("totalTokens")
            if type(usage)!=int or usage<0:
                return {}
        elif kind=="tool/call":
            key=data.get("callId")
            name=data.get("name")
            if usage is None or not isinstance(key,str) or not key or key in seen or not isinstance(name,str):
                return {}
            seen.add(key)
            tool=name.removeprefix("mcp__agent_tools__")
            args=data.get("arguments")
            if isinstance(args,str):
                try:
                    args=json.loads(args)
                except (ValueError,RecursionError):
                    args=None
            # Only compare in memory. Never persist a fingerprint of the payload.
            signature=json.dumps(args,sort_keys=True) if isinstance(args,dict) else None
            pending[key]=len(calls)
            calls.append([tool if tool in TOOLS else "other",None,name,signature])
        elif kind=="tool/result":
            message=data.get("message")
            if not isinstance(message,dict):
                return {}
            key=message.get("toolCallId")
            if not isinstance(key,str) or key not in pending:
                return {}
            failed=message.get("isError")
            calls[pending.pop(key)][1]="error" if failed is True else "ok" if failed is False else "unknown"
        elif kind=="step/end":
            if usage is None and not calls and not pending:
                empty_step=True
                step=None
                continue
            if pending or usage is None:
                return {}
            # A parallel batch is not a chain of retries. A turn or tool change resets identity.
            current=calls[0][2:] if len(calls)==1 and calls[0][0]!="other" else None
            same=None
            if current and previous and previous[0]==current[0] and None not in (current[1],previous[1]):
                same=current[1]==previous[1]
            previous=current
            steps.append(dict(ms=stamp-started,tokens=usage,calls=[c[:2] for c in calls],same_input=same))
            step=None
    if not steps or (empty_step and stop!="partial"):
        return {}
    return {"trajectory":dict(version=1,stop=stop or "partial",steps=steps)}


def replay(record, *, token_limit=None, time_limit_ms=None):
    """Replay measured checkpoints. A crossed boundary does not estimate savings."""
    if (not isinstance(record,dict) or set(record)!={"version","stop","steps"}
            or type(record["version"])!=int or record["version"]!=1 or record["stop"] not in STOPS
            or not isinstance(record["steps"],list) or not record["steps"]):
        raise ValueError("Invalid trajectory")
    if any(x is not None and (type(x)!=int or x<=0) for x in (token_limit,time_limit_ms)):
        raise ValueError("Limits must be positive integers")
    tokens=elapsed=errors=streak=longest=changed=unknown=call_count=0
    first_token=first_time=previous=None
    for i,s in enumerate(record["steps"],1):
        if (not isinstance(s,dict) or set(s)!={"ms","tokens","calls","same_input"}
                or type(s["ms"])!=int or s["ms"]<elapsed or type(s["tokens"])!=int or s["tokens"]<0
                or not isinstance(s["calls"],list) or (s["same_input"] is not None and type(s["same_input"])!=bool)):
            raise ValueError("Invalid checkpoint")
        calls=s["calls"]
        for c in calls:
            if (not isinstance(c,list) or len(c)!=2 or not isinstance(c[0],str)
                    or c[0] not in TOOLS or c[1] not in ("ok","error","unknown")):
                raise ValueError("Invalid call")
            errors+=c[1]=="error"
            unknown+=c[1]=="unknown"
        tool=calls[0][0] if len(calls)==1 and calls[0][0]!="other" else None
        if s["same_input"] is not None and (not tool or tool!=previous):
            raise ValueError("Unrelated inputs")
        if tool and calls[0][1]=="error":
            streak=streak+1 if tool==previous else 1
            if streak>1 and s["same_input"] is False:
                changed+=1
            longest=max(longest,streak)
        else:
            streak=0
        previous=tool
        elapsed=s["ms"]
        tokens+=s["tokens"]
        call_count+=len(calls)
        if token_limit and tokens>=token_limit and first_token is None:
            first_token=i
        if time_limit_ms and elapsed>=time_limit_ms and first_time is None:
            first_time=i
    return dict(stop=record["stop"],steps=i,tokens=tokens,elapsed_ms=elapsed,calls=call_count,
                errors=errors,unknown=unknown,longest_failure_streak=longest,changed_failure_pairs=changed,
                token_limit_step=first_token,time_limit_step=first_time)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rows",type=Path,nargs="+")
    parser.add_argument("--token-limit",type=int)
    parser.add_argument("--time-limit-ms",type=int)
    args=parser.parse_args()
    for path in args.rows:
        with path.open(encoding="utf8") as stream:
            for number,line in enumerate(stream,1):
                try:
                    row=json.loads(line)
                    summary=replay(row["trajectory"],token_limit=args.token_limit,time_limit_ms=args.time_limit_ms)
                except (TypeError,KeyError,ValueError,RecursionError):
                    parser.error(f"Missing or invalid trajectory at row {number}")
                print(json.dumps(summary))


if __name__=="__main__":
    main()
