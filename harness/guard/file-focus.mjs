import { randomUUID } from 'node:crypto'
import { interrupted } from './resume.mjs?rev=32'
import { jsonStream } from './json-stream.mjs?stream-v17'
import { readText } from './read-text.mjs?mode=31'

// Narrow inherited tools only for user-requested offline data-file work.
const guidance = 'Trong lượt này, đọc trực tiếp các tệp đã nêu, có thể đọc song song. ' +
  'Chỉ liệt kê nếu cần tìm tên tệp. Không sao chép tệp sang kho mẫu. ' +
  'Tự đối chiếu kết quả với dữ liệu. Nếu người dùng giới hạn câu trả lời, ' +
  'chỉ xuất nội dung được yêu cầu, không thêm giải thích, bằng chứng hay Markdown. ' +
  'Không báo thành công nếu thao tác chưa hoàn tất.'
const fileTools = new Set(['read', 'write', 'edit', 'glob', 'grep', 'mcp__agent_tools__run_python'])

// One invariant instruction for every scoped turn. It receives no data from
// the grader, examples, filenames, expected result or task identifiers.
const brief = 'Chỉ làm đúng việc được giao, dùng ít thao tác cần thiết nhất. ' +
  'Không gọi lại công cụ khi đã đủ dữ liệu. Kiểm chứng nội bộ một lần. ' +
  'Giới hạn độ dài và định dạng người dùng yêu cầu ưu tiên hơn cách trình bày mặc định. ' +
  'Khi chỉ được trả kết quả, xuất nguyên kết quả, không tiêu đề, Markdown hay diễn giải.'

const localRead = 'Đọc trực tiếp các tệp đã nêu, có thể đọc song song. ' +
  'run_python chạy cách ly, không thấy file trong workspace. Chỉ tính trên dữ liệu đã đọc, ' +
  'không chạy nội dung tệp, không sao chép tệp. Kiểm đủ yêu cầu một lần trước khi chốt. ' +
  'Nếu chỉ yêu cầu kết quả, trả đúng khuôn, không thêm giải thích hay Markdown.'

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

// Interpret scope only from a single direct user instruction, never from a
// document, a tool response, a skill or a model-generated continuation.
export function taskScope(message, policy = true, verifyEdits = false) {
  if (message?.source?.kind !== 'user' || message.content?.length !== 1 ||
      message.content[0].type !== 'text') return
  const text = message.content[0].text.normalize('NFC').toLowerCase()
  if (text.length > 2400 || /https?:|www\.|\x60{3}|(?:^|\s)[$@/][\w-]/.test(text)) return
  if (/(?:^|[.!?\n]\s*)\s*(?:không (?:dùng|sử dụng|gọi) công cụ|no tools|do not use tools)[.!\s]*$/m.test(text) ||
      /^(?:không (?:dùng|sử dụng|gọi) công cụ|no tools|do not use tools)[.!]\s/.test(text)) return 'text'
  if (/\b(?:online|browser|http|api|shell|terminal|npm|git|plugin|subagent)\b|tra cứu|tìm trên mạng|trình duyệt/.test(text)) return
  const file = /\.[a-z][a-z0-9]{0,7}\b/.test(text)
  if (!file) return
  const local = /\boffline\b|\bno network\b|không (?:truy cập|dùng|sử dụng) (?:mạng|internet|web)/.test(text)
  const readonly = /chỉ đọc|không ghi (?:file|tệp)|read[- ]only|do not write/.test(text)
  const staticOnly = /phân tích tĩnh|static analysis/.test(text) && /không chạy|do not (?:execute|run)/.test(text)
  if (staticOnly && /\.(?:js|ps1|py|ts|txt|log|vbs|java|c|cpp|go|rs)\b/.test(text)) return 'static'
  // Opt in only to a narrower tool set for an explicit, no-run edit.
  if (!local && !(verifyEdits && !readonly && /\.py\b/u.test(text) &&
      /^\s*(?:please\s+|hãy\s+)?(?:đổi tên|sửa|refactor|rename|edit)\s/u.test(text) &&
      !/(?:không (?:đổi tên|sửa|ghi)|do not (?:edit|write|rename)|read[- ]only)/u.test(text))) return
  if (readonly) {
    // A bare verb can also occur in a noun or relative clause. Prefer read-only
    // on ambiguous instructions. Preserve explicit, separate output requests.
    if (policy === 'strict') {
      if (/không ghi (?:file|tệp)|do not write|read[- ]only/.test(text)) return 'read'
      if (!/tạo |cập nhật |sửa |viết vào|ghi (?:vào|ra|file|tệp)|write to|save to|create |update /.test(text))
        return 'read'
    }
    const actions = policy === 'legacy' ? text : text.replace(/(?:bản|nhật ký|dòng|chú thích|số|lượt) ghi\b/gu, '')
    if (!/ghi (?!file|tệp)|tạo |cập nhật |sửa |viết vào|write to|save to|create |update /.test(actions)) {
      const discovery = /[*?\[\]]|\b(?:glob|grep|list|discover|folder|directory|recursive|search)\b|liệt kê|tìm tệp|tìm file|mọi tệp|tất cả (?:tệp|file)|đệ quy/
      const files = text.match(/[\p{L}\d_-]+\.(?:txt|log|tsv|csv|json|md)\b/gu)
      if (policy === 'narrow' && files?.length >= 2 && !discovery.test(text.replace(/\?(?=\s|$)/g, ''))) return 'named'
      return 'read'
    }
  }
  if (/\.(?:py|ts|js|java|go|rs|cpp|c)\b/.test(text) &&
      /không chạy|do not (?:run|execute)/.test(text) &&
      /đổi tên|sửa|refactor|rename|edit/.test(text)) return 'edit'
}

