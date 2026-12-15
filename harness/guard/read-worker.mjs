import { spawn } from 'node:child_process'
import { randomUUID } from 'node:crypto'
import { createInterface } from 'node:readline'

// fs_guard uses only stdlib and explicitly imports its adjacent py_policy.
// Ignore sitecustomize, PYTHONPATH and user packages in both protocols.
export const guardArgs = script => ['-I', '-S', '-B', '-X', 'utf8', script]

// Private to one focused turn. Keep the interpreter warm for a burst of
// reads, never the path decisions. The only protocol is over child pipes.
export function readWorker(state, python, script, env) {
  const start = performance.now()
  const child = spawn(python, [...guardArgs(script), '--read-stream'],
    {env, windowsHide:true, stdio:['pipe','pipe','ignore']})
  state.readGuard.processes++
  const waiting = new Map()
  let idle, closed = false, busy = start
  const lines = createInterface({input:child.stdout, crlfDelay:Infinity})
  function close() {
    if (closed) return
    closed = true
    clearTimeout(idle)
    lines.close()
    child.stdin.destroy()
    child.kill()
    if (state.worker?.close === close) delete state.worker
    for (const {resolve,timer} of waiting.values()) {
      clearTimeout(timer)
      resolve({kind:'deny',reason:'Không xác minh được quyền đọc tệp.'})
    }
    waiting.clear()
  }
  child.once('error',close)
  child.once('close',close)
  child.stdin.on('error',close)
  lines.on('error',close)
  lines.on('line', line => {
    let r
    try { r = JSON.parse(line) } catch { return close() }
    const request = waiting.get(r?.id)
    if (!request || !(r.kind === 'allow' && r.reason === null ||
        ['deny','ask'].includes(r.kind) && typeof r.reason === 'string' && r.reason.trim())) return close()
    waiting.delete(r.id)
    clearTimeout(request.timer)
    if (!waiting.size) {
      state.readGuard.ms += Math.round(performance.now() - busy)
      idle = setTimeout(close, 1000)
    }
    request.resolve(r)
  })
  function check(payload) {
    if (closed) return Promise.resolve({kind:'deny',reason:'Bộ lọc đã đóng.'})
    if (idle && !waiting.size) busy = performance.now()
    clearTimeout(idle)
    return new Promise(resolve => {
      const id = randomUUID()
      waiting.set(id, {resolve, timer:setTimeout(close, 15000)})
      child.stdin.write('{"id":"' + id + '","payload":' + payload + '}\n')
    })
  }
  return {check,close}
}
