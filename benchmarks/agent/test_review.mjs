// Run the real hook against harmless local file reads, without a model.
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { fileURLToPath } from 'node:url'
import { apply } from '../../harness/guard/agent-guard.mjs'
import { checkAnswer, formatRequest } from '../../harness/guard/answer-check.mjs'

const contract = {prefix:'ĐÁP ÁN', empty:'RONG', missing:'THIEU', count:2,
  files:['A.CSV','B.CSV'], sources:{A01:{id:'M100',file:'A.CSV'},
    B01:{id:'M100',file:'B.CSV'}, B02:{id:'M200',file:'B.CSV'}}}

test('Check public syntax and row ownership, not the conclusion', () => {
  for (const [line, issue] of Object.entries({
    'M100@B01+A01':'valid', 'M100@A01+B02':'source', 'M100@A01+B08':'source',
    'M100@A01+A01':'duplicate', 'M100':'shape', 'M100@':'shape', 'M100@A01':'count',
    'RONG':'valid', 'THIEU@M200+A.csv':'valid', 'THIEU@M200+X.csv':'missing',
    'INVALID@M100+B.csv':'label', 'M100@B01+A01; M100@A01+B01':'duplicate'
  })) assert.equal(checkAnswer('ĐÁP ÁN: '+line,contract),issue,line)
})

test('Bounded format request contains public syntax and no source index', () => {
  const msg = formatRequest('label',contract,'test-id')
  assert.ok(msg.startsWith('⟦FORMAT/test-id⟧'))
  assert.doesNotMatch(msg,/M100|B02|sources|A.CSV/)
  assert.equal(JSON.parse(msg.split('⟧')[1]).missing,'THIEU')
})

test('Review only malformed drafts once, ignore prior turns and hidden reasoning', async () => {
  const hooks = {}, messages = [], events = []
  const agent = {steer(msg){messages.push(msg)},session:{snapshotEvents:()=>events}}
  apply({on(name,fn){hooks[name]=fn}}, {dshDir:process.cwd(),answerContract:contract,contractReview:true})
  const stop = turn => hooks['agent/turn-stopping']({agent,turn})
  const add = (turn,text) => events.push({type:'assistant/message',data:{turn,message:{
    content:[{type:'thinking',text:'private'},{type:'text',text}]}}})
  add(1,'ĐÁP ÁN: M100@B01+A01')
  await stop(1)
  assert.equal(messages.length,0)
  add(2,'ĐÁP ÁN: M100@B02+A01')
  await stop(2)
  await stop(2)
  assert.equal(messages.length,1)
  assert.doesNotMatch(JSON.stringify(messages),/private|M100|B02/)
})

async function exercise(adaptiveCheck, count, extra, options = {}, session) {
  const hooks = {}
  let reviews = 0
  const agent = {session, steer() { reviews++ }}
  const script = fileURLToPath(new URL('../../harness/guard/fs_guard.py', import.meta.url))
  apply({on(event, fn) { hooks[event] = fn }}, {
    script, dshDir: process.cwd(), selfCheck: true, adaptiveCheck,
    python: process.env.PYTHON || 'python', outside: 'deny', ...options,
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
test('Skip a valid contract after three calls, fall back on an unavailable draft', async () => {
  const options = {contractReview:true, answerContract:contract}
  const session = {snapshotEvents:() => [{type:'assistant/message',data:{
    message:{content:[{type:'text',text:'ĐÁP ÁN: M100@A01+B01'}]}}}]}
  assert.equal(await exercise(false, 3, null, options, session), 0)
  assert.equal(await exercise(false, 3, null, options), 1)
  assert.equal(await exercise(false, 3, null, {answerContract:contract}, session), 1)
})
test('Delay read-only review, keep mixed-tool review', async () => {
  assert.equal(await exercise(true, 4), 0)
  assert.equal(await exercise(true, 6), 1)
  assert.equal(await exercise(true, 2, 'sample_list'), 1)
})
