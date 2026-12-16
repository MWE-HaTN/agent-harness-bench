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
import { checkLength, inspectDraft, repairMessage, formatRequest, recoveredOutput, sourceReviewReason } from './answer-check.mjs?output-v6'
import { installFileFocus, jsonOutput } from './file-focus.mjs?scope-v34'
import { verifiedReadback } from './readback.mjs'
import { inspectEdits } from './postedit.mjs'
import { readWorker, guardArgs } from './read-worker.mjs?isolated-v1'

export const name = 'agent-guard'
export const inject = { workingDirectory: { required: false }, sessions: { required: false } }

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
  + 'Trả lời đầy đủ theo yêu cầu. Giữ nguyên cách diễn đạt và độ dài của phần đã có bằng chứng, trừ khi cần sửa lỗi. Không kể lại quá trình kiểm tra.'

async function makeUserMessage(dshDir) {
  try {
    const req = createRequire(`${dshDir.replace(/\\/g, '/')}/apps/cli/package.json`)
    const mod = await import(pathToFileURL(req.resolve('@deepseek-ai/dsh-llm')).href)
    if (typeof mod.createUserMessage === 'function') return (text) => mod.createUserMessage({ content: [{ type: 'text', text }], source: { kind: 'agent-guard' } })
  } catch { /* dùng dạng tối thiểu bên dưới */ }
  return (text) => Object.freeze({ id: randomUUID(), role: 'user', content: [{ type: 'text', text }], source: { kind: 'agent-guard' } })
}

