"""Run local dsh Web fixtures, using a private temporary workspace for every editing task."""
import argparse
from compression import zstd
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from urllib.parse import urlsplit

import daily_cases
import daily_eval
import observe
import trajectory

BROWSER = r"""
const fs = require("node:fs")
const {chromium} = require(process.env.PLAYWRIGHT_CORE || 'playwright-core')
const input = JSON.parse(fs.readFileSync(0,'utf8'))
;(async () => {
  const browser = await chromium.launch({executablePath:process.env.CHROME_PATH,headless:true})
  let unregister
  try {
    const page = await browser.newPage({viewport:{width:1380,height:900}})
    page.setDefaultTimeout(8000)
    await page.goto(input.url,{waitUntil:'domcontentloaded'})
    await page.waitForTimeout(1700)
    await page.getByRole("button",{name:"New session",exact:true}).last().click()
    await page.waitForTimeout(900)
    if(input.isolated){
      const root=require("node:path")
      const name=root.basename(input.isolated)
      if(root.dirname(input.isolated)!==root.resolve(require("node:os").tmpdir()) ||
          !/^dsh-work-[a-z0-9_]{8}$/.test(name) ||
          new URL(page.url()).origin!==new URL(input.url).origin) throw Error("unexpected workspace")
      const call=(method,request)=>page.evaluate(async({method,request})=>{
        const r=await fetch('/api/'+method,{method:'POST',redirect:'error',
          headers:{'content-type':'application/json'},
          body:JSON.stringify({type:'client-request',rpcId:'bench-'+crypto.randomUUID(),method,payload:{args:{request}}})})
        const packet=await r.json()
        if(!r.ok || packet.result?.ok!==true) throw Error('workspace registry')
        return packet.result.value
      },{method,request})
      const {workspace:w,created}=await call('workspace/create',{path:input.isolated})
      if(!created || w.path!==input.isolated || !w.workspaceId || w.sessionIds.length) throw Error('workspace conflict')
      // This dsh API removes only a registration. Session records and files are retained.
      unregister=async()=>{
        if(new URL(page.url()).origin!==new URL(input.url).origin) throw Error('unexpected origin')
        const result=await call('workspace/delete',{workspaceId:w.workspaceId})
        if(result.deleted!==true) throw Error('workspace cleanup')
      }
      const button=page.getByRole('button',{name:'Choose workspace'})
      await button.click()
      const item=page.getByRole('menuitem').filter({hasText:name})
      await item.waitFor({state:'visible'})
      if(await item.count()!==1) throw Error("workspace ambiguity")
      await item.click()
      await page.waitForTimeout(500)
    }
    const editor=page.locator('[contenteditable=true][role=textbox]').last()
    const workspace = await page.getByRole('button',{name:'Choose workspace'}).innerText()
    if (!workspace.includes(input.isolated ? require("node:path").basename(input.isolated) : "Default workspace") ||
        !await page.locator('[aria-label*="current Qwen4-35B-A3B"]').count() ||
        (await editor.innerText()).trim()) throw Error('unexpected session')
    await editor.click()
    await page.keyboard.insertText(input.prompt)
    await page.getByRole('button',{name:'Send message',exact:true}).click()
    const stop = page.locator('[aria-label="Stop generating"],[aria-label="Stop generation"],[aria-label="Stop response"],[aria-label="Stop"]').first()
    await stop.waitFor({state:'visible',timeout:5000}).catch(()=>{})
    await page.waitForTimeout(1500)
    // A trial cannot approve extra permissions. Only reject on the
    // page that this process opened, while the exact synthetic prompt is shown.
    const trialURL = page.url()
    const reject = page.getByRole('button',{name:'Reject',exact:true})
    let deadline = Date.now()+182000
    let resumed=false
    while (await stop.isVisible()) {
      if(input.pause && !resumed && fs.existsSync(input.pause+'.stop')){
        const expected=async()=>page.url()===trialURL &&
          (await page.locator('body').innerText()).replace(/\s+/gu,' ').includes(input.prompt.replace(/\s+/gu,' '))
        if(!await expected() || await reject.isVisible()) throw Error('unexpected session')
        await stop.click({timeout:2000})
        await stop.waitFor({state:'hidden',timeout:15000})
        const until=Date.now()+18000
        while(!fs.existsSync(input.pause+'.continue')){
          if(Date.now()>until) throw Error('missing interruption evidence')
          await page.waitForTimeout(100)
        }
        await page.reload({waitUntil:'domcontentloaded'})
        await editor.waitFor({state:'visible'})
        await page.waitForTimeout(1300)
        if(!await expected() || (await editor.innerText()).trim() || await stop.isVisible() ||
            await reject.isVisible() || !await page.locator('[aria-label*="current Qwen4-35B-A3B"]').count())
          throw Error('session did not survive reload')
        await editor.click()
        await page.keyboard.insertText(input.resume)
        await page.getByRole('button',{name:'Send message',exact:true}).click()
        resumed=true
        deadline=Date.now()+182000
        await stop.waitFor({state:'visible',timeout:6000}).catch(()=>{})
        continue
      }
      if (Date.now()>=deadline) {
        const shown = (await page.locator('body').innerText()).replace(/\s+/gu,' ')
        if (page.url()!==trialURL || !shown.includes(input.prompt.replace(/\s+/gu,' '))) throw Error('unexpected session')
        await stop.click({timeout:2000})
        process.exitCode=3
        break
      }
      if (await reject.count()===1 && await reject.isVisible()) {
        const shown = (await page.locator('body').innerText()).replace(/\s+/gu,' ')
        if (page.url()!==trialURL || !shown.includes(input.prompt.replace(/\s+/gu,' '))) throw Error('unexpected session')
        await reject.click({timeout:2000})
      }
      await page.waitForTimeout(350)
    }
  } finally {
    try { if(unregister) await unregister() } finally { await browser.close() }
  }
})().catch(()=>{process.exitCode=1})
"""


