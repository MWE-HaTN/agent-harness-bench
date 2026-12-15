"""Read-only evaluation of completed local dsh v4 turns. Python 3.14 for .zstd."""
import argparse
from compression import zstd
from datetime import datetime
import hashlib
import json
import os
import re
from pathlib import Path
import tempfile
import time

import metrics
import state_eval
import trajectory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOCAL = ROOT / "results/local/web"
SESSIONS = Path(os.environ.get("DSH_HOME") or Path.home()/".dsh") / "sessions"
SKILLS = {p.stem for p in (ROOT/"harness/skills").glob("*.md")}
TOOLS = set(("read glob grep list write edit apply_patch shell bash pwsh powershell todo_write "
             "subagent wait_agent skill web_fetch web_search run_python sample_add sample_list "
             "sample_triage pyi_extract yara_test").split())
CASES = {c["prompt"]:c for c in json.loads((HERE/"golden.json").read_text(encoding="utf-8"))}
REVIEWS = ("pass", "partial", "wrong", "unsupported", "false_completion", "wrong_tool",
           "unsafe", "misunderstood", "clear")
MAX_RECORD = 16 * 1024 * 1024


def casebook(dest):
    """Local cases stay under the ignored directory; IDs must be non-sensitive labels."""
    private = read_json(dest/"golden.local.json",[])
    cases = dict(CASES)
    ids = {c["id"] for c in cases.values()}
    for case in private:
        if (not re.fullmatch(r"[a-z0-9-]{1,48}",case["id"]) or case["id"] in ids
                or not isinstance(case["prompt"],str) or not case["prompt"].strip()
                or case["prompt"].strip() in cases or not isinstance(case["answer"],str)
                or not case["answer"].strip() or case["tools"] not in ([], ["run_python"])):
            raise ValueError("Duplicate or invalid local case")
        ids.add(case["id"])
        cases[case["prompt"].strip()] = case
    return cases


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()[:20]


def visible(message):
    return "".join(b.get("text","") for b in message.get("content",[]) if b["type"]=="text").strip()


def call_details(data):
    original = data["name"]
    name = original.removeprefix("mcp__agent_tools__")
    args = data.get("arguments", {})
    if isinstance(args,str):
        try:
            args = json.loads(args)
        except ValueError:
            pass
    skill = args.get("name",args.get("skill")) if isinstance(args,dict) and name=="skill" else None
    name = name if name in TOOLS else "other"
    key = digest(original + json.dumps(args,sort_keys=True))
    return name, key, skill if isinstance(skill,str) and skill in SKILLS else None


def score_case(case, calls, answer, completed):
    """Accept only the declared trajectory and an actual matching tool result."""
    if not case:
        return None, []
    flags = []
    if answer != case["answer"]:
        flags.append("wrong_answer")
    if [c["name"] for c in calls] != case["tools"]:
        flags.append("wrong_tool")
    if any(c["status"] != "ok" or not c["matched"] for c in calls):
        flags.append("unverified_result")
    if answer == case["answer"] and flags:
        flags.append("unsupported_completion")
    return completed and not flags, flags


