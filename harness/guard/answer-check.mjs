// Check the public output contract only. No answer key, grader or filesystem access.
export function checkAnswer(text, contract) {
  const last = text.trim().split(/\r?\n/).at(-1).trim()
  const colon = last.search(/[:：]/)
  if (colon < 0 || last.slice(0, colon).trim().toUpperCase() !== contract.prefix.toUpperCase()) return 'prefix'
  const body = last.slice(colon + 1).trim().toUpperCase()
  if (body === contract.empty) return 'valid'
  const ids = new Set(Object.values(contract.sources).map(row => row.id))
  const seen = new Set()
  for (const item of body.split(';')) {
    const parts = item.trim().split('@')
    if (parts.length !== 2 || !parts[1].trim()) return 'shape'
    const id = parts[0].trim()
    const refs = parts[1].split('+').map(x => x.trim())
    if (contract.missing && id === contract.missing) {
      if (body.includes(';') || refs.length !== 2 || !refs.some(r => ids.has(r)) ||
          !refs.some(r => contract.files.includes(r))) return 'missing'
      continue
    }
    if (!ids.has(id)) return 'label'
    if (seen.has(id) || new Set(refs).size !== refs.length) return 'duplicate'
    seen.add(id)
    const sources = refs.map(r => Object.hasOwn(contract.sources, r) ? contract.sources[r] : null)
    if (sources.some(row => !row || row.id !== id)) return 'source'
    if (sources.length !== contract.count || new Set(sources.map(row => row.file)).size !== contract.count) return 'count'
  }
  return 'valid'
}

// A failed probe of a new destination is recoverable when the same write
// subsequently succeeds. Never infer that the contents are correct from this.
export function recoveredOutput(events, turn) {
  const pending = new Map()
  const text = msg => msg?.content?.filter(b => b.type === 'text').map(b => b.text).join('')?.trim()
  let request, missing, written = false, answer
  const start = events.findLastIndex(e => e.type === 'turn/start')
  if (start < 0 || events[start].data?.turn !== turn) return false
  for (const {type, data} of events.slice(start + 1)) {
    if (type === 'turn/end' || (data?.turn !== undefined && data.turn !== turn)) return false
    if (type === 'user/message' && data.source?.kind === 'user') {
      if (request !== undefined || data.content?.length !== 1) return false
      request = text(data)
    } else if (type === 'tool/call') {
      if (!request || written || pending.has(data.callId)) return false
      const args = typeof data.arguments === 'string' ? JSON.parse(data.arguments) : data.arguments
      const path = args?.file_path
      if (data.name === 'write') {
        if (!missing || path !== missing || pending.size) return false
      } else if (!['read','glob','grep','mcp__agent_tools__run_python'].includes(data.name)) return false
      pending.set(data.callId, {name:data.name, path})
    } else if (type === 'tool/result') {
      const msg = data.message
      const call = pending.get(msg?.toolCallId)
      if (!call || typeof msg.isError !== 'boolean') return false
      pending.delete(msg.toolCallId)
      if (msg.isError) {
        if (missing || call.name !== 'read' || !call.path ||
            !/^Error: cannot read "[^"\r\n]+": not found$/i.test(text(msg))) return false
        missing = call.path
      } else if (call.name === 'write') written = true
    } else if (written && type === 'assistant/message') {
      answer = text(data.message)
    }
  }
  if (!written || !answer || pending.size) return false
  const filename = missing.split(/[\\/]/).pop()
  if (!request.match(/[\p{L}\d_-]+\.(?:csv|json|tsv)\b/gu)?.includes(filename)) return false
  // Compare only a literal status explicitly requested by the user. Never
  // construct an answer or choose between alternative statuses.
  const literal = request.match(/(?:[Cc]hỉ trả lời|[Rr]eply only)\s+([A-Z][A-Z0-9_-]{0,31})(?: after success)?[.!]?$/u)
  return literal?.[1] === answer
}

