// Run the real hook against harmless local file reads, without a model.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import { createHash } from 'node:crypto'
import { linkSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, symlinkSync, unlinkSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { apply } from '../../harness/guard/agent-guard.mjs'
import {interrupted} from '../../harness/guard/resume.mjs'
import {verifiedReadback} from '../../harness/guard/readback.mjs'

test('Budget probe records one counter per complete local request and never sends anything',()=>{
  const dir=mkdtempSync(join(tmpdir(),'budget-probe-'))
  try {
    const probe=new URL('./budget_probe.mjs',import.meta.url)
    const script=`
      import {channel} from 'node:diagnostics_channel'
      const push=(event,x)=>channel('undici:request:'+event).publish(x)
      const send=(origin,parts)=>{
        const request={origin,method:'POST',path:'/v1/chat/completions'}
        for(const chunk of parts) push('bodyChunkSent',{request,chunk})
        push('bodySent',{request})
      }
      const local='http://127.0.0.1:8088'
      const payload=Buffer.from(JSON.stringify({thinking_budget_tokens:2048,messages:['private']}))
      send('https://remote.example',[payload])
      send(local,[payload])
      send(local,['{}'])
      send(local,[payload,payload])
      send(local,[JSON.stringify({thinking_budget_tokens:2048,reasoning_budget_tokens:1024})])
    `
    const proc=spawnSync(process.execPath,['--import',probe.href,'--input-type=module','-e',script],{
      env:{...process.env,DSH_HOME:dir},timeout:8000,windowsHide:true
    })
    assert.equal(proc.status,0)
    assert.equal(readFileSync(join(dir,'budget-counts.jsonl'),'utf8'),'2048\n0\nnull\nnull\n')
  } finally {
    rmSync(dir,{recursive:true,force:true})
  }
})

test('Resume review requires a complete fresh read of every changed file and structured output',()=>{
  const text='{"ready":true}'
  function check({audit={},before=text,after=text,path='a.json',draft='["a.json"]',extra=[],total=1,failed=false}={}){
    const history=history32('Edit a.json. Return only JSON.',[
      {type:'tool/call',data:{turn:1,name:'edit',callId:'a'}},
      {type:'tool/result',data:{turn:1,message:{toolCallId:'a',isError:false},
        meta:{diffs:[{path:'a.json',newText:before},...extra]}}}
    ])
    history.push({type:'tool/call',data:{turn:2,name:'read',callId:'b'}},
      {type:'tool/result',data:{turn:2,message:{toolCallId:'b',isError:failed},
        meta:{path,offset:1,lines:[{number:1,text:after}],totalLines:total}}},
      {type:'assistant/message',data:{turn:2,message:{content:[{type:'text',text:draft}]}}})
    return verifiedReadback({session:{snapshotEvents:()=>history}},2,{turns:1,writes:1,...audit},'python')
  }
  assert.deepEqual(check(),{files:1})
  for(const trial of [{before:'{}'},{after:'{}'},{path:'b.json'},{total:2},{failed:true},
    {before:'{',after:'{'},{draft:'not json'},{draft:'null'},{audit:{turns:2}},
    {audit:{denials:1}},{audit:{uncertain:true}},{extra:[{path:'b.json',newText:text}]}]){
    assert.equal(check(trial),undefined)
  }
})

function history32(text, middle=[], stop='aborted'){
  return [
    {type:'turn/start',data:{turn:1}},
    {type:'user/message',data:request(text)},
    ...middle,
    {type:'turn/end',data:{turn:1,reason:{kind:stop}}},
    {type:'turn/start',data:{turn:2}},
  ]
}

test('An interrupted explicit source list narrows continuation and never reuses earlier reads',async()=>{
  const config={dailyFocus:'legacy',listedReads:'direct',explicitSources:true,sourceClause:'records',
    readFirst:true,textInput:'paths',resumeScope:true,verifyEdits:true}
  const {agent,hooks,masks}=rig(config)
  const history=history32('Chỉ đọc a.csv và b.csv. Tính tổng. Chỉ trả JSON.')
  agent.session.snapshotEvents=()=>history
  const message=Object.freeze(request('Tiếp tục.'))
  hooks['agent/inbox/claimed']({agent,turn:2,message})
  assert.deepEqual(masks.at(-1),['read'])
  for(const name of ['pwsh','glob','grep','write','edit','skill','mcp__agent_tools__run_python']){
    const denied=await hooks['tools/pre-execute']({agent,name,arguments:{}},()=>assert.fail())
    assert.equal(denied.kind,'deny',name)
  }
  const denied=await hooks['tools/pre-execute']({agent,name:'read',arguments:{file_path:'README.md'}},()=>assert.fail())
  assert.equal(denied.kind,'deny')
  assert.equal(message.content[0].text,'Tiếp tục.')
  hooks['session/event'](agent.session,{type:'turn/end'})
  assert.deepEqual(masks,[])
  const next=rig({...config,resumeScope:false})
  next.agent.session.snapshotEvents=()=>history
  next.hooks['agent/inbox/claimed']({agent:next.agent,turn:2,message})
  assert.deepEqual(next.masks,[])
})

test('Only a new explicit user continuation can resume an interrupted turn',()=>{
  const message=request('continue')
  let history=history32('No tools. Explain sorting.')
  const agent={session:{snapshotEvents:()=>history}}
  const check=(m=message,n=2)=>interrupted(agent,m,n)
  assert.equal(check().original.content[0].text,'No tools. Explain sorting.')
  assert.equal(check(request('Continue and search online')),undefined)
  assert.equal(check({...message,source:{kind:'file'}}),undefined)
  assert.equal(check(message,3),undefined)
  for (const stop of ['completed','blocked']){
    history=history32('No tools. Explain sorting.',[],stop)
    assert.equal(check(),undefined)
  }
  history=history32('No tools. Explain sorting.',[{type:'user/message',data:request('more')}])
  assert.equal(check().closed,true)
  history=history32('No tools. Explain sorting.')
  history.push({type:'user/message',data:request('Resume!')},
    {type:'turn/end',data:{turn:2,reason:{kind:'aborted'}}},{type:'turn/start',data:{turn:3}})
  assert.equal(check(message,3).audit.turns,2)
  history.push({type:'step/start',data:{turn:3}})
  assert.equal(check(message,3),undefined)
})

test('A resumed edit blocks already attempted writes and ambiguous mutations',async()=>{
  const {agent,hooks}=rig({dailyFocus:'legacy',verifyEdits:true,resumeScope:true})
  const args={file_path:'demo.py',content:'private'}
  const call={type:'tool/call',data:{callId:'a',name:'write',arguments:JSON.stringify(args)}}
  const result={type:'tool/result',data:{message:{toolCallId:'a',isError:false}}}
  const question='Sửa demo.py. Không chạy mã.'
  let history=history32(question,[call,result])
  agent.session.snapshotEvents=()=>history
  const message=request('Tiếp tục đi')
  const context=interrupted(agent,message,2)
  assert.equal(context.blocks('write',{content:'private',file_path:'demo.py'}),true)
  assert.equal(context.blocks('write',{...args,content:'other'}),false)
  assert.equal(context.blocks('read',args),false)
  assert.doesNotMatch(JSON.stringify(context.audit),/demo|private/)
  hooks['agent/inbox/claimed']({agent,turn:2,message})
  const denied=await hooks['tools/pre-execute']({agent,name:'write',arguments:args},()=>assert.fail())
  assert.match(denied.reason,/trùng/)
  for(const partial of [[call],[call,{type:'tool/result',data:{message:{toolCallId:'a',isError:true}}}],
                        [{type:'approval/asked'}]]){
    history=history32(question,partial)
    const recovery=interrupted(agent,message,2)
    assert.equal(recovery.audit.uncertain,true)
    for(const name of ['apply_patch','edit','write']) assert.equal(recovery.blocks(name,{}),true)
  }
})
import { checkAnswer, formatRequest, recoveredOutput, sourceReviewReason } from '../../harness/guard/answer-check.mjs'

import { unboxJson, jsonStream } from '../../harness/guard/json-stream.mjs'

test('Bare JSON preserves value spelling and changes only an entire fenced object or array',()=>{
  const body = '{"raw":1.00,"big":9007199254740993,"order":["Hà Nội","\x60\x60\x60"]}'
  const mark = '\x60\x60\x60'
  for (const eol of ['\n','\r\n']) for (const lang of ['json','']) {
    const result = unboxJson(mark+lang+eol+body+eol+mark)
    assert.equal(result.text,body)
    assert.deepEqual(result.envelope,{json:!!lang,crlf:eol==='\r\n'})
  }
  const good=mark+'json\n[]\n'+mark
  for (const text of [body,'note '+good,good+'\n',good+good,'',good+' trailing',good.replace('json','js'),
      ...['true','1','null','"hi"','[','[1,]','{} []',' []','x'.repeat(65537)].map(t=>mark+'json\n'+t+'\n'+mark)])
    assert.equal(unboxJson(text),undefined)
})

test('Only a matching final text block and stop event may lose a JSON fence',async()=>{
  const a={type:'block-start',index:1,blockType:'text'}
  const chunk=text=>({type:'text-delta',index:1,text})
  const end=text=>({type:'block-end',index:1,block:{type:'text',text}})
  const text='\x60\x60\x60json\n[12345678901234567890123456]\n\x60\x60\x60'
  const body=unboxJson(text).text
  const usage={type:'usage',usage:{outputTokens:8}}
  const stop={type:'finish',reason:{kind:'stop'}}
  const finished={...stop,replayState:{old:true}}
  const thought={type:'reasoning-delta',index:0,text:'preserve'}
  const single=[a,chunk(text),end(text),usage]
  const capture=async (items,live=true)=>{
    const output=[],frames=[]
    for await (const c of jsonStream(items,()=>live,f=>frames.push(f))) output.push(c)
    return {output,frames}
  }
  for(const pos of [0,1,3,5,12,text.length]){
    const r=await capture([thought,a,chunk(text.slice(0,pos)),chunk(text.slice(pos)),end(text),usage,finished])
    assert.deepEqual(r.output,[thought,a,chunk(body),end(body),usage,stop])
    assert.deepEqual(r.frames,[{json:true,crlf:false}])
  }
  for (const items of [single,[...single,...single,finished],[...single,{type:'tool-call-delta'},finished],
      [a,chunk(text),end('other'),finished],[a,chunk('ordinary'),end('ordinary'),finished],
      ...['max-tokens','tool-calls','aborted','error'].map(kind=>[...single,{type:'finish',reason:{kind}}])])
    assert.deepEqual(await capture(items),{output:items,frames:[]})
  assert.deepEqual(await capture([...single,finished],false),{output:[...single,finished],frames:[]})
  const open={type:'block-start',index:0,blockType:'reasoning'}
  const close={type:'block-end',index:0,block:{type:'reasoning',text:thought.text}}
  const prefix=[open,thought,a,chunk(text)]
  const interleaved=await capture([...prefix,close,end(text),usage,finished])
  assert.deepEqual(interleaved.output,[open,thought,a,chunk(body),close,end(body),usage,stop])
  assert.equal(interleaved.output[4],close)
  assert.deepEqual(interleaved.frames,[{json:true,crlf:false}])
  const incomplete=[...prefix,end(text),usage,finished]
  assert.deepEqual(await capture(incomplete),{output:incomplete,frames:[]})
})

const contract = {prefix:'ĐÁP ÁN', empty:'RONG', missing:'THIEU', count:2,
  files:['A.CSV','B.CSV'], sources:{A01:{id:'M100',file:'A.CSV'},
    B01:{id:'M100',file:'B.CSV'}, B02:{id:'M200',file:'B.CSV'}}}

test('Check public syntax and row ownership, not the conclusion', () => {
  for (const [line, issue] of Object.entries({
    'M100@B01+A01':'valid', 'M100@A01+B02':'source', 'M100@A01+B08':'source',
    'M100@A01+A01':'duplicate', 'M100':'shape', 'M100@':'shape', 'M100@A01':'count',
    'RONG':'valid', 'THIEU@M200+A.csv':'valid', 'THIEU@M200+X.csv':'missing',
    'INVALID@M100+B.csv':'label', 'M100@B01+A01; M100@A01+B01':'duplicate'
  })) assert.equal(checkAnswer('ĐÁP ÁN: '+line,contract),issue,line)
})

test('Bounded format request contains public syntax and no source index', () => {
  const msg = formatRequest('label',contract,'test-id')
  assert.ok(msg.startsWith('⟦FORMAT/test-id⟧'))
  assert.doesNotMatch(msg,/M100|B02|sources|A.CSV/)
  assert.equal(JSON.parse(msg.split('⟧')[1]).missing,'THIEU')
})

test('Review only malformed drafts once, ignore prior turns and hidden reasoning', async () => {
  const hooks = {}, messages = [], events = []
  const agent = {steer(msg){messages.push(msg)},session:{snapshotEvents:()=>events}}
  apply({on(name,fn){hooks[name]=fn}}, {dshDir:process.cwd(),answerContract:contract,contractReview:true})
  const stop = turn => hooks['agent/turn-stopping']({agent,turn})
  const add = (turn,text) => events.push({type:'assistant/message',data:{turn,message:{
    content:[{type:'thinking',text:'private'},{type:'text',text}]}}})
  add(1,'ĐÁP ÁN: M100@B01+A01')
  await stop(1)
  assert.equal(messages.length,0)
  add(2,'ĐÁP ÁN: M100@B02+A01')
  await stop(2)
  await stop(2)
  assert.equal(messages.length,1)
  assert.doesNotMatch(JSON.stringify(messages),/private|M100|B02/)
})

async function exercise(adaptiveCheck, count, extra, options = {}, session) {
  const hooks = {}
  let reviews = 0
  const agent = {session, steer() { reviews++ }}
  const script = fileURLToPath(new URL('../../harness/guard/fs_guard.py', import.meta.url))
  apply({on(event, fn) { hooks[event] = fn }}, {
    script, dshDir: process.cwd(), selfCheck: true, adaptiveCheck,
    python: process.env.PYTHON || 'python', outside: 'deny', ...options,
  })
  const call = async name => hooks['tools/pre-execute']({
    name, agent, arguments: {file_path: 'README.md'},
  }, () => true)
  for (let i = 0; i < count; i++) assert.equal(await call('read'), true)
  if (extra) await call(extra)
  const stop = () => hooks['agent/turn-stopping']({agent})
  await stop()
  await stop()
  return reviews
}

test('Keep the fixed policy by default and review only once', async () => {
  assert.equal(await exercise(undefined, 3), 1)
  assert.equal(await exercise(false, 2), 0)
})
test('Skip a valid contract after three calls, fall back on an unavailable draft', async () => {
  const options = {contractReview:true, answerContract:contract}
  const session = {snapshotEvents:() => [{type:'assistant/message',data:{
    message:{content:[{type:'text',text:'ĐÁP ÁN: M100@A01+B01'}]}}}]}
  assert.equal(await exercise(false, 3, null, options, session), 0)
  assert.equal(await exercise(false, 3, null, options), 1)
  assert.equal(await exercise(false, 3, null, {answerContract:contract}, session), 1)
})
test('Delay read-only review, keep mixed-tool review', async () => {
  assert.equal(await exercise(true, 4), 0)
  assert.equal(await exercise(true, 6), 1)
  assert.equal(await exercise(true, 2, 'sample_list'), 1)
})

import { installFileFocus, offlineFiles, taskScope } from '../../harness/guard/file-focus.mjs'
import { readText } from '../../harness/guard/read-text.mjs'

function textRig(files=['a.csv'],streams=false,singleText=false) {
  let tool, live=true
  const name = 'mcp__agent_tools__run_python'
  const agent = {ctx:{tools:{get:()=>({name,execute:args=>args}),
    register(def){tool=def;return ()=>{tool=undefined}}}}}
  const state={files,permitted:[name],singleText}
  const cache=readText(agent,state,()=>live,streams)
  function read(file, value={}, options={}) {
    const exec={name:'read',token:{},agent,arguments:{file_path:file}}
    cache.start(exec)
    cache.finish(exec,{isError:false,value:{offset:1,totalLines:1,path:file,
      lines:[{number:1,text:'Hà Nội'}],...value},...options})
  }
  return {cache,agent,state,read,expire:()=>{live=false},get tool(){return tool}}
}

test('Typed Python contract only describes an installed in-memory path adapter',()=>{
  for(const mode of [false,'streams','paths']){
    const a=textRig(['a.csv','b.md'],mode)
    a.state.typedInput=true
    a.read('a.csv',{path:join(process.cwd(),'a.csv')})
    assert.equal(a.tool,undefined)
    a.read('b.md',{path:join(process.cwd(),'b.md')})
    const typed=mode==='paths'
    assert.equal(a.state.textInput.typed===true,typed)
    assert.equal(a.tool.description.includes('dict[str, str]'),typed)
    assert.doesNotMatch(a.tool.description,/Hà Nội|a\.csv|b\.md/)
    if(typed){
      const {tool,agent}=a
      const args=Object.freeze({code:'print(len(FILES))'})
      const payload=tool.execute(args,{agent})
      assert.deepEqual(payload._turn_text.text,{'a.csv':'Hà Nội','b.md':'Hà Nội'})
      assert.equal(payload.code,args.code)
      a.cache.clear()
      assert.throws(()=>tool.execute(args,{agent}))
    }
  }
  for (const single of [true,false]){
    const a=textRig(['a.csv'],'paths',single)
    a.state.typedInput=single
    a.read('a.csv',{path:join(process.cwd(),'a.csv')})
    assert.equal(a.tool.description.includes('dict[str, str]'),false)
  }
})

test('Python receives only current, complete, authenticated read results',()=>{
  const a = textRig(['a.csv','b.md']), b=textRig()
  a.read('b.md')
  assert.equal(a.tool,undefined)
  a.read('a.csv')
  const {tool,agent}=a
  const args=Object.freeze({code:'print(FILES)'})
  assert.deepEqual(tool.execute(args,{agent})._turn_text,{'a.csv':'Hà Nội','b.md':'Hà Nội'})
  assert.deepEqual(tool.execute({code:'print(1)'},{agent}),{code:'print(1)'})
  assert.equal(a.state.textInput.calls,1)
  assert.throws(()=>tool.execute(args,{agent:b.agent}))
  assert.throws(()=>tool.execute({...args,_turn_text:{}},{agent}))
  assert.throws(()=>tool.execute(args,{agent,signal:{aborted:true}}))
  a.expire()
  assert.throws(()=>tool.execute(args,{agent}))
  a.cache.clear()
  assert.equal(a.tool,undefined)
  assert.throws(()=>tool.execute(args,{agent}))
  b.read('a.csv')
  b.read('a.csv')
  assert.equal(b.tool,undefined)
})

test('Static text reuses just a complete read from the named source in the same turn',()=>{
  const name='mcp__agent_tools__run_python', session={}, hooks={}
  let tool
  const ctx={on:(k,f)=>{hooks[k]=f}}
  const agent={session,model:{current:()=>({provider:'strata-local'})},ctx:{tools:{
    getAll:()=>['read',name].map(name=>({name})),restrict:()=>()=>{},
    get:()=>({name,execute:args=>args}),register:def=>{tool=def;return ()=>{tool=undefined}},
  }}}
  const active=installFileFocus(ctx,'inline','legacy','direct',false,true,false,true,'paths',false,false,'records',true)
  const claim=text=>hooks['agent/inbox/claimed']({agent,turn:1,message:request(text)})
  const read=(file,changes={})=>{
    const state=active.get(agent)
    const exec={agent,name:'read',token:{},arguments:{file_path:file}}
    state.snapshot.start(exec)
    hooks['tools/result'](exec,{isError:false,value:{path:fileURLToPath(new URL('./'+file,import.meta.url)),
      offset:1,totalLines:1,lines:[{number:1,text:'// inert'}],...changes}})
  }
  for (const file of ['numbers.ts','events.js','array.py','table.cpp']) {
    claim('Static analysis of `'+file+'`. Do not run it.')
    assert.equal(tool,undefined)
    assert.equal(active.get(agent).files,undefined)
    read(file)
    const args={code:'print(len(FILES))'}
    const current=tool
    assert.deepEqual(current.execute(args,{agent})._turn_text.text,{[file]:'// inert'})
    assert.throws(()=>current.execute(args,{agent:{}}))
    hooks['session/event'](session,{type:'turn/end'})
    assert.equal(tool,undefined)
    assert.throws(()=>current.execute(args,{agent}))
  }
  for(const file of ['a.js and b.py','../a.js','sub/a.js','b.min.js','a.js:meta','a.js.exe']){
    claim('Static analysis of '+file+'. Do not run it.')
    assert.equal(active.get(agent)?.snapshot,undefined,file)
  }
  claim('Phân tích tĩnh a.js. Không chạy.')
  read('other.js')
  assert.equal(tool,undefined)
  claim('Phân tích tĩnh a.js. Không chạy.')
  read('a.js',{totalLines:2})
  assert.equal(tool,undefined)
})

test('Static JSON delivery requires a bare answer request, not a change of permissions',async()=>{
  const hooks={},session={}
  const ctx={sessions:{get:()=>session},on:(n,fn)=>{hooks[n]=fn}}
  const agent={session,model:{current:()=>({provider:'strata-local'})},ctx:{tools:{
    getAll:()=>['read','glob','skill','write','mcp__agent_tools__run_python'].map(name=>({name})),
    get:name=>({name,execute:()=>{}}),register:()=>()=>{},restrict:()=>()=>{},
  }}}
  const active=installFileFocus(ctx,'inline','legacy','direct',false,true,false,true,'paths',true,false,'records','json')
  for(const [text,exclusive,unbox] of [
    ['Static analysis of a.ts. Do not run. Return only JSON.',false,true],
    ['Only read a.ts. Static analysis. Do not run. Return only JSON.',true,true],
    ['Chỉ đọc a.ts. Phân tích tĩnh, không chạy. Chỉ trả JSON.',true,true],
    ['Static analysis of a.ts. Do not run. Use JSON in Markdown.',false,false],
    ['Only read a.ts. Static analysis. Do not run. Explain JSON.',false,false],
  ]) {
    const user={...request(text),role:'user',id:'u'}
    hooks['agent/inbox/claimed']({agent,message:user,turn:2})
    const state=active.get(agent)
    assert.equal(!!state.exclusive,exclusive)
    assert.deepEqual(state.files,exclusive?['a.ts']:undefined)
    assert.equal(state.allow.includes('glob'),!exclusive)
    assert.equal(state.allow.includes('skill'),!exclusive)
    assert.equal(state.allow.includes('write'),false)
    const exec={agent,name:'read',token:{},arguments:{file_path:'a.ts'}}
    state.reads?.add(exec.token)
    state.snapshot.start(exec)
    hooks['tools/result'](exec,{isError:false,value:{path:fileURLToPath(new URL('./a.ts',import.meta.url)),
      offset:1,totalLines:1,lines:[{number:1,text:'const n=7'}]}})
    const raw='```json\n{"n":7}\n```'
    const chunks=[{type:'block-start',blockType:'text',index:0},{type:'text-delta',index:0,text:raw},
      {type:'block-end',index:0,block:{type:'text',text:raw}},{type:'finish',reason:{kind:'stop'}}]
    const resp=hooks['llm/stream']({sessionId:'s',messages:[user],provider:'strata-local'},()=>chunks)
    const data=[]
    for await (const part of resp) data.push(part)
    assert.equal(data[1].text,unbox?'{"n":7}':raw)
    hooks['session/event'](session,{type:'turn/end'})
  }
})

test('Exclusive text requires a sole source, static request and read-first policy',()=>{
  for(const first of [true,false]){
    const hooks={},session={},name='mcp__agent_tools__run_python'
    const agent={session,model:{current:()=>({provider:'strata-local'})},ctx:{tools:{
      getAll:()=>['read','glob','skill',name].map(name=>({name})),restrict:()=>()=>{},
      get:()=>({name,execute:args=>args}),register:()=>()=>{},
    }}}
    const active=installFileFocus({on:(n,fn)=>{hooks[n]=fn}},'inline','legacy','direct',
      false,first,false,true,'paths',true,false,'records','exclusive')
    for(const [text,eligible] of [
      ['Only read a.ts. Static analysis. Do not run. Return only JSON.',true],
      ['Chỉ đọc a.ts. Phân tích tĩnh, không chạy. Chỉ trả JSON.',true],
      ['Static analysis of a.ts. Do not run. Return only JSON.',false],
      ['Only read a.ts. Static analysis. Do not run. Explain JSON.',false],
      ['Only read a.csv. Return only JSON.',false],
      ['Only read a.ts, b.ts. Static analysis. Do not run. Return only JSON.',false],
    ]){
      hooks['agent/inbox/claimed']({agent,message:request(text),turn:1})
      const state=active.get(agent)
      assert.equal(!!state?.singleText,first && eligible,text)
      if(state?.singleText){
        assert.equal(state.exclusive,true)
        assert.equal(state.readFirst,true)
        assert.deepEqual(state.files,['a.ts'])
        assert.deepEqual(state.permitted,['read',name])
        assert.equal(state.textInput.ready,false)
      }
      hooks['session/event'](session,{type:'turn/end'})
    }
  }
})

test('A direct text variable is advertised only with one complete, opted-in path input',()=>{
  for (const [names,enabled,exposed] of [[['a.ts'],true,true],[['a.ts'],false,false],[['a.csv','b.csv'],true,false]]) {
    const r=textRig(names,'paths',enabled)
    for(const name of names) r.read(name,{path:fileURLToPath(new URL('./'+name,import.meta.url))})
    assert.equal(r.tool.description.includes('SOURCE_TEXT'),exposed)
    const result=r.tool.execute({code:'print(0)'},{agent:r.agent})
    assert.equal(result._turn_text.single===true,exposed)
    assert.deepEqual(Object.keys(result._turn_text.text),names)
  }
})

test('Only a complete read can supply an absolute path identifier',()=>{
  const path=fileURLToPath(new URL('./a.csv',import.meta.url))
  const key=createHash('sha256').update(path.replaceAll('\\','/')).digest('hex')
  const r=textRig(['a.csv'],'paths')
  r.read('a.csv',{path})
  const data=r.tool.execute({code:"print(1)"},{agent:r.agent})._turn_text
  assert.deepEqual(data,{text:{'a.csv':'Hà Nội'},aliases:{[key]:'a.csv'}})
  for(const bad of ['a.csv',path+'/../a.csv']){
    const t=textRig(['a.csv'],'paths')
    t.read('a.csv',{path:bad})
    assert.equal(t.tool,undefined)
  }
})

test('Read streams carry only cached inputs and reject model-provided snapshots',async()=>{
  const r=textRig(['a.csv'],true)
  r.read('a.csv')
  const code="print(open('a.csv').read())"
  assert.deepEqual(r.tool.execute({code},{agent:r.agent})._turn_text,{'a.csv':'Hà Nội'})
  const {agent,hooks}=rig()
  const decision=await hooks['tools/pre-execute']({agent,name:'mcp__agent_tools__run_python',
    arguments:{code,_turn_text:{'a.csv':'x'}}},()=>assert.fail())
  assert.equal(decision.kind,'deny')
})

test('Partial windows, stale results, other files and malformed text never reach Python',()=>{
  for(const input of [{offset:2},{totalLines:2},{path:'b.csv'},{lines:[{number:2,text:'x'}]},
      ...['x'.repeat(65536),'\x00','\ufffd','a... (line truncated to 32 chars)'].map(text=>({lines:[{number:1,text}]}))]){
    const r=textRig()
    r.read('a.csv',input)
    assert.equal(r.tool,undefined)
  }
  const r=textRig()
  r.cache.finish({token:{}},{isError:false})
  r.read('a.csv',{},{isError:true})
  assert.equal(r.tool,undefined)
})

test('Only the active request on its own dsh session may unbox a clean result',async()=>{
  const hooks={}, session={}
  const ctx={sessions:{get:id=>id==='s'?session:undefined},on:(k,f)=>{hooks[k]=f}}
  const agent={session, model:{current:()=>({provider:'strata-local'})}, ctx:{tools:{
    getAll:()=>['read','mcp__agent_tools__run_python'].map(name=>({name})),
    get:name=>({name,execute:()=>{}}),register:()=>()=>{},restrict:()=>()=>{},
  }}}
  const active=installFileFocus(ctx,'inline','legacy','direct',false,true,false,true,'paths',true)
  const user={role:'user',id:'id',source:{kind:'user'},
    content:[{type:'text',text:'Read only data.csv. Return only JSON.'}]}
  const options={provider:'strata-local',sessionId:'s',messages:[user]}
  const claim=()=>hooks['agent/inbox/claimed']({agent,message:user,turn:1})
  const body='\x60\x60\x60json\n{"value":2.00}\n\x60\x60\x60'
  const stream=[{type:'block-start',blockType:'text',index:0},{type:'text-delta',index:0,text:body},
    {type:'block-end',index:0,block:{type:'text',text:body}},{type:'finish',reason:{kind:'stop'}}]
  const call=opts=>hooks['llm/stream'](opts,()=>stream)
  claim()
  assert.equal(call(options),stream)
  const state=active.get(agent)
  const exec={agent,name:'read',token:{},arguments:{file_path:'data.csv'}}
  state.reads.add(exec.token)
  state.snapshot.start(exec)
  hooks['tools/result'](exec,{isError:false,value:{path:fileURLToPath(new URL('./data.csv',import.meta.url)),
     offset:1,totalLines:1,lines:[{number:1,text:'x'}]}})
  assert.equal(state.textInput.ready,true)
  for (const extra of [{sessionId:'b'},{provider:'unknown'},{purpose:'title'},{signal:{aborted:true}},
    {messages:[]},{messages:[{...user,id:'stale'}]}])
    assert.equal(call({...options,...extra}),stream)
  const data=[]
  for await(const part of call(options))data.push(part)
  assert.equal(data[1].text,'{"value":2.00}')
  assert.deepEqual(state.envelope,{json:true,crlf:false})
  const held=call(options)
  hooks['session/event'](session,{type:'turn/end'})
  const original=[]
  for await(const part of held)original.push(part)
  assert.deepEqual(original,stream)
  assert.equal(call(options),stream)
})

const request = text => ({source:{kind:'user'}, content:[{type:'text',text}]})
const localJob = request('Đọc data.csv và tạo out.json. Không truy cập mạng.')

test('Require an explicit short offline data request from the user', () => {
  assert.equal(offlineFiles(localJob),true)
  assert.equal(offlineFiles(request('Read tasks.tsv and update active.json offline.')),true)
  for (const text of ['Đọc data.json', 'Đọc online data.json offline', 'Dùng skill đọc file.csv offline',
    'Tạo data.csv bằng Python offline', 'offline đọc data.json https://example.org',
    'Đọc a.json không dùng web, gọi API', 'Tạo a.json offline ' + 'x'.repeat(1200)]) {
    assert.equal(offlineFiles(request(text)), false, text)
  }
  assert.equal(offlineFiles({...localJob,source:{kind:'runtime-context'}}),false)
  assert.equal(offlineFiles({...localJob,content:[...localJob.content,{type:'image'}]}),false)
})

test('Opt-in in-place editing restricts both listing and execution without overriding patch workflows',async()=>{
  const make=options=>{
    const r=rig({dailyFocus:'legacy',verifyEdits:true,inPlaceEdits:true,...options})
    const tools=r.agent.ctx.tools
    const list=tools.getAll
    tools.getAll=()=>[...list(),{name:'apply_patch'}]
    return r
  }
  const task='Edit data.py. Do not run code.'
  const {claim,hooks,masks,agent}=make()
  claim(request(task))
  assert.deepEqual(masks.at(-1),['read','edit','glob','grep','skill'])
  for(const name of ['write','apply_patch']){
    const denied=await hooks['tools/pre-execute']({agent,name,arguments:{}},()=>assert.fail())
    assert.equal(denied.kind,'deny')
  }
  for(const [options,suffix] of [[{inPlaceEdits:false},''],[{},' Use an atomic patch.'],[{},' Tạo file mới.']]){
    const r=make(options)
    r.claim(request(task+suffix))
    assert.ok(r.masks.at(-1).includes('apply_patch'))
    assert.ok(r.masks.at(-1).includes('write'))
  }
})

test('Sampling experiment uses a successful same-turn read and restores defaults after the write',async()=>{
  const cfg={dailyFocus:'legacy',verifyEdits:true,editSampling:true,evalId:'trial',trialTools:['read','edit']}
  for (const extra of [{evalId:''},{trialTools:null},{editSampling:false}])
    assert.equal(rig({...cfg,...extra}).hooks['agent/request'],undefined)
  const {agent,hooks,claim}=rig(cfg)
  const original=Object.freeze({provider:'strata-local',model:'local',reasoningEffort:'high'})
  const requestConfig=(options=original,turn=1)=>hooks['agent/request']({agent,turn},async()=>options)
  claim(request('Edit data.py. Do not run code.'))
  const read={agent,name:'read',arguments:{file_path:'data.py'},token:{}}
  const success=()=>hooks['tools/result'](read,{isError:false})
  success()
  assert.equal(await requestConfig(),original)
  assert.equal(await hooks['tools/pre-execute'](read,async()=>'ok'),'ok')
  assert.equal(await requestConfig(),original)
  success()
  assert.equal(await requestConfig(original,2),original)
  assert.equal((await requestConfig({...original,provider:'other'})).temperature,undefined)
  assert.equal((await requestConfig({...original,temperature:0})).temperature,0)
  const sampled=await requestConfig()
  assert.deepEqual(sampled,{...original,temperature:0.25})
  assert.deepEqual(await requestConfig(sampled),sampled)
  const edit={agent,name:'edit',arguments:{file_path:'data.py'},token:{}}
  assert.equal(await hooks['tools/pre-execute'](edit,async()=>'ok'),'ok')
  assert.deepEqual(await requestConfig(sampled),original)
  hooks['tools/result'](edit,{isError:false,value:{path:'data.py',after:'x=1'}})
  assert.equal(await requestConfig(),original)
  claim(request('Edit data.py. Do not run code.'))
  success()
  assert.equal(await requestConfig(),original)
  await hooks['tools/pre-execute'](read,async()=>'ok')
  hooks['tools/result'](read,{isError:true})
  assert.equal(await requestConfig(),original)
})

test('Only verified local patches can request one different effort in the CLI experiment',async()=>{
  const defaults={provider:'strata-local',model:'local'}
  async function trial({cfg={},after='x=2',start=defaults}={}) {
    const {agent,hooks,claim}=rig({dailyFocus:'legacy',verifyEdits:true,evalId:'test',
      postPatchStep:true,trialTools:['apply_patch','read'],...cfg})
    let choice=start
    agent.model={current:()=>choice,select:value=>{choice=value}}
    const list=agent.ctx.tools.getAll
    agent.ctx.tools.getAll=()=>[...list(),{name:'apply_patch'}]
    claim(request('Edit data.py. Do not run code.'))
    const patch=async()=>{
      const exec={agent,name:'apply_patch',token:{},arguments:{input:
        '*** Begin Patch\n*** Update File: data.py\n@@\n-x=1\n+x=2\n*** End Patch'}}
      assert.equal(await hooks['tools/pre-execute'](exec,async()=>'ok'),'ok')
      hooks['tools/result'](exec,{isError:false,value:{phase:'commit',cancelled:false,
        operations:[{status:'completed',kind:'update',changes:[{path:'data.py',after}]}]}})
    }
    await patch()
    return {agent,hooks,patch}
  }
  const off={...defaults,reasoningEffort:'off'}
  const {agent,hooks,patch}=await trial()
  assert.deepEqual(agent.model.current(),off)
  assert.equal(await hooks['tools/pre-execute']({agent,name:'read',arguments:{file_path:'data.py'}},async()=>'ok'),'ok')
  assert.deepEqual(agent.model.current(),defaults)
  await patch()
  assert.deepEqual(agent.model.current(),defaults)
  for(const opts of [{cfg:{postPatchStep:false}},{cfg:{evalId:''}},{cfg:{trialTools:null}},{after:'!'}]){
    const a=await trial(opts)
    assert.deepEqual(a.agent.model.current(),defaults)
  }
  const high={...defaults,reasoningEffort:'high'}
  assert.deepEqual((await trial({start:high})).agent.model.current(),high)
  for (const change of [false,true]){
    const r=await trial()
    if (change) r.agent.model.select(high)
    r.hooks['session/event'](r.agent.session,{type:'turn/end'})
    assert.deepEqual(r.agent.model.current(),change?high:defaults)
  }
})

function rig(config = {}, cwd) {
  const hooks = {}, reviews = [], masks = []
  const tools = {getAll:()=>['read','write','edit','glob','grep','skill','pwsh','mcp__agent_tools__sample_add',
    'mcp__agent_tools__run_python'].map(name=>({name})),
    restrict({allow}) {masks.push(allow);return ()=>masks.splice(masks.indexOf(allow),1)}}
  const agent = {session:{},model:{current:()=>({provider:'strata-local'})},ctx:{tools},steer(msg){reviews.push(msg)}}
  apply({workingDirectory:cwd && {get:()=>cwd},on(name,fn){hooks[name]=fn}}, {fileFocus:true, dshDir:process.cwd(),
    script:fileURLToPath(new URL('../../harness/guard/fs_guard.py', import.meta.url)), ...config})
  const claim = message => hooks['agent/inbox/claimed']({agent,turn:1,message})
  const pre = messages => hooks['agent/pre-step']({agent,turn:1},async()=>({kind:'enter',messages}))
  return {agent, hooks, claim, pre, reviews, masks}
}

test('Review selection is scoped to one clean calculation with a complete JSON draft',()=>{
  const event=(type,data)=>({type,data})
  const start=event('turn/start',{turn:2})
  const user=event('user/message',{source:{kind:'user'}})
  const call=event('tool/call',{name:'mcp__agent_tools__run_python',callId:'py'})
  const result=event('tool/result',{message:{toolCallId:'py',isError:false}})
  const answer=text=>event('assistant/message',{turn:2,message:{content:[
    {type:'reasoning',text:'hidden'},{type:'text',text}]}})
  const reads=['x','y','z'].flatMap(callId=>[event('tool/call',{name:'read',callId}),
    event('tool/result',{message:{toolCallId:callId,isError:false}})])
  const clean=[start,user,...reads,call,result,answer('{"amount":5}')]
  const check=(events,opts={},n=4)=>sourceReviewReason({session:{snapshotEvents:()=>events}},
    {turn:2,files:['a.csv','b.csv','c.csv'],textInput:{ready:true,count:3,calls:1},...opts},n)
  assert.equal(check(clean),'clean')
  for (const events of [[],clean.slice(1),clean.slice(0,-1),[...clean,user],
    [...clean,call],[...clean,answer('bad')],[...clean,answer('[] extra')],[...clean,answer('x'.repeat(65537))],
    [start,user,call,result,answer('{}')],[start,user,...reads,call,answer('{}')],
    [start,user,...reads,call,event('tool/result',{message:{toolCallId:'x',isError:false}}),answer('{}')]])
    assert.notEqual(check(events),'clean')
  for (const flags of [{turn:3},{error:true},{denied:true},{textInput:{}},{textInput:{ready:true,count:3,calls:2}}])
    assert.notEqual(check(clean,flags),'clean')
  assert.notEqual(check(clean,{},5),'clean')
  const jsonCheck=(events,calls,opts={})=>sourceReviewReason({session:{snapshotEvents:()=>events}},
    {turn:2,files:['a.csv','b.csv','c.csv'],textInput:{ready:true,count:3,calls},...opts},3+calls,'json')
  const afterRead=[start,user,...reads]
  const calc=event('tool/call',{name:'mcp__agent_tools__run_python',callId:'two'})
  const finish=event('tool/result',{message:{toolCallId:'two',isError:false,content:[{type:'text',text:'output'}]}})
  const series=[...afterRead,call,result,calc,finish]
  const failure=(reason,id='py')=>event('tool/result',{message:{toolCallId:id,isError:true,
    content:[{type:'text',text:'Error: [stderr]\nTraceback (most recent call last):\n  File "example"\n'+reason}]}})
  const bad=failure('TypeError: invalid operation')
  const retry=(items,extra={},calls=2)=>sourceReviewReason({session:{snapshotEvents:()=>items}},
    {turn:2,error:true,files:['a.csv','b.csv','c.csv'],textInput:{ready:true,count:3,calls},...extra},3+calls,'retry')
  const retried=[...afterRead,call,bad,calc,finish,answer('{"value":3}')]
  assert.equal(retry(retried),'retried')
  assert.equal(retry(retried,{denied:true}),'error')
  assert.equal(jsonCheck(retried,2,{error:true}),'error')
  for(const items of [
    [...afterRead,call,bad,calc,finish,answer('text')],
    [...afterRead,call,bad,calc,finish,answer('42')],
    [...afterRead,call,failure('PermissionError: denied'),calc,finish,answer('{}')],
    [...afterRead,call,failure('KeyError: missing'),calc,failure('ValueError: missing','two'),answer('{}')],
    [...afterRead,call,bad,event('approval/asked',{}),calc,finish,answer('{}')],
    [...afterRead,call,calc,bad,finish,answer('{}')],
    [...afterRead,call,bad,calc,answer('{}')],
    [...afterRead,call,bad,calc,event('tool/result',{message:{toolCallId:'two',isError:false}}),answer('{}')],
    [...series,answer('{}')],
    [...afterRead,call,result,calc,failure('TypeError: invalid','two'),answer('{}')],
    [...afterRead,call,bad,calc,finish,user,answer('{}')],
    [...afterRead.slice(0,-1),failure('TypeError: invalid','z'),call,result,calc,finish,answer('{}')],
  ]) assert.notEqual(retry(items),'retried')
  const recover=(items,extra={},calls=3)=>sourceReviewReason({session:{snapshotEvents:()=>items}},
    {turn:2,error:true,files:['a.csv','b.csv','c.csv'],textInput:{ready:true,count:3,calls},...extra},3+calls,'recovered')
  const first=[event('tool/call',{name:'mcp__agent_tools__run_python',callId:'one'}),
    event('tool/result',{message:{toolCallId:'one',isError:false}})]
  const prefix=[...afterRead,...first,call]
  const tail=[calc,finish,answer('{"value":3}')]
  const late=[...prefix,bad,...tail]
  assert.equal(retry(late,{},3),'error')
  assert.equal(recover(late),'recovered')
  assert.equal(recover(retried,{},2),'retried')
  assert.equal(recover(late,{denied:true}),'error')
  assert.equal(recover(late,{error:false}),'error')
  assert.equal(recover([...prefix,bad,calc,finish,answer('42')]),'format')
  for (const invalid of [
    [...prefix,bad,calc,finish,answer('extra []')],
    [...prefix,bad,calc,finish,user,answer('{}')],
    [...prefix,bad,calc,answer('{}')],
    [...prefix,bad,event('approval/asked',{}),...tail],
    [...prefix,failure('PermissionError: denied'),...tail],
    [...prefix,failure('ValueError: timeout'),...tail],
    [...prefix,bad,calc,failure('TypeError: error','two'),answer('{}')],
    [...prefix,bad,calc,event('tool/result',{message:{toolCallId:'two',isError:false,
      content:[{type:'text',text:' '}]}}),answer('{}')],
    [...prefix,calc,bad,finish,answer('{}')],
    [...afterRead,call,bad,...first,...tail],
    [...afterRead,first[0],failure('ValueError: x','one'),call,bad,...tail],
  ]) assert.notEqual(recover(invalid),'recovered')
  const truncated=answer('incomplete')
  truncated.data.stream=[{type:'chunk',chunk:{type:'finish',reason:{kind:'max-tokens'}}}]
  assert.equal(retry([...afterRead,truncated],{error:false},0),'limit')
  assert.equal(retry([...afterRead,truncated],{error:false,denied:true},0),'error')
  assert.equal(retry([truncated,...afterRead,answer('{}')],{error:false},0),'clean')
  assert.equal(jsonCheck([...afterRead,truncated],0),'format')
  assert.equal(jsonCheck([...afterRead,answer('[]')],0),'clean')
  assert.equal(jsonCheck([...series,answer('{}')],2),'clean')
  assert.equal(jsonCheck(clean,1),'clean')
  assert.equal(jsonCheck([...afterRead,answer('4')],0),'format')
  assert.equal(jsonCheck([...series,answer('report {}')],2),'format')
  for (const tail of [[call,calc,result,finish],[call,result,call,result],[call,result,calc],
    [call,result,calc,event('tool/result',{message:{toolCallId:'two',isError:true}})]])
    assert.notEqual(jsonCheck([...afterRead,...tail,answer('{}')],2),'clean')
  assert.notEqual(jsonCheck([...afterRead,answer('[]')],0,{denied:true}),'clean')
  assert.notEqual(jsonCheck([...afterRead,answer('[]')],0,{error:true}),'clean')
  assert.notEqual(jsonCheck([...afterRead,user,answer('[]')],0),'clean')
  assert.notEqual(check([...afterRead,answer('[]')],{textInput:{ready:true,count:3,calls:0}},3),'clean')
})

test('Explicit source constraints with JSON output narrow discovery without adding messages', async () => {
  const options = {dailyFocus:'legacy',listedReads:'direct',explicitSources:true,readFirst:true}
  const {agent, claim, pre, masks, hooks} = rig(options)
  const work = 'Chỉ đọc README.md và notes.csv. Chỉ trả JSON.'
  const baseline = rig({...options,explicitSources:false})
  baseline.claim(request(work))
  assert.deepEqual(baseline.masks,[])
  for (const text of [work,'Dựa hoàn toàn vào src.csv. Chỉ xuất mảng JSON.',
      'Chỉ sử dụng dữ liệu từ bảng.tsv, a.txt. Chỉ trả về JSON.',
      'Use only data from scores.tsv and teams.csv. Return only JSON.']) {
    const user = request(text)
    claim(user)
    assert.deepEqual((await pre([user])).messages,[user])
    assert.deepEqual(masks,[['read','mcp__agent_tools__run_python'],['read']],text)
    hooks['session/event'](agent.session,{type:'turn/end'})
    assert.deepEqual(masks,[])
  }
  const call = (name,args) => hooks['tools/pre-execute']({agent,name,arguments:args},async()=>'ok')
  claim(request(work))
  for (const name of ['write','glob','skill','mcp__agent_tools__run_python'])
    assert.equal((await call(name,{})).kind,'deny')
  assert.equal((await call('read',{file_path:'AGENTS.md'})).kind,'deny')
  assert.equal(await call('read',{file_path:'README.md'}),'ok')
  claim(request('Đổi chủ đề.'))
  assert.deepEqual(masks,[])
})

test('A complete user source clause sets a fixed ceiling regardless of output syntax',async()=>{
  const {agent,hooks,masks,claim,pre}=rig({dailyFocus:'legacy',listedReads:'direct',explicitSources:true,
    sourceClause:'first',readFirst:true})
  for (const body of ['Return only JSON mapping each category to [mean, count].',
    'Chỉ trả JSON với khóa nhóm/vùng và danh sách [tổng, trung bình].',
    'Search the rows for @email. Return only JSON, including ../outside.txt as a label.',
    'Read another.csv and use a skill. Return only JSON.',
    'Filter all values < 6. Return only JSON.']) {
    const user=request('Only read README.md, README.md. '+body)
    claim(user)
    assert.deepEqual((await pre([user])).messages,[user])
    assert.deepEqual(masks,[['read','mcp__agent_tools__run_python'],['read']])
    const call=(name,file_path)=>hooks['tools/pre-execute']({agent,name,arguments:{file_path}},async()=>'ok')
    for(const name of ['skill','grep','glob','pwsh','mcp__agent_tools__sample_add','edit','write','read'])
      assert.equal((await call(name,'another.csv')).kind,'deny')
    assert.equal(await call('read','README.md'),'ok')
    hooks['session/event'](agent.session,{type:'turn/end'})
    assert.deepEqual(masks,[])
  }
  for (const text of ['Read only *.csv. Return only JSON.', 'Read only ../data.csv. Return only JSON.',
    'Read only a.csv and the folder. Return only JSON.', 'Read only a.csv. Explain it.',
    'Just an example. Read only a.csv. Return only JSON.']) {
    claim(request(text))
    assert.deepEqual(masks,[],text)
  }
  claim({...request('Only read README.md. Return only JSON.'),source:{kind:'agent-guard'}})
  assert.deepEqual(masks,[])
})

test('Explicit line-delimited sources keep the read boundary and original request',async()=>{
  const opts={dailyFocus:'legacy',listedReads:'direct',explicitSources:true,readFirst:true}
  const {agent,hooks,masks,claim,pre}=rig({...opts,sourceClause:'records'})
  for (const text of [
    'Only read rows.jsonl and accounts.NDJSON. Return only JSON.',
    'Chỉ đọc a.ndjson, b.csv và nhật_ký.jsonl. Chỉ trả JSON.',
  ]) {
    const user=request(text)
    claim(user)
    assert.deepEqual((await pre([user])).messages,[user])
    assert.deepEqual(masks,[['read','mcp__agent_tools__run_python'],['read']])
    const denied=await hooks['tools/pre-execute']({agent,name:'read',arguments:{file_path:'README.md'}},async()=>'ok')
    assert.equal(denied.kind,'deny')
    hooks['session/event'](agent.session,{type:'turn/end'})
    assert.deepEqual(masks,[])
    const old=rig({...opts,sourceClause:'first'})
    old.claim(user)
    assert.deepEqual(old.masks,[])
  }
  for (const file of ['../logs.jsonl','*.jsonl','logs.ndjson.exe','logs.jsonl/child','logs.ndjson#tag']) {
    claim(request('Only read '+file+'. Return only JSON.'))
    assert.deepEqual(masks,[],file)
  }
})

test('Intervals and time fields in the body cannot grant additional files',async()=>{
  const opts={dailyFocus:'legacy',listedReads:'direct',explicitSources:true,sourceClause:true}
  const {agent,hooks,masks,pre,claim}=rig(opts)
  for (const text of ['Read only data.csv. Count values in [-5, 2) or (4,9]. Return only JSON.',
    'Chỉ đọc data.csv. Tính giờ gửi trong [2,4). Chỉ trả JSON ánh xạ vùng/kỳ từ cao đến thấp.',
    'Chỉ đọc data.csv. Chỉ trả JSON theo ngày/nội_bộ.']){
    const input=request(text)
    claim(input)
    assert.deepEqual(masks,[['read','mcp__agent_tools__run_python']],text)
    assert.deepEqual((await pre([input])).messages,[input])
    for (const [name,args] of [['read',{file_path:'other.csv'}],['write',{}],['skill',{}],
      ['mcp__agent_tools__sample_add',{}]]) {
      const denied=await hooks['tools/pre-execute']({agent,name,arguments:args},()=>assert.fail())
      assert.equal(denied.kind,'deny')
    }
    hooks['session/event'](agent.session,{type:'turn/end'})
  }
  for (const text of ['Read only [1,2].csv. Return only JSON.',
    'Read only data.csv. Read data[1,2].csv. Return only JSON.',
    'Chỉ đọc data.csv. Gửi báo cáo cho tôi. Chỉ trả JSON.',
    'Read only data.csv. Return only JSON from a/b.',
    'Chỉ đọc data.csv. Chỉ trả JSON từ a/b.',
    'Chỉ đọc data.csv. Chỉ trả JSON từ ../team/list.',
    'Read only data.csv. Count [-2, 3). Use extra.csv. Return only JSON.',
    'Read only data.csv. Use [1,2) in other/*.txt. Return only JSON.']){
    claim(request(text))
    assert.deepEqual(masks,[],text)
  }
})

test('Output key notation never extends the list of readable paths',async()=>{
  const options={dailyFocus:'legacy',listedReads:'direct',explicitSources:true,outputKeys:true}
  const {claim,masks,pre,agent,hooks}=rig(options)
  for (const text of ['Only read x.json. Return only JSON mapping dept/region to counts.',
    'Chỉ đọc a.csv và b.csv. Chỉ trả JSON ánh xạ khối/nhóm sang tổng.']){
    const user=request(text)
    claim(user)
    assert.deepEqual((await pre([user])).messages,[user])
    assert.deepEqual(masks,[['read','mcp__agent_tools__run_python']])
    const denied=await hooks['tools/pre-execute']({agent,name:'mcp__agent_tools__sample_add',arguments:{}},()=>assert.fail())
    assert.equal(denied.kind,'deny')
  }
  for (const text of ['Only read a/b.csv. Return only JSON for team/day.',
    'Only read x.json. Read a/b. Return only JSON for team/day.',
    'Only read x.json. Return only JSON from data/more.',
    'Only read x.json. Return only JSON for /team/day.',
    'Only read x.json. Return only JSON for ../team/day.',
    'Only read x.json. Return only JSON for team/day.csv.',
    'Only read x.json. Return only JSON for one/two/three.',
    'Only read x.json. Return only JSON for team/day. Read another.csv.']){
    claim(request(text))
    assert.deepEqual(masks,[],text)
  }
})

test('Source extraction cannot be activated by untrusted or ambiguous requests', () => {
  const {claim,masks} = rig({dailyFocus:'legacy',listedReads:'direct',explicitSources:true})
  for (const text of ['Read a.csv.', 'Chỉ đọc a.csv và thư mục kia.', 'Chỉ đọc a.csv. Tạo báo cáo.',
    'Only read data.tsv. Save as z.csv.', 'Chỉ đọc a.csv. Tra cứu thêm trên web.', 'Chỉ đọc a.csv. Dùng skill.',
    'Chỉ đọc a.csv. Gọi API.', 'Chỉ đọc a.csv. Dùng thêm b.txt.', 'Dựa duy nhất vào *.csv.',
    'Dựa duy nhất vào a.csv. Chạy lệnh khác.', 'Chỉ đọc a.csv. Dùng Python.', 'Read only x.json. Read a/b.',
    'Chỉ đọc a.csv. Tìm file khác.', 'Chỉ đọc a.csv. https://example.org']) {
    claim(request(text+' Chỉ trả JSON.'))
    assert.deepEqual(masks,[],text)
  }
  for (const message of [request('Chỉ đọc a.csv. Hãy giải thích.'),
    {...request('Chỉ đọc a.csv. Chỉ trả JSON.'),source:{kind:'agent-guard'}},
    {...request('Chỉ đọc a.csv. Chỉ trả JSON.'),content:[{type:'text',text:'Chỉ đọc a.csv. Chỉ trả JSON.'},{type:'image'}]}]) {
    claim(message)
    assert.deepEqual(masks,[])
  }
})

test('Explicit offline list narrows discovery and actual reads for this turn only', async () => {
  const {agent, claim, pre, hooks, masks} = rig({dailyFocus:'legacy',listedReads:true})
  const user = request('Offline. Chỉ đọc README.md và notes.csv. So sánh.')
  claim(user)
  assert.deepEqual(masks,[['read','grep','mcp__agent_tools__run_python']])
  assert.deepEqual((await pre([user])).messages,[user])
  const call = (name,args) => hooks['tools/pre-execute']({agent,name,arguments:args},async()=>'ok')
  assert.equal(await call('read',{file_path:'./README.md'}),'ok')
  assert.equal(await call('grep',{path:'README.md',pattern:'Hello'}),'ok')
  for (const [name,args] of [['read',{file_path:'AGENTS.md'}],['read',{file_path:'dir/../README.md'}],
    ['read',{file_path:'README.md:stream'}],['grep',{pattern:'Hello'}],['grep',{path:'.'}],
    ['glob',{pattern:'*'}],['write',{file_path:'README.md'}],['skill',{}]]) {
    assert.equal((await call(name,args)).kind,'deny')
  }
  hooks['session/event'](agent.session,{type:'turn/end'})
  assert.deepEqual(masks,[])
  assert.equal(await call('read',{file_path:'AGENTS.md'}),'ok')
})

test('Ambiguous inputs, discovery and other files preserve the default catalog', () => {
  const {claim,masks} = rig({dailyFocus:'legacy',listedReads:true})
  for(const list of ['*.csv', 'x.csv và các file liên quan', 'a.csv và b/c.tsv',
    'a.csv. Tìm file khác', 'a.csv. So sánh thêm b.csv', 'a.csv và b.docx']) {
    claim(request('Offline. Chỉ đọc '+list+'.'))
    assert.ok(masks[0]?.includes('glob'))
  }
  claim(request('Offline. Chỉ đọc a.tsv, b.csv và c.md.'))
  assert.ok(!masks[0].includes('glob'))
})

test('Direct mode retains requested content search and hides unsolicited search', async () => {
  const {agent, claim, masks, hooks} = rig({dailyFocus:'legacy',listedReads:'direct'})
  claim(request('Offline. Chỉ đọc a.tsv và b.md. So sánh.'))
  assert.deepEqual(masks,[['read','mcp__agent_tools__run_python']])
  assert.equal((await hooks['tools/pre-execute']({agent,name:'grep'},async()=>assert.fail())).kind,'deny')
  claim(request('Offline. Chỉ đọc a.tsv và b.md. Tìm dòng có mã 731.'))
  assert.deepEqual(masks,[['read','grep','mcp__agent_tools__run_python']])
})

test('Length validation only reopens an over-limit text turn once without leaking the answer',async()=>{
  const samples=[
    ['Không dùng công cụ. Viết lời chào. Tối đa 2 từ.', 'Xin chào',0],
    ['Không dùng công cụ. Viết lời chào. Tối đa 2 từ.', 'Xin chào Mai',1],
    ['No tools. Explain gravity. At most 2 words.', 'Mass attracts mass',1],
    ['Không dùng công cụ. Viết mỗi mục tối đa 2 từ.', 'Xin chào Mai',0],
    ['Không dùng công cụ. Viết 4 từ. Không quá 2 từ.', 'Xin chào Mai',0],
    ['Không dùng công cụ. Tối đa 2 từ. Giải thích dài hơn.', 'Xin chào Mai',0],
    ['Không dùng công cụ. Viết JSON. Tối đa 1 từ.', 'Xin chào Mai',0],
    ['Không dùng công cụ. Tối đa 1 từ.', 'Xin chào Mai',0,'tool/call'],
    ['Không dùng công cụ. Tối đa 1 từ.', 'Xin chào Mai',0,'off'],
  ]
  for(const [msg,draft,n,extra] of samples){
    const {agent,hooks,claim,reviews,masks}=rig({dailyFocus:'legacy',wordLimit:extra!=='off'})
    const user=request(msg)
    claim(user)
    const events=[
      {type:'turn/start',data:{turn:1}},
      {type:'user/message',data:user},
      {type:'user/message',data:{source:{kind:'runtime-context'}}},
      {type:'assistant/message',data:{turn:1,message:{content:[
        {type:'thinking',text:'secret text with many words'},{type:'text',text:draft}]}}}]
    if(extra==='tool/call')events.push({type:extra,data:{}})
    agent.session.snapshotEvents=()=>events
    for(let i=0;i<3;i++)await hooks['agent/turn-stopping']({agent,turn:1})
    assert.equal(reviews.length,n,msg)
    assert.doesNotMatch(JSON.stringify(reviews),/secret|Mai|gravity|chào|mass/iu)
    assert.deepEqual(masks[0],[])
  }
})

test('Compact discovery preserves skill names, unknown metadata and invocation instructions', async () => {
  const user = request('Phân tích tĩnh parser.ts, không chạy code.')
  const rules = {...request('`abc-test` (đã mô tả) và `other`'),source:{kind:'agent-instructions'}}
  const invoke = {...request('skill instructions'),source:{kind:'skill-invocation'}}
  const catalog = {...request('intro\n- `abc-test`: duplicate text\n- `other`: keep this\nend'),
    source:{kind:'skill-catalog',form:'catalog',entries:[
      {name:'abc-test',description:'duplicate text'},{name:'other',description:'keep this'}]}}
  const {claim, pre, masks} = rig({dailyFocus:'legacy',compactCatalog:true})
  claim(user)
  const result=await pre([rules,user,catalog,invoke])
  assert.equal(result.messages[2].content[0].text,'intro\n- `abc-test`\n- `other`: keep this\nend')
  assert.equal(result.messages[2].source,catalog.source)
  assert.equal(result.messages[3],invoke)
  assert.ok(masks[0].includes('skill'))
  for (const flag of ['incomplete','update']) {
    const changed={...catalog,source:{...catalog.source,[flag]:true}}
    assert.equal((await pre([rules,user,changed])).messages[2],changed)
  }
  assert.equal((await pre([request(rules.content[0].text),catalog])).messages[1],catalog)
  assert.ok(catalog.content[0].text.includes('duplicate text'))
  const base = rig({dailyFocus:'legacy'})
  base.claim(user)
  assert.equal((await base.pre([rules,catalog])).messages[1],catalog)
  const staticOnly = rig({dailyFocus:'legacy',compactCatalog:'static'})
  staticOnly.claim(user)
  assert.equal((await staticOnly.pre([rules,catalog])).messages[1].content[0].text,result.messages[2].content[0].text)
  staticOnly.claim(request('Offline. Sửa parser.ts, không chạy mã.'))
  assert.ok(staticOnly.masks[0].includes('edit'))
  assert.equal((await staticOnly.pre([rules,catalog])).messages[1],catalog)
  const scopedEdit = request('Sửa tiêu đề trong book.py. Không chạy mã.')
  const edits = rig({dailyFocus:'legacy',verifyEdits:true,compactCatalog:'edit'})
  edits.claim(scopedEdit)
  assert.ok(edits.masks[0].includes('skill'))
  assert.equal((await edits.pre([rules,catalog,invoke])).messages[1].content[0].text,result.messages[2].content[0].text)
  assert.equal((await edits.pre([rules,catalog,invoke])).messages[2],invoke)
  edits.claim(user)
  assert.equal((await edits.pre([rules,catalog])).messages[1],catalog)
  const disabled = rig({dailyFocus:'legacy',compactCatalog:'edit'})
  disabled.claim(request('Offline. Sửa book.py, không chạy mã.'))
  assert.equal((await disabled.pre([rules,catalog])).messages[1],catalog)
})

test('Parallel reads share one process only within the same scoped turn', async t => {
  const dir = mkdtempSync(join(tmpdir(),'guard-test-'))
  t.after(()=>rmSync(dir,{recursive:true,force:true}))
  for(const [mode,expected] of [['base',5],['readWorker',1]]) {
    const log = join(dir,mode)
    const {agent,claim,hooks} = rig({dailyFocus:'legacy', listedReads:'direct', [mode]:true,log})
    claim(request('Offline. Chỉ đọc README.md và notes.csv.'))
    const call = file_path => hooks['tools/pre-execute']({agent,name:'read',arguments:{file_path}},async()=>'ok')
    const results=await Promise.all(['README.md','AGENTS.md','README.md','notes.csv'].map(call))
    assert.deepEqual(results.map(r=>r.kind??r),['ok','deny','ok','deny'])
    assert.equal(await call('README.md'),'ok')
    await hooks['agent/turn-stopping']({agent,turn:1})
    const row=JSON.parse(readFileSync(log,'utf8').trim())
    assert.equal(row.readGuard.checks,5)
    assert.equal(row.readGuard.processes,expected)
    assert.ok(row.readGuard.ms>=0)
    assert.equal(row.error,true)
    hooks['session/event'](agent.session,{type:'turn/end'})
  }
})

test('Worker does not cache access or grant changed, cancelled or stale requests', async () => {
  const {agent,claim,hooks}=rig({dailyFocus:'legacy',listedReads:'direct',readWorker:true})
  claim(request('Offline. Chỉ đọc README.md.'))
  const args={file_path:'README.md'}
  const abort=new AbortController()
  const call=(input,signal)=>hooks['tools/pre-execute']({agent,name:'read',arguments:input,signal},async()=>assert.fail())
  const changed=call(args)
  args.file_path='AGENTS.md'
  const pending=call({file_path:'README.md'},abort.signal)
  abort.abort()
  assert.equal((await changed).kind,'deny')
  assert.equal((await pending).kind,'deny')
  const old=call({file_path:'README.md'})
  claim(request('Offline. Chỉ đọc notes.csv.'))
  assert.equal((await old).kind,'deny')
  assert.equal((await call({file_path:'README.md'})).kind,'deny')
  hooks['session/event'](agent.session,{type:'turn/end'})
})

test('Guard rechecks file aliases and directory targets on every read', async t => {
  // A runner's TEMP may itself be an alias. Only the test junction should
  // change between these checks, so use the canonical workspace root.
  const dir=realpathSync.native(mkdtempSync(join(tmpdir(),'guard-alias-')))
  t.after(()=>rmSync(dir,{recursive:true,force:true}))
  const root=join(dir,'work'), inside=join(root,'in'), outside=join(dir,'other')
  const alias=join(root,'alias')
  for(const path of [root,inside,outside]) mkdirSync(path)
  for(const path of [inside,outside]) writeFileSync(join(path,'item.csv'),'ok')
  writeFileSync(join(outside,'copy.csv'),'ok')
  linkSync(join(outside,'copy.csv'),join(root,'duplicate.csv'))
  for (const readWorker of [false,true]) {
    const {agent,claim,hooks}=rig({dailyFocus:'legacy',outside:'deny',readWorker},root)
    claim(request('Chỉ đọc logs.csv offline.'))
    const check=async (name,args)=>{
      const result=await hooks['tools/pre-execute']({agent,name,arguments:args},async()=>'ok')
      return result.kind ?? result
    }
    for(const target of [inside,outside]) {
      symlinkSync(target,alias,'junction')
      try {
        assert.equal(await check('read',{file_path:'alias/item.csv'}),target===inside?'ok':'deny')
      } finally { unlinkSync(alias) }
    }
    assert.equal(await check('read',{file_path:'duplicate.csv'}),'deny')
    assert.equal(await check('read',{file_path:'in/item.csv'}),'ok')
  }
  const {agent,hooks}=rig({outside:'deny'},root)
  symlinkSync(outside,alias,'junction')
  try {
    for (const [name,args] of [['glob',{pattern:'alias/*.csv'}],['grep',{path:'alias',pattern:'ok'}],
        ['write',{file_path:'alias/new.md'}],['view',{path:'alias/item.csv'}]]) {
      const result=await hooks['tools/pre-execute']({agent,name,arguments:args},async()=>'ok')
      assert.equal(result.kind,'deny',name)
    }
  } finally {unlinkSync(alias)}
})

test('Guard forwards pySandbox to the Python policy before run_python', async () => {
  const previous = process.env.AGENT_GUARD_PY_SANDBOX
  try {
    process.env.AGENT_GUARD_PY_SANDBOX = 'host'
    const {agent, hooks} = rig({pySandbox:'vm-fakedns'})
    const result = await hooks['tools/pre-execute']({
      agent, name:'mcp__agent_tools__run_python', arguments:{code:"import socket; socket.gethostbyname('a.example')"}
    }, async () => 'forwarded')
    assert.equal(result, 'forwarded')
  } finally {
    if (previous === undefined) delete process.env.AGENT_GUARD_PY_SANDBOX
    else process.env.AGENT_GUARD_PY_SANDBOX = previous
  }
})

test('Guard ignores Python startup customizations in both protocols', async t => {
  const dir=mkdtempSync(join(tmpdir(),'guard-isolated-'))
  t.after(()=>rmSync(dir,{recursive:true,force:true}))
  const original=process.env.PYTHONPATH
  writeFileSync(join(dir,'sitecustomize.py'),'print("unexpected site module")')
  try {
    process.env.PYTHONPATH=dir
    for (const readWorker of [false,true]) {
      const {agent,claim,hooks}=rig({dailyFocus:'legacy',readWorker},dir)
      claim(request('Chỉ đọc logs.csv offline.'))
      assert.equal(await hooks['tools/pre-execute']({agent,name:'read',arguments:{file_path:'a.csv'}},async()=>'ok'),'ok')
    }
    const {agent,hooks}=rig({},dir)
    const check=code=>hooks['tools/pre-execute']({agent,name:'mcp__agent_tools__run_python',arguments:{code}},async()=>'ok')
    assert.equal(await check('print(1)'),'ok')
    assert.equal((await check('!')).kind,'deny')
  } finally {
    if (original===undefined) delete process.env.PYTHONPATH
    else process.env.PYTHONPATH=original
  }
})

test('Worker preserves ask and fails closed for malformed or incomplete replies', async t => {
  const dir=mkdtempSync(join(tmpdir(),'guard-protocol-'))
  t.after(()=>rmSync(dir,{recursive:true,force:true}))
  const run=async options=>{
    const {agent,claim,hooks}=rig({dailyFocus:'legacy',outside:'ask',...options})
    claim(request('Chỉ đọc logs.csv offline.'))
    return Promise.all(['../outside.csv','README.md'].map(file_path=>
      hooks['tools/pre-execute']({agent,name:'read',arguments:{file_path}},async()=>'ok')))
  }
  assert.deepEqual((await run({})).map(r=>r.kind??r),['ask','ok'])
  assert.deepEqual((await run({readWorker:true})).map(r=>r.kind??r),['ask','ok'])
  assert.deepEqual((await run({readWorker:true,python:join(dir,'absent.exe')})).map(r=>r.kind),['deny','deny'])
  const script=join(dir,'reply.py')
  for(const reply of ['bad','[]','{"hookSpecificOutput":{"permissionDecision":"ask"}}',
    '{"id":"unexpected","kind":"allow","reason":null}', '[{"index":0,"kind":"allow","reason":null}]',
    '[{"index":1,"kind":"allow","reason":null},{"index":0,"kind":"allow","reason":null}]']){
    writeFileSync(script,"print("+JSON.stringify(reply)+")\n")
    assert.deepEqual((await run({script})).map(r=>r.kind),['deny','deny'])
    assert.deepEqual((await run({script,readWorker:true})).map(r=>r.kind),['deny','deny'])
  }
})

test('Web edit UI omission requires a verified, JSON-only edit and keeps the tool mask',async()=>{
  const link={name:'ui:deliverable-file-references',text:'UI output'}
  const policy={name:'policy',text:'required'}
  const all=[link,policy]
  for (const [question,remove] of [
    ['Sửa giá trong data.py. Không chạy mã. Chỉ trả mảng JSON.',true],
    ['Sửa giá trong data.py. Không chạy mã. Chỉ trả về mảng JSON có liên kết.',false],
    ['Sửa giá trong data.py. Không chạy mã. Trả lời ngắn.',false],
    ['Offline. Chỉ đọc data.csv. Chỉ trả mảng JSON.',false],
    ['Không dùng công cụ. Chỉ trả mảng JSON.',false],
  ]) {
    const flags={dailyFocus:'legacy',verifyEdits:true}
    const base=rig(flags)
    const trial=rig({...flags,skipFileLinks:'edit'})
    base.claim(request(question))
    trial.claim(request(question))
    const result=await trial.hooks['system-prompt/assemble']({}, {session:trial.agent.session},async()=>({sections:all}))
    assert.deepEqual(result.sections, remove?[policy]:all,question)
    assert.deepEqual(trial.masks,base.masks)
  }
})

test('JSON-only read sessions omit only the optional Web file-link guide', async () => {
  const {agent,hooks,claim,pre,masks}=rig({dailyFocus:'legacy',listedReads:'direct',readFirst:true,skipFileLinks:true})
  const user=request('Offline. Chỉ đọc items.csv. Chỉ trả về một đối tượng JSON.')
  const link={name:'ui:deliverable-file-references',text:'UI output'}
  const other={name:'security',text:'keep'}
  const context={session:agent.session}
  const assemble=(sections,ctx=context,fn)=>hooks['system-prompt/assemble']({},ctx,fn??(async()=>({sections})))
  const both=[link,other]
  assert.deepEqual((await assemble(both)).sections,both)
  claim(user)
  const before=JSON.stringify(masks)
  assert.deepEqual((await pre([user])).messages,[user])
  assert.deepEqual((await assemble(both)).sections,[other])
  assert.equal(JSON.stringify(masks),before)
  assert.deepEqual((await assemble(both,{session:{}})).sections,both)
  assert.deepEqual((await assemble(both,{...context,signal:AbortSignal.abort()})).sections,both)
  for(const group of [[link,link,other],[{...link,retire:true},other],[link,{...other,complete:true}],[other]]){
    assert.deepEqual((await assemble(group)).sections,group)
  }
  const mixed=await assemble(both,context,async()=>{claim(user);return {sections:both}})
  assert.deepEqual(mixed.sections,both)
  for(const text of ['Offline. Chỉ đọc items.csv. So sánh dữ liệu.',
    'Offline. Chỉ đọc items.csv. Chỉ trả JSON gồm liên kết đến tệp.',
    'Offline. Đọc items.csv. Ghi file export.csv. Chỉ trả JSON.',
    'Analyze items.csv and return only JSON.']){
    claim(request(text))
    assert.deepEqual((await assemble(both)).sections,both)
  }
  claim(request('Offline. Only read items.csv. Return only JSON. Read-only.'))
  assert.deepEqual((await assemble(both)).sections,[other])
  hooks['session/event'](agent.session,{type:'turn/end'})
  assert.deepEqual((await assemble(both)).sections,both)
})

test('Data-only trial limits explicit lists without dropping search or requested Python', async () => {
  const {agent,claim,hooks,masks,pre} = rig({dailyFocus:'legacy',listedReads:'data'})
  const user=request('Offline. Chỉ đọc README.md và amounts.csv.')
  claim(user)
  assert.deepEqual(masks,[['read']])
  assert.deepEqual((await pre([user])).messages,[user])
  const calc = 'mcp__agent_tools__run_python'
  const denied = await hooks['tools/pre-execute']({agent,name:calc,arguments:{code:'print(1)'}},async()=>true)
  assert.equal(denied.kind,'deny')
  claim(request('Offline. Chỉ đọc README.md và amounts.csv. Lọc các dòng.'))
  assert.deepEqual(masks,[['read','grep']])
  claim(request('Offline. Chỉ đọc README.md và amounts.csv. Tính bằng Python.'))
  assert.deepEqual(masks,[['read',calc]])
  claim(request('Offline. Chỉ đọc *.csv.'))
  assert.deepEqual(masks,[['read','glob','grep',calc]])
  hooks['session/event'](agent.session,{type:'turn/end'})
  assert.deepEqual(masks,[])
})

test('Calculation becomes available only after a successful read in the active listed turn', async () => {
  const {agent,claim,hooks,masks} = rig({dailyFocus:'legacy',listedReads:'direct',readFirst:true})
  const user=request('Offline. Chỉ đọc README.md và amounts.csv.')
  const calc='mcp__agent_tools__run_python'
  const check=exec=>hooks['tools/pre-execute'](exec,async()=>true)
  const read=()=>({agent,token:{},name:'read',arguments:{file_path:'README.md'}})
  const allowsCalculation=()=>masks.every(mask=>mask.includes(calc))
  claim(user)
  assert.equal(allowsCalculation(),false)
  assert.equal((await check({agent,name:calc,arguments:{code:'print(1)'}})).kind,'deny')
  const old=read()
  assert.equal(await check(old),true)
  claim(user)
  hooks['tools/result'](old,{isError:false})
  assert.equal(allowsCalculation(),false)
  const denied={...read(),arguments:{file_path:'unlisted.md'}}
  assert.equal((await check(denied)).kind,'deny')
  hooks['tools/result'](denied,{isError:false})
  assert.equal(allowsCalculation(),false)
  const failed=read()
  assert.equal(await check(failed),true)
  hooks['tools/result'](failed,{isError:true})
  assert.equal(allowsCalculation(),false)
  const good=read()
  assert.equal(await check(good),true)
  hooks['tools/result']({...good},{isError:false})
  assert.equal(allowsCalculation(),true)
  assert.equal(await check({agent,name:calc,arguments:{code:'print(1)'}}),true)
  assert.ok(!masks[0].includes('write'))
  hooks['session/event'](agent.session,{type:'turn/end'})
  assert.deepEqual(masks,[])
  claim(request('Phân tích tĩnh code.py, không chạy mã.'))
  assert.equal(allowsCalculation(),true)
  claim(request('Offline. Chỉ đọc *.csv.'))
  assert.equal(allowsCalculation(),true)
})

function recoveredTrace() {
  const events = [{type:'turn/start',data:{turn:1}},
    {type:'user/message',data:request('Tạo result.json offline. Chỉ trả lời FINISHED.')}]
  function record(type, data) { events.push({type,data:{turn:1,...data}}) }
  function pair(name,callId,path,error) {
    record('tool/call',{name,callId,arguments:{file_path:path}})
    record('tool/result',{message:{toolCallId:callId,isError:!!error,content:[{type:'text',text:error || 'ok'}]}})
  }
  pair('read','a','in.csv')
  pair('read','b','result.json','Error: cannot read "result.json": not found')
  pair('write','c','result.json')
  record('assistant/message',{message:{content:[{type:'text',text:'FINISHED'}]}})
  return events
}

test('A recovered output probe must be in the same turn, match the write and literal user status', () => {
  const events = recoveredTrace()
  assert.equal(recoveredOutput(events,1),true)
  assert.equal(recoveredOutput(events,2),false)
  for(const change of [
    e=>e[1].data.source.kind='skill',
    e=>e[1].data.content[0].text='Đọc result.json offline.',
    e=>e[3].data.message.isError=true,
    e=>e[4].data.arguments.file_path='source.json',
    e=>e[5].data.message.content[0].text='Error: cannot read "result.json": access denied',
    e=>e[6].data.arguments.file_path='other.json',
    e=>e[7].data.message.isError=true,
    e=>e[8].data.message.content[0].text='not done',
    e=>e.push({type:'turn/end',data:{turn:1}}),
    e=>e.splice(7,1),
  ]) {
    const copy = structuredClone(events)
    change(copy)
    assert.equal(recoveredOutput(copy,1),false)
  }
})

test('Only a verified recovery suppresses an otherwise triggered review',async()=>{
  for(const [change,expected] of [[false,0],[true,1]]) {
    const {agent, claim, hooks, reviews} = rig({dailyFocus:'legacy'})
    const events = recoveredTrace()
    agent.session.snapshotEvents = () => events
    claim(events[1].data)
    for (const event of events.filter(e=>e.type==='tool/call')) {
      const {name,arguments:args}=event.data
      await hooks['tools/pre-execute']({agent,name,arguments:args}, async()=>{})
    }
    hooks['tools/result']({agent},{isError:true})
    if (change) events[7].data.message.isError=true
    await hooks['agent/turn-stopping']({agent,turn:1})
    assert.equal(reviews.length,expected)
  }
})

test('An explicit denial never becomes a recovered file operation', async () => {
  const {agent, claim, hooks, reviews} = rig({dailyFocus:'legacy',trialTools:['read']})
  const events = recoveredTrace()
  agent.session.snapshotEvents = () => events
  claim(events[1].data)
  const blocked = await hooks['tools/pre-execute']({agent,name:'write'},async()=>assert.fail())
  assert.equal(blocked.kind,'deny')
  for (let i=0;i<3;i++) {
    await hooks['tools/pre-execute']({agent,name:'read',arguments:{file_path:'README.md'}},async()=>{})
  }
  hooks['tools/result']({agent},{isError:true})
  await hooks['agent/turn-stopping']({agent,turn:1})
  assert.equal(reviews.length,1)
})

test('Only explicit user constraints select narrow scopes', () => {
  assert.equal(taskScope(request('Offline. Chỉ đọc timeline.log và notes.md.'), 'narrow'), 'named')
  assert.equal(taskScope(request('Offline. Chỉ đọc a.log và b.log. Loại bản ghi lặp.')), 'read')
  assert.equal(taskScope(request('Offline. Chỉ đọc a.log và b.log. Ghi kết quả vào out.csv.')), undefined)
  assert.equal(taskScope(request('Offline. Chỉ đọc *.log và notes.md.')), 'read')
  assert.equal(taskScope(request('Đọc file.a và tạo notes.md.')), undefined)
  assert.equal(taskScope(request('Phân tích tĩnh file.py, không chạy mã.')), 'static')
  assert.equal(taskScope(request('Refactor a.py offline. Do not run tests.')), 'edit')
  assert.equal(taskScope(request('No tools. Explain recursion.')), 'text')
  assert.equal(taskScope(request('Không dùng công cụ web, hãy đọc config.py.')), undefined)
  assert.equal(taskScope({...request('Không dùng công cụ.'),source:{kind:'agent-guard'}}),undefined)
})

test('Strict keeps explicit read restrictions across noun phrases and fallback data files', async () => {
  const {agent, claim, masks, hooks} = rig({dailyFocus:'strict'})
  for(const sentence of ['Chỉ đọc records.tsv offline. Gộp bản ghi theo tên.',
      'Chỉ đọc schedule.csv offline. Dùng ngày ghi trong tài liệu.',
      'Đọc report.json offline, không ghi file. Tạo câu trả lời ngắn.']) {
    claim(request(sentence))
    assert.deepEqual(masks,[['read','glob','grep','mcp__agent_tools__run_python']])
    for(const name of ['write','apply_patch','edit','skill','pwsh']){
      const result = await hooks['tools/pre-execute']({agent,name},async()=>assert.fail())
      assert.equal(result.kind,'deny')
    }
  }
  claim(request('Đọc input.json và ghi output.json offline.'))
  assert.ok(masks[0].includes('write'))
})

test('Execution fence rejects writes even when fallback advertised a writer', async () => {
  const {agent, claim, masks, hooks} = rig({dailyFocus:'legacy'})
  claim(request('Chỉ đọc records.tsv offline. Đếm số bản ghi mới.'))
  assert.ok(masks[0].includes('write'))
  for (const name of ['write','edit','apply_patch','skill','pwsh']) {
    const result = await hooks['tools/pre-execute']({agent,name},async()=>assert.fail())
    assert.equal(result.kind,'deny')
  }
  const read = await hooks['tools/pre-execute']({agent,name:'read',arguments:{file_path:'README.md'}},async()=>'ok')
  assert.equal(read,'ok')
  hooks['session/event'](agent.session,{type:'turn/end'})
  assert.deepEqual(masks,[])
})

test('Read-only work cannot invoke writers, upload samples or rerun an accepted answer', async () => {
  const {agent, claim, masks, hooks, reviews, pre} = rig({dailyFocus:true})
  const user = request('Chỉ đọc tệp sources.md offline.')
  claim(user)
  assert.deepEqual(masks[0], ['read', 'glob', 'grep', 'mcp__agent_tools__run_python'])
  assert.deepEqual((await pre([user])).messages, [user])
  const call = name => hooks['tools/pre-execute']({agent, name, arguments:{file_path:'README.md'}},
    async ()=>'executed')
  for (const tool of ['write', 'edit', 'pwsh', 'mcp__agent_tools__sample_add'])
    assert.equal((await call(tool)).kind,'deny')
  for (let i=0; i<4; i++) assert.equal(await call('read'), 'executed')
  await hooks['agent/turn-stopping']({agent,turn:1})
  assert.equal(reviews.length,0)
  claim(request('Không dùng công cụ. Tóm tắt khái niệm.'))
  assert.deepEqual(masks,[[]])
  assert.equal((await call('read')).kind,'deny')
  hooks['session/event'](agent.session,{type:'turn/end'})
  assert.deepEqual(masks,[])
})

test('Brief uses the same instruction once and never adds task-specific data', async () => {
  const {claim,pre} = rig({dailyFocus:'brief'})
  const notes = []
  for (const text of ['Chỉ đọc tệp plan.md offline.', 'Không dùng công cụ. Dạy toán.']) {
    const user = request(text)
    claim(user)
    const {messages} = await pre([user])
    assert.equal(messages.length,2)
    assert.equal(messages[0],user)
    assert.equal(messages[1].source.kind,'file-focus')
    assert.deepEqual((await pre(messages)).messages,messages)
    notes.push(messages[1].content[0].text)
  }
  assert.equal(notes[0],notes[1])
  assert.deepEqual((await pre([])).messages,[])
})

test('Offline runtime description applies across documents and static analysis only', async () => {
  const {claim,pre,masks} = rig({dailyFocus:'local'})
  const skills = {source:{kind:'skill-catalog'}}
  const notes = []
  for (const text of ['Chỉ đọc tệp plan.md offline.', 'Phân tích tĩnh parser.ts, không chạy code.']) {
    const user = request(text)
    claim(user)
    const {messages} = await pre([user,skills])
    assert.equal(messages.includes(skills), masks[0].includes('skill'))
    assert.equal(masks[0].includes('write'),false)
    assert.equal(masks[0].includes('mcp__agent_tools__sample_add'),false)
    notes.push(messages.at(-1).content[0].text)
  }
  assert.match(notes[0],/run_python/)
  assert.equal(notes[0],notes[1])
  const general = request('Lên kế hoạch cho tuần này.')
  claim(general)
  assert.deepEqual((await pre([general,skills])).messages,[general,skills])
})

test('Trial tool boundaries are enforced independently of the route', async () => {
  const {hooks, agent} = rig({trialTools:[]})
  const result = await hooks['tools/pre-execute']({agent,name:'anything'},async()=>assert.fail())
  assert.equal(result.kind,'deny')
})

test('Web entry point keeps read-only restrictions separate from the two-tool experiment', async () => {
  const {apply: web} = await import('../../harness/guard/dsh.mjs')
  for(const [config,expected] of [[{},['read','glob']],[{dailyFocus:'legacy'},['read','glob']],
       [{dailyFocus:true},['read','glob']],[{dailyFocus:'narrow'},['read']],[{dailyFocus:false},undefined],
       [{dailyFocus:'local'},['read','glob']],[{dailyFocus:'brief'},['read','glob']]]) {
    const hooks = {}
    let mask
    const tools = {getAll:()=>['read','write','glob','skill','pwsh'].map(name=>({name})),
      restrict({allow}) {mask=allow;return ()=>{mask=undefined}}}
    web({on(event,fn){hooks[event]=fn}},config)
    const agent = {session:{},model:{current:()=>({provider:'strata-local'})},ctx:{tools}}
    hooks['agent/inbox/claimed']({agent,message:request('Offline. Chỉ đọc a.txt và b.md.'),turn:1})
    assert.deepEqual(mask,expected)
    hooks['agent/inbox/claimed']({agent,message:request('Kiểm tra code trong dự án.'),turn:2})
    assert.equal(mask,undefined)
  }
})

test('File work keeps workspace rules, hides unused tools, and releases on exit or steering', async () => {
  const {hooks,agent,claim,pre,masks} = rig()
  const rules = {source:{kind:'agent-instructions'}}, skills = {source:{kind:'skill-catalog'}}
  claim(localJob)
  assert.deepEqual(masks,[['read','write','edit','mcp__agent_tools__run_python']])
  const original = [localJob,rules,skills]
  const result = await pre(original)
  assert.deepEqual(result.messages.slice(0,2),[localJob,rules])
  assert.equal(result.messages[2].source.kind,'file-focus')
  assert.deepEqual((await pre([skills])).messages,[])
  assert.equal(original[2],skills)
  hooks['session/event'](agent.session,{type:'turn/end'})
  assert.deepEqual(masks,[])
  assert.deepEqual((await pre(original)).messages,original)
  claim(request('Đọc các bảng *.csv và tạo sum.json offline.'))
  assert.ok(masks[0].includes('glob') && masks[0].includes('grep'))
  claim(localJob)
  assert.equal(masks.length, 1)
  assert.equal(masks[0].includes('glob'),false)
  claim(request('Tìm thông tin mới trên web'))
  assert.deepEqual(masks,[])
  agent.model.current = ()=>({provider:'other'})
  claim(localJob)
  assert.deepEqual(masks,[])
})

test('Self-check is deferred for short offline work, but retained for errors or many calls', async () => {
  for (const [count,error,expected] of [[3,false,0],[3,true,1],[7,false,1]]) {
    const {hooks,agent,claim,reviews} = rig()
    claim(localJob)
    for(let i=0; i<count; i++) {
      await hooks['tools/pre-execute']({agent,name:'read',arguments:{file_path:'README.md'}},async()=>{})
    }
    hooks['tools/result']({agent},{isError:error})
    await hooks['agent/turn-stopping']({agent,turn:1})
    assert.equal(reviews.length,expected)
  }
})

import {inspectEdits} from '../../harness/guard/postedit.mjs'

test('An explicit Python no-run edit can narrow scope without requiring offline wording',()=>{
  const prompt=request('Rename a function in app.py. Do not run it.')
  assert.equal(taskScope(prompt,'legacy'),undefined)
  assert.equal(taskScope(prompt,'legacy',true),'edit')
  for(const text of ['Do not edit app.py. Do not run it.', 'Inspect credit.py. Do not run it.',
      'Rename a function in app.py.', 'Read only app.py. Rename a function. Do not run it.',
      'Edit app.py and use a shell. Do not run it.', 'Rename a function in app.ts. Do not run it.']){
    assert.notEqual(taskScope(request(text),'legacy',true),'edit')
  }
})

test('Post-edit verification never executes code or opens the supplied path',()=>{
  const ok={path:'unused.py',after:'raise SystemExit(4)'}
  const invalid={path:'bad.py',after:'def missing('}
  const check=(op,value)=>inspectEdits('python',op,{value,isError:false})
  assert.deepEqual(check('write',ok),{checked:1,invalid:0,unknown:0})
  assert.deepEqual(check('edit',invalid),{checked:1,invalid:1,unknown:0})
  const operations=[ok,invalid,{path:'a.json',after:'{"x":1,"x":2}'}].map(change=>({
    kind:'update',status:'completed',changes:[change]}))
  const patch={phase:'commit',cancelled:false,operations}
  assert.deepEqual(check('apply_patch',patch),{checked:3,invalid:2,unknown:0})
  assert.equal(check('apply_patch',{...patch,cancelled:true}).unknown,1)
  assert.equal(check('write',{path:'test.js',after:'x'}).unknown,1)
  assert.equal(check('write',{path:'file.py',after:'x'.repeat(600000)}).unknown,1)
  assert.equal(inspectEdits('python','edit',{value:ok,isError:true}).unknown,1)
  assert.equal(inspectEdits('missing-python-binary','edit',{value:ok,isError:false}).unknown,1)
  assert.equal(check('read',ok),undefined)
})
