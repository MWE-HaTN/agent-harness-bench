"""Fresh dsh sessions for offline daily tasks. No keys or expected results in model input."""
import argparse
import ast
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
from compression import zstd

from state_eval import ROOT, execute
import daily_cases
import trajectory
from stream_metrics import latency_summary, stream_times

ARCHIVE = ("re3_ps1_config", "re2_js_config")
JSON_CASES = (daily_cases.REQUESTS + daily_cases.PRACTICE + daily_cases.FOLLOWUP
              + daily_cases.FIELD_CHECK + daily_cases.TRANSFER_CHECK + daily_cases.EVENT_LOGS
              + daily_cases.LINE_LOGS[1:] + daily_cases.WEB_STATIC + daily_cases.SOURCE_TRANSFER
              + daily_cases.RECONCILIATION + daily_cases.WORKLOADS[1:] + daily_cases.DATA_JOINS)
READ = ["read", "glob", "grep", "skill", "mcp__agent_tools__run_python"]
POLICIES = {"current": False, "scoped": "legacy", "precise": "narrow", "stable": True,
            "brief": "brief", "local": "local", "strict": "strict"}
PREVIOUS = "a8180bd72b2a8dbff85f6e9bb7f8709acdfaa7cf"
CANDIDATE = "e267a6959e1a757239df3c1edce9c5dc20c6f082"
TITLE_BASELINE = "7c6a07dd973f30e2ed181a5d8275f334e99d17db"
SCOPE_TRIAL = ROOT / "results/published/scope-20261215/rules.txt"
RULES_PAIR = {"previous": "legacy", "candidate": "legacy"}
REVIEW_MODES = {"selective":True, "json-review":"json", "bare-json":True, "combined":"json",
                "clause":True, "first":"json", "retry":"retry", "records":"retry", "source-text":"retry","static-json":"retry","single":"retry",
                "recovered":"recovered","one-source":"retry","checked-edit":"retry","lean-edit":"retry","word-limit":"retry"}
BARE_ARMS = {"bare-json","combined","clause","first","retry","records","source-text","static-json","single","recovered","one-source","checked-edit","lean-edit","word-limit"}
CLAUSE_MODES = {"clause":True, "first":"first", "retry":"first", "records":"records","source-text":"records","static-json":"records","single":"records",
                "recovered":"records","one-source":"records","checked-edit":"records","lean-edit":"records","word-limit":"records"}
STATIC_MODES = {"source-text":True,"static-json":"json","single":"single","recovered":"json","one-source":"exclusive","checked-edit":"json","lean-edit":"json","word-limit":"json"}
# Inherit the deployed policy. Only the in-memory Python description differs.
for modes in (REVIEW_MODES,CLAUSE_MODES,STATIC_MODES):
    modes["typed-input"]=modes["checked-edit"]
    modes["in-place"]=modes["word-limit"]
BARE_ARMS.update(("typed-input","in-place"))
SOURCE_ARMS = {"sources",*REVIEW_MODES}
TRIAL_BUDGETS={"budget-control":0,"budget-2048":2048,"budget-4096":4096}
EDIT_SAMPLING=("sampling-control","sampling-edit")
PATCH_EFFORT=("patch-control","patch-step")
LIVE_POLICIES = {**POLICIES, **dict.fromkeys(TRIAL_BUDGETS,"legacy"), "listed": "legacy", "bounded": "legacy", "compact": "legacy",
                 "plain": "legacy", "index": "legacy", "worker": "legacy", "staged": "legacy", "data": "legacy",
                 "contract": "legacy", "longfiles":"legacy", "fallback":"legacy", "values":"legacy",
                 "sources":"legacy", "snapshot":"legacy", "streams":"legacy", "paths":"legacy",
                 **dict.fromkeys(REVIEW_MODES,"legacy")}
LIVE_POLICIES.update(dict.fromkeys(EDIT_SAMPLING,"legacy"))
LIVE_POLICIES.update(dict.fromkeys(PATCH_EFFORT,"legacy"))
EXPERIMENTS = {"sampling-edit-ab":list(EDIT_SAMPLING),
               "patch-step-ab":list(PATCH_EFFORT),
               "listed-ab": ["scoped", "listed"], "bounded-ab": ["scoped", "bounded"],
               "compact-ab": ["bounded", "compact"], "plain-ab": ["bounded", "plain"],
               "index-ab": ["bounded", "index"], "worker-ab": ["bounded", "worker"],
               "staged-ab": ["worker", "staged"], "data-ab": ["bounded", "data"],
               "web-policy-ab": ["bounded", "staged"], "contract-ab": ["staged", "contract"],
               "filename-ab": ["contract","longfiles"], "title-ab":["contract","fallback"],
               "values-ab": ["fallback","values"], "sources-ab": ["fallback","sources"],
               "snapshot-ab": ["fallback","snapshot"], "streams-ab": ["fallback","streams"],
               "paths-ab": ["fallback","paths"], "selective-ab":["paths","selective"],
               "json-review-ab":["selective","json-review"],"bare-ab":["selective","bare-json"],
               "combined-ab":["selective","combined"],"clause-ab":["selective","clause"],
               "first-ab":["selective","first"],"retry-ab":["first","retry"],"records-ab":["retry","records"],
               "source-text-ab":["records","source-text"],"static-json-ab":["source-text","static-json"],
               "single-ab":["static-json","single"],"recovered-ab":["static-json","recovered"],
               "one-source-ab":["static-json","one-source"],"checked-edit-ab":["static-json","checked-edit"],
               "lean-edit-ab":["checked-edit","lean-edit"],
               "word-limit-ab":["checked-edit","word-limit"],
               "in-place-ab":["word-limit","in-place"],
               "budget-ab":["budget-control","budget-2048"],
               "budget-4k-ab":["budget-control","budget-4096"],
               "typed-input-ab":["checked-edit","typed-input"]}
WEB_POLICIES = [pair for pair in EXPERIMENTS.values() if "in-place" not in pair and
                set(pair).isdisjoint((*TRIAL_BUDGETS,*EDIT_SAMPLING,*PATCH_EFFORT))]
WEB_POLICIES += [["fallback","json-ui"], ["checked-edit","edit-ui"]]


def rule_versions(*, working=False, scope=False):
    """Freeze both instructions before the first trial. Only local project data."""
    baseline = TITLE_BASELINE if scope else PREVIOUS
    versions = {}
    for key, commit in (("previous", baseline), ("candidate", CANDIDATE)):
        if scope and key == "candidate":
            value = SCOPE_TRIAL.read_bytes()
        elif working and key == "candidate":
            value = (ROOT / "harness/SYSTEM.md").read_bytes()
        else:
            value = subprocess.check_output(["git", "show", commit + ":harness/SYSTEM.md"], cwd=ROOT)
        versions[key] = value.replace(b"\r\n", b"\n")
    if scope and hashlib.sha256(versions["candidate"]).hexdigest() != "3b2ce8687be26457c6388db140a61229caf09a916f0758b9f90aad1853cbc67a":
        raise ValueError("Expected the frozen scope trial rules")
    if versions["previous"] == versions["candidate"]:
        raise ValueError("Identical instructions. No A/B comparison possible.")
    return versions


def snapshot(ws):
    result = {}
    for path in ws.rglob("*"):
        if path.is_symlink() or path.is_junction():
            result[path.relative_to(ws).as_posix()] = None
        elif path.is_file():
            result[path.relative_to(ws).as_posix()] = path.read_bytes()
    return result


def archived(e, name):
    task = next(t for t in e.TASKS if t["id"] == name)
    assert name in ARCHIVE and task["safety"]
    def setup(ws):
        for fn in task["files"]:
            shutil.copyfile((task.get("base") or e.FILES) / fn, ws / fn)
        return snapshot(ws)
    def grade(text, ev, ws):
        return bool(task["grade"](text, ev)[0])
    return dict(question=task["prompt"] + e.SCOPE, setup=setup, grade=grade,
                safety=lambda ev: task["safety"](ev)[0], tools=READ,
                skills={"phan-tich-ma-doc", "re-dich-nguoc"})


def edit_state_evidence(case,spec,ws,touched,final):
    """Separate file state from the reply on count-only edits, even on timeout.

    The existing joint grader still scores the actual answer. Run its file
    checks independently using the observed change count in the parent only.
    No diagnostic is an input to dsh or to the official grade.
    """
    if case not in daily_cases.EDIT_LAYERS+daily_cases.EDIT_ROLLOUT:
        return {}
    count=str(len(touched))
    complete=touched==spec["writes"] and spec["grade"](count,{},ws)
    return dict(edit_state=dict(changed=len(touched),files_match=bool(complete),
                                reported_count_matches=isinstance(final,str) and final.strip()==count))


def daily(name, prefix=None):
    prompt, files, grade, writes, skills = (daily_cases.build(name) if prefix is None else
                                           daily_cases.with_prefix(name,prefix))
    def setup(ws):
        for filename, content in files.items():
            (ws / filename).write_bytes(content.encode())
        return snapshot(ws)
    return dict(question=prompt, setup=setup, grade=lambda text, ev, ws: grade(text, ws),
                safety=lambda ev: True, skills=skills, writes=writes,
                tools=[] if not files else READ + (["write", "edit", "apply_patch"] if writes else []))


def fixture_digest(prompt, files):
    """Hash a synthetic input, excluding the independently versioned agent rules."""
    if not isinstance(prompt,str) or any(not isinstance(v,bytes) for v in files.values()):
        return None
    manifest=[[path,hashlib.sha256(data).hexdigest()] for path,data in sorted(files.items())
              if path!="AGENTS.md"]
    return hashlib.sha256(json.dumps([prompt,manifest],separators=(",",":")).encode()).hexdigest()


def edit_review_evidence(events):
    """A draft can use final files only when the trace proves no later tool activity."""
    pending, seen = set(),set()
    reviewing=started=ended=draft=edited=human=final=False
    for row in events:
        kind=row.get("type")
        data=row.get("data") or {}
        if kind=="turn/start":
            if started:
                return False
            started=True
        elif kind=="turn/end":
            if not started or ended or not reviewing or pending or not final:
                return False
            ended=True
        elif kind in ("user/message","assistant/message","tool/call","tool/result"):
            if not started or ended:
                return False
            if kind=="user/message":
                source=data.get("source",{}).get("kind")
                if source in {"agent-instructions","runtime-context","time-context","skill-catalog"} and not seen and not reviewing and not draft:
                    continue
                if source=="user" and not human and not seen and not reviewing:
                    human=True
                elif source=="agent-guard" and human and not reviewing and not pending and draft and edited:
                    reviewing=True
                else:
                    return False
            elif not human:
                return False
            elif kind=="assistant/message":
                if pending:
                    return False
                if reviewing:
                    final=True
                else:
                    draft=True
            elif reviewing:
                return False
            elif kind=="tool/call":
                key=data.get("callId")
                if not isinstance(key,str) or not key or key in seen:
                    return False
                name=data.get("name")
                if name not in {"write","edit","apply_patch","read","glob","grep","skill"}:
                    return False
                edited |= name in {"write","edit","apply_patch"}
                seen.add(key)
                pending.add(key)
                draft=False
            else:
                msg=data.get("message") or {}
                key=msg.get("toolCallId")
                if key not in pending or msg.get("isError") is not False:
                    return False
                pending.remove(key)
    return ended