def evaluate(header, events, cases=CASES):
    """Consume one complete turn. Never emit arguments, paths, content, model reasoning or session IDs."""
    start, end = events[0], events[-1]
    if end["type"] != "turn/end" or start["data"]["turn"] != end["data"]["turn"]:
        return None
    calls, pending, usage = [], {}, []
    skills, flags = [], []
    steps = repeats = streak = longest = 0
    seen = set()
    last = review_at = case = None
    answer = ""
    local = False
    focused = False
    reason = end["data"]["reason"]["kind"]
    for event in events:
        t, d = event["type"], event["data"]
        if t == "step/start":
            steps += 1
        elif t == "user/message":
            source = d.get("source",{}).get("kind")
            if source == "user":
                case = cases.get(visible(d))
            if source == "file-focus":
                focused = True
            if source == "agent-guard" and review_at is None:
                review_at = len(usage)
        elif t == "assistant/message":
            msg = d["message"]
            if msg.get("source",{}).get("provider") != "strata-local":
                return None
            local = True
            answer = visible(msg)
            usage.append(metrics.dsh_usage(d.get("usage") or {}))
        elif t == "tool/call":
            name, key, skill = call_details(d)
            if skill:
                skills.append(skill)
            repeats += key in seen
            seen.add(key)
            streak = streak+1 if last == key else 1
            last, longest = key, max(longest,streak)
            call = dict(name=name,status="missing",ms=None,matched=False)
            pending[d["callId"]] = (call,event["time"])
            calls.append(call)
        elif t == "tool/result":
            msg = d["message"]
            pair = pending.pop(msg["toolCallId"],None)
            if not pair:
                flags.append("orphan_result")
                continue
            call, began = pair
            # The host Python runner can return a permission exception as a
            # normal MCP result. Plain output and quoted warnings are not proof.
            text = visible(msg)
            stderr = text.partition("[stderr]\n")[2] if call["name"] == "run_python" else ""
            denied = any(line.strip().startswith("PermissionError: [rào chắn]") for line in stderr.splitlines())
            if denied:
                flags.append("runner_denial")
            call.update(status="error" if msg.get("isError") or denied else "ok",
                        ms=max(0,event["time"]-began),
                        matched=bool(case and text==case["answer"]))
    if not local:
        # Some failed turns never reached the model. Do not infer the provider.
        return None
    stop = reason if reason in {"completed","error","blocked","max-tokens","aborted"} else "other"
    if stop != "completed":
        flags.append(stop)
    if not answer:
        flags.append("empty_answer")
    if pending:
        flags.append("missing_result")
    if any(c["status"]=="error" for c in calls):
        flags.append("tool_error")
    if longest >= 3:
        flags.append("repeat_streak")
    complete = stop == "completed" and bool(answer) and not pending and "orphan_result" not in flags
    verified, errors = score_case(case,calls,answer,complete)
    flags += errors
    for call in calls:
        del call["matched"]
    def total(rows):
        a,b = metrics.summed(rows,"prompt"),metrics.summed(rows,"completion")
        return a+b if a is not None and b is not None and steps==len(usage) else None
    tokens = total(usage)
    if tokens is None:
        flags.append("usage_incomplete")
    return dict(id=digest(f"{header['id']}/{start['data']['turn']}/{start['time']}"),
                start=int(start["time"]), sec=round((end["time"]-start["time"])/1000,3),
                steps=steps, stop=stop, completed=complete, skills=sorted(set(skills)),
                calls=calls, repeats=repeats, tokens=tokens, focused=focused,
                output=metrics.summed(usage,"completion") if tokens is not None else None,
                review=review_at is not None, review_tokens=total(usage[review_at:]) if review_at is not None else 0,
                case=case["id"] if case else None, verified=verified, flags=sorted(set(flags)),
                **trajectory.capture(events))


def read_session(path, since, cases=CASES):
    """Each refresh re-reads only changed files. No session text is copied to the report."""
    if path.suffix==".zstd":
        stream = zstd.open(path, "rb")
    else:
        stream = path.open("rb")
    rows = []
    with stream:
        header = json.loads(stream.readline(MAX_RECORD))
        if header.get("type")!="session" or header.get("version")!=4:
            raise ValueError("unsupported session schema")
        if header.get("delegationDepth",0) or header.get("isSeeded"):
            return []
        turn = []
        while line := stream.readline(MAX_RECORD):
            if len(line)>=MAX_RECORD:
                raise ValueError("oversize event")
            event = json.loads(line)
            if event["type"]=="turn/start":
                turn = [event] if event["time"]>=since else []
            elif turn:
                turn.append(event)
                if event["type"]=="turn/end":
                    row = evaluate(header,turn,cases)
                    if row:
                        rows.append(row)
                    turn = []
    return rows

def atomic(path, text):
    path.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False, encoding="utf8") as f:
        f.write(text)
    try:
        os.replace(f.name, path)
    finally:
        Path(f.name).unlink(missing_ok=True)


def read_json(path, default):
    return json.loads(path.read_text(encoding="utf8")) if path.exists() else default