// Only an ordinary Python exception followed by a successful retry qualifies.
// Never classify an incomplete trace, refusal or failed read as recovered.
function calculationError(msg) {
  if (msg?.isError !== true || msg.content?.length !== 1 || msg.content[0].type !== 'text') return false
  const value = msg.content[0].text
  return typeof value === 'string' && value.length < 8192 &&
    /^Error: \[stderr\]\r?\nTraceback \(most recent call last\):\r?\n/u.test(value) &&
    !/PermissionError|denied|rào chắn|timeout|blocked|không được phép/iu.test(value) &&
    /\n(?:TypeError|ValueError|KeyError|IndexError|AttributeError|NameError|ZeroDivisionError):[^\r\n]+\s*$/u.test(value)
}

// Verify the tool history and draft structure only. Never treat the tool's
// output as an answer, or claim that valid JSON establishes correctness.
export function sourceReviewReason(agent, state, n, mode=true) {
  const canRetry = mode === 'retry' || mode === 'recovered'
  const retry = canRetry && state.error
  if (state.denied || (state.error && !retry)) return 'error'
  if (!state.textInput?.ready || state.textInput.count !== state.files.length) return 'incomplete'
  const calls = state.textInput.calls
  if (!Number.isSafeInteger(calls) || calls < 0 || (!canRetry && mode !== 'json' && calls !== 1) ||
      n !== state.files.length + calls) return 'trajectory'
  try {
    const events = agent.session.snapshotEvents()
    const start = events.findLastIndex(e => e.type === 'turn/start')
    if (start < 0 || events[start].data.turn !== state.turn) return 'unavailable'
    let users = 0, calculations = 0, readCount = 0, draft
    let failed = false, fixed = false
    const seen = new Set(), pending = new Set()
    for (let i=start+1; i<events.length; i++) {
      const {type, data} = events[i]
      // dsh preserves max-tokens through the rest of the turn. A steering
      // message here can spend tokens but cannot clear its terminal status.
      if (canRetry && type === 'assistant/message' && data.turn === state.turn &&
          data.stream?.some(e => e.type === 'chunk' && e.chunk?.type === 'finish' &&
            e.chunk.reason?.kind === 'max-tokens')) return 'limit'
      if (retry && type.startsWith('approval/') && type !== 'approval/policy') return 'error'
      if (type === 'turn/end' || (data?.turn !== undefined && data.turn !== state.turn)) return 'unavailable'
      if (type === 'user/message' && data.source?.kind === 'user') {
        if (seen.size) return 'unavailable'
        users++
      }
      if (type === 'tool/call') {
        if (!data.callId || seen.has(data.callId)) return 'trajectory'
        draft = undefined
        if (data.name === 'mcp__agent_tools__run_python') {
          if (readCount !== state.files.length || pending.size) return 'trajectory'
          calculations++
        } else if (data.name === 'read') {
          if (calculations) return 'trajectory'
          readCount++
        } else return 'trajectory'
        seen.add(data.callId)
        pending.add(data.callId)
      }
      if (type === 'tool/result') {
        if (!pending.delete(data.message.toolCallId)) return 'trajectory'
        if (data.message.isError !== false) {
          // A single calculation error may follow successful calculations.
          // Only the final two sequential Python calls can be a recovery pair.
          const eligible = mode === 'recovered' ? calls >= 2 && calculations === calls - 1 : calculations === 1
          if (!retry || !eligible || failed || !calculationError(data.message)) return 'error'
          failed = true
        } else if (failed && calculations === calls) {
          const blocks = data.message.content
          fixed = blocks?.length === 1 && blocks[0].type === 'text' &&
            typeof blocks[0].text === 'string' && !!blocks[0].text.trim()
        }
      }
      if (type === 'assistant/message' && !pending.size && seen.size === n) draft = data.message
    }
    if (pending.size || readCount !== state.files.length || calculations !== calls) return 'trajectory'
    if (retry && (!fixed || (mode === 'retry' && calculations !== 2))) return 'error'
    if (users !== 1 || !draft) return 'unavailable'
    const blocks = draft.content.filter(b => b.type !== 'reasoning')
    if (blocks.length !== 1 || blocks[0].type !== 'text' ||
        typeof blocks[0].text !== 'string' || blocks[0].text.length > 65536) return 'format'
    try {
      const value = JSON.parse(blocks[0].text)
      // Keep reviewing ambiguous scalar output on the newly eligible paths.
      if (calls !== 1 && (value === null || typeof value !== 'object')) return 'format'
    } catch { return 'format' }
    return retry ? (calculations > 2 ? 'recovered' : 'retried') : 'clean'
  } catch { return 'unavailable' }
}