const scopedTools = {
  text: [],
  read: ['read', 'glob', 'grep', 'mcp__agent_tools__run_python'],
  named: ['read', 'mcp__agent_tools__run_python'],
  static: ['read', 'glob', 'grep', 'skill', 'mcp__agent_tools__run_python'],
  edit: ['read', 'glob', 'grep', 'skill', 'write', 'edit', 'apply_patch'],
}

// Match only a complete, explicit list of simple workspace file names.
// Never infer the boundary from a document, a directory or an example.
function readList(message, intro = /(?:chỉ đọc|only read|read only)\s+/iu, records = false) {
  const text = message.content[0].text
  if (/[*?\[\]\\/]|thư mục|đệ quy|liệt kê tệp|tìm (?:file|tệp)|\b(?:glob|directory|folder|recursive|discover)\b/iu.test(text)) return
  const parts = text.split(intro)
  if (parts.length !== 2) return
  const list = parts[1].split(/\.(?=\s|$)/u, 1)[0]
  const files = list.split(/(?:\s*,\s*(?:(?:và|and)\s+)?|\s+(?:và|and)\s+)/iu)
  const filename = /^[\p{L}\p{M}\d_-]+\.(?:csv|tsv|json|txt|log|md)$/iu
  if (!files.every(f => (filename.test(f) || records && /^[\p{L}\p{M}\d_-]+\.(?:jsonl|ndjson)$/iu.test(f)))) return
  const mentioned = text.match(/[\p{L}\p{M}\d_-]+\.[a-z][a-z0-9]{0,9}\b/giu)
  if (!mentioned?.every(f => files.includes(f))) return
  return files
}