export function apply(ctx, config = {}) {
  const focused = config.fileFocus === true
    ? installFileFocus(ctx, config.fileMode ?? 'inline',
      ['legacy', 'narrow', 'brief', 'local', 'strict', true].includes(config.dailyFocus) && config.dailyFocus,
      ['direct', 'data'].includes(config.listedReads) ? config.listedReads : config.listedReads === true,
      config.compactCatalog, config.readFirst === true, config.skipFileLinks === 'edit' ? 'edit' : config.skipFileLinks === true, config.explicitSources === true,
      ['streams','paths'].includes(config.textInput) ? config.textInput : config.textInput === true,
      config.bareJson === true, config.outputKeys === true,
      ['first','records'].includes(config.sourceClause) ? config.sourceClause : config.sourceClause === true,
      ['json','single','exclusive'].includes(config.staticText) ? config.staticText : config.staticText === true,
      config.verifyEdits===true ? (name,result)=>inspectEdits(config.python || 'python',name,result) : undefined,
      config.typedInput===true, config.resumeScope===true ? agent=>{
        counts.delete(agent)
        complex.delete(agent)
        checked.delete(agent)
      } : undefined, config.inPlaceEdits===true,
      config.postPatchStep===true && !!config.evalId && Array.isArray(config.trialTools)) : undefined
  const python = config.python || 'python'
  const script = config.script
  const minTools = Number(config.selfCheckMinTools ?? 3)
  const counts = new WeakMap()     // agent -> số lời gọi công cụ từ lần dừng trước
  const complex = new WeakSet()
  // Opt-in only for isolated, one-turn CLI evaluations. dsh persists call
  // controls in the session header, so undo our own value on the next
  // ineligible request. Never replace an explicit temperature.
  const editSampling = config.editSampling === true && !!config.evalId &&
    Array.isArray(config.trialTools) && !!focused
  if (editSampling) {
    const applied = new WeakSet()
    ctx.on('agent/request', async ({agent,turn,signal},next) => {
      const state = focused.get(agent)
      const proposed = await next()
      const own = applied.delete(agent) && proposed.temperature === 0.25
      if (proposed.temperature !== undefined && !own) return proposed
      if (proposed.provider === 'strata-local' && state?.editRead && state.edits &&
          focused.get(agent) === state && turn === state.turn && !state.recovery &&
          !signal?.aborted && !state.error && !state.denied && !state.mutations?.size &&
          !state.edits.checked && !state.edits.unknown && !state.edits.invalid) {
        applied.add(agent)
        return {...proposed,temperature:0.25}
      }
      if (!own) return proposed
      const {temperature,...rest} = proposed
      return rest
    })
  }
  const checked = new WeakSet()    // agent đã được nhắc kiểm trong lượt này
  let mk
  if (config.selfCheck !== false && config.dshDir) {
    const note = (o) => { try { if (config.log) appendFileSync(config.log, JSON.stringify({ t: new Date().toISOString(), eval_id: config.evalId, ...o }) + '\n') } catch {} }
    ctx.on('agent/turn-stopping', async (ev) => {
      const agent = ev?.agent
      focused?.get(agent)?.restoreEffort?.()
      if (!agent) { note({ selfCheck: 'không có agent trong sự kiện' }); return }
      const issue = inspectDraft(agent, ev.turn, config.answerContract)
      if (checked.has(agent)) {
        checked.delete(agent); counts.delete(agent); complex.delete(agent)
        note({ afterIssue: issue, finalEnvelope: focused?.get(agent)?.envelope, selfCheck: 'đã kiểm xong, cho dừng' })
        return
      }
      const n = counts.get(agent) ?? 0
      counts.delete(agent)
      // Optional experiment: postpone the extra review for short, read-only lookups.
      const state = focused?.get(agent)
      if (config.wordLimit===true && !config.contractReview && state?.scope==='text' &&
          state.turn===ev.turn && n===0 && !state.denied && !state.error && !state.lengthChecked) {
        const lengthCheck=checkLength(agent,ev.turn)
        if (lengthCheck) {
          state.lengthChecked=true
          const record={n,scope:state.scope,lengthCheck,focused:true}
          if (!lengthCheck.over) { note({...record,triggered:false}); return }
          try {
            mk ??= await makeUserMessage(config.dshDir)
            if (focused.get(agent)!==state) return
            const {max,language}=lengthCheck
            const prompt=language==='vi'
              ? 'Vượt giới hạn độ dài. Trả lại toàn bộ câu trả lời trong tối đa '+max+' từ.'
              : 'Word limit exceeded. Return the full answer in at most '+max+' words.'
            checked.add(agent)
            agent.steer(mk(prompt))
            note({...record,triggered:true})
          } catch { checked.delete(agent); note({...record,triggered:false,lengthError:true}) }
          return
        }
      }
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
      let sourceAudit = {}
      const edits=state && state.turn===ev.turn ? state.edits : undefined
      if (edits && !targeted) {
        const valid=edits.checked>0 && !edits.invalid && !edits.unknown && !state.error && !state.denied &&
          !state.mutations?.size
        sourceAudit={edits,scope:state.scope,inPlace:state.inPlace,resumed:state.recovery?.audit,omittedUiChars:state.omittedUiChars,catalogSaved:state.catalogSaved,maxCatalogTrim:state.maxCatalogTrim ?? 0}
        if (config.resumeScope && n>=minTools && !config.contractReview &&
            !state.error && !state.denied && !state.mutations?.size &&
            !edits.checked && !edits.invalid && !edits.unknown &&
            state.recovery?.original && jsonOutput(state.recovery.original.content[0].text)) {
          const readback=verifiedReadback(agent,ev.turn,state.recovery.audit,python)
          if (readback) {
            note({triggered:false,n,limit:minTools,focused:true,...sourceAudit,readback})
            return
          }
        }
        if (valid || (!edits.invalid && n<minTools)) {
          note({triggered:false,n,limit:minTools,focused:true,...sourceAudit})
          return
        }
      }
      if (!edits && state?.scope && state.turn === ev.turn && !targeted) {
        const reason = [true,'json','retry','recovered'].includes(config.reviewSources) && state.exclusive && !config.contractReview
          ? sourceReviewReason(agent, state, n, config.reviewSources) : undefined
        sourceAudit = {scope:state.scope, resumed:state.recovery?.audit, listed:!!state.files, exclusive:state.exclusive, sourceReview:reason,
          jsonStream:state.jsonStream, envelope:state.envelope,
          catalogSaved:state.catalogSaved, readGuard:state.readGuard, omittedUiChars:state.omittedUiChars, textInput:state.textInput,
          dataOnly:state.dataOnly || undefined, readFirst:state.readFirst, opened:state.readFirst && !state.hold, error:state.error}
        if (!reason || ['clean','retried','recovered','limit'].includes(reason) || n < minTools) {
          note({triggered:false, n, limit:reason ? minTools : limit, focused:true, ...sourceAudit})
          return
        }
      }
      if (targeted ? issue === 'valid' : !edits && !sourceAudit.sourceReview && n < limit) {
        note({ triggered: false, n, limit, focused: !!state, readGuard:state?.readGuard, draftIssue: issue, targeted, recovered, selfCheck: 'bỏ qua' })
        return
      }
      try {
        mk ??= await makeUserMessage(config.dshDir)
        checked.add(agent)
        if (state) delete state.envelope
        const prompt = !targeted ? SELF_CHECK : config.boundedReview
          ? formatRequest(issue, config.answerContract, config.evalId)
          : repairMessage(issue, config.answerContract)
        agent.steer(mk(prompt))
        note({ triggered: true, n, limit:sourceAudit.sourceReview ? minTools : limit, focused: !!state,
          ...sourceAudit, draftIssue: issue, targeted, selfCheck: `nhắc kiểm (${n} công cụ)` })
      } catch (e) { checked.delete(agent); note({ selfCheck: 'lỗi', error: String(e?.stack || e).slice(0, 400) }) }
    })
  }
  ctx.on('tools/pre-execute', async (exec, next) => {
    const scope = focused?.get(exec.agent)
    scope?.restoreEffort?.()
    if (scope?.recovery?.blocks?.(exec.name,exec.arguments)) {
      scope.recovery.audit.denials++
      scope.error = scope.denied = true
      return {kind:'deny', reason:'Lệnh ghi trùng hoặc chưa rõ kết quả sau gián đoạn. Kiểm tra trạng thái hiện tại.'}
    }
    if (exec.name === 'mcp__agent_tools__run_python' && exec.arguments &&
        Object.hasOwn(exec.arguments, '_turn_text')) {
      if (scope) scope.denied = scope.error = true
      return {kind:'deny', reason:'Tham số dữ liệu nội bộ không dành cho model.'}
    }
    if ((scope?.scope || scope?.readFence) && (!scope.permitted.includes(exec.name) ||
        (scope.hold && exec.name === 'mcp__agent_tools__run_python'))) {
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
    if (config.pySandbox) env.AGENT_GUARD_PY_SANDBOX = config.pySandbox
    if (config.nativeWeb) env.AGENT_GUARD_NATIVE_WEB = config.nativeWeb
    const measure = scope && exec.name === 'read'
    if (measure) {
      scope.readGuard ??= {checks:0, processes:0, ms:0}
      scope.readGuard.checks++
    }
    function forward() {
      if (editSampling && scope?.edits && exec.name === 'read') {
        scope.trialReads ??= new Set()
        scope.trialReads.add(exec.token ?? exec)
      }
      if (scope?.edits && ['write','edit','apply_patch'].includes(exec.name)) {
        scope.mutations ??= new Set()
        scope.mutations.add(exec.token ?? exec)
      }
      scope?.snapshot?.start(exec)
      if (scope?.hold && ['read','grep'].includes(exec.name)) scope.reads.add(exec.token ?? exec)
      return next()
    }
    if (measure && config.readWorker === true) {
      let verdict
      try {
        scope.worker ??= readWorker(scope, python, script, env)
        verdict = await scope.worker.check(payload)
      } catch {
        scope.worker?.close()
        verdict = {kind:'deny',reason:'Không khởi động được bộ lọc đọc tệp.'}
      }
      if (focused.get(exec.agent) !== scope || exec.signal?.aborted) {
        return {kind:'deny', reason:'Lượt đọc không còn hiệu lực.'}
      }
      try {
        if (checkInput() !== payload) return {kind:'deny', reason:'Yêu cầu đọc đã thay đổi.'}
      } catch { return {kind:'deny', reason:'Không xác minh được yêu cầu đọc.'} }
      if (verdict.kind === 'allow') return forward()
      complex.add(exec.agent)
      scope.error = scope.denied = true
      return {kind:verdict.kind, reason:verdict.reason}
    }
    const start = performance.now()
    const r = spawnSync(python, guardArgs(script), {input:payload, encoding:'utf8', env, timeout:15000, windowsHide:true})
    if (measure) {
      scope.readGuard.processes++
      scope.readGuard.ms += Math.round(performance.now() - start)
    }
    if (exec.agent && (r.error || r.status !== 0 || r.stdout?.trim())) {
      complex.add(exec.agent)
      const state = focused?.get(exec.agent)
      if (state) { state.error = true; state.denied = true }
    }
    if (r.error || r.status === null) {
      return { kind: 'deny', reason: `Chặn: không chạy được bộ lọc đường dẫn (${r.error?.message ?? 'hết giờ'}); không cho công cụ file chạy khi chưa kiểm được.` }
    }
    if (r.status === 2) return { kind: 'deny', reason: (r.stderr || 'Chặn bởi bộ lọc đường dẫn').trim() }
    if (r.status !== 0) {
      return { kind: 'deny', reason: `Chặn: bộ lọc đường dẫn lỗi (mã ${r.status}): ${(r.stderr || '').trim().slice(0, 300)}` }
    }
    const out = (r.stdout || '').trim()
    if (out) {
      try {
        const d = JSON.parse(out).hookSpecificOutput || {}
        if (d.permissionDecision === 'deny') return { kind: 'deny', reason: d.permissionDecisionReason || 'Chặn bởi bộ lọc đường dẫn' }
        if (d.permissionDecision === 'ask' && typeof d.permissionDecisionReason === 'string'
            && d.permissionDecisionReason.trim()) return { kind: 'ask', reason: d.permissionDecisionReason }
      } catch { /* Fall through to deny. Success is silent in the one-shot protocol. */ }
      return {kind:'deny', reason:'Phản hồi bộ lọc không hợp lệ.'}
    }
    return forward()
  })
}
