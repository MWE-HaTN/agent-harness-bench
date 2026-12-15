// Honor requests for bare JSON without asking the model to repeat its work.
// Never change a value, fill omissions, or take JSON out of surrounding prose.
export function unboxJson(text) {
  if (typeof text !== 'string' || text.length > 65536) return
  const match = /^\x60{3}(json)?(\r?\n)([\s\S]+)\2\x60{3}$/u.exec(text)
  if (!match || match[0].length !== text.length || match[3].trim() !== match[3]) return
  try {
    const value = JSON.parse(match[3])
    if (value === null || typeof value !== 'object') return
  } catch { return }
  return {text:match[3], envelope:{json:!!match[1], crlf:match[2] === '\r\n'}}
}

export async function* jsonStream(upstream, current, record) {
  let buffer = [], index, body = '', closed = false, bypass = false
  const reasoning = new Set()
  try {
    for await (const part of upstream) {
      if (bypass) { yield part; continue }
      if (part.type === 'block-start' && part.blockType === 'reasoning') reasoning.add(part.index)
      // Some adapters open text before closing the preceding reasoning block.
      // Preserve its original position. Never replace reasoning with answer text.
      const endReasoning = part.type === 'block-end' && part.block?.type === 'reasoning' &&
        reasoning.delete(part.index)
      if (!buffer.length && (part.type === 'usage' || part.type === 'reasoning-delta' ||
          part.type === 'block-start' && part.blockType === 'reasoning' ||
          part.type === 'block-end' && part.block?.type === 'reasoning')) {
        yield part
        continue
      }
      buffer.push(part)
      if (buffer.length > 2048 || !current()) bypass = true
      else if (buffer.length === 1) {
        if (part.type !== 'block-start' || part.blockType !== 'text' || !Number.isInteger(part.index))
          bypass = true
        else index = part.index
      } else if (part.type === 'text-delta' && !closed && part.index === index && typeof part.text === 'string') {
        body += part.text
        // Non-fenced responses resume ordinary streaming immediately.
        if (body.length > 65536 || body.length && body[0] !== '\x60') bypass = true
      } else if (part.type === 'block-end' && part.block?.type === 'text' && !closed &&
                 part.index === index && body === part.block.text) {
        closed = true
      } else if (endReasoning && part.index !== index) {
        continue
      } else if (part.type === 'finish' && part.reason?.kind === 'stop' && closed && !reasoning.size) {
        const result = unboxJson(body)
        if (result && current()) {
          record(result.envelope)
          let sent = false
          for (const item of buffer) {
            if (item.type === 'text-delta') {
              if (!sent) yield {...item, text:result.text}
              sent = true
            } else if (item.type === 'block-end' && item.index === index && item.block?.type === 'text') {
              yield {...item, block:{...item.block, text:result.text}}
            } else if (item.type === 'finish') {
              // Provider replay data describes the original, unmodified blocks.
              const {replayState, ...finish} = item
              yield finish
            } else yield item
          }
          buffer = []
        }
        bypass = true
      } else if (part.type !== 'usage') bypass = true
      if (bypass) {
        yield* buffer
        buffer = []
      }
    }
  } catch (error) {
    yield* buffer
    throw error
  }
  yield* buffer
}