// A direct, exclusive list of local data sources can stand on its own.
// Preserve the normal catalog for discovery, mixed work and ambiguous text.
const sourceIntro = /^\s*(?:chỉ (?:đọc|(?:sử dụng|dùng)(?: dữ liệu)? (?:trong|từ))|dựa (?:duy nhất|hoàn toàn) vào|read only|only read|use only(?: data from)?|based only on)\s+/iu
function explicitInputs(message, outputKeys=false, sourceClause=false) {
  if (message?.source?.kind !== 'user' || message.content?.length !== 1 ||
      message.content[0].type !== 'text') return
  let text = message.content[0].text
  if (['first','records'].includes(sourceClause)) {
    // A complete exclusive first sentence is a ceiling on file access.
    // Later syntax (including paths, examples and output notation) may
    // neither expand its permissions nor restore the unrestricted catalog.
    const boundary = text.search(/\.(?=\s)/u)
    if (boundary > 0 && boundary < 2400 && jsonOutput(text)) {
      const head = text.slice(0,boundary+1)
      const files = readList({content:[{text:head}]},sourceIntro,sourceClause === 'records')
      if (files) return [...new Set(files)]
    }
    return
  }
  if (text.length > 2400 || /[\x60$@<>]|https?:|www\./iu.test(text)) return
  if (sourceClause) {
    // Only the first sentence can grant reads. Interpret numeric intervals
    // and time fields in the description without changing any model input.
    const end = text.search(/\.(?=\s)/u)
    if (end > 0) {
      const body = text.slice(end+1)
        .replace(/(?<![\p{L}\p{N}_.])[(\[]\s*-?\d+\s*,\s*-?\d+\s*[\])](?![\p{L}\p{N}_])/gu,' ')
        .replace(/((?:thời (?:điểm|gian)|ngày|giờ|phút|giây)\s+)gửi(?=\s)/giu,'$1')
      text = text.slice(0,end+1)+body
      message = {source:message.source,content:[{type:'text',text}]}
    }
  }
  if (/\b(?:api|online|web|browser|internet|network|search|git|shell|powershell|terminal|npm|plugin|skill|subagent|run|execute|script|python|sql|excel|command|tools?)\b/iu.test(text)) return
  if (/tra cứu|tìm kiếm|trình duyệt|mạng|công cụ|chạy |gửi |đăng |sửa |tạo |cập nhật |xóa |xoá |lưu (?:vào|ra|tệp|file)|ghi (?:vào|ra|đè|tệp|file)|viết (?:vào|ra|tệp|file)/iu.test(text)) return
  if (/\b(?:write|save|send|create|upload|download|delete|update|modify|edit|patch|append|rename|move|copy)\b/iu.test(text)) return
  const intro = sourceIntro
  if (!intro.test(text) || !jsonOutput(text)) return
  if (outputKeys || sourceClause) {
    // A slash between two identifiers in the final JSON output specification
    // can describe a key. Only the preceding literal input list grants reads.
    const end = text.match(/(?:^|[.!?]\s+)(?:chỉ (?:trả(?: về| lời)?|xuất|in)|(?:return|output|respond with) only)\s+json\b[^.!?\r\n]*[.!]?\s*$/iu)
    if (end && !/\b(?:read|open|load|from|use|path|folder|file|directory|include|fetch)\b|đọc|mở |nạp |dùng |tệp|đường dẫn/iu.test(end[0])) {
      const from = sourceClause ? /từ\s+[\p{L}\p{N}_-]+\//iu : /từ /iu
      if (from.test(end[0])) return readList(message, intro)
      const clause = end[0].replace(/(?<![\p{L}\p{N}_./\\-])[\p{L}_][\p{L}\p{N}_-]*\/[\p{L}_][\p{L}\p{N}_-]*(?![\p{L}\p{N}_/\\-])/gu, 'key')
      if (clause !== end[0]) {
        const parsed = text.slice(0,end.index)+clause
        return readList({content:[{text:parsed}]},intro)
      }
    }
  }
  return readList(message, intro)
}
// Omit only redundant discovery prose. Keep names, catalog metadata,
// tool definitions, direct invocations and loaded skill instructions intact.
function compactCatalog(messages, state) {
  const described = new Set()
  for (const message of messages) {
    if (message.source?.kind !== 'agent-instructions') continue
    for (const block of message.content ?? []) {
      if (block.type !== 'text') continue
      for (const match of block.text.matchAll(/`([a-z][a-z0-9_-]+)` \([^()\n]{5,}\)/g)) described.add(match[1])
    }
  }
  if (!described.size) return [...messages]
  return messages.map(message => {
    const src = message.source
    if (src?.kind !== 'skill-catalog' || src.form !== 'catalog' || src.incomplete || src.update ||
        !Array.isArray(src.entries) || message.content?.length !== 1 || message.content[0].type !== 'text') return message
    const entries = new Map(src.entries.map(e => [e.name, e.description]))
    const original = message.content[0]
    const text = original.text.replace(/^- `([a-z][a-z0-9_-]+)`: (.+)$/gm, (line, name, detail) =>
      described.has(name) && entries.get(name) === detail ? '- `' + name + '`' : line)
    if (text === original.text) return message
    const saved = original.text.length - text.length
    state.catalogSaved += saved
    state.maxCatalogTrim = Math.max(state.maxCatalogTrim ?? 0, saved)
    return {...message, content: [{...original, text}]}
  })
}

