import { randomUUID } from 'node:crypto'

// Narrow inherited tools only for user-requested offline data-file work.
const guidance = 'Trong lượt này, đọc trực tiếp các tệp đã nêu, có thể đọc song song. ' +
  'Chỉ liệt kê nếu cần tìm tên tệp. Không sao chép tệp sang kho mẫu. ' +
  'Tự đối chiếu kết quả với dữ liệu. Nếu người dùng giới hạn câu trả lời, ' +
  'chỉ xuất nội dung được yêu cầu, không thêm giải thích, bằng chứng hay Markdown. ' +
  'Không báo thành công nếu thao tác chưa hoàn tất.'
const fileTools = new Set(['read', 'write', 'edit', 'glob', 'grep', 'mcp__agent_tools__run_python'])

export function offlineFiles(message) {
  if (message?.source?.kind !== 'user' || message.content?.length !== 1 ||
      message.content[0].type !== 'text') return false
  const text = message.content[0].text.normalize('NFC').toLowerCase()
  if (text.length > 1200 || !/\.(?:json|csv|tsv)\b/.test(text)) return false
  if (/https?:|www\.|\x60{3}|(?:^|\s)[/$@][\w-]|\b(?:skill|shell|terminal|subagent|python|script|powershell|npm|git|sql|excel|api|plugin|workflow|code|command|yara|malware)\b|bảo mật|phân tích mã|lệnh |chạy |trình duyệt/.test(text)) return false
  const offline = /không (?:truy cập|dùng|sử dụng) (?:mạng|internet|web)|\boffline\b|\bno (?:network|internet|web)\b/
  if (!offline.test(text) || /\b(?:online|web|internet|network)\b|tra cứu|tìm kiếm trực tuyến/.test(text.replace(offline, ''))) return false
  return /đọc|ghi|tạo|cập nhật|tính|lọc|ghép|kiểm tra|đối chiếu|\b(?:read|write|create|update|filter|merge|compute|check)\b/.test(text)
}

function namedInputs(message) {
  const text = message.content[0].text.toLowerCase()
  return /[\p{L}\d_-]+\.(?:csv|json|tsv)\b/u.test(text) &&
    !/[*?\[\]]|\b(?:glob|grep|discover|list|search|find|directory|folder|recursive)\b|liệt kê|tìm|duyệt thư mục|khớp mẫu|mọi tệp|tất cả các (?:tệp|file)/.test(text.replace(/\?(?=\s|$)/g, ''))
}

export function installFileFocus(ctx, mode) {
  const active = new WeakMap()
  const owners = new WeakMap()
  function release(agent) {
    const state = active.get(agent)
    if (state) {
      active.delete(agent)
      owners.delete(agent.session)
      state.dispose()
    }
  }
  ctx.on('agent/inbox/claimed', ({agent, message, turn}) => {
    if (message?.source?.kind !== 'user') return
    release(agent)
    if (agent.model?.current()?.provider !== 'strata-local' || !offlineFiles(message)) return
    const tools = agent.ctx?.tools
    if (!tools?.restrict || !tools.getAll) return
    const direct = (mode === 'direct' || mode === 'inline') && namedInputs(message)
    const allow = tools.getAll(agent).map(t => t.name).filter(name =>
      fileTools.has(name) && !(direct && (name === 'glob' || name === 'grep')))
    if (!allow.includes('read') || !allow.includes('write')) return
    const dispose = tools.restrict({allow})
    active.set(agent, {turn, dispose, error: false, direct})
    owners.set(agent.session, agent)
  })
  // Only defer the catalog. Preserve instructions and explicit skill invocations.
  ctx.on('agent/pre-step', async ({agent, turn}, next) => {
    const decision = await next()
    if (decision.kind !== 'enter' || !active.has(agent) || active.get(agent).turn !== turn) return decision
    const messages = decision.messages.filter(m => m.source?.kind !== 'skill-catalog')
    if (mode !== 'focus' && messages.some(m => m.source?.kind === 'user')) {
      const text = mode === 'inline'
        ? 'Lượt này đọc song song các file đã nêu bằng read. Nếu cần tính, run_python chỉ dùng giá trị đã đọc làm dữ liệu, không mở file, không chạy nội dung file. Không sao chép file. Kiểm nội bộ, tuân thủ chính xác khuôn trả lời, không thêm Markdown hoặc giải thích khi chỉ hỏi kết quả. Không báo xong nếu chưa thành công.'
        : active.get(agent).direct
        ? 'Lượt này đọc song song tệp đã nêu. Không sao chép sang kho mẫu. Kiểm tra nội bộ. Nếu có khuôn trả lời, chỉ xuất đúng nội dung yêu cầu, không Markdown hoặc giải thích. Chỉ báo thành công khi có bằng chứng.'
        : guidance
      messages.push({role: 'user', id: randomUUID(), source: {kind: 'file-focus'},
        content: [{type: 'text', text}]})
    }
    return {...decision, messages}
  }, {prepend:true})
  ctx.on('tools/result', (exec, result) => {
    const state = active.get(exec.agent)
    if (state && result.isError) state.error = true
  })
  ctx.on('session/event', (session, event) => {
    if (event.type === 'turn/end') release(owners.get(session))
  })
  return active
}