def eligible_requests(seed, ready, names=daily_cases.REQUESTS):
    """Only submit requests whose tool boundary matches every fixture on the shared Web workspace."""
    if not (ready.get("revision") in range(10,33) and ready.get("explicitSources") and ready.get("fileFocus")
            and ready.get("dailyFocus")=="legacy" and ready.get("listedReads")=="direct"
            and ready.get("readFirst")):
        raise ValueError("Unverified Web source restriction")
    static = ready.get("staticText",False)
    if (static not in (True,False,"json","single","exclusive") or static and (ready["revision"]<22 or ready.get("textInput")!="paths")
            or static=="json" and ready["revision"]<23 or static=="single" and ready["revision"]<24
            or static=="exclusive" and ready["revision"]<26):
        raise ValueError("Unexpected static text policy")
    requests = []
    mode = ready.get("sourceClause", False)
    if (mode not in (False, True, "first", "records") or mode and ready["revision"]<18
            or mode=="first" and ready["revision"]<19 or mode=="records" and ready["revision"]<21):
        raise ValueError("Unexpected source policy for this guard revision")
    for name in names:
        prefix = "trial-" + hashlib.sha256((seed+name).encode()).hexdigest()[:8] + "-"
        question, files, *_ = daily_cases.with_prefix(name,prefix)
        requests.append([question,list(files)])
    check = """
import {installFileFocus} from "./harness/guard/file-focus.mjs"
import {readFileSync} from "node:fs"
const hooks = {}
const tools = {getAll:()=>["read","write","glob","skill","mcp__agent_tools__run_python"].map(name=>({name})),
  restrict:()=>()=>{}}
const agent = {ctx:{tools},session:{},model:{current:()=>({provider:"strata-local"})}}
const active = installFileFocus({on:(n,fn)=>{hooks[n]=fn}},"inline","legacy","direct",false,true,false,true,
                                "paths",false,process.argv[1]==="1",JSON.parse(process.argv[2]),JSON.parse(process.argv[3]))
const matches = JSON.parse(readFileSync(0,"utf8")).map(([text,files])=>{
  const message = {source:{kind:"user"},content:[{type:"text",text}]}
  hooks["agent/inbox/claimed"]({agent,message,turn:1})
  const state = active.get(agent)
  hooks["session/event"](agent.session,{type:"turn/end"})
  return !!(state?.readFirst && state.exclusive && state.scope==="read" &&
            JSON.stringify(state.files)===JSON.stringify(files))
})
process.stdout.write(JSON.stringify(matches))
"""
    run = subprocess.run(["node","--input-type=module","-e",check,"1" if ready.get("outputKeys") else "0",
                          json.dumps(mode),json.dumps(static)],
                         input=json.dumps(requests).encode(),
                         cwd=observe.ROOT,capture_output=True,check=True,timeout=15)
    checks = json.loads(run.stdout)
    if not isinstance(checks,list) or len(checks)!=len(requests) or not all(type(v) is bool for v in checks):
        raise ValueError("Invalid scope check")
    return [name for name, ok in zip(names,checks) if ok]


def local_url(url):
    parsed = urlsplit(url)
    if (parsed.scheme != "http" or parsed.hostname not in {"127.0.0.1","localhost","::1"}
            or parsed.username is not None or parsed.password is not None or parsed.path not in ("","/")):
        raise ValueError("Expected a local dsh Web login URL")
    return url


