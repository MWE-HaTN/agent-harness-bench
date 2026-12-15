// Separate Cordis entry point for live Web profiles. The CLI benchmark
// deliberately keeps the legacy policy unless its trial opts in.
import { apply as install } from './agent-guard.mjs?web-v32'
import { appendFileSync } from 'node:fs'
export { name, inject } from './agent-guard.mjs?web-v32'

export function apply(ctx, config = {}) {
  const options = { fileFocus: true, dailyFocus: 'legacy', ...config }
  install(ctx, options)
  if (options.log) {
    try {
      appendFileSync(options.log, JSON.stringify({t:new Date().toISOString(), event:'web-guard-ready',
        revision: 32, resumeScope: options.resumeScope===true, typedInput: options.typedInput===true, wordLimit: options.wordLimit===true, verifyEdits: options.verifyEdits===true, fileFocus: options.fileFocus === true, dailyFocus: options.dailyFocus,
        staticText: ['json','single','exclusive'].includes(options.staticText) ? options.staticText : options.staticText === true,
        sourceClause: ['first','records'].includes(options.sourceClause) ? options.sourceClause : options.sourceClause === true,
        bareJson: options.bareJson === true,
        outputKeys: options.outputKeys === true,
        reviewSources: ['json','retry','recovered'].includes(options.reviewSources) ? options.reviewSources : options.reviewSources === true,
        textInput: ['streams','paths'].includes(options.textInput) ? options.textInput : options.textInput === true,
        explicitSources: options.explicitSources === true,
        skipFileLinks: options.skipFileLinks === 'edit' ? 'edit' : options.skipFileLinks === true,
        readWorker: options.readWorker === true, readFirst: options.readFirst === true,
        compactCatalog: ['static','edit'].includes(options.compactCatalog) ? options.compactCatalog : options.compactCatalog === true,
        listedReads: ['direct','data'].includes(options.listedReads)
          ? options.listedReads : options.listedReads === true}) + '\n')
    } catch { /* A logging failure must never unload the guard. */ }
  }
}
