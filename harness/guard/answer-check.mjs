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