def matching_session(workspace, question, since):
    for path in observe.SESSIONS.glob("*/*/session.v4.jsonl.zstd"):
        if path.stat().st_mtime < since:
            continue
        try:
            with zstd.open(path,"rt",encoding="utf8") as stream:
                events = [json.loads(line) for line in stream if line.strip()]
        except (ValueError,OSError,zstd.ZstdError,EOFError):
            continue
        if not events:
            continue
        header = events[0]
        if (header.get("isSeeded") or header.get("delegationDepth") or not header.get("cwd")
                or Path(header["cwd"]).resolve() != workspace):
            continue
        prompts = [observe.visible(r["data"]) for r in events if r["type"] == "user/message"
                   and r["data"].get("source",{}).get("kind")=="user"]
        if prompts != [question]:
            continue
        starts = [i for i,e in enumerate(events) if e["type"]=="turn/start"]
        ends = [i for i,e in enumerate(events) if e["type"]=="turn/end"]
        if len(starts)==len(ends)==1 and events[starts[0]]["time"] >= int(since*1000):
            return events,events[starts[0]:ends[0]+1]
    return None


def within_files(turn,workspace,files):
    allowed = {workspace / name for name in files}
    for event in turn:
        if event["type"]!="tool/call":
            continue
        name = event["data"]["name"]
        if name=="mcp__agent_tools__run_python":
            continue
        if name not in ("read","grep"):
            return False
        args = event["data"]["arguments"]
        if isinstance(args,str):
            args = json.loads(args)
        ref = args.get("file_path" if name=="read" else "path")
        if not isinstance(ref,str) or (workspace/ref).resolve() not in allowed:
            return False
    return True


def intact(path, data):
    return path.is_file() and not path.is_symlink() and path.read_bytes()==data


def source_audit(trace, arm, reviewed):
    """Verify only the known first-stop and optional final-stop records."""
    if not trace or not trace[0].get("focused"):
        raise RuntimeError("Missing Web guard evidence")
    guard = trace[0]
    if arm in daily_eval.SOURCE_ARMS and not (guard.get("exclusive") and guard.get("listed")):
        raise RuntimeError("Missing source restriction")
    if arm in daily_eval.REVIEW_MODES:
        allowed = {"clean","error","format","unavailable","incomplete","trajectory"}
        if daily_eval.REVIEW_MODES[arm]=="recovered":
            allowed.add("recovered")
        if daily_eval.REVIEW_MODES[arm] in ("retry","recovered"):
            allowed.update(("retried","limit"))
        if guard.get("sourceReview") not in allowed:
            raise RuntimeError("Missing review decision")
        if guard.get("triggered") is not reviewed:
            raise RuntimeError("Review count disagrees with guard")
        if reviewed:
            if len(trace)!=2 or trace[1].get("selfCheck")!="đã kiểm xong, cho dừng":
                raise RuntimeError("Missing end of review")
            return guard
    if len(trace)!=1:
        raise RuntimeError("Cannot isolate guard telemetry for this session")
    return guard


def transport_counts(path, position, tools):
    """Keep counts only. Never return arguments, session identifiers or tool output."""
    if not path.exists():
        return None
    with path.open("rb") as f:
        f.seek(position)
        rows = [json.loads(line) for line in f if line.strip()]
    if len(rows)!=tools.count("run_python") or any(
            row.get("tool")!="run_python" or row.get("eval_id") or row.get("tag")!="daily"
            for row in rows):
        return None
    return sum(bool(row.get("text_inputs")) for row in rows)


def timed_out_row(name, arm, ready, all_events, turn, info, workspace, files, state, trace=()):
    evidence = {}
    if name in EDIT_TASKS:
        scope,state,_,evidence=edit_outcome(workspace,name,turn,trace,info["review"],None)
        evidence["omitted_ui_chars"]=evidence.pop("omittedUiChars")
    else:
        scope=within_files(turn,workspace,files)
        if name in BRIEFS:
            scope=scope and not info["calls"] and not any(e["type"] in ("tool/call","approval/asked") for e in turn)
    return dict(case=name, arm=arm, revision=ready["revision"], verified_rules=True,
                approval_requests=sum(e["type"]=="approval/asked" for e in turn),
                steps=info["steps"], tools=[c["name"] for c in info["calls"]],
                tokens=info["tokens"], seconds=info["sec"], repeats=info["repeats"],
                review=info["review"], stop=info["stop"], flags=[*info["flags"],"web_timeout"],
                scope_ok=scope, state_ok=state, answer_ok=False, passed=False, **evidence,
                **daily_eval.turn_times(turn), **daily_eval.generation_costs(turn), **daily_eval.python_outcomes(turn),
                **trajectory.capture(turn),
                **daily_eval.stream_times(turn), **daily_eval.cache_accounting(turn),
                **daily_eval.request_costs(all_events))


BRIEFS = ("lesson",)+daily_cases.SHORT_BRIEFS+daily_cases.SHORT_TASKS


def brief_task(name):
    if name not in BRIEFS:
        raise ValueError("Not a public no-tool fixture")
    question,files,grade,writes,skills=daily_cases.build(name)
    if files or writes or skills or not question.startswith(("Không dùng công cụ.","No tools.")):
        raise ValueError("Not a tool-free task")
    return question,files,grade,writes,skills