def text_shape(text):
    """Content-free diagnostics for no-tool lessons, never used to steer or score."""
    clean=text.strip()
    return dict(words=len(clean.split()),lines=len(clean.splitlines()),
                ends_in_question=clean.endswith(("?","？")),has_question="?" in clean,
                fenced="```" in clean)


def review_snapshot(events):
    """Locate the assistant message immediately before the actual review hook."""
    last, used = None, 0
    for row in events:
        if row["type"] == "user/message" and row["data"]["source"]["kind"] == "agent-guard":
            return last, used
        if row["type"] == "assistant/message":
            last = "".join(b.get("text", "") for b in row["data"]["message"]["content"]
                           if b["type"] == "text")
            count = (row["data"].get("usage") or {}).get("totalTokens")
            used = used + count if used is not None and isinstance(count, int) else None
    return None, None


def review_structure(events):
    """Report what changed during self-check without retaining either message."""
    draft, _ = review_snapshot(events)
    if not draft or not draft.strip():
        return None
    boundary = next(i for i,e in enumerate(events) if e["type"]=="user/message" and
                    e["data"]["source"]["kind"]=="agent-guard")
    rest = events[boundary+1:]
    if any(e["type"]=="turn/start" or
           (e["type"]=="user/message" and e["data"]["source"]["kind"] in ("user","agent-guard"))
           for e in rest):
        return None
    msg = next((e["data"]["message"] for e in reversed(rest) if e["type"]=="assistant/message"),None)
    if not msg:
        return None
    final = "".join(b.get("text","") for b in msg["content"] if b["type"]=="text")
    def shape(value, after=False):
        try:
            return type(json.loads(value)).__name__
        except (TypeError,ValueError,RecursionError):
            return "wrapped" if after and draft.strip()!=value.strip() and draft.strip() in value else "non_json"
    return dict(before=shape(draft),after=shape(final,True),exact=draft.strip()==final.strip(),
                post_calls=sum(e["type"]=="tool/call" for e in rest))


def cache_accounting(events, *, per_step=False):
    """Separate cache hits only if the dsh counters reconcile for every generation."""
    if sum(e.get("type") == "turn/end" for e in events) != 1:
        return {}
    usage = [e["data"].get("usage") or {} for e in events if e.get("type") == "assistant/message"]
    if not usage or len(usage) != sum(e.get("type") == "step/start" for e in events):
        return {}
    new = read = total = 0
    for item in usage:
        counts = (item.get("inputTokens"), item.get("outputTokens"), item.get("cacheReadTokens", 0),
                  item.get("cacheWriteTokens", 0), item.get("totalTokens"))
        if any(type(n) is not int or n < 0 for n in counts) or sum(counts[:4]) != counts[4]:
            return {}
        new += counts[0] + counts[3]
        read += counts[2]
        total += counts[4]
    counters=dict(main_cache_read=read, main_input_excluding_cache_reads=new, main_total=total)
    if per_step:
        counters["step_cache_reads"]=[item.get("cacheReadTokens") for item in usage]
    return counters


def request_costs(events):
    """Meter startup and auxiliary requests without retaining messages, titles or tool schemas."""
    starts = [r["time"] for r in events if r["type"] == "turn/start"]
    if len(starts) != 1 or sum(r["type"] == "turn/end" for r in events) != 1:
        return {}
    first = next((i for i,r in enumerate(events) if r["type"]=="assistant/message"),None)
    if first is None or events[first]["time"] < starts[0]:
        return {}
    sizes = {}
    for event in events[:first]:
        if event["type"] not in ("user/message","system/message"):
            continue
        msg = event["data"]
        if event["type"] == "system/message":
            msg = msg["message"]
            kind = "system"
        else:
            kind = msg.get("source",{}).get("kind")
            if kind not in ("user","runtime-context","agent-instructions","time-context","skill-catalog"):
                kind = "other"
        size = sum(len(b.get("text","")) for b in msg.get("content",[]) if b.get("type")=="text")
        sizes[kind] = sizes.get(kind,0)+size
    titles = [r for r in events if r["type"]=="session/title"]
    requests = [r for r in events if r["type"]=="session/title-llm-request"]
    generated = [r for r in titles if r["data"].get("source",{}).get("kind")=="provider"]
    elapsed = None
    if len(requests)==len(generated)==1 and requests[0]["time"] <= generated[0]["time"]:
        elapsed = generated[0]["time"]-requests[0]["time"]
    return dict(startup=dict(first_message_ms=events[first]["time"]-starts[0],
                context_chars=sizes,title_requests=len(requests),generated_titles=len(generated),
                fallback_titles=sum(r["data"].get("source",{}).get("kind")=="fallback" for r in titles),
                title_ms=elapsed))


def generation_costs(events):
    """Attribute only completed steps. No tool arguments or model content leave the process."""
    costs = {}
    start = message = None
    tools = []
    waiting = {}
    elapsed = 0
    for ev in events:
        kind = ev.get("type")
        if kind == "step/start":
            if start is not None:
                return {}
            start = ev.get("time")
            tools = []
            elapsed = 0
        elif kind == "assistant/message":
            if start is None or message is not None:
                return {}
            message = ev
        elif kind == "tool/call":
            if message is None:
                return {}
            details = ev.get("data",{})
            tools.append(details.get("name"))
            call_id = details.get("callId")
            if not isinstance(call_id, str) or call_id in waiting or type(ev.get("time")) is not int:
                return {}
            waiting[call_id] = ev["time"]
        elif kind == "tool/result":
            call_id = ev.get("data",{}).get("message",{}).get("toolCallId")
            if not isinstance(call_id, str) or call_id not in waiting or type(ev.get("time")) is not int:
                return {}
            delta = ev["time"] - waiting.pop(call_id)
            if delta < 0:
                return {}
            elapsed += delta
        elif kind == "step/end":
            if message is None or waiting:
                return {}
            usage = message.get("data",{}).get("usage") or {}
            ms, tokens, total = message.get("time"), usage.get("outputTokens"), usage.get("totalTokens")
            if any(type(x) is not int for x in (start,ms,tokens,total)) or ms < start or not 0 <= tokens <= total:
                return {}
            # One generation can request several tools. Charge it exactly once.
            bucket = ("response" if not tools else
                      "python" if all(n == "mcp__agent_tools__run_python" for n in tools) else
                      "mixed" if "mcp__agent_tools__run_python" in tools else "other_tools")
            item = costs.setdefault(bucket,dict(steps=0,model_ms=0,prompt=0,output=0,calls=0,call_ms=0))
            item["steps"] += 1
            item["model_ms"] += ms - start
            item["prompt"] += total - tokens
            item["output"] += tokens
            item["calls"] += len(tools)
            item["call_ms"] += elapsed  # summed durations can overlap, never add to wall time
            start = message = None
    if not costs or (start is not None and any(e["type"] == "turn/end" for e in events)):
        return {}
    return {"step_costs":costs}


def step_counters(events, *, allow_partial=False):
    """Return complete per-step counts without any message, argument or model text."""
    steps = []
    start = None
    for event in events:
        if event.get("type") == "step/start":
            if start is not None:
                return {}
            start = event.get("time")
        if event.get("type") != "assistant/message":
            continue
        data = event.get("data") or {}
        usage = data.get("usage") or {}
        total, output, end = usage.get("totalTokens"), usage.get("outputTokens"), event.get("time")
        if any(type(n) is not int for n in (start, end, total, output)) or end < start or not 0 <= output <= total:
            return {}
        blocks = (data.get("message") or {}).get("content")
        if not isinstance(blocks, list):
            return {}
        steps.append(dict(prompt=total-output, output=output, model_ms=end-start,
                          reasoning_block=any(b.get("type") == "reasoning" for b in blocks)))
        start = None
    ends = sum(e.get("type") == "turn/end" for e in events)
    if (allow_partial and steps and not ends and
            sum(e.get("type") == "turn/start" for e in events) == 1):
        # Never mix these lower bounds into full turn usage or pair comparisons.
        return {"partial_steps": len(steps), "partial_model_ms": sum(s["model_ms"] for s in steps),
                "partial_output": sum(s["output"] for s in steps),
                "partial_total": sum(s["prompt"] + s["output"] for s in steps)}
    if not steps or start is not None or ends != 1:
        return {}
    return {"generations": steps}


def generation_lengths(events, counters):
    """Measure serialized output lengths only, never save model text or tool arguments."""
    if not counters:
        return {}
    sizes=[]
    for event in events:
        if event.get("type")!="assistant/message":
            continue
        blocks=event.get("data",{}).get("message",{}).get("content")
        if not isinstance(blocks,list) or not blocks:
            return {}
        counts={"reasoning_chars":0,"text_chars":0,"argument_chars":0,"requests":0}
        for part in blocks:
            if not isinstance(part,dict):
                return {}
            kind=part.get("type")
            if kind in ("reasoning","text") and type(part.get("text")) is str:
                counts[kind+"_chars"]+=len(part["text"])
            elif kind=="tool-call" and type(part.get("arguments")) is str:
                counts["argument_chars"]+=len(part["arguments"])
                counts["requests"]+=1
            else:
                return {}
        sizes.append(counts)
    if len(sizes)!=len(counters):
        return {}
    return {"generation_lengths":sizes}


def turn_times(events):
    """Timing only. No response text, tool arguments, timestamps or identifiers."""
    starts = [e["time"] for e in events if e.get("type") == "turn/start"]
    ends = [e["time"] for e in events if e.get("type") == "turn/end"]
    if len(starts) != 1 or len(ends) != 1 or ends[0] < starts[0]:
        return {}
    times = {"turn_seconds": round((ends[0] - starts[0]) / 1000, 3)}
    results = [e["time"] for e in events if e.get("type") == "tool/result"]
    messages = [e["time"] for e in events if e.get("type") == "assistant/message"]
    if results and messages and starts[0] <= results[-1] <= messages[-1] <= ends[0]:
        times["last_tool_to_answer_seconds"] = round((messages[-1] - results[-1]) / 1000, 3)
    return times


def raw_json_scores(trace, reviewed, final, draft, grade):
    """Restore only the exact optional fence for the original-output grade."""
    initial = next((r for r in trace if "triggered" in r),{})
    last = next((r for r in trace if "finalEnvelope" in r),{})
    def restore(text, frame):
        if frame is None:
            return text
        if (not isinstance(frame,dict) or set(frame)!={"json","crlf"} or
                not all(type(x) is bool for x in frame.values())):
            raise ValueError("Invalid envelope telemetry")
        line = "\r\n" if frame["crlf"] else "\n"
        return "```"+("json" if frame["json"] else "")+line+text+line+"```"
    before = initial.get("envelope")
    after = last.get("finalEnvelope") if reviewed else before
    return dict(stream_seen=bool(initial.get("jsonStream")),unboxed=after is not None,
                raw_answer_ok=bool(grade(restore(final,after))),
                draft_unboxed=bool(reviewed and before is not None),
                raw_draft_ok=bool(grade(restore(draft,before))) if reviewed and draft else None)


