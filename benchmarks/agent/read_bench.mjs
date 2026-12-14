// Measure pre-execution checks only. No model, credentials, or user files needed.
import assert from 'node:assert/strict'
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { apply } from '../../harness/guard/agent-guard.mjs'

const root=mkdtempSync(join(tmpdir(),'read-bench-'))
const log=join(root,'events.jsonl')
const names=Array.from({length:8},(_,i)=>'item-'+i+'.csv')
const script=fileURLToPath(new URL('../../harness/guard/fs_guard.py',import.meta.url))
async function run(arm,count,round) {
  const hooks={}
  const tools={getAll:()=>[{name:'read'}],restrict:()=>()=>{}}
  const agent={session:{},model:{current:()=>({provider:'strata-local'})},ctx:{tools}}
  apply({on:(key,fn)=>{hooks[key]=fn},workingDirectory:{get:()=>root}},
    {fileFocus:true,listedReads:'direct',dailyFocus:'legacy',outside:'deny',
     readWorker:arm==='worker',script,log,dshDir:root,python:process.env.PYTHON || 'python'})
  const files=names.slice(0,count)
  const message={source:{kind:'user'},content:[{type:'text',text:'Offline. Chỉ đọc '+files.join(', ')+'.'}]}
  hooks['agent/inbox/claimed']({agent,message,turn:1})
  try {
    const started=performance.now()
    for (const file_path of files) {
      const exec={name:'read',agent,arguments:{file_path}}
      const result=await hooks['tools/pre-execute'](exec,async()=>true)
      assert.equal(result,true)
    }
    const ms=Math.round((performance.now()-started)*1000)/1000
    await hooks['agent/turn-stopping']({agent,turn:1})
    const row=JSON.parse(readFileSync(log,'utf8').trim().split('\n').at(-1))
    assert.ok(row.listed && row.scope==='read' && !row.error)
    assert.equal(row.readGuard.checks,count)
    console.log(JSON.stringify({round,arm,count,ms,processes:row.readGuard.processes}))
  } finally {
    hooks['session/event'](agent.session,{type:'turn/end'})
  }
}

try {
  for(const name of names) writeFileSync(join(root,name),'count\n1\n')
  for(let i=0;i<6;i++) for(const n of [1,5,8]) {
    for (const arm of i%2 ? ['worker','bounded'] : ['bounded','worker']) await run(arm,n,i+1)
  }
} finally {
  rmSync(root,{recursive:true,force:true})
}
