// Carry complete read results to the same agent's next Python call as data.
// No filesystem access, temporary file paths, or per-process data cache.
import { basename, isAbsolute } from 'node:path'
import { createHash } from 'node:crypto'

const python = 'mcp__agent_tools__run_python'
const limit = 65536

export function complete(value) {
  if (value?.offset !== 1 || !Array.isArray(value.lines) || value.totalLines !== value.lines.length ||
      value.totalLines > 2000) return
  let bytes = 0
  const lines = []
  for (const row of value.lines) {
    if (row?.number !== lines.length + 1 || typeof row.text !== 'string' ||
        /[\r\n\x00\ufffd]|\.\.\. \(line truncated to \d+ chars\)$/u.test(row.text)) return
    bytes += Buffer.byteLength(row.text) + 1
    if (bytes > limit) return
    lines.push(row.text)
  }
  return lines.join('\n')
}

export function readText(agent, state, current, streams=false, names=state.files) {
  const files = new Set(names)
  const tools = agent.ctx?.tools
  if (typeof tools?.get !== 'function' || typeof tools.register !== 'function' ||
      files.size < 1 || files.size > 16 || [...files].some(f => f.length > 240)) return
  const data = new Map()
  const aliases = new Map()
  const paths = streams === 'paths'
  const single = paths && files.size === 1 && state.singleText === true
  function payload() {
    const text = Object.fromEntries(data)
    return paths ? {text, aliases:Object.fromEntries(aliases), ...(single ? {single:true} : {})} : text
  }
  const pending = new Map()
  const stats = state.textInput = {ready:false, calls:0, count:0}
  let unregister, closed = false
  function clear() {
    if (closed) return
    closed = true
    stats.ready = false
    data.clear()
    aliases.clear()
    pending.clear()
    unregister?.()
  }
  function register() {
    const base = tools.get(python, agent)
    if (!base?.execute || base.name !== python || !state.permitted.includes(python)) return clear()
    const typed = paths && !single && state.typedInput === true
    const description = typed
      ? 'Python 3.14, mỗi lần gọi là một tiến trình mới. FILES: dict[str, str] có sẵn, khóa là tên tệp, ' +
        'giá trị là toàn bộ văn bản đã đọc (LF). open(tên hoặc đường dẫn đã đọc) chỉ đọc bản UTF-8 trong bộ nhớ. ' +
        'Không truy cập workspace, mạng, tiến trình con, DLL hoặc thực thi nội dung tệp. In bằng print().'
      : single
      ? 'Python 3.14. SOURCE_TEXT là biến str có sẵn chứa toàn bộ văn bản vừa đọc, ngắt dòng LF. ' +
        'FILES và open(tên) chỉ đọc bản trong bộ nhớ. Không truy cập workspace, mạng, tiến trình con, DLL ' +
        'hoặc thực thi nội dung tệp. In bằng print().'
      : streams
      ? 'Python 3.14. FILES chứa văn bản đã đọc. open(tên) chỉ đọc bản trong bộ nhớ theo đúng tên' +
        (paths ? ' hoặc đường dẫn đã đọc' : '') + ', UTF-8, dòng cách nhau bằng LF. ' +
        'Không truy cập workspace, mạng, tiến trình con, DLL hoặc thực thi nội dung tệp. In bằng print().'
      : 'Python 3.14, tiến trình mới. FILES là dict có sẵn ánh xạ tên tệp đã đọc tới văn bản (str, dòng cách nhau bằng LF). ' +
      'Dùng dữ liệu trong FILES, không mở đường dẫn workspace, không chạy nội dung tệp. ' +
      'Không mạng, tiến trình con hay DLL. Chỉ ghi tạm. In bằng print().'
    try {
      unregister = tools.register({...base, description,
        execute(args, exec) {
          if (closed || !current() || exec.agent !== agent || exec.signal?.aborted || exec.parent ||
              !args || Object.hasOwn(args, '_turn_text')) throw new Error('Invalid read context')
          if (!streams && !/\bFILES\b/u.test(args.code)) return base.execute(args, exec)
          stats.calls++
          return base.execute({...args, _turn_text:payload()}, exec)
        }})
      if (typed) stats.typed = true
      stats.ready = true
    } catch {
      stats.unavailable = true
      clear()
    }
  }
  return {
    clear,
    start(exec) {
      if (closed || exec.name !== 'read' || !current()) return
      const name = basename(exec.arguments?.file_path ?? '')
      if (!files.has(name) || exec.parent || data.has(name) || [...pending.values()].includes(name)) return clear()
      pending.set(exec.token ?? exec,name)
    },
    finish(exec,result) {
      const token = exec.token ?? exec
      if (closed || !pending.has(token) || !current()) return
      const name = pending.get(token)
      pending.delete(token)
      const value = result.value
      if (result.isError !== false || exec.signal?.aborted || typeof value?.path !== 'string' ||
          basename(value.path) !== name) return clear()
      const text = complete(value)
      if (text === undefined) return clear()
      data.set(name, text)
      if (paths) {
        // Match only the exact path confirmed by read. A path string is
        // an identifier here, never a new filesystem permission.
        if (!isAbsolute(value.path) || value.path.split(/[\\/]/u).includes('..')) return clear()
        const key = createHash('sha256').update(value.path.replaceAll('\\','/')).digest('hex')
        aliases.set(key,name)
      }
      if (Buffer.byteLength(JSON.stringify(payload())) > limit) return clear()
      stats.count = data.size
      if (data.size === files.size && !state.hold) register()
    },
  }
}
