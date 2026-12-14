// agent-guard: plugin dsh gốc, móc vào `tools/pre-execute`, gọi fs_guard.py để quyết định cho / hỏi / chặn mỗi lời gọi công cụ file.
//
// Vì sao không dùng @deepseek-ai/dsh-hooks-claude-code: cầu nối đó chạy lệnh hook qua ctx.shell, trên Windows là pwsh
// (PowerShell 7). Máy không có pwsh thì hook không chạy được và dsh cho qua (fail-open) mà không báo. Plugin này gọi
// python trực tiếp bằng child_process (không qua shell) và CHẶN khi không gọi được bộ lọc (fail-closed) với công cụ file.
//
// Gắn vào profile: - id: agent-guard
//                    name: <đường dẫn tuyệt đối tới file này>
//                    config: { python: <python.exe>, script: <fs_guard.py>, outside: allow|ask|deny, allow: "đường;dẫn" }
import { spawnSync } from 'node:child_process'
import { appendFileSync } from 'node:fs'
import { randomUUID } from 'node:crypto'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'
import { inspectDraft, repairMessage, formatRequest, recoveredOutput } from './answer-check.mjs?output-v1'
import { installFileFocus } from './file-focus.mjs?scope-v7'

export const name = 'agent-guard'
export const inject = { workingDirectory: { required: false } }

const FS = new Set(['read', 'write', 'edit', 'multi_edit', 'multiedit', 'glob', 'grep', 'list', 'ls', 'notebook_edit',
  'notebookedit', 'str_replace_editor', 'view', 'create', 'delete', 'move', 'rename', 'apply_patch', 'patch',
  // ngoài công cụ file: run_python (rào chắn code), web dựng sẵn của dsh (chuyển sang agent_tools), shell dựng sẵn (hỏi)
  'run_python', 'web_fetch', 'web_search', 'pwsh', 'bash', 'shell', 'powershell', 'run_command', 'terminal', 'exec_command'])

// "Kiểm trước khi chốt" (học từ hook Stop của Claude Code + harness-lab: thêm lượt tự kiểm 19 -> 20/20): khi agent sắp dừng một lượt
// đã gọi >= minTools công cụ, chèn MỘT lần câu nhắc đối chiếu kết luận với bằng chứng rồi viết lại câu trả lời cuối đầy đủ.
const SELF_CHECK = '⟦NHẮC TỪ HARNESS⟧ Trước khi chốt (việc nhiều bước), kiểm một lần: '
  + '1) đối chiếu từng kết luận với bằng chứng đã có từ công cụ (file:dòng, output, phép tính); kết luận nào chưa có bằng chứng thì kiểm '
  + 'bằng công cụ hoặc ghi rõ "chưa kiểm chứng"; 2) đọc lại yêu cầu của người dùng, đếm đủ mọi ý/mọi lỗi/mọi giá trị được hỏi; '
  + '3) nếu đề yêu cầu dòng cuối theo khuôn (ví dụ ĐÁP ÁN:), kiểm đúng thứ tự và dấu phân cách. '
  + 'Sau đó viết lại CÂU TRẢ LỜI CUỐI HOÀN CHỈNH (không chỉ phần sửa). Không lặp lại bước kiểm này.'

async function makeUserMessage(dshDir) {
  try {
    const req = createRequire(`${dshDir.replace(/\\/g, '/')}/apps/cli/package.json`)
    const mod = await import(pathToFileURL(req.resolve('@deepseek-ai/dsh-llm')).href)
    if (typeof mod.createUserMessage === 'function') return (text) => mod.createUserMessage({ content: [{ type: 'text', text }], source: { kind: 'agent-guard' } })
  } catch { /* dùng dạng tối thiểu bên dưới */ }
  return (text) => Object.freeze({ id: randomUUID(), role: 'user', content: [{ type: 'text', text }], source: { kind: 'agent-guard' } })
}

