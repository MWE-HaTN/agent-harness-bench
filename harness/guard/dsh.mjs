// Separate Cordis entry point for live Web profiles. The CLI benchmark
// deliberately keeps the legacy policy unless its trial opts in.
import { apply as install } from './agent-guard.mjs?web-v4'
import { appendFileSync } from 'node:fs'
export { name, inject } from './agent-guard.mjs?web-v4'

export function apply(ctx, config = {}) {
  const options = { fileFocus: true, dailyFocus: 'legacy', ...config }
  install(ctx, options)
  if (options.log) {
    try {
      appendFileSync(options.log, JSON.stringify({t:new Date().toISOString(), event:'web-guard-ready',
        revision: 4, fileFocus: options.fileFocus === true, dailyFocus: options.dailyFocus}) + '\n')
    } catch { /* A logging failure must never unload the guard. */ }
  }
}