// A JSON-only answer has no Markdown links or file cards. The UI section is
// optional for that request, while every tool permission and other section stays.
export function jsonOutput(text) {
  const s = text.normalize('NFC').toLowerCase()
  if (/markdown|liên kết|đính kèm|thẻ tệp|file card|hyperlink|download|link\b|tải xuống/.test(s)) return false
  return /(?:chỉ (?:trả(?: về| lời)?|xuất|in)|(?:return|output|respond with) only)\s+(?:(?:một|mảng|đối tượng|a|an|valid)\s+){0,3}json\b|\bjson only\b/u.test(s)
}

// Only a single literal basename in an explicit static, no-execution request.
// A mention never grants a read or changes the user's filesystem boundary.
function singleSource(text) {
  const names = new Set()
  for (const match of text.matchAll(/[\p{L}\p{N}_-]+\.[a-z][a-z0-9]{0,9}\b/giu)) {
    const name = match[0]
    if (!/^[\p{L}\p{Nd}_-]{1,230}\.(?:js|ps1|py|ts|txt|log|vbs|java|c|cpp|go|rs)$/iu.test(name) ||
        (match.index && !/[\s\x60"'(]/u.test(text[match.index-1])) ||
        !/^(?:$|[\s\x60"'),;]|\.(?=\s|$))/u.test(text.slice(match.index+name.length))) return
    names.add(name)
  }
  if (names.size === 1) return [...names]
}

// Isolated one-turn CLI trial. select() changes only future dsh steps and
// does not insert a message when the provider and model stay unchanged.
function oneStepAfterPatch(state,agent) {
  const before=agent.model?.current()
  if (before?.provider!=='strata-local' || !before.model || before.reasoningEffort!==undefined ||
      typeof agent.model.select!=='function') return
  agent.model.select({...before,reasoningEffort:'off'})
  state.effortTrialUsed=true
  state.restoreEffort=()=>{
    delete state.restoreEffort
    const now=agent.model.current()
    if (now?.provider===before.provider && now.model===before.model && now.reasoningEffort==='off')
      agent.model.select(before)
  }
}

export function installFileFocus(ctx, mode, daily = false, listedReads = false, compact = false, readFirst = false,
                                 skipFileLinks = false, explicitSources = false, textInput = false, bareJson = false,
                                 outputKeys = false, sourceClause = false, staticText = false, verify = undefined,
                                 typedInput = false, onResume = undefined, inPlaceEdits = false, postPatchStep = false) {
  const active = new WeakMap()
  const owners = new WeakMap()
  function release(agent) {
    const state = active.get(agent)
    if (state) {
      active.delete(agent)
      state.restoreEffort?.()
      owners.delete(agent.session)
      state.snapshot?.clear()
      state.worker?.close()
      state.hold?.()
      state.dispose()
    }
  }
  ctx.on('agent/inbox/claimed', ({agent, message, turn}) => {
    if (message?.source?.kind !== 'user') return
    release(agent)
    if (agent.model?.current()?.provider !== 'strata-local') return
    const recovery = onResume && daily ? interrupted(agent,message,turn) : undefined
    // Reclassify the original task under current restrictions. The actual
    // messages passed to dsh are untouched. Start with no cached file data.
    if (recovery) onResume(agent)
    if (recovery?.original) message = {...recovery.original,id:message.id}
    const original = daily ? taskScope(message, daily, !!verify) : undefined
    const sourceNames = staticText && original === 'static' && textInput === 'paths'
      ? singleSource(message.content[0].text) : undefined
    const staticJson = ['json','single','exclusive'].includes(staticText) && sourceNames && jsonOutput(message.content[0].text)
    // A request for bare JSON affects only the output. Change tool scope
    // only when the user separately gives an exclusive source list.
    const soleSource = staticJson && explicitSources && sourceClause === 'records' &&
      listedReads === 'direct' && sourceIntro.test(message.content[0].text) &&
      message.content[0].text.replace(sourceIntro,'').split(/\.(?=\s|$)/u,1)[0] === sourceNames[0]
    const exclusive = soleSource ? sourceNames : (!original || (['first','records'].includes(sourceClause) && original === 'read')) &&
        daily && listedReads === 'direct' && explicitSources
      ? explicitInputs(message, outputKeys, sourceClause) : undefined
    const scope = recovery?.closed ? 'text' : exclusive ? 'read' : original
    if (!scope && !offlineFiles(message)) return
    const tools = agent.ctx?.tools
    if (!tools?.restrict || !tools.getAll) return
    const direct = (mode === 'direct' || mode === 'inline') && namedInputs(message)
    const files = exclusive ?? (listedReads && scope === 'read' ? readList(message) : undefined)
    const dataOnly = !!files && listedReads === 'data' &&
      !/\b(?:python|run_python|script|code)\b/iu.test(message.content[0].text)
    const skipSearch = (exclusive && ['first','records'].includes(sourceClause)) || files && (listedReads === 'direct' || listedReads === 'data') &&
      !/\b(?:grep|search|pattern|regex|match|filter|find)\b|tìm|lọc|khớp|biểu thức chính quy/iu.test(message.content[0].text)
    // Optional experiment for updates to existing files. Keep full edit semantics
    // for explicit patch, atomic, create, delete and move requests.
    const names = tools.getAll(agent).map(t => t.name)
    const inPlace = inPlaceEdits && scope==='edit' && !!verify && !recovery && names.includes('edit') &&
      !/\b(?:apply_patch|patch|diff|atomic|transaction|create|new|write|move|delete|remove|copy|add|generate)\b|bản vá|nguyên tử|giao dịch|tạo|tệp mới|file mới|di chuyển|xóa|xoá|sao chép|ghi đè|thêm tệp|thêm file/iu.test(message.content[0].text.normalize('NFC'))
    const allow = names.filter(name => scope
      ? scopedTools[scope].includes(name) && !(files && name === 'glob') && !(skipSearch && name === 'grep')
        && !(inPlace && (name === 'write' || name === 'apply_patch'))
        && !(dataOnly && name === 'mcp__agent_tools__run_python')
      : fileTools.has(name) && !(direct && (name === 'glob' || name === 'grep')))
    if (!scope && (!allow.includes('read') || !allow.includes('write'))) return
    const dispose = tools.restrict({allow})
    // A fallback may still advertise file writers. Independently narrow what
    // can execute, without changing the tool catalog of the measured policy.
    const readFence = daily === 'legacy' && !scope && taskScope(message, 'strict') === 'read'
    const permitted = readFence ? allow.filter(name => scopedTools.read.includes(name)) : allow
    const state = {turn, dispose, error: false, direct, scope, allow, permitted, readFence, files, dataOnly, catalogSaved:0}
    if (inPlace) state.inPlace = true
    if (recovery) state.recovery = recovery
    if (verify && scope==='edit') state.edits={checked:0,invalid:0,unknown:0}
    if (exclusive) state.exclusive = true
    if (bareJson && message.id && (exclusive || staticJson)) state.requestId = message.id
    const hideLinks = skipFileLinks === 'edit' ? scope === 'edit' && !!state.edits
      : skipFileLinks === true && (scope === 'read' || scope === 'text')
    if (hideLinks && jsonOutput(message.content[0].text)) {
      state.jsonOnly = true
    }
    const compute = 'mcp__agent_tools__run_python'
    state.typedInput = typedInput === true
    // A filename alone does not establish an exclusive source boundary.
    state.singleText = (staticText === 'single' && !!sourceNames) ||
      (staticText === 'exclusive' && !!soleSource && readFirst === true)
    if (sourceNames && scope === 'static' && allow.includes(compute)) {
      state.snapshot = readText(agent, state, () => active.get(agent) === state, 'paths', sourceNames)
    }
    if (readFirst && files && allow.includes('read') && allow.includes(compute)) {
      state.readFirst = true
      state.reads = new Set()
      state.hold = tools.restrict({allow:allow.filter(t => t !== compute)})
      if (textInput && scope === 'read') {
        state.snapshot = readText(agent, state, () => active.get(agent) === state,
          textInput === 'paths' ? 'paths' : textInput === 'streams')
      }
    }
    active.set(agent, state)
    owners.set(agent.session, agent)
  })
  if (bareJson) ctx.on('llm/stream', (options, next) => {
    if (!options.sessionId || options.purpose !== undefined || options.provider !== 'strata-local' ||
        !Array.isArray(options.messages)) return next()
    const session = ctx.sessions?.get(options.sessionId)
    const agent = session && owners.get(session)
    const state = agent && active.get(agent)
    if (!state?.requestId || !state.textInput?.ready ||
        options.messages.findLast(m => m.role === 'user' && m.source?.kind === 'user')?.id !== state.requestId)
      return next()
    const current = () => active.get(agent) === state && !state.denied && !state.error && !options.signal?.aborted
    if (!current()) return next()
    state.jsonStream = true
    return jsonStream(next(), current, envelope => { state.envelope = envelope })
  }, {prepend:true})
  if (skipFileLinks) ctx.on('system-prompt/assemble', async (_assembly, context, next) => {
    const agent = owners.get(context?.session)
    const state = active.get(agent)
    const result = await next()
    if (!state?.jsonOnly || active.get(agent) !== state || owners.get(context.session) !== agent ||
        context.signal?.aborted || !Array.isArray(result?.sections)) return result
    const ui = result.sections.filter(s => s.name === 'ui:deliverable-file-references')
    if (ui.length !== 1 || ui[0].retire || ui[0].complete || typeof ui[0].text !== 'string' ||
        result.sections.some(s => s.complete)) return result
    state.omittedUiChars = ui[0].text.length
    return {...result, sections:result.sections.filter(s => s !== ui[0])}
  }, {prepend:true})
  // Only defer the catalog. Preserve instructions and explicit skill invocations.
  ctx.on('agent/pre-step', async ({agent, turn}, next) => {
    const decision = await next()
    if (decision.kind !== 'enter' || !active.has(agent) || active.get(agent).turn !== turn) return decision
    const state = active.get(agent)
    const {scope, allow} = state
    const shorten = compact === true || (compact === 'static' && scope === 'static') ||
      (compact === 'edit' && scope === 'edit' && !!state.edits)
    const messages = !allow.includes('skill')
      ? decision.messages.filter(m => m.source?.kind !== 'skill-catalog')
      : shorten ? compactCatalog(decision.messages, state) : [...decision.messages]
    if (scope && (daily === 'brief' || daily === 'local') && messages.some(m => m.source?.kind === 'user') &&
        !messages.some(m => m.source?.kind === 'file-focus')) {
      const read = daily === 'local' && (scope === 'static' || scope === 'read')
      messages.push({role: 'user', id: randomUUID(), source: {kind: 'file-focus'},
        content: [{type: 'text', text: read ? localRead : brief}]})
    } else if (!scope && mode !== 'focus' && messages.some(m => m.source?.kind === 'user')) {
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
    if (state && result.isError) {
      state.error = true
      state.restoreEffort?.()
    }
    if (state?.trialReads?.delete(exec.token ?? exec) && result.isError === false &&
        !exec.signal?.aborted) state.editRead = true
    if (state?.edits && state.mutations?.delete(exec.token ?? exec)) {
      const counts=verify(exec.name,result)
      if (counts) for(const key of Object.keys(state.edits)) state.edits[key]+=counts[key]
      if (postPatchStep && exec.name==='apply_patch' && result.isError===false && counts?.checked>0 &&
          !state.edits.invalid && !state.edits.unknown && !state.error && !state.denied &&
          !state.mutations.size && !state.recovery && !state.effortTrialUsed && !exec.signal?.aborted)
        oneStepAfterPatch(state,exec.agent)
    }
    // A completion from a previous turn must not lift the current restriction.
    if (state?.hold && state.reads.delete(exec.token ?? exec) && !result.isError && !exec.signal?.aborted) {
      state.hold()
      delete state.hold
      state.reads.clear()
    }
    state?.snapshot?.finish(exec, result)
  })
  ctx.on('session/event', (session, event) => {
    if (event.type === 'turn/end') release(owners.get(session))
  })
  return active
}
