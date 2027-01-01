// One clean, permission-limited Node process per (site, arm, input).
import {strict as check} from 'node:assert'
import {createRequire} from 'node:module'
import process from 'node:process'
const [k,x]=process.argv.slice(2)
const require=createRequire(import.meta.url)
for(const capability of ['net','fs.write','child','worker','addons','ffi']) {
  check.equal(process.permission.has(capability),false)
}
const events=[]
const noSource=Symbol()
let original=noSource
const reasons={error:new Error('ordinary'),string:'sample',null:null}
function shape(v){
  const kind=v===null?'null':typeof v==='object'?v.constructor.name:typeof v
  const observed={kind,same:original!==noSource&&Object.is(v,original)}
  if(v instanceof Error) return {...observed,name:v.name,message:v.message,details:v.details}
  return {...observed,value:v}
}
const data={ok:'{"ok":true}',empty:'{}',broken:'{"bad":'}
let run
if(k==='X009'){
  const responses={ok:[200,data.ok],empty:[204,null],business:[400,'{"id":"fixture","message":"invalid"}'],
    gateway:[502,''],timeout:[504,''],identified:[502,'{"id":"fixture","message":"known"}'],
    maintenance:[503,''],broken:[200,data.broken]}
  let calls=0
  globalThis.fetch=async (path,opts)=>{
    check.equal(path,'/fixture')
    check.equal(opts.method,'GET')
    calls++
    if(Object.hasOwn(reasons,x)){original=reasons[x];throw original}
    const [status,text]=responses[x]
    return new Response(text,{status})
  }
  const {ajax}=await import('./network.mjs')
  run=async()=>{try{return await ajax('GET','/fixture',{},undefined)}finally{check.equal(calls,1)}}
}else{
  const unit=require('./unit.js')
  if(k==='X001')run=()=>unit.readJSON(data[x])
  if(k==='X016'){
    const {hooks}=require('./config.js')
    hooks.first=class {
      async check(){
        events.push('check1')
        if(x==='ok')return true
        original=reasons[x]
        throw original
      }
    }
    hooks.second=class {async check(){events.push('check2');return true}}
    run=()=>unit.default()
  }
  if(k==='C016'){
    const reader=new unit.Reader(async ()=>{
      if(x==='ok')return 'sample'
      original=Object.assign(new Error('missing'),{code:x})
      throw original
    })
    run=()=>reader.getCircleConfigRaw()
  }
  if(k==='X025'){
    const obj=new unit.Subject()
    run=async()=>{
      await obj.generate(async()=>{if(x!=='ok'){original=reasons[x];throw original}})
      events.push(['continued',obj.response.error??null])
    }
  }
  if(k==='X044'){
    run=()=>unit.restore(x==='callback'?data.ok:data[x],(err,result)=>{
      events.push([shape(err),shape(result)])
      if(x==='callback'&&events.length===1){original='sample';throw original}
    })
  }
}
check.equal(typeof run,'function')
let branch,out
try{const v=await run();branch='success';out=shape(v)}
catch(e){branch='failure';out=shape(e)}
check.notEqual(out.name,'AssertionError')
console.log('V27 '+JSON.stringify({site:k,input:x,branch,out,events}))