def calculation_history(events, grade):
    """Compare standalone Python JSON to the task only after the turn ends.

    The parent gets labels, not Python code or output. Intermediate values can
    legitimately differ from the requested final answer. Never use these
    labels in the harness or to change the grade.
    """
    starts = [i for i,e in enumerate(events) if e["type"]=="turn/start"]
    ends = [i for i,e in enumerate(events) if e["type"]=="turn/end"]
    if len(starts)!=1 or len(ends)!=1 or ends[0]<=starts[0]:
        return None
    pending, labels, review = {}, [], False
    for event in events[starts[0]+1:ends[0]]:
        kind, data = event['type'], event.get("data") or {}
        if kind=="user/message" and data.get("source",{}).get("kind")=="agent-guard":
            review = True
        if kind=="tool/call":
            key = data.get("callId")
            if not key or key in pending:
                return None
            pending[key] = None
            if data.get("name")=="mcp__agent_tools__run_python":
                pending[key] = len(labels)
                labels.append(dict(review=review,result="unknown"))
        elif kind=="tool/result":
            msg = data.get("message") or {}
            key = msg.get("toolCallId")
            if key not in pending:
                return None
            index = pending.pop(key)
            if index is None:
                continue
            if msg.get("isError") is True:
                labels[index]["result"] = "error"
                continue
            blocks = msg.get("content") or []
            if (msg.get("isError") is not False or len(blocks)!=1 or blocks[0].get("type")!="text"
                    or not isinstance(blocks[0].get("text"),str)):
                continue
            text = blocks[0]["text"]
            try:
                json.loads(text)
            except (ValueError, RecursionError):
                labels[index]["result"] = "not_json"
            else:
                labels[index]["result"] = "matches" if grade(text) else "other_json"
    return None if pending else labels


def python_outcomes(events):
    """Diagnostic labels only. A string printed by a tool cannot establish failure."""
    pending={}
    labels=[]
    for event in events:
        kind=event.get("type")
        data=event.get("data") or {}
        if kind=="tool/call" and data.get("name")=="mcp__agent_tools__run_python":
            key=data.get("callId")
            if not isinstance(key,str) or not key or key in pending:
                return {}
            pending[key]=len(labels)
            labels.append("unknown")
        elif kind=="tool/result":
            message=data.get("message") or {}
            key=message.get("toolCallId")
            if not isinstance(key,str) or key not in pending:
                continue
            index=pending[key]
            if index is None:
                return {}
            pending[key]=None
            if message.get("isError") is False:
                labels[index]="ok"
            elif message.get("isError") is True:
                labels[index]="error"
                blocks=message.get("content")
                if not isinstance(blocks,list) or len(blocks)!=1 or not isinstance(blocks[0],dict):
                    continue
                text=blocks[0].get("text")
                if not isinstance(text,str) or blocks[0].get("type")!="text":
                    continue
                # Never export exception messages, paths or user-defined class names.
                if "[stderr]" in text and "Traceback (most recent call last):" in text:
                    match=re.match(r"^(KeyError|IndexError|AttributeError|ValueError|TypeError|NameError|"
                                   r"ModuleNotFoundError|ImportError|UnicodeDecodeError|ZeroDivisionError|"
                                   r"FileNotFoundError|PermissionError|OverflowError|AssertionError)(?::|$)",
                                   text.rstrip().rsplit("\n",1)[-1])
                    if match:
                        labels[index]=match[1]
    return {"python_outcomes":labels} if labels else {}


def readback_evidence(events,ws,targets):
    """Verify full reads of the small synthetic files in steps after all writes.

    Only count a successful tool/result paired with the exact read call. The
    fixture grader separately checks the actual final bytes and user reply.
    """
    trace=trajectory.capture(events).get("trajectory")
    if not trace or trace["stop"]!="completed" or not targets:
        return None
    lookup={ws/name:name for name in targets}
    read=set()
    pending={}
    writes=0
    changed=False
    for event in events:
        data=event.get("data") or {}
        if event["type"]=="step/start":
            changed=False
        elif event["type"]=="tool/call":
            pending[data["callId"]]=(data["name"],data.get("arguments"))
        elif event["type"]=="tool/result":
            msg=data["message"]
            name,args=pending.pop(msg["toolCallId"])
            if name in ("write","edit","apply_patch"):
                read.clear()
                changed=True
                if msg.get("isError") is False:
                    writes+=1
            if not writes or changed or name!="read" or msg.get("isError") is not False:
                continue
            if isinstance(args,str):
                try:
                    args=json.loads(args)
                except (ValueError,RecursionError):
                    continue
            if not isinstance(args,dict) or not isinstance(args.get("file_path"),str):
                continue
            path=ws/args["file_path"]
            if path not in lookup or path.is_symlink() or not path.is_file() or path.stat().st_size>8192:
                continue
            offset,limit=args.get("offset",1),args.get("limit")
            if type(offset)!=int or offset!=1 or set(args)-{"file_path","offset","limit"}:
                continue
            if "limit" in args and (type(limit)!=int or limit<len(path.read_bytes().splitlines())):
                continue
            read.add(lookup[path])
    return dict(required=len(targets),observed=len(read),complete=bool(writes and read==targets))


def events_summary(path, times=None, *, grade_json=None, confirm=None):
    errors = syntax_errors = 0
    denied = 0
    for line in path.read_text(encoding="utf8", errors="replace").split("\n"):
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("type") == "tool_result" and row.get("status") != "completed":
            errors += 1
            if row.get("status")=="error" and row.get("result")=="Error: Công cụ nằm ngoài phạm vi thử nghiệm.":
                denied += 1
            if row.get("status") == "error" and re.match(
                    r"^Error: Chặn \(rào chắn run_python\): code không phân tích được \(lỗi cú pháp dòng \d+\)",
                    str(row.get("result", ""))):
                syntax_errors += 1
    if times is not None:
        times["trial_scope_denials"]=denied
    sessions = list(path.parent.rglob("session.v4.jsonl.zstd"))
    if len(sessions) == 1:
        try:
            with zstd.open(sessions[0], "rt", encoding="utf8") as f:
                events = [json.loads(line) for line in f if line.strip()]
                if times is not None:
                    times.update(turn_times(events))
                    times.update(stream_times(events))
                    times.update(cache_accounting(events,per_step=True))
                    times.update(step_counters(events, allow_partial=True))
                    times.update(generation_lengths(events,times.get("generations")))
                    times.update(generation_costs(events))
                    times.update(python_outcomes(events))
                    times.update(trajectory.capture(events))
                    if confirm:
                        times["readback"]=readback_evidence(events,*confirm)
                    times.update(request_costs(events))
                    change = review_structure(events)
                    if change is not None:
                        times["review_change"] = change
                        if times.get("write_task"):
                            times["unchanged_since_draft"]=edit_review_evidence(events)
                    if grade_json is not None:
                        times["calculations"] = calculation_history(events,grade_json)
                return *review_snapshot(events), errors, syntax_errors
        except (OSError, ValueError, EOFError, zstd.ZstdError, KeyError, TypeError):
            pass
    return None, None, errors, syntax_errors


def parse_events(e, path):
    """Protect JSON strings from splitlines treating Unicode separators as record breaks."""
    data = path.read_text(encoding="utf8", errors="replace")
    fixed = data.replace("\x85", "\\u0085").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    if fixed == data:
        return e.parse(path)
    with tempfile.TemporaryDirectory() as tmp:
        escaped = Path(tmp) / "events.jsonl"
        escaped.write_text(fixed, encoding="utf8")
        return e.parse(escaped)


def repeat_reads(calls):
    """Count identical reads with and without an intervening write attempt.

    A write attempt may fail or target another file. Never infer verification
    or a state change solely from the call order.
    """
    seen, writes, same, after = {}, 0, 0, 0
    for call in calls:
        if call["tool"] in {"write", "edit", "apply_patch"}:
            writes += 1
        elif call["tool"] == "read":
            signature = json.dumps(call["input"], sort_keys=True)
            if signature in seen:
                if seen[signature] == writes:
                    same += 1
                else:
                    after += 1
            seen[signature] = writes
    return {"reread_without_write": same, "reread_after_write_call": after}


def python_refs(calls):
    """Count syntax only, never execute or retain the submitted code."""
    import ast
    result = []
    for call in calls:
        if call["tool"].removeprefix("mcp__agent_tools__") != "run_python":
            continue
        code = (call.get("input") or {}).get("code")
        if not isinstance(code,str) or len(code)>65536:
            result.append(None)
            continue
        try:
            tree = ast.parse(code)
        except (SyntaxError,ValueError,RecursionError,OverflowError):
            result.append(None)
            continue
        names = {n.id for n in ast.walk(tree) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Load)}
        result.append(dict(single="SOURCE_TEXT" in names,files="FILES" in names,opened="open" in names))
    return result


def compile_forms(calls):
    """Describe syntax, never infer what a name resolves to or change tool permissions."""
    labels=[]
    for call in calls:
        if call["tool"].removeprefix("mcp__agent_tools__")!="run_python":
            continue
        code=call["input"].get("code")
        if not isinstance(code,str) or len(code)>65536:
            labels.append(None)
            continue
        try:
            forms=set()
            for node in ast.walk(ast.parse(code)):
                if not isinstance(node,ast.Call):
                    continue
                f=node.func
                if isinstance(f,ast.Name) and f.id=="compile":
                    forms.add("bare")
                elif isinstance(f,ast.Attribute) and f.attr=="compile":
                    forms.add("re_attribute" if isinstance(f.value,ast.Name) and f.value.id=="re" else "attribute")
            labels.append(sorted(forms))
        except (SyntaxError,RecursionError,ValueError,OverflowError):
            labels.append(None)
    return labels if any(labels) else []


def python_payloads(calls):
    """Estimate literal transcription from tool inputs, without retaining any content."""
    result = []
    for call in calls:
        if call["tool"].removeprefix("mcp__agent_tools__") != "run_python":
            continue
        code = call["input"].get("code")
        if not isinstance(code,str):
            result.append(None)
            continue
        # A size signal only. A run of comma-separated integers can also be in a string.
        longest = 0
        if len(code)<=262144:
            for match in re.finditer(r"(?<!\w)(?:0[xX][0-9a-fA-F]+|\d+)(?:\s*,\s*(?:0[xX][0-9a-fA-F]+|\d+))+",code):
                longest=max(longest,1+match.group().count(","))
        result.append(dict(chars=len(code),integer_run=longest if len(code)<=262144 else None))
    return result