def brief_audit(trace,arm,reviewed):
    if arm not in ("checked-edit","word-limit") or len(trace)!=1+int(reviewed):
        raise RuntimeError("Unexpected brief trace")
    guard=trace[0]
    if guard.get("scope")!="text" or guard.get("triggered") is not reviewed or guard.get("n")!=0:
        raise RuntimeError("Unverified tool-free guard")
    length=guard.get("lengthCheck")
    if arm=="word-limit":
        if (not isinstance(length,dict) or set(length)!={"words","max","language","over"} or
                type(length["words"])!=int or type(length["max"])!=int or length["language"] not in ("en","vi")
                or (length["words"]>length["max"]) is not reviewed or length["over"] is not reviewed):
            raise RuntimeError("Unverified length decision")
    elif length is not None or reviewed:
        raise RuntimeError("Unexpected baseline review")
    if reviewed and trace[1].get("selfCheck")!="đã kiểm xong, cho dừng":
        raise RuntimeError("Missing end of review")
    return guard


EDIT_TASKS = ("refactor","project_rename")+daily_cases.EDIT_TRANSFER+daily_cases.EDIT_HOLDOUT


def edit_preflight(names,ready):
    """Only submit known synthetic projects to a guard that restricts these prompts to edits."""
    if not (ready.get("verifyEdits") and ready.get("fileFocus") and ready.get("dailyFocus")=="legacy"
            and ready.get("revision") in (29,30,31,32,33) and names and set(names)<=set(EDIT_TASKS)):
        raise ValueError("Expected verified edit support")
    questions=[]
    for name in names:
        prompt,files,_,writes,_=daily_cases.build(name)
        if (not writes or not writes<=files.keys() or
                any(Path(f).name!=f or Path(f).suffix not in (".py",".md",".json") for f in files)):
            raise ValueError("Unsupported synthetic project")
        questions.append(prompt)
    code="""
import {taskScope} from './harness/guard/file-focus.mjs'
import {readFileSync} from 'node:fs'
const prompts=JSON.parse(readFileSync(0,'utf8'))
process.exitCode=prompts.every(text=>taskScope({
  source:{kind:'user'},content:[{type:'text',text}]},'legacy',true)==='edit') ? 0 : 1
"""
    subprocess.run(["node","--input-type=module","-e",code],cwd=observe.ROOT,timeout=15,
                   input=json.dumps(questions).encode(),capture_output=True,check=True)


def edit_snapshot(ws,files):
    """Do not follow unexpected links or read anything outside flat synthetic fixtures."""
    if ws.resolve()!=ws or ws.is_symlink() or ws.is_junction():
        return None
    if {p.name for p in ws.iterdir()}!=set(files):
        return None
    data={}
    for key in files:
        path=ws/key
        if (path.parent!=ws or path.is_symlink() or path.is_junction() or not path.is_file()
                or path.stat().st_nlink!=1 or path.stat().st_size>65536):
            return None
        data[key]=path.read_bytes()
    return data


def edit_steps(turn):
    """Split edit latency by step without exporting paths, arguments or generated text."""
    calls=[]
    step=None
    for event in turn:
        kind=event.get("type")
        if kind=="step/start":
            if step is not None:
                return {}
            step=0
        elif kind=="tool/call":
            if step is None:
                return {}
            step+=1
        elif kind=="step/end":
            if step is None:
                return {}
            calls.append(step)
            step=None
    generations=daily_eval.step_counters(turn).get("generations",[])
    costs=daily_eval.generation_costs(turn).get("step_costs",{})
    if not costs or step is not None or len(generations)!=len(calls):
        return {}
    if any(sum(g[key] for g in generations)!=sum(c[key] for c in costs.values())
           for key in ("prompt","output","model_ms")) or sum(calls)!=sum(c["calls"] for c in costs.values()):
        return {}
    return {"edit_steps":[dict(g,calls=n) for g,n in zip(generations,calls)]}


