// Parse the text returned by a completed dsh edit. Never open a workspace path.
import {spawnSync} from 'node:child_process'

const check = `import json,sys
def unique(items):
    values=dict(items)
    if len(values)!=len(items):
        raise ValueError("duplicate key")
    return values
def invalid(value):
    raise ValueError("non-finite number")
failed=0
for kind,text in json.loads(sys.stdin.buffer.read().decode("utf8")):
    try:
        if kind=="py":
            compile(text,"<edited>","exec",dont_inherit=True)
        else:
            json.loads(text,object_pairs_hook=unique,parse_constant=invalid)
    except (ValueError,OverflowError,SyntaxError,RecursionError):
        failed+=1
print(failed)`

export function inspectEdits(python, name, result) {
  if (!['write','edit','apply_patch'].includes(name)) return
  const unknown={checked:0,invalid:0,unknown:1}
  if (result?.isError!==false) return unknown
  const value=result.value
  let changes
  if(name==='apply_patch'){
    const ops=value?.operations
    if(value?.phase!=='commit' || value.cancelled!==false || !Array.isArray(ops) || !ops.length ||
       ops.length>64 || ops.some(op=>op?.status!=='completed'||!Array.isArray(op.changes)||
         op.changes.length!==1||!['update','add'].includes(op.kind))) return unknown
    changes=ops.map(op=>op.changes[0])
  } else changes=[value]
  return inspectChanges(python,changes)
}

export function inspectChanges(python,changes) {
  const unknown={checked:0,invalid:0,unknown:1}
  if (!Array.isArray(changes) || !changes.length || changes.length>64) return unknown
  const inputs=[]
  let bytes=0
  for(const item of changes){
    if(typeof item?.path!=='string'||typeof item.after!=='string') return unknown
    const ext=/\.(py|json)$/iu.exec(item.path)?.[1]?.toLowerCase()
    if(!ext || (bytes+=Buffer.byteLength(item.after))>512*1024) return unknown
    inputs.push([ext,item.after])
  }
  const res=spawnSync(python,['-I','-B','-S','-Wignore','-c',check],{
    input:JSON.stringify(inputs),encoding:'utf8',windowsHide:true,timeout:2500,maxBuffer:1024,
  })
  const n=Number(res.stdout?.trim())
  if(res.error || res.status!==0 || !/^\d+$/u.test(res.stdout?.trim()??'') ||
     !Number.isSafeInteger(n)||n>inputs.length) return unknown
  return {checked:inputs.length,invalid:n,unknown:0}
}
