// Fresh local CLI trials only. Passive observation, no headers, prompts or IDs on disk.
import { subscribe } from 'node:diagnostics_channel'
import { appendFileSync } from 'node:fs'
import { join } from 'node:path'

const file=join(process.env.DSH_HOME,'budget-counts.jsonl')
const sampling=process.env.DSH_TRIAL_TEMPERATURE==='1'
const effort=process.env.DSH_TRIAL_EFFORT==='1'
const pending=new WeakMap()
subscribe('undici:request:bodyChunkSent',({request,chunk})=>{
  if (request.origin!=='http://127.0.0.1:8088' || request.method!=='POST' ||
      request.path!=='/v1/chat/completions') return
  // Only accept one complete JSON chunk. An ambiguous observation never counts.
  let value=null
  if (!pending.has(request)) {
    try {
      const payload=JSON.parse(typeof chunk==='string'?chunk:Buffer.from(chunk).toString('utf8'))
      const fields=['reasoning_budget_tokens','thinking_token_budget','thinking_budget','thinking_budget_tokens']
      const selected=fields.filter(k=>Object.hasOwn(payload,k))
      if (effort) {
        if (!Object.hasOwn(payload,'reasoning_effort')) value='default'
        else if (['none','high'].includes(payload.reasoning_effort)) value=payload.reasoning_effort
      } else if (sampling) {
        if (!Object.hasOwn(payload,'temperature')) value='default'
        else if (Number.isFinite(payload.temperature)) value=payload.temperature
      } else if (selected.length===0) value=0
      else if (selected.length===1 && selected[0]==='thinking_budget_tokens' &&
               Number.isSafeInteger(payload.thinking_budget_tokens) && payload.thinking_budget_tokens>0)
        value=payload.thinking_budget_tokens
    } catch {}
  }
  pending.set(request,value)
})
subscribe('undici:request:bodySent',({request})=>{
  if (!pending.has(request)) return
  try {appendFileSync(file,JSON.stringify(pending.get(request))+'\n',{mode:0o600})} catch {}
  pending.delete(request)
})
