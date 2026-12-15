// Rebuild restrictions for a new user turn. Never re-issue tool calls or
// replay tool output, generated text, permission decisions or credentials.
import {createHash} from 'node:crypto'

const mutations = new Set(['write','edit','apply_patch'])
const meta = new Set(['agent-instructions','runtime-context','skill-catalog','time-context'])

function continuation(msg) {
  return msg?.source?.kind==='user' && msg.content?.length===1 && msg.content[0].type==='text' &&
    typeof msg.content[0].text==='string' &&
    /^(?:tiếp tục(?: đi)?|continue|resume)[.!]?$/iu.test(msg.content[0].text.normalize('NFC').trim())
}

function signature(name,args) {
  if(typeof args==='string') args=JSON.parse(args)
  if(!args || Array.isArray(args) || typeof args!=='object') return
  return createHash('sha256').update(JSON.stringify([name,args],(_,x)=>
    x && typeof x==='object' && !Array.isArray(x)
      ? Object.fromEntries(Object.entries(x).sort(([a],[b])=>a<b?-1:a>b?1:0)) : x)).digest('hex')
}

export function interrupted(agent,message,turn) {
  if(!continuation(message) || !Number.isSafeInteger(turn) || turn<2) return
  try {
    const history=agent.session.snapshotEvents()
    let end=history.findLastIndex(e=>e.type==='turn/start')
    if(end<0 || history[end].data?.turn!==turn ||
       history.slice(end+1).some(e=>['turn/end','user/message','step/start'].includes(e.type))) return
    const writes=new Set()
    const audit={turns:0,writes:0,uncertain:false,denials:0}
    while(end>0) {
      let i=end-1
      while(i>=0 && !['turn/start','turn/end'].includes(history[i].type)) i--
      if(i<0 || history[i].type!=='turn/end') return
      const last=history[i].data
      if(last.turn!==turn-1-audit.turns || !['aborted','error','max-tokens'].includes(last.reason?.kind)) return
      // An ambiguous or truncated interrupted task cannot grant any tools.
      const closed={audit,closed:true}
      if(++audit.turns>16) return closed
      let first=i-1
      while(first>=0 && !['turn/start','turn/end'].includes(history[first].type)) first--
      if(first<0 || history[first].type!=='turn/start'||history[first].data?.turn!==last.turn) return closed
      let original
      const pending=new Set()
      for(let j=first+1;j<i;j++){
        const {type,data}=history[j]
        if(type==='user/message'){
          if(meta.has(data?.source?.kind)) continue
          if(original || data?.source?.kind!=='user'||data.content?.length!==1 ||
             data.content[0].type!=='text'||typeof data.content[0].text!=='string') return closed
          original=data
        }
        if(type==='approval/asked') audit.uncertain=true
        if(type==='tool/call' && mutations.has(data.name)){
          audit.writes++
          let key
          try { key=signature(data.name,data.arguments) } catch {}
          if(!key || !data.callId || pending.has(data.callId)) audit.uncertain=true
          if(key) writes.add(key)
          pending.add(data.callId)
        }
        if(type==='tool/result' && pending.delete(data.message?.toolCallId) &&
           data.message.isError!==false) audit.uncertain=true
      }
      if(pending.size) audit.uncertain=true
      if(!original) return closed
      if(!continuation(original)){
        return {audit,original,blocks(name,args){
          if(!mutations.has(name)) return false
          if(audit.uncertain) return true
          try {
            const key=signature(name,args)
            return !key || writes.has(key)
          } catch { return true }
        }}
      }
      end=first
    }
  } catch {
    return {closed:true,audit:{turns:0,writes:0,uncertain:true,denials:0}}
  }
}