// A batch lasts one event-loop tick and belongs to one focused turn. Only the
// interpreter startup is shared. Never cache a decision, even for the same file.
function queueRead(state, payload, run) {
  return new Promise(resolve => {
    let batch = state.pendingReads
    if (!batch || batch.length >= 32) {
      batch = state.pendingReads = []
      setImmediate(() => {
        if (state.pendingReads === batch) delete state.pendingReads
        let replies
        try {
          const result = run('[' + batch.map(r => r.payload).join(',') + ']', true)
          if (result.status === 0 && !result.error) {
            const parsed = JSON.parse(result.stdout)
            if (Array.isArray(parsed) && parsed.length === batch.length &&
                parsed.every((r, i) => r?.index === i && (r.kind === 'allow' && r.reason === null ||
                  ['deny', 'ask'].includes(r.kind) && typeof r.reason === 'string' && r.reason.trim()))) {
              replies = parsed
            }
          }
        } catch { /* No partial authorizations on a protocol failure. */ }
        batch.forEach((item, i) => item.resolve(replies?.[i] ??
          {kind:'deny', reason:'Không xác minh được quyền đọc của nhóm tệp.'}))
      })
    }
    batch.push({payload, resolve})
  })
}

export function apply(ctx, config = {}) {
  const focused = config.fileFocus === true
    ? installFileFocus(ctx, config.fileMode ?? 'inline',
      ['legacy', 'narrow', 'brief', 'local', 'strict', true].includes(config.dailyFocus) && config.dailyFocus,
      config.listedReads === 'direct' ? 'direct' : config.listedReads === true,
      config.compactCatalog) : undefined
  const python = config.python || 'python'
  const script = config.script
  const minTools = Number(config.selfCheckMinTools ?? 3)
  const counts = new WeakMap()     // agent -> số lời gọi công cụ từ lần dừng trước
  const complex = new WeakSet()
  const checked = new WeakSet()    // agent đã được nhắc kiểm trong lượt này
  let mk
  if (config.selfCheck !== false && config.dshDir) {
    const note = (o) => { try { if (config.log) appendFileSync(config.log, JSON.stringify({ t: new Date().toISOString(), eval_id: config.evalId, ...o }) + '\n') } catch {} }
    ctx.on('agent/turn-stopping', async (ev) => {
      const agent = ev?.agent
      if (!agent) { note({ selfCheck: 'không có agent trong sự kiện' }); return }
      const issue = inspectDraft(agent, ev.turn, config.answerContract)
      if (checked.has(agent)) { checked.delete(agent); counts.delete(agent); complex.delete(agent); note({ afterIssue: issue, selfCheck: 'đã kiểm xong, cho dừng' }); return }
      const n = counts.get(agent) ?? 0
      counts.delete(agent)
      // Optional experiment: postpone the extra review for short, read-only lookups.
      const state = focused?.get(agent)
      let recovered = false
      if (config.dailyFocus === 'legacy' && state?.turn === ev.turn && state?.error && !state.scope &&
          !state.denied && !config.contractReview && n >= minTools && n < 7) {
        try { recovered = recoveredOutput(agent.session.snapshotEvents(), ev.turn) }
        catch { /* An incomplete trace retains the existing review policy. */ }
      }
      const shortFile = state && state.turn === ev.turn && (!state.error || recovered)
      const limit = shortFile ? Math.max(7, minTools)
        : config.adaptiveCheck && !complex.has(agent) ? Math.max(6, minTools) : minTools
      complex.delete(agent)
      const targeted = config.contractReview === true && issue && issue !== 'unavailable'
      // A tool count is not proof of an error. Preserve the user's requested
      // response on scoped turns unless the public format checker found a defect.
      if (state?.scope && state.turn === ev.turn && !targeted) {
        note({triggered:false, n, limit, focused:true, scope:state.scope, listed:!!state.files,
          catalogSaved:state.catalogSaved, readGuard:state.readGuard, error:state.error})
        return
      }
      if (targeted ? issue === 'valid' : n < limit) {
        note({ triggered: false, n, limit, focused: !!state, readGuard:state?.readGuard, draftIssue: issue, targeted, recovered, selfCheck: 'bỏ qua' })
        return
      }
      try {
        mk ??= await makeUserMessage(config.dshDir)
        checked.add(agent)
        const prompt = !targeted ? SELF_CHECK : config.boundedReview
          ? formatRequest(issue, config.answerContract, config.evalId)
          : repairMessage(issue, config.answerContract)
        agent.steer(mk(prompt))
        note({ triggered: true, n, limit, focused: !!state, draftIssue: issue, targeted, selfCheck: `nhắc kiểm (${n} công cụ)` })
      } catch (e) { checked.delete(agent); note({ selfCheck: 'lỗi', error: String(e?.stack || e).slice(0, 400) }) }
    })
  }
  ctx.on('tools/pre-execute', async (exec, next) => {
    const scope = focused?.get(exec.agent)
    if ((scope?.scope || scope?.readFence) && !scope.permitted.includes(exec.name)) {
      scope.error = true
      scope.denied = true
      return {kind:'deny', reason:'Công cụ ngoài phạm vi người dùng đã chọn.'}
    }
    // Offline trials use an explicit tool boundary in every arm, including controls.
    if (Array.isArray(config.trialTools) && !config.trialTools.includes(exec.name)) {
      if (scope) scope.denied = true
      return {kind:'deny', reason:'Công cụ nằm ngoài phạm vi thử nghiệm.'}
    }
    if (exec.agent) counts.set(exec.agent, (counts.get(exec.agent) ?? 0) + 1)
    const base = String(exec.name || '').toLowerCase().split('__').pop()
    if (exec.agent && !['read', 'glob', 'grep', 'list', 'ls'].includes(base)) complex.add(exec.agent)
    if (!FS.has(base)) return next()
    function checkInput() {
      const cwd = exec.agent && ctx.workingDirectory ? ctx.workingDirectory.get(exec.agent.session) : undefined
      return JSON.stringify({
      session_id: exec.agent?.session?.header?.id ?? '', hook_event_name: 'PreToolUse',
      tool_name: exec.name, tool_input: exec.arguments ?? {}, cwd: cwd ?? process.cwd(),
      listed_files: scope?.files,
      })
    }
    let payload
    try { payload = checkInput() }
    catch { return {kind:'deny', reason:'Không xác minh được yêu cầu công cụ.'} }
    const env = { ...process.env }
    if (config.evalId) env.AGENT_EVAL_ID = config.evalId
    if (config.outside) env.AGENT_GUARD_OUTSIDE = config.outside
    if (config.allow) env.AGENT_GUARD_ALLOW = config.allow
    if (config.shell) env.AGENT_GUARD_SHELL = config.shell
    if (config.nativeWeb) env.AGENT_GUARD_NATIVE_WEB = config.nativeWeb
    const measure = scope && exec.name === 'read'
    if (measure) {
      scope.readGuard ??= {checks:0, processes:0, ms:0}
      scope.readGuard.checks++
    }
    function run(input, batch = false) {
      const start = performance.now()
      const args = ['-X', 'utf8', script]
      if (batch) args.push('--read-batch')
      const result = spawnSync(python, args, {input, encoding:'utf8', env, timeout:15000, windowsHide:true})
      if (measure) {
        scope.readGuard.processes++
        scope.readGuard.ms += Math.round(performance.now() - start)
      }
      return result
    }
    if (measure && config.batchReads === true) {
      const verdict = await queueRead(scope, payload, run)
      if (focused.get(exec.agent) !== scope || exec.signal?.aborted) {
        return {kind:'deny', reason:'Lượt đọc không còn hiệu lực.'}
      }
      try {
        if (checkInput() !== payload) return {kind:'deny', reason:'Yêu cầu đọc đã thay đổi.'}
      } catch { return {kind:'deny', reason:'Không xác minh được yêu cầu đọc.'} }
      if (verdict.kind === 'allow') return next()
      complex.add(exec.agent)
      scope.error = scope.denied = true
      return {kind:verdict.kind, reason:verdict.reason}
    }
    const r = run(payload)
    if (exec.agent && (r.error || r.status !== 0 || r.stdout?.trim())) {
      complex.add(exec.agent)
      const state = focused?.get(exec.agent)
      if (state) { state.error = true; state.denied = true }
    }
    if (r.error || r.status === null) {
      return { kind: 'deny', reason: `Chặn: không chạy được bộ lọc đường dẫn (${r.error?.message ?? 'hết giờ'}); không cho công cụ file chạy khi chưa kiểm được.` }
    }
    if (r.status === 2) return { kind: 'deny', reason: (r.stderr || 'Chặn bởi bộ lọc đường dẫn').trim() }
    const out = (r.stdout || '').trim()
    if (out) {
      try {
        const d = JSON.parse(out).hookSpecificOutput || {}
        if (d.permissionDecision === 'deny') return { kind: 'deny', reason: d.permissionDecisionReason || 'Chặn bởi bộ lọc đường dẫn' }
        if (d.permissionDecision === 'ask') return { kind: 'ask', reason: d.permissionDecisionReason }
      } catch { /* stdout không phải JSON: coi như không có quyết định */ }
    }
    if (r.status !== 0) {
      return { kind: 'deny', reason: `Chặn: bộ lọc đường dẫn lỗi (mã ${r.status}): ${(r.stderr || '').trim().slice(0, 300)}` }
    }
    return next()
  })
}