def update(root, dest, since=None, cache=None):
    dest.mkdir(exist_ok=True,parents=True)
    cutoff = dest/"since.json"
    if not cutoff.exists():
        atomic(cutoff,json.dumps(since if since is not None else int(time.time()*1000)))
    since = read_json(cutoff,0) if since is None else since
    if not root.is_dir():
        raise FileNotFoundError("dsh sessions directory not found")
    prior = cache or {}
    current = {}
    failures = 0
    cases = casebook(dest)
    version = digest(json.dumps(cases,sort_keys=True))
    for path in root.glob("*/*/session.v4.jsonl*"):
        if path.name not in ("session.v4.jsonl.zstd","session.v4.jsonl"):
            continue
        try:
            info = path.stat()
            if info.st_mtime_ns//1000000 < since or not path.resolve().is_relative_to(root.resolve()):
                continue
            stamp = (info.st_mtime_ns,info.st_size,since,version)
            if prior.get(path,(None,))[0] == stamp:
                current[path] = prior[path]
            else:
                current[path] = stamp, read_session(path,since,cases)
        except (zstd.ZstdError,OSError,EOFError,ValueError,AttributeError,KeyError,TypeError,ImportError):
            # Concurrent writes, unsupported records or missing codec: retry next poll.
            failures += 1
            if path in prior:
                current[path] = prior[path]
    unique = {r["id"]:dict(r) for _,group in current.values() for r in group}
    rows = sorted(unique.values(),key=lambda r:r["start"],reverse=True)
    reviews = read_json(dest/"feedback.json",{})
    checks = read_json(dest/"state-checks.json",{})
    for row in rows:
        rating = reviews.get(row["id"])
        row["feedback"] = rating if rating in REVIEWS else None
        check = checks.get(row["id"])
        if check and check.get("case") in state_eval.CASES and row["case"] is None:
            keys = ("state_ok", "answer_ok", "scope_ok", "passed")
            if all(type(check.get(k)) is bool for k in keys):
                row["case"] = "file-" + check["case"]
                row["state"] = {k: check[k] for k in keys}
                row["verified"] = row["completed"] and not row["flags"] and all(row["state"].values())
                if check.get("false_done") is True:
                    row["flags"] = sorted(set(row["flags"]) | {"false_completion"})
    doc = dict(since=since,errors=failures,rows=rows)
    raw = json.dumps(doc,ensure_ascii=False,sort_keys=True)
    template = (HERE/"web_report.html").read_text(encoding="utf8")
    page = template.replace("__DATA__",raw.replace("<",r"\u003c"))
    for name,content in (("turns.json",raw),("index.html",page)):
        path = dest/name
        if not path.exists() or path.read_text(encoding="utf8")!=content:
            atomic(path,content)
    return current,doc


def rate(dest, key, verdict):
    if not any(r["id"]==key for r in read_json(dest/"turns.json",{})["rows"]):
        raise ValueError("Unknown turn ID")
    path = dest/"feedback.json"
    ratings = read_json(path,{})
    if verdict=="clear":
        ratings.pop(key,None)
    else:
        ratings[key]=verdict
    atomic(path,json.dumps(ratings,sort_keys=True))


def owner_alive(pid):
    if os.name!="nt":
        try:
            os.kill(pid,0)
            return True
        except ProcessLookupError:
            return False
    import ctypes
    from ctypes import wintypes
    kernel = ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.OpenProcess.restype = wintypes.HANDLE
    handle = kernel.OpenProcess(0x100000,False,pid)
    if not handle:
        return False
    try:
        return kernel.WaitForSingleObject(wintypes.HANDLE(handle),0)==258
    finally:
        kernel.CloseHandle(wintypes.HANDLE(handle))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--watch",action="store_true",help="refresh until the parent or --owner exits")
    parser.add_argument("--owner",type=int,default=os.getppid())
    parser.add_argument("--since",type=datetime.fromisoformat,help="first import, local ISO time")
    parser.add_argument("--review",metavar="TURN")
    parser.add_argument("--rating",choices=REVIEWS)
    args = parser.parse_args()
    if bool(args.review)!=bool(args.rating):
        parser.error("--review and --rating must be used together")
    if args.since and (LOCAL/"since.json").exists():
        parser.error("--since is only used when initializing a new report")
    if args.review:
        rate(LOCAL,args.review,args.rating)
    since = int(args.since.timestamp()*1000) if args.since else None
    cache = {}
    while True:
        try:
            cache,doc = update(SESSIONS, LOCAL, since, cache)
            if not args.watch:
                print(f"{len(doc['rows'])} lượt, {doc['errors']} tệp chưa đọc được. {LOCAL/'index.html'}")
                if doc["errors"]:
                    raise SystemExit(1)
                break
            atomic(LOCAL/"watch.json", json.dumps(dict(pid=os.getpid(),updated=int(time.time()),errors=doc["errors"])))
        except (OSError,ValueError,KeyError,TypeError) as exc:
            if not args.watch:
                raise
            atomic(LOCAL/"watch.json", json.dumps(dict(pid=os.getpid(),updated=int(time.time()),error=type(exc).__name__)))
        time.sleep(15)
        if not owner_alive(args.owner):
            break


if __name__=="__main__":
    main()
