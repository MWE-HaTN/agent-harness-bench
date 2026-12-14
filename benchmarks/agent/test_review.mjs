// Run the real hook against harmless local file reads, without a model.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { apply } from '../../harness/guard/agent-guard.mjs'

async function exercise(adaptiveCheck, count, extra) {
  const hooks = {}
  let reviews = 0
  const agent = {steer() { reviews++ }}
  const script = fileURLToPath(new URL('../../harness/guard/fs_guard.py', import.meta.url))
  apply({on(event, fn) { hooks[event] = fn }}, {
    script, dshDir: process.cwd(), selfCheck: true, adaptiveCheck,
    python: process.env.PYTHON || 'python', outside: 'deny',
  })
  const call = async name => hooks['tools/pre-execute']({
    name, agent, arguments: {file_path: 'README.md'},
  }, () => true)
  for (let i = 0; i < count; i++) assert.equal(await call('read'), true)
  if (extra) await call(extra)
  const stop = () => hooks['agent/turn-stopping']({agent})
  await stop()
  await stop()
  return reviews
}

test('Keep the fixed policy by default and review only once', async () => {
  assert.equal(await exercise(undefined, 3), 1)
  assert.equal(await exercise(false, 2), 0)
})
test('Delay read-only review, keep mixed-tool review', async () => {
  assert.equal(await exercise(true, 4), 0)
  assert.equal(await exercise(true, 6), 1)
  assert.equal(await exercise(true, 2, 'sample_list'), 1)
})