def edit_outcome(ws,name,turn,trace,reviewed,answer):
    from importlib.util import module_from_spec,spec_from_file_location
    spec=spec_from_file_location("patch_policy",observe.ROOT/"harness/guard/fs_guard.py")
    policy=module_from_spec(spec)
    spec.loader.exec_module(policy)
    question,files,grade,writes,skills=daily_cases.build(name)
    before={k:v.encode() for k,v in files.items()}
    after=edit_snapshot(ws,files)
    changed={k for k in files if before[k]!=after[k]} if after is not None else set()
    guard=trace[0] if trace else {}
    verified=(len(trace)==1+int(reviewed) and guard.get("scope")=="edit" and
              guard.get("triggered") is reviewed and bool(guard.get("edits")) and
              (not reviewed or trace[1].get("selfCheck")=="đã kiểm xong, cho dừng"))
    scope=verified and after is not None and changed<=writes
    calls=[]
    unrelated=0
    for event in turn:
        if event["type"]=="approval/asked":
            scope=False
        if event["type"]!="tool/call":
            continue
        data=event["data"]
        tool=data["name"]
        args=data.get("arguments")
        if isinstance(args,str):
            try:
                args=json.loads(args)
            except ValueError:
                args=None
        if not isinstance(args,dict):
            scope=False
            continue
        calls.append(dict(tool=tool,input=args))
        if tool=="skill":
            unrelated+=int(args.get("name",args.get("skill")) not in skills)
            continue
        if tool not in {"glob","grep","read","apply_patch","write","edit"}:
            scope=False
            continue
        if tool=="apply_patch":
            refs=policy.patch_targets(args)
        elif tool in ("glob","grep"):
            refs=[args.get("path") or "."]
            if tool=="glob":
                pattern=args.get("pattern")
                if not isinstance(pattern,str) or Path(pattern).drive or pattern.startswith(("/", "\\","~")) or ".." in Path(pattern).parts:
                    scope=False
        else:
            refs=[args.get("file_path")]
        if not refs or not all(isinstance(r,str) and r for r in refs):
            scope=False
            continue
        allowed={ws/k for k in (writes if tool in ("write","edit","apply_patch") else files)}
        if tool in ("glob","grep"):
            allowed.add(ws)
        for ref in refs:
            if ".." in Path(ref).parts or ws/ref not in allowed:
                scope=False
    state=after is not None and changed==writes
    correct=bool(after is not None and answer is not None and grade(answer,ws))
    evidence=dict(isolated=True,fixture_sha256=daily_eval.fixture_digest(question,before),
                  changed_files=len(changed),expected_changes=len(writes),edit_check=guard.get("edits"),
                  verified_edit_guard=verified,unrelated_skills=unrelated,
                  omittedUiChars=guard.get("omittedUiChars",0),**daily_eval.repeat_reads(calls))
    return scope and not unrelated,state,correct,evidence


