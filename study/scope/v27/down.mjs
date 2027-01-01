import {strict as assert} from 'node:assert'
import process from 'node:process'
for(const cap of ['net','fs.write','child','worker','addons','ffi'])assert(!process.permission.has(cap))
const {LoggerImpl}=await import('./logger.mjs')
const {app}=await import('./app.mjs')
const {SilentOnNetworkConnectionError:Silent}=await import('./silent.mjs')
const {ajax}=await import('./network.mjs')
const sample=process.argv[2]
const [status,data]=({ok:[200,'{}'],gateway:[502,''],timeout:[504,''],identified:[502,'{"id":"fixture","message":"known"}']})[sample]
globalThis.fetch=async()=>new Response(data,{status})
app.logger=new LoggerImpl()
let input
try {await ajax('GET','/fixture',{},undefined)} catch(e) {input=e}
// Supply the captured failure to a synthetic action. No scheduler or app service.
const desc=Silent()({},'probe',{value:function* (){if(input)throw input}})
desc.value.actionName='probe'
let result
try {assert(desc.value().next().done);result='completed'}catch(e){assert.equal(e,input);result='propagated'}
const logs=app.logger.collect().map(e=>({level:e.result,code:e.errorCode,message:e.errorMessage,origin:e.info.original_message}))
console.log(JSON.stringify({sample,result,logs}))
