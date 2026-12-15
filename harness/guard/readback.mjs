// Only compare finished dsh events. No extra filesystem access or model messages.
import { complete } from './read-text.mjs?rev=33'
import { inspectChanges } from './postedit.mjs?rev=33'

export function verifiedReadback(agent,turn,audit,python) {
  if (audit?.turns!==1 || !audit.writes || audit.uncertain || audit.denials) return
  try {
    const events=agent.session.snapshotEvents()
    const now=events.findLastIndex(e=>e.type==='turn/start')
    const start=events.findLastIndex((e,i)=>i<now && e.type==='turn/start')
    if (start<0 || events[start].data.turn!==turn-1 || events[now].data.turn!==turn) return
    const changes=new Map(), reads=new Map(), pending=new Map(), ids=new Set()
    let draft, ended=false, writes=0
    for (let i=start+1;i<events.length;i++) {
      const {type,data}=events[i]
      if (type==='approval/asked') return
      if (type==='turn/end') {
        if (i>=now || ended || pending.size || data.turn!==turn-1 ||
            !['aborted','error','max-tokens'].includes(data.reason.kind)) return
        ended=true
      }
      if (i===now && !ended) return
      if (type==='assistant/message' && i>now) {
        if (data.turn!==turn) return
        draft=data.message.content.filter(b=>b.type==='text').map(b=>b.text).join('')
      }
      if (type!=='tool/call' && type!=='tool/result') continue
      if (data.turn!==(i<now ? turn-1 : turn) || (ended && i<now)) return
      if (type==='tool/call') {
        if (!data.callId || ids.has(data.callId) || (i>now && data.name!=='read')) return
        ids.add(data.callId)
        pending.set(data.callId,data.name)
        draft=undefined
        continue
      }
      const id=data.message.toolCallId
      const name=pending.get(id)
      if (!name || !pending.delete(id) || data.message.isError!==false) return
      const meta=data.meta
      if (i<now) {
        if (!['edit','write','apply_patch'].includes(name)) continue
        if (!Array.isArray(meta?.diffs) || !meta.diffs.length || meta.stopped) return
        writes++
        for (const {path,newText} of meta.diffs) {
          if (!path || typeof path!=='string' || typeof newText!=='string' || !newText ||
              changes.has(path) || changes.size>=16) return
          changes.set(path,newText)
        }
      } else {
        if (!changes.has(meta.path) || reads.has(meta.path) || complete(meta)!==changes.get(meta.path)) return
        reads.set(meta.path,changes.get(meta.path))
      }
    }
    if (pending.size || writes!==audit.writes || !reads.size || reads.size!==changes.size ||
        !draft || draft.length>65536) return
    const value=JSON.parse(draft)
    if (!value || typeof value!=='object') return
    const check=inspectChanges(python,Array.from(reads,([path,after])=>({path,after})))
    if (check.checked===reads.size && !check.invalid && !check.unknown) return {files:reads.size}
  } catch { /* Missing evidence or unsupported data keeps the ordinary review. */ }
}