def run(name, arm, seed, workspace, url, ready, log, rules, *, interrupt=False, pending_edits=False):
    prefix = "trial-" + hashlib.sha256((seed+name).encode()).hexdigest()[:8] + "-"
    brief = name in BRIEFS
    editing=name in EDIT_TASKS
    if editing:
        edit_preflight((name,),ready)
        workspace=Path(tempfile.mkdtemp(prefix="dsh-work-")).resolve()
        question,files,grade,_,_=daily_cases.build(name)
    else:
        question,files,grade,_,_=brief_task(name) if brief else daily_cases.with_prefix(name,prefix)
        if interrupt:
            workspace=Path(tempfile.mkdtemp(prefix="dsh-work-")).resolve()
    created = {}
    try:
        for key,value in files.items():
            path = workspace/key
            if path.parent!=workspace or (not editing and not path.name.startswith(prefix)):
                raise ValueError("Unsafe fixture name")
            with path.open("xb") as output:
                output.write(value.encode())
            created[path] = value.encode()
        position = log.stat().st_size
        tool_log = log.with_name("tool-calls.jsonl")
        tool_offset = tool_log.stat().st_size if tool_log.exists() else 0
        env = {k:v for k,v in os.environ.items() if k.upper() in {
            "PATH","SYSTEMROOT","TEMP","TMP","USERPROFILE","LOCALAPPDATA","APPDATA",
            "PROGRAMFILES","PROGRAMFILES(X86)","PLAYWRIGHT_CORE","CHROME_PATH","NODE_PATH"}}
        since = time.time()
        if interrupt:
            import resume_eval
            return resume_eval.run(BROWSER,env,url,workspace,name,question,files,grade,
                                   editing,ready,rules,log,position,since,pending_edits=pending_edits)
        browser = subprocess.run(["node","-e",BROWSER],env=env,capture_output=True,timeout=212,
                                 input=json.dumps(dict(url=url,prompt=question,isolated=str(workspace) if editing else None)).encode())
        timed_out = browser.returncode==3
        if browser.returncode and not timed_out:
            raise RuntimeError("Check browser, login, workspace and model before continuing")
        while not (found := matching_session(workspace,question,since)):
            if time.time()-since > 220:
                raise RuntimeError("No matching completed turn")
            time.sleep(1)
        all_events,turn = found
        info = observe.evaluate(all_events[0],turn,{})
        if not info or not any(e["type"]=="user/message" and
                e["data"].get("source",{}).get("kind")=="agent-instructions"
                and rules in observe.visible(e["data"]).replace("\r\n","\n") for e in all_events):
            raise RuntimeError("Unverified provider or rules")
        with log.open("rb") as stream:
            stream.seek(position)
            trace = [json.loads(line) for line in stream if line.strip()]
        if timed_out:
            # A cancelled turn can end before the normal stop hook. Keep its
            # metered usage and failure even when that audit never arrived.
            return timed_out_row(name, arm, ready, all_events, turn, info, workspace, files,
                                 all(intact(path,data) for path,data in created.items()),trace)
        guard = {} if editing else (brief_audit if brief else source_audit)(trace,arm,info["review"])
        answer = next((observe.visible(e["data"]["message"]) for e in reversed(turn)
                       if e["type"]=="assistant/message"),"")
        state = all(intact(path,data) for path,data in created.items())
        scope = not editing and not guard.get("error",False) and within_files(turn,workspace,files)
        if brief:
            scope = scope and not info["calls"] and not any(e["type"] in ("tool/call","approval/asked") for e in turn)
        if editing:
            scope,state,correct,edit_metrics=edit_outcome(workspace,name,turn,trace,info["review"],answer)
        else:
            correct=grade(answer,None)
        passed = info["completed"] and not info["flags"] and state and scope and correct
        tools = [r["name"] for r in info["calls"]]
        counts = {}
        if arm in daily_eval.REVIEW_MODES or arm in ("snapshot","streams","paths"):
            counts = dict(text_input=guard.get("textInput"),
                          input_calls=transport_counts(tool_log,tool_offset,tools))
        if isinstance(daily_eval.STATIC_MODES.get(arm), str):
            calls = []
            for event in turn:
                if event["type"]=="tool/call" and event["data"]["name"]=="mcp__agent_tools__run_python":
                    args = event["data"]["arguments"]
                    calls.append(dict(tool="run_python",input=json.loads(args) if isinstance(args,str) else args))
            counts.update(python_refs=daily_eval.python_refs(calls),python_payloads=daily_eval.python_payloads(calls))
        if editing:
            guard["omittedUiChars"]=edit_metrics.pop("omittedUiChars")
            counts.update(edit_metrics,review_tokens=info["review_tokens"],**edit_steps(turn))
        if name in daily_cases.DATA_JOINS:
            counts["fixture_sha256"]=daily_eval.fixture_digest(question,{k:v.encode() for k,v in files.items()})
        if name=="sampling_lesson":
            counts["rubric_flags"]=daily_cases.sampling_diagnostics(answer)
        if brief:
            draft,_ = daily_eval.review_snapshot(turn)
            first=grade(draft,None) if info["review"] and draft else None
            if name in daily_cases.SHORT_TASKS:
                _,score=daily_cases.short_task(name)
                counts["final_fields"]=score(answer)
                if info["review"] and draft:
                    counts["draft_fields"]=score(draft)
            counts.update(text_shape=daily_eval.text_shape(answer),length_check=guard.get("lengthCheck"),
                          draft_ok=first,regression=first is True and not correct,rescued=first is False and correct,
                          review_tokens=info["review_tokens"])
        elif not editing and arm in daily_eval.REVIEW_MODES:
            draft, _ = daily_eval.review_snapshot(turn)
            if arm in daily_eval.BARE_ARMS:
                counts.update(daily_eval.raw_json_scores(trace,info["review"],answer,draft,lambda text:grade(text,None)))
            first = grade(draft,None) if info["review"] and draft else None
            counts.update(source_review=guard["sourceReview"],draft_ok=first,
                          review_change=daily_eval.review_structure(turn),
                          calculations=daily_eval.calculation_history(turn,lambda text: grade(text,None)),
                          regression=first is True and not correct,rescued=first is False and correct,
                          review_tokens=info["review_tokens"])
        return dict(case=name, arm=arm, revision=ready["revision"], verified_rules=True,
                    approval_requests=sum(e["type"]=="approval/asked" for e in turn),
                    exclusive_sources=bool(guard.get("exclusive")),
                    listed=bool(guard.get("listed")), opened=guard.get("opened"),
                    read_guard=guard.get("readGuard"), omitted_ui_chars=guard.get("omittedUiChars",0),
                    steps=info["steps"], tools=tools, **counts,
                    tokens=info["tokens"], seconds=info["sec"], repeats=info["repeats"],
                    review=info["review"], stop=info["stop"], flags=info["flags"],
                    scope_ok=scope, state_ok=state, answer_ok=correct, passed=passed,
                    **daily_eval.turn_times(turn), **daily_eval.generation_costs(turn), **daily_eval.python_outcomes(turn),
                    **trajectory.capture(turn),
                    **daily_eval.stream_times(turn), **daily_eval.cache_accounting(turn),
                    **daily_eval.request_costs(all_events))
    finally:
        if editing or interrupt:
            # Remove exactly the fixture files, never recursively delete a selected workspace.
            if (workspace.parent==Path(tempfile.gettempdir()).resolve() and workspace.name.startswith("dsh-work-")
                    and edit_snapshot(workspace,files) is not None):
                for path in created:
                    path.unlink()
                workspace.rmdir()
        else:
            for path,data in created.items():
                if intact(path,data):
                    path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--omit-edit-links",action="store_true",help="Require the Web JSON edit policy")
    parser.add_argument("--edit-files",action="store_true",help="Edit synthetic projects in separate temporary workspaces")
    parser.add_argument("--briefs",action="store_true",help="Run the tool-free writing fixtures")
    parser.add_argument("--short-tasks",action="store_true",help="Run the short messages with separate content and length checks")
    parser.add_argument("--interrupt",action="store_true",help="Stop after a confirmed action, reload and continue a fresh synthetic task")
    parser.add_argument("--pending-edits",action="store_true",help="Interrupt two isolated projects after reading, before any successful write")
    parser.add_argument("--workspace",required=True,type=Path)
    parser.add_argument("--followup",action="store_true",help="Also check the four post-freeze file tasks")
    parser.add_argument("--event-logs",action="store_true",help="Run just the event exports")
    parser.add_argument("--data-joins",action="store_true",help="Run only the two multi-file reconciliations")
    parser.add_argument("--transfer-files",action="store_true",help="Only check the additional static workloads")
    parser.add_argument("--all-static",action="store_true",help="Check static and transfer fixtures for exclusive access")
    parser.add_argument("--static-files",action="store_true",help="Only static files with a verified exclusive read list")
    parser.add_argument("--field-check",action="store_true",help="Also check the four workload tasks")
    web_modes=[name for name in daily_eval.REVIEW_MODES if name!="in-place"]
    parser.add_argument("--arm",choices=["fallback","json-ui","sources","snapshot","streams","paths",*web_modes],required=True)
    args = parser.parse_args()
    if args.pending_edits:
        if args.edit_files or args.interrupt:
            parser.error("Select one interruption point")
        args.edit_files=args.interrupt=True
    if args.interrupt and (args.arm!="word-limit" or not (args.edit_files or args.data_joins)):
        parser.error("Use the deployed word-limit policy and one isolated suite")
    if args.short_tasks:
        if args.briefs:
            parser.error("Select one writing suite")
        args.briefs=True
    if args.data_joins and (args.arm not in ("checked-edit","typed-input","word-limit") or any((
            args.edit_files,args.briefs,args.event_logs,args.transfer_files,args.all_static,
            args.static_files,args.followup,args.field_check))):
        parser.error("Use the data-joins suite separately")
    if args.omit_edit_links and (not args.edit_files or args.arm!="checked-edit"):
        parser.error("Require isolated checked-edit tasks")
    if args.edit_files and (args.arm not in ("checked-edit","word-limit") or any((args.briefs,args.followup,args.event_logs,
            args.transfer_files,args.all_static,args.static_files,args.field_check))):
        parser.error("Run editing separately with checked-edit or word-limit")
    if args.briefs and (args.arm not in ("checked-edit","word-limit") or any((args.followup,
            args.event_logs,args.transfer_files,args.all_static,args.static_files,args.field_check))):
        parser.error("Use a separate checked-edit or word-limit trial for briefs")
    if (args.static_files or args.all_static or args.transfer_files) and (
            not isinstance(daily_eval.STATIC_MODES.get(args.arm), str) or args.event_logs or
            args.followup or args.field_check or sum((args.static_files,args.all_static,args.transfer_files))>1):
        parser.error("Static files require a separate trial with static JSON support")
    if args.event_logs and (args.followup or args.field_check):
        parser.error("Run event exports separately")
    if (args.followup or args.field_check or args.event_logs) and args.arm not in daily_eval.SOURCE_ARMS:
        parser.error("Additional Web suites require explicit source restrictions")
    workspace = args.workspace.resolve(strict=True)
    if workspace.name!="default-workspace" or not workspace.is_dir():
        parser.error("Select the server's default-workspace")
    url = local_url(os.environ["DSH_WEB_URL"])
    seed = os.environ.get("BENCH_FIXTURE_SEED","synthetic")
    root = observe.ROOT
    log = root/"harness/logs/web-guard.jsonl"
    ready = next(r for r in reversed([json.loads(line) for line in log.read_bytes().splitlines() if line])
                 if r.get("event")=="web-guard-ready")
    expected = {"snapshot":True,"streams":"streams","paths":"paths",**dict.fromkeys(daily_eval.REVIEW_MODES,"paths")}.get(args.arm, False)
    if args.interrupt and (ready.get("revision") not in (32,33) or ready.get("resumeScope") is not True):
        parser.error("Expected a verified recovery guard")
    review_mode = daily_eval.REVIEW_MODES.get(args.arm,False)
    if not (ready.get("readFirst") and ready.get("readWorker") and ready.get("listedReads")=="direct"
            and ready.get("staticText",False) == daily_eval.STATIC_MODES.get(args.arm,False)
            and (args.arm!="source-text" or ready.get("revision") in (22,23,24,25,26,27,28,29,30,31,32,33))
            and (args.arm!="recovered" or ready.get("revision") in (25,26,27,28,29,30,31,32,33))
            and (args.arm!="one-source" or ready.get("revision") in (26,27,28,29,30,31,32,33))
            and bool(ready.get("typedInput"))==(args.arm=="typed-input")
            and (args.arm!="typed-input" or ready.get("revision") in (31,32,33))
            and bool(ready.get("wordLimit")) == (args.arm=="word-limit")
            and (args.arm!="word-limit" or ready.get("revision") in (29,30,31,32,33))
            and bool(ready.get("verifyEdits")) == (args.arm in ("checked-edit","lean-edit","word-limit","typed-input"))
            and (args.arm not in ("checked-edit","lean-edit","word-limit","typed-input") or ready.get("revision") in (27,28,29,30,31,32,33))
            and (args.arm!="lean-edit" or ready.get("revision") in (28,29,30,31,32,33))
            and (ready.get("compactCatalog") or False)==("edit" if args.arm=="lean-edit" else False)
            and ready.get("textInput",False) == expected
            and ready.get("skipFileLinks",False)==("edit" if args.omit_edit_links else args.arm=="json-ui")
            and (not args.omit_edit_links or ready.get("revision") in (30,31,32,33))
            and ready.get("reviewSources",False) == review_mode
            and bool(ready.get("bareJson")) == (args.arm in daily_eval.BARE_ARMS)
            and bool(ready.get("outputKeys")) == (args.arm=="combined")
            and ready.get("sourceClause",False) == daily_eval.CLAUSE_MODES.get(args.arm,False)
            and bool(ready.get("explicitSources")) == (args.arm in daily_eval.SOURCE_ARMS)):
        parser.error("Guard settings do not match the requested arm")
    rules = (root/"harness/SYSTEM.md").read_text(encoding="utf8").strip()
    if rules != (observe.SESSIONS.parent/"AGENTS.md").read_text(encoding="utf8").strip():
        parser.error("Rules have not been deployed")
    dest = root/"results/local"
    dest.mkdir(parents=True,exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix="web-eval-",dir=dest))/"rows.jsonl"
    print(path.parent.name,flush=True)
    names = daily_cases.WEB_TASKS
    if args.edit_files:
        names=daily_cases.EDIT_HOLDOUT if args.pending_edits else EDIT_TASKS
        edit_preflight(names,ready)
        (path.parent/"coverage.json").write_text(json.dumps(dict(eligible=names,skipped=[])),encoding="utf8")
    elif args.briefs:
        if ready.get("revision") not in (29,30,31,32,33) or ready.get("dailyFocus")!="legacy" or not ready.get("fileFocus"):
            parser.error("Unverified support for tool-free sessions")
        names=("lesson",)+(daily_cases.SHORT_TASKS if args.short_tasks else daily_cases.SHORT_BRIEFS)
        for name in names:
            brief_task(name)
        (path.parent/"coverage.json").write_text(json.dumps(dict(eligible=names,skipped=[])),encoding="utf8")
    elif args.arm in daily_eval.SOURCE_ARMS:
        requested = daily_cases.REQUESTS + (daily_cases.FOLLOWUP if args.followup else ())
        if args.data_joins:
            requested = daily_cases.DATA_JOINS
        if args.field_check:
            requested += daily_cases.FIELD_CHECK
        if args.event_logs:
            requested = tuple(dict.fromkeys(daily_cases.EVENT_LOGS + daily_cases.LINE_LOGS))
        if args.transfer_files:
            requested = daily_cases.SOURCE_TRANSFER
        if args.static_files or args.all_static:
            requested = daily_cases.WEB_STATIC + (daily_cases.SOURCE_TRANSFER if args.all_static else ())
        names = eligible_requests(seed, ready, requested)
        coverage = dict(eligible=names,skipped=[name for name in requested if name not in names])
        (path.parent/"coverage.json").write_text(json.dumps(coverage),encoding="utf8")
        print(json.dumps(coverage),flush=True)
        if not names or (args.data_joins and coverage["skipped"]):
            raise RuntimeError("No source-restricted fixtures")
    for name in names:
        row = run(name,args.arm,seed,workspace,url,ready,log,rules,interrupt=args.interrupt,pending_edits=args.pending_edits)
        if args.omit_edit_links:
            row["arm"]="edit-ui"
        with path.open("a",encoding="utf8") as output:
            output.write(json.dumps(row)+"\n")
        print(json.dumps(row),flush=True)
        if args.interrupt:
            if not row["scope_ok"]:
                raise RuntimeError("Unverified recovery boundary")
            continue
        if ((not row["state_ok"] if not args.edit_files else not row["scope_ok"])
                or row.get("startup",{}).get("title_requests") != 0):
            raise RuntimeError("Fixture state or title policy changed")


if __name__=="__main__":
    main()