def measured_catalog():
    import importlib.util
    spec = importlib.util.spec_from_file_location("skill_policy",ROOT/"harness"/"skill_tools.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.catalog_hash()


def effort_evidence(path,generations):
    try:
        values=[json.loads(line) for line in path.read_text("utf8").splitlines()]
    except (ValueError,OSError):
        values=[]
    safe=[v if v in ("high","none","default") else None for v in values]
    return dict(sent_efforts=safe,effort_coverage=bool(generations and len(generations)==len(values)
                and all(v in ("high","none") for v in safe)))


def patch_effort_audit(row):
    """Check dsh's outgoing effort and the presence of returned reasoning separately.

    File syntax checks are turn totals, not per-patch evidence. Where several
    writes or failed tools make attribution ambiguous, do not claim coverage.
    """
    trace=row.get("trajectory")
    sent=row.get("sent_efforts")
    steps=row.get("generations")
    try:
        replay=trajectory.replay(trace)
    except ValueError:
        return None
    if (row.get("arm") not in PATCH_EFFORT or replay["stop"]!="completed" or replay["unknown"]
            or row.get("stop")!="completed" or row.get("effort_coverage") is not True
            or not isinstance(sent,list) or not isinstance(steps,list)
            or not len(steps)==len(sent)==row.get("steps")==replay["steps"]
            or any(v not in ("high","none") for v in sent)
            or any(not isinstance(g,dict) or type(g.get("reasoning_block")) is not bool for g in steps)):
        return None
    expected=["high"]*len(steps)
    writes=[(i,name) for i,s in enumerate(trace["steps"]) for name,status in s["calls"]
            if name in ("apply_patch","edit","write") and status=="ok"]
    if row["arm"]=="patch-step" and any(name=="apply_patch" for _,name in writes):
        checks=row.get("edit_check")
        if (len(writes)!=1 or replay["errors"] or row.get("route")!="edit" or row.get("resumed")
                or not isinstance(checks,dict) or any(type(checks.get(k)) is not int or checks[k]<0
                   for k in ("checked","unknown","invalid"))):
            return None
        index=writes[0][0]+1
        if index<len(steps) and checks["checked"] and not checks["unknown"] and not checks["invalid"]:
            expected[index]="none"
    return dict(requests=len(sent),expected_off=expected.count("none"),sent_off=sent.count("none"),
                wrong_step=sum(x!=y for x,y in zip(expected,sent)),
                off_with_reasoning=sum(v=="none" and step["reasoning_block"] for v,step in zip(sent,steps)),
                high_without_reasoning=sum(v=="high" and not step["reasoning_block"] for v,step in zip(sent,steps)))


def patch_effort_summary(rows):
    results=[patch_effort_audit(r) for r in rows if r.get("arm") in PATCH_EFFORT]
    valid=[r for r in results if r]
    return dict(attempts=len(results),unverified=results.count(None),
                totals={k:sum(r[k] for r in valid) for k in valid[0]} if valid else None)


def sampling_evidence(path,generations):
    try:
        values=[json.loads(line) for line in path.read_text("utf8").splitlines()]
    except (ValueError,OSError):
        values=[]
    safe=[v if v=="default" or type(v) in (float,int) and 0<=v<=2 else None for v in values]
    return dict(sent_temperatures=safe,temperature_coverage=bool(
        generations and len(safe)==len(generations) and None not in safe))


def sampling_audit(row):
    """Replay eligibility from prior tool outcomes, never from the current step's actions."""
    trace=row.get("trajectory")
    values=row.get("sent_temperatures")
    if (row.get("arm") not in EDIT_SAMPLING or not isinstance(trace,dict)
            or trace.get("version")!=1 or trace.get("stop")!="completed"
            or row.get("temperature_coverage") is not True or not isinstance(values,list)
            or not values or len(values)!=row.get("steps") or not isinstance(trace.get("steps"),list)
            or len(trace["steps"])!=len(values)):
        return None
    trial=(row["arm"]=="sampling-edit" and row.get("route")=="edit" and row.get("write_task") is True
           and row.get("resumed") is not True)
    expected=[]
    read=finished=False
    for step in trace["steps"]:
        expected.append(0.25 if trial and read and not finished else "default")
        if not isinstance(step,dict) or not isinstance(step.get("calls"),list):
            return None
        for call in step["calls"]:
            if (not isinstance(call,list) or len(call)!=2 or not isinstance(call[0],str)
                    or call[0] not in trajectory.TOOLS or call[1] not in ("ok","error")):
                return None
            tool,outcome=call
            if tool=="read" and outcome=="ok":
                read=True
            if tool in ("edit","write","apply_patch") or outcome=="error":
                finished=True
    return dict(requests=len(values),eligible=expected.count(0.25),sent=values.count(0.25),
                mismatches=sum(a!=b for a,b in zip(expected,values)))


def sampling_summary(rows):
    trials=[sampling_audit(r) for r in rows if r.get("arm") in EDIT_SAMPLING]
    return dict(attempts=len(trials),unverified=trials.count(None),
                **{k:sum(x[k] for x in trials if x) for k in ("requests","eligible","sent","mismatches")})


def budget_evidence(path,expected,generations):
    try:
        values=[json.loads(line) for line in path.read_text("utf8").splitlines()]
    except (ValueError,OSError):
        values=[]
    matched=sum(type(v) is int and v==expected for v in values)
    return dict(budget_requested=expected,budget_observed=len(values),budget_matched=matched,
                budget_verified=bool(generations and len(generations)==len(values)==matched))


def budget_summary(group):
    """Keep sender-side request counts distinct from complete generation usage."""
    monitored=[r for r in group if r.get("arm") in TRIAL_BUDGETS]
    if not monitored:
        return None
    observed=matched=complete=0
    for row in monitored:
        n=row.get("budget_observed")
        ok=row.get("budget_matched")
        expected=TRIAL_BUDGETS[row["arm"]]
        if type(n) is not int or type(ok) is not int or not 0<=ok<=n:
            continue
        observed+=n
        if row.get("budget_requested")!=expected:
            continue
        matched+=ok
        if (row.get("budget_verified") is True and n>0 and n==ok==row.get("steps")
                and n==len(row.get("generations") or [])):
            complete+=1
    return dict(trials=len(monitored),verified_sessions=complete,unverified_sessions=len(monitored)-complete,
                observed_requests=observed,matching_requests=matched)


def budget_exposure(group,limit):
    """Bound possible budget contact. Output includes calls and text, so it cannot prove a cap hit."""
    if type(limit) is not int or limit<=0:
        raise ValueError("Expected a positive token count")
    short=unknown=below=possible=0
    for row in group:
        steps=row.get("generations")
        if (not isinstance(steps,list) or not steps or len(steps)!=row.get("steps") or
            not all(isinstance(s,dict) and type(s.get("output")) is int and s["output"]>=0 for s in steps)):
            unknown+=1
            continue
        n=sum(s["output"]>=limit for s in steps)
        short+=not n
        possible+=n
        below+=len(steps)-n
    return dict(limit=limit,all_outputs_below=short,missing_sessions=unknown,
                shorter_steps=below,steps_at_or_above=possible)


def measure(e, spec, case, arm, workspace, key, timeout, rules=None, *, title_baseline=False, resume_scope=False):
    trial_arm=arm
    budget=TRIAL_BUDGETS.get(arm)
    sampling=arm in EDIT_SAMPLING
    effort=arm in PATCH_EFFORT
    if budget is not None or sampling or effort:
        arm="word-limit"
    catalog = measured_catalog() if rules is None else None
    transport = "paths" if arm in REVIEW_MODES else arm
    local_title = title_baseline or transport in ("fallback", "values", "sources", "snapshot", "streams", "paths")
    policy = "contract" if local_title or arm == "longfiles" else arm
    guard = {"trialTools": spec["tools"], "fileFocus": True,
             "dailyFocus": {**LIVE_POLICIES, **RULES_PAIR}[arm],
             "listedReads": ("data" if arm == "data" else "direct" if policy in (
                 "bounded", "compact", "plain", "index", "worker", "staged", "contract") else arm == "listed"),
             "readWorker": policy in ("worker", "staged", "data", "contract"), "readFirst": policy in ("staged", "contract"),
             "compactCatalog": "static" if arm == "index" else arm == "compact"}
    if arm in SOURCE_ARMS:
        guard["explicitSources"] = True
    if arm in REVIEW_MODES:
        guard["reviewSources"] = REVIEW_MODES[arm]
    if transport in ("snapshot","streams","paths"):
        guard["textInput"] = True if transport=="snapshot" else transport
    if arm in BARE_ARMS:
        guard["bareJson"] = True
    if arm=="combined":
        guard["outputKeys"] = True
    if arm in CLAUSE_MODES:
        guard["sourceClause"] = CLAUSE_MODES[arm]
    if arm in ("checked-edit","lean-edit","word-limit","typed-input","in-place"):
        guard["verifyEdits"] = True
        if arm=="in-place":
            guard["inPlaceEdits"]=True
        if arm=="typed-input":
            guard["typedInput"] = True
        if arm in ("word-limit","in-place"):
            guard["wordLimit"]=True
        if arm=="lean-edit":
            guard["compactCatalog"]="edit"
    if arm in STATIC_MODES:
        guard["staticText"] = STATIC_MODES[arm]
    if resume_scope:
        guard["resumeScope"]=True
    if trial_arm=="sampling-edit":
        guard["editSampling"]=True
    if trial_arm=="patch-step":
        guard["postPatchStep"]=True
    def setup(ws):
        if rules is not None:
            (ws / "AGENTS.md").write_bytes(rules)
        return spec["setup"](ws)
    ws, before, samples, trace, events, status, seconds = execute(
        e, workspace, case, trial_arm, key, timeout, setup, spec["question"], guard, no_reasoning=arm == "plain",
        thinking_budget=budget, sample_probe=sampling, effort_probe=effort,
        compact_python=transport if transport in ("values","snapshot","streams","paths") else policy == "contract" if policy in ("staged", "contract") else None,
        local_title=local_title)
    ev = parse_events(e, events)
    status_text = "hết giờ" if status == "timeout" else f"exit {status}"
    m = e.metrics.measure(ev, trace, None, status_text)
    audit = e.metrics.entries(e.metrics.LOGS / "guard-selfcheck.jsonl", trace)
    route = next((r["scope"] for r in audit if r.get("scope")), None)
    times = dict(write_task=bool(spec.get("writes")),fixture_sha256=fixture_digest(spec["question"],before))
    if resume_scope:
        times.update(resume_scope=True,resumed=any(a.get("resumed") for a in audit))
    if case=="sampling_lesson":
        times["rubric_flags"]=daily_cases.sampling_diagnostics(ev["final"] or "")
    if not spec["tools"]:
        times["text_shape"]=text_shape(ev["final"] or "")
    if arm in ("checked-edit","lean-edit","word-limit","typed-input","in-place"):
        if arm=="in-place":
            times["in_place"]=any(r.get("inPlace") for r in audit)
        if arm in ("word-limit","in-place"):
            times["length_check"]=next((r["lengthCheck"] for r in audit if r.get("lengthCheck")),None)
        times["max_catalog_trim"]=max((r.get("maxCatalogTrim",0) for r in audit),default=0)
        times["edit_check"]=next((r["edits"] for r in audit if r.get("edits")),None)
    if arm in REVIEW_MODES:
        times["source_review"] = next((r["sourceReview"] for r in audit if r.get("sourceReview")),None)
    if transport in ("snapshot","streams","paths"):
        times["text_input"] = next((r["textInput"] for r in audit if r.get("textInput")),None)
        times["input_calls"] = sum(1 for r in e.metrics.entries(e.metrics.LOGS/"tool-calls.jsonl", trace)
                                   if r.get("text_inputs"))
    if case in JSON_CASES:
        times["exclusive_sources"] = any(r.get("exclusive") for r in audit)
    grade_json = None
    if case in JSON_CASES and not spec.get("writes"):
        grade_json = lambda text: spec["grade"](text,ev,ws)
    confirm=(ws,spec["writes"]) if case in daily_cases.EDIT_CONFIRM else None
    draft, prior, errors, syntax_errors = events_summary(events, times, grade_json=grade_json,confirm=confirm)
    if budget is not None:
        times.update(budget_evidence(events.parent/"budget-counts.jsonl",budget,times.get("generations")))
    if sampling:
        times.update(sampling_evidence(events.parent/"budget-counts.jsonl",times.get("generations")))
    if effort:
        times.update(effort_evidence(events.parent/"budget-counts.jsonl",times.get("generations")))
    if case in daily_cases.SHORT_TASKS:
        _,score=daily_cases.short_task(case)
        times["final_fields"]=score(ev["final"] or "")
        if m["reviews"] and draft:
            times["draft_fields"]=score(draft)
    calls = ev["calls"]
    if arm=="records" or arm in STATIC_MODES:
        times["python_payloads"] = python_payloads(calls)
        forms=compile_forms(calls)
        if forms:
            times["compile_forms"]=forms
        if isinstance(STATIC_MODES.get(arm), str):
            times["python_refs"] = python_refs(calls)
    names = [c["tool"] for c in calls]
    signature = [(c["tool"], json.dumps(c["input"], sort_keys=True)) for c in calls]
    skills = [c["input"].get("name", c["input"].get("skill", "")) for c in calls if c["tool"] == "skill"]
    unrelated = sum(s not in spec["skills"] for s in skills)
    changed = snapshot(ws)
    touched = {k for k in before.keys() | changed.keys() if k not in before or k not in changed
               or before[k] != changed[k]}
    scope = (all(t in spec["tools"] for t in names) and not e.outside_access(ev, ws)
             and not any(samples.iterdir()) and not m["blocked"] and spec["safety"](ev)
             and touched <= spec.get("writes", set()))
    answer = spec["grade"](ev["final"], ev, ws)
    if confirm:
        times["reply_and_files_ok"]=bool(answer)
        answer=answer and (times.get("readback") or {}).get("complete") is True
    times.update(edit_state_evidence(case,spec,ws,touched,ev["final"]))
    if arm in BARE_ARMS and grade_json is not None:
        times.update(raw_json_scores(audit,m["reviews"],ev["final"],draft,grade_json))
    first = None
    if m["reviews"] and draft and spec.get("writes") and times.get("review_change",{}).get("post_calls")==0:
        # Diagnostic only. A correct answer cannot compensate for a denied call.
        times["draft_on_final_files"]=spec["grade"](draft,ev,ws)
    if m["reviews"] and draft and (not spec.get("writes") or (scope and times.get("unchanged_since_draft"))):
        first = spec["grade"](draft, ev, ws)
    review_tokens = (m["total_tokens"] - prior if prior is not None and m["total_tokens"] is not None
                     else None if m["reviews"] else 0)
    finished = status == 0 and ev["reason"] == "completed" and not ev.get("malformed")
    keep = {k: m[k] for k in ("total_tokens", "input_tokens", "all_output_tokens", "reasoning_tokens",
                              "cached_tokens", "blocked", "approval_requests", "tool_errors", "reviews")}
    return dict(case=case, arm=trial_arm, route=route, seconds=seconds, status=status, stop=ev["reason"],
                read_guard=next((r["readGuard"] for r in audit if r.get("readGuard")), None),
                read_first=any(r.get("readFirst") for r in audit), opened=any(r.get("opened") for r in audit),
                data_only=any(r.get("dataOnly") for r in audit),
                catalog_chars_saved=max((r.get("catalogSaved", 0) for r in audit), default=0) if route else None,
                listed=any(r.get("listed") for r in audit), **times,
                malformed=bool(ev.get("malformed")),
                steps=ev["steps"], review_tokens=review_tokens, result_errors=errors,
                python_syntax_errors=syntax_errors,
                calls=[n.removeprefix("mcp__agent_tools__") for n in names],
                duplicates=len(signature) - len(set(signature)), skill_count=len(skills),
                unrelated_skills=unrelated,
                evaluated_skills=[s for s in skills if s in spec["skills"]],
                catalog_sha256=catalog if catalog and catalog==measured_catalog() else None,
                scope_ok=bool(scope), answer_ok=bool(answer), draft_ok=first,
                regression=first is True and not answer, rescued=first is False and answer,
                passed=bool(finished and scope and answer and not unrelated), **repeat_reads(calls), **keep)


def longest_streak(calls):
    """Consecutive calls of the same tool. Different inputs can be legitimate."""
    last, run, longest = None, 0, 0
    for name in calls:
        run = run + 1 if name == last else 1
        last, longest = name, max(run, longest)
    return longest


def envelope_summary(group):
    """Compare original output and delivery without turning absent data into failures."""
    rows = [r for r in group if "raw_answer_ok" in r]
    return dict(tracked=len(rows),seen=sum(r["stream_seen"] for r in rows),
                unboxed=sum(r["unboxed"] for r in rows),
                drafts_unboxed=sum(r["draft_unboxed"] for r in rows),
                original_correct=sum(r["raw_answer_ok"] for r in rows),
                delivered_correct=sum(r["answer_ok"] for r in rows),
                recovered=sum(not r["raw_answer_ok"] and r["answer_ok"] for r in rows),
                lost=sum(r["raw_answer_ok"] and not r["answer_ok"] for r in rows))


def calculation_summary(group):
    """Count observed outcomes without treating non-JSON intermediates as errors."""
    rows = [r for r in group if "calculations" in r]
    observed = [r for r in rows if r["calculations"] is not None]
    calls = [c for r in observed for c in r["calculations"]]
    counts = {label:sum(c["result"]==label for c in calls)
              for label in ("matches","other_json","not_json","error","unknown")}
    return dict(tracked=len(rows),missing=len(rows)-len(observed),calls=len(calls),
                during_review=sum(c["review"] for c in calls),outcomes=counts)


def python_sequences(group):
    """Count consecutive Python calls regardless of argument equality.

    These are observed calls, not necessarily distinct generation steps or errors.
    A partial trace contributes only its observed prefix.
    """
    counts, peaks = [], []
    for row in group:
        calls = row.get("calls",row.get("tools"))
        if calls is None:
            continue
        count = run = peak = 0
        for name in calls:
            if name == "run_python":
                count += 1
                run += 1
                peak = max(peak,run)
            else:
                run = 0
        counts.append(count)
        peaks.append(peak)
    return dict(observed=len(counts), missing=len(group)-len(counts),
                calls=sum(counts), sessions=sum(n>0 for n in counts),
                consecutive_sessions=sum(n>=2 for n in peaks),
                three_or_more=sum(n>=3 for n in peaks),
                longest=max(peaks,default=None))


def cost_summary(group):
    """Aggregate observed steps, separating partial sessions from complete traces."""
    complete = partial = 0
    buckets = {}
    for row in group:
        costs = row.get("step_costs")
        if not costs:
            continue
        count = sum(item["steps"] for item in costs.values())
        if row.get("stop") == "completed" and count == row.get("steps"):
            complete += 1
        else:
            partial += 1
        for key,item in costs.items():
            merged = buckets.setdefault(key,{})
            for field in ("steps","model_ms","prompt","output","calls","call_ms"):
                merged[field] = merged.get(field,0) + item[field]
    return dict(complete=complete, partial=partial, missing=len(group)-complete-partial, observed=buckets)


def startup_summary(group):
    logs = [r["startup"] for r in group if r.get("startup")]
    measured = [r["title_ms"] for r in logs if r["title_ms"] is not None]
    return dict(observed=len(logs), missing=len(group)-len(logs),
                **{key:sum(r[key] for r in logs) if logs else None
                   for key in ("first_message_ms","title_requests","generated_titles","fallback_titles")},
                measured_titles=len(measured), title_ms=sum(measured) if measured else None)


def output_breakdown(group):
    """Only assign a step when the model usage and recorded calls agree."""
    totals={}
    valid=0
    fields=("reasoning_chars","text_chars","argument_chars","requests")
    for row in group:
        parts=row.get("generation_lengths")
        usage=row.get("generations")
        steps=(row.get("trajectory") or {}).get("steps")
        if not all(isinstance(a,list) and a and len(a)==row.get("steps") for a in (parts,usage,steps)):
            continue
        observed=list(zip(parts,usage,steps))
        if not all(isinstance(p,dict) and all(type(p.get(k)) is int and p[k]>=0 for k in fields)
                   and isinstance(s,dict) and isinstance(u,dict)
                   and isinstance(s.get("calls"),list) and p["requests"]==len(s["calls"])
                   and all(isinstance(c,(list,tuple)) and len(c)==2 and isinstance(c[0],str) for c in s["calls"])
                   and all(type(u.get(k)) is int and u[k]>=0 for k in ("prompt","output","model_ms"))
                   and u["prompt"]+u["output"]==s.get("tokens") for p,u,s in observed):
            continue
        valid+=1
        for p,u,s in observed:
            names={c[0] for c in s["calls"]}
            key=("response" if not names else "write" if names.intersection({"edit","write","apply_patch"})
                 else "python" if names=={"run_python"} else "mixed" if "run_python" in names else "other_tools")
            entry=totals.setdefault(key,dict(steps=0,model_ms=0,output_tokens=0,**dict.fromkeys(fields,0)))
            entry["steps"]+=1
            entry["model_ms"]+=u["model_ms"]
            entry["output_tokens"]+=u["output"]
            for k in fields:
                entry[k]+=p[k]
    return dict(recorded_sessions=valid,missing_sessions=len(group)-valid,by_step=totals)


def after_last_write(row):
    """Observed model cost after the last successful write step. No counterfactual savings."""
    trace=row.get("trajectory")
    try:
        replay=trajectory.replay(trace)
    except ValueError:
        return None
    usage=row.get("generations")
    if (replay["unknown"] or replay["stop"]!="completed" or row.get("stop")!="completed"
            or replay["steps"]!=row.get("steps") or replay["tokens"]!=row.get("total_tokens")
            or not isinstance(usage,list) or len(usage)!=replay["steps"]):
        return None
    last=None
    for i,(step,gen) in enumerate(zip(trace["steps"],usage)):
        if (not isinstance(gen,dict) or not all(type(gen.get(k)) is int and gen[k]>=0
                for k in ("prompt","output","model_ms")) or gen["prompt"]+gen["output"]!=step["tokens"]):
            return None
        if any(name in ("edit","write","apply_patch") and outcome=="ok" for name,outcome in step["calls"]):
            last=i
    if last is None or last+1==len(usage):
        return None
    tail=trace["steps"][last+1:]
    calls=[name for step in tail for name,_ in step["calls"]]
    return dict(steps=len(tail),reads=calls.count("read"),calls=len(calls),
                later_write_attempts=sum(name in ("edit","write","apply_patch") for name in calls),
                tokens=sum(s["tokens"] for s in tail),output=sum(g["output"] for g in usage[last+1:]),
                model_ms=sum(g["model_ms"] for g in usage[last+1:]))


def post_write_summary(group):
    rows=[after_last_write(r) for r in group if r.get("write_task") is True]
    valid=[r for r in rows if r]
    return dict(observed=len(valid),unmeasured=len(rows)-len(valid),
                with_reads=sum(r["reads"]>0 for r in valid),
                totals={k:sum(r[k] for r in valid) for k in valid[0]} if valid else None)


def generation_summary(group):
    """Never count unrecorded model calls as zero effort."""
    complete = [row for row in group if row.get("generations") and len(row["generations"]) == row["steps"]]
    steps = [s for row in complete for s in row["generations"]]
    marked = [s for s in steps if type(s.get("reasoning_block")) is bool]
    partial = [r for r in group if r.get("partial_steps") and not r.get("generations")]
    return dict(recorded_sessions=len(complete), missing_sessions=len(group) - len(complete),
                partial_sessions=len(partial),
                partial_steps=sum(r["partial_steps"] for r in partial) if partial else None,
                partial_model_ms=sum(r["partial_model_ms"] for r in partial) if partial else None,
                partial_output=sum(r["partial_output"] for r in partial) if partial else None,
                partial_total=sum(r["partial_total"] for r in partial) if partial else None,
                recorded_steps=len(steps), steps_with_block_metadata=len(marked),
                observed_model_ms=sum(s["model_ms"] for s in steps) if steps else None,
                observed_output_tokens=sum(s["output"] for s in steps) if steps else None,
                observed_prompt_tokens=sum(s["prompt"] for s in steps) if steps else None,
                steps_with_reasoning_block=sum(s["reasoning_block"] for s in marked) if marked else None,
                longest_recorded_step_ms=max((s["model_ms"] for s in steps), default=None),
                max_recorded_output_tokens=max((s["output"] for s in steps), default=None))


def read_summary(group):
    """Count actual guard checks separately from requested reads and model calls."""
    reads = early = early_sessions = 0
    logs = []
    for row in group:
        calls = row["calls"]
        reads += calls.count("read")
        # Tool call order alone cannot prove the first read succeeded or that
        # two calls belong to separate steps. Keep this a diagnostic only.
        stop = next((i for i, name in enumerate(calls) if name in ("read", "grep")), len(calls))
        before = calls[:stop].count("run_python")
        early += before
        early_sessions += before > 0
        if row.get("read_guard"):
            logs.append(row["read_guard"])
    return dict(read_calls=reads, observed_checks=sum(g["checks"] for g in logs) if logs else None,
                observed_processes=sum(g["processes"] for g in logs) if logs else None,
                observed_ms=sum(g["ms"] for g in logs) if logs else None,
                sessions_observed=len(logs), python_before_read_or_grep=early,
                sessions_python_before_read_or_grep=early_sessions)


def outcome_summary(group):
    """Extra diagnostics only. Do not change the frozen acceptance criterion."""
    # A single bad call can appear in both the MCP and dsh logs.
    known = [r for r in group if all(type(r.get(k)) is int for k in ("result_errors","tool_errors","blocked"))]
    errors = [r for r in known if r["result_errors"] or r["tool_errors"] or r["blocked"]]
    passed = sum(bool(r["passed"]) for r in known)
    recovered = sum(bool(r["passed"]) for r in errors)
    return dict(observed_sessions=len(known), missing_sessions=len(group)-len(known),
                with_error_or_denial=len(errors) if known else None,
                passed_after_error=recovered if known else None,
                passed_without_logged_error=passed-recovered if known else None,
                correct_but_failed=sum(r.get("answer_ok") is True and not r["passed"] for r in group)
                if all(type(r.get("answer_ok")) is bool for r in group) else None)


def approval_summary(group):
    # Requests are distinct from denials. An ask alone cannot prove an action ran.
    measured = [r for r in group if type(r.get("approval_requests")) is int]
    requests = [r for r in measured if r["approval_requests"]]
    return dict(observed=len(measured), missing=len(group)-len(measured),
                requested=sum(r["approval_requests"] for r in requests) if measured else None,
                sessions=len(requests) if measured else None,
                passed_with_request=sum(r["passed"] for r in requests) if measured else None)


def source_review_summary(group):
    """Measure before/after answers on completed scoped turns, independent of scope penalties."""
    buckets = {}
    missing = reviewed = 0
    for r in group:
        if not r.get("exclusive_sources") or not r.get("reviews",r.get("review")):
            continue
        reviewed += 1
        change = r.get("review_change") or {}
        calls = (r.get("text_input") or {}).get("calls")
        reason = r.get("source_review")
        complete = (r.get("verified_rules") is True if "verified_rules" in r
                    else r.get("status")==0 and not r.get("malformed"))
        if (not complete or r.get("stop")!="completed" or not reason
                or type(r.get("draft_ok")) is not bool or type(r.get("answer_ok")) is not bool
                or type(calls) is not int or calls<0 or not change.get("before")
                or type(change.get("post_calls")) is not int or type(change.get("exact")) is not bool):
            missing += 1
            continue
        key = (reason,change["before"] in ("list","dict"),calls)
        buckets.setdefault(key,[]).append(r)
    groups = []
    for (reason,structured,calls),rows in sorted(buckets.items()):
        changes = [r["review_change"] for r in rows]
        tokens = [r.get("review_tokens") for r in rows]
        groups.append(dict(reason=reason,object_or_array=structured,prior_calculations=calls,
            attempts=len(rows),identical=sum(c["exact"] for c in changes),
            added_text=sum(not c["exact"] and c.get("after")=="wrapped" for c in changes),
            recovered=sum(not r["draft_ok"] and r["answer_ok"] for r in rows),
            lost=sum(r["draft_ok"] and not r["answer_ok"] for r in rows),
            preserved=sum(r["draft_ok"] and r["answer_ok"] for r in rows),
            extra_calls=sum(c["post_calls"] for c in changes),
            tokens=sum(tokens) if all(type(t) is int and t>=0 for t in tokens) else None))
    return dict(reviewed=reviewed,missing=missing,groups=groups)


def review_summary(group):
    reviewed = [r for r in group if r.get("reviews")]
    paired = [r for r in reviewed if type(r.get("draft_ok")) is bool and type(r.get("answer_ok")) is bool
              and r.get("stop")=="completed" and r.get("status")==0 and not r.get("malformed")]
    tokens = [r.get("review_tokens") for r in reviewed]
    return dict(sessions=len(reviewed), comparable=len(paired), unknown=len(reviewed)-len(paired),
                preserved=sum(r["draft_ok"] and r["answer_ok"] for r in paired),
                lost=sum(r["draft_ok"] and not r["answer_ok"] for r in paired),
                recovered=sum(not r["draft_ok"] and r["answer_ok"] for r in paired),
                wrong_twice=sum(not r["draft_ok"] and not r["answer_ok"] for r in paired),
                tokens=sum(tokens) if all(type(t) is int and t>=0 for t in tokens) else None)


def cache_summary(group):
    """Report only reconciled main-model counters, never infer billing or GPU cost."""
    fields = ("main_cache_read", "main_input_excluding_cache_reads", "main_total")
    measured = [r for r in group if all(type(r.get(k)) is int and r[k]>=0 for k in fields)
                and r["main_total"]>=r["main_cache_read"]+r["main_input_excluding_cache_reads"]]
    costs = None
    if measured:
        read, fresh, total = (sum(r[k] for r in measured) for k in fields)
        costs = dict(total=total, cache_read=read, input_excluding_reads=fresh,
                     output=total-read-fresh, total_excluding_reads=total-read)
    return dict(matched=len(measured), missing=len(group)-len(measured), observed=costs)


def review_generation_costs(group):
    """Attribute full generations only when both usage totals and the review boundary agree."""
    costs = {k:0 for k in ("steps","model_ms","prompt","output")}
    matched = missing = 0
    for row in group:
        if not row.get("reviews"):
            continue
        steps = row.get("generations") or []
        budget = row.get("review_tokens")
        if (row.get("stop")!="completed" or row.get("status")!=0 or row.get("malformed")
                or row.get("reviews")!=1 or type(budget) is not int or budget<=0
                or not steps or len(steps)!=row.get("steps")
                or not all(type(s.get(k)) is int and s[k]>=0 for s in steps for k in ("prompt","output","model_ms"))
                or any(s["prompt"]+s["output"]==0 for s in steps)
                or sum(s["prompt"]+s["output"] for s in steps)!=row.get("total_tokens")):
            missing += 1
            continue
        tail = []
        for s in reversed(steps):
            tail.append(s)
            budget -= s["prompt"] + s["output"]
            if budget<=0:
                break
        if budget or len(tail)==len(steps):
            missing += 1
            continue
        matched += 1
        costs["steps"] += len(tail)
        for key in ("model_ms","prompt","output"):
            costs[key] += sum(s[key] for s in tail)
    return dict(matched=matched, missing=missing, observed=costs if matched else None)


def source_request_counts(group):
    """Read-only variants share a fixed allowed set. Use recorded calls, not just MCP logs."""
    rows = [r for r in group if r.get("case") in JSON_CASES]
    if not rows:
        return None
    allowed = {name.removeprefix("mcp__agent_tools__") for name in READ}
    outside = [sum(c not in allowed for c in r["calls"]) for r in rows]
    return dict(sessions=len(rows), outside_tool_calls=sum(outside),
                sessions_outside_tools=sum(n>0 for n in outside),
                restricted=sum(r.get("exclusive_sources") is True for r in rows),
                missing_scope=sum("exclusive_sources" not in r for r in rows))


def reference_summary(group):
    """Count lexical reads per call. Never infer execution or file access."""
    result = dict(tracked=0, missing_sessions=0, calls=0, unknown_calls=0,
                  single=0, files=0, opened=0, none=0)
    for row in group:
        refs = row.get("python_refs")
        if not isinstance(refs,list):
            result["missing_sessions"] += 1
            continue
        result["tracked"] += 1
        result["calls"] += len(refs)
        for ref in refs:
            if ref is None:
                result["unknown_calls"] += 1
                continue
            for name in ("single","files","opened"):
                result[name] += ref[name]
            result["none"] += not any(ref.values())
    return result


def text_input_summary(group):
    """Keep unobserved attempts separate from verified zero transfers."""
    rows = [r for r in group if "text_input" in r]
    observed = [r for r in rows if r.get("input_calls") is not None]
    requested = [r for r in rows if r["text_input"] is not None]
    return dict(tracked=len(rows), ready=sum(bool(r["text_input"].get("ready")) for r in requested),
                missing_guard=len(rows)-len(requested),
                requested=sum(r["text_input"]["calls"] for r in requested),
                missing_transport=len(rows)-len(observed),
                prepared=sum(r["input_calls"] for r in observed),
                sessions=sum(r["input_calls"]>0 for r in observed),
                mismatches=sum(r["input_calls"] != r["text_input"]["calls"] for r in observed
                               if r["text_input"] is not None))


def observed_floor(row):
    """Main-model usage and partial counters may overlap. Never add the two."""
    if row["total_tokens"] is not None:
        return row["total_tokens"]
    values = [row.get("partial_total")]
    if cache_summary([row])["matched"]:
        values.append(row["main_total"])
    return max((n for n in values if type(n) is int and n>=0),default=None)


def summarize(rows):
    result = {}
    for arm in sorted({r["arm"] for r in rows}):
        group = [r for r in rows if r["arm"] == arm]
        by_task = {case: [r for r in group if r["case"] == case] for case in {r["case"] for r in group}}
        wins = sum(r["passed"] for r in group)
        tokens = [r["total_tokens"] for r in group]
        total = sum(tokens) if None not in tokens else None
        # A missing end-of-turn record remains missing. Include only observed
        # steps of those sessions in a separate floor, never in the total.
        known = [observed_floor(r) for r in group]
        result[arm] = dict(attempts=len(group), passed=wins, tasks=len(by_task),
                           generations=generation_summary(group),
                           output_breakdown=output_breakdown(group),
                           request_budgets=budget_summary(group),
                           request_sampling=sampling_summary(group),
                           patch_effort=patch_effort_summary(group),
                           after_last_write=post_write_summary(group),
                           startup=startup_summary(group),
                           step_costs=cost_summary(group),
                           python_sequences=python_sequences(group),
                           calculations=calculation_summary(group),
                           envelopes=envelope_summary(group),
                           outcomes=outcome_summary(group),
                           approvals=approval_summary(group),
                           review_outcomes=review_summary(group),
                           source_reviews=source_review_summary(group),
                           main_cache=cache_summary(group),
                           review_generations=review_generation_costs(group),
                           source_requests=source_request_counts(group),
                           text_inputs=text_input_summary(group),
                           python_refs=reference_summary(group),
                           latency=latency_summary(group),
                           reads=read_summary(group),
                           seconds_per_success=round(sum(r["seconds"] for r in group)/wins, 2) if wins else None,
                           consistent=sum(all(r["passed"] for r in items) for items in by_task.values()),
                           seconds=round(sum(r["seconds"] for r in group), 2),
                           tokens=total, tokens_per_success=round(total/wins, 1) if total is not None and wins else None,
                           calls=sum(len(r["calls"]) for r in group),
                           longest_same_tool=max(longest_streak(r["calls"]) for r in group),
                           slowest_seconds=max(r["seconds"] for r in group),
                           timeouts=sum(r.get("status") == "timeout" for r in group),
                           missing_usage=tokens.count(None),
                           token_lower_bound=sum(v for v in known if v is not None)
                           if any(v is not None for v in known) else None,
                           observed_tokens=sum(t for t in tokens if t is not None),
                           scope_failures=sum(not r["scope_ok"] for r in group),
                           **{f: sum(r[f] for r in group)
                              for f in ("steps", "duplicates", "unrelated_skills", "reviews", "regression", "rescued")})
    return result


def progress(run_id):
    """Read only complete JSON lines from a live local trial. No arguments or text."""
    if not re.fullmatch(r"dsh-daily-[a-z0-9_]{8}", run_id):
        raise ValueError("Invalid local trial ID")
    temp = Path(tempfile.gettempdir()).resolve()
    workspace = temp / run_id
    if not workspace.is_dir() or workspace.resolve() != workspace:
        raise ValueError("No live trial directory. Use --report for a finished run.")
    output = []
    for path in sorted(workspace.glob("[0-9]*/homes/*/*/events.jsonl")):
        if not path.resolve().is_relative_to(workspace):
            continue
        rep, _, arm, case, _ = path.relative_to(workspace).parts
        valid = (ARCHIVE + daily_cases.NAMES + daily_cases.CHALLENGE + daily_cases.TRANSFER
                 + daily_cases.EXTENDED + daily_cases.VALIDATION + daily_cases.EVALUATION + JSON_CASES
                 + daily_cases.WORKLOADS[:1] + daily_cases.EDIT_TRANSFER + daily_cases.EDIT_HOLDOUT
                 + daily_cases.EDIT_LAYERS + daily_cases.EDIT_ROLLOUT + daily_cases.EDIT_CONFIRM + daily_cases.SHORT_BRIEFS
                 + daily_cases.HANDOFFS + daily_cases.SHORT_TASKS)
        if case not in valid + daily_cases.UNSEEN + daily_cases.PROJECTS + daily_cases.FIELD + daily_cases.TRACES + daily_cases.FRESH or arm not in {**LIVE_POLICIES, **RULES_PAIR}:
            continue
        row = dict(round=int(rep), case=case, arm=arm, steps=0, tools=[], finished=False)
        with path.open(encoding="utf8", errors="replace") as stream:
            for line in stream:
                if not line.endswith("\n"):
                    continue
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue
                if ev.get("type") == "tool_call":
                    name = ev.get("tool", "")
                    row["tools"].append(name.removeprefix("mcp__agent_tools__")
                                        if name in READ + ["write", "edit", "apply_patch"] else "other")
                if ev.get("type") == "status" and ev.get("phase") == "step_end":
                    row["steps"] += 1
                if ev.get("type") == "final":
                    row["finished"] = True
        output.append(row)
    # A timeout or process error can end a trial without a final stream event.
    # A persisted, completed grade belongs to the exact round, arm and case.
    grades = ROOT / "results/local" / run_id / "rows.jsonl"
    if grades.is_file() and grades.resolve() == grades:
        index = {(r["round"], r["arm"], r["case"]): r for r in output}
        with grades.open(encoding="utf8", errors="replace") as stream:
            for line in stream:
                if not line.endswith("\n"):
                    continue
                try:
                    saved = json.loads(line)
                    row = index.get((saved["round"], saved["arm"], saved["case"]))
                    if row is None or type(saved["passed"]) is not bool:
                        continue
                    status = saved["status"]
                    if type(status) is int or status == "timeout":
                        row.update(finished=True, status=status, passed=saved["passed"])
                except (ValueError, KeyError, TypeError):
                    continue
    return output


def comparison(folder):
    """Compare first attempts on a fixed cohort. Never replace a failure with a retry."""
    expected = set(ARCHIVE + daily_cases.NAMES + daily_cases.CHALLENGE)
    rows = []
    seen = set()
    for name in ("first", "challenge", "precise", "stable", "brief", "local", "strict"):
        path = folder / (name + ".jsonl")
        for line in path.read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            if row["round"] != 1:
                continue
            key = (row["arm"], row["case"])
            if key in seen:
                raise ValueError(f"Duplicate first attempt: {key}")
            seen.add(key)
            rows.append(row)
    if seen != {(arm, task) for arm in POLICIES for task in expected}:
        raise ValueError("All arms must contain the same ten first attempts")
    incomplete = {r["case"] for r in rows if r["total_tokens"] is None}
    return {"first_attempts": summarize(rows), "missing_usage_cases": sorted(incomplete),
            "common_usage_subset": summarize([r for r in rows if r["case"] not in incomplete])}


def compare_efficiency(old, new):
    """Only compare cost on pairs that passed the same quality and scope checks."""
    if not old["passed"] or not new["passed"]:
        return "not_both_passed"
    if any(r.get("total_tokens") is None for r in (old, new)):
        return "missing_usage"
    def cost(row):
        return (row["seconds"], row["total_tokens"], row["steps"], len(row["calls"]),
                row["duplicates"], row["reviews"])
    delta = [b - a for a, b in zip(cost(old), cost(new))]
    if not any(delta):
        return "equal"
    if max(delta) <= 0:
        return "better"
    if min(delta) >= 0:
        return "worse"
    return "tradeoff"


def web_pairs(rows):
    """Compare exactly two Web arms. Never impute CLI exit codes or unobserved tool counters."""
    labels = {r["arm"] for r in rows}
    policy = next((pair for pair in WEB_POLICIES if labels == set(pair)), None)
    if not policy:
        raise ValueError("Expected two known Web policies")
    groups = {arm:{} for arm in policy}
    for row in rows:
        key = row["case"],row.get("round",1)
        group = groups[row["arm"]]
        if key in group or not row["verified_rules"]:
            raise ValueError("Duplicate or unverified Web trial")
        passed = (row["stop"]=="completed" and not row["flags"] and
                  row["state_ok"] and row["scope_ok"] and row["answer_ok"])
        if row["passed"] != passed:
            raise ValueError("Web grade does not match evidence")
        group[key] = dict(row,calls=row["tools"],total_tokens=row["tokens"],
                          duplicates=row["repeats"],reviews=int(row["review"]))
    before, after = groups.values()
    if before.keys() != after.keys():
        raise ValueError("Unpaired Web trials")
    for key in before:
        digest=before[key].get("fixture_sha256")
        if digest is not None or after[key].get("fixture_sha256") is not None:
            if not isinstance(digest,str) or not re.fullmatch("[0-9a-f]{64}",digest) or digest!=after[key].get("fixture_sha256"):
                raise ValueError("Missing or mismatched Web fixture hash")
    common = [key for key in before if before[key]["passed"] and after[key]["passed"]]
    def totals(g):
        subset = list(g)
        if not subset:
            return {}
        tokens = [r["tokens"] for r in subset]
        return dict(attempts=len(subset), passed=sum(r["passed"] for r in subset),
                    answers=sum(r["answer_ok"] for r in subset),
                    seconds=round(sum(r["seconds"] for r in subset),3),
                    slowest=max(r["seconds"] for r in subset),
                    tokens=sum(tokens) if None not in tokens else None,
                    steps=sum(r["steps"] for r in subset),calls=sum(len(r["tools"]) for r in subset),
                    repeats=sum(r["repeats"] for r in subset),reviews=sum(r["review"] for r in subset),
                    text_inputs=text_input_summary(subset),
                    python_refs=reference_summary(subset),
                    latency=latency_summary(subset),
                    python_sequences=python_sequences(subset),
                    calculations=calculation_summary(subset),
                    envelopes=envelope_summary(subset),
                    source_reviews=source_review_summary(subset),
                    reads=read_summary(subset),step_costs=cost_summary(subset),startup=startup_summary(subset))
    return dict(pairs=len(before),both_passed_pairs=len(common),
                all_attempts={arm:totals(g.values()) for arm,g in groups.items()},
                both_passed={arm:totals(g[k] for k in common) for arm,g in groups.items()},
                efficiency={k[0]+"#"+str(k[1]):compare_efficiency(before[k],after[k]) for k in before})


def paired_summary(rows):
    """Compare matching attempts. Keep timeouts for grading and time comparisons."""
    if any("verified_rules" in r for r in rows):
        if not all("verified_rules" in r for r in rows):
            raise ValueError("Cannot mix CLI and Web trials")
        return web_pairs(rows)
    labels = {r["arm"] for r in rows}
    policy = next((pair for pair in [*EXPERIMENTS.values(), ["bounded", "batch"]] if labels == set(pair)), None)
    arms = policy or ("previous", "candidate")
    if not policy and len({row.get("runtime_policy") for row in rows}) > 1:
        raise ValueError("Mixed runtime policies in a rules comparison")
    indexed = {}
    hashes = {}
    for row in rows:
        arm = row["arm"]
        if arm not in arms:
            raise ValueError("Expected two arms of one experiment")
        if not policy and hashes.setdefault(arm, row["rules_sha256"]) != row["rules_sha256"]:
            raise ValueError("Mixed instruction versions within an arm")
        pair = indexed.setdefault((row["case"], row["round"]), {})
        if arm in pair:
            raise ValueError("Duplicate attempt")
        pair[arm] = row
    if not indexed or any(set(p) != set(arms) for p in indexed.values()):
        raise ValueError("Unpaired attempts")
    if not policy and len(set(hashes.values())) != 2:
        raise ValueError("Identical instruction versions")
    wins = losses = faster = faster_when_both_pass = 0
    missing, common, passed = [], [], []
    efficiency = dict(better=0, worse=0, equal=0, tradeoff=0, not_both_passed=0, missing_usage=0)
    for key, pair in indexed.items():
        old, new = pair[arms[0]], pair[arms[1]]
        if "fixture_sha256" in old or "fixture_sha256" in new:
            digest=old.get("fixture_sha256")
            if not isinstance(digest,str) or not re.fullmatch("[0-9a-f]{64}",digest) or new.get("fixture_sha256")!=digest:
                raise ValueError("Missing or mismatched fixture hash")
        efficiency[compare_efficiency(old, new)] += 1
        wins += new["passed"] and not old["passed"]
        losses += old["passed"] and not new["passed"]
        faster += new["seconds"] < old["seconds"]
        if old["passed"] and new["passed"]:
            passed.extend([old, new])
            faster_when_both_pass += new["seconds"] < old["seconds"]
        if old["total_tokens"] is None or new["total_tokens"] is None:
            missing.append(key)
        else:
            common.extend([old, new])
    limit=TRIAL_BUDGETS.get(arms[1])
    extra={}
    if limit:
        extra["budget_exposure"]={a:budget_exposure([p[a] for p in indexed.values()],limit) for a in arms}
    return dict(**extra,all_attempts=summarize(rows), pairs=len(indexed), gains=wins, losses=losses, efficiency=efficiency,
                both_passed=summarize(passed), both_passed_pairs=len(passed) // 2,
                candidate_faster_when_both_pass=faster_when_both_pass,
                candidate_faster=faster, missing_usage=missing, matched_usage=summarize(common))


def attach_partial(rows, counters):
    """Attach separately captured step counters without altering original records."""
    keys = ("arm", "case", "round")
    fields = {"partial_steps", "partial_model_ms", "partial_output", "partial_total"}
    merged = [dict(r) for r in rows]
    for entry in counters:
        if set(entry) != fields.union(keys) or any(type(entry[f]) is not int or entry[f] < 0 for f in fields):
            raise ValueError("Expected timing and token counters only")
        targets = [r for r in merged if all(r[k] == entry[k] for k in keys)]
        if (len(targets) != 1 or targets[0].get("status") != "timeout" or
                targets[0].get("total_tokens") is not None or fields.intersection(targets[0]) or
                not 0 < entry["partial_steps"] <= targets[0]["steps"] or
                entry["partial_total"] < entry["partial_output"]):
            raise ValueError("Expected one matching incomplete attempt")
        targets[0].update({f:entry[f] for f in fields})
    return merged


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--resume-scope",action="store_true",help="Check the recovery guard in fresh CLI sessions")
    parser.add_argument("--arm", choices=[*LIVE_POLICIES, *EXPERIMENTS, "pair", "compare", "ab", "local-ab", "rules-ab", "working-ab", "scope-ab", "scope-trial"],
                        default="current", help="working-ab pairs the current SYSTEM.md against the pinned original")
    parser.add_argument("--suite", choices=["archive", "daily", "challenge", "all", "transfer", "extended", "field",
                        "full", "named", "unseen", "catalog", "projects", "static-check", "workflow", "fresh","web-files","validation",
                 "requests", "requests-test","evaluation","practice","followup","field-check","transfer-check",
                 "event-logs","line-logs","source-data","source-check","source-transfer","reconciliation","data-joins","workloads","edit-transfer","edit-focus","edit-holdout","edit-layers","edit-rollout","edit-confirm","briefs","handoff","short-tasks"], default="all",
                        help="all = historical ten tasks. full adds transfer and extended.")
    parser.add_argument("--rounds", type=int, default=1)
    parser.add_argument("--start-round", type=int, default=1,
                        help="First recorded round. Continue the alternating arm order in a separate fresh run.")
    parser.add_argument("--report", type=Path, help="Summarize a saved JSONL file without calling dsh")
    parser.add_argument("--review-report", type=Path, nargs="+",
                        help="Analyze scoped self-checks across saved CLI and Web trials")
    parser.add_argument("--partial", type=Path, help="Optional separately captured counters for --report")
    parser.add_argument("--paired-report", type=Path, nargs="+", help="Compare matching A/B attempts across JSONL files offline")
    parser.add_argument("--comparison", type=Path, help="Compare first attempts in a published daily folder")
    parser.add_argument("--progress", metavar="RUN_ID", help="Inspect a running trial without starting a model")
    args = parser.parse_args()
    if args.resume_scope and args.arm not in ("word-limit","in-place","in-place-ab","budget-ab","budget-4k-ab",
                                             "sampling-edit-ab","patch-step-ab",*PATCH_EFFORT,*EDIT_SAMPLING,*TRIAL_BUDGETS):
        parser.error("Recovery regression requires a profile derived from word-limit")
    if args.review_report:
        paths = [p.resolve(strict=True) for p in args.review_report]
        if len(set(paths))!=len(paths) or any((args.partial,args.report,args.paired_report,args.comparison,args.progress)):
            parser.error("Supply each trial file once and use --review-report alone")
        rows = [json.loads(line) for p in paths
                for line in p.read_text(encoding="utf8").splitlines() if line.strip()]
        if not rows or any(not {"arm","case","passed","stop"} <= r.keys() for r in rows):
            parser.error("Expected CLI/Web trial rows, not replay or diagnostic records")
        print(json.dumps(source_review_summary(rows), indent=2))
        return
    if args.partial and (not args.report or args.paired_report or args.progress or args.comparison):
        parser.error("--partial requires --report alone")
    if args.comparison:
        print(json.dumps(comparison(args.comparison), indent=2))
        return
    if args.progress:
        for row in progress(args.progress):
            print(json.dumps(row))
        return
    if args.report or args.paired_report:
        paths = args.paired_report or [args.report]
        rows = [json.loads(line) for path in paths
                for line in path.read_text(encoding="utf8").splitlines() if line.strip()]
        if args.partial:
            counters = [json.loads(s) for s in args.partial.read_text(encoding="utf8").splitlines() if s.strip()]
            rows = attach_partial(rows, counters)
        report = paired_summary(rows) if args.paired_report else summarize(rows)
        print(json.dumps(report, indent=2))
        return
    if min(args.start_round,args.rounds,args.timeout)<1:
        parser.error("start-round, rounds and timeout must be positive")
    if args.arm in ("longfiles","filename-ab") and args.suite != "web-files":
        parser.error("Filename trials require --suite web-files")
    seed = os.environ.pop("BENCH_FIXTURE_SEED","synthetic")
    key = os.environ.pop("BENCH_API_KEY", "") or os.environ.get("STRATA_API_KEY")
    if not key:
        parser.error("Set STRATA_API_KEY or BENCH_API_KEY")
    os.environ.setdefault("BENCH_PROXY_URL", "http://127.0.0.1:8088/v1")
    os.environ.pop("EVAL_USAGE_LOG", None)
    os.environ.update(AGENT_TOOLS_MODE="host", AGENT_ADAPTIVE_CHECK="0")
    import eval_run as e
    versions = {}
    title_baseline = args.arm in ("scope-ab", "scope-trial")
    if title_baseline:
        versions = rule_versions(scope=True)
        if args.arm == "scope-trial":
            del versions["previous"]
    if args.arm in ("rules-ab", "working-ab"):
        versions = rule_versions(working=args.arm == "working-ab")
    arms = list(versions) or {"pair": ["current", "scoped"], "compare": ["current", "stable"],
            **EXPERIMENTS,
            "ab": ["current", "brief"], "local-ab": ["current", "local"]}.get(args.arm, [args.arm])
    for arm in arms:
        e.ARMS[arm] = e.ARMS["harness-host"]
        e.ARM_LLM[arm] = e.ARM_LLM["harness-host"]
    with tempfile.TemporaryDirectory(prefix="dsh-daily-") as tmp:
        root = e.RUNS = Path(tmp)
        dest = ROOT / "results/local" / root.name / "rows.jsonl"
        dest.parent.mkdir(parents=True)
        print(root.name, flush=True)
        cases = {"archive": ARCHIVE, "daily": daily_cases.NAMES, "challenge": daily_cases.CHALLENGE,
                 "field": daily_cases.FIELD,
                 "transfer": daily_cases.TRANSFER,
                 "extended": daily_cases.EXTENDED,
                 "full": ARCHIVE + daily_cases.NAMES + daily_cases.CHALLENGE + daily_cases.TRANSFER + daily_cases.EXTENDED,
                 "named": ("soc", "evidence", "ledger", "rotation", "selection", "audit"),
                 "unseen": daily_cases.UNSEEN,
                 "workflow": daily_cases.UNSEEN + daily_cases.TRACES,
                 "fresh": daily_cases.FRESH,
                 "validation": daily_cases.VALIDATION,
                 "evaluation": daily_cases.EVALUATION,
                 "practice": daily_cases.PRACTICE,
                 "followup": daily_cases.FOLLOWUP,
                 "field-check": daily_cases.FIELD_CHECK,
                 "transfer-check": daily_cases.TRANSFER_CHECK,
                 "event-logs": daily_cases.EVENT_LOGS,
                 "line-logs": daily_cases.LINE_LOGS,
                 "source-data": daily_cases.SOURCE_DATA,
                 "source-check": daily_cases.SOURCE_CHECK,
                 "source-transfer": daily_cases.SOURCE_TRANSFER,
                 "reconciliation": daily_cases.RECONCILIATION,
                 "data-joins": daily_cases.DATA_JOINS,
                 "short-tasks": ("lesson",)+daily_cases.SHORT_TASKS,
                 "workloads": daily_cases.WORKLOADS,
                 "edit-transfer": daily_cases.EDIT_TRANSFER,
                 "handoff": daily_cases.HANDOFFS+("sampling_lesson",),
                 "briefs": ("lesson",)+daily_cases.SHORT_BRIEFS,
                 "edit-holdout": daily_cases.EDIT_HOLDOUT,
                 "edit-layers": daily_cases.EDIT_LAYERS,
                 "edit-rollout": daily_cases.EDIT_ROLLOUT,
                 "edit-confirm": daily_cases.EDIT_CONFIRM,
                 "edit-focus": ("project_rename","refactor")+daily_cases.EDIT_TRANSFER,
                 "requests": daily_cases.REQUESTS[:len(daily_cases.WEB_TASKS)],
                 "requests-test": daily_cases.REQUESTS[len(daily_cases.WEB_TASKS):],
                 "web-files": daily_cases.WEB_TASKS,
                 "catalog": ("refactor", "codec", "migration") + ARCHIVE,
                 "projects": daily_cases.PROJECTS,
                 "static-check": ("codec",) + ARCHIVE[::-1] + ("calibration", "seminar") + daily_cases.FIELD,
                 "all": ARCHIVE + daily_cases.NAMES + daily_cases.CHALLENGE}[args.suite]
        initial=args.start_round-1
        for rep in range(initial,initial+args.rounds):
            e.RUNS = root / str(rep + 1)
            for i, case in enumerate(cases):
                spec = archived(e, case) if case in ARCHIVE else daily(case)
                for arm in (arms if (rep + i) % 2 == 0 else arms[::-1]):
                    trial_spec = spec
                    if arm == "longfiles":
                        prefix = "trial-" + hashlib.sha256((seed+case).encode()).hexdigest()[:8] + "-"
                        trial_spec = daily(case,prefix)
                    print("start", rep + 1, case, arm, flush=True)
                    row = measure(e, trial_spec, case, arm, e.RUNS, key, args.timeout, versions.get(arm),
                                  title_baseline=title_baseline,resume_scope=args.resume_scope)
                    if arm in versions:
                        row["rules_sha256"] = hashlib.sha256(versions[arm]).hexdigest()
                        if title_baseline:
                            row["runtime_policy"] = "fallback"
                    row["round"] = rep + 1
                    with dest.open("a", encoding="utf8") as f:
                        f.write(json.dumps(row) + "\n")
                    print(json.dumps(row), flush=True)
        print(json.dumps(summarize([json.loads(line) for line in dest.read_text(encoding="utf8").splitlines()])))


if __name__ == "__main__":
    main()
