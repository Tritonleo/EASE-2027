'use strict'
const assert = require('node:assert/strict')
for(const cap of ['net','fs.write','child','worker','addons','ffi']) assert(!process.permission.has(cap))
const {parse,evaluate}=require('./dist/index.js')
const {tryConstantEvaluate}=require('./dist/evaluator/constantEvaluate.js')
const dataset=[{_type:'user',name:'Michael'},{_type:'company',name:'Bluth Company'}]
const example='*[_type == "user"]{name}'
const inputs=[['doc',example,dataset],['empty',example,[]],['index','*[0]',dataset],
              ['syntax','*[',dataset],['filter','*[_type == "user"]',dataset]]
async function main(){
  const rows=[]
  for(const [id,q,data] of inputs){
    const row={id,phase:'parse'}
    try{
      const tree=parse(q)
      row.type=tree.type
      row.phase='evaluate'
      const value=await evaluate(tree,{dataset:data})
      row.result=await value.get()
      row.phase='done'
    }catch(e){row.error={name:e.name,message:e.message,position:e.position}}
    rows.push(row)
  }
  // Independent localization, not an oracle for the public API.
  let internal
  try{internal={value:tryConstantEvaluate({type:'This'})}}
  catch(e){internal={name:e.name,message:e.message,ctor:e.constructor.name,isError:e instanceof Error}}
  console.log(JSON.stringify({rows,internal}))
}
main()