// Read only an explicit whole-answer maximum in a standalone final sentence.
// Never copy a user fragment, a tool output or a draft into a follow-up.
export function checkLength(agent,turn) {
  try {
    const events=agent.session.snapshotEvents()
    const start=events.findLastIndex(e=>e.type==='turn/start')
    if(start<0 || events[start].data?.turn!==turn) return
    let request,answer
    for(const {type,data} of events.slice(start+1)){
      if(['turn/end','tool/call','tool/result','approval/asked'].includes(type)) return
      if(type==='user/message'){
        const kind=data.source?.kind
        if(['runtime-context','agent-instructions','skill-catalog','time-context'].includes(kind)) continue
        if(kind!=='user' || request || data.content?.length!==1 || data.content[0].type!=='text') return
        request=data.content[0].text.normalize('NFC').trim()
      }
      if(type==='assistant/message'){
        if(!request || data.turn!==turn || answer!==undefined) return
        answer=data.message.content.filter(b=>b.type==='text').map(b=>b.text).join('').trim()
      }
    }
    if(!request || !answer || request.length>2400 || answer.length>100000 ||
       /[\n\r\x60“”"<>]|(?:^|\s)(?:json|yaml|xml|csv)\b/iu.test(request) ||
       (request.match(/[0-9]+\s+(?:từ|words?)(?!\p{L})/giu)??[]).length!==1) return
    const m=/(?:^|[.!?]\s+)(?:(?:tối đa|không quá)\s+([1-9][0-9]{0,3})\s+từ|(?:at most|no more than|maximum)\s+([1-9][0-9]{0,3})\s+words?)[.!]?$/iu.exec(request)
    if(!m) return
    const max=Number(m[1]??m[2])
    const words=answer.split(/\s+/u).length
    return {words,max,over:words>max,language:m[1]?'vi':'en'}
  } catch { return }
}

export function inspectDraft(agent, turn, contract) {
  if (!contract) return undefined
  try {
    const events = agent.session.snapshotEvents()
    const entry = events.findLast(e => e.type === 'assistant/message' && e.data.turn === turn)
    const text = entry?.data.message.content.filter(b => b.type === 'text').map(b => b.text).join('')
    if (text?.trim()) return checkAnswer(text, contract)
  } catch { /* Unknown session or invalid contract: retain normal self-check. */ }
  return 'unavailable'
}

const reasons = {
  prefix: 'Dòng cuối chưa có tiêu đề theo yêu cầu.',
  shape: 'Thiếu mã hoặc tham chiếu sau dấu @.',
  missing: 'Mục báo thiếu cần đúng mã và tên tệp.',
  label: 'Có nhãn hoặc mã không thuộc các giá trị được phép.',
  duplicate: 'Có mã hoặc tham chiếu bị lặp.',
  source: 'Có tham chiếu không tồn tại hoặc không thuộc mã đi kèm.',
  count: 'Chưa đủ hoặc thừa nguồn riêng biệt cho một mã.',
}

export function repairMessage(issue, contract) {
  const missing = contract.missing ? ' Khi thiếu dữ liệu, chép nguyên nhãn ' + contract.missing + ' theo mẫu trong yêu cầu.' : ''
  return '⟦NHẮC TỪ HARNESS⟧ ' + reasons[issue] + ' Dùng bằng chứng đã có, kiểm lại và trả lời đầy đủ đúng một lần. '
    + 'Dòng cuối bắt đầu bằng ' + contract.prefix + ': rồi ghi từng mã@ref, nối các ref bằng +, ngăn các mã bằng dấu chấm phẩy.'
    + ' Mỗi mã cần ' + contract.count + ' nguồn. Nếu danh sách rỗng, ghi ' + contract.empty + '.' + missing
    + ' Giữ nguyên kết luận có căn cứ. Không suy đoán để điền cho đủ.'
}

// A trace-scoped request. The proxy sends just the last line and the public
// format to the model. No business data, row index or reference answer.
export function formatRequest(issue, {prefix, empty, missing, count}, trace) {
  return '⟦FORMAT/' + trace + '⟧' + JSON.stringify({
    prefix, empty, missing, count, issue, error: reasons[issue]
  })
}
